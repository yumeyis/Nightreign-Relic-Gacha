# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Catalog of AttachEffectTableParam tables used by obtainable relics (see docs/relic-tables.md).

Slot order comes from EquipParamAntique.attachEffectTableId_1..3:
  Delicate = [j0], Polished = [j1, j0], Grand = [j2, j1, j0]
"""
from __future__ import annotations

from dataclasses import dataclass

DEEP_A, DEEP_B, DEEP_C, CURSE = 2000000, 2100000, 2200000, 3000000


@dataclass(frozen=True)
class NormalFamily:
    key: str
    label: str
    tables: tuple[int, int, int]                # (j0, j1, j2)

    @property
    def shapes(self) -> dict[str, list[int]]:
        j0, j1, j2 = self.tables
        return {"細膩 Delicate": [j0], "端正 Polished": [j1, j0], "遼闊 Grand": [j2, j1, j0]}


@dataclass(frozen=True)
class DeepFamily:
    key: str
    label: str
    a: int
    bc: int                                      # B (1.02) or C (1.03) table
    letter: str                                  # "B" or "C"

    @property
    def shapes(self) -> dict[str, tuple[list[int], list[int]]]:
        """template -> (positive slot tables, curse slot tables); A slots carry a curse each."""
        out = {}
        for tpl in ("A", "AA", "AAA", f"A{self.letter}", f"A{self.letter*2}", f"AA{self.letter}",
                    self.letter, self.letter * 2, self.letter * 3):
            pos = [self.a if c == "A" else self.bc for c in tpl]
            out[tpl] = (pos, [CURSE] * tpl.count("A"))
        return out


NORMAL_FAMILIES = {
    "shop102": NormalFamily("shop102", "商店「情景原石」1.02 舊池（遺物 ID 100-199）", (100, 200, 300)),
    "shop103": NormalFamily("shop103", "商店「情景原石」1.03 現行池（遺物 ID 200-299）", (110, 210, 310)),
    **{f"reward{k}": NormalFamily(f"reward{k}", f"出擊獎勵 第 {k} 組（遺物 ID 100{k}xxx）",
                                  (1000000 + k * 1000, 1000001 + k * 1000, 1000002 + k * 1000))
       for k in range(10)},
}
DEEP_FAMILIES = {
    "deep102": DeepFamily("deep102", "深夜遺物 1.02（遺物 ID 2000000-2003xxx，A + B）", DEEP_A, DEEP_B, "B"),
    "deep103": DeepFamily("deep103", "深夜遺物 1.03/DLC（遺物 ID 2010000-2013xxx，A + C）", DEEP_A, DEEP_C, "C"),
}

SCOPE_ALIASES = {
    "shop": ["shop102", "shop103"],
    "reward": [f"reward{k}" for k in range(10)],
    "normal": ["shop102", "shop103"] + [f"reward{k}" for k in range(10)],
    "deep": ["deep102", "deep103"],
}


def expand_scopes(scopes: list[str]) -> list[str]:
    out: list[str] = []
    for s in scopes:
        for k in SCOPE_ALIASES.get(s, [s]):
            if k not in NORMAL_FAMILIES and k not in DEEP_FAMILIES:
                raise ValueError(f"unknown scope {k!r}; valid: {sorted(SCOPE_ALIASES) + sorted(NORMAL_FAMILIES) + sorted(DEEP_FAMILIES)}")
            if k not in out:
                out.append(k)
    return out


def relic_table_ids() -> list[int]:
    ids: list[int] = []
    for f in NORMAL_FAMILIES.values():
        ids += list(f.tables)
    ids += [DEEP_A, DEEP_B, DEEP_C, CURSE]
    return ids
