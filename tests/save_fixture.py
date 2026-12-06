# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Synthetic NR0000.sl2 built with the layout nrrelic.savefile reads. Like tests/fixture.py it proves the reader
and this writer agree, not that they match a retail save."""
from __future__ import annotations

import hashlib
import struct

from nrrelic import savefile as sf

EMPTY = 0xFFFFFFFF
UNIVERSAL_VESSELS = (19000, 19001, 19002, 19010)


def relic_record(handle: int, relic_id: int, effects=(), curses=()) -> bytes:
    def three(xs):
        xs = list(xs) + [-1] * (3 - len(xs))
        return struct.pack("<3I", *(EMPTY if x in (-1, None) else x for x in xs))
    rec = struct.pack("<II", handle, 0x80000000 | relic_id) + struct.pack("<II", relic_id, EMPTY) + three(effects)
    rec += b"\0" * 28 + three(curses) + b"\0" * 12
    assert len(rec) == 80
    return rec


def loadout_block(equipped: dict | None = None, presets=(), hero_vessels: dict | None = None) -> bytes:
    """equipped: {hero type: (vessel id, [6 handles])}; presets: [(hero, name, vessel, [6 handles])];
    hero_vessels: {vessel id: [6 handles]} of hero-specific vessels."""
    equipped, hero_vessels = equipped or {}, dict(hero_vessels or {})
    out = bytearray(b"\0" * 64 + sf.LOADOUT_MARKER)
    for hero in range(1, 11):
        cur, hs = equipped.get(hero, (hero * 1000, [0] * 6))
        out += struct.pack("<BBHI", hero, 0xFF, 0, cur)
        for vid in UNIVERSAL_VESSELS:
            out += struct.pack("<I6I", vid, *(hs if vid == cur else [0] * 6))
        out += b"\0" * (sf.HERO_RECORD - 8 - 4 * sf.VESSEL_RECORD)
        if cur not in UNIVERSAL_VESSELS:
            hero_vessels.setdefault(cur, hs)
    for vid, hs in hero_vessels.items():
        out += struct.pack("<I6I", vid, *hs)
    out += b"\0" * 4
    n = len(presets)
    for i, (hero, pname, vessel, hs) in enumerate(presets):
        rec = struct.pack("<BBBB", 1, hero, 0, n - 1 - i) + pname.encode("utf-16-le").ljust(36, b"\0")[:36]
        rec += b"\0" * 4 + struct.pack("<I6I", vessel, *hs) + b"\0" * 8
        assert len(rec) == sf.PRESET_RECORD
        out += rec
    return bytes(out + b"\0" * sf.PRESET_RECORD * 2)


def handle_of(i: int) -> int:
    """Handle slot_plain gives the i-th relic."""
    return 0xC0800054 + i


def slot_plain(relics: list[tuple], name: str = "Tester", leftovers: list[tuple] = (), weapon: int = 88,
               favorites=(), loadouts: bytes = b"") -> bytes:
    """relics: [(relic_id, effects, curses)] owned; leftovers: same, but not in the inventory."""
    states, owned = [], []
    handle = 0xC0800054
    for i, (rid, effs, curs) in enumerate(list(relics) + list(leftovers)):
        states.append(relic_record(handle, rid, effs, curs))
        if i < len(relics):
            owned.append(handle)
        handle += 1
    if weapon:
        states.insert(0, struct.pack("<II", 0x80000001, 1000000) + b"\0" * (weapon - 8))
    states += [struct.pack("<II", 0, EMPTY)] * (sf.STATE_SLOTS - len(states))
    p = bytearray(sf.STATE_START) + b"".join(states)
    p += b"\0" * sf.NAME_AFTER_STATES
    p += name.encode("utf-16-le").ljust(sf.INVENTORY_AFTER_NAME, b"\0")
    p += struct.pack("<I", len(owned))
    for i, h in enumerate(owned):
        p += struct.pack("<IIIBB", h, 1, i + 1, 1 if i in favorites else 0, 0)
    p += b"\0" * ((sf.INVENTORY_SLOTS - len(owned)) * sf.INVENTORY_ENTRY)
    p += loadouts
    p += b"\0" * (-(len(p) + sf.TAIL) % 16)
    return bytes(p) + hashlib.md5(bytes(p[4:])).digest() + b"\0" * 12


def profile_plain(active: list[bool]) -> bytes:
    p = bytearray(256)
    pos = 128
    p[pos - 61:pos - 61 + 10] = bytes(1 if a else 0 for a in active)
    p[pos:pos + len(sf.FACE_MARKER)] = sf.FACE_MARKER
    return bytes(p)


def _encrypt(plain: bytes, iv: bytes) -> bytes:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    e = Cipher(algorithms.AES(sf.SAVE_KEY), modes.CBC(iv)).encryptor()
    return iv + e.update(plain) + e.finalize()


def build_save(slots: dict[int, bytes]) -> bytes:
    """slots: {index: slot plaintext}; the profile marks exactly those slots active."""
    plains = [slots.get(i, slot_plain([], name="")) for i in range(sf.SLOT_COUNT)]
    plains.append(profile_plain([i in slots for i in range(sf.SLOT_COUNT)]))
    blobs = [_encrypt(p, bytes([i]) * 16) for i, p in enumerate(plains)]
    head = bytearray(0x40 + 32 * len(blobs))
    head[:4] = b"BND4"
    struct.pack_into("<i", head, 12, len(blobs))
    off = len(head)
    for i, b in enumerate(blobs):
        struct.pack_into("<8siii", head, 0x40 + 32 * i, b"\x40\0\0\0\xff\xff\xff\xff", len(b), 0, off)
        off += len(b)
    return bytes(head) + b"".join(blobs)
