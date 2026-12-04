# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Turn a legal relic-effect selection into AttachEffectTableParam weight edits, and simulate the result.

Game roll algorithm (Smithbox annotations, ATTACHEFFECT_TABLE_PARAM_ST / EQUIP_PARAM_ANTIQUE_ST):
  for each slot table in order: weighted draw among rows with weight > 0, skipping rows whose effect ID
  or compatibilityId is already on the item; deep relics then draw curses the same way; finally effects
  are shown sorted by (effectSortId, ID).

Why not "chosen = 100 in one table, everything else 0" everywhere:
  * If a slot's table has no eligible row left, the slot is left empty -> the relic is illegal
    (reported by players doing manual edits; no crash reported). Never let that happen.
  * Tables are shared: normal j0 is slot 1 of Delicate, slot 2 of Polished, slot 3 of Grand;
    deep A/B/C/curse tables are reused for every slot of every template.

Both weight columns are planned separately and both are always written:
  chanceWeight      is what the game rolls without the DLC,
  chanceWeight_dlc  is what it rolls with the DLC (-1 = use chanceWeight).
  Each column only ever gives weight to rows that vanilla can roll in that same DLC state. A chosen effect
  that vanilla cannot roll in one state (e.g. a 1.03/DLC effect in the reward tables without the DLC) is not
  forced in that column; the table keeps its vanilla weights minus conflicts there, so a player whose game
  runs in the other DLC state still gets an ordinary random relic instead of an impossible one.

Normal relics (deterministic): chosen e1,e2,e3 -> j0={e1}, j1={e2}, j2={e3}
  => Delicate = e1, Polished = e1+e2, Grand = e1+e2+e3. With fewer than 3 effects the remaining tables
  keep vanilla weights minus anything conflicting (same ID / compatibilityId) with the chosen ones,
  so they still roll a random legal effect and can never block a chosen one.
Deep relics (probabilistic; templates AAA/AB/... are picked by the game): in each touched table the
  chosen effects get weight 100 and just enough filler rows (3 - chosen, the most common vanilla effects,
  compat-distinct) get weight 1, so templates needing more slots than you chose still produce a full, legal
  relic while the chosen effects win ~98% of each draw. Curses may be chosen without (or beyond) the chosen
  A-pool effects: they then land on randomly rolled A-pool effects of templates with enough A slots.

Every plan is finally checked by _verify_plan: in both DLC states, no slot of any template can roll an
effect vanilla cannot roll there, and no slot can ever be left without an eligible row.
"""
from __future__ import annotations

import json
import random
from collections import Counter
from dataclasses import dataclass, field
from itertools import permutations
from pathlib import Path

from .i18n import name_of, t as tr
from .param import AttachEffectTableParam, TableRow
from .tables import CURSE, DEEP_FAMILIES, NORMAL_FAMILIES, expand_scopes, relic_table_ids

from .paths import DATA_DIR as DATA

STATES = (False, True)          # (no DLC -> chanceWeight, DLC -> effective chanceWeight_dlc)
MIN_VANILLA_ROWS = 20           # every vanilla relic table has >= 24 rollable rows; a forced one has <= 3
MAX_WEIGHT = 0x7FFF             # chanceWeight_dlc is s16


def _dlc_word(dlc: bool) -> str:
    return tr("有 DLC") if dlc else tr("無 DLC")


# ---------------------------------------------------------------------------- effect metadata
@dataclass(frozen=True)
class Effect:
    id: int
    compat: int
    sort: int
    name_zh_tw: str
    name_en: str
    is_curse: bool

    def label(self) -> str:
        return f"{self.id} {name_of({'name_zh_tw': self.name_zh_tw, 'name_en': self.name_en})}"


def load_effects(path: Path = DATA / "effects.json") -> dict[int, Effect]:
    out = {}
    for e in json.loads(path.read_text(encoding="utf-8")):
        out[e["id"]] = Effect(e["id"], e["compatibilityId"], e["sortId"], e["name_zh_tw"] or "",
                              e["name_en"] or "", e["isCurse"])
    return out


def legal_order(ids: list[int], meta: dict[int, Effect]) -> list[int]:
    return sorted(ids, key=lambda i: (meta[i].sort, i))


def unknown_effects(atp: AttachEffectTableParam, known) -> list[int]:
    """Effects that the relic tables of a loaded regulation can roll (in either DLC state) but that the
    bundled effect data does not know. Their compatibilityId / sort order are unknown, so planning on such a
    regulation could silently leave empty slots: callers must refuse (the game is newer than our data)."""
    out = set()
    for t in relic_table_ids():
        for r in atp.tables.get(t, []):
            if r.effect_id not in known and any(r.effective(s) > 0 for s in STATES):
                out.add(r.effect_id)
    return sorted(out)


# ---------------------------------------------------------------------------- plan
@dataclass
class Plan:
    writes: dict[int, tuple[TableRow, int, int]] = field(default_factory=dict)   # abs_offset -> (row, w, wd)
    families: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def put(self, row: TableRow, w: int, wd: int) -> None:
        prev = self.writes.get(row.abs_offset)
        if prev and (prev[1], prev[2]) != (w, wd):
            # shared table touched twice with different settings: keep the stronger one (re-verified later)
            w, wd = max(w, prev[1]), max(wd, prev[2])
        self.writes[row.abs_offset] = (row, w, wd)

    def effective(self, row: TableRow, dlc: bool) -> int:
        """Weight the game rolls for this row in the given DLC state once the plan is applied."""
        hit = self.writes.get(row.abs_offset)
        if hit is None:
            return row.effective(dlc)
        _, w, wd = hit
        return wd if (dlc and wd != -1) else w

    def apply(self, atp: AttachEffectTableParam) -> int:
        """Write the plan into `atp` (the planned regulation or a copy of it): its own rows are updated, never
        the planned regulation's TableRow objects."""
        rows = {r.abs_offset: r for t in atp.tables.values() for r in t}
        n = 0
        for off, (_, w, wd) in self.writes.items():
            row = rows[off]
            if (row.weight, row.weight_dlc) != (w, wd):
                atp.set_weight(row, w, wd)
                n += 1
        return n


class SelectionError(ValueError):
    pass


def _conflicts(eid: int, meta: dict[int, Effect], ids: set[int], compats: set[int]) -> bool:
    m = meta.get(eid)
    return eid in ids or (m is not None and m.compat != -1 and m.compat in compats)


def validate_selection(effects: list[int], curses: list[int], meta: dict[int, Effect]) -> None:
    if not 1 <= len(effects) <= 3:
        raise SelectionError(tr("需要 1~3 個正面詞條"))
    if len(curses) > 3:
        raise SelectionError(tr("負面詞條最多 3 個"))
    for i in effects + curses:
        if i not in meta:
            raise SelectionError(tr("未知詞條 ID {i}（data/effects.json 沒有；遊戲更新後請重建資料）", i=i))
    for i in effects:
        if meta[i].is_curse:
            raise SelectionError(tr("{name} 是負面詞條，請放在 --curses", name=meta[i].label()))
    for i in curses:
        if not meta[i].is_curse:
            raise SelectionError(tr("{name} 不是負面詞條", name=meta[i].label()))
    allx = effects + curses
    if len(set(allx)) != len(allx):
        raise SelectionError(tr("詞條 ID 重複（規則 R2）"))
    seen: dict[int, int] = {}
    for i in allx:
        c = meta[i].compat
        if c == -1:
            continue
        if c in seen:
            raise SelectionError(tr("{a} 與 {b} 的 compatibilityId 同為 {c}（規則 R3 互斥）",
                                    a=meta[seen[c]].label(), b=meta[i].label(), c=c))
        seen[c] = i


def _rollable(rows: list[TableRow], dlc: bool) -> dict[int, TableRow]:
    return {r.effect_id: r for r in rows if r.effective(dlc) > 0}


def _require_vanilla(atp: AttachEffectTableParam, table_id: int) -> None:
    for dlc in STATES:
        n = len(_rollable(atp.table(table_id), dlc))
        if n < MIN_VANILLA_ROWS:
            raise SelectionError(tr("表 {table} 只剩 {n} 個可抽詞條（{dlc}），輸入檔看起來已被修改過；請改用原版 regulation.bin 作為基準檔。",
                                    table=table_id, n=n, dlc=_dlc_word(dlc)))


def _family_slots(key: str) -> dict[str, list[int]]:
    """template -> slot table IDs in roll order (positive slots, then curse slots)."""
    if key in NORMAL_FAMILIES:
        return dict(NORMAL_FAMILIES[key].shapes)
    return {name: pos + cur for name, (pos, cur) in DEEP_FAMILIES[key].shapes.items()}


def _verify_plan(atp: AttachEffectTableParam, meta: dict[int, Effect], plan: Plan) -> None:
    """Prove, for both DLC states and every template of every family that rolls from a table this plan writes
    (the planned families plus e.g. deep102 when only deep103 was planned: tables A and CURSE are shared), that
    (1) every rollable row was rollable in vanilla in the same DLC state (no cross-pool / DLC-only leaks), and
    (2) no slot can ever be left empty: a slot can only be emptied if earlier draws cover every
        compatibility group still rollable in its table, one group per earlier slot."""
    def key(eid: int):
        c = meta[eid].compat
        return ("id", eid) if c == -1 else c

    written = {row.table_id for row, _, _ in plan.writes.values()}
    fams = [f for f in [*NORMAL_FAMILIES, *DEEP_FAMILIES]
            if f in plan.families or written & {t for s in _family_slots(f).values() for t in s}]
    for fam in fams:
        for shape, slots in _family_slots(fam).items():
            for dlc in STATES:
                groups: list[set] = []
                for i, t in enumerate(slots):
                    rows = [r for r in atp.table(t) if plan.effective(r, dlc) > 0]
                    leak = [r.effect_id for r in rows if r.effective(dlc) <= 0]
                    if leak:
                        raise SelectionError(tr("內部檢查失敗：{fam} {shape} 表 {table} 會抽到原版（{dlc}）抽不到的詞條 {ids}",
                                                fam=fam, shape=tr(shape), table=t, dlc=_dlc_word(dlc), ids=leak[:5]))
                    g = {key(r.effect_id) for r in rows}
                    if len(g) <= i and any(all(gk in groups[k] for gk, k in zip(sorted(g, key=str), ks))
                                           for ks in permutations(range(i), len(g))):
                        raise SelectionError(tr("內部檢查失敗：{fam} {shape} 第 {slot} 槽（表 {table}，{dlc}）可能被前面的詞條擋住而留下空槽",
                                                fam=fam, shape=tr(shape), slot=i + 1, table=t, dlc=_dlc_word(dlc)))
                    groups.append(g)


def make_plan(atp: AttachEffectTableParam, meta: dict[int, Effect], effects: list[int], curses: list[int],
              scopes: list[str], dlc: bool = True, chosen_weight: int = 100, filler_weight: int = 1) -> Plan:
    """effects: positive effects in priority order (e1 -> Delicate, e1+e2 -> Polished, ...).
    dlc: the user's DLC state; a family is only applied if the chosen effects can be forced in that state."""
    validate_selection(effects, curses, meta)
    if not 1 <= filler_weight < chosen_weight <= MAX_WEIGHT:
        raise SelectionError(tr("權重需滿足 1 ≤ 填充權重 < 選中權重 ≤ {max}", max=MAX_WEIGHT))
    scope_keys = expand_scopes(scopes)
    if curses and not any(k in DEEP_FAMILIES for k in scope_keys):
        raise SelectionError(tr("一般遺物沒有負面詞條（規則 R6）；指定負面詞條時請選擇深夜遺物範圍"))
    unknown = unknown_effects(atp, meta)
    if unknown:
        raise SelectionError(tr("載入的 regulation.bin 的遺物表有 {n} 個內建資料沒有的詞條（例: {ex}）；遊戲版本可能比本工具新，請更新本工具後再寫入。",
                                n=len(unknown), ex=unknown[:5]))
    plan = Plan()
    ids, compats = set(effects + curses), {meta[i].compat for i in effects + curses if meta[i].compat != -1}

    def conflicts(eid: int) -> bool:
        return _conflicts(eid, meta, ids, compats)

    def column(table_id: int, chosen: list[int], fill: bool, dlc_state: bool, taken: set[int]) -> dict[int, int]:
        """Weights (abs_offset -> weight) of one table in one DLC state.

        Chosen effects that vanilla can roll in this state -> chosen_weight, plus (if fill) up to
        3 - len(chosen) fillers -> filler_weight (the most common vanilla effects, pairwise compat-distinct and
        distinct from `taken`, the compat IDs used by fillers of other tables of the same relic), else 0.
        A table is drawn at most 3 times per relic, so that many fillers always suffice.
        No chosen effect rollable in this state -> vanilla weights minus conflicts."""
        rows = atp.table(table_id)
        roll = _rollable(rows, dlc_state)
        here = [e for e in chosen if e in roll]
        if not here:
            return {r.abs_offset: 0 if conflicts(r.effect_id) else r.effective(dlc_state) for r in rows}
        fillers: set[int] = set()
        if fill:
            need = 3 - len(here)
            for r in sorted(roll.values(), key=lambda r: (-r.effective(dlc_state), r.effect_id)):
                if len(fillers) >= need:
                    break
                m = meta.get(r.effect_id)
                c = m.compat if m else -1
                if conflicts(r.effect_id) or (c != -1 and c in taken):
                    continue
                fillers.add(r.effect_id)
                if c != -1:
                    taken.add(c)
            if len(fillers) < need:
                raise SelectionError(tr("表 {table}: 只找到 {found} 個填充詞條（需要 {need}），部分模板可能出現空槽，已取消",
                                        table=table_id, found=len(fillers), need=need))
        return {r.abs_offset: chosen_weight if r.effect_id in here else filler_weight if r.effect_id in fillers else 0
                for r in rows}

    def force(table_id: int, chosen: list[int], fill: bool, taken: dict[bool, set[int]] | None = None) -> None:
        """Write both columns of a table; rows whose weights stay vanilla are not touched."""
        taken = taken if taken is not None else {s: set() for s in STATES}
        base = column(table_id, chosen, fill, False, taken[False])
        dlcw = column(table_id, chosen, fill, True, taken[True])
        for r in atp.table(table_id):
            w, wd = base[r.abs_offset], dlcw[r.abs_offset]
            if (w, wd) != (r.weight, r.effective(True)):
                plan.put(r, w, wd)

    dlc_only: dict[str, list[str]] = {}         # effect label -> families where it needs the DLC
    dlc_shared: set[str] = set()                # ...and shares its table with a chosen effect forced without DLC

    def dlc_note(key: str, tables: list[int]) -> None:
        for e in effects:
            for t in tables:
                with_dlc, without = _rollable(atp.table(t), True), _rollable(atp.table(t), False)
                if dlc and e in with_dlc and e not in without:
                    keys = dlc_only.setdefault(meta[e].label(), [])
                    if key not in keys:
                        keys.append(key)
                    if key in DEEP_FAMILIES and any(o != e and o in without for o in effects):
                        dlc_shared.add(meta[e].label())

    for key in scope_keys:
        if key in NORMAL_FAMILIES:
            fam = NORMAL_FAMILIES[key]
            if curses:
                plan.warnings.append(tr("{fam}: 一般遺物沒有負面詞條，--curses 對此範圍無效", fam=tr(fam.label)))
            if key == "shop103" and not dlc:
                plan.warnings.append(tr("略過 {fam}: 1.03 現行池的情景原石只在 DLC 版商店販售（推論）", fam=tr(fam.label)))
                continue
            missing = [meta[e].label() for e in effects
                       if any(e not in _rollable(atp.table(t), dlc) for t in fam.tables)]
            if missing:
                plan.warnings.append(tr("略過 {fam}: {names} 在此池不可抽（{dlc}）", fam=tr(fam.label), names=tr("、").join(missing),
                                        dlc=tr("含 DLC") if dlc else tr("不含 DLC")))
                continue
            for t in fam.tables:
                _require_vanilla(atp, t)
            for j, t in enumerate(fam.tables):
                force(t, [effects[j]] if j < len(effects) else [], False)
            dlc_note(key, list(fam.tables))
            plan.families.append(key)
        else:
            fam = DEEP_FAMILIES[key]
            roll_a, roll_bc = _rollable(atp.table(fam.a), dlc), _rollable(atp.table(fam.bc), dlc)
            a_sel = [e for e in effects if e in roll_a]
            bc_sel = [e for e in effects if e in roll_bc]
            bad = [meta[e].label() for e in effects if e not in roll_a and e not in roll_bc]
            if bad:
                plan.warnings.append(tr("略過 {fam}: {names} 不在 A/{letter} 池", fam=tr(fam.label), names=tr("、").join(bad),
                                        letter=fam.letter))
                continue
            curse_roll = _rollable(atp.table(CURSE), dlc)
            if any(c not in curse_roll for c in curses):
                plan.warnings.append(tr("略過 {fam}: 有負面詞條不在詛咒池", fam=tr(fam.label)))
                continue
            non_a = [e for e in effects if e not in roll_a]
            if len(curses) > 3 - len(non_a):
                raise SelectionError(tr("負面詞條（{n} 條）只會配在 A 池詞條上；已選 {non_a} 條 {letter} 池詞條，最多只剩 {left} 個 A 槽（規則 R6）",
                                     n=len(curses), non_a=len(non_a), letter=fam.letter, left=3 - len(non_a)))
            for t in (fam.a, fam.bc, CURSE):
                _require_vanilla(atp, t)
            used = {s: set() for s in STATES}       # filler compat IDs shared by the positive tables
            force(fam.a, a_sel, True, used)
            force(fam.bc, bc_sel, True, used)
            if curses:
                force(CURSE, curses, True)          # curse compat IDs never overlap positive ones
            dlc_note(key, [fam.a, fam.bc])
            if len(curses) > len(a_sel):
                plan.notes.append(tr("{fam}: 指定的負面詞條比所選 A 池詞條多，多出的會配在隨機 A 池詞條上；只有 A 槽數 ≥ {n} 的模板會帶齊所有指定的負面詞條",
                                     fam=tr(fam.label), n=len(curses)))
            plan.families.append(key)

    if not plan.families:
        raise SelectionError(tr("沒有任何範圍可以套用（詳見警告）:") + "\n  " + "\n  ".join(plan.warnings))
    for label, keys in dlc_only.items():
        then = tr("這張表只會抽到其他所選詞條或少數固定的常見填充詞條") if label in dlc_shared else tr("這些槽維持原版隨機")
        plan.warnings.append(tr("{label} 只有擁有 DLC 才抽得到（{keys}）；若遊戲以未擁有 DLC 抽取，{then}，不會產生非法遺物",
                                label=label, keys=", ".join(keys), then=then))
    _verify_plan(atp, meta, plan)
    plan.notes.append(tr("合法顯示順序: ") + " → ".join(meta[i].label() for i in legal_order(effects, meta)))
    return plan


# ---------------------------------------------------------------------------- simulation
def roll(atp: AttachEffectTableParam, meta: dict[int, Effect], slot_tables: list[int], curse_tables: list[int],
         dlc: bool, rng: random.Random) -> tuple[list[int], list[int]] | None:
    """One relic roll; returns (effects, curses) or None if any slot ended up empty."""
    got, compats = [], set()

    def draw(table_id: int) -> int | None:
        cands = [r for r in atp.table(table_id) if r.effective(dlc) > 0 and r.effect_id not in got
                 and not (r.effect_id in meta and meta[r.effect_id].compat != -1 and meta[r.effect_id].compat in compats)]
        if not cands:
            return None
        pick = rng.choices(cands, weights=[r.effective(dlc) for r in cands])[0].effect_id
        got.append(pick)
        if pick in meta and meta[pick].compat != -1:
            compats.add(meta[pick].compat)
        return pick

    pos = [draw(t) for t in slot_tables]
    cur = [draw(t) for t in curse_tables]
    if None in pos or None in cur:
        return None
    return legal_order(pos, meta), sorted(cur)


def simulate(atp: AttachEffectTableParam, meta: dict[int, Effect], families: list[str], dlc: bool = True,
             trials: int = 2000, seed: int = 0) -> dict[str, dict[str, Counter]]:
    rng = random.Random(seed)
    report: dict[str, dict[str, Counter]] = {}
    for key in families:
        shapes = {}
        if key in NORMAL_FAMILIES:
            for name, tabs in NORMAL_FAMILIES[key].shapes.items():
                shapes[name] = (tabs, [])
        else:
            shapes = DEEP_FAMILIES[key].shapes
        report[key] = {}
        for name, (pos, cur) in shapes.items():
            c: Counter = Counter()
            for _ in range(trials):
                r = roll(atp, meta, pos, cur, dlc, rng)
                c["EMPTY" if r is None else (tuple(r[0]), tuple(r[1]))] += 1
            report[key][name] = c
    return report

