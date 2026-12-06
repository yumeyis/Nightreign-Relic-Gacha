#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Build a portable Windows package (no Python install needed) — can run on Linux/macOS/Windows.

Layout of dist/NightreignRelicGacha-win64/:
  Start-RelicGacha.bat      double-click: PySide6 desktop UI (main UI, no console window)
  Start-RelicGacha-Console.bat  same, with a console window (troubleshooting)
  Start-WebUI.bat              web UI in the browser (alternative)
  regtool.bat                  command-line tool (same as tools/regtool.py)
  README.txt
  python/                      official python.org "embeddable" CPython (win_amd64) + site-packages
                               (zstandard, cryptography, cffi, PySide6-Essentials from prebuilt win_amd64
                               wheels; unused Qt parts trimmed, then every DLL import is verified)
  app/                         nrrelic/, ui/, data/effects.json + relics.json + vessels.json, tools/

Usage:  .venv/bin/python tools/build_windows.py [--python 3.13.17]
Downloads are cached in build/cache/.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
CACHE = BUILD / "cache"
DIST = ROOT / "dist"
NAME = "NightreignRelicGacha-win64"
PACKAGES = ["zstandard", "cryptography", "PySide6-Essentials"]

APP_FILES = [
    ("nrrelic", "*.py"), ("ui", "*"), ("data", "effects.json"), ("data", "relics.json"),
    ("data", "vessels.json"),
    ("tools", "relic_ui.py"), ("tools", "relic_qt.py"), ("tools", "regtool.py"),
]

START_BAT = r"""@echo off
cd /d "%~dp0"
start "" "%~dp0python\pythonw.exe" "%~dp0app\tools\relic_qt.py" %*
"""
START_CONSOLE_BAT = r"""@echo off
cd /d "%~dp0"
"%~dp0python\python.exe" "%~dp0app\tools\relic_qt.py" %*
pause
"""
WEB_BAT = r"""@echo off
cd /d "%~dp0"
"%~dp0python\python.exe" "%~dp0app\tools\relic_ui.py" %*
if errorlevel 1 pause
"""
REGTOOL_BAT = r"""@echo off
"%~dp0python\python.exe" "%~dp0app\tools\regtool.py" %*
"""
README = """黑夜君臨 遺物詞條抽選（免安裝 Windows 版）
=============================================

免責聲明：本工具為非官方玩家作品，依現狀提供、不附任何擔保。使用可能導致存檔損毀、
道具遺失或帳號被封鎖，風險由你自行承擔。使用前請閱讀 DISCLAIMER.md。

使用方式
1. 把整個資料夾解壓縮到任意位置（建議不要放在 Program Files）。
2. 雙擊 Start-RelicGacha.bat 開啟視窗程式（PySide6 桌面版）。
   - 若沒有反應，改用 Start-RelicGacha-Console.bat，黑色視窗會顯示錯誤訊息；
     錯誤也會記錄在 app\\logs\\error.log。
   - Start-WebUI.bat 是網頁版（瀏覽器開啟 http://127.0.0.1:8765/），功能相同。
3. 「寫入」分頁會自動偵測遊戲的 Game\\regulation.bin（也可按「瀏覽…」選擇）並按「載入」。
4. 選擇詞條 → 確認「合法」→「模擬結果」→「寫入遊戲記憶體（即時）」或「匯出」。

備份
- 第一次寫入（即時寫入或匯出）前，會自動把遊戲的 Game\\regulation.bin 和整個存檔資料夾
  %APPDATA%\\Nightreign（NR0000.sl2 等）複製到本資料夾的 Backup\\<日期時間>\\。
  也可以隨時按「立即備份」。每份備份內含 manifest.json（原始路徑與 SHA-256）。
- 還原：關閉遊戲後，把備份中的 regulation.bin 複製回 Game 資料夾、save 資料夾的內容複製回
  %APPDATA%\\Nightreign。

注意
- 即時寫入需要遊戲以關閉 EAC 的方式啟動（例如 me3），並進入圓桌廳堂。
- 若出現「OpenProcess 失敗」，請對 Start-RelicGacha.bat 按右鍵「以系統管理員身分執行」。
- 只在離線環境使用；上線前請重開遊戲（記憶體修改會消失）或換回原版 regulation.bin。
- 設定存在 app\\settings.json。

內含 Python {pyver}（python.org embeddable 版）與 zstandard、cryptography 套件；
各自的授權條款位於 python\\LICENSE.txt 與 python\\Lib\\site-packages\\*.dist-info\\。
"""


def download(url: str, dest: Path) -> Path:
    if not dest.exists():
        print(f"下載 {url}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        with urllib.request.urlopen(url) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        tmp.rename(dest)
    return dest


def fetch_wheels(pyver: str) -> list[Path]:
    major_minor = "".join(pyver.split(".")[:2])          # "313"
    wheel_dir = CACHE / f"wheels-cp{major_minor}"
    wheel_dir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "pip", "download", "--disable-pip-version-check", "-q",
           "--only-binary=:all:", "--platform", "win_amd64", "--implementation", "cp",
           "--python-version", ".".join(pyver.split(".")[:2]),
           "--abi", f"cp{major_minor}", "--abi", "abi3", "--abi", "none",
           "-d", str(wheel_dir), *PACKAGES]
    subprocess.run(cmd, check=True)
    wheels = sorted(wheel_dir.glob("*.whl"))
    names = " ".join(w.name.lower() for w in wheels)
    for p in PACKAGES:
        if p.lower().replace("-", "_") not in names:
            raise SystemExit(f"沒有下載到 {p} 的 win_amd64 wheel")
    return wheels



# ---------------------------------------------------------------------------- Qt trimming
# The app only uses QtCore / QtGui / QtWidgets. Remove designer/QML/OpenGL parts, dev tools and build-time data.
QT_REMOVE_DIRS = ["doc", "glue", "include", "metatypes", "typesystems", "qml",
                  "plugins/designer", "plugins/qmltooling", "plugins/sqldrivers"]
QT_REMOVE_GLOBS = ["*.exe", "*.pyi", "opengl32sw.dll",
                   "Qt6Quick*.dll", "Qt6Qml*.dll", "Qt6Designer*.dll", "Qt6LabsStyleKit*.dll",
                   "Qt6OpenGL*.dll", "Qt6UiTools*.dll", "Qt6Sql*.dll", "Qt6Test*.dll", "Qt6Concurrent*.dll",
                   "QtQuick*.pyd", "QtQml.pyd", "QtDesigner.pyd", "QtOpenGL*.pyd", "QtUiTools.pyd",
                   "QtSql.pyd", "QtTest.pyd", "QtConcurrent.pyd"]
KEEP_TRANSLATIONS = ("qt_zh_TW", "qt_zh_CN", "qt_en", "qtbase_zh_TW", "qtbase_zh_CN", "qtbase_en")


def trim_qt(site: Path) -> None:
    qt = site / "PySide6"
    before = sum(f.stat().st_size for f in site.rglob("*") if f.is_file())
    for d in QT_REMOVE_DIRS:
        shutil.rmtree(qt / d, ignore_errors=True)
    for pat in QT_REMOVE_GLOBS:
        for f in qt.rglob(pat):
            f.unlink()
    for f in (qt / "translations").glob("*.qm"):
        if not f.stem.startswith(KEEP_TRANSLATIONS):
            f.unlink()
    after = sum(f.stat().st_size for f in site.rglob("*") if f.is_file())
    print(f"  Qt 精簡：site-packages {before / 1e6:.0f} MB → {after / 1e6:.0f} MB")


REQUIRED = {"qt6core.dll", "qt6gui.dll", "qt6widgets.dll", "qtcore.pyd", "qtgui.pyd", "qtwidgets.pyd",
            "qwindows.dll", "_ctypes.pyd"}


def verify_imports(pydir: Path, pyver: str) -> None:
    """Every DLL imported by a remaining .dll/.pyd must exist in the package (or be a Windows system DLL).
    Unused Qt modules that lost a dependency through trimming are pruned (repeatedly); if a REQUIRED file
    would be affected the build fails. This catches over-trimming without needing a Windows machine."""
    try:
        import pefile
    except ImportError:
        raise SystemExit("需要 pefile 來檢查 DLL 相依性：pip install pefile") from None
    ours = ("qt6", "pyside6", "shiboken6", "python3", "msvcp", "vcruntime", "concrt", "libcrypto", "libssl", "libffi")
    imports: dict[Path, list[str]] = {}
    for f in pydir.rglob("*"):
        if f.suffix.lower() in (".dll", ".pyd"):
            pe = pefile.PE(str(f), fast_load=True)
            pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
            imports[f] = [imp.dll.decode("ascii", "replace").lower() for imp in getattr(pe, "DIRECTORY_ENTRY_IMPORT", [])]
            pe.close()
    req = REQUIRED | {f"python{''.join(pyver.split('.')[:2])}.dll"}
    pruned = []
    while True:
        present = {f.name.lower() for f in imports}
        broken = {f: [d for d in deps if d.startswith(ours) and d not in present] for f, deps in imports.items()}
        broken = {f: m for f, m in broken.items() if m}
        if not broken:
            break
        for f, m in broken.items():
            if f.name.lower() in req:
                raise SystemExit(f"必要檔案 {f.name} 缺少相依 DLL：{', '.join(m)}（請調整 QT_REMOVE_*）")
            f.unlink()
            pruned.append(f.name)
            del imports[f]
    if pruned:
        print(f"  連帶移除 {len(pruned)} 個用不到的模組：{', '.join(sorted(pruned))}")
    missing_req = req - {f.name.lower() for f in imports}
    if missing_req:
        raise SystemExit(f"缺少必要檔案：{', '.join(sorted(missing_req))}")
    print(f"  DLL 相依檢查通過（{len(imports)} 個 DLL/PYD，必要檔案齊全）")


def build(pyver: str) -> Path:
    out = BUILD / NAME
    if out.exists():
        shutil.rmtree(out)
    pydir = out / "python"
    site = pydir / "Lib" / "site-packages"
    site.mkdir(parents=True)

    # 1. embeddable CPython
    emb = download(f"https://www.python.org/ftp/python/{pyver}/python-{pyver}-embed-amd64.zip",
                   CACHE / f"python-{pyver}-embed-amd64.zip")
    with zipfile.ZipFile(emb) as z:
        z.extractall(pydir)
    pth = next(pydir.glob("python3*._pth"))
    stdlib_zip = pth.with_suffix(".zip").name
    pth.write_text(f"{stdlib_zip}\n.\nLib\\site-packages\n..\\app\nimport site\n", encoding="ascii")
    for need in ("python.exe", "_ctypes.pyd", stdlib_zip):
        if not (pydir / need).exists():
            raise SystemExit(f"embeddable Python 缺少 {need}")

    # 2. third-party packages (wheels are zip files; installing = extracting)
    for whl in fetch_wheels(pyver):
        with zipfile.ZipFile(whl) as z:
            z.extractall(site)
        print(f"  + {whl.name}")

    trim_qt(site)
    verify_imports(pydir, pyver)

    # 3. application
    app = out / "app"
    for folder, pattern in APP_FILES:
        for f in (ROOT / folder).glob(pattern):
            if f.is_file():
                dst = app / folder / f.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dst)

    # 4. launchers + readme (CRLF; README with BOM so Notepad shows Chinese correctly)
    (out / "Start-RelicGacha.bat").write_bytes(START_BAT.replace("\n", "\r\n").encode("ascii"))
    (out / "Start-RelicGacha-Console.bat").write_bytes(START_CONSOLE_BAT.replace("\n", "\r\n").encode("ascii"))
    (out / "Start-WebUI.bat").write_bytes(WEB_BAT.replace("\n", "\r\n").encode("ascii"))
    (out / "regtool.bat").write_bytes(REGTOOL_BAT.replace("\n", "\r\n").encode("ascii"))
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md", "DISCLAIMER.md"):
        shutil.copy2(ROOT / name, out / name)
    shutil.copytree(ROOT / "LICENSES", out / "LICENSES")      # full GPL-3.0 / LGPL-3.0 texts (Qt is LGPL)
    (out / "README.txt").write_bytes(b"\xef\xbb\xbf" + README.format(pyver=pyver).replace("\n", "\r\n").encode("utf-8"))

    # 5. zip
    DIST.mkdir(exist_ok=True)
    zpath = DIST / f"{NAME}.zip"
    if zpath.exists():
        zpath.unlink()
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(out.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                z.write(f, Path(NAME) / f.relative_to(out))
    print(f"完成: {zpath}（{zpath.stat().st_size / 1e6:.1f} MB）")
    return zpath


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", default="3.13.17", help="python.org embeddable 版本")
    build(ap.parse_args().python)
