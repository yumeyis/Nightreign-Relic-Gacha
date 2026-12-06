# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Read-only parser for the relics in an ELDEN RING NIGHTREIGN PC save (NR0000.sl2 / seamless co-op .co2).

Layout (facts cross-checked against several community save tools, see docs/save-audit.md §1; never written):

  file      BND4: "BND4" @0, entry count u32 @12, 32-byte entry headers from 0x40
            (magic 40 00 00 00 FF FF FF FF, size u32 @+8, data offset u32 @+16)
  entry     [IV 16 B] + AES-128-CBC(plaintext); USERDATA_00..09 = character slots, USERDATA_10 = profile
  plaintext [4 B ?] ... MD5(plaintext[4 : len-28]) stored at [len-28 : len-12], 12 B padding at the end
  slot      item-state table from 0x14, 5120 variable-size records keyed by the handle's top nibble
            (0xC = relic 80 B, 0x9 = armor 16 B, 0x8 = weapon 88 B (some tools: 80 B), anything else 8 B)
            relic: handle u32 @0, item id u32 @4 (& 0xFFFFFF = EquipParamAntique row), effects u32 @0x10/14/18,
            curses u32 @0x38/3C/40; empty effect = 0xFFFFFFFF (or 0)
            character name (UTF-16LE, ≤16) at table end + 0x94; inventory count u32 at name + 0x5B8, then
            3065 × 14-B entries (handle u32, quantity u32, acquisition u32, favorite u8, new u8)
  Relic records whose handle is not in the inventory are leftovers of sold/removed relics and are ignored.

Loadouts (only one community source, alfizari's save editor `src/vessel_handler.py`; see docs/save-audit.md §4):

  block     starts right after the 20-byte marker LOADOUT_MARKER (searched; no known fixed offset)
  heroes    10 × 120 B: hero type u8 (1..10 = Wylder..Undertaker), current preset u8 (0xFF = none), 2 B,
            current vessel u32, then 4 × 28-B vessel records of the 4 universal vessels (each hero has its own copy)
  vessels   28-B records (vessel id u32 + 6 relic handles u32; 0-2 normal, 3-5 deep; 0 = empty) of the
            hero-specific vessels, until a vessel id of 0 (4 B)
  presets   up to 100 × 80-B records: used u8, hero type u8, ? u8, counter u8 (0 = newest), name UTF-16LE 36 B,
            4 B, vessel id u32 @44, 6 relic handles @48, timestamp? u64 @72. hero type 0 = free record.
            The source stops at the second record whose counter is 0.
  The relics equipped right now are the 6 handles of the current vessel's record.
"""
from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass, field
from pathlib import Path

SAVE_KEY = bytes.fromhex("18f6326605bd178a5524523ac0a0c609")
SLOT_COUNT = 10
STATE_START = 0x14
STATE_SLOTS = 5120
NAME_AFTER_STATES = 0x94
INVENTORY_AFTER_NAME = 0x5B8
INVENTORY_SLOTS = 3065
INVENTORY_ENTRY = 14
TAIL = 28                                   # 16 B MD5 + 12 B padding at the end of every plaintext
RELIC, ARMOR, WEAPON = 0xC, 0x9, 0x8
EMPTY_EFFECTS = (0xFFFFFFFF, 0)
LOADOUT_MARKER = bytes.fromhex("C2000300002C000003000A0004004600" "64000000")
HERO_COUNT = 10
HERO_RECORD = 120
VESSEL_RECORD = 28
MAX_VESSEL_RECORDS = 200                    # sanity bound of the vessel list (the game has ~70 vessels)
PRESET_RECORD = 80
MAX_PRESETS = 100
FACE_MARKER = b"'\x00\x00FACE"              # USERDATA_10: the 10 slot-active bytes start 61 bytes before it


class SaveError(Exception):
    pass


@dataclass
class SaveRelic:
    handle: int
    relic_id: int                           # EquipParamAntique row id
    effects: list[int]                      # 3 positive effects, -1 = empty (save order)
    curses: list[int]                       # 3 curses, -1 = empty; curse i belongs to effect i
    favorite: bool = False
    acquisition: int = 0


@dataclass
class SavePreset:
    hero: int                               # 1..10 (AntiqueStandParam heroType)
    name: str
    vessel: int                             # AntiqueStandParam row id
    handles: list[int]                      # 6 relic handles, 0-2 normal, 3-5 deep; 0 = empty
    counter: int = 0                        # 0 = newest


@dataclass
class SaveEquipped:
    hero: int
    vessel: int                             # current vessel
    handles: list[int]                      # its 6 relic handles (all 0 if the record was not found)


@dataclass
class SaveSlot:
    index: int
    name: str
    relics: list[SaveRelic] = field(default_factory=list)
    checksum_ok: bool = True
    leftovers: int = 0                      # relic records not referenced by the inventory (sold / removed)
    note: str = ""                          # parse fallback used, if any
    presets: list[SavePreset] = field(default_factory=list)
    equipped: list[SaveEquipped] = field(default_factory=list)
    loadout_note: str = ""                  # why loadouts could not be read, if they could not


@dataclass
class SaveFile:
    path: Path
    slots: list[SaveSlot]


def _decrypt(blob: bytes) -> bytes:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    if len(blob) < 32 or (len(blob) - 16) % 16:
        raise SaveError("bad encrypted entry size")
    d = Cipher(algorithms.AES(SAVE_KEY), modes.CBC(blob[:16])).decryptor()
    return d.update(blob[16:]) + d.finalize()


def bnd4_entries(data: bytes) -> list[bytes]:
    if data[:4] != b"BND4" or len(data) < 0x40:
        raise SaveError("not a Nightreign save (no BND4 header)")
    count = struct.unpack_from("<i", data, 12)[0]
    if not 0 < count < 64:
        raise SaveError(f"bad BND4 entry count {count}")
    out = []
    for i in range(count):
        h = 0x40 + 32 * i
        if data[h:h + 8] != b"\x40\0\0\0\xff\xff\xff\xff":
            raise SaveError(f"bad BND4 entry header {i}")
        size, off = struct.unpack_from("<i", data, h + 8)[0], struct.unpack_from("<i", data, h + 16)[0]
        if size < 0 or off < 0 or off + size > len(data):
            raise SaveError(f"BND4 entry {i} out of range")
        out.append(data[off:off + size])
    return out


def checksum_ok(plain: bytes) -> bool:
    return len(plain) > TAIL + 4 and hashlib.md5(plain[4:-TAIL]).digest() == plain[-TAIL:-TAIL + 16]


def _walk_states(p: bytes, weapon_size: int) -> tuple[list[tuple[int, int]], int] | None:
    """[(offset, handle)] of relic records and the table end, or None if the walk runs off the data."""
    sizes = {RELIC: 80, ARMOR: 16, WEAPON: weapon_size}
    off, relics, limit = STATE_START, [], len(p) - TAIL
    for _ in range(STATE_SLOTS):
        if off + 8 > limit:
            return None
        h = struct.unpack_from("<I", p, off)[0]
        kind = h >> 28 if h else 0
        if kind == RELIC:
            if off + 80 > limit:
                return None
            relics.append((off, h))
        off += sizes.get(kind, 8)
    return relics, off


def _effects(p: bytes, off: int) -> list[int]:
    return [-1 if v in EMPTY_EFFECTS else v for v in struct.unpack_from("<3I", p, off)]


def _name(p: bytes, off: int, size: int = 32) -> str:
    raw = p[off:off + size]
    units = [raw[i:i + 2] for i in range(0, len(raw) - 1, 2)]
    if b"\0\0" in units:
        units = units[:units.index(b"\0\0")]
    return b"".join(units).decode("utf-16-le", errors="replace")


def _inventory(p: bytes, name_off: int) -> dict[int, tuple[bool, int]] | None:
    """{handle: (favorite, acquisition)} of relic inventory entries, or None if the table does not fit."""
    start = name_off + INVENTORY_AFTER_NAME + 4
    if start + INVENTORY_SLOTS * INVENTORY_ENTRY > len(p) - TAIL:
        return None
    count = struct.unpack_from("<I", p, start - 4)[0]
    if count > INVENTORY_SLOTS:
        return None
    out = {}
    for i in range(INVENTORY_SLOTS):
        h, _qty, acq, fav, _new = struct.unpack_from("<IIIBB", p, start + i * INVENTORY_ENTRY)
        if h >> 28 == RELIC:
            out[h] = (bool(fav), acq)
    return out


def parse_slot(index: int, plain: bytes) -> SaveSlot:
    """Relics of one decrypted USERDATA_0x entry."""
    # The weapon record size differs between community tools (88 / 80 B). A wrong size desyncs the walk, which
    # then finds other relic records and no matching inventory: keep the layout with the most owned relics.
    best, best_score = None, (-1, -1)
    for wsize in (88, 80):
        walk = _walk_states(plain, wsize)
        if walk is None:
            continue
        relics, end = walk
        inv = _inventory(plain, end + NAME_AFTER_STATES)
        score = (inv is not None, sum(h in inv for _, h in relics) if inv is not None else 0)
        if score > best_score:
            best, best_score = (relics, end, inv), score
    if best is None:
        raise SaveError(f"USERDATA_{index:02d}: item table does not fit")
    relics, end, inv = best
    slot = SaveSlot(index, _name(plain, end + NAME_AFTER_STATES), checksum_ok=checksum_ok(plain))
    if inv is None:
        slot.note = "inventory not found: all relic records listed"
    for off, h in relics:
        if inv is not None and h not in inv:
            slot.leftovers += 1
            continue
        fav, acq = inv.get(h, (False, 0)) if inv is not None else (False, 0)
        item = struct.unpack_from("<I", plain, off + 4)[0]
        slot.relics.append(SaveRelic(h, item & 0xFFFFFF, _effects(plain, off + 0x10), _effects(plain, off + 0x38),
                                     favorite=fav, acquisition=acq))
    slot.relics.sort(key=lambda r: r.acquisition)
    try:
        slot.equipped, slot.presets = parse_loadouts(plain)
    except (SaveError, struct.error) as e:
        slot.loadout_note = str(e)
    return slot


def _handles(p: bytes, off: int) -> list[int]:
    return [h if h >> 28 == RELIC else 0 for h in struct.unpack_from("<6I", p, off)]


def parse_loadouts(p: bytes) -> tuple[list[SaveEquipped], list[SavePreset]]:
    """Equipped relics per hero and the saved presets. Raises SaveError if the block is missing or implausible."""
    pos = p.find(LOADOUT_MARKER)
    if pos < 0:
        raise SaveError("loadout marker not found")
    off, limit = pos + len(LOADOUT_MARKER), len(p) - TAIL
    if off + HERO_COUNT * HERO_RECORD > limit:
        raise SaveError("loadout block truncated")
    heroes = []                             # (hero, current vessel, {universal vessel id: handles})
    for _ in range(HERO_COUNT):
        hero, cur_vessel = p[off], struct.unpack_from("<I", p, off + 4)[0]
        if not 1 <= hero <= HERO_COUNT:
            raise SaveError(f"unexpected hero type {hero}")
        universal = {}
        for k in range(4):
            r = off + 8 + k * VESSEL_RECORD
            universal[struct.unpack_from("<I", p, r)[0]] = _handles(p, r + 4)
        heroes.append((hero, cur_vessel, universal))
        off += HERO_RECORD
    vessels: dict[int, list[int]] = {}
    for _ in range(MAX_VESSEL_RECORDS):
        if off + 4 > limit:
            raise SaveError("vessel list truncated")
        vid = struct.unpack_from("<I", p, off)[0]
        off += 4
        if vid == 0:
            break
        if off + 24 > limit:
            raise SaveError("vessel list truncated")
        vessels.setdefault(vid, _handles(p, off))
        off += 24
    else:
        raise SaveError("vessel list has no end")
    equipped = [SaveEquipped(h, cv, list(uni.get(cv) or vessels.get(cv) or [0] * 6)) for h, cv, uni in heroes]
    presets, zero_seen = [], False
    for _ in range(MAX_PRESETS):
        if off + PRESET_RECORD > limit:
            break
        hero, counter = p[off + 1], p[off + 3]
        if hero > HERO_COUNT:
            raise SaveError(f"unexpected preset hero type {hero}")
        if hero:
            presets.append(SavePreset(hero, _name(p, off + 4, 36), struct.unpack_from("<I", p, off + 44)[0],
                                      _handles(p, off + 48), counter))
        off += PRESET_RECORD
        if counter == 0:
            if zero_seen:
                break
            zero_seen = True
    return equipped, presets


def active_slots(profile: bytes) -> list[bool] | None:
    pos = profile.find(FACE_MARKER)
    if pos < 61:
        return None
    flags = profile[pos - 61:pos - 61 + SLOT_COUNT]
    return [b == 1 for b in flags] if all(b in (0, 1) for b in flags) else None


def read_save(path: str | Path) -> SaveFile:
    path = Path(path)
    try:
        data = path.read_bytes()
    except OSError as e:
        raise SaveError(str(e)) from None
    return parse_save(data, path)


def parse_save(data: bytes, path: str | Path) -> SaveFile:
    """Parse the bytes of a save file; path is only reported back (e.g. the name of an uploaded file)."""
    entries = bnd4_entries(data)
    if len(entries) < SLOT_COUNT:
        raise SaveError(f"only {len(entries)} BND4 entries")
    active = None
    if len(entries) > SLOT_COUNT:
        try:
            active = active_slots(_decrypt(entries[SLOT_COUNT]))
        except SaveError:
            active = None
    slots = []
    for i in range(SLOT_COUNT):
        if active is not None and not active[i]:
            continue
        slot = parse_slot(i, _decrypt(entries[i]))
        if active is None and not slot.name and not slot.relics:
            continue
        slots.append(slot)
    return SaveFile(path, slots)
