# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""EAC detection decision logic (the Windows data collection is exercised by the CI smoke test)."""
import unittest
from unittest import mock

from nrrelic import eac

NOT_RUNNING = {"EasyAntiCheat_EOS": "STOPPED", "EasyAntiCheat": "NOT_INSTALLED"}


class EacTests(unittest.TestCase):
    def test_me3_launch_is_clean(self):
        st = eac.evaluate(NOT_RUNNING, [(10, 1, "explorer.exe"), (20, 10, "me3.exe"), (30, 20, "nightreign.exe")])
        self.assertFalse(st.active)
        self.assertEqual((st.game_pid, st.game_parent, st.mod_launcher), (30, "me3.exe", "me3.exe"))

    def test_running_service_blocks(self):
        st = eac.evaluate({"EasyAntiCheat_EOS": "RUNNING"}, [(30, 5, "nightreign.exe")])
        self.assertTrue(st.active)
        self.assertIn("EasyAntiCheat_EOS", st.report())

    def test_stop_pending_blocks_and_unknown_warns(self):
        st = eac.evaluate({"EasyAntiCheat_EOS": "STOP_PENDING"}, [])
        self.assertTrue(st.active)
        st2 = eac.evaluate({"EasyAntiCheat_EOS": "UNKNOWN(error 5)", "EasyAntiCheat": "NOT_INSTALLED"}, [])
        self.assertFalse(st2.active)
        self.assertTrue(st2.warnings)
        self.assertIn("UNKNOWN(error 5)", st2.report())

    def test_eac_process_blocks(self):
        self.assertTrue(eac.evaluate(NOT_RUNNING, [(7, 1, "EasyAntiCheat_EOS.exe")]).active)

    def test_bootstrapper_parent_blocks(self):
        st = eac.evaluate(NOT_RUNNING, [(5, 1, "start_protected_game.exe"), (30, 5, "nightreign.exe")])
        self.assertTrue(st.active)
        self.assertEqual(st.game_parent, "start_protected_game.exe")

    def test_non_windows_is_unknown(self):
        with mock.patch.object(eac.sys, "platform", "linux"):
            self.assertIsNone(eac.collect().active)

    def test_service_refuses_live_when_eac_active(self):
        import nrrelic.service as svc
        app = svc.RelicService.__new__(svc.RelicService)        # no settings/data needed for this path
        import threading
        app.live_lock = threading.Lock()
        active = eac.evaluate({"EasyAntiCheat_EOS": "RUNNING"}, [])
        with mock.patch.object(svc.RelicService, "eac_status", return_value=active), \
                mock.patch.object(svc.RelicService, "_attach", side_effect=AssertionError("must not attach")):
            with self.assertRaises(svc.ServiceError):
                app.live("force", {})
            r = app.live("status", {})
            self.assertIn("偵測到 EAC", r["message"])
            self.assertTrue(r["eacActive"])                     # UIs render it red


if __name__ == "__main__":
    unittest.main()
