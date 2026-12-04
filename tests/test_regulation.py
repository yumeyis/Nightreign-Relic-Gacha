# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Run: .venv/bin/python -m unittest discover -s tests -t ."""
import csv
import tempfile
import unittest
from pathlib import Path

from nrrelic.param import AttachEffectTableParam, Param, ParamError
from nrrelic.planner import SelectionError, load_effects, make_plan, simulate
from nrrelic.regulation import BND4, Regulation, RegulationError, dcx_decompress, decrypt
from tests.fixture import ROOT, build_regulation

RAW = build_regulation()
META = load_effects()

WYLDER, DAGGER_HP, VIGOR3 = 7010500, 7340000, 7000002          # sortId 1 / 10 / 1000
NEW_103 = next(e["id"] for e in __import__("json").loads((ROOT / "data/effects.json").read_text())
               if "normal" in e["pools"] and "normal_102" not in e["pools"])
DEEP_A, DEEP_B, CURSE1, CURSE2 = 6001400, 6630000, 6820000, 6820100


def fresh():
    reg = Regulation(RAW)
    return reg, AttachEffectTableParam.from_regulation(reg)


class FormatTests(unittest.TestCase):
    def test_roundtrip_identical(self):
        reg = Regulation(RAW)
        self.assertEqual(reg.compression, "ZSTD")
        again = Regulation(reg.to_bytes())
        self.assertEqual(again.bnd, reg.bnd)

    def test_zstd_frame_has_no_content_size(self):          # Smithbox writes contentSizeFlag=0
        reg = Regulation(RAW)
        from nrrelic.regulation import decrypt
        _, plain = decrypt(reg.to_bytes())
        frame = plain[0x4C:]
        self.assertEqual(frame[:4], b"\x28\xb5\x2f\xfd")
        self.assertFalse(frame[4] & 0xC0, "frame content size flag must be clear")

    def test_param_matches_csv(self):
        _, atp = fresh()
        with open(ROOT / "data/raw/Param/AttachEffectTableParam.csv", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(atp.p.row_count, len(rows))
        self.assertEqual(len(atp.tables), len({r["ID"] for r in rows}))
        r = atp.row(110, VIGOR3)
        src = next(x for x in rows if x["ID"] == "110" and x["attachEffectId"] == str(VIGOR3))
        self.assertEqual((r.weight, r.weight_dlc), (int(src["chanceWeight"]), int(src["chanceWeight_dlc"])))

    def test_patch_only_touches_weight_fields(self):
        reg, atp = fresh()
        before = bytes(reg.bnd)
        plan = make_plan(atp, META, [WYLDER, DAGGER_HP, VIGOR3], [], ["normal"])
        plan.apply(atp)
        allowed = set()
        for row, _, _ in plan.writes.values():
            allowed.update(range(row.abs_offset + 8, row.abs_offset + 12))
        diff = [i for i, (a, b) in enumerate(zip(before, reg.bnd)) if a != b]
        self.assertTrue(diff)
        self.assertTrue(set(diff) <= allowed)
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "regulation.bin"
            reg.save(out)
            reg2 = Regulation.load(out)
            atp2 = AttachEffectTableParam.from_regulation(reg2)
            self.assertEqual(reg2.bnd, reg.bnd)
            r = atp2.row(1000002, VIGOR3)
            self.assertEqual((r.weight, r.weight_dlc), (100, 100))

    def test_truncated_inputs_raise_domain_errors(self):
        with self.assertRaises(RegulationError):
            decrypt(b"short")
        with self.assertRaises(RegulationError):
            dcx_decompress(b"DCX\0short")
        with self.assertRaises(RegulationError):
            BND4.parse(b"BND4short")
        with self.assertRaises(RegulationError):
            Regulation(b"short")
        with self.assertRaises(ParamError):
            Param(bytearray(b"short"), 0, 5)
        # truncated row header table (claims 10 rows in a 0x40-byte buffer)
        hdr = bytearray(0x40)
        hdr[0x0A:0x0C] = (10).to_bytes(2, "little")
        with self.assertRaises(ParamError):
            Param(hdr, 0, len(hdr))


class PlannerTests(unittest.TestCase):
    def assertNoEmpty(self, report):
        for fam, shapes in report.items():
            for shape, c in shapes.items():
                self.assertNotIn("EMPTY", c, f"{fam} {shape} produced empty slots")

    def test_normal_three_effects_is_deterministic(self):
        _, atp = fresh()
        plan = make_plan(atp, META, [WYLDER, DAGGER_HP, VIGOR3], [], ["normal"])
        self.assertIn("shop102", plan.families)
        plan.apply(atp)
        for dlc in (True, False):
            rep = simulate(atp, META, plan.families, dlc=dlc, trials=200)
            for fam, shapes in rep.items():
                self.assertEqual(dict(shapes["細膩 Delicate"]), {((WYLDER,), ()): 200}, fam)
                self.assertEqual(dict(shapes["端正 Polished"]), {((WYLDER, DAGGER_HP), ()): 200}, fam)
                self.assertEqual(dict(shapes["遼闊 Grand"]), {((WYLDER, DAGGER_HP, VIGOR3), ()): 200}, fam)

    def test_normal_fewer_effects_never_empty_and_always_contains_choice(self):
        _, atp = fresh()
        plan = make_plan(atp, META, [VIGOR3, WYLDER], [], ["reward", "shop103"])
        plan.apply(atp)
        rep = simulate(atp, META, plan.families, trials=500)
        self.assertNoEmpty(rep)
        for fam, shapes in rep.items():
            for res in shapes["遼闊 Grand"]:
                self.assertTrue({VIGOR3, WYLDER} <= set(res[0]), (fam, res))

    def test_dlc_only_effect_skips_old_pool_and_no_dlc(self):
        _, atp = fresh()
        plan = make_plan(atp, META, [NEW_103], [], ["normal"])
        self.assertNotIn("shop102", plan.families)
        self.assertIn("shop103", plan.families)
        with self.assertRaises(SelectionError):          # reward: base weight 0; shop 1.03: sold with the DLC only
            make_plan(atp, META, [NEW_103], [], ["normal"], dlc=False)

    def test_deep_safe_never_empty(self):
        _, atp = fresh()
        plan = make_plan(atp, META, [DEEP_A, DEEP_B], [CURSE1], ["deep"])
        plan.apply(atp)
        rep = simulate(atp, META, plan.families, trials=400)
        self.assertNoEmpty(rep)
        ab = rep["deep102"]["AB"]
        best, n = ab.most_common(1)[0]
        self.assertEqual(set(best[0]), {DEEP_A, DEEP_B})
        self.assertEqual(best[1], (CURSE1,))
        self.assertGreater(n / 400, 0.9)

    def test_deep_curse_without_chosen_a_effect(self):
        _, atp = fresh()
        plan = make_plan(atp, META, [DEEP_B], [CURSE1], ["deep102"])
        plan.apply(atp)
        rep = simulate(atp, META, plan.families, trials=300)
        self.assertNoEmpty(rep)
        hits = sum(n for k, n in rep["deep102"]["AB"].items() if DEEP_B in k[0] and k[1] == (CURSE1,))
        self.assertGreater(hits / 300, 0.9)
        self.assertTrue(all(k[1] == () for k in rep["deep102"]["BB"]))     # no A slot -> no curse

    def test_strict_mode_and_zero_filler_removed(self):
        _, atp = fresh()
        with self.assertRaises(TypeError):
            make_plan(atp, META, [DEEP_A], [CURSE1], ["deep102"], deep_mode="strict")
        with self.assertRaises(SelectionError):
            make_plan(atp, META, [DEEP_A], [CURSE1], ["deep102"], filler_weight=0)

    def test_modified_baseline_rejected(self):
        _, atp = fresh()
        make_plan(atp, META, [DEEP_A], [CURSE1], ["deep102"]).apply(atp)
        with self.assertRaises(SelectionError):
            make_plan(atp, META, [DEEP_B], [], ["deep102"])

    def test_rejects_illegal_selection(self):
        _, atp = fresh()
        same_compat = [e for e in META.values() if e.compat == 100][:2]
        with self.assertRaises(SelectionError):
            make_plan(atp, META, [same_compat[0].id, same_compat[1].id], [], ["normal"])
        with self.assertRaises(SelectionError):
            make_plan(atp, META, [VIGOR3, VIGOR3], [], ["normal"])
        with self.assertRaises(SelectionError):
            make_plan(atp, META, [CURSE1], [], ["deep"])


if __name__ == "__main__":
    unittest.main()
