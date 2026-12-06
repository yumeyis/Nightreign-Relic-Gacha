# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Local web server for the relic selector UI (ui/). Binds to 127.0.0.1 only.

API (JSON):
  GET  /api/init            effects, groups, settings, platform
  POST /api/check           {effects, curses, mode, dlc}                    -> rules.check
  POST /api/settings        {regulation?, out?}                             -> load baseline regulation.bin
  POST /api/simulate        {effects, curses, mode, dlc, groups}  -> plan warnings + simulation
  POST /api/export          {... , out}                                     -> write modified regulation.bin
  POST /api/live/status     {}                                              -> attach to game, diff vs baseline
  POST /api/live/force      {...}                                           -> write plan into game memory
  POST /api/live/restore    {}                                              -> restore relic tables in memory
  POST /api/save/files      {}                                              -> detected NR0000.sl2 / .co2
  POST /api/save/audit      {path}                                          -> read-only legality audit of a save
"""
from __future__ import annotations

import base64
import binascii
import json
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .i18n import t
from .paths import UI_DIR
from .service import RelicService, ServiceError

App, ApiError = RelicService, ServiceError      # names used by the HTTP handler below

STATIC_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8", ".png": "image/png", ".svg": "image/svg+xml"}


def make_handler(app: App, port: int):
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):      # keep the console quiet
            pass

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code: int = 200) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _host_ok(self) -> bool:
            if self.headers.get("Host") not in hosts:      # block DNS-rebinding / other sites
                self._send(HTTPStatus.FORBIDDEN, b"forbidden", "text/plain")
                return False
            return True

        def do_GET(self):
            if not self._host_ok():
                return
            path = self.path.split("?", 1)[0]
            if path == "/api/init":
                return self._json(app.init())
            name = "index.html" if path in ("/", "/index.html") else path.lstrip("/")
            f = (UI_DIR / name).resolve()
            if UI_DIR.resolve() not in f.parents or not f.is_file():
                return self._send(404, b"not found", "text/plain")
            self._send(200, f.read_bytes(), STATIC_TYPES.get(f.suffix, "application/octet-stream"))

        def do_POST(self):
            if not self._host_ok():
                return
            if not self.headers.get("Content-Type", "").startswith("application/json"):
                return self._send(415, b"json only", "text/plain")
            try:
                n = int(self.headers.get("Content-Length", 0))
                req = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(req, dict):
                    return self._json({"error": t("請求內容必須是 JSON 物件")}, 400)
                req["effects"] = [int(x) for x in req.get("effects", [])]
                req["curses"] = [int(x) for x in req.get("curses", [])]
                p = self.path.split("?", 1)[0]
                if p == "/api/check":
                    res = app.check(req)
                elif p == "/api/settings":
                    app.save_settings(req)
                    app.baseline() if app.settings.get("regulation") else None
                    res = {"message": app.base_info, "baseLoaded": app._base is not None,
                           "settings": app.settings, **app.language_info()}
                elif p == "/api/disclaimer/accept":
                    app.accept_disclaimer()
                    res = {"accepted": True}
                elif p == "/api/simulate":
                    res = app.simulate(req)
                elif p == "/api/export":
                    res = app.export(req)
                elif p == "/api/backup/status":
                    res = app.backup_status()
                elif p == "/api/backup/create":
                    r = app.backup("manual")
                    res = {"message": t("已備份 {n} 個檔案（{mb:.1f} MB）到 {dir}", n=r["files"], mb=r["bytes"] / 1e6, dir=r["dir"])
                           + (t("；部分檔案失敗: ") + t("；").join(r["errors"]) if r["errors"] else ""),
                           "status": app.backup_status()}
                elif p == "/api/backup/open":
                    res = {"message": app.open_backup_dir()}
                elif p == "/api/detect":
                    res = app.detect()
                elif p == "/api/save/files":
                    res = {"files": app.save_files()}
                elif p == "/api/save/audit":
                    res = app.audit_save(str(req.get("path", "")))
                elif p == "/api/save/audit-file":           # file chosen in the browser, base64; never stored
                    try:
                        data = base64.b64decode(str(req.get("data", "")), validate=True)
                    except (binascii.Error, ValueError):
                        return self._json({"error": t("無法讀取存檔: {e}", e="base64")}, 400)
                    res = app.audit_save_data(data, str(req.get("name", "")))
                elif p == "/api/save/reaudit":
                    res = app.reaudit()
                elif p == "/api/combos/save":
                    res = {"combo": app.save_combo(req.get("combo") or {}), "combos": app.combos()}
                elif p == "/api/combos/delete":
                    app.delete_combo(str(req.get("id", "")))
                    res = {"combos": app.combos()}
                elif p == "/api/combos/import":
                    res = app.import_combos(req.get("doc"))
                elif p == "/api/combos/export":
                    ids = req.get("ids")
                    slot = req.get("slot")
                    res = app.export_combos([str(x) for x in ids] if isinstance(ids, list) else None,
                                            slot_index=slot if isinstance(slot, int) else None)
                elif p == "/api/combos/evaluate":
                    slot = req.get("slot")
                    res = app.evaluate_combo(req.get("combo") or {}, int(slot) if isinstance(slot, int) else None)
                elif p.startswith("/api/live/"):
                    action = p.rsplit("/", 1)[1]
                    if action not in ("status", "force", "restore"):
                        return self._send(404, b"not found", "text/plain")
                    res = app.live(action, req)
                else:
                    return self._send(404, b"not found", "text/plain")
                self._json(res)
            except ApiError as e:
                self._json({"error": str(e)}, 400)
            except Exception as e:  # noqa: BLE001 - surface unexpected errors in the UI
                self._json({"error": f"{type(e).__name__}: {e}"}, 500)

    return Handler


def serve(port: int = 8765, open_browser: bool = True) -> None:
    app = App()
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app, port))
    except OSError as e:
        raise SystemExit(
            t("無法啟動本機伺服器（127.0.0.1:{port} 可能已被佔用）：{e}", port=port, e=e) + "\n"
            + t("請關閉重複開啟的視窗，或加上 --port 改用其他埠號。")
        ) from None
    url = f"http://127.0.0.1:{port}/"
    print(t("遺物詞條抽選已啟動: {url}  （關閉此視窗即結束）", url=url))
    if open_browser:
        import webbrowser
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
