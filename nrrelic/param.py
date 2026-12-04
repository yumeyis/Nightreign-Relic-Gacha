# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
# Ported from Andre.Formats Param.cs (Smithbox, GPL-3.0).
"""PARAM parsing (port of Andre.Formats/Param.cs Read) + typed in-place access to AttachEffectTableParam.

Row struct ATTACHEFFECT_TABLE_PARAM_ST, 12 bytes, little-endian
(Smithbox.Data/Assets/PARAM/NR/Defs/AttachEffectTableParam.xml):
  +0 u8   disableParam_NT:1 + reserve bits      +1 dummy8[3]
  +4 s32  attachEffectId
  +8 u16  chanceWeight        (base roll weight)
  +10 s16 chanceWeight_dlc    (per Smithbox annotation: used instead of chanceWeight when the DLC is owned,
                               -1 = use base; consistent with retail values but not proven in-game)
Rows sharing a row ID form one roll table.
"""
from __future__ import annotations

import struct
from collections import OrderedDict
from dataclasses import dataclass

F2D_FLAG01, F2D_INTDATAOFFSET, F2D_LONGDATAOFFSET, F2D_OFFSETPARAMTYPE = 0x01, 0x02, 0x04, 0x80


class ParamError(Exception):
    pass


@dataclass
class RowHeader:
    index: int
    id: int
    data_offset: int    # absolute within the param file


class Param:
    """Read-only structural view over a PARAM file located at buf[base:base+size]."""

    def __init__(self, buf: bytearray, base: int, size: int):
        self.buf, self.base, self.size = buf, base, size
        b = base
        if b < 0 or size < 0x30 or b + size > len(buf):
            raise ParamError("PARAM header truncated")
        if buf[b + 0x2C] != 0:
            raise ParamError("big-endian PARAM not supported")
        self.f2d, self.f2e, self.paramdef_format_version = buf[b + 0x2D], buf[b + 0x2E], buf[b + 0x2F]
        self.unk06, self.data_version, self.row_count = struct.unpack_from("<hhH", buf, b + 0x06)
        long_off = bool(self.f2d & F2D_LONGDATAOFFSET)
        if self.f2d & F2D_OFFSETPARAMTYPE:
            type_off, = struct.unpack_from("<q", buf, b + 0x10)
            if not 0 <= type_off < size:
                raise ParamError(f"param type offset 0x{type_off:X} outside param")
            end = buf.find(b"\0", b + type_off, b + size)
            if end == -1:
                raise ParamError("unterminated param type string")
            self.param_type = buf[b + type_off:end].decode("ascii", "replace")
        else:
            self.param_type = buf[b + 0x0C:b + 0x2C].split(b"\0", 1)[0].decode("shift_jis", "replace")
        if long_off or (self.f2d & F2D_FLAG01 and self.f2d & F2D_INTDATAOFFSET):
            hdr = 0x40
        else:
            hdr = 0x30
        row_hdr_size = 0x18 if long_off else 0x0C
        if self.row_count < 0 or hdr + self.row_count * row_hdr_size > size:
            raise ParamError("PARAM row header table truncated")
        self.rows: list[RowHeader] = []
        for i in range(self.row_count):
            if long_off:
                rid, _, doff, _ = struct.unpack_from("<iiqq", buf, b + hdr + i * 0x18)
            else:
                rid, doff, _ = struct.unpack_from("<iII", buf, b + hdr + i * 0x0C)
            if not 0 <= doff < size:
                raise ParamError(f"row #{i} data offset 0x{doff:X} outside param")
            self.rows.append(RowHeader(i, rid, doff))
        self.row_size = (self.rows[1].data_offset - self.rows[0].data_offset) if len(self.rows) > 1 else 0
        if self.row_size and any(r.data_offset + self.row_size > size for r in self.rows):
            raise ParamError("row data runs past the end of the param")


@dataclass
class TableRow:
    table_id: int
    effect_id: int
    weight: int
    weight_dlc: int
    abs_offset: int     # absolute offset of the row data inside the BND buffer
    index: int = -1     # row index within the param (same order as the game's in-memory copy)

    def effective(self, dlc: bool) -> int:
        return self.weight_dlc if (dlc and self.weight_dlc != -1) else self.weight


class AttachEffectTableParam:
    PARAM_TYPE = "ATTACHEFFECT_TABLE_PARAM_ST"
    ROW_SIZE = 12

    def __init__(self, buf: bytearray, base: int, size: int):
        self.p = Param(buf, base, size)
        self.buf = buf
        if self.p.param_type != self.PARAM_TYPE:
            raise ParamError(f"param type {self.p.param_type!r}, expected {self.PARAM_TYPE}")
        if self.p.row_size != self.ROW_SIZE:
            raise ParamError(f"row size {self.p.row_size}, expected {self.ROW_SIZE} (paramdef changed?)")
        self.tables: "OrderedDict[int, list[TableRow]]" = OrderedDict()
        for h in self.p.rows:
            off = base + h.data_offset
            eid, w, wd = struct.unpack_from("<iHh", buf, off + 4)
            self.tables.setdefault(h.id, []).append(TableRow(h.id, eid, w, wd, off, h.index))

    @classmethod
    def from_regulation(cls, reg) -> "AttachEffectTableParam":
        off, size = reg.file_view("AttachEffectTableParam.param")
        return cls(reg.bnd, off, size)

    def table(self, table_id: int) -> list[TableRow]:
        try:
            return self.tables[table_id]
        except KeyError:
            raise ParamError(f"table {table_id} does not exist in AttachEffectTableParam") from None

    def row(self, table_id: int, effect_id: int) -> TableRow:
        hits = [r for r in self.table(table_id) if r.effect_id == effect_id]
        if not hits:
            raise ParamError(f"effect {effect_id} has no row in table {table_id}")
        if len(hits) > 1:
            raise ParamError(f"effect {effect_id} appears {len(hits)} times in table {table_id}")
        return hits[0]

    def set_weight(self, row: TableRow, weight: int, weight_dlc: int) -> None:
        if not 0 <= weight <= 0xFFFF:
            raise ParamError(f"chanceWeight {weight} outside u16")
        if not -1 <= weight_dlc <= 0x7FFF:
            raise ParamError(f"chanceWeight_dlc {weight_dlc} outside -1..32767")
        struct.pack_into("<Hh", self.buf, row.abs_offset + 8, weight, weight_dlc)
        row.weight, row.weight_dlc = weight, weight_dlc
