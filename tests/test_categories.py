# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Effect categories (picker filter): every effect is classified, data/effects.json matches the classifier, and
the entries captured from the in-game filter all exist in our effect data."""
import unittest

from nrrelic.categories import _LISTED, CATEGORIES, GROUPS, KEYS, base_name, classify
from nrrelic.rules import load_effect_index


class CategoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx = load_effect_index()

    def test_data_is_current(self):
        for e in self.idx.values():          # rerun tools/build_data.py after changing nrrelic/categories.py
            self.assertEqual(e["categories"], classify(e["name_zh_tw"], not e["pools"], e["isCurse"]), e["id"])

    def test_every_effect_has_a_tab(self):
        tabs = set(KEYS) - {"unique"}
        for e in self.idx.values():
            self.assertTrue(tabs & set(e["categories"]), f"{e['id']} {e['name_zh_tw']} has no category")

    def test_every_category_is_used_and_unique(self):
        used = {c for e in self.idx.values() for c in e["categories"]}
        self.assertEqual(used, set(KEYS))
        self.assertEqual(len(KEYS), len(set(KEYS)))
        self.assertEqual(len(CATEGORIES), sum(len(items) for _, items in GROUPS))

    def test_listed_names_exist(self):
        names = {base_name(e["name_zh_tw"]) for e in self.idx.values()}
        for key, listed in _LISTED.items():
            self.assertIn(key, KEYS)
            for n in listed:
                self.assertIn(n, names, f"{key}: {n} matches no effect (text changed?)")
        flat = [n for listed in _LISTED.values() for n in listed]
        self.assertEqual(len(flat), len(set(flat)), "an entry is listed under two tabs")

    def test_examples(self):
        cases = {
            "力氣＋３": ["attributes"], "每次打倒大教堂的強敵，能提升ＨＰ上限": ["attributes"],
            "強化魔法": ["attack"], "強化致命一擊": ["attack"], "減少ＦＰ消耗": ["restoration"],
            "強化輝劍的魔法": ["sorcery"], "強化龍饗的禱告": ["incantation"],
            "對陷入中毒的敵人，能強化攻擊＋１": ["action"], "【追蹤者】技藝的使用次數＋１": ["character"],
            "以大曲劍攻擊時，恢復ＨＰ": ["weapon", "weapon:curved_greatsword"],
            "裝備三把以上類別為曲劍的武器，能提升攻擊力": ["weapon", "weapon:curved_sword"],
            "出擊時，武器戰技改為「落雷」 ※僅限能使用的武器類別": ["start_skill"],
            "出擊時，武器禱告改為「龍焰」 ※僅限能使用的武器類別": ["start_spell"],
            "出擊時的武器，附加火屬性攻擊力": ["start_imbue"], "出擊時，會持有「火焰壺」": ["start_item"],
            "出擊時，會持有「紅泡狀露滴」": ["start_tear"], "能顯示地圖上隱藏寶藏的位置": ["environment"],
        }
        for name, want in cases.items():
            self.assertEqual(classify(name, False), want, name)
        self.assertEqual(classify("持續恢復ＨＰ", True), ["restoration", "unique"])
        self.assertEqual(classify("降低力氣、智力", False, True), ["demerit_attributes"])
        self.assertEqual(classify("連續閃避時，降低減傷率", False, True), ["demerit_negation"])
        self.assertEqual(classify("減少獲得的盧恩", False, True), ["demerit_action"])


if __name__ == "__main__":
    unittest.main()
