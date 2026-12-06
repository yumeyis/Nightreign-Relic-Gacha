# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Non-interactive self test: `RelicGacha.exe --smoke-test report.json` (used by CI on the built .exe).

Checks that the packaged app can load its data and UI files, run the legality check, round-trip AES + DCX_ZSTD,
build the Qt window and, on Windows, call the real kernel32 process APIs used for live editing.
Exit code 0 = all checks passed; a JSON report is written to the given path.
"""
from __future__ import annotations

import json
import os
import struct
import sys
import traceback
from pathlib import Path


def _checks():
    from . import __version__
    from .paths import FROZEN, UI_DIR
    from .paths import APP_ROOT, BACKUP_DIR, RESOURCE_ROOT, SETTINGS_FILE
    yield "version", f"{__version__} (frozen={FROZEN})"
    yield "paths", f"resources={RESOURCE_ROOT} app={APP_ROOT} settings={SETTINGS_FILE} backup={BACKUP_DIR}"

    from . import i18n
    assert i18n.catalog(), "English catalog is empty"
    yield "i18n", f"system language={i18n.detect_system_language()}"

    from .rules import check, load_effect_index
    idx = load_effect_index()
    assert len(idx) > 500, f"only {len(idx)} effects loaded"
    yield "data", f"{len(idx)} effects"

    r = check([7010500, 7340000, 7000002], [], "normal", True, idx)
    assert r["ok"], r
    yield "legality check", "ok"

    from .audit import audit_relic, load_relic_index
    from .savefile import SaveRelic
    ridx = load_relic_index()
    assert audit_relic(SaveRelic(0xC0000001, 1000002, [7010500, 7340000, 7000002], [-1] * 3), ridx, idx) == []
    yield "save audit", f"{len(ridx)} relics"

    from . import combos as cb
    vessels = cb.load_vessels()
    c = cb.sanitize_combo({"name": "selftest", "vessel": 1000,
                           "normal": [cb.make_slot(1000002, [7010500, 7340000, 7000002], [])]}, vessels)
    assert cb.evaluate(c, None, ridx, idx, vessels)["slots"]["normal"][0]["issues"] == [], c
    yield "relic combinations", f"{len(vessels)} vessels"

    assert (UI_DIR / "index.html").is_file() and (UI_DIR / "app.js").is_file(), UI_DIR
    yield "web ui files", str(UI_DIR)

    from .regulation import DCX_HEADER_SIZE, dcx_compress, dcx_decompress, decrypt, encrypt
    hdr = bytearray(DCX_HEADER_SIZE)
    struct.pack_into(">4siiiii4s", hdr, 0, b"DCX\0", 0x11000, 0x18, 0x24, 0x44, 0x4C, b"DCS\0")
    struct.pack_into(">4s4sib3xii", hdr, 0x24, b"DCP\0", b"ZSTD", 0x20, 15, 0, 0)
    struct.pack_into(">i4si", hdr, 0x40, 0x00010100, b"DCA\0", 8)
    payload = bytes(range(256)) * 64
    blob = encrypt(dcx_compress(bytes(hdr), payload), bytes(16))
    assert dcx_decompress(decrypt(blob)[1])[1] == payload
    yield "aes + zstd", "round trip ok"

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from .qt_app import MainWindow
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.set_slot(0, 7010500)
    assert w.check_res and w.check_res["ok"]
    w.close()
    app.processEvents()
    yield "qt window", "created"

    if sys.platform == "win32":
        from . import eac
        st = eac.collect()
        assert st.active is not None and st.services, st.report()     # advapi32 + Toolhelp32 calls worked
        yield "eac detection", f"active={st.active} services={st.services}"
        from . import i18n
        from .live import LiveError, WindowsProcessMemory
        i18n.set_language("zh_tw")                  # the assertion below matches the Chinese message
        try:
            WindowsProcessMemory("nightreign_selftest_not_running.exe")
            raise AssertionError("expected LiveError")
        except LiveError as e:
            assert "找不到執行中" in str(e), e       # process scan (Toolhelp32 + structs) worked
        yield "kernel32 process scan", "ok"


def run(out: str | None) -> int:
    report = {"ok": True, "checks": []}
    try:
        for name, detail in _checks():
            report["checks"].append({"name": name, "ok": True, "detail": detail})
    except BaseException:  # noqa: BLE001 - report everything
        report["ok"] = False
        report["error"] = traceback.format_exc()
    text = json.dumps(report, ensure_ascii=False, indent=1)
    if out:
        Path(out).write_text(text, encoding="utf-8")
    elif sys.stdout:
        print(text)
    return 0 if report["ok"] else 1
