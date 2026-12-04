# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""The --smoke-test mode used by CI on the built .exe must also pass from source."""
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class SelfTest(unittest.TestCase):
    def test_smoke_test_passes(self):
        import importlib.util
        if importlib.util.find_spec("PySide6") is None:
            self.skipTest("PySide6 not installed")
        from nrrelic.selftest import run
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "report.json"
            code = run(str(out))
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(code, 0, report.get("error"))
            self.assertTrue(report["ok"])


if __name__ == "__main__":
    unittest.main()
