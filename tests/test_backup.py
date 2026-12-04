# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Detection of the Steam install / save folder and the Backup feature (fake Steam + APPDATA trees)."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import nrrelic.backup as bk
import nrrelic.service as ui
from tests.fixture import build_regulation

STEAM_ID = "76561198000000001"


def fake_world(d: Path) -> tuple[Path, Path, Path]:
    steam = d / "Steam"
    lib2 = d / "SteamLibrary"                     # game installed in a secondary library
    (steam / "steamapps").mkdir(parents=True)
    (steam / "steamapps" / "libraryfolders.vdf").write_text(
        '"libraryfolders"\n{\n "0"\n {\n  "path"  "%s"\n }\n "1"\n {\n  "path"  "%s"\n  "apps" { "2622380" "1" }\n }\n}\n'
        % (str(steam).replace("\\", "\\\\"), str(lib2).replace("\\", "\\\\")))
    (lib2 / "steamapps").mkdir(parents=True)
    (lib2 / "steamapps" / "appmanifest_2622380.acf").write_text('"AppState"\n{\n "installdir" "ELDEN RING NIGHTREIGN"\n}\n')
    game = lib2 / "steamapps" / "common" / "ELDEN RING NIGHTREIGN" / "Game"
    game.mkdir(parents=True)
    (game / "regulation.bin").write_bytes(build_regulation())
    appdata = d / "AppData" / "Roaming"
    save = appdata / "Nightreign" / STEAM_ID
    save.mkdir(parents=True)
    (save / "NR0000.sl2").write_bytes(b"save" * 1000)
    (save / "NR0000.sl2.bak").write_bytes(b"bak" * 1000)
    (appdata / "Nightreign" / "GraphicsConfig.xml").write_text("<x/>")
    return steam, game / "regulation.bin", appdata


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.steam, self.reg, self.appdata = fake_world(self.d)
        self.patches = [mock.patch.object(bk, "_steam_roots", return_value=[self.steam]),
                        mock.patch.dict(os.environ, {"APPDATA": str(self.appdata)})]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def test_detection(self):
        self.assertEqual(bk.detect_regulation(), [self.reg])
        saves = bk.detect_save_dirs()
        self.assertEqual(saves, [self.appdata / "Nightreign"])
        self.assertEqual(bk.describe_saves(saves[0])[0]["steamId"], STEAM_ID)

    def test_create_and_list(self):
        root = self.d / "Backup"
        res = bk.create_backup(root, self.reg, bk.detect_save_dirs())
        dest = Path(res["dir"])
        self.assertEqual((dest / "regulation.bin").read_bytes(), self.reg.read_bytes())
        self.assertTrue((dest / "save" / STEAM_ID / "NR0000.sl2").is_file())
        self.assertTrue((dest / "save" / "GraphicsConfig.xml").is_file())
        m = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(m["files"]), 4)
        self.assertTrue(all(len(f["sha256"]) == 64 for f in m["files"]))
        bk.create_backup(root, self.reg, bk.detect_save_dirs())        # same second -> unique folder
        self.assertEqual(len(bk.list_backups(root)), 2)

    def test_missing_save_is_an_error(self):
        with self.assertRaises(bk.BackupError):
            bk.create_backup(self.d / "Backup", self.reg, [])

    def test_auto_backup_before_export(self):
        with mock.patch.object(ui, "SETTINGS", self.d / "settings.json"), \
                mock.patch.object(ui, "BACKUP_DIR", self.d / "Backup"):
            app = ui.RelicService()
            app.init()                                                    # auto-detects regulation path
            self.assertEqual(app.settings["regulation"], str(self.reg))
            req = {"effects": [7010500], "curses": [], "mode": "normal", "dlc": True, "groups": ["shop103"],
                   "out": str(self.d / "mod" / "regulation.bin")}
            r1 = app.export(req)
            self.assertIn("已自動備份", r1["message"])
            r2 = app.export(req)                                          # only once per session
            self.assertNotIn("已自動備份", r2["message"])
            self.assertEqual(len(bk.list_backups(self.d / "Backup")), 1)
            # without saves the write is refused
            app2 = ui.RelicService()
            with mock.patch.dict(os.environ, {"APPDATA": str(self.d / "nowhere")}):
                with self.assertRaises(ui.ServiceError):
                    app2.export(req)


if __name__ == "__main__":
    unittest.main()
