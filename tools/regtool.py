#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""regtool — 黑夜君臨 regulation.bin 的 AttachEffectTableParam 編輯工具（Smithbox Param Editor 精簡移植）。

  info    IN                                   顯示檔案結構（DCX 類型、版本、param 格式）
  dump    IN --table 110 [--csv out.csv]       列出一張表的詞條與權重
  export  IN --out tables.csv [--tables ...]   匯出遺物相關表（可用 Excel 編輯）
  import  IN --csv tables.csv --out OUT        依 CSV 的 chanceWeight / chanceWeight_dlc 寫回
  set     IN --table T --effect E --weight W [--weight-dlc D] --out OUT
  force   IN --effects a,b,c [--curses x,y] --scope reward,shop103 --out OUT [--dry-run]
  selftest IN                                  解密→解壓→重壓→加密→再讀回，確認可完整往返

即時修改執行中的遊戲（Smithbox F5 Param Reloader 的移植；僅限 Windows，遊戲需關閉 EAC）。
BASE 為遊戲目前載入的原版 regulation.bin，作為比對基準與還原來源：
  live-info    BASE                              連上遊戲、核對記憶體中的表與基準檔一致
  live-dump    BASE --table 110                  比較記憶體與基準檔的權重
  live-force   BASE --effects a,b,c [...]        同 force，但直接寫入遊戲記憶體（重開遊戲即恢復）
  live-restore BASE                              把所有遺物表的權重還原成基準檔的值
  eac                                            診斷 EAC 是否正在執行（live-* 偵測到 EAC 時一律拒絕執行）

免責聲明：本工具為非官方玩家作品，依現狀提供、不附任何擔保。使用可能導致存檔損毀或帳號被封鎖，
風險由你自行承擔（詳見 DISCLAIMER.md）。

輸出到與輸入相同的路徑時，會先備份成 <檔名>.vanilla.bak（已存在則不覆蓋）。
請在離線、停用 EAC 的狀態下使用修改過的 regulation.bin（例如透過 me3）。
"""
from __future__ import annotations

import argparse
import csv
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nrrelic.param import AttachEffectTableParam, ParamError  # noqa: E402
from nrrelic.planner import SelectionError, load_effects, make_plan, simulate  # noqa: E402
from nrrelic.regulation import Regulation, RegulationError  # noqa: E402
from nrrelic.tables import DEEP_FAMILIES, NORMAL_FAMILIES, relic_table_ids  # noqa: E402


def _ids(s: str | None) -> list[int]:
    return [int(x) for x in s.replace(" ", "").split(",") if x] if s else []


def _load(path: str) -> tuple[Regulation, AttachEffectTableParam]:
    reg = Regulation.load(path)
    return reg, AttachEffectTableParam.from_regulation(reg)


def _save(reg: Regulation, src: str, out: str) -> None:
    src_p, out_p = Path(src).resolve(), Path(out).resolve()
    if src_p == out_p:
        bak = src_p.with_name(src_p.name + ".vanilla.bak")
        if not bak.exists():
            shutil.copy2(src_p, bak)
            print(f"已備份原檔 → {bak}")
    reg.save(out_p)
    print(f"已寫入 {out_p}")


def cmd_info(a):
    reg, atp = _load(a.input)
    b = reg.binder
    print(f"加密: {reg.encrypted}  IV: {reg.iv.hex()}  壓縮: {reg.compression}")
    print(f"BND4 版本字串: {b.version}  檔案數: {len(b.entries)}  unicode: {b.unicode}  format: 0x{b.format:02X}  extended: {b.extended}")
    e = b.find("AttachEffectTableParam.param")
    print(f"AttachEffectTableParam: {e.name}  offset 0x{e.data_offset:X}  size {e.size}")
    p = atp.p
    print(f"  paramType {p.param_type}  dataVersion {p.data_version}  F2D 0x{p.f2d:02X}  F2E 0x{p.f2e:02X}  "
          f"rows {p.row_count}  rowSize {p.row_size}  tables {len(atp.tables)}")
    for t in relic_table_ids():
        if t in atp.tables:
            rows = atp.tables[t]
            print(f"  表 {t:>8}: {len(rows):>4} 列, 可抽 base {sum(r.weight > 0 for r in rows):>3} / dlc {sum(r.effective(True) > 0 for r in rows):>3}")
        else:
            print(f"  表 {t:>8}: (不存在)")


def _rows_out(atp, tables, meta):
    for t in tables:
        for r in atp.table(t):
            m = meta.get(r.effect_id)
            yield [t, r.effect_id, m.name_zh_tw if m else "", m.name_en if m else "", r.weight, r.weight_dlc]


HEADER = ["tableId", "attachEffectId", "name_zh_tw", "name_en", "chanceWeight", "chanceWeight_dlc"]


def cmd_dump(a):
    _, atp = _load(a.input)
    meta = load_effects()
    rows = list(_rows_out(atp, [a.table], meta))
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8-sig") as f:
            csv.writer(f).writerows([HEADER] + rows)
        print(f"已輸出 {len(rows)} 列 → {a.csv}")
        return
    for r in rows:
        if a.all or r[4] or r[5] not in (-1, 0):
            print(f"{r[1]:>9}  w={r[4]:>5} dlc={r[5]:>5}  {r[2] or r[3]}")


def cmd_export(a):
    _, atp = _load(a.input)
    tables = _ids(a.tables) or [t for t in relic_table_ids() if t in atp.tables]
    rows = list(_rows_out(atp, tables, load_effects()))
    with open(a.out, "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows([HEADER] + rows)
    print(f"已匯出 {len(tables)} 張表、{len(rows)} 列 → {a.out}")


def cmd_import(a):
    reg, atp = _load(a.input)
    n = 0
    with open(a.csv, encoding="utf-8-sig") as f:
        for rec in csv.DictReader(f):
            row = atp.row(int(rec["tableId"]), int(rec["attachEffectId"]))
            w, wd = int(rec["chanceWeight"]), int(rec["chanceWeight_dlc"])
            if (row.weight, row.weight_dlc) != (w, wd):
                atp.set_weight(row, w, wd)
                n += 1
    print(f"變更 {n} 列")
    if n:
        _save(reg, a.input, a.out)


def cmd_set(a):
    reg, atp = _load(a.input)
    row = atp.row(a.table, a.effect)
    wd = a.weight if a.weight_dlc is None else a.weight_dlc
    print(f"表 {a.table} 詞條 {a.effect}: ({row.weight}, {row.weight_dlc}) → ({a.weight}, {wd})")
    atp.set_weight(row, a.weight, wd)
    _save(reg, a.input, a.out)


def _print_sim(report, meta):
    for fam, shapes in report.items():
        label = NORMAL_FAMILIES[fam].label if fam in NORMAL_FAMILIES else DEEP_FAMILIES[fam].label
        print(f"\n[{label}]")
        for shape, c in shapes.items():
            total = sum(c.values())
            top = c.most_common(3)
            parts = []
            for k, v in top:
                if k == "EMPTY":
                    parts.append(f"空槽(非法) {v / total:.0%}")
                else:
                    s = " + ".join(str(i) for i in k[0]) + (f" | 詛咒 {'+'.join(map(str, k[1]))}" if k[1] else "")
                    parts.append(f"{s} {v / total:.0%}")
            more = "" if len(c) <= 3 else f"（另有 {len(c) - 3} 種結果）"
            print(f"  {shape:<14} " + "；".join(parts) + more)


def cmd_force(a):
    reg, atp = _load(a.input)
    meta = load_effects()
    effects, curses = _ids(a.effects), _ids(a.curses)
    try:
        plan = make_plan(atp, meta, effects, curses, a.scope.split(","), dlc=not a.no_dlc,
                         chosen_weight=a.chosen_weight, filler_weight=a.filler_weight)
    except SelectionError as e:
        sys.exit(f"錯誤: {e}")
    print("選擇的詞條（優先順序）:")
    for i, e in enumerate(effects, 1):
        print(f"  e{i} = {meta[e].label()}  (compat {meta[e].compat}, sort {meta[e].sort})")
    for c in curses:
        print(f"  詛咒 = {meta[c].label()}")
    for n in plan.notes:
        print(n)
    for w in plan.warnings:
        print(f"警告: {w}")
    print(f"套用範圍: {', '.join(plan.families)}；將修改 {len(plan.writes)} 列")
    changed = plan.apply(atp)
    if not a.no_simulate:
        print("\n模擬結果（每種遺物 2000 次；ID 依遊戲顯示順序）:")
        _print_sim(simulate(atp, meta, plan.families, dlc=not a.no_dlc), meta)
    if a.dry_run:
        print("\n--dry-run：未寫入檔案")
        return
    print(f"\n實際變更 {changed} 列")
    _save(reg, a.input, a.out)


def cmd_selftest(a):
    raw = Path(a.input).read_bytes()
    reg = Regulation(raw)
    again = Regulation(reg.to_bytes())
    ok = again.bnd == reg.bnd
    print(f"壓縮 {reg.compression}，BND4 {len(reg.bnd)} bytes，往返一致: {ok}")
    AttachEffectTableParam.from_regulation(again)
    sys.exit(0 if ok else 1)


# ---------------------------------------------------------------------------- live (in-memory)
def _attach(a):
    from nrrelic import eac
    from nrrelic.live import LiveAttachEffectTable, NrOffsets, WindowsProcessMemory
    st = eac.collect()
    if st.active:
        sys.exit("錯誤: 偵測到 Easy Anti-Cheat 正在執行，已取消操作（沒有碰觸遊戲程序）。\n請關閉遊戲，改用 me3 等不開 EAC 的方式啟動後再試；若同時開著其他使用 EAC 的遊戲，也請先關閉。\n\n" + st.report())
    _, base = _load(a.input)
    off = NrOffsets.from_smithbox_json(a.offsets) if a.offsets else NrOffsets()
    mem = WindowsProcessMemory(off.exe_name)
    try:
        live = LiveAttachEffectTable(mem, base, off)
    except Exception:
        mem.close()
        raise
    print(f"已連上 {off.exe_name} (PID {mem.pid})，param 位於 0x{live.param_addr:X}，{len(live.rows)} 列與基準檔一致")
    return base, live, mem


def _live_sync(base, live, overrides) -> int:
    from nrrelic.live import sync_relic_tables
    return sync_relic_tables(base, live, overrides)


def cmd_live_info(a):
    base, live, mem = _attach(a)
    try:
        for t in relic_table_ids():
            rows = base.tables.get(t, [])
            diff = sum(live.current(r) != (r.weight, r.weight_dlc) for r in rows)
            print(f"  表 {t:>8}: {len(rows):>4} 列，與基準檔不同 {diff} 列")
    finally:
        mem.close()


def cmd_live_dump(a):
    base, live, mem = _attach(a)
    meta = load_effects()
    try:
        for r in base.table(a.table):
            cur = live.current(r)
            if a.all or cur[0] or cur[1] not in (-1, 0) or cur != (r.weight, r.weight_dlc):
                m = meta.get(r.effect_id)
                mark = "" if cur == (r.weight, r.weight_dlc) else f"  (原 {r.weight}/{r.weight_dlc})"
                print(f"{r.effect_id:>9}  w={cur[0]:>5} dlc={cur[1]:>5}  {(m.name_zh_tw or m.name_en) if m else ''}{mark}")
    finally:
        mem.close()


def cmd_live_force(a):
    base, live, mem = _attach(a)
    meta = load_effects()
    try:
        effects, curses = _ids(a.effects), _ids(a.curses)
        try:
            plan = make_plan(base, meta, effects, curses, a.scope.split(","), dlc=not a.no_dlc,
                             chosen_weight=a.chosen_weight, filler_weight=a.filler_weight)
        except SelectionError as e:
            sys.exit(f"錯誤: {e}")
        for n in plan.notes:
            print(n)
        for w in plan.warnings:
            print(f"警告: {w}")
        overrides = {row.abs_offset: (w, wd) for row, w, wd in plan.writes.values()}
        if not a.no_simulate:
            from nrrelic.param import AttachEffectTableParam
            sim = AttachEffectTableParam(bytearray(base.buf), base.p.base, base.p.size)
            for t, rows in sim.tables.items():
                for r in rows:
                    if r.abs_offset in overrides:
                        sim.set_weight(r, *overrides[r.abs_offset])
            print("模擬結果（每種遺物 2000 次；ID 依遊戲顯示順序）:")
            _print_sim(simulate(sim, meta, plan.families, dlc=not a.no_dlc), meta)
        if a.dry_run:
            print("--dry-run：未寫入遊戲記憶體")
            return
        n = _live_sync(base, live, overrides)
        print(f"已寫入遊戲記憶體：{n} 列（其餘遺物表已同步為基準檔原值）。重開遊戲即恢復原狀。")
    finally:
        mem.close()


def cmd_eac(a):
    from nrrelic import eac
    print(eac.collect().report())


def cmd_live_restore(a):
    base, live, mem = _attach(a)
    try:
        print(f"已還原 {_live_sync(base, live, {})} 列")
    finally:
        mem.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("info"); p.add_argument("input"); p.set_defaults(fn=cmd_info)
    p = sp.add_parser("dump"); p.add_argument("input"); p.add_argument("--table", type=int, required=True)
    p.add_argument("--csv"); p.add_argument("--all", action="store_true", help="也列出權重為 0 的列"); p.set_defaults(fn=cmd_dump)
    p = sp.add_parser("export"); p.add_argument("input"); p.add_argument("--out", required=True)
    p.add_argument("--tables", help="逗號分隔表 ID（預設：所有遺物相關表）"); p.set_defaults(fn=cmd_export)
    p = sp.add_parser("import"); p.add_argument("input"); p.add_argument("--csv", required=True)
    p.add_argument("--out", required=True); p.set_defaults(fn=cmd_import)
    p = sp.add_parser("set"); p.add_argument("input"); p.add_argument("--table", type=int, required=True)
    p.add_argument("--effect", type=int, required=True); p.add_argument("--weight", type=int, required=True)
    p.add_argument("--weight-dlc", type=int); p.add_argument("--out", required=True); p.set_defaults(fn=cmd_set)
    p = sp.add_parser("force"); p.add_argument("input")
    p.add_argument("--effects", required=True, help="正面詞條 ID，依優先順序（e1 給細膩、e1+e2 給端正…）")
    p.add_argument("--curses", help="負面詞條 ID（深夜遺物）")
    p.add_argument("--scope", default="normal",
                   help="shop102, shop103, reward0..9, deep102, deep103；別名 shop / reward / normal / deep")
    p.add_argument("--no-dlc", action="store_true", help="以未擁有 DLC 的權重判斷可抽性")
    p.add_argument("--chosen-weight", type=int, default=100)
    p.add_argument("--filler-weight", type=int, default=1)
    p.add_argument("--no-simulate", action="store_true")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--out")
    p.set_defaults(fn=cmd_force)
    p = sp.add_parser("selftest"); p.add_argument("input"); p.set_defaults(fn=cmd_selftest)

    def live_parser(name, fn):
        q = sp.add_parser(name); q.add_argument("input", help="遊戲目前載入的原版 regulation.bin（基準）")
        q.add_argument("--offsets", help="Smithbox 的 PARAM/NR/Param Reloader/*.json（遊戲更新後可用新版覆蓋）")
        q.set_defaults(fn=fn)
        return q
    live_parser("live-info", cmd_live_info)
    q = live_parser("live-dump", cmd_live_dump); q.add_argument("--table", type=int, required=True)
    q.add_argument("--all", action="store_true")
    q = live_parser("live-force", cmd_live_force)
    q.add_argument("--effects", required=True); q.add_argument("--curses"); q.add_argument("--scope", default="normal")
    q.add_argument("--no-dlc", action="store_true")
    q.add_argument("--chosen-weight", type=int, default=100); q.add_argument("--filler-weight", type=int, default=1)
    q.add_argument("--no-simulate", action="store_true"); q.add_argument("--dry-run", action="store_true")
    live_parser("live-restore", cmd_live_restore)
    p = sp.add_parser("eac", help="檢查 Easy Anti-Cheat 是否正在執行（不碰觸遊戲程序）"); p.set_defaults(fn=cmd_eac)
    a = ap.parse_args(argv)
    if a.cmd == "force" and not a.dry_run and not a.out:
        ap.error("force 需要 --out（或使用 --dry-run）")
    from nrrelic.live import LiveError
    writes = a.cmd in ("import", "set", "live-force", "live-restore") or (a.cmd == "force" and not a.dry_run)
    if writes:
        from nrrelic.disclaimer import WRITE_WARNING
        print(f"⚠ {WRITE_WARNING}", file=sys.stderr)
    try:
        a.fn(a)
    except (LiveError, RegulationError, ParamError, ValueError, OSError) as e:
        sys.exit(f"錯誤: {e}")


if __name__ == "__main__":
    main()
