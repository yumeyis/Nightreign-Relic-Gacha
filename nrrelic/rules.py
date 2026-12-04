# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Relic legality check for the selector UI (docs/relic-rules.md R1-R6), based on data/effects.json pools.

This is the fast, regulation-independent check. The authoritative per-table check (actual vanilla weights of
the user's regulation.bin) happens in planner.make_plan when simulating / applying.
"""
from __future__ import annotations

import json
from pathlib import Path

from .i18n import name_of, t
from .paths import DATA_DIR as DATA

FAMILY_GROUPS = {
    # UI group -> (families, label)
    "shop103": (["shop103"], "商店情景原石 1.03 現行池"),
    "shop102": (["shop102"], "商店情景原石 1.02 舊池"),
    "reward": ([f"reward{k}" for k in range(10)], "出擊獎勵（10 組）"),
    "deep102": (["deep102"], "深夜遺物 1.02（A + B）"),
    "deep103": (["deep103"], "深夜遺物 1.03／DLC（A + C）"),
}
NORMAL_GROUPS = ["shop103", "shop102", "reward"]
DEEP_GROUPS = ["deep102", "deep103"]


def load_effect_index(path: Path = DATA / "effects.json") -> dict[int, dict]:
    return {e["id"]: e for e in json.loads(path.read_text(encoding="utf-8"))}


def _name(e: dict) -> str:
    return f"{e['id']} {name_of(e)}"


def pools_from_tables(atp) -> dict[int, set[str]]:
    """Pool membership recomputed from a loaded regulation (AttachEffectTableParam), same semantics as
    tools/build_data.py: normal = table 110 (= reward tables with DLC), normal_102 = table 100,
    deepA/B/C = 2000000/2100000/2200000 with DLC weights, curse = 3000000."""
    from .tables import CURSE, DEEP_A, DEEP_B, DEEP_C
    tags = {"normal": 110, "normal_102": 100, "deepA": DEEP_A, "deepB": DEEP_B, "deepC": DEEP_C, "curse": CURSE}
    out: dict[int, set[str]] = {}
    for tag, tid in tags.items():
        for r in atp.tables.get(tid, []):
            if r.effective(True) > 0:
                out.setdefault(r.effect_id, set()).add(tag)
    return out


def _available(e: dict, group: str, dlc: bool) -> bool:
    p = set(e["pools"])
    if group == "shop102":
        return "normal_102" in p
    if group == "shop103":
        # the 1.03 Scenic Flatstones (tables 110/210/310) are only sold with the DLC (Smithbox row names; inferred)
        return dlc and "normal" in p
    if group == "reward":
        return "normal" in p if dlc else "normal_102" in p
    if group == "deep102":
        return "deepA" in p or "deepB" in p
    if group == "deep103":
        # without the DLC, pool C has the same rollable set as B
        return "deepA" in p or ("deepC" in p if dlc else "deepB" in p)
    return False


def check(effects: list[int], curses: list[int], mode: str, dlc: bool, idx: dict[int, dict],
          groups_selected: list[str] | None = None, pools: dict[int, set[str]] | None = None,
          source: str = "", unknown_regulation: list[int] | None = None) -> dict:
    """Returns {ok, checks:[{rule, ok, msg}], order:[ids], groups:{group:{ok,msg}}}. Texts are in the current UI
    language (nrrelic.i18n).

    groups_selected: scopes ticked in the UI; the verdict is only "legal" if at least one ticked scope can
                     roll the combination (None = any scope).
    pools:           pool membership from the user's regulation.bin (pools_from_tables); default = data/effects.json.
    unknown_regulation: effects the loaded regulation's relic tables can roll but data/effects.json does not know
                     (planner.unknown_effects); make_plan refuses such a regulation, so the check fails too.
    """
    if pools is not None:       # use the loaded regulation's real weights instead of the bundled dump
        def _with_pools(i: int, e: dict) -> dict:
            p = pools.get(i, set())
            deep_free = "deepB" in p or "deepC" in p
            return {**e, "pools": sorted(p), "isCurse": "curse" in p, "needsCurse": "deepA" in p and not deep_free}

        idx = {i: _with_pools(i, e) for i, e in idx.items()}
    checks: list[dict] = []
    sep = t("、")

    def add(rule: str, ok: bool, msg: str) -> None:
        checks.append({"rule": t(rule), "ok": ok, "msg": msg})

    def names(ids) -> str:
        return sep.join(_name(idx[i]) for i in ids)

    unknown = [i for i in effects + curses if i not in idx]
    if unknown:
        add("資料", False, t("未知詞條 ID: {ids}", ids=unknown))
        return {"ok": False, "checks": checks, "order": [], "groups": {}}
    if unknown_regulation:
        add("資料", False, t("載入的 regulation.bin 的遺物表有 {n} 個內建資料沒有的詞條（例: {ex}）；"
                            "遊戲版本可能比本工具新，請更新本工具", n=len(unknown_regulation), ex=unknown_regulation[:5]))

    add("R5 詞條數", 1 <= len(effects) <= 3, t("已選 {n} 條正面詞條（需要 1~3 條）", n=len(effects)))

    allx = effects + curses
    dup = sorted({i for i in allx if allx.count(i) > 1})
    add("R2 ID 不重複", not dup, t("沒有重複") if not dup else t("重複: {names}", names=", ".join(_name(idx[i]) for i in dup)))

    seen: dict[int, int] = {}
    clash = []
    for i in allx:
        c = idx[i]["compatibilityId"]
        if c == -1:
            continue
        if c in seen and seen[c] != i:
            clash.append(t("{a} ↔ {b}（互斥組 {c}）", a=_name(idx[seen[c]]), b=_name(idx[i]), c=c))
        seen.setdefault(c, i)
    add("R3 互斥組不重複", not clash, t("沒有互斥衝突") if not clash else t("；").join(clash))

    bad_pos = [i for i in effects if idx[i]["isCurse"]]
    bad_cur = [i for i in curses if not idx[i]["isCurse"]]
    if bad_pos or bad_cur:
        add("種類", False, t("負面詞條不能放在正面欄位，反之亦然: {names}", names=", ".join(_name(idx[i]) for i in bad_pos + bad_cur)))

    groups = {}
    if mode == "normal":
        if curses:
            add("R6 負面詞條", False, t("一般遺物不會有負面詞條"))
        pool_ok = [i for i in effects if "normal" in idx[i]["pools"]]
        miss = [i for i in effects if i not in pool_ok]
        add("R1 可抽", not miss, t("全部在一般遺物詞條池") if not miss else
            t("不在一般遺物詞條池（Boss 專屬／深夜專屬／未實裝）: {names}", names=names(miss)))
        for g in NORMAL_GROUPS:
            na = [i for i in effects if not _available(idx[i], g, dlc)]
            groups[g] = {"ok": not na, "msg": t("可套用") if not na else t("不可抽: {names}", names=names(na))}
    else:
        miss = [i for i in effects if not ({"deepA", "deepB", "deepC"} & set(idx[i]["pools"]))]
        add("R1 可抽", not miss, t("全部在深夜遺物詞條池") if not miss else
            t("不在深夜遺物詞條池: {names}", names=names(miss)))
        # Vanilla: every A-pool slot carries exactly one curse, B/C slots none. Curses may be chosen beyond the
        # chosen A effects (they then sit on random A effects), but only while A slots are left: 3 - non-A effects.
        need = [i for i in effects if idx[i]["needsCurse"]]
        non_a = [i for i in effects if "deepA" not in idx[i]["pools"]]
        msg = t("需詛咒的 A 池詞條 {need} 條、已指定負面詞條 {cur} 條", need=len(need), cur=len(curses))
        ok6 = len(curses) <= 3 - len(non_a)
        if not ok6:
            msg += t("（負面詞條只會配在 A 池詞條上；已選 {non_a} 條 B/C 池詞條，最多只剩 {left} 個 A 槽）",
                     non_a=len(non_a), left=3 - len(non_a))
        elif len(curses) < len(need):
            msg += t("（未指定的負面詞條由遊戲隨機抽）")
        elif len(curses) > len(need):
            msg += t("（多出的負面詞條會配在隨機 A 池詞條上；只有 A 槽數 ≥ {n} 的模板會帶齊，命中率較低）", n=len(curses))
        add("R6 負面詞條", ok6, msg)
        for g in DEEP_GROUPS:
            na = [i for i in effects if not _available(idx[i], g, dlc)]
            groups[g] = {"ok": not na, "msg": t("可套用") if not na else t("不可抽: {names}", names=names(na))}
        if len(curses) >= 2 or (len(need) >= 2 and curses):
            add("提醒", True, t("有 2 個以上 A 槽帶負面詞條時，負面詞條和哪條 A 詞條配成一列無法指定"))
        dlc_c = [i for i in effects if "deepC" in idx[i]["pools"] and not {"deepA", "deepB"} & set(idx[i]["pools"])]
        if dlc and dlc_c:
            shared = any(i not in dlc_c and "deepB" in idx[i]["pools"] for i in effects)   # C without DLC == B
            add("提醒", True, t("DLC 詞條（{names}）只有擁有 DLC 時抽得到；若遊戲以未擁有 DLC 抽取，{then}", names=names(dlc_c),
                               then=t("C 池只會抽到其他所選詞條或少數固定的常見填充詞條") if shared else t("這些槽維持原版隨機")))

    if dlc and mode == "normal":
        dlc_only = [i for i in effects if "normal" in idx[i]["pools"] and "normal_102" not in idx[i]["pools"]]
        if dlc_only:
            add("提醒", True, t("1.03／DLC 新詞條（{names}）：出擊獎勵只有擁有 DLC 時抽得到（未擁有時這些槽維持原版隨機），1.02 舊池商店抽不到",
                               names=names(dlc_only)))

    valid_ids = [i for i in effects if i in idx]
    order = sorted(valid_ids, key=lambda i: (idx[i]["sortId"], i))
    usable = [g for g, v in groups.items() if v["ok"] and (groups_selected is None or g in groups_selected)]
    if groups and not any(v["ok"] for v in groups.values()):
        add("範圍", False, t("沒有任何遺物來源可以抽到這個組合"))
    elif groups and not usable:
        add("範圍", False, t("已勾選的套用範圍都抽不到這個組合，請改勾其他範圍"))
    if source:
        add("依據", True, source)
    ok = all(c["ok"] for c in checks) and bool(usable)
    return {"ok": ok, "checks": checks, "order": order, "groups": groups}
