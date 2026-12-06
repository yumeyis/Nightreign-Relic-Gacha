#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Build relic / effect / pool data (EN, zh-TW, zh-CN) from the raw game param dumps.

Input : data/raw/Param/*.csv, data/raw/Text/{en_US,zh_TW,zh_CN}/*.fmg.xml
Output: data/relics.json, data/relics.csv, data/effects.json, data/effects.csv, data/pools.json

Field-name note: the raw CSV uses an older paramdef. Its column `overrideEffectId`
is the field current Smithbox calls `effectSortId` (the sort key). Here it is exported as `sortId`.
"""
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nrrelic.categories import classify  # noqa: E402

RAW = ROOT / "data" / "raw"
OUT = ROOT / "data"
LANGS = {"en": "en_US", "zh_tw": "zh_TW", "zh_cn": "zh_CN"}
EMPTY = (-1, 0, 4294967295)

COLORS = {0: ("Burning", "火燃", "red"), 1: ("Drizzly", "水滴", "blue"),
          2: ("Luminous", "光耀", "yellow"), 3: ("Tranquil", "幽靜", "green")}
HEROES = ["Wylder", "Guardian", "Ironeye", "Duchess", "Raider",
          "Revenant", "Recluse", "Executor", "Scholar", "Undertaker"]

# Relic ID ranges (from alfizari/Elden-Ring-Nightreign-Save-Editor globals.RELIC_GROUPS)
GROUPS = [
    ("store_102", 100, 199, "商店（1.02 舊池）"),
    ("store_103", 200, 299, "商店（1.03 現行池）"),
    ("unique", 1000, 2100, "唯一/固定詞條遺物"),
    ("unique", 10000, 19999, "唯一/固定詞條遺物"),
    ("illegal", 20000, 30035, "未使用/作弊器常用 ID（非法）"),
    ("reward", 1000000, 1009999, "對局獎勵（隨機）"),
    ("deep_102", 2000000, 2009999, "深夜遺物（1.02）"),
    ("deep_103", 2010000, 2019999, "深夜遺物（1.03/DLC）"),
]

# Roll tables used by randomly generated relics
NORMAL_103 = [110, 210, 310] + [1000000 + k * 1000 + j for k in range(10) for j in range(3)]
NORMAL_102 = [100, 200, 300]
DEEP_A, DEEP_B, DEEP_C, CURSE = 2000000, 2100000, 2200000, 3000000


def read_csv(name):
    with open(RAW / "Param" / f"{name}.csv", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def read_fmg(lang, base):
    out = {}
    for suffix in ("", "_dlc01"):  # dlc01 overrides base
        p = RAW / "Text" / lang / f"{base}{suffix}.fmg.xml"
        s = p.read_text(encoding="utf-8-sig")
        for m in re.finditer(r'<text id="(\d+)">(.*?)</text>', s, re.S):
            t = m.group(2).strip()
            if t and t != "%null%":
                out[int(m.group(1))] = re.sub(r"\s*\n[\s\u3000]*", " ", t)  # flatten line breaks
    return out


def group_of(rid):
    for key, lo, hi, label in GROUPS:
        if lo <= rid <= hi:
            return key, label
    return "other", "其他"


def main():
    eff_text = {k: read_fmg(v, "AttachEffectName") for k, v in LANGS.items()}
    relic_text = {k: read_fmg(v, "AntiqueName") for k, v in LANGS.items()}

    # ---- roll tables -------------------------------------------------------
    tables = defaultdict(list)
    for r in read_csv("AttachEffectTableParam"):
        tables[int(r["ID"])].append({
            "effectId": int(r["attachEffectId"]),
            "weight": int(r["chanceWeight"]),
            "weightDlc": int(r["chanceWeight_dlc"]),
        })

    def eff_weight(e, dlc=True):
        return e["weightDlc"] if (dlc and e["weightDlc"] != -1) else e["weight"]

    def rollable(tid, dlc=True):
        return {e["effectId"]: eff_weight(e, dlc) for e in tables.get(tid, []) if eff_weight(e, dlc) > 0}

    # ---- relics ------------------------------------------------------------
    relics = []
    used_tables = set()
    for r in read_csv("EquipParamAntique"):
        rid = int(r["ID"])
        if rid < 100:  # test/placeholder rows ("Antique", Murk, Sovereign Sigil ...), not real relics
            continue
        names = {k: relic_text[k].get(rid) for k in LANGS}
        if not names["en"]:
            continue
        color = int(r["relicColor"])
        tabs = [int(r[f"attachEffectTableId_{i}"]) for i in (1, 2, 3)]
        curses = [int(r[f"attachEffectTableId_curse{i}"]) for i in (1, 2, 3)]
        used_tables.update(t for t in tabs + curses if t != -1)
        gkey, glabel = group_of(rid)
        fixed = None
        if gkey == "unique" or gkey == "other":
            # unique relics: each slot table holds exactly one rollable effect
            fx = [list(rollable(t)) for t in tabs if t != -1]
            if fx and all(len(x) == 1 for x in fx):
                fixed = [x[0] for x in fx]
        relics.append({
            "id": rid,
            "name_en": names["en"], "name_zh_tw": names["zh_tw"], "name_zh_cn": names["zh_cn"],
            "group": gkey, "groupLabel": glabel,
            "color": color,
            "color_en": COLORS.get(color, ("?",))[0], "color_zh": COLORS.get(color, ("", "?"))[1],
            "isDeep": r["isDeepRelic"] == "1",
            "slots": sum(1 for t in tabs if t != -1),
            "curseSlots": sum(1 for t in curses if t != -1),
            "effectTables": tabs, "curseTables": curses,
            "fixedEffects": fixed,
            "sortGroupId": int(r["sortGroupId"]), "iconId": int(r["iconId"]),
            "isSalable": r["isSalable"] != "0",
        })

    # ---- effects -----------------------------------------------------------
    pool_sets = {
        "normal": set(rollable(110)),           # 1.03 + DLC (same set as reward tables 100x00y)
        "normal_102": set(rollable(100)),       # 1.02 / old pool
        "deepA": set(rollable(DEEP_A)),          # needs a curse
        "deepB": set(rollable(DEEP_B)),
        "deepC": set(rollable(DEEP_C)),
        "curse": set(rollable(CURSE)),
    }
    in_any_table = {e["effectId"] for t in used_tables for e in tables[t]}

    effects = []
    for r in read_csv("AttachEffectParam"):
        eid = int(r["ID"])
        if eid not in in_any_table:
            continue
        tid = int(r["attachTextId"])
        names = {k: eff_text[k].get(tid) for k in LANGS}
        pools = [k for k, s in pool_sets.items() if eid in s]
        deep_free = eid in pool_sets["deepB"] or eid in pool_sets["deepC"]
        effects.append({
            "id": eid,
            "name_en": names["en"], "name_zh_tw": names["zh_tw"], "name_zh_cn": names["zh_cn"],
            "compatibilityId": int(r["compatibilityId"]),
            "sortId": int(r["overrideEffectId"]),          # = effectSortId in current Smithbox
            "exclusivityId": int(r["exclusivityId"]),        # non-stacking group across equipped relics
            "overrideBaseEffectId": int(r["overrideBaseEffectId"]),
            "isCurse": eid in pool_sets["curse"],
            "needsCurse": eid in pool_sets["deepA"] and not deep_free,
            "pools": pools,
            "heroes": [h for h in HEROES if r.get(f"allow{h}") == "1"],
            "categories": classify(names["zh_tw"], not pools, eid in pool_sets["curse"]),   # see nrrelic/categories.py
        })
    effects.sort(key=lambda e: e["id"])

    # ---- pools ---------------------------------------------------------------
    pools_out = {str(t): [e for e in tables[t]] for t in sorted(used_tables)}

    # ---- vessels (AntiqueStandParam; heroType: 1-10 = HEROES, 11 = every Nightfarer, Smithbox enum HERO_VESSEL) --
    vessels = []
    for r in read_csv("AntiqueStandParam"):
        ht = int(r["heroType"])
        if not 1 <= ht <= 11:
            continue
        vessels.append({
            "id": int(r["ID"]),
            "hero": HEROES[ht - 1] if ht <= 10 else "",     # "" = usable by every Nightfarer
            "slots": [int(r[f"relicSlot{i}"]) for i in (1, 2, 3)],          # 0-3 = relicColor, 4 = any (inferred)
            "deepSlots": [int(r[f"deepRelicSlot{i}"]) for i in (1, 2, 3)],
            "unlockFlag": int(r["unlockFlag"]),
        })
    vessels.sort(key=lambda v: (v["hero"] == "", v["id"]))

    # ---- write -----------------------------------------------------------------
    (OUT / "vessels.json").write_text(json.dumps(vessels, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "relics.json").write_text(json.dumps(relics, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "effects.json").write_text(json.dumps(effects, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "pools.json").write_text(json.dumps(pools_out, ensure_ascii=False), encoding="utf-8")

    with open(OUT / "relics.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "name_en", "name_zh_tw", "name_zh_cn", "group", "color_en", "color_zh",
                    "isDeep", "slots", "curseSlots", "fixedEffects"])
        for x in relics:
            w.writerow([x["id"], x["name_en"], x["name_zh_tw"], x["name_zh_cn"], x["groupLabel"],
                        x["color_en"], x["color_zh"], int(x["isDeep"]), x["slots"], x["curseSlots"],
                        " ".join(map(str, x["fixedEffects"] or []))])
    with open(OUT / "effects.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "name_en", "name_zh_tw", "name_zh_cn", "compatibilityId", "sortId",
                    "exclusivityId", "isCurse", "needsCurse", "pools", "heroes", "categories"])
        for x in effects:
            w.writerow([x["id"], x["name_en"], x["name_zh_tw"], x["name_zh_cn"], x["compatibilityId"],
                        x["sortId"], x["exclusivityId"], int(x["isCurse"]), int(x["needsCurse"]),
                        " ".join(x["pools"]), " ".join(x["heroes"]) if len(x["heroes"]) < 10 else "All",
                        " ".join(x["categories"])])

    print(f"relics: {len(relics)}  effects: {len(effects)}  tables: {len(pools_out)}")
    for k, s in pool_sets.items():
        print(f"  pool {k}: {len(s)}")


if __name__ == "__main__":
    main()
