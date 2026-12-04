# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Regression tests for the legality-check review (UI check and planner must agree)."""
import random
import unittest

from nrrelic.param import AttachEffectTableParam
from nrrelic.planner import STATES, Plan, SelectionError, _verify_plan, load_effects, make_plan, simulate, unknown_effects
from nrrelic.regulation import Regulation
from nrrelic.rules import DEEP_GROUPS, FAMILY_GROUPS, NORMAL_GROUPS, check, load_effect_index, pools_from_tables
from nrrelic.tables import CURSE, DEEP_FAMILIES, NORMAL_FAMILIES
from tests.fixture import build_regulation

IDX = load_effect_index()
META = load_effects()
RAW = build_regulation()
ATP = AttachEffectTableParam.from_regulation(Regulation(RAW))
POOLS = pools_from_tables(ATP)
NEW_103 = next(e["id"] for e in IDX.values() if "normal" in e["pools"] and "normal_102" not in e["pools"])
A_EFF, B_EFF, C1, C2, C3 = 6001400, 6630000, 6820000, 6820100, 6820200
C_DLC = 6500800                                  # deep pool C, DLC weight only


def fresh() -> AttachEffectTableParam:
    return AttachEffectTableParam(bytearray(ATP.buf), ATP.p.base, ATP.p.size)


def family_tables(key: str) -> list[int]:
    if key in NORMAL_FAMILIES:
        return list(NORMAL_FAMILIES[key].tables)
    return [DEEP_FAMILIES[key].a, DEEP_FAMILIES[key].bc, CURSE]


class LegalityTests(unittest.TestCase):
    def test_extra_curses_land_on_random_a_effects(self):
        # vanilla: every A slot carries one curse, so curses beyond the chosen A effects are possible
        self.assertTrue(check([A_EFF], [C1, C2], "deep", True, IDX)["ok"])
        make_plan(ATP, META, [A_EFF], [C1, C2], ["deep"])
        self.assertTrue(check([A_EFF], [C1, C2, C3], "deep", True, IDX)["ok"])

    def test_curse_without_a_effect(self):
        self.assertTrue(check([B_EFF], [C1], "deep", True, IDX)["ok"])
        make_plan(ATP, META, [B_EFF], [C1], ["deep"])
        # 1 B/C effect leaves at most 2 A slots
        self.assertFalse(check([B_EFF], [C1, C2, C3], "deep", True, IDX)["ok"])
        with self.assertRaises(SelectionError):
            make_plan(ATP, META, [B_EFF], [C1, C2, C3], ["deep"])

    def test_curses_on_normal_scope_rejected(self):
        with self.assertRaises(SelectionError):
            make_plan(ATP, META, [7000002], [C1], ["normal"])

    def test_selected_groups_respected(self):
        self.assertTrue(check([NEW_103], [], "normal", True, IDX)["ok"])
        self.assertFalse(check([NEW_103], [], "normal", True, IDX, groups_selected=["shop102"])["ok"])
        self.assertTrue(check([NEW_103], [], "normal", True, IDX, groups_selected=["shop102", "shop103"])["ok"])

    def test_no_dlc_reward_group(self):
        r = check([NEW_103], [], "normal", False, IDX, groups_selected=["reward"])
        self.assertFalse(r["ok"])
        self.assertFalse(r["groups"]["reward"]["ok"])

    def test_shop103_needs_dlc_everywhere(self):
        r = check([NEW_103], [], "normal", False, IDX)
        self.assertFalse(r["ok"])
        self.assertFalse(r["groups"]["shop103"]["ok"])
        self.assertFalse(check([7000002], [], "normal", False, IDX)["groups"]["shop103"]["ok"])
        with self.assertRaises(SelectionError):
            make_plan(ATP, META, [NEW_103], [], ["normal"], dlc=False)
        self.assertNotIn("shop103", make_plan(ATP, META, [7000002], [], ["normal"], dlc=False).families)

    def test_pools_from_regulation_match_bundled_data(self):
        pools = pools_from_tables(ATP)
        for i, e in IDX.items():
            want = {p for p in e["pools"] if p in ("normal", "normal_102", "deepA", "deepB", "deepC", "curse")}
            self.assertEqual(pools.get(i, set()), want, i)

    def test_regulation_weights_override_bundled_data(self):
        pools = pools_from_tables(ATP)
        pools[7000002] = set()                       # pretend a patch removed Vigor+3 from every pool
        r = check([7000002], [], "normal", True, IDX, pools=pools, source="test")
        self.assertFalse(r["ok"])
        self.assertTrue(any(c["rule"] == "依據" for c in r["checks"]))

    def test_pools_recomputes_needs_curse(self):
        self.assertTrue(check([A_EFF], [C1, C2, C3], "deep", True, IDX)["ok"])
        pools = pools_from_tables(ATP)
        pools[A_EFF] = {"deepB"}                     # pretend A_EFF was moved to deepB (no curse, B slot)
        r = check([A_EFF], [C1, C2, C3], "deep", True, IDX, pools=pools, source="test")
        self.assertFalse(r["ok"])
        self.assertTrue(any(c["rule"] == "R6 負面詞條" and not c["ok"] for c in r["checks"]))

    def test_unknown_effects_in_regulation_rejected(self):
        self.assertEqual(unknown_effects(ATP, META), [])
        meta = {i: m for i, m in META.items() if i not in (7000000, 7000001)}    # same compat as Vigor+3
        self.assertEqual(unknown_effects(ATP, meta), [7000000, 7000001])
        with self.assertRaises(SelectionError):
            make_plan(ATP, meta, [7000002], [], ["shop102"])
        r = check([7000002], [], "normal", True, IDX, unknown_regulation=[7000000, 7000001])
        self.assertFalse(r["ok"])

    def test_dlc_only_effect_never_leaks_into_the_no_dlc_column(self):
        for effects, scopes, fams in (([NEW_103], ["reward"], ["reward0"]), ([C_DLC], ["deep103"], ["deep103"])):
            atp = fresh()
            plan = make_plan(atp, META, effects, [], scopes, dlc=True)
            plan.apply(atp)
            with_dlc = simulate(atp, META, fams, dlc=True, trials=100)
            without = simulate(atp, META, fams, dlc=False, trials=200)
            for fam in fams:
                for shape, c in without[fam].items():
                    self.assertNotIn("EMPTY", c, (fam, shape))
                    self.assertFalse(any(effects[0] in k[0] for k in c), (fam, shape))
                one_slot = "細膩 Delicate" if fam in NORMAL_FAMILIES else "C"
                hits = sum(n for k, n in with_dlc[fam][one_slot].items() if effects[0] in k[0])
                self.assertGreater(hits, 90, fam)


class VerifyPlanTests(unittest.TestCase):
    """_verify_plan must reject unsafe plans (it is what guarantees "no empty slot" for every plan)."""

    def test_accepts_real_plans(self):
        _verify_plan(ATP, META, make_plan(ATP, META, [A_EFF, B_EFF], [C1], ["deep"]))

    def test_rejects_slot_that_can_be_blocked(self):
        plan = Plan(families=["deep102"])
        for r in ATP.table(DEEP_FAMILIES["deep102"].a):          # pure 100/0 (old strict mode): AA -> empty slot
            plan.put(r, 100 if r.effect_id == A_EFF else 0, 100 if r.effect_id == A_EFF else 0)
        with self.assertRaisesRegex(SelectionError, "空槽"):
            _verify_plan(ATP, META, plan)

    def test_rejects_dlc_only_effect_in_the_no_dlc_column(self):
        plan = Plan(families=["reward0"])
        for r in ATP.table(1000000):
            if r.effect_id == NEW_103:
                plan.put(r, 100, 100)
        with self.assertRaisesRegex(SelectionError, "抽不到"):
            _verify_plan(ATP, META, plan)

    def test_checks_families_sharing_written_tables(self):
        plan = Plan(families=["deep103"])                          # deep102 not planned ...
        for r in ATP.table(DEEP_FAMILIES["deep102"].bc):           # ... but its B table is broken
            plan.put(r, 0, 0)
        with self.assertRaisesRegex(SelectionError, "deep102"):
            _verify_plan(ATP, META, plan)


class InvariantTests(unittest.TestCase):
    """For many selections and both DLC flags: rules.check and make_plan agree, and an applied plan
    (a) only gives weight to rows vanilla can roll in the same DLC state and (b) never leaves a slot empty.
    (b) is proven exactly by make_plan's own _verify_plan; sampling here is a cheap independent cross-check."""

    def selections(self):
        rng = random.Random(7)
        normal = sorted(i for i, e in IDX.items() if "normal" in e["pools"])
        deep_pos = sorted(i for i, e in IDX.items() if not e["isCurse"] and {"deepA", "deepB", "deepC"} & set(e["pools"]))
        deep_a = sorted(i for i in deep_pos if "deepA" in IDX[i]["pools"])
        dlc_c = sorted(i for i in deep_pos if IDX[i]["pools"] == ["deepC"])
        curses = sorted(i for i, e in IDX.items() if e["isCurse"])
        other = sorted(i for i, e in IDX.items() if not e["pools"])
        out = []
        for _ in range(60):
            out.append(("normal", rng.sample(normal, rng.randint(1, 3)), []))
        for _ in range(10):
            out.append(("normal", [rng.choice(normal), rng.choice(other)], []))
        for _ in range(80):
            pos = rng.sample(deep_a, rng.randint(0, 2)) + rng.sample(deep_pos, rng.randint(0, 2))
            pos = pos[:3] or [rng.choice(deep_pos)]
            if rng.random() < 0.2:
                pos[-1] = rng.choice(dlc_c)
            out.append(("deep", pos, rng.sample(curses, rng.randint(0, 3))))
        out.append(("deep", [B_EFF], [C1, C2]))
        out.append(("deep", [A_EFF, B_EFF], [C1, C2]))
        return out

    def test_check_and_plan_agree_and_plans_are_vanilla_safe(self):
        n_ok = 0
        for n, (mode, effects, curses) in enumerate(self.selections()):
            for dlc in (True, False):
                groups = NORMAL_GROUPS if mode == "normal" else DEEP_GROUPS
                scopes = ["normal"] if mode == "normal" else ["deep"]
                res = check(effects, curses, mode, dlc, IDX, groups_selected=groups)
                verdict = res["ok"]
                loaded = check(effects, curses, mode, dlc, IDX, groups_selected=groups, pools=POOLS,
                               unknown_regulation=unknown_effects(ATP, META))
                self.assertEqual(loaded["ok"], verdict, (mode, effects, curses, dlc))
                try:
                    plan = make_plan(ATP, META, effects, curses, scopes, dlc=dlc)     # does not mutate ATP
                except SelectionError:
                    plan = None
                self.assertEqual(verdict, plan is not None, (mode, effects, curses, dlc))
                if plan is None:
                    continue
                n_ok += 1
                for g in groups:                     # per-source verdicts match the families that were planned
                    fams = FAMILY_GROUPS[g][0]
                    self.assertEqual(res["groups"][g]["ok"], all(f in plan.families for f in fams),
                                     (g, effects, curses, dlc))
                for fam in plan.families:
                    for t in family_tables(fam):
                        for r in ATP.table(t):
                            for s in STATES:
                                if plan.effective(r, s) > 0:
                                    self.assertGreater(r.effective(s), 0, (fam, t, r.effect_id, s))
                if n % 15 == 0:
                    atp = fresh()
                    plan.apply(atp)
                    for s in STATES:
                        for fam, shapes in simulate(atp, META, plan.families[::5], dlc=s, trials=20, seed=1).items():
                            for shape, c in shapes.items():
                                self.assertNotIn("EMPTY", c, (effects, curses, dlc, s, fam, shape))
        self.assertGreater(n_ok, 100)


if __name__ == "__main__":
    unittest.main()
