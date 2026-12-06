# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Shared application logic (settings, baseline regulation, planning, simulation, export, live, backup, save audit)."""
from __future__ import annotations

import json
import shutil
import sys
import threading
from pathlib import Path

from . import backup as bk
from . import combos as cb
from . import savefile
from .audit import audit_save, load_relic_index
from .categories import GROUPS as CATEGORY_GROUPS
from . import i18n
from .i18n import t
from .param import AttachEffectTableParam, ParamError
from .planner import SelectionError, load_effects, make_plan, simulate, unknown_effects
from .regulation import Regulation, RegulationError
from .rules import DEEP_GROUPS, FAMILY_GROUPS, NORMAL_GROUPS, check, load_effect_index, pools_from_tables
from .tables import DEEP_FAMILIES, NORMAL_FAMILIES, relic_table_ids

from .paths import BACKUP_DIR, COMBOS_FILE, RESOURCE_ROOT, SETTINGS_FILE, TOOL_DIR

ROOT = RESOURCE_ROOT
SETTINGS = SETTINGS_FILE          # module attributes (tests patch SETTINGS / BACKUP_DIR / COMBOS here)
BACKUP_DIR = BACKUP_DIR
COMBOS = COMBOS_FILE


class ServiceError(Exception):
    """User-facing error (message is shown in the UI)."""


class RelicService:
    """All UI-independent logic shared by the web UI (ui_server) and the desktop UI (qt_app)."""

    def __init__(self):
        self.idx = load_effect_index()
        self.relic_idx = load_relic_index()
        self.vessels = cb.load_vessels()
        self.meta = load_effects()
        self.lock = threading.Lock()
        self.live_lock = threading.Lock()
        self.settings = self._load_settings()
        self.lang = i18n.set_language(i18n.resolve_language(self.settings.get("language")))
        self._base_key = None
        self._base: AttachEffectTableParam | None = None
        self._base_parts: tuple | None = None       # (BND4 version, compression, rows, looks modified)
        self.session_backup: dict | None = None     # first backup made since the tool started
        self.last_audit: dict | None = None         # last save read (save check tab and relic library share it)
        self._audit_source: tuple[str, bytes | None] | None = None   # (path or file name, uploaded bytes)
        self._combos: list[dict] | None = None

    # ---------------------------------------------------------------- settings / baseline
    def _load_settings(self) -> dict:
        try:
            return json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"regulation": "", "out": "", "autoBackup": True}

    def save_settings(self, upd: dict) -> None:
        for k in ("regulation", "out", "save"):
            if k in upd and isinstance(upd[k], str):
                self.settings[k] = upd[k].strip().strip('"')
        for k in ("autoBackup", "sidebarOpen"):
            if isinstance(upd.get(k), bool):
                self.settings[k] = upd[k]
        if isinstance(upd.get("disclaimerAccepted"), str):
            self.settings["disclaimerAccepted"] = upd["disclaimerAccepted"]
        if upd.get("language") in i18n.LANGUAGES:       # an explicit choice is remembered; absent = follow the system
            self.settings["language"] = upd["language"]
            self.lang = i18n.set_language(upd["language"])
        if isinstance(upd.get("presets"), list):
            self.settings["presets"] = self._sanitize_presets(upd["presets"])
        SETTINGS.write_text(json.dumps(self.settings, ensure_ascii=False, indent=1), encoding="utf-8")

    @staticmethod
    def _sanitize_presets(raw: list) -> list[dict]:
        """Normalize user-saved relic preset entries."""
        def _tri(seq) -> list[int | None]:
            out: list[int | None] = []
            for v in (seq if isinstance(seq, list) else [])[:3]:
                if v is None:
                    out.append(None)
                else:
                    try:
                        out.append(int(v))
                    except (TypeError, ValueError):
                        out.append(None)
            return out + [None] * (3 - len(out))

        cleaned: list[dict] = []
        for x in raw:
            if not isinstance(x, dict):
                continue
            name = str(x.get("name", "")).strip()[:60]
            mode = x.get("mode")
            if not name or mode not in ("normal", "deep"):
                continue
            cleaned.append({
                "name": name,
                "mode": mode,
                "slots": _tri(x.get("slots")),
                "curses": _tri(x.get("curses")) if mode == "deep" else [None, None, None],
            })
            if len(cleaned) >= 50:
                break
        return cleaned

    def baseline(self) -> AttachEffectTableParam:
        path = self.settings.get("regulation", "")
        if not path:
            raise ServiceError(t("請先設定原版 regulation.bin 的路徑"))
        p = Path(path)
        if not p.is_file():
            raise ServiceError(t("找不到檔案: {path}", path=path))
        st = p.stat()
        key = (str(p.resolve()), st.st_mtime_ns, st.st_size)
        with self.lock:
            if key != self._base_key:
                try:
                    reg = Regulation.load(p)
                    atp = AttachEffectTableParam.from_regulation(reg)
                except (RegulationError, ParamError, ValueError, OSError) as e:
                    raise ServiceError(t("無法讀取 regulation.bin: {e}", e=e)) from None
                n110 = sum(r.weight > 0 for r in atp.tables.get(110, []))
                self._base_parts = (reg.binder.version, reg.compression, atp.p.row_count, n110 < 100)
                self._base_key, self._base = key, atp
            return self._base

    @property
    def base_info(self) -> str:
        """Description of the loaded baseline, in the current language."""
        if not self._base_parts:
            return ""
        ver, comp, rows, modified = self._base_parts
        info = t("已載入 regulation（BND4 版本 {ver}、{comp}、AttachEffectTableParam {rows} 列）", ver=ver, comp=comp, rows=rows)
        if modified:
            info += t(" ⚠ 表 110 可抽詞條過少，這個檔案可能已被修改過，請改用原版")
        return info

    # ---------------------------------------------------------------- legality check
    def check(self, req: dict) -> dict:
        """Instant legality check. Uses the loaded regulation.bin's real weights when available, otherwise the
        bundled data/effects.json (Regulation 1.03.4 dump)."""
        pools, source, unknown = None, t("內建資料（Regulation 1.03.4 + DLC，遺物資料與 1.03.5 相同）；載入 regulation.bin 後改以你的遊戲版本判斷"), None
        if self._base is not None:
            if getattr(self, "_pools_key", None) != self._base_key:
                self._pools = pools_from_tables(self._base)
                self._unknown = unknown_effects(self._base, self.meta)
                self._pools_key = self._base_key
            pools, source, unknown = self._pools, t("你載入的 regulation.bin"), self._unknown
        return check(req.get("effects", []), req.get("curses", []), req.get("mode", "normal"),
                     bool(req.get("dlc", True)), self.idx, groups_selected=req.get("groups"),
                     pools=pools, source=source, unknown_regulation=unknown)

    # ---------------------------------------------------------------- planning
    def plan(self, req: dict, base: AttachEffectTableParam):
        groups = [g for g in req.get("groups", []) if g in FAMILY_GROUPS]
        allowed = NORMAL_GROUPS if req.get("mode") == "normal" else DEEP_GROUPS
        groups = [g for g in groups if g in allowed]
        if not groups:
            raise ServiceError(t("請至少勾選一個套用範圍"))
        scopes = [f for g in groups for f in FAMILY_GROUPS[g][0]]
        try:
            return make_plan(base, self.meta, req.get("effects", []), req.get("curses", []), scopes,
                             dlc=bool(req.get("dlc", True)))
        except SelectionError as e:
            raise ServiceError(str(e)) from None

    @staticmethod
    def overrides(plan) -> dict[int, tuple[int, int]]:
        return {row.abs_offset: (w, wd) for row, w, wd in plan.writes.values()}

    def simulate(self, req: dict) -> dict:
        base = self.baseline()
        plan = self.plan(req, base)
        sim = AttachEffectTableParam(bytearray(base.buf), base.p.base, base.p.size)
        ov = self.overrides(plan)
        for rows in sim.tables.values():
            for r in rows:
                if r.abs_offset in ov:
                    sim.set_weight(r, *ov[r.abs_offset])
        reps, notes = [], {}
        for f in plan.families:                       # reward0..9 are patched identically: simulate one
            if f.startswith("reward"):
                if any(x.startswith("reward") for x in reps):
                    continue
                notes[f] = t("其餘獎勵組採相同作法，結果相同")
            reps.append(f)
        out = []
        for f in reps:
            trials = 300 if f in NORMAL_FAMILIES else 800
            rep = simulate(sim, self.meta, [f], dlc=bool(req.get("dlc", True)), trials=trials, seed=1)[f]
            label = NORMAL_FAMILIES[f].label if f in NORMAL_FAMILIES else DEEP_FAMILIES[f].label
            shapes = []
            for shape, c in rep.items():
                total = sum(c.values())
                outs = [{"effects": list(k[0]), "curses": list(k[1]), "pct": v / total}
                        for k, v in c.most_common() if k != "EMPTY"]
                chosen = set(req.get("effects", [])) | set(req.get("curses", []))
                hits = {k: len((set(k[0]) | set(k[1])) & chosen) for k in c if k != "EMPTY"}
                best = max(hits.values(), default=0)
                hit = sum(c[k] for k, h in hits.items() if h == best) / total
                shapes.append({"shape": t(shape), "empty": c.get("EMPTY", 0) / total, "best": best, "hit": hit,
                               "outcomes": outs[:4], "more": max(0, len(outs) - 4)})
            out.append({"family": f, "label": t(label), "note": notes.get(f, ""), "shapes": shapes})
        return {"warnings": plan.warnings, "families": plan.families, "rows": len(plan.writes), "sim": out}

    def export(self, req: dict) -> dict:
        out = (req.get("out") or self.settings.get("out") or "").strip().strip('"')
        if not out:
            raise ServiceError(t("請輸入輸出路徑"))
        self.save_settings({"out": out})
        base = self.baseline()
        plan = self.plan(req, base)
        pre = self.ensure_backup("export")
        src = Path(self.settings["regulation"]).resolve()
        dst = Path(out).resolve()
        if dst.is_dir():
            dst = dst / "regulation.bin"
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            reg = Regulation.load(src)
            atp = AttachEffectTableParam.from_regulation(reg)
            ov = self.overrides(plan)
            n = 0
            for rows in atp.tables.values():
                for r in rows:
                    if r.abs_offset in ov and (r.weight, r.weight_dlc) != ov[r.abs_offset]:
                        atp.set_weight(r, *ov[r.abs_offset])
                        n += 1
            msg = ""
            if dst == src:
                bak = src.with_name(src.name + ".vanilla.bak")
                if not bak.exists():
                    shutil.copy2(src, bak)
                msg = t("（已備份原檔為 {name}；之後請把基準檔改設為這個備份）", name=bak.name)
            reg.save(dst)
        except (RegulationError, ParamError, OSError) as e:
            raise ServiceError(t("匯出失敗: {e}", e=e)) from None
        return {"message": t("{pre}已寫入 {dst}，變更 {n} 列{msg}", pre=pre, dst=dst, n=n, msg=msg), "warnings": plan.warnings}

    # ---------------------------------------------------------------- backup
    def game_regulation(self) -> Path | None:
        found = bk.detect_regulation()
        if found:
            return found[0]
        p = self.settings.get("regulation", "")
        return Path(p) if p and Path(p).is_file() else None

    def backup_status(self) -> dict:
        saves = bk.detect_save_dirs()
        detected = bk.detect_regulation()
        if detected:
            game_reg: Path | None = detected[0]
        else:
            p = self.settings.get("regulation", "")
            game_reg = Path(p) if p and Path(p).is_file() else None
        return {"toolDir": str(TOOL_DIR), "backupDir": str(BACKUP_DIR),
                "regulationDetected": [str(p) for p in detected],
                "gameRegulation": str(game_reg or ""),
                "saveDirs": [{"dir": str(d), "accounts": bk.describe_saves(d)} for d in saves],
                "backups": bk.list_backups(BACKUP_DIR), "autoBackup": self.settings.get("autoBackup", True),
                "sessionBackup": self.session_backup}

    def backup(self, reason: str = "manual") -> dict:
        try:
            res = bk.create_backup(BACKUP_DIR, self.game_regulation(), bk.detect_save_dirs(), reason=reason)
        except bk.BackupError as e:
            raise ServiceError(str(e)) from None
        self.session_backup = res
        return res

    def ensure_backup(self, reason: str) -> str:
        """Auto backup before the first write of this session (setting autoBackup, default on)."""
        if not self.settings.get("autoBackup", True) or self.session_backup:
            return ""
        try:
            res = self.backup(reason)
        except ServiceError as e:
            raise ServiceError(t("寫入前自動備份失敗，已取消寫入：{e}\n（可在「備份」區取消勾選「寫入前自動備份」以略過）", e=e)) from None
        return t("已自動備份 {n} 個檔案到 Backup\\{name}。", n=res["files"], name=res["name"])

    def open_backup_dir(self) -> str:
        BACKUP_DIR.mkdir(exist_ok=True)
        if sys.platform == "win32":
            import os
            os.startfile(BACKUP_DIR)  # noqa: S606 - opens Explorer on our own folder
        return str(BACKUP_DIR)

    def detect(self) -> dict:
        found = [str(x) for x in bk.detect_regulation()]
        return {"regulation": found,
                "message": t("偵測到: {path}", path=found[0]) if found else t("找不到 Steam 上的 Nightreign 安裝位置，請手動填入")}

    # ---------------------------------------------------------------- save audit (read-only)
    def save_files(self) -> list[str]:
        """Detected NR0000.sl2 / .co2 files (newest first), the last audited path first if it still exists."""
        found = sorted((f for d in bk.detect_save_dirs() for ext in ("*.sl2", "*.co2") for f in d.rglob(ext)),
                       key=lambda f: f.stat().st_mtime, reverse=True)
        out = [str(f) for f in found]
        last = self.settings.get("save", "")
        if last and Path(last).is_file():
            out = [last] + [f for f in out if f != last]
        return out

    def audit_save(self, path: str) -> dict:
        path = (path or "").strip().strip('"')
        if not path:
            raise ServiceError(t("請先選擇存檔（NR0000.sl2）"))
        if not Path(path).is_file():
            raise ServiceError(t("找不到檔案: {path}", path=path))
        try:
            save = savefile.read_save(path)
        except savefile.SaveError as e:
            raise ServiceError(t("無法讀取存檔: {e}", e=e)) from None
        if self.settings.get("save") != path:
            self.save_settings({"save": path})
        self._audit_source = (path, None)
        self.last_audit = audit_save(save, self.relic_idx, self.idx)
        return self.last_audit

    def audit_save_data(self, data: bytes, name: str) -> dict:
        """Read a save given as bytes (a file chosen in the browser). Read-only, nothing is written to disk."""
        name = str(name or "").replace("\\", "/").rsplit("/", 1)[-1] or "NR0000.sl2"     # browsers send base names
        try:
            save = savefile.parse_save(bytes(data), name)
        except savefile.SaveError as e:
            raise ServiceError(t("無法讀取存檔: {e}", e=e)) from None
        self._audit_source = (name, bytes(data))
        self.last_audit = {**audit_save(save, self.relic_idx, self.idx), "uploaded": True}
        return self.last_audit

    def reaudit(self) -> dict:
        """Read the last save again (its texts depend on the UI language)."""
        if self._audit_source is None:
            raise ServiceError(t("請先選擇存檔（NR0000.sl2）"))
        name, data = self._audit_source
        return self.audit_save(name) if data is None else self.audit_save_data(data, name)

    # ---------------------------------------------------------------- relic combinations (never touch the save)
    def combos(self) -> list[dict]:
        if self._combos is None:
            self._combos = cb.load_file(COMBOS, self.vessels)
        return self._combos

    def _store_combos(self, combos: list[dict]) -> list[dict]:
        try:
            cb.save_file(COMBOS, combos)
        except OSError as e:
            raise ServiceError(t("無法儲存遺物組合: {e}", e=e)) from None
        self._combos = combos
        return combos

    def save_combo(self, raw: dict) -> dict:
        """Create or update (same id) a combination; returns the stored, normalized copy."""
        c = cb.sanitize_combo(raw, self.vessels)
        if c is None:
            raise ServiceError(t("遺物組合需要名稱"))
        combos = list(self.combos())
        for i, x in enumerate(combos):
            if x["id"] == c["id"]:
                combos[i] = c
                break
        else:
            if len(combos) >= cb.MAX_COMBOS:
                raise ServiceError(t("遺物組合最多 {n} 個", n=cb.MAX_COMBOS))
            combos.append(c)
        self._store_combos(combos)
        return c

    def delete_combo(self, cid: str) -> None:
        self._store_combos([c for c in self.combos() if c["id"] != cid])

    def export_combos(self, ids: list[str] | None = None, path: str | None = None, slot_index: int | None = None) -> dict:
        """Shareable document of the given combinations (all own ones if ids is None; ids may also name presets
        read from the save of slot_index); also written to path if given."""
        pool = self.combos() if ids is None else self.all_combos(slot_index)
        sel = [cb.sanitize_combo(c, self.vessels) for c in pool if ids is None or c["id"] in ids]
        if not sel:
            raise ServiceError(t("沒有可匯出的遺物組合"))
        doc = cb.export_doc(sel)
        if path:
            try:
                Path(path).write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            except OSError as e:
                raise ServiceError(t("匯出失敗: {e}", e=e)) from None
        return doc

    def import_combos(self, doc=None, path: str | None = None) -> dict:
        if path is not None:
            try:
                doc = json.loads(Path(path).read_text(encoding="utf-8-sig"))
            except (OSError, ValueError) as e:
                raise ServiceError(t("無法讀取遺物組合檔: {e}", e=e)) from None
        try:
            incoming = cb.parse_import(doc, self.vessels)
        except cb.ComboError as e:
            raise ServiceError(str(e)) from None
        combos, added = cb.merge_import(list(self.combos()), incoming)
        self._store_combos(combos)
        return {"added": [c["id"] for c in added], "combos": combos,
                "message": t("已匯入 {n} 個遺物組合", n=len(added))}

    def owned_relics(self, slot_index: int | None) -> list[dict] | None:
        """Relic rows of one character slot of the last read save, or None if no save / slot."""
        if self.last_audit is None or slot_index is None:
            return None
        for s in self.last_audit["slots"]:
            if s["index"] == slot_index:
                return s["relics"]
        return None

    def save_presets(self, slot_index: int | None) -> list[dict]:
        """Read-only combinations read from the save (equipped relics + in-game presets) of one character slot."""
        if self.last_audit is None or slot_index is None:
            return []
        return next((s.get("presets", []) for s in self.last_audit["slots"] if s["index"] == slot_index), [])

    def all_combos(self, slot_index: int | None) -> list[dict]:
        return list(self.combos()) + self.save_presets(slot_index)

    def evaluate_combo(self, combo: dict, slot_index: int | None = None) -> dict:
        c = cb.sanitize_combo(combo, self.vessels)
        if c is None:
            raise ServiceError(t("遺物組合需要名稱"))
        return cb.evaluate(c, self.owned_relics(slot_index), self.relic_idx, self.idx, self.vessels)

    # ---------------------------------------------------------------- live
    def _attach(self):
        from .live import LiveAttachEffectTable, LiveError, WindowsProcessMemory
        base = self.baseline()
        try:
            mem = WindowsProcessMemory()
            try:
                return base, LiveAttachEffectTable(mem, base), mem
            except Exception:
                mem.close()
                raise
        except LiveError as e:
            raise ServiceError(str(e)) from None

    def eac_status(self):
        from . import eac
        return eac.collect()

    def live(self, action: str, req: dict) -> dict:
        from .live import LiveError, sync_relic_tables
        if action not in ("status", "force", "restore"):
            raise ServiceError(t("未知的即時操作: {action}", action=action))
        with self.live_lock:
            # Never open a handle to an EAC-protected game: check first, using only the service/process list.
            st = self.eac_status()
            if st.active:
                if action == "status":
                    return {"message": st.report(), "eacActive": True}      # UIs show this in red
                raise ServiceError(t("偵測到 Easy Anti-Cheat 正在執行，已取消操作（沒有碰觸遊戲程序）。\n請關閉遊戲，改用 me3 等不開 EAC 的方式啟動後再試；若同時開著其他使用 EAC 的遊戲，也請先關閉。") + "\n\n" + st.report())
            base, live, mem = self._attach()
            try:
                if action == "status":
                    diff = sum(live.current(r) != (r.weight, r.weight_dlc)
                               for t in relic_table_ids() for r in base.tables.get(t, []))
                    return {"message": t("已連上遊戲（PID {pid}），遺物表與原版不同的列數: {diff}", pid=mem.pid, diff=diff) + "\n" + st.report()}
                if action == "restore":
                    return {"message": t("已還原遊戲記憶體中的遺物表（{n} 列）", n=sync_relic_tables(base, live, {}))}
                if action == "force":
                    plan = self.plan(req, base)
                    pre = self.ensure_backup("live")
                    n = sync_relic_tables(base, live, self.overrides(plan))
                    return {"message": t("{pre}已寫入遊戲記憶體 {n} 列（範圍: {scopes}）。重開遊戲即恢復原狀。", pre=pre, n=n, scopes=", ".join(plan.families)),
                            "warnings": plan.warnings}
            except LiveError as e:
                raise ServiceError(str(e)) from None
            finally:
                mem.close()

    def init(self) -> dict:
        if not self.settings.get("regulation"):
            found = bk.detect_regulation()
            if found:
                self.save_settings({"regulation": str(found[0])})
        info = ""
        if self.settings.get("regulation"):
            try:
                self.baseline()
                info = self.base_info
            except ServiceError as e:
                info = f"⚠ {e}"
        keys = ("id", "name_zh_tw", "name_en", "name_zh_cn", "compatibilityId", "sortId", "pools",
                "isCurse", "needsCurse", "heroes", "categories")
        return {"effects": [{k: e[k] for k in keys} for e in self.idx.values()],
                "vessels": [dict(v, label=cb.vessel_label(v, self.hero_label)) for v in self.vessels.values()],
                "relics": {r["id"]: {"isDeep": r["isDeep"], "color": r["color"], "group": r["group"]}
                           for r in self.relic_idx.values()},
                "combos": self.combos(),
                "categoryGroups": [[t(g), [[k, t(label)] for k, label in items]] for g, items in CATEGORY_GROUPS],
                "groups": {g: t(v[1]) for g, v in FAMILY_GROUPS.items()},
                "normalGroups": NORMAL_GROUPS, "deepGroups": DEEP_GROUPS,
                "settings": self.settings, "baseInfo": info, "baseLoaded": self._base is not None,
                **self.language_info(),
                "liveSupported": sys.platform == "win32", "platform": sys.platform,
                "backup": self.backup_status(), "saveFiles": self.save_files(), "disclaimer": self.disclaimer()}

    def hero_label(self, en: str) -> str:
        return en if self.lang == i18n.EN else cb.HERO_ZH.get(en, en)

    def language_info(self) -> dict:
        """Current UI language and, for non-source languages, the translation table the web UI applies."""
        return {"language": self.lang, "languages": i18n.LANGUAGES,
                "languageSaved": self.settings.get("language") in i18n.LANGUAGES,
                "catalog": i18n.catalog() if self.lang == i18n.EN else {}}

    def disclaimer(self) -> dict:
        from . import disclaimer as d
        return {"version": d.VERSION, **d.texts(self.lang),
                "accepted": self.settings.get("disclaimerAccepted") == d.VERSION}

    def accept_disclaimer(self) -> None:
        from . import disclaimer as d
        self.save_settings({"disclaimerAccepted": d.VERSION})
