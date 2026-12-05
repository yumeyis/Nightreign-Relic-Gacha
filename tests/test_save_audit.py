# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from nrrelic import savefile as sf
from nrrelic import service as svc_mod
from nrrelic.audit import audit_relic, audit_save, load_relic_index
from nrrelic.rules import load_effect_index
from nrrelic.savefile import SaveRelic
from tests.save_fixture import build_save, slot_plain

RIDX = load_relic_index()
EIDX = load_effect_index()

NORMAL3 = [7010500, 7080000, 6630000]          # sortId 1 / 10 / 100, distinct compat; 6630000 is 1.03-only
A_EFF, B1, B2 = 6001400, 6003000, 6003100     # deep: A pool (needs curse), B+C pool, B+C pool; all sortId 1000
CURSE = 6820000


def issues(relic_id, effects=(), curses=()):
    r = SaveRelic(0xC0000001, relic_id, (list(effects) + [-1] * 3)[:3], (list(curses) + [-1] * 3)[:3])
    return audit_relic(r, RIDX, EIDX)


def msgs(res):
    return " | ".join(i["msg"] for i in res)


class SaveFileTest(unittest.TestCase):
    def _write(self, data: bytes) -> Path:
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name) / "NR0000.sl2"
        p.write_bytes(data)
        return p

    def test_roundtrip(self):
        relics = [(1000002, NORMAL3, ()), (2010002, [A_EFF, B1, B2], [CURSE])]
        data = build_save({0: slot_plain(relics, name="夜行者", leftovers=[(20000, [7000000], ())], favorites=[1]),
                           3: slot_plain([(2070, [7006600, 7006700, 7006500], ())], name="Second")})
        save = sf.read_save(self._write(data))
        self.assertEqual([s.index for s in save.slots], [0, 3])
        s0 = save.slots[0]
        self.assertEqual(s0.name, "夜行者")
        self.assertTrue(s0.checksum_ok)
        self.assertEqual(s0.leftovers, 1)                    # the 20000 record is not in the inventory
        self.assertEqual([r.relic_id for r in s0.relics], [1000002, 2010002])
        self.assertEqual(s0.relics[0].effects, NORMAL3)
        self.assertEqual(s0.relics[1].curses, [CURSE, -1, -1])
        self.assertEqual([r.favorite for r in s0.relics], [False, True])

    def test_weapon_record_80_bytes(self):
        data = build_save({0: slot_plain([(1000002, NORMAL3, ())], weapon=80)})
        save = sf.read_save(self._write(data))
        self.assertEqual([r.relic_id for r in save.slots[0].relics], [1000002])

    def test_rejects_non_save(self):
        with self.assertRaises(sf.SaveError):
            sf.read_save(self._write(b"DCX\0" + b"\0" * 100))

    def test_service_audit(self):
        data = build_save({0: slot_plain([(1000002, NORMAL3, ()), (1000002, list(reversed(NORMAL3)), ()),
                                          (1180, [7010500, 7000301, 7000401], ()),
                                          (1180, [7010500, 7000301, 7000401], ())])})
        p = self._write(data)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(svc_mod, "SETTINGS", Path(d) / "settings.json"):
            svc = svc_mod.RelicService()
            res = svc.audit_save(str(p))
            self.assertEqual(json.loads(Path(d, "settings.json").read_text(encoding="utf-8"))["save"], str(p))
        self.assertEqual((res["total"], res["bad"]), (4, 3))     # wrong order + 2 duplicate uniques
        st = [r["status"] for r in res["slots"][0]["relics"]]
        self.assertEqual(st, ["ok", "bad", "bad", "bad"])
        self.assertIn("唯一遺物重複持有 2 件", msgs(res["slots"][0]["relics"][2]["issues"]))
        with self.assertRaises(svc_mod.ServiceError):
            svc.audit_save(str(p) + ".missing")


class AuditRuleTest(unittest.TestCase):
    def test_legal(self):
        self.assertEqual(issues(1000002, NORMAL3), [])
        self.assertEqual(issues(2010002, [A_EFF, B1, B2], [CURSE]), [])
        self.assertEqual(issues(1180, [7000401, 7010500, 7000301]), [])     # unique: compared as a set

    def test_relic_id(self):
        self.assertIn("不是遊戲會發放的遺物", msgs(issues(6000000, [7000000])))
        self.assertIn("收藏紀錄用", msgs(issues(20000, [7000000])))

    def test_normal_rules(self):
        self.assertIn("順序錯誤", msgs(issues(1000002, list(reversed(NORMAL3)))))
        self.assertIn("與遺物尺寸不符", msgs(issues(1000002, NORMAL3[:2])))
        self.assertIn("1.02 舊池", msgs(issues(102, NORMAL3)))                  # 6630000 is not in table 100
        self.assertIn("不在一般遺物詞條池", msgs(issues(1000000, [10000])))
        self.assertIn("一般遺物不會有負面詞條", msgs(issues(1000000, [7010500], [CURSE])))
        self.assertIn("詞條重複", msgs(issues(1000001, [7010500, 7010500])))
        self.assertIn("空槽只能在最後", msgs(issues(1000001, [7010500, -1, 7080000])))
        self.assertIn("未知詞條", msgs(issues(1000000, [999])))

    def test_compat(self):
        a, b = [i for i, e in EIDX.items() if e["compatibilityId"] == 7000000 and "normal" in e["pools"]][:2]
        self.assertIn("互斥組 7000000", msgs(issues(1000001, sorted([a, b]))))

    def test_deep_rows(self):
        self.assertIn("必須搭配負面詞條", msgs(issues(2010002, [A_EFF, B1, B2])))
        self.assertIn("不是 A 池詞條", msgs(issues(2010002, [A_EFF, B1, B2], [CURSE, CURSE + 100])))
        self.assertIn("沒有正面詞條，卻有負面詞條", msgs(issues(2010000, [A_EFF], [CURSE, -1, 6820100])))
        self.assertIn("負面詞條出現在正面欄位", msgs(issues(2010000, [CURSE])))

    def test_deep_version_hint_is_warning(self):
        c_only = next(i for i, e in EIDX.items() if {"deepA", "deepB", "deepC"} & set(e["pools"]) == {"deepC"})
        res = issues(2000000, [c_only])                  # a 1.02 deep relic with a C-only effect
        self.assertTrue(res and all(i["level"] == "warn" for i in res), res)

    def test_unique(self):
        self.assertIn("固定詞條被修改", msgs(issues(1180, [7010500, 7000301, 7000001])))
        self.assertIn("唯一遺物不會有負面詞條", msgs(issues(1180, [7010500, 7000301, 7000401], [CURSE])))

    def test_duplicate_2070_is_warning(self):
        save = sf.SaveFile(Path("x"), [sf.SaveSlot(0, "a", [
            SaveRelic(0xC0000001, 2070, [7006600, 7006700, 7006500], [-1] * 3),
            SaveRelic(0xC0000002, 2070, [7006600, 7006700, 7006500], [-1] * 3)])])
        res = audit_save(save, RIDX, EIDX)
        self.assertEqual((res["bad"], res["warn"]), (0, 2))


if __name__ == "__main__":
    unittest.main()
