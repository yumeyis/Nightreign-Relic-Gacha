# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Legality audit of the relics already in a save (docs/save-audit.md §2).

Unlike rules.check (a combination the user is about to force), this judges finished relics: the relic ID, the
effect count for its size, the pool its effects can come from, duplicates / compatibility groups, the (sortId, ID)
order, deep-relic curse pairing per row, fixed effects of unique relics and duplicate unique relics.

Bundled data only (data/effects.json pools with DLC weights): a save does not tell whether the player owns the
DLC, so DLC effects are accepted on reward / 1.03 relics (docs/normal-relics.md N3).
"""
from __future__ import annotations

import json

from .i18n import name_of, t
from .paths import DATA_DIR
from .savefile import SaveFile, SaveRelic, SaveSlot

ERROR, WARN = "error", "warn"
DEEP_POOLS = {"deepA", "deepB", "deepC"}
NORMAL_POOL = {"store_102": "normal_102", "store_103": "normal", "reward": "normal"}
DUPLICATE_OK = {2070}       # official 1.03.2 notes: duplicates of 2070 could be obtained through a bug


def load_relic_index() -> dict[int, dict]:
    return {r["id"]: r for r in json.loads((DATA_DIR / "relics.json").read_text(encoding="utf-8"))}


def _label(i: int, idx: dict[int, dict]) -> str:
    return f"{i} {name_of(idx[i])}" if i in idx else str(i)


def audit_relic(r: SaveRelic, ridx: dict[int, dict], eidx: dict[int, dict]) -> list[dict]:
    """[{level, msg}] for one relic; empty = legal."""
    out: list[dict] = []

    def add(level: str, msg: str) -> None:
        out.append({"level": level, "msg": msg})

    def names(ids) -> str:
        return t("、").join(_label(i, eidx) for i in ids)

    rel = ridx.get(r.relic_id)
    if rel is None:
        add(ERROR, t("遺物 ID {id} 不是遊戲會發放的遺物（測試／道具 row 或不存在的 ID）", id=r.relic_id))
        return out
    if rel["group"] == "illegal":
        add(ERROR, t("遺物 ID {id} 是收藏紀錄用的 row（20000–30035），遊戲不會發放，常見於作弊器", id=r.relic_id))
        return out

    effs = [e for e in r.effects if e != -1]
    curses = [c for c in r.curses if c != -1]
    unknown = [i for i in effs + curses if i not in eidx]
    if unknown:
        add(ERROR, t("未知詞條 ID: {ids}", ids=unknown))
        return out

    if rel["group"] == "unique":
        fixed = [e for e in (rel["fixedEffects"] or []) if e != -1]
        if sorted(effs) != sorted(fixed):
            add(ERROR, t("唯一遺物的固定詞條被修改：應為 {want}，實際為 {got}", want=names(fixed), got=names(effs) or "—"))
        if curses:
            add(ERROR, t("唯一遺物不會有負面詞條: {names}", names=names(curses)))
        return out

    slots = rel["slots"]
    first_empty = r.effects.index(-1) if -1 in r.effects else 3
    if any(e != -1 for e in r.effects[first_empty:]):
        add(ERROR, t("正面詞條之間有空槽（空槽只能在最後）"))
    if len(effs) != slots:
        add(ERROR, t("詞條數 {n} 與遺物尺寸不符（應為 {size} 條）", n=len(effs), size=slots))

    bad_kind = [i for i in effs if eidx[i]["isCurse"]]
    if bad_kind:
        add(ERROR, t("負面詞條出現在正面欄位: {names}", names=names(bad_kind)))

    if rel["isDeep"]:
        miss = [i for i in effs if i not in bad_kind and not DEEP_POOLS & set(eidx[i]["pools"])]
        if miss:
            add(ERROR, t("不在深夜遺物詞條池（權重 0 或不在表內）: {names}", names=names(miss)))
        other = "deepC" if rel["group"] == "deep_102" else "deepB"
        own = "deepB" if other == "deepC" else "deepC"
        odd = [i for i in effs if i not in miss and i not in bad_kind
               and set(eidx[i]["pools"]) & DEEP_POOLS == {other}]
        if odd:
            add(WARN, t("{names} 只在 {other} 池，這件遺物的版本照理只抽 {own} 池（可能只是 ID 與實際模板不同）",
                        names=names(odd), other=other[-1], own=own[-1]))
        for row, (e, c) in enumerate(zip(r.effects, r.curses), 1):
            if c != -1 and not eidx[c]["isCurse"]:
                add(ERROR, t("第 {row} 列的負面欄位放了正面詞條: {name}", row=row, name=_label(c, eidx)))
            if e == -1:
                if c != -1:
                    add(ERROR, t("第 {row} 列沒有正面詞條，卻有負面詞條", row=row))
                continue
            if eidx[e]["needsCurse"] and c == -1:
                add(ERROR, t("第 {row} 列 {name} 是 A 池（需詛咒）詞條，必須搭配負面詞條", row=row, name=_label(e, eidx)))
            if c != -1 and "deepA" not in eidx[e]["pools"]:
                add(ERROR, t("第 {row} 列 {name} 不是 A 池詞條，不會帶負面詞條", row=row, name=_label(e, eidx)))
    else:
        pool = NORMAL_POOL.get(rel["group"], "normal")
        miss = [i for i in effs if i not in bad_kind and pool not in eidx[i]["pools"]]
        if miss:
            where = t("1.02 舊池") if pool == "normal_102" else t("一般遺物詞條池")
            add(ERROR, t("不在{where}（Boss 專屬／深夜專屬／未實裝）: {names}", where=where, names=names(miss)))
        if curses:
            add(ERROR, t("一般遺物不會有負面詞條: {names}", names=names(curses)))

    allx = effs + curses
    dup = sorted({i for i in allx if allx.count(i) > 1})
    if dup:
        add(ERROR, t("詞條重複: {names}", names=names(dup)))
    seen: dict[int, int] = {}
    for i in allx:
        c = eidx[i]["compatibilityId"]
        if c != -1 and c in seen and seen[c] != i:
            add(ERROR, t("{a} ↔ {b} 屬於同一互斥組 {c}", a=_label(seen[c], eidx), b=_label(i, eidx), c=c))
        seen.setdefault(c, i)

    order = sorted(effs, key=lambda i: (eidx[i]["sortId"], i))
    if effs != order:
        add(ERROR, t("詞條順序錯誤：應依 (sortId, ID) 排成 {order}", order=" → ".join(str(i) for i in order)))
    return out


def save_presets(s: SaveSlot, rows: list[dict]) -> list[dict]:
    """Read-only combinations (nrrelic/combos.py shape + source/readonly/unresolved) of one character slot:
    the relics each Nightfarer has equipped right now, then the in-game presets. Relic handles are resolved to
    the slot's owned relics; a handle with no owned relic leaves the slot empty and counts as unresolved."""
    from .combos import HERO_ZH, HEROES, make_slot
    from .i18n import EN, get_language
    by_handle = {r["handle"]: r for r in rows}

    def combo(cid: str, name: str, hero_type: int, vessel: int, handles: list[int], source: str) -> dict:
        slots, unresolved = [], 0
        for h in handles:
            r = by_handle.get(h) if h else None
            unresolved += bool(h and r is None)
            slots.append(make_slot(r["id"], r["rawEffects"], r["rawCurses"]) if r else None)
        hero = HEROES[hero_type - 1] if 1 <= hero_type <= len(HEROES) else ""
        return {"id": cid, "name": name, "hero": hero, "vessel": vessel or None, "note": "",
                "normal": slots[:3], "deep": slots[3:], "readonly": True, "source": source,
                "unresolved": unresolved, "handles": list(handles)}

    out = []
    equipped = {}
    for e in s.equipped:
        if any(e.handles):
            equipped[e.hero] = (e.vessel, list(e.handles))
            en = HEROES[e.hero - 1]
            hero = en if get_language() == EN else HERO_ZH[en]
            out.append(combo(f"save:{s.index}:eq:{e.hero}", t("目前裝備：{hero}", hero=hero), e.hero, e.vessel,
                             e.handles, "equipped"))
    for n, p in enumerate(s.presets):
        c = combo(f"save:{s.index}:p:{n}", p.name or t("（無名稱）"), p.hero, p.vessel, p.handles, "preset")
        c["equipped"] = equipped.get(p.hero) == (p.vessel, list(p.handles))
        out.append(c)
    return out


def audit_save(save: SaveFile, ridx: dict[int, dict], eidx: dict[int, dict]) -> dict:
    """JSON-ready result for both UIs: {path, slots:[{index, name, total, bad, warn, leftovers, checksumOk,
    relics:[{id, name, color, deep, favorite, handle, size, unique, rawEffects, rawCurses, sig, effects, curses,
    status, issues}]}], total, bad, warn}. `sig` = content key shared with nrrelic/combos.py."""
    from .combos import relic_sig
    slots = []
    for s in save.slots:
        uniques: dict[int, int] = {}
        for r in s.relics:
            rel = ridx.get(r.relic_id)
            if rel and rel["group"] == "unique":
                uniques[r.relic_id] = uniques.get(r.relic_id, 0) + 1
        rows = []
        for r in s.relics:
            issues = audit_relic(r, ridx, eidx)
            n = uniques.get(r.relic_id, 0)
            if n > 1:
                if r.relic_id in DUPLICATE_OK:
                    issues.append({"level": WARN, "msg": t("重複持有 {n} 件；1.03.2 以前可因 bug 重複取得，可能是正常遊玩的結果", n=n)})
                else:
                    issues.append({"level": ERROR, "msg": t("唯一遺物重複持有 {n} 件", n=n)})
            rel = ridx.get(r.relic_id)
            status = "bad" if any(i["level"] == ERROR for i in issues) else "warn" if issues else "ok"
            rows.append({
                "id": r.relic_id, "name": name_of(rel) if rel else "?", "color": rel["color"] if rel else -1,
                "deep": bool(rel and rel["isDeep"]), "favorite": r.favorite,
                "handle": r.handle, "size": rel["slots"] if rel else 0, "unique": bool(rel and rel["group"] == "unique"),
                "rawEffects": list(r.effects), "rawCurses": list(r.curses),
                "sig": relic_sig(r.relic_id, r.effects, r.curses),
                "effects": [{"id": e, "name": name_of(eidx[e]) if e in eidx else "?"} for e in r.effects if e != -1],
                "curses": [{"id": c, "name": name_of(eidx[c]) if c in eidx else "?"} if c != -1 else None
                           for c in r.curses],
                "status": status, "issues": issues})
        slots.append({"index": s.index, "name": s.name or t("（無名稱）"), "total": len(rows),
                      "bad": sum(x["status"] == "bad" for x in rows), "warn": sum(x["status"] == "warn" for x in rows),
                      "leftovers": s.leftovers, "checksumOk": s.checksum_ok, "note": s.note, "relics": rows,
                      "presets": save_presets(s, rows), "loadoutNote": s.loadout_note})
    return {"path": str(save.path), "slots": slots, "total": sum(s["total"] for s in slots),
            "bad": sum(s["bad"] for s in slots), "warn": sum(s["warn"] for s in slots)}
