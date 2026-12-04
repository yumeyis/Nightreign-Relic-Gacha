#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""遺物詞條抽選（PySide6 桌面版）的進入點；也是單一 .exe 的進入點。

  RelicGacha.exe                      desktop UI
  RelicGacha.exe --web [--port N]     web UI in the browser
  RelicGacha.exe --smoke-test FILE    non-interactive self test (CI), JSON report to FILE

Without a console (pythonw.exe / windowed .exe) startup failures are written to logs/error.log and shown in a
native Windows message box instead of disappearing silently.
"""
import sys
import traceback
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _log_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "logs"
    return Path(__file__).resolve().parent.parent / "logs"


def _fatal(text: str) -> None:
    log = _log_dir() / "error.log"
    try:
        log.parent.mkdir(exist_ok=True)
        with log.open("a", encoding="utf-8") as f:
            f.write(text + "\n")
    except OSError:
        pass
    if sys.platform == "win32":
        import ctypes
        try:                                        # system language only: the settings may be what failed to load
            from nrrelic import i18n
            i18n.set_language(i18n.detect_system_language())
            t = i18n.t
        except Exception:  # noqa: BLE001
            def t(text, **kw):
                return text.format(**kw) if kw else text
        ctypes.windll.user32.MessageBoxW(None, t("無法啟動遺物詞條抽選：\n\n{text}\n\n（記錄檔：{log}）", text=text[-1500:], log=log),
                                         t("黑夜君臨 遺物詞條抽選"), 0x10)
    elif sys.stderr:
        print(text, file=sys.stderr)


def _arg(name: str, default=None):
    """Tiny argv parser (argparse would try to print to a missing console in the windowed .exe)."""
    if name in sys.argv:
        i = sys.argv.index(name)
        return sys.argv[i + 1] if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith("--") else True
    return default


def main() -> int:
    if _arg("--smoke-test"):
        from nrrelic.selftest import run
        out = _arg("--smoke-test")
        return run(out if isinstance(out, str) else None)
    if _arg("--web"):
        from nrrelic.ui_server import serve
        port = _arg("--port")
        serve(int(port) if isinstance(port, str) else 8765, open_browser=not _arg("--no-browser"))
        return 0
    from nrrelic.qt_app import main as qt_main
    return qt_main()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001 - e.g. a Qt DLL failed to load
        _fatal(traceback.format_exc())
        sys.exit(1)
