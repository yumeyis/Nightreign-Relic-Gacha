#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Generate docs/relic-list.md (EN / 繁中 / 简中) from data/relics.json + data/effects.json."""
import json
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = json.loads((ROOT / "data/relics.json").read_text(encoding="utf-8"))
E = {e["id"]: e for e in json.loads((ROOT / "data/effects.json").read_text(encoding="utf-8"))}
SIZE = {1: "細膩 Delicate", 2: "端正 Polished", 3: "遼闊 Grand"}


def cell(s):
    return (s or "").replace("|", "\\|")


def eff_table(effs, title, note=""):
    out = [f"### {title}（{len(effs)} 條）", ""]
    if note:
        out += [note, ""]
    out += ["| ID | 繁體中文 | English | 简体中文 | compatibilityId | sortId |",
            "|---:|---|---|---|---:|---:|"]
    for e in sorted(effs, key=lambda e: (e["sortId"], e["id"])):
        out.append(f"| {e['id']} | {cell(e['name_zh_tw'])} | {cell(e['name_en'])} | {cell(e['name_zh_cn'])} "
                   f"| {e['compatibilityId']} | {e['sortId']} |")
    return out + [""]


lines = ["# 黑夜君臨 遺物與詞條清單（EN / 繁中 / 简中）", "",
         "> 由 `tools/build_list_md.py` 自動產生，請勿手改。資料版本：Regulation 1.03.4（≡ 1.03.5，遺物 param 相同）+ DLC「The Forsaken Hollows」。",
         "> 完整欄位見 `data/relics.json`、`data/effects.json`（CSV 版本可用 Excel 開啟）。", ""]

# ---- 1. generic scene relics ------------------------------------------------------------------
lines += ["## 1. 一般遺物（隨機詞條）", "",
          "顏色 × 尺寸共 12 種；深夜遺物另有 12 種。尺寸 = 詞條數。", "",
          "| 類型 | 顏色 | 尺寸 | 繁體中文 | English | 简体中文 |", "|---|---|---|---|---|---|"]
seen = set()
for grp, label in (("reward", "一般"), ("deep_103", "深夜")):
    for r in sorted((r for r in R if r["group"] == grp), key=lambda r: (r["color"], r["slots"])):
        k = (grp, r["color"], r["slots"])
        if k in seen:
            continue
        seen.add(k)
        lines.append(f"| {label} | {r['color_zh']} {r['color_en']} | {SIZE[r['slots']]} | "
                     f"{r['name_zh_tw']} | {r['name_en'].strip()} | {r['name_zh_cn']} |")
lines.append("")

# ---- 2. unique relics -----------------------------------------------------------------------------
lines += ["## 2. 唯一遺物（固定詞條）", "",
          "同名遺物可能有多個 ID（不同取得途徑）；名稱與固定詞條皆相同者合併為一列。", "",
          "| ID | 繁體中文 | English | 简体中文 | 顏色 | 固定詞條（繁中） |", "|---|---|---|---|---|---|"]
uniq = OrderedDict()
for r in sorted((r for r in R if r["group"] == "unique"), key=lambda r: r["id"]):
    uniq.setdefault((r["name_en"], tuple(r["fixedEffects"] or [])), []).append(r)
for _, rs in uniq.items():
    r = rs[0]
    ids = ", ".join(str(x["id"]) for x in rs)
    fx = "<br>".join(cell(E[i]["name_zh_tw"]) if i in E else str(i) for i in (r["fixedEffects"] or []))
    lines.append(f"| {ids} | {r['name_zh_tw']} | {r['name_en']} | {r['name_zh_cn']} | {r['color_zh']} | {fx} |")
lines.append("")

# ---- 3. effects --------------------------------------------------------------------------------------
lines += ["## 3. 詞條清單", "",
          "表格依遊戲內實際排列順序（`sortId` 升序，同值再依 `ID` 升序）排列。", ""]
eff = list(E.values())
lines += eff_table([e for e in eff if "normal" in e["pools"]], "3.1 一般遺物可抽詞條（現行池，含 DLC）",
                   "其中 `normal_102`（1.02 舊池）為此表子集，共 "
                   f"{sum(1 for e in eff if 'normal_102' in e['pools'])} 條。")
lines += eff_table([e for e in eff if e["needsCurse"]], "3.2 深夜遺物：必須搭配負面詞條的正面詞條（A 池）")
lines += eff_table([e for e in eff if ("deepB" in e["pools"] or "deepC" in e["pools"]) and "normal" not in e["pools"]],
                   "3.3 深夜遺物專屬、不需負面詞條的正面詞條（B/C 池，不在一般池中）")
lines += eff_table([e for e in eff if e["isCurse"]], "3.4 負面詞條（詛咒，池 3000000）")

(ROOT / "docs/relic-list.md").write_text("\n".join(lines), encoding="utf-8")
print("wrote docs/relic-list.md", len(lines), "lines")
