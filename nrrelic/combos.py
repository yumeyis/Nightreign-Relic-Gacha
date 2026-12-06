# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""User relic combinations ("遺物組合"): a vessel with 3 normal + 3 deep slots, filled with relics.

Only for planning: combinations live in combos.json next to the tool (and in exported files the user shares); they
are never written to the game save.

A slot stores the relic's *content* (relic ID + effects + curses in save order), not the save's item handle: a
handle only means something in one save, while content can be matched against anyone's save (`relic_sig`).

Vessel rules (docs/effect-mechanics.md §8): normal relics go in the 3 normal slots, deep relics in the 3 deep
slots, and a relic only fits a slot of its color; slot color 4 ("White" in Smithbox's SLOT_COLOR enum) is treated
as "any color" (inferred). Effects sharing an `exclusivityId` do not stack across equipped relics (§3).
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

from .audit import audit_relic
from .i18n import name_of, t
from .paths import DATA_DIR
from .savefile import SaveRelic

SCHEMA = 1
APP_TAG = "nightreign-relic-gacha/combos"
KINDS = ("normal", "deep")
COLOR_ANY = 4
MAX_COMBOS = 500
MAX_NAME = 60
MAX_NOTE = 500
HERO_ZH = {"Wylder": "追蹤者", "Guardian": "守護者", "Ironeye": "鐵之眼", "Duchess": "女爵", "Raider": "無賴",
           "Revenant": "復仇者", "Recluse": "隱士", "Executor": "執行者", "Scholar": "學者", "Undertaker": "送葬者"}
HEROES = tuple(HERO_ZH)
COLOR_NAMES = ("火燃", "水滴", "光耀", "幽靜", "任意顏色")


class ComboError(Exception):
    pass


def load_vessels() -> dict[int, dict]:
    return {v["id"]: v for v in json.loads((DATA_DIR / "vessels.json").read_text(encoding="utf-8"))}


def color_name(c: int) -> str:
    return t(COLOR_NAMES[c]) if 0 <= c < len(COLOR_NAMES) else "?"


def vessel_label(v: dict, hero_name=lambda h: h) -> str:
    """'Wylder · Vessel 1 (starting)' / 'Every Nightfarer · Luminous' (game text for vessel names is not bundled)."""
    if not v["hero"]:
        return t("全角色通用容器・{color}", color=color_name(v["slots"][0]))
    n = v["id"] % 1000 + 1
    label = t("{hero}・容器 {n}", hero=hero_name(v["hero"]), n=n)
    return label + t("（初始）") if n == 1 else label


def _pad3(seq) -> list[int]:
    out = []
    for v in (seq if isinstance(seq, list) else [])[:3]:
        try:
            v = int(v)
        except (TypeError, ValueError):
            v = -1
        out.append(-1 if v in (0, 0xFFFFFFFF) or v < 0 else v)
    return out + [-1] * (3 - len(out))


def relic_sig(relic_id: int, effects, curses) -> str:
    """Content key of a relic: same ID, effects and curses (save order) = interchangeable copies."""
    e, c = _pad3(list(effects)), _pad3(list(curses))
    return f"{int(relic_id)}:{','.join(map(str, e))}:{','.join(map(str, c))}"


def slot_sig(slot: dict | None) -> str | None:
    return relic_sig(slot["relic"], slot["effects"], slot["curses"]) if slot else None


def make_slot(relic_id: int, effects, curses) -> dict:
    return {"relic": int(relic_id), "effects": _pad3(list(effects)), "curses": _pad3(list(curses))}


def new_combo(name: str, hero: str = "", vessel: int | None = None) -> dict:
    return {"id": uuid.uuid4().hex[:12], "name": name.strip()[:MAX_NAME] or t("未命名組合"),
            "hero": hero if hero in HEROES else "", "vessel": vessel, "note": "",
            "normal": [None, None, None], "deep": [None, None, None]}


def _sanitize_slot(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    try:
        rid = int(raw.get("relic"))
    except (TypeError, ValueError):
        return None
    if rid <= 0:
        return None
    return make_slot(rid, raw.get("effects") or [], raw.get("curses") or [])


def sanitize_combo(raw, vessels: dict[int, dict]) -> dict | None:
    """Normalized copy of a combination from a file / UI, or None if it is not one. Unknown vessels are dropped."""
    if not isinstance(raw, dict):
        return None
    name = str(raw.get("name", "")).strip()[:MAX_NAME]
    if not name:
        return None
    cid = str(raw.get("id", "")).strip()[:40] or uuid.uuid4().hex[:12]
    try:
        vessel = int(raw["vessel"]) if raw.get("vessel") is not None else None
    except (TypeError, ValueError):
        vessel = None
    if vessel not in vessels:
        vessel = None
    hero = raw.get("hero") if raw.get("hero") in HEROES else ""
    if vessel is not None and vessels[vessel]["hero"]:
        hero = vessels[vessel]["hero"]
    out = {"id": cid, "name": name, "hero": hero, "vessel": vessel, "note": str(raw.get("note", ""))[:MAX_NOTE]}
    for k in KINDS:
        seq = raw.get(k) if isinstance(raw.get(k), list) else []
        slots = [_sanitize_slot(x) for x in seq[:3]]
        out[k] = slots + [None] * (3 - len(slots))
    return out


def sanitize_combos(raw, vessels: dict[int, dict]) -> list[dict]:
    out, ids = [], set()
    for x in raw if isinstance(raw, list) else []:
        c = sanitize_combo(x, vessels)
        if c is None:
            continue
        if c["id"] in ids:
            c["id"] = uuid.uuid4().hex[:12]
        ids.add(c["id"])
        out.append(c)
        if len(out) >= MAX_COMBOS:
            break
    return out


# ---------------------------------------------------------------- files
def load_file(path: Path, vessels: dict[int, dict]) -> list[dict]:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return []
    return sanitize_combos(doc.get("combos") if isinstance(doc, dict) else doc, vessels)


def export_doc(combos: list[dict]) -> dict:
    """Shareable JSON document (also the format of combos.json)."""
    return {"app": APP_TAG, "schema": SCHEMA, "combos": combos}


def save_file(path: Path, combos: list[dict]) -> None:
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(export_doc(combos), ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def parse_import(doc, vessels: dict[int, dict]) -> list[dict]:
    """Combinations from a shared file: an export document, a list of combinations or a single combination."""
    if isinstance(doc, dict) and isinstance(doc.get("combos"), list):
        if isinstance(doc.get("schema"), int) and doc["schema"] > SCHEMA:
            raise ComboError(t("這個檔案是較新版本的工具產生的（格式版本 {v}），請先更新工具", v=doc["schema"]))
        raw = doc["combos"]
    elif isinstance(doc, list):
        raw = doc
    elif isinstance(doc, dict):
        raw = [doc]
    else:
        raw = []
    out = sanitize_combos(raw, vessels)
    if not out:
        raise ComboError(t("檔案中沒有可匯入的遺物組合"))
    return out


def merge_import(existing: list[dict], incoming: list[dict]) -> tuple[list[dict], list[dict]]:
    """(all, added): imported combinations get new IDs; names that already exist get a ' (2)' suffix."""
    names = {c["name"] for c in existing}
    added = []
    for c in incoming:
        c = dict(c, id=uuid.uuid4().hex[:12])
        base, n = c["name"], 2
        while c["name"] in names:
            suffix = f" ({n})"
            c["name"] = base[:MAX_NAME - len(suffix)] + suffix
            n += 1
        names.add(c["name"])
        added.append(c)
    return (existing + added)[:MAX_COMBOS], added


# ---------------------------------------------------------------- placing relics
def slot_fits(vessel: dict | None, kind: str, i: int, relic: dict | None) -> bool:
    """Whether a relic (data/relics.json entry) may go into slot i of the given kind."""
    if relic is None or relic.get("isDeep", False) != (kind == "deep"):
        return False
    if vessel is None:
        return True
    color = vessel["deepSlots" if kind == "deep" else "slots"][i]
    return color in (COLOR_ANY, relic["color"])


def free_slot(combo: dict, relic: dict, vessels: dict[int, dict]) -> tuple[str, int] | None:
    """First empty slot that fits the relic, or None."""
    kind = "deep" if relic.get("isDeep") else "normal"
    v = vessels.get(combo.get("vessel"))
    for i in range(3):
        if combo[kind][i] is None and slot_fits(v, kind, i, relic):
            return kind, i
    return None


def uses(combos: list[dict], sig: str) -> list[tuple[dict, str, int]]:
    """[(combo, kind, slot)] of every combination slot holding a relic with this content."""
    return [(c, k, i) for c in combos for k in KINDS for i, s in enumerate(c[k]) if s and slot_sig(s) == sig]


# ---------------------------------------------------------------- evaluation
def evaluate(combo: dict, owned: list[dict] | None, ridx: dict[int, dict], eidx: dict[int, dict],
             vessels: dict[int, dict]) -> dict:
    """Check a combination and summarize its effects.

    owned: relic rows of the chosen save character (audit_save rows, each with `sig`), or None if no save is
    loaded. Copies are matched by content; two identical relics in a combination need two identical copies.

    -> {issues:[{level,msg}], slots:{normal:[...], deep:[...]}, effects:[...], owned, missing, filled}
       slot: None (empty) or {relic, name, color, deep, effects:[{id,name}], curses:[{id,name}|None],
             status: owned|missing|nosave, issues:[{level,msg}], slotColor}
    """
    v = vessels.get(combo.get("vessel"))
    hero = (v and v["hero"]) or combo.get("hero") or ""
    issues: list[dict] = []
    if v is None:
        issues.append({"level": "info", "msg": t("尚未選擇容器：不檢查槽位顏色")})
    pool: dict[str, int] = {}
    for r in owned or []:
        pool[r["sig"]] = pool.get(r["sig"], 0) + 1

    unique_seen: dict[int, int] = {}
    slots_out: dict[str, list] = {}
    n_owned = n_missing = n_filled = 0
    effects: list[tuple[int, bool]] = []          # (effect id, is curse) in slot order
    for kind in KINDS:
        row = []
        for i, s in enumerate(combo[kind]):
            color = v["deepSlots" if kind == "deep" else "slots"][i] if v else -1
            if s is None:
                row.append({"empty": True, "slotColor": color})
                continue
            n_filled += 1
            rel = ridx.get(s["relic"])
            si: list[dict] = []
            if rel is None:
                si.append({"level": "error", "msg": t("遺物 ID {id} 不存在", id=s["relic"])})
            else:
                if rel["isDeep"] != (kind == "deep"):
                    si.append({"level": "error", "msg": t("深夜遺物只能放深夜槽") if rel["isDeep"]
                               else t("一般遺物只能放一般槽")})
                elif v is not None and color not in (COLOR_ANY, rel["color"]):
                    si.append({"level": "error", "msg": t("顏色不符：槽位是{slot}，遺物是{relic}",
                                                          slot=color_name(color), relic=color_name(rel["color"]))})
                if rel["group"] == "unique":
                    unique_seen[s["relic"]] = unique_seen.get(s["relic"], 0) + 1
                    if unique_seen[s["relic"]] == 2:
                        si.append({"level": "error", "msg": t("同一件唯一遺物放了兩次")})
                si += audit_relic(SaveRelic(0, s["relic"], list(s["effects"]), list(s["curses"])), ridx, eidx)
            sig = slot_sig(s)
            if owned is None:
                status = "nosave"
            elif pool.get(sig, 0) > 0:
                pool[sig] -= 1
                status, n_owned = "owned", n_owned + 1
            else:
                status, n_missing = "missing", n_missing + 1
            effects += [(e, False) for e in s["effects"] if e != -1] + [(c, True) for c in s["curses"] if c != -1]
            row.append({"relic": s["relic"], "name": name_of(rel) if rel else "?",
                        "color": rel["color"] if rel else -1, "deep": bool(rel and rel["isDeep"]),
                        "unique": bool(rel and rel["group"] == "unique"), "slotColor": color,
                        "effects": [{"id": e, "name": name_of(eidx[e]) if e in eidx else "?"}
                                    for e in s["effects"] if e != -1],
                        "curses": [{"id": c, "name": name_of(eidx[c]) if c in eidx else "?"} if c != -1 else None
                                   for c in s["curses"]],
                        "sig": sig, "status": status, "issues": si})
        slots_out[kind] = row

    # effect summary: count, other-Nightfarer effects, non-stacking groups (first one wins, in slot order)
    summary: dict[int, dict] = {}
    excl_first: dict[int, int] = {}
    for eid, curse in effects:
        e = eidx.get(eid)
        if eid not in summary:
            summary[eid] = {"id": eid, "name": name_of(e) if e else "?", "curse": curse, "count": 0,
                            "heroes": e["heroes"] if e and len(e["heroes"]) < len(HEROES) else [],
                            "inactive": False, "note": ""}
        summary[eid]["count"] += 1
        x = e["exclusivityId"] if e else -1
        if x != -1:
            first = excl_first.setdefault(x, eid)
            if first == eid and summary[eid]["count"] == 2:
                summary[eid]["note"] = t("相同詞條不可疊加，只算一次")
            elif first != eid:
                summary[eid]["inactive"] = True
                summary[eid]["note"] = t("與「{name}」不可疊加，只有前面那條生效", name=summary[first]["name"])
    for s in summary.values():
        if hero and s["heroes"] and hero not in s["heroes"]:
            s["note"] = (s["note"] + t("；") if s["note"] else "") + t("對這個角色無效")
            s["inactive"] = True
    if n_filled and any(s["inactive"] for s in summary.values()):
        issues.append({"level": "warn", "msg": t("有詞條不會生效（不可疊加或屬於其他角色），見詞條總覽")})
    if owned is not None and n_missing:
        issues.append({"level": "warn", "msg": t("存檔中缺少 {n} 件遺物（詞條完全相同的才算持有）", n=n_missing)})
    if any(x["level"] == "error" for k in KINDS for s in slots_out[k] if not s.get("empty") for x in s["issues"]):
        issues.insert(0, {"level": "error", "msg": t("有遺物無法放在目前的位置或不合法，見各槽說明")})
    return {"issues": issues, "slots": slots_out, "effects": list(summary.values()), "hero": hero,
            "owned": n_owned, "missing": n_missing, "filled": n_filled}
