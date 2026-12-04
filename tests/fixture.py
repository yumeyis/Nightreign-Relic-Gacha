# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Build a synthetic NR-style regulation.bin from data/raw/Param/AttachEffectTableParam.csv.

Layout follows SoulsFormats writers (BND4 format 0x2E, PARAM Format2D 0x85 / Format2E 0x03 with 64-bit
row headers, DCX_ZSTD, AES-256-CBC zero IV + PKCS7). It is NOT the retail file; it exercises our parser
and writer on the real row data. Run `regtool.py selftest/info` on a real regulation.bin to confirm.
"""
from __future__ import annotations

import csv
import struct
from pathlib import Path

from nrrelic.regulation import DCX_HEADER_SIZE, _reverse_bits, dcx_compress, encrypt

ROOT = Path(__file__).resolve().parent.parent


def build_param(param_type: str, rows: list[tuple[int, bytes]], row_size: int) -> bytes:
    n = len(rows)
    hdr = 0x40
    data_start = hdr + n * 0x18
    type_off = data_start + n * row_size
    out = bytearray(type_off)
    struct.pack_into("<IhhhH", out, 0, type_off, 0, 0, 1, n)      # strings, 0, unk06, dataVersion, rowCount
    struct.pack_into("<iq", out, 0x0C, 0, type_off)
    out[0x2C:0x30] = bytes([0, 0x85, 0x03, 0])
    struct.pack_into("<qq", out, 0x30, data_start, 0)
    for i, (rid, data) in enumerate(rows):
        assert len(data) == row_size
        struct.pack_into("<iiqq", out, hdr + i * 0x18, rid, 0, data_start + i * row_size, 0)
        out[data_start + i * row_size:data_start + (i + 1) * row_size] = data
    out += param_type.encode("ascii") + b"\0"
    while len(out) % 0x10:
        out += b"\0"
    return bytes(out)


def build_bnd4(files: list[tuple[str, bytes]]) -> bytes:
    fmt = 0x2E                      # IDs | Names1 | Names2 | Compression (SoulsFormats default)
    entry = 0x24
    n = len(files)
    names_off = 0x40 + n * entry
    names = bytearray()
    name_offsets = []
    for name, _ in files:
        name_offsets.append(names_off + len(names))
        names += name.encode("utf-16-le") + b"\0\0"
    data_off = names_off + len(names)
    data_off += (-data_off) % 0x10
    out = bytearray(data_off)
    out[0:4] = b"BND4"
    out[0x0A] = 1                    # !BitBigEndian
    struct.pack_into("<iq8sqq", out, 0x0C, n, 0x40, b"26013012", entry, data_off)
    out[0x30], out[0x31], out[0x32] = 1, _reverse_bits(fmt), 0
    out[names_off:names_off + len(names)] = names
    for i, (name, data) in enumerate(files):
        p = 0x40 + i * entry
        out[p] = _reverse_bits(0x02)
        struct.pack_into("<iqqIiI", out, p + 4, -1, len(data), len(data), len(out), i, name_offsets[i])
        out += data
        while len(out) % 0x10:
            out += b"\0"
    return bytes(out)


def build_regulation() -> bytes:
    rows = []
    with open(ROOT / "data/raw/Param/AttachEffectTableParam.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append((int(r["ID"]), struct.pack("<B3xiHh", int(r["unknown_0"]), int(r["attachEffectId"]),
                                                   int(r["chanceWeight"]), int(r["chanceWeight_dlc"]))))
    dummy = build_param("DUMMY_PARAM_ST", [(i, struct.pack("<ii", i, -i)) for i in range(5)], 8)
    pre = "N:\\GR\\data\\Param\\param\\GameParam\\"
    bnd = build_bnd4([(pre + "ActionButtonParam.param", dummy),
                      (pre + "AttachEffectTableParam.param", build_param("ATTACHEFFECT_TABLE_PARAM_ST", rows, 12)),
                      (pre + "ZzzParam.param", dummy)])
    hdr = bytearray(DCX_HEADER_SIZE)
    struct.pack_into(">4siiiii4s", hdr, 0, b"DCX\0", 0x11000, 0x18, 0x24, 0x44, 0x4C, b"DCS\0")
    struct.pack_into(">4s4sib3xii", hdr, 0x24, b"DCP\0", b"ZSTD", 0x20, 15, 0, 0)
    struct.pack_into(">i4si", hdr, 0x40, 0x00010100, b"DCA\0", 8)
    return encrypt(dcx_compress(bytes(hdr), bnd), bytes(16))
