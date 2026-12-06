# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
# PyInstaller spec for the single-file build:  pyinstaller --noconfirm --clean tools/relic_gacha.spec
# Produces dist/RelicGacha(.exe): desktop UI by default, `--web` for the web UI, `--smoke-test FILE` for CI.
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
sys.path.insert(0, str(ROOT))
from nrrelic import __version__  # noqa: E402

datas = [
    (str(ROOT / "data" / "effects.json"), "data"),
    (str(ROOT / "data" / "relics.json"), "data"),
    (str(ROOT / "data" / "vessels.json"), "data"),
    (str(ROOT / "ui"), "ui"),
    (str(ROOT / "LICENSE"), "."),
    (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."),
    (str(ROOT / "DISCLAIMER.md"), "."),
    (str(ROOT / "LICENSES"), "LICENSES"),
]

# Only QtCore / QtGui / QtWidgets are used.
excludes = [
    "tkinter", "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
    "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtDesigner",
    "PySide6.QtUiTools", "PySide6.QtHelp", "PySide6.QtPdf", "PySide6.QtConcurrent", "PySide6.QtDBus",
    "PySide6.QtXml", "PySide6.QtSvg", "PySide6.QtSvgWidgets", "PySide6.QtPrintSupport",
]

version_file = None
if sys.platform == "win32":
    v = tuple(int(x) for x in __version__.split(".")) + (0,)
    version_file = str(Path(workpath) / "version_info.txt")
    Path(workpath).mkdir(parents=True, exist_ok=True)
    Path(version_file).write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={v}, prodvers={v}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'yumeyis'),
      StringStruct('FileDescription', 'Nightreign Relic Gacha - relic effect selector'),
      StringStruct('FileVersion', '{__version__}'),
      StringStruct('InternalName', 'RelicGacha'),
      StringStruct('LegalCopyright', 'Copyright (C) 2026 yumeyis. GPL-3.0-only'),
      StringStruct('OriginalFilename', 'RelicGacha.exe'),
      StringStruct('ProductName', 'Nightreign Relic Gacha'),
      StringStruct('ProductVersion', '{__version__}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
""", encoding="utf-8")

a = Analysis(
    [str(ROOT / "tools" / "relic_qt.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=["nrrelic.ui_server", "nrrelic.selftest", "nrrelic.live", "nrrelic.i18n_en", "nrrelic.qt_library",
                   "nrrelic.combos"],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="RelicGacha",
    console=False,          # windowed: no console window
    upx=False,              # UPX-packed executables trigger more antivirus false positives
    version=version_file,
)
