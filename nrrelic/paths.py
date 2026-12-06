# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Where files live, for the three ways the app runs.

                     read-only resources (data/, ui/)      user files (settings, logs)   Backup/
  source checkout    <repo>/                               <repo>/                       <repo>/Backup
  portable zip       <tool>/app/                           <tool>/app/                   <tool>/Backup
  single .exe        PyInstaller bundle (sys._MEIPASS)     folder of the .exe            folder of the .exe/Backup

A one-file exe unpacks to a new temporary folder on every start, so anything the user must keep goes next to
the .exe instead.
"""
from __future__ import annotations

import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
APP_ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent

DATA_DIR = RESOURCE_ROOT / "data"
UI_DIR = RESOURCE_ROOT / "ui"
SETTINGS_FILE = APP_ROOT / "settings.json"
COMBOS_FILE = APP_ROOT / "combos.json"                # user relic combinations (nrrelic/combos.py)
LOG_DIR = APP_ROOT / "logs"
# portable zip: <tool>/app/... with <tool>/Start-RelicGacha.bat -> keep backups at the tool's top level
TOOL_DIR = APP_ROOT.parent if (not FROZEN and (APP_ROOT.parent / "Start-RelicGacha.bat").exists()) else APP_ROOT
BACKUP_DIR = TOOL_DIR / "Backup"
