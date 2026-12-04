# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Detect the Nightreign install / save folder and back them up into <tool folder>/Backup/<timestamp>/.

Save files : %APPDATA%\\Nightreign\\<SteamID64>\\NR0000.sl2 (+ .bak, seamless co-op .co2). The whole
             %APPDATA%\\Nightreign folder is copied (small: a few MB).
Game folder: Steam install path (registry) -> steamapps/libraryfolders.vdf -> library containing
             steamapps/appmanifest_2622380.acf -> steamapps/common/<installdir>/Game/regulation.bin
Linux/Proton paths are checked too (compatdata/2622380/pfx/.../AppData/Roaming/Nightreign).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

from .i18n import t

APP_ID = "2622380"
SAVE_DIR_NAME = "Nightreign"


# ---------------------------------------------------------------------------- detection
def _steam_roots() -> list[Path]:
    roots: list[Path] = []
    if sys.platform == "win32":
        try:
            import winreg
            for hive, key, val in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                                   (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                                   (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath")):
                try:
                    with winreg.OpenKey(hive, key) as k:
                        roots.append(Path(winreg.QueryValueEx(k, val)[0]))
                except OSError:
                    pass
        except ImportError:
            pass
        roots.append(Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam")
    else:
        home = Path.home()
        roots += [home / ".steam/steam", home / ".local/share/Steam",
                  home / ".var/app/com.valvesoftware.Steam/.local/share/Steam"]
    out = []
    for r in roots:
        try:
            r = r.resolve()
        except OSError:
            continue
        if r.is_dir() and r not in out:
            out.append(r)
    return out


def steam_libraries(steam_roots: list[Path] | None = None) -> list[Path]:
    libs: list[Path] = []
    for root in steam_roots if steam_roots is not None else _steam_roots():
        cands = [root]
        vdf = root / "steamapps" / "libraryfolders.vdf"
        try:
            text = vdf.read_text(encoding="utf-8", errors="replace")
            cands += [Path(m.replace("\\\\", "\\")) for m in re.findall(r'"path"\s+"([^"]+)"', text)]
        except OSError:
            pass
        for c in cands:
            if (c / "steamapps").is_dir() and c not in libs:
                libs.append(c)
    return libs


def detect_regulation(steam_roots: list[Path] | None = None) -> list[Path]:
    """Paths of Game/regulation.bin of every Nightreign install found."""
    found = []
    for lib in steam_libraries(steam_roots):
        acf = lib / "steamapps" / f"appmanifest_{APP_ID}.acf"
        installdir = "ELDEN RING NIGHTREIGN"
        try:
            m = re.search(r'"installdir"\s+"([^"]+)"', acf.read_text(encoding="utf-8", errors="replace"))
            if m:
                installdir = m.group(1)
        except OSError:
            if not (lib / "steamapps" / "common" / installdir).is_dir():
                continue
        reg = lib / "steamapps" / "common" / installdir / "Game" / "regulation.bin"
        if reg.is_file() and reg not in found:
            found.append(reg)
    return found


def detect_save_dirs(env: dict | None = None, steam_roots: list[Path] | None = None) -> list[Path]:
    """%APPDATA%\\Nightreign folders that contain at least one save (*.sl2 / *.co2)."""
    env = os.environ if env is None else env
    cands: list[Path] = []
    if env.get("APPDATA"):
        cands.append(Path(env["APPDATA"]) / SAVE_DIR_NAME)
    for lib in steam_libraries(steam_roots):          # Proton prefixes (Linux / Steam Deck)
        cands.append(lib / "steamapps" / "compatdata" / APP_ID / "pfx" / "drive_c" / "users" / "steamuser"
                     / "AppData" / "Roaming" / SAVE_DIR_NAME)
    out = []
    for c in cands:
        if c.is_dir() and c not in out and (any(c.rglob("*.sl2")) or any(c.rglob("*.co2"))):
            out.append(c)
    return out


def describe_saves(save_dir: Path) -> list[dict]:
    """[{steamId, files:[name...]}] for the UI."""
    out = []
    for sub in sorted(p for p in save_dir.iterdir() if p.is_dir()):
        files = sorted(f.name for f in sub.iterdir() if f.is_file())
        if any(f.endswith((".sl2", ".co2")) for f in files):
            out.append({"steamId": sub.name, "files": files})
    return out


# ---------------------------------------------------------------------------- backup
def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class BackupError(Exception):
    pass


def create_backup(backup_root: Path, regulation: Path | None, save_dirs: list[Path],
                  reason: str = "manual", require_save: bool = True) -> dict:
    """Copy regulation.bin and the save folder(s) into backup_root/<timestamp>/ and write manifest.json."""
    if regulation is None or not Path(regulation).is_file():
        raise BackupError(t("找不到遊戲的 regulation.bin，無法備份"))
    if require_save and not save_dirs:
        raise BackupError(t("找不到遊戲存檔（%APPDATA%\\Nightreign），無法備份；請確認遊戲至少執行過一次"))
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    dest = backup_root / stamp
    n = 1
    while dest.exists():
        n += 1
        dest = backup_root / f"{stamp}_{n}"
    dest.mkdir(parents=True)
    files, errors = [], []

    def copy(src: Path, rel: Path) -> None:
        dst = dest / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(src, dst)
            files.append({"source": str(src), "path": str(rel).replace("\\", "/"),
                          "size": dst.stat().st_size, "sha256": _sha256(dst)})
        except OSError as e:
            errors.append(f"{src}: {e}")

    copy(Path(regulation), Path("regulation.bin"))
    for i, sd in enumerate(save_dirs):
        base = Path("save") if len(save_dirs) == 1 else Path(f"save{i + 1}")
        for f in sorted(sd.rglob("*")):
            if f.is_file():
                copy(f, base / f.relative_to(sd))
    manifest = {"created": datetime.now().isoformat(timespec="seconds"), "reason": reason,
                "regulation": str(regulation), "saveDirs": [str(s) for s in save_dirs],
                "files": files, "errors": errors}
    (dest / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    if not any(f["path"] == "regulation.bin" for f in files) or (require_save and len(files) < 2):
        raise BackupError(t("備份不完整：") + t("；").join(errors) + t("（已保留部分備份於 {dest}）", dest=dest))
    return {"dir": str(dest), "name": dest.name, "files": len(files),
            "bytes": sum(f["size"] for f in files), "errors": errors}


def list_backups(backup_root: Path, limit: int = 20) -> list[dict]:
    out = []
    if not backup_root.is_dir():
        return out
    for d in sorted((p for p in backup_root.iterdir() if p.is_dir()), reverse=True)[:limit]:
        try:
            m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.append({"name": d.name, "dir": str(d), "created": m.get("created", ""), "reason": m.get("reason", ""),
                    "files": len(m.get("files", [])), "bytes": sum(f.get("size", 0) for f in m.get("files", [])),
                    "errors": m.get("errors", [])})
    return out
