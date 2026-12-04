# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
# Ported from SoulsFormats (Smithbox, GPL-3.0): SFUtil, DCX, BND4.
"""Read / patch / write ELDEN RING NIGHTREIGN regulation.bin.

Python port of the parts of Smithbox (Andre.SoulsFormats) needed to edit params in place:
  regulation.bin = [IV 16B] + AES-256-CBC( DCX_ZSTD( BND4{ *.param } ) )

References (local Smithbox checkout, Reference/Smithbox/src/Andre/SoulsFormats/SoulsFormats):
  Util/Keys.cs:33                NR_REGULATION_KEY
  Util/SFUtil.cs:608-688,839-893 Decrypt/EncryptNightreignRegulation, Decrypt/EncryptByteArray
  Formats/DCX.cs:222-256,538-566 DCX_ZSTD header read/write;  Util/SFUtil.cs:350-357 zstd settings
  Binder/BND4/BND4.cs:97-146     BND4 header;  Binder/BinderFileHeader.cs:113-157 file headers
  Binder/Binder.cs               format-byte bit reversal, file header size

Edits are done *in place* on the decompressed BND4 buffer (same-size field writes), so the binder and
PARAM layouts are never re-serialized: offsets, sizes, names and the hash table stay byte-identical.
"""
from __future__ import annotations

import os
import struct
from dataclasses import dataclass
from pathlib import Path

NR_REGULATION_KEY = bytes.fromhex("9a8ee90c4c01a43168a17d9d75e4a7d02107ebcf43d5acb0554f941601b57918")

DCX_HEADER_SIZE = 0x4C
ZSTD_LEVEL = 15        # SFUtil.cs: CompressZstdBytes
ZSTD_WINDOW_LOG = 16


class RegulationError(Exception):
    pass


# ---------------------------------------------------------------------------- AES
def _aes(key: bytes, iv: bytes):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    return Cipher(algorithms.AES(key), modes.CBC(iv))


def decrypt(data: bytes, key: bytes = NR_REGULATION_KEY) -> tuple[bytes, bytes]:
    """Returns (iv, plaintext). Like SFUtil.DecryptByteArray: no padding removal (DCX sizes bound the data)."""
    if len(data) < 16:
        raise RegulationError("encrypted regulation truncated (< 16 bytes)")
    iv, body = data[:16], data[16:]
    if len(body) % 16:
        body += b"\0" * (16 - len(body) % 16)
    d = _aes(key, iv).decryptor()
    return iv, d.update(body) + d.finalize()


def encrypt(plain: bytes, iv: bytes, key: bytes = NR_REGULATION_KEY) -> bytes:
    """Like SFUtil.EncryptByteArray: PKCS7 padding, output = IV || ciphertext."""
    pad = 16 - len(plain) % 16
    plain = plain + bytes([pad]) * pad
    e = _aes(key, iv).encryptor()
    return iv + e.update(plain) + e.finalize()


# ---------------------------------------------------------------------------- DCX
def dcx_type(buf: bytes) -> str:
    if buf[:4] != b"DCX\0":
        return "none"
    return buf[0x28:0x2C].decode("ascii", "replace")


def dcx_decompress(buf: bytes) -> tuple[bytes, bytes]:
    """Returns (header 0x4C bytes, decompressed payload). Supports ZSTD and DFLT."""
    if len(buf) < DCX_HEADER_SIZE:
        raise RegulationError("DCX header truncated")
    if buf[:4] != b"DCX\0":
        raise RegulationError("not a DCX container")
    kind = dcx_type(buf)
    raw_size, packed_size = struct.unpack_from(">II", buf, 0x1C)
    header_end, = struct.unpack_from(">I", buf, 0x14)   # 0x4C for the 0x11000 layout
    consts = struct.unpack_from(">5i4s", buf, 0x04) + struct.unpack_from(">4s", buf, 0x24) + \
        struct.unpack_from(">i", buf, 0x2C) + struct.unpack_from(">i4si", buf, 0x40)
    expect = (0x11000, 0x18, 0x24, 0x44, 0x4C, b"DCS\0", b"DCP\0", 0x20, 0x00010100, b"DCA\0", 8)
    if header_end != DCX_HEADER_SIZE or consts != expect:
        raise RegulationError(f"unexpected DCX header layout: {consts}")
    payload = buf[DCX_HEADER_SIZE:DCX_HEADER_SIZE + packed_size]
    if len(payload) != packed_size:
        raise RegulationError("DCX payload truncated")
    if kind == "ZSTD":
        import zstandard
        out = zstandard.ZstdDecompressor().decompressobj().decompress(payload)
    elif kind == "DFLT":
        import zlib
        out = zlib.decompress(payload)
    elif kind == "KRAK":
        raise RegulationError("DCX_KRAK (Oodle) is not supported; NR retail regulation uses ZSTD")
    else:
        raise RegulationError(f"unsupported DCX compression {kind!r}")
    if len(out) != raw_size:
        raise RegulationError(f"DCX size mismatch: got {len(out)}, header says {raw_size}")
    return bytes(buf[:DCX_HEADER_SIZE]), out


def dcx_compress(header: bytes, data: bytes) -> bytes:
    """Recompress with the same DCX type as `header` (Smithbox default: keep the read compression)."""
    kind = dcx_type(header)
    if kind == "ZSTD":
        import zstandard
        params = zstandard.ZstdCompressionParameters.from_level(
            ZSTD_LEVEL, source_size=len(data), window_log=ZSTD_WINDOW_LOG, write_content_size=False)
        packed = zstandard.ZstdCompressor(compression_params=params).compress(data)
    elif kind == "DFLT":
        import zlib
        packed = zlib.compress(data, 9)
    else:
        raise RegulationError(f"cannot recompress DCX type {kind!r}")
    h = bytearray(header)
    struct.pack_into(">II", h, 0x1C, len(data), len(packed))
    out = bytes(h) + packed
    if len(out) % 0x10:
        out += b"\0" * (0x10 - len(out) % 0x10)
    return out


# ---------------------------------------------------------------------------- BND4
def _reverse_bits(b: int) -> int:
    return int(f"{b:08b}"[::-1], 2)


FMT_BIGENDIAN, FMT_IDS, FMT_NAMES1, FMT_NAMES2, FMT_LONGOFF, FMT_COMPRESSION = 0x01, 0x02, 0x04, 0x08, 0x10, 0x20


@dataclass
class BinderEntry:
    index: int
    name: str
    id: int
    flags: int
    data_offset: int
    size: int           # compressedSize (== stored size)

    @property
    def basename(self) -> str:
        return self.name.replace("\\", "/").rsplit("/", 1)[-1]


@dataclass
class BND4:
    version: str
    unicode: bool
    format: int
    extended: int
    entries: list[BinderEntry]

    @classmethod
    def parse(cls, buf: bytes) -> "BND4":
        if len(buf) < 0x40:
            raise RegulationError("BND4 header truncated")
        if buf[:4] != b"BND4":
            raise RegulationError("not a BND4 binder")
        if buf[0x09]:
            raise RegulationError("big-endian BND4 is not supported")
        bit_big_endian = not buf[0x0A]
        count, = struct.unpack_from("<i", buf, 0x0C)
        if struct.unpack_from("<q", buf, 0x10)[0] != 0x40:
            raise RegulationError("unexpected BND4 header size")
        version = buf[0x18:0x20].split(b"\0", 1)[0].decode("ascii", "replace")
        header_size, = struct.unpack_from("<q", buf, 0x20)
        unicode = bool(buf[0x30])
        raw = buf[0x31]
        reverse = bit_big_endian or (raw & 1 and not raw & 0x80)        # Binder.ReadFormat
        fmt = raw if reverse else _reverse_bits(raw)
        extended = buf[0x32]
        expect = (0x10 + (8 if fmt & FMT_LONGOFF else 4) + (8 if fmt & FMT_COMPRESSION else 0)
                  + (4 if fmt & FMT_IDS else 0) + (4 if fmt & (FMT_NAMES1 | FMT_NAMES2) else 0)
                  + (8 if fmt == FMT_NAMES1 else 0))
        if header_size != expect:
            raise RegulationError(f"BND4 file header size 0x{header_size:X} != expected 0x{expect:X} (format 0x{fmt:02X})")
        if count < 0 or 0x40 + count * header_size > len(buf):
            raise RegulationError("BND4 file header table truncated")
        entries = []
        for i in range(count):
            p = 0x40 + i * header_size
            flags = buf[p] if bit_big_endian else _reverse_bits(buf[p])
            if buf[p + 1:p + 4] != b"\0\0\0" or struct.unpack_from("<i", buf, p + 4)[0] != -1:
                raise RegulationError(f"bad BND4 file header #{i}")
            size, = struct.unpack_from("<q", buf, p + 8)
            q = p + 0x10
            if fmt & FMT_COMPRESSION:
                q += 8
            if fmt & FMT_LONGOFF:
                off, = struct.unpack_from("<q", buf, q); q += 8
            else:
                off, = struct.unpack_from("<I", buf, q); q += 4
            if off < 0 or size < 0 or off + size > len(buf):
                raise RegulationError(f"BND4 entry #{i} data (0x{off:X}+{size}) outside binder")
            fid = -1
            if fmt & FMT_IDS:
                fid, = struct.unpack_from("<i", buf, q); q += 4
            name = ""
            if fmt & (FMT_NAMES1 | FMT_NAMES2):
                noff, = struct.unpack_from("<I", buf, q)
                if noff >= len(buf):
                    raise RegulationError(f"unterminated name in BND4 file header #{i}")
                if unicode:
                    end = noff
                    while buf[end:end + 2] != b"\0\0":
                        end += 2
                        if end + 2 > len(buf):
                            raise RegulationError(f"unterminated name in BND4 file header #{i}")
                    name = buf[noff:end].decode("utf-16-le")
                else:
                    end = buf.find(b"\0", noff)
                    if end == -1:
                        raise RegulationError(f"unterminated name in BND4 file header #{i}")
                    name = buf[noff:end].decode("shift_jis", "replace")
            entries.append(BinderEntry(i, name, fid, flags, off, size))
        return cls(version, unicode, fmt, extended, entries)

    def find(self, basename: str) -> BinderEntry:
        want = basename.lower()
        for e in self.entries:
            if e.basename.lower() == want:
                if e.flags & 0x01:
                    raise RegulationError(f"{e.name} is individually DCX-compressed; in-place edit unsupported")
                return e
        raise RegulationError(f"{basename} not found in regulation binder")


# ---------------------------------------------------------------------------- Regulation
class Regulation:
    """Decrypted + decompressed regulation; `bnd` is a mutable bytearray edited in place."""

    def __init__(self, raw: bytes):
        self.encrypted = raw[:4] not in (b"DCX\0", b"BND4")
        if self.encrypted:
            self.iv, plain = decrypt(raw)
        else:
            self.iv, plain = bytes(16), raw
        if plain[:4] == b"DCX\0":
            self.dcx_header, inner = dcx_decompress(plain)
        else:
            self.dcx_header, inner = None, plain
        self.bnd = bytearray(inner)
        self.binder = BND4.parse(self.bnd)

    @classmethod
    def load(cls, path: str | os.PathLike) -> "Regulation":
        return cls(Path(path).read_bytes())

    @property
    def compression(self) -> str:
        return dcx_type(self.dcx_header) if self.dcx_header else "none"

    def file_view(self, basename: str) -> tuple[int, int]:
        """(absolute offset, size) of a binder member inside self.bnd."""
        e = self.binder.find(basename)
        return e.data_offset, e.size

    def to_bytes(self, iv: bytes | None = None) -> bytes:
        data = bytes(self.bnd)
        if self.dcx_header is not None:
            data = dcx_compress(self.dcx_header, data)
        if self.encrypted:
            data = encrypt(data, self.iv if iv is None else iv)
        return data

    def save(self, path: str | os.PathLike, iv: bytes | None = None) -> None:
        """Write atomically (tmp file + rename). Never call this on the only copy of the vanilla file."""
        path = Path(path)
        data = self.to_bytes(iv)
        if Regulation(data).bnd != self.bnd:  # self-check: output must decode back to the same binder
            raise RegulationError("round-trip self-check failed; nothing written")
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
