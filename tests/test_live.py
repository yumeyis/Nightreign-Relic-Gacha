# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Live (in-memory) patching against a simulated nightreign.exe address space (the real one needs Windows)."""
import struct
import unittest

from nrrelic.live import LiveAttachEffectTable, LiveError, Memory, NrOffsets
from nrrelic.param import AttachEffectTableParam
from nrrelic.planner import load_effects, make_plan
from nrrelic.regulation import Regulation
from tests.fixture import ROOT, build_regulation

RAW = build_regulation()
SMITHBOX_JSON = ROOT / "Reference/Smithbox/src/Smithbox.Data/Assets/PARAM/NR/Param Reloader/1_3_3_0.json"


class FakeMemory(Memory):
    """Sparse address space: {base: bytearray}."""
    def __init__(self):
        self.regions = {}

    def map(self, base, data):
        self.regions[base] = bytearray(data)

    def _find(self, addr, n):
        for b, d in self.regions.items():
            if b <= addr and addr + n <= b + len(d):
                return d, addr - b
        raise LiveError(f"unmapped 0x{addr:X}")

    def read(self, addr, n):
        d, o = self._find(addr, n)
        return bytes(d[o:o + n])

    def write(self, addr, data):
        d, o = self._find(addr, len(data))
        d[o:o + len(data)] = data

    def read_module(self):
        return bytes(self.regions[self.module_base])

    def close(self):
        pass


def fake_game(param_image: bytes, off: NrOffsets) -> FakeMemory:
    """Lay out module + heap the way Smithbox's pointer walk expects."""
    mem = FakeMemory()
    mem.module_base, mem.module_size = 0x140000000, 0x10000
    module = bytearray(mem.module_size)
    aob = bytes(0 if t.strip() == "0x??" else int(t, 16) for t in off.param_base_aob.split(","))
    at, slot = 0x1230, 0x8000                                   # instruction at 0x1230, global pointer at 0x8000
    module[at:at + len(aob)] = aob
    struct.pack_into("<i", module, at + 3, slot - (at + 7))     # RIP-relative: target = at + 7 + disp
    repo, mid1, mid2, param = 0x7000_0000, 0x7100_0000, 0x7200_0000, 0x7300_0000
    struct.pack_into("<Q", module, slot, repo)
    mem.map(mem.module_base, module)
    repo_obj = bytearray(off.param_offset + 8); struct.pack_into("<Q", repo_obj, off.param_offset, mid1)
    mem.map(repo, repo_obj)
    m1 = bytearray(0x88); struct.pack_into("<Q", m1, 0x80, mid2); mem.map(mid1, m1)
    m2 = bytearray(0x88); struct.pack_into("<Q", m2, 0x80, param); mem.map(mid2, m2)
    mem.map(param, param_image)                                 # in-memory PARAM image == file image
    return mem


def baseline():
    reg = Regulation(RAW)
    atp = AttachEffectTableParam.from_regulation(reg)
    off, size = reg.file_view("AttachEffectTableParam.param")
    image = bytes(reg.bnd[off:off + size])
    return atp, image


class LiveTests(unittest.TestCase):
    @unittest.skipUnless(SMITHBOX_JSON.is_file(), "Smithbox checkout not present in Reference/")
    def test_offsets_json_matches_defaults(self):
        self.assertEqual(NrOffsets.from_smithbox_json(SMITHBOX_JSON), NrOffsets())

    def test_force_writes_only_weights_and_restore(self):
        base, image = baseline()
        mem = fake_game(image, NrOffsets())
        live = LiveAttachEffectTable(mem, base)
        meta = load_effects()
        plan = make_plan(base, meta, [7010500, 7340000, 7000002], [], ["normal"])
        before = mem.read(0x7300_0000, len(image))
        for row, w, wd in plan.writes.values():
            live.write(row, w, wd)
        after = mem.read(0x7300_0000, len(image))
        allowed = set()
        for row, _, _ in plan.writes.values():
            a = live.rows[row.index].data_addr - 0x7300_0000
            allowed.update(range(a + 8, a + 12))
        diff = {i for i in range(len(before)) if before[i] != after[i]}
        self.assertTrue(diff and diff <= allowed)
        self.assertEqual(live.current(base.row(1000002, 7000002)), (100, 100))
        self.assertEqual(live.current(base.row(1000002, 7010500)), (0, 0))
        for rows in base.tables.values():                          # restore to baseline
            for r in rows:
                live.write(r, r.weight, r.weight_dlc)
        self.assertEqual(mem.read(0x7300_0000, len(image)), before)

    def test_refuses_mismatched_baseline(self):
        base, image = baseline()
        bad = bytearray(image)
        first = base.p.rows[0].data_offset
        struct.pack_into("<i", bad, first + 4, 123456)               # different attachEffectId in row 0
        with self.assertRaises(LiveError):
            LiveAttachEffectTable(fake_game(bytes(bad), NrOffsets()), base)

    def test_missing_aob(self):
        base, image = baseline()
        mem = fake_game(image, NrOffsets())
        mem.regions[mem.module_base][0x1230] = 0x90
        with self.assertRaises(LiveError):
            LiveAttachEffectTable(mem, base)

    def test_null_intermediate_pointer(self):
        base, image = baseline()
        off = NrOffsets()
        mem = fake_game(image, off)
        # Zero out mid1 pointer inside repo_obj so inner_path step hits NULL
        struct.pack_into("<Q", mem.regions[0x7000_0000], off.param_offset, 0)
        with self.assertRaises(LiveError) as ctx:
            LiveAttachEffectTable(mem, base, off)
        self.assertIn("param 指標為 0", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
