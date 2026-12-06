# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""UI server logic (App) against the synthetic regulation; settings go to a temp file."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import nrrelic.service as ui
from nrrelic.param import AttachEffectTableParam
from nrrelic.regulation import Regulation
from nrrelic.rules import check, load_effect_index
from tests.fixture import build_regulation


class UiServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        ui.SETTINGS = d / "settings.json"
        ui.SETTINGS.write_text('{"language": "zh_tw"}')       # do not follow the system language of the test machine
        self.reg = d / "regulation.bin"
        self.reg.write_bytes(build_regulation())
        self.app = ui.RelicService()
        self.app.save_settings({"regulation": str(self.reg), "autoBackup": False})

    def tearDown(self):
        self.tmp.cleanup()

    def test_check_rules(self):
        idx = load_effect_index()
        ok = check([7010500, 7340000, 7000002], [], "normal", True, idx)
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["order"], [7010500, 7340000, 7000002])
        atk = [e for e in idx.values() if e["compatibilityId"] == 100 and "normal" in e["pools"]][:2]
        bad = check([atk[0]["id"], atk[1]["id"]], [], "normal", True, idx)
        self.assertFalse(bad["ok"])
        self.assertTrue(check([6001400], [6820000, 6820100], "deep", True, idx)["ok"])   # extra curse: random A
        deep = check([6630000], [6820000, 6820100, 6820200], "deep", True, idx)    # 1 B effect leaves 2 A slots
        self.assertFalse(deep["ok"])

    def test_save_audit_endpoints(self):
        import json
        from http.server import ThreadingHTTPServer
        import threading
        import urllib.request
        from nrrelic.ui_server import make_handler
        from tests.save_fixture import build_save, slot_plain
        save = Path(self.tmp.name) / "NR0000.sl2"
        save.write_bytes(build_save({2: slot_plain([(20000, [7000000], ())])}))
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.app, 0))
        port = srv.server_address[1]
        srv.RequestHandlerClass = make_handler(self.app, port)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def post(path, body):
            req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
            with urllib.request.urlopen(req) as r:
                return json.loads(r.read())
        with mock.patch("nrrelic.backup.detect_save_dirs", return_value=[Path(self.tmp.name)]):
            self.assertEqual(post("/api/save/files", {})["files"], [str(save)])
        res = post("/api/save/audit", {"path": str(save)})
        self.assertEqual((res["slots"][0]["index"], res["bad"]), (2, 1))
        self.assertIn("收藏紀錄用", res["slots"][0]["relics"][0]["issues"][0]["msg"])

    def test_combo_endpoints(self):
        import json
        from http.server import ThreadingHTTPServer
        import threading
        import urllib.error
        import urllib.request
        from nrrelic.ui_server import make_handler
        from tests.save_fixture import build_save, slot_plain
        d = Path(self.tmp.name)
        self.addCleanup(setattr, ui, "COMBOS", ui.COMBOS)
        ui.COMBOS = d / "combos.json"
        save = d / "NR0000.sl2"
        save.write_bytes(build_save({0: slot_plain([(1000000, [7120000], ())])}))
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.app, 0))
        port = srv.server_address[1]
        srv.RequestHandlerClass = make_handler(self.app, port)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def post(path, body):
            req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
            with urllib.request.urlopen(req) as r:
                return json.loads(r.read())
        slot = {"relic": 1000000, "effects": [7120000], "curses": []}
        res = post("/api/combos/save", {"combo": {"name": "Web", "vessel": 1000, "normal": [slot]}})
        cid = res["combo"]["id"]
        self.assertEqual([c["id"] for c in res["combos"]], [cid])
        ev = post("/api/combos/evaluate", {"combo": res["combo"], "slot": 0})
        self.assertEqual(ev["slots"]["normal"][0]["status"], "nosave")          # save not read yet
        post("/api/save/audit", {"path": str(save)})
        ev = post("/api/combos/evaluate", {"combo": res["combo"], "slot": 0})
        self.assertEqual((ev["owned"], ev["missing"]), (1, 0))
        doc = post("/api/combos/export", {"ids": [cid]})
        self.assertEqual(doc["combos"][0]["name"], "Web")
        imp = post("/api/combos/import", {"doc": doc})
        self.assertEqual([c["name"] for c in imp["combos"]], ["Web", "Web (2)"])
        self.assertEqual(len(post("/api/combos/delete", {"id": cid})["combos"]), 1)
        with self.assertRaises(urllib.error.HTTPError) as e:
            post("/api/combos/import", {"doc": {"combos": []}})
        self.assertEqual(e.exception.code, 400)
        # in-game presets come with the audit and can be exported by id + slot
        from tests.save_fixture import handle_of, loadout_block
        save.write_bytes(build_save({0: slot_plain([(1000000, [7120000], ())], loadouts=loadout_block(
            presets=[(1, "Game", 1000, [handle_of(0), 0, 0, 0, 0, 0])]))}))
        pres = post("/api/save/audit", {"path": str(save)})["slots"][0]["presets"]
        self.assertEqual([c["name"] for c in pres], ["Game"])
        doc = post("/api/combos/export", {"ids": [pres[0]["id"]], "slot": 0})
        self.assertEqual(doc["combos"][0]["name"], "Game")
        import base64
        up = post("/api/save/audit-file", {"name": "mine.sl2", "data": base64.b64encode(save.read_bytes()).decode()})
        self.assertEqual((up["path"], up["slots"][0]["presets"][0]["name"]), ("mine.sl2", "Game"))
        self.assertEqual(post("/api/save/reaudit", {})["path"], "mine.sl2")
        with self.assertRaises(urllib.error.HTTPError) as e:
            post("/api/save/audit-file", {"name": "x", "data": "!!"})
        self.assertEqual(e.exception.code, 400)
        self.assertEqual(len(self.app.init()["vessels"]), 74)

    def test_check_refuses_regulation_with_unknown_effects(self):
        req = {"effects": [7000002], "curses": [], "mode": "normal", "dlc": True}
        self.app.baseline()
        self.assertTrue(self.app.check(req)["ok"])
        self.app.meta = {k: v for k, v in self.app.meta.items() if k != 7000000}   # regulation "newer" than data
        self.app._pools_key = None
        r = self.app.check(req)
        self.assertFalse(r["ok"])
        self.assertTrue(any(c["rule"] == "資料" and not c["ok"] for c in r["checks"]))
        with self.assertRaises(ui.ServiceError):
            self.app.plan({**req, "groups": ["shop102"]}, self.app.baseline())

    def test_simulate_and_export(self):
        req = {"effects": [7010500, 7340000], "curses": [], "mode": "normal", "dlc": True,
               "groups": ["shop103", "reward"]}
        sim = self.app.simulate(req)
        grand = next(s for s in sim["sim"][0]["shapes"] if s["shape"].startswith("遼闊"))
        self.assertEqual((grand["best"], grand["hit"], grand["empty"]), (2, 1.0, 0))
        out = Path(self.tmp.name) / "mod" / "regulation.bin"
        self.app.export({**req, "out": str(out)})
        atp = AttachEffectTableParam.from_regulation(Regulation.load(out))
        self.assertEqual((atp.row(1000000, 7010500).weight, atp.row(1000001, 7340000).weight_dlc), (100, 100))
        self.assertEqual(atp.row(1000000, 7340000).weight, 0)

    def test_disclaimer_acceptance_persists(self):
        self.assertFalse(self.app.disclaimer()["accepted"])
        self.app.accept_disclaimer()
        self.assertTrue(ui.RelicService().disclaimer()["accepted"])     # re-read from settings.json
        self.assertIn("存檔", self.app.disclaimer()["writeWarning"])

    def test_requires_scope_and_baseline(self):
        with self.assertRaises(ui.ServiceError):
            self.app.simulate({"effects": [7010500], "mode": "normal", "groups": []})
        self.app.save_settings({"regulation": ""})
        with self.assertRaises(ui.ServiceError):
            self.app.baseline()

    def test_param_error_and_invalid_live_action(self):
        bad = Path(self.tmp.name) / "bad.bin"
        bad.write_bytes(b"BND4" + b"\x00" * 60)
        self.app.save_settings({"regulation": str(bad)})
        with self.assertRaises(ui.ServiceError):
            self.app.baseline()
        with self.assertRaises(ui.ServiceError):
            self.app.live("bogus", {})

    def test_attach_closes_mem_on_init_failure(self):
        fake_mem = mock.MagicMock()
        with mock.patch("nrrelic.live.WindowsProcessMemory", return_value=fake_mem), \
                mock.patch("nrrelic.live.LiveAttachEffectTable", side_effect=ui.ServiceError("boom")):
            with self.assertRaises(ui.ServiceError):
                self.app._attach()
        fake_mem.close.assert_called_once()

    def test_presets_sanitized_and_persisted(self):
        self.assertTrue(self.app.init()["baseLoaded"])
        self.app.save_settings({"regulation": ""})
        self.app._base = None
        self.app._base_key = None
        with mock.patch("nrrelic.backup.detect_regulation", return_value=[]):
            self.assertFalse(self.app.init()["baseLoaded"])
        self.app.save_settings({"regulation": str(self.reg)})
        self.assertTrue(self.app.init()["baseLoaded"])
        self.app.save_settings({
            "presets": [
                {"name": "  Valid Normal  ", "mode": "normal", "slots": [7010500, "7340000"], "curses": [6820000]},
                {"name": "Valid Deep", "mode": "deep", "slots": [6001400, None, "bad"], "curses": [6820000]},
                {"name": "", "mode": "normal", "slots": [7010500]},
                {"name": "Bad Mode", "mode": "invalid", "slots": [7010500]},
            ],
        })
        saved = ui.RelicService().settings["presets"]
        self.assertEqual(len(saved), 2)
        self.assertEqual(saved[0], {"name": "Valid Normal", "mode": "normal", "slots": [7010500, 7340000, None], "curses": [None, None, None]})
        self.assertEqual(saved[1], {"name": "Valid Deep", "mode": "deep", "slots": [6001400, None, None], "curses": [6820000, None, None]})


if __name__ == "__main__":
    unittest.main()
