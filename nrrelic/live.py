# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
# Ported from Smithbox Param Reloader (ParamReloader.cs, SoulsMemoryHandler.cs; GPL-3.0).
"""Live (in-memory) editing of AttachEffectTableParam in a running nightreign.exe — Windows only.

Python port of Smithbox's Param Reloader (the F5 "reload param" action):
  Smithbox.Program/Editors/Param Editor/Tools/Memory/ParamReloader.cs   ReloadMemoryParams / WriteMemoryPARAM
  Smithbox.Program/Editors/Param Editor/Tools/Memory/SoulsMemoryHandler.cs  OpenProcess, ReadModuleSafely,
      TryFindOffsetFromAOB, GetRelativeOffset, GetParamPtr64Bit, GetRowCountInt, GetToRowPtr
  Smithbox.Data/Assets/PARAM/NR/Param Reloader/1_3_3_0.json             NR offsets (defaults below)

Pointer walk (same as Smithbox):
  module = nightreign.exe main module
  m      = AOB match of PARAM_BASE_AOB in the module image
  repo   = module_base + m + int32[m+3] + 7            ("0x03/0x07": RIP-relative operand)
  outer  = *repo                                       (NR has no paramOuterPath)
  param  = *(outer + 0x34D8)  -> *(+0x80) -> *(+0x80)  (paramOffsets / paramInnerPath)
  rows   = int32 at param+0xA;  row header i at param+0x40+i*0x18: id int32 @+0, data offset int32 @+8
  row data = param + data offset   (same 12-byte ATTACHEFFECT_TABLE_PARAM_ST layout as regulation.bin)

Differences from Smithbox, on purpose:
  * Smithbox writes every field of every row from its editor copy; we only write chanceWeight /
    chanceWeight_dlc of the rows the plan changes (the result in game memory is the same for those rows,
    and nothing else is touched).
  * Before writing we check that the in-memory row list (row IDs + attachEffectId, in order) is identical to
    the regulation.bin given as baseline, so a wrong offset / game version can never write to random memory.
Changes live only in memory: restarting the game restores the original weights.
"""
from __future__ import annotations

import json
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .i18n import t
from .param import AttachEffectTableParam, TableRow


# ---------------------------------------------------------------------------- offsets
@dataclass
class NrOffsets:
    exe_name: str = "nightreign.exe"
    param_base_aob: str = "0x48,0x8B,0x0D,0x??,0x??,0x??,0x??,0x45,0x33,0xC0,0x41,0x8D,0x50,0x01,0xe8"
    aob_relative: list[tuple[int, int]] = field(default_factory=lambda: [(0x03, 0x07)])
    outer_path: list[int] = field(default_factory=list)
    param_offset: int = 0x34D8                      # AttachEffectTableParam
    inner_path: list[int] = field(default_factory=lambda: [0x80, 0x80])
    count_offset: int = 0xA
    data_offset: int = 0x40
    row_pointer_offset: int = 0x8
    row_header_size: int = 0x18

    @classmethod
    def from_smithbox_json(cls, path: str | Path, param: str = "AttachEffectTableParam") -> "NrOffsets":
        """Read a Smithbox 'Param Reloader' offsets file (e.g. .../PARAM/NR/Param Reloader/1_3_3_0.json)."""
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        hx = lambda s: int(s, 16)
        path_of = lambda s: [hx(x) for x in s.split("/")] if s else []
        for b in d["bases"]:
            offs = dict(e.split(":") for e in b["paramOffsets"])
            if param in offs:
                return cls(
                    exe_name=d.get("exeName", "nightreign.exe"),
                    param_base_aob=b["paramBaseAob"],
                    aob_relative=[tuple(hx(x) for x in r.split("/")) for r in b["paramBaseAobRelativeOffset"].split(",")],
                    outer_path=path_of(b.get("paramOuterPath", "")),
                    param_offset=hx(offs[param]),
                    inner_path=path_of(b.get("paramInnerPath", "")),
                    count_offset=hx(b["paramCountOffset"]),
                    data_offset=hx(b["paramDataOffset"]),
                    row_pointer_offset=hx(b["rowPointerOffset"]),
                    row_header_size=hx(b["rowHeaderSize"]),
                )
        raise ValueError(f"{param} not found in {path}")


def aob_regex(pattern: str) -> re.Pattern:
    parts = []
    for tok in pattern.split(","):
        tok = tok.strip().lower().replace("0x", "")
        parts.append(b"." if tok == "??" else re.escape(bytes([int(tok, 16)])))
    return re.compile(b"".join(parts), re.DOTALL)


class LiveError(Exception):
    pass


# ---------------------------------------------------------------------------- memory backends
class Memory:
    """Interface: module_base, module_size, read_module(), read(addr, n), write(addr, data)."""
    module_base: int
    module_size: int

    def read_module(self) -> bytes: ...
    def read(self, addr: int, n: int) -> bytes: ...
    def write(self, addr: int, data: bytes) -> None: ...
    def close(self) -> None: ...

    def read_ptr(self, addr: int) -> int:
        return struct.unpack("<Q", self.read(addr, 8))[0]

    def read_i32(self, addr: int) -> int:
        return struct.unpack("<i", self.read(addr, 4))[0]


class WindowsProcessMemory(Memory):
    """kernel32 access to a running process (what SoulsMemoryHandler does)."""

    PROCESS_VM_OPERATION, PROCESS_VM_READ, PROCESS_VM_WRITE, PROCESS_QUERY_INFORMATION = 0x8, 0x10, 0x20, 0x400
    MEM_COMMIT, PAGE_NOACCESS, PAGE_GUARD = 0x1000, 0x01, 0x100

    def __init__(self, exe_name: str = "nightreign.exe"):
        if sys.platform != "win32":
            raise LiveError(t("即時修改需要在 Windows（與遊戲同一台電腦）上執行"))
        import ctypes
        from ctypes import wintypes as wt
        self.ct, self.wt = ctypes, wt
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k = k
        k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]; k.OpenProcess.restype = wt.HANDLE
        k.ReadProcessMemory.argtypes = [wt.HANDLE, wt.LPCVOID, wt.LPVOID, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        k.ReadProcessMemory.restype = wt.BOOL
        k.WriteProcessMemory.argtypes = [wt.HANDLE, wt.LPVOID, wt.LPCVOID, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        k.WriteProcessMemory.restype = wt.BOOL
        k.CloseHandle.argtypes = [wt.HANDLE]
        k.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]; k.CreateToolhelp32Snapshot.restype = wt.HANDLE
        k.VirtualQueryEx.argtypes = [wt.HANDLE, wt.LPCVOID, ctypes.c_void_p, ctypes.c_size_t]
        k.VirtualQueryEx.restype = ctypes.c_size_t

        self.pid = self._find_pid(exe_name)
        self.module_base, self.module_size = self._find_module(exe_name)
        self.h = k.OpenProcess(self.PROCESS_VM_OPERATION | self.PROCESS_VM_READ | self.PROCESS_VM_WRITE
                               | self.PROCESS_QUERY_INFORMATION, False, self.pid)
        if not self.h:
            raise LiveError(t("OpenProcess 失敗（錯誤碼 {code}）：請確認遊戲以關閉 EAC 的方式啟動（例如 me3），必要時以系統管理員身分執行本程式",
                              code=ctypes.get_last_error()))

    # -- process / module discovery (Toolhelp32)
    def _snapshot_iter(self, flags: int, pid: int, entry_cls, first, nxt):
        ct = self.ct
        snap = self.k.CreateToolhelp32Snapshot(flags, pid)
        if snap in (None, ct.c_void_p(-1).value):
            raise LiveError(t("CreateToolhelp32Snapshot 失敗（錯誤碼 {code}）", code=ct.get_last_error()))
        try:
            e = entry_cls()
            e.dwSize = ct.sizeof(entry_cls)
            ok = first(snap, ct.byref(e))
            while ok:
                yield e
                ok = nxt(snap, ct.byref(e))
        finally:
            self.k.CloseHandle(snap)

    def _find_pid(self, exe: str) -> int:
        ct, wt = self.ct, self.wt

        class PROCESSENTRY32W(ct.Structure):
            _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                        ("th32DefaultHeapID", ct.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                        ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", wt.LONG), ("dwFlags", wt.DWORD),
                        ("szExeFile", wt.WCHAR * 260)]
        k = self.k
        k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wt.HANDLE, ct.POINTER(PROCESSENTRY32W)]
        pids = [e.th32ProcessID for e in self._snapshot_iter(0x2, 0, PROCESSENTRY32W, k.Process32FirstW, k.Process32NextW)
                if e.szExeFile.lower() == exe.lower()]
        if not pids:
            raise LiveError(t("找不到執行中的 {exe}：請先啟動遊戲（關閉 EAC）", exe=exe))
        return pids[0]

    def _find_module(self, exe: str) -> tuple[int, int]:
        ct, wt = self.ct, self.wt

        class MODULEENTRY32W(ct.Structure):
            _fields_ = [("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD), ("th32ProcessID", wt.DWORD),
                        ("GlblcntUsage", wt.DWORD), ("ProccntUsage", wt.DWORD), ("modBaseAddr", ct.c_void_p),
                        ("modBaseSize", wt.DWORD), ("hModule", wt.HMODULE), ("szModule", wt.WCHAR * 256),
                        ("szExePath", wt.WCHAR * 260)]
        k = self.k
        k.Module32FirstW.argtypes = k.Module32NextW.argtypes = [wt.HANDLE, ct.POINTER(MODULEENTRY32W)]
        for e in self._snapshot_iter(0x8 | 0x10, self.pid, MODULEENTRY32W, k.Module32FirstW, k.Module32NextW):
            if e.szModule.lower() == exe.lower():
                return e.modBaseAddr, e.modBaseSize
        raise LiveError(t("找不到 {exe} 主模組（可能需要以系統管理員身分執行）", exe=exe))

    # -- memory access
    def read(self, addr: int, n: int) -> bytes:
        ct = self.ct
        buf = (ct.c_char * n)()
        got = ct.c_size_t()
        if not self.k.ReadProcessMemory(self.h, addr, buf, n, ct.byref(got)) or got.value != n:
            raise LiveError(t("ReadProcessMemory 0x{addr:X} 失敗（錯誤碼 {code}）", addr=addr, code=ct.get_last_error()))
        return buf.raw

    def write(self, addr: int, data: bytes) -> None:
        ct = self.ct
        got = ct.c_size_t()
        if not self.k.WriteProcessMemory(self.h, addr, data, len(data), ct.byref(got)) or got.value != len(data):
            raise LiveError(t("WriteProcessMemory 0x{addr:X} 失敗（錯誤碼 {code}）", addr=addr, code=ct.get_last_error()))

    def read_module(self) -> bytes:
        """ReadModuleSafely: only committed, readable, non-guard pages (touching guard pages breaks the game)."""
        ct, wt = self.ct, self.wt

        class MBI(ct.Structure):
            _fields_ = [("BaseAddress", ct.c_void_p), ("AllocationBase", ct.c_void_p), ("AllocationProtect", wt.DWORD),
                        ("PartitionId", wt.WORD), ("RegionSize", ct.c_size_t), ("State", wt.DWORD),
                        ("Protect", wt.DWORD), ("Type", wt.DWORD)]
        base, end = self.module_base, self.module_base + self.module_size
        out = bytearray(self.module_size)
        addr = base
        while addr < end:
            mbi = MBI()
            if not self.k.VirtualQueryEx(self.h, addr, ct.byref(mbi), ct.sizeof(mbi)):
                break
            r0 = max(addr, mbi.BaseAddress or 0)
            r1 = min(end, (mbi.BaseAddress or 0) + mbi.RegionSize)
            if (mbi.State == self.MEM_COMMIT and not mbi.Protect & self.PAGE_GUARD
                    and not mbi.Protect & self.PAGE_NOACCESS and mbi.Protect and r1 > r0):
                try:
                    out[r0 - base:r1 - base] = self.read(r0, r1 - r0)
                except LiveError:
                    pass
            if r1 <= addr:
                break
            addr = r1
        return bytes(out)

    def close(self) -> None:
        if getattr(self, "h", None):
            self.k.CloseHandle(self.h)
            self.h = None


# ---------------------------------------------------------------------------- live param
@dataclass
class LiveRow:
    index: int
    table_id: int
    data_addr: int


class LiveAttachEffectTable:
    """The game's in-memory AttachEffectTableParam, verified against a baseline regulation.bin."""

    def __init__(self, mem: Memory, baseline: AttachEffectTableParam, offsets: NrOffsets | None = None):
        self.mem, self.base, self.off = mem, baseline, offsets or NrOffsets()
        o = self.off
        module = mem.read_module()
        m = aob_regex(o.param_base_aob).search(module)
        if not m:
            raise LiveError(t("找不到 param 特徵碼（AOB）：遊戲版本可能不相容，請以新版 Smithbox 的 Param Reloader 偏移檔（--offsets）重試"))
        pos = m.start()
        for start, end in o.aob_relative:                              # SoulsMemoryHandler.GetRelativeOffset
            pos = pos + struct.unpack_from("<i", module, pos + start)[0] + end
        self.repo_addr = mem.module_base + pos
        ptr = mem.read_ptr(self.repo_addr)                             # GetOuterPtr
        if not ptr:
            raise LiveError(t("param 指標為 0：請等遊戲進入標題畫面／圓桌廳堂後再試"))
        for step in o.outer_path:
            ptr = mem.read_ptr(ptr + step)
            if not ptr:
                raise LiveError(t("param 指標為 0：請等遊戲進入標題畫面／圓桌廳堂後再試"))
        ptr = mem.read_ptr(ptr + o.param_offset)                       # GetParamPtr64Bit
        if not ptr:
            raise LiveError(t("param 指標為 0：請等遊戲進入標題畫面／圓桌廳堂後再試"))
        for step in o.inner_path:
            ptr = mem.read_ptr(ptr + step)
            if not ptr:
                raise LiveError(t("param 指標為 0：請等遊戲進入標題畫面／圓桌廳堂後再試"))
        self.param_addr = ptr
        count = mem.read_i32(ptr + o.count_offset)                     # GetRowCountInt
        if count != baseline.p.row_count:
            raise LiveError(t("遊戲記憶體中的列數 {count} ≠ 基準檔 {base}：基準 regulation.bin 與遊戲版本不符", count=count, base=baseline.p.row_count))
        hdrs = mem.read(ptr + o.data_offset, count * o.row_header_size)
        self.rows: list[LiveRow] = []
        expect = baseline.p.rows
        for i in range(count):
            h = i * o.row_header_size
            rid = struct.unpack_from("<i", hdrs, h)[0]
            doff = struct.unpack_from("<i", hdrs, h + o.row_pointer_offset)[0]
            if rid != expect[i].id:
                raise LiveError(t("第 {i} 列 ID {rid} ≠ 基準檔 {exp}：不寫入任何資料", i=i, rid=rid, exp=expect[i].id))
            self.rows.append(LiveRow(i, rid, ptr + doff))
        # verify attachEffectId of every row (one bulk read of the contiguous data block)
        lo = min(r.data_addr for r in self.rows)
        hi = max(r.data_addr for r in self.rows) + 12
        blob = mem.read(lo, hi - lo)
        by_index = {r.index: r for rows in baseline.tables.values() for r in rows}
        self._blob, self._lo = blob, lo
        for lr in self.rows:
            eid = struct.unpack_from("<i", blob, lr.data_addr - lo + 4)[0]
            if eid != by_index[lr.index].effect_id:
                raise LiveError(t("第 {i} 列 attachEffectId {eid} ≠ 基準檔：不寫入任何資料", i=lr.index, eid=eid))

    def current(self, row: TableRow) -> tuple[int, int]:
        """(chanceWeight, chanceWeight_dlc) currently in game memory for a baseline row."""
        addr = self.rows[row.index].data_addr
        return struct.unpack("<Hh", self.mem.read(addr + 8, 4))

    def write(self, row: TableRow, weight: int, weight_dlc: int) -> bool:
        if not 0 <= weight <= 0xFFFF or not -1 <= weight_dlc <= 0x7FFF:
            raise LiveError(t("權重超出範圍: {w}, {wd}", w=weight, wd=weight_dlc))
        if self.current(row) == (weight, weight_dlc):
            return False
        self.mem.write(self.rows[row.index].data_addr + 8, struct.pack("<Hh", weight, weight_dlc))
        return True


def sync_relic_tables(base: AttachEffectTableParam, live: LiveAttachEffectTable,
                      overrides: dict[int, tuple[int, int]]) -> int:
    """Set every row of every relic table in game memory to its baseline value, except rows in `overrides`
    (TableRow.abs_offset -> (chanceWeight, chanceWeight_dlc)). Returns the number of rows written.
    Resetting everything first means leftovers of an earlier live-force can never stay behind."""
    from .tables import relic_table_ids
    n = 0
    for tid in relic_table_ids():
        for row in base.tables.get(tid, []):
            w, wd = overrides.get(row.abs_offset, (row.weight, row.weight_dlc))
            n += live.write(row, w, wd)
    return n
