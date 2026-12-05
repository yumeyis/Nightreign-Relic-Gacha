# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Effect categories for the effect picker filter, modeled on the game's relic effect filter.

The game decides a category through AttachEffectParam.attachFilterParamId -> AttachEffectFilterParam ->
AttachEffectFilterSubCategoryParam (Smithbox `PARAM/NR/Defs`; tab names in `Param Row Names/English/
AttachEffectFilterSubCategoryParam.json`). The rows of those params are not in our raw data dump, so:

- `_LISTED`: the entries the in-game filter lists under each "General" tab, captured from the game (zh-TW,
  2026-12-05) — 【確認】.
- `_RULES`: whole families the capture did not spell out (Nightfarer- / armament-specific effects, starting
  armaments and items, sorcery / incantation schools, demerits, a few effects missing from the capture) —
  inferred from the effect name, 【推論】.

tools/build_data.py stores the result as `categories` in data/effects.json; the UIs only read it.
"""
from __future__ import annotations

import re

# Armament types in the game's filter order: (zh-TW name as used in effect names, key suffix)
WEAPON_TYPES: list[tuple[str, str]] = [
    ("短劍", "dagger"), ("直劍", "straight_sword"), ("大劍", "greatsword"), ("特大劍", "colossal_sword"),
    ("刺劍", "thrusting_sword"), ("重刺劍", "heavy_thrusting_sword"), ("曲劍", "curved_sword"),
    ("大曲劍", "curved_greatsword"), ("刀", "katana"), ("雙頭劍", "twinblade"), ("斧", "axe"), ("大斧", "greataxe"),
    ("槌", "hammer"), ("連枷", "flail"), ("大槌", "great_hammer"), ("特大武器", "colossal_weapon"), ("矛", "spear"),
    ("大矛", "great_spear"), ("戟", "halberd"), ("鐮刀", "reaper"), ("軟鞭", "whip"), ("拳頭", "fist"),
    ("鉤爪", "claw"), ("弓", "bow"), ("大弓", "greatbow"), ("弩", "crossbow"), ("弩砲", "ballista"),
    ("小盾", "small_shield"), ("中盾", "medium_shield"), ("大盾", "greatshield"), ("手杖", "staff"),
    ("聖印記", "seal"),
]
_WEAPON_KEY = {zh: f"weapon:{en}" for zh, en in WEAPON_TYPES}

# Filter menu: (group label, [(key, label), ...]) in display order. Labels are zh-TW source strings (i18n.t()).
GROUPS: list[tuple[str, list[tuple[str, str]]]] = [
    ("一般", [
        ("attributes", "能力值"),
        ("attack", "攻擊力"),
        ("skill", "技藝／絕活"),
        ("sorcery", "魔法"),
        ("incantation", "禱告"),
        ("negation", "減傷率"),
        ("resistance", "對異常狀態的抵抗力"),
        ("restoration", "恢復"),
        ("action", "行動"),
        ("start_skill", "出擊時的武器（戰技）"),
        ("start_imbue", "出擊時的武器（附加）"),
        ("start_spell", "出擊時的武器（魔法／禱告）"),
        ("start_item", "出擊時的道具"),
        ("start_tear", "出擊時的道具（結晶露滴）"),
        ("environment", "場地環境"),
        ("team", "隊伍成員"),
    ]),
    ("僅限特定角色／武器", [
        ("character", "僅限特定角色"),
        ("weapon", "僅限特定武器"),
    ]),
    ("武器類別", [(_WEAPON_KEY[zh], zh) for zh, _ in WEAPON_TYPES]),
    ("減益", [
        ("demerit_attributes", "減益（能力值）"),
        ("demerit_negation", "減益（減傷率）"),
        ("demerit_action", "減益（行動）"),
    ]),
    ("其他", [
        ("unique", "專屬遺物"),
    ]),
]
CATEGORIES: list[tuple[str, str]] = [c for _, items in GROUPS for c in items]
KEYS = [k for k, _ in CATEGORIES]

# In-game filter entries per tab (captured from the game). Names are our effect names without the "＋N" suffix.
_LISTED: dict[str, list[str]] = {
    "attributes": [
        "提升ＨＰ上限", "提升ＦＰ上限", "提升精力上限", "生命力", "集中力", "耐力", "力氣", "靈巧", "智力", "信仰",
        "感應", "強韌度", "每次解開魔法師塔的機關，能提升ＦＰ上限", "每次打倒小型要塞的強敵，能增加獲得的盧恩、提升觀察力",
        "每次打倒大教堂的強敵，能提升ＨＰ上限", "每次打倒大型營地的強敵，能提升精力上限", "每次打倒遺跡的強敵，能提升感應",
    ],
    "attack": [
        "提升物理攻擊力", "提升屬性攻擊力", "提升魔力屬性攻擊力", "提升火屬性攻擊力", "提升雷屬性攻擊力", "提升聖屬性攻擊力",
        "提升近戰攻擊力", "提升戰技攻擊力", "強化輕攻擊的第一記攻擊", "連續攻擊時，提升攻擊力", "強化致命一擊", "強化魔法",
        "強化禱告", "強化咆哮與吐息", "提升雙手共持時，造成失去平衡的能力", "提升雙手各持時，造成失去平衡的能力",
        "切換武器時，能提升物理攻擊力", "附加屬性攻擊力時，能提升屬性攻擊力", "受到攻擊時，能提升攻擊力",
        "出現異常狀態量表時，能緩慢提升攻擊力", "每次打倒封印監牢裡的囚犯，能提升攻擊力", "每次打倒黑夜入侵者，能提升攻擊力",
        "強化防禦反擊", "防禦反擊成功時，能依照自己目前的ＨＰ提升傷害", "塗抹油脂類道具時，能額外提升物理攻擊力",
        "提升投擲壺的攻擊力", "提升投擲小刀的攻擊力", "提升使用輝石、重力石道具的攻擊力", "強化調香術",
    ],
    "skill": [
        "縮短技藝的冷卻時間", "自然累積絕活量表", "打倒敵人時，能累積絕活量表", "使出致命一擊時，能累積絕活量表",
        "防禦成功時，能累積絕活量表",
    ],
    "negation": [
        "提升物理減傷率", "提升屬性減傷率", "提升魔力屬性減傷率", "提升火屬性減傷率", "提升雷屬性減傷率", "提升聖屬性減傷率",
        "ＨＰ偏低時，能提升減傷率", "受到損傷並被彈飛時，能提升強韌度與減傷率",
    ],
    "resistance": [
        "提升對中毒的抵抗力", "提升對猩紅腐敗的抵抗力", "提升對出血的抵抗力", "提升對凍傷的抵抗力", "提升對催眠的抵抗力",
        "提升對發狂的抵抗力", "提升對驟死的抵抗力",     # the capture says 瀕死; our text dump says 驟死
        "提升對腐敗的抵抗力",                           # 【推論】 unique-relic only, not in the capture
    ],
    "restoration": [
        "持續恢復ＨＰ", "ＨＰ偏低時，包含周圍我方人物緩慢恢復ＨＰ", "防禦成功時，恢復ＨＰ", "突刺反擊成功時，能恢復ＨＰ",
        "受到損傷的當下，能透過攻擊恢復部分ＨＰ", "食用苔藥等等道具時，能恢復ＨＰ", "周圍陷入腐敗時，持續恢復ＨＰ",
        "提升聖杯瓶恢復量", "減少ＦＰ消耗", "持續恢復ＦＰ", "連續攻擊時，恢復ＦＰ", "引發異常狀態發狂後，能持續恢復ＦＰ",
        "攻擊命中時，能恢復精力", "使出致命一擊時，能提升精力的恢復速度",
        "在圖騰碑石周圍打倒敵人時，能恢復ＨＰ",          # 【推論】 not in the capture
    ],
    "action": [
        "使出致命一擊時，能獲得盧恩", "切換武器時，能附加隨機的屬性攻擊力", "受到損傷時，附加異常狀態腐敗",
        "防禦時，變得容易被敵人攻擊", "透過肢體動作「盤腿坐」，能累積發狂量表", "減傷率降低時，偶爾會讓敵人攻擊失效",
        "對陷入中毒的敵人，能強化攻擊", "對陷入猩紅腐敗的敵人，能強化攻擊", "對陷入凍傷的敵人，能強化攻擊",
        "周圍人物陷入中毒、腐敗時，能提升攻擊力", "周圍人物陷入異常狀態凍傷時，能隱藏自己的身影", "周圍陷入催眠時，提升攻擊力",
        "周圍陷入發狂時，提升攻擊力",
    ],
    "environment": [
        "能顯示地圖上隱藏寶藏的位置", "在出擊期間，減少於商店購物時所需的盧恩", "在出擊期間，大幅減少於商店購物時所需的盧恩",
        "身在圖騰碑石周圍時，能提升強韌度",              # 【推論】 not in the capture
    ],
    "team": [
        "增加自己與我方人物獲得的盧恩", "不包含自己，提升周圍我方人物的精力恢復速度", "使用聖杯瓶時，連同恢復周圍我方人物",
        "打倒敵人時，除了自己恢復周圍我方人物的ＨＰ", "道具效用能擴及我方人物",
    ],
}
_BY_NAME = {name: key for key, names in _LISTED.items() for name in names}

_WEAPONS = "|".join(sorted(_WEAPON_KEY, key=len, reverse=True))      # longest first: 大曲劍 before 曲劍
_WEAPON_RX = re.compile(rf"潛在能力，能比較容易找到(?P<a>.+)$|類別為(?P<b>.+)的武器|^提升(?P<c>{_WEAPONS})的攻擊力|"
                        rf"^以(?P<d>{_WEAPONS})攻擊時")

# 【推論】 families, first match wins (only used when the name is not in _LISTED)
_RULES: list[tuple[str, re.Pattern]] = [(k, re.compile(p)) for k, p in (
    ("character", r"^【"),
    ("start_imbue", r"^出擊時的武器，附加"),
    ("start_skill", r"武器戰技改為"),
    ("start_spell", r"武器(?:魔法|禱告)改為"),
    ("start_tear", r"^出擊時，會持有「[^」]*露滴」"),
    ("start_item", r"^出擊時，會持有"),
    ("sorcery", r"^強化.+的魔法$|^延長魔法、禱告的有效時間"),
    ("incantation", r"^強化.+的禱告$"),
)]
_DEMERIT_RULES: list[tuple[str, re.Pattern]] = [(k, re.compile(p)) for k, p in (
    ("demerit_attributes", r"^降低(?:生命力|力氣|靈巧|智力|信仰)|ＨＰ上限|持續減少ＨＰ|抵抗力"),
    ("demerit_negation", r"減傷率|^受到損傷時，會累積"),
    ("demerit_action", r""),                                    # everything else (runes, flask, Art gauge, …)
)]


def base_name(name: str) -> str:
    return re.sub(r"＋[０-９\d]+$", "", name or "")


def classify(name_zh_tw: str, unique_only: bool, is_curse: bool = False) -> list[str]:
    """Category keys of one effect: its filter tab (armament-specific effects also get their armament type), plus
    "unique" when the effect is only found on fixed-effect relics (no random roll pool). [] = unknown effect."""
    name = base_name(name_zh_tw)
    cats: list[str] = []
    if is_curse:
        cats.append(next(k for k, rx in _DEMERIT_RULES if rx.search(name)))
    elif name in _BY_NAME:
        cats.append(_BY_NAME[name])
    elif m := _WEAPON_RX.search(name):
        cats.append("weapon")
        wtype = next(g for g in m.groups() if g)
        if wtype in _WEAPON_KEY:                                # 火把 (torch) has no armament-type tab
            cats.append(_WEAPON_KEY[wtype])
    elif key := next((k for k, rx in _RULES if rx.search(name)), None):
        cats.append(key)
    if unique_only and not is_curse:
        cats.append("unique")
    return cats
