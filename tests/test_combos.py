# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Relic combinations (nrrelic/combos.py) and their RelicService API: model, vessel rules, matching against a save,
effect summary, persistence, import / export. Never touches a save file."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import nrrelic.service as svc
from nrrelic import combos as cb
from nrrelic.audit import load_relic_index
from nrrelic.rules import load_effect_index
from tests.save_fixture import build_save, handle_of, loadout_block, slot_plain

RIDX = load_relic_index()
EIDX = load_effect_index()
VESSELS = cb.load_vessels()

# legal relics (see tests/test_save_audit.py for the audit itself)
A = (1000002, [7010500, 7080000, 6630000], [])      # red, 3 effects, 7010500 = Wylder only
B = (1000000, [7120000], [])                         # red, 1 effect, exclusivityId 100
C = (1000000, [7120100], [])                         # red, 1 effect, exclusivityId 100
D = (2010000, [6003000], [])                         # red deep relic, 1 effect


def slot(r):
    return cb.make_slot(r[0], r[1], r[2])


def owned_rows(*relics):
    return [{"sig": cb.relic_sig(rid, e, c)} for rid, e, c in relics]


class ModelTests(unittest.TestCase):
    def test_vessels(self):
        self.assertEqual(len(VESSELS), 74)
        self.assertEqual(VESSELS[1000], {"id": 1000, "hero": "Wylder", "slots": [0, 0, 1], "deepSlots": [0, 0, 1],
                                         "unlockFlag": 0})
        self.assertEqual(VESSELS[10000]["hero"], "Undertaker")
        self.assertEqual({v["hero"] for k, v in VESSELS.items() if k >= 19000}, {""})     # grails: everyone
        self.assertEqual(sum(4 in v["slots"] + v["deepSlots"] for v in VESSELS.values()), 20)

    def test_sig_and_sanitize(self):
        self.assertEqual(cb.relic_sig(5, [1, 0xFFFFFFFF], []), "5:1,-1,-1:-1,-1,-1")
        self.assertEqual(cb.relic_sig(5, [1, -1, -1], [-1, -1, -1]), cb.relic_sig(5, [1], []))
        raw = {"id": "x", "name": "  Build  ", "hero": "Nobody", "vessel": 2001, "note": 7,
               "normal": [{"relic": "102", "effects": ["7000000", None]}, "junk", {"relic": 0}],
               "deep": "nope"}
        c = cb.sanitize_combo(raw, VESSELS)
        self.assertEqual(c["name"], "Build")
        self.assertEqual(c["hero"], "Guardian")                  # taken from the vessel
        self.assertEqual(c["note"], "7")
        self.assertEqual(c["normal"], [{"relic": 102, "effects": [7000000, -1, -1], "curses": [-1, -1, -1]}, None, None])
        self.assertEqual(c["deep"], [None, None, None])
        self.assertIsNone(cb.sanitize_combo({"name": ""}, VESSELS))
        self.assertIsNone(cb.sanitize_combo({"name": "x", "vessel": 99}, VESSELS)["vessel"])
        two = cb.sanitize_combos([{"id": "a", "name": "1"}, {"id": "a", "name": "2"}, 3], VESSELS)
        self.assertEqual(len(two), 2)
        self.assertNotEqual(two[0]["id"], two[1]["id"])

    def test_slot_rules(self):
        v = VESSELS[1002]                                    # normal [red, yellow, any], deep [red, blue, green]
        red, deep = RIDX[A[0]], RIDX[D[0]]
        self.assertTrue(cb.slot_fits(v, "normal", 0, red))
        self.assertFalse(cb.slot_fits(v, "normal", 1, red))
        self.assertTrue(cb.slot_fits(v, "normal", 2, red))  # color 4 = any (inferred)
        self.assertFalse(cb.slot_fits(v, "deep", 0, red))   # normal relic in a deep slot
        self.assertTrue(cb.slot_fits(v, "deep", 0, deep))
        self.assertTrue(cb.slot_fits(None, "normal", 1, red))
        c = cb.new_combo("x", vessel=1002)
        self.assertEqual(cb.free_slot(c, red, VESSELS), ("normal", 0))
        c["normal"][0] = slot(A)
        self.assertEqual(cb.free_slot(c, red, VESSELS), ("normal", 2))
        c["normal"][2] = slot(A)
        self.assertIsNone(cb.free_slot(c, red, VESSELS))
        self.assertEqual([(k, i) for _c, k, i in cb.uses([c], cb.slot_sig(slot(A)))], [("normal", 0), ("normal", 2)])


class EvaluateTests(unittest.TestCase):
    def ev(self, combo, owned=None):
        return cb.evaluate(cb.sanitize_combo(combo, VESSELS), owned, RIDX, EIDX, VESSELS)

    def test_legal_combo_owned_and_summary(self):
        c = cb.new_combo("Wylder", vessel=1000)
        c["normal"] = [slot(A), slot(B), None]
        c["deep"] = [slot(D), None, None]
        r = self.ev(c, owned_rows(A, B, D))
        self.assertEqual((r["filled"], r["owned"], r["missing"]), (3, 3, 0))
        self.assertEqual(r["issues"], [])
        self.assertEqual(r["slots"]["normal"][0]["status"], "owned")
        self.assertEqual(r["slots"]["normal"][2], {"empty": True, "slotColor": 1})
        self.assertEqual(r["slots"]["normal"][0]["issues"], [])
        self.assertEqual({e["id"] for e in r["effects"]}, {7010500, 7080000, 6630000, 7120000, 6003000})
        self.assertFalse(any(e["inactive"] for e in r["effects"]))
        # no save: status only
        self.assertEqual(self.ev(c)["slots"]["deep"][0]["status"], "nosave")

    def test_copies_are_matched_by_content(self):
        c = cb.new_combo("x")
        c["normal"] = [slot(A), slot(A), slot(B)]
        r = self.ev(c, owned_rows(A, C))
        self.assertEqual((r["owned"], r["missing"]), (1, 2))
        self.assertEqual([s["status"] for s in r["slots"]["normal"]], ["owned", "missing", "missing"])
        self.assertTrue(any("缺少 2 件" in x["msg"] for x in r["issues"]))
        self.assertTrue(any("尚未選擇容器" in x["msg"] for x in r["issues"]))

    def test_slot_errors(self):
        c = cb.new_combo("x", vessel=1006)                    # normal [green, green, yellow], deep [red, green, any]
        c["normal"] = [slot(A), None, slot(D)]
        c["deep"] = [slot(B), None, None]
        r = self.ev(c)
        msgs = {i: [x["msg"] for x in s.get("issues", [])] for i, s in enumerate(r["slots"]["normal"])}
        self.assertTrue(any("顏色不符" in m for m in msgs[0]))
        self.assertTrue(any("深夜遺物只能放深夜槽" in m for m in msgs[2]))
        self.assertTrue(any("一般遺物只能放一般槽" in x["msg"] for x in r["slots"]["deep"][0]["issues"]))
        self.assertEqual(r["issues"][0]["level"], "error")
        # an illegal relic carries its audit issues; a repeated unique relic is an error
        c = cb.new_combo("x")
        c["normal"] = [cb.make_slot(1000002, [6630000, 7080000, 7010500], []), cb.make_slot(1520, [], []),
                       cb.make_slot(1520, [], [])]
        r = self.ev(c)
        self.assertTrue(any("順序錯誤" in x["msg"] for x in r["slots"]["normal"][0]["issues"]))
        self.assertTrue(any("放了兩次" in x["msg"] for x in r["slots"]["normal"][2]["issues"]))
        self.assertTrue(any("不存在" in x["msg"] for x in self.ev({"name": "x", "normal": [{"relic": 99}]})["slots"]["normal"][0]["issues"]))

    def test_inactive_effects(self):
        c = cb.new_combo("x", hero="Guardian")
        c["normal"] = [slot(A), slot(B), slot(C)]
        eff = {e["id"]: e for e in self.ev(c)["effects"]}
        self.assertTrue(eff[7010500]["inactive"])                       # Wylder-only effect on Guardian
        self.assertIn("無效", eff[7010500]["note"])
        self.assertFalse(eff[7120000]["inactive"])                      # first of exclusivityId 100 applies
        self.assertTrue(eff[7120100]["inactive"])
        self.assertIn("不可疊加", eff[7120100]["note"])
        c["normal"] = [slot(B), slot(B), None]
        eff = {e["id"]: e for e in self.ev(c)["effects"]}
        self.assertEqual(eff[7120000]["count"], 2)
        self.assertIn("只算一次", eff[7120000]["note"])
        c["hero"] = ""
        self.assertFalse({e["id"]: e for e in self.ev({**c, "normal": [slot(A), None, None]})["effects"]}[7010500]["inactive"])


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        (self.d / "settings.json").write_text('{"language": "zh_tw"}')
        patches = [mock.patch.object(svc, "SETTINGS", self.d / "settings.json"),
                   mock.patch.object(svc, "COMBOS", self.d / "combos.json"),
                   mock.patch("nrrelic.backup.detect_regulation", return_value=[])]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.app = svc.RelicService()

    def tearDown(self):
        self.tmp.cleanup()

    def test_crud_persists(self):
        self.assertEqual(self.app.combos(), [])
        c = self.app.save_combo({"name": "One", "vessel": 1000, "normal": [slot(A)]})
        self.assertEqual(c["hero"], "Wylder")
        c2 = self.app.save_combo({**c, "name": "One!"})
        self.assertEqual(c2["id"], c["id"])
        doc = json.loads((self.d / "combos.json").read_text(encoding="utf-8"))
        self.assertEqual((doc["app"], doc["schema"], [x["name"] for x in doc["combos"]]), (cb.APP_TAG, 1, ["One!"]))
        self.assertEqual(svc.RelicService().combos()[0]["normal"][0], slot(A))     # reloaded from disk
        with self.assertRaises(svc.ServiceError):
            self.app.save_combo({"name": " "})
        self.app.delete_combo(c["id"])
        self.assertEqual(self.app.combos(), [])
        self.assertIn("combos", self.app.init())

    def test_export_import(self):
        a = self.app.save_combo({"name": "A", "normal": [slot(A)]})
        self.app.save_combo({"name": "B"})
        out = self.d / "share.json"
        doc = self.app.export_combos([a["id"]], str(out))
        self.assertEqual([x["name"] for x in doc["combos"]], ["A"])
        res = self.app.import_combos(path=str(out))
        self.assertEqual(len(res["added"]), 1)
        names = [c["name"] for c in self.app.combos()]
        self.assertEqual(names, ["A", "B", "A (2)"])
        self.assertEqual(len({c["id"] for c in self.app.combos()}), 3)            # imports get new IDs
        self.app.import_combos(doc={"name": "Single"})                            # a bare combination works too
        self.app.import_combos(doc=[{"name": "L1"}, {"name": "L2"}])
        self.assertEqual(len(self.app.combos()), 6)
        for bad in ({"app": cb.APP_TAG, "schema": 99, "combos": [{"name": "x"}]}, {"combos": []}, "text", None):
            with self.assertRaises(svc.ServiceError):
                self.app.import_combos(doc=bad)
        (self.d / "broken.json").write_text("{nope")
        with self.assertRaises(svc.ServiceError):
            self.app.import_combos(path=str(self.d / "broken.json"))
        with self.assertRaises(svc.ServiceError):
            self.app.export_combos(["missing"])

    def test_evaluate_against_last_read_save(self):
        save = self.d / "NR0000.sl2"
        save.write_bytes(build_save({1: slot_plain([A, B], name="Tester")}))
        before = save.read_bytes()
        res = self.app.audit_save(str(save))
        rows = res["slots"][0]["relics"]
        self.assertEqual(rows[0]["sig"], cb.relic_sig(*A))
        self.assertEqual(rows[0]["rawEffects"], A[1])
        self.assertEqual((rows[0]["size"], rows[0]["unique"]), (3, False))
        c = {"name": "x", "normal": [slot(A), slot(C), None]}
        r = self.app.evaluate_combo(c, 1)
        self.assertEqual((r["owned"], r["missing"]), (1, 1))
        self.assertEqual(self.app.evaluate_combo(c, 5)["slots"]["normal"][0]["status"], "nosave")
        self.assertEqual(save.read_bytes(), before)                               # read only


if __name__ == "__main__":
    unittest.main()


class SavePresetTests(unittest.TestCase):
    """In-game presets and equipped relics read from the save (synthetic layout, see tests/save_fixture.py)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        (self.d / "settings.json").write_text('{"language": "zh_tw"}')
        for p in (mock.patch.object(svc, "SETTINGS", self.d / "settings.json"),
                  mock.patch.object(svc, "COMBOS", self.d / "combos.json"),
                  mock.patch("nrrelic.backup.detect_regulation", return_value=[])):
            p.start()
            self.addCleanup(p.stop)
        self.app = svc.RelicService()

    def _save(self, loadouts: bytes) -> str:
        path = self.d / "NR0000.sl2"
        path.write_bytes(build_save({0: slot_plain([A, D], name="Tester", loadouts=loadouts)}))
        return str(path)

    def _block(self):
        h0, h1 = handle_of(0), handle_of(1)
        return loadout_block(
            equipped={1: (1000, [h0, 0, 0, h1, 0, 0]), 2: (19001, [0, 0, 0, h1, 0, 0])},
            presets=[(1, "速攻", 1000, [h0, 0, 0, h1, 0, 0]), (2, "Guard", 2000, [h0, 0xC0FFFFFF, 0, 0, 0, 0])])

    def test_parse(self):
        from nrrelic import savefile as sf
        slot = sf.read_save(self._save(self._block())).slots[0]
        self.assertEqual(slot.loadout_note, "")
        self.assertEqual([(p.hero, p.name, p.vessel) for p in slot.presets], [(1, "速攻", 1000), (2, "Guard", 2000)])
        self.assertEqual(slot.presets[0].handles, [handle_of(0), 0, 0, handle_of(1), 0, 0])
        eq = {e.hero: e for e in slot.equipped}
        self.assertEqual(len(eq), 10)
        self.assertEqual((eq[1].vessel, eq[1].handles), (1000, [handle_of(0), 0, 0, handle_of(1), 0, 0]))
        self.assertEqual(eq[2].handles, [0, 0, 0, handle_of(1), 0, 0])       # universal vessel: per-hero copy
        self.assertEqual(eq[3].handles, [0] * 6)

    def test_service(self):
        res = self.app.audit_save(self._save(self._block()))
        pres = res["slots"][0]["presets"]
        self.assertEqual([(c["source"], c["hero"], c["name"]) for c in pres],
                         [("equipped", "Wylder", "目前裝備：追蹤者"), ("equipped", "Guardian", "目前裝備：守護者"),
                          ("preset", "Wylder", "速攻"), ("preset", "Guardian", "Guard")])
        self.assertTrue(all(c["readonly"] for c in pres))
        self.assertTrue(pres[2]["equipped"])
        self.assertFalse(pres[3]["equipped"])
        self.assertEqual(pres[2]["normal"][0], slot(A))
        self.assertEqual(pres[2]["deep"][0], slot(D))
        self.assertEqual((pres[3]["unresolved"], pres[3]["normal"][1]), (1, None))     # handle not owned
        self.assertEqual(self.app.save_presets(0), pres)
        self.assertEqual(self.app.save_presets(5), [])
        self.assertEqual(len(self.app.all_combos(0)), 4)
        ev = self.app.evaluate_combo(pres[2], 0)
        self.assertEqual((ev["owned"], ev["missing"], ev["filled"]), (2, 0, 2))
        self.assertEqual(len(cb.uses(self.app.all_combos(0), cb.relic_sig(*A))), 3)
        # sharing an in-game preset exports a plain combination
        doc = self.app.export_combos([pres[2]["id"]], slot_index=0)
        self.assertEqual(doc["combos"][0]["name"], "速攻")
        self.assertNotIn("readonly", doc["combos"][0])
        with self.assertRaises(svc.ServiceError):
            self.app.export_combos([pres[2]["id"]])                                # no slot: not found
        self.assertEqual(self.app.combos(), [])                                    # nothing stored

    def test_missing_block_is_not_fatal(self):
        res = self.app.audit_save(self._save(b""))
        s = res["slots"][0]
        self.assertEqual((s["total"], s["presets"]), (2, []))
        self.assertIn("marker", s["loadoutNote"])

    def test_audit_uploaded_bytes(self):
        path = self._save(self._block())
        data = Path(path).read_bytes()
        res = self.app.audit_save_data(data, r"C:\\x\\NR0000.sl2")
        self.assertEqual((res["path"], res["uploaded"], res["total"]), ("NR0000.sl2", True, 2))
        self.assertEqual(len(self.app.save_presets(0)), 4)
        self.assertNotIn("save", json.loads((self.d / "settings.json").read_text()))    # not remembered
        self.assertTrue(self.app.reaudit()["uploaded"])
        with self.assertRaises(svc.ServiceError):
            self.app.audit_save_data(b"junk", "x.sl2")
        self.assertFalse(self.app.audit_save(path).get("uploaded"))
        self.assertFalse(self.app.reaudit().get("uploaded"))

