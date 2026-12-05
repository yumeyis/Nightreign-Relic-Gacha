# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""UI language: detection, persistence, and completeness of the English catalog."""
import ast
import html.parser
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import nrrelic.service as svc
from nrrelic import categories, i18n, rules, tables
from nrrelic.i18n_en import EN
from tests.fixture import build_regulation

ROOT = Path(__file__).resolve().parent.parent
CJK = re.compile(r"[　-鿿＀-￯]")
PLACEHOLDER = re.compile(r"\{(\w+)")


def python_keys() -> set[str]:
    keys: set[str] = set()
    for p in (ROOT / "nrrelic").glob("*.py"):
        if p.name in ("i18n.py", "i18n_en.py", "disclaimer.py"):
            continue
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.args
                    and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
                continue
            if n.func.id in ("t", "tr") or (n.func.id == "add" and p.name == "rules.py"):    # rules.add(rule label, ...)
                keys.add(n.args[0].value)
    for f in [*tables.NORMAL_FAMILIES.values(), *tables.DEEP_FAMILIES.values()]:
        keys.add(f.label)
    keys.update(tables.NORMAL_FAMILIES["shop102"].shapes)
    keys.update(v[1] for v in rules.FAMILY_GROUPS.values())
    keys.update(label for _, label in categories.CATEGORIES)
    keys.update(group for group, _ in categories.GROUPS)
    return keys


def js_keys() -> set[str]:
    keys = set()
    for line in (ROOT / "ui" / "app.js").read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("//"):
            continue
        for m in re.finditer(r'\bt\(\s*"((?:[^"\\]|\\.)*)"', line):
            keys.add(json.loads(f'"{m.group(1)}"'))
    return keys


def html_keys() -> set[str]:
    keys: set[str] = set()

    class P(html.parser.HTMLParser):
        def handle_data(self, data):
            if data.strip() and CJK.search(data):
                keys.add(data.strip())

        def handle_starttag(self, tag, attrs):
            keys.update(v for k, v in attrs if k in ("placeholder", "title") and v and CJK.search(v))

    P().feed((ROOT / "ui" / "index.html").read_text(encoding="utf-8"))
    return keys


class CatalogTests(unittest.TestCase):
    def test_every_source_string_is_translated(self):
        for name, keys in (("python", python_keys()), ("app.js", js_keys()), ("index.html", html_keys())):
            self.assertTrue(keys, name)
            missing = sorted(k for k in keys if k not in EN)
            self.assertEqual(missing, [], f"{name}: no English entry for these strings")

    def test_placeholders_match(self):
        for zh, en in EN.items():
            self.assertEqual(sorted(PLACEHOLDER.findall(zh)), sorted(PLACEHOLDER.findall(en)), zh)

    def test_translations_are_english(self):
        for zh, en in EN.items():
            self.assertFalse(CJK.search(en), f"CJK left in the translation of {zh!r}")

    def test_t_formats_and_falls_back(self):
        try:
            i18n.set_language("zh_tw")
            self.assertEqual(i18n.t("詞條 {n}", n=2), "詞條 2")
            i18n.set_language("en")
            self.assertEqual(i18n.t("詞條 {n}", n=2), "Effect 2")
            self.assertEqual(i18n.t("沒有這個翻譯"), "沒有這個翻譯")          # unknown source strings pass through
        finally:
            i18n.set_language("zh_tw")


class DetectionTests(unittest.TestCase):
    def test_normalize(self):
        cases = {"zh_TW.UTF-8": "zh_tw", "zh-TW": "zh_tw", "zh_HK": "zh_tw", "zh-Hant-TW": "zh_tw", "zh_Hant": "zh_tw",
                 "zh_MO": "zh_tw", "zh-Hant": "zh_tw", "en_US.UTF-8": "en", "en": "en", "ja_JP": "en", "de": "en",
                 "zh_CN": "en", "zh-Hans-CN": "en", "zh": "en", "zh_TW@euro": "zh_tw",
                 "C": None, "POSIX": None, "": None, None: None}
        for code, want in cases.items():
            self.assertEqual(i18n.normalize(code), want, code)

    def _detect(self, env: dict, getlocale=(None, None)):
        with mock.patch.dict("os.environ", env, clear=True), mock.patch("locale.getlocale", return_value=getlocale), \
                mock.patch("sys.platform", "linux"):
            return i18n.detect_system_language()

    def test_detect_from_environment(self):
        self.assertEqual(self._detect({"LANG": "zh_TW.UTF-8"}), "zh_tw")
        self.assertEqual(self._detect({"LANG": "en_US.UTF-8"}), "en")
        self.assertEqual(self._detect({"LC_ALL": "zh_TW.UTF-8", "LANG": "en_US.UTF-8"}), "zh_tw")     # LC_ALL wins
        self.assertEqual(self._detect({"LANGUAGE": "zh_TW:en"}), "zh_tw")
        self.assertEqual(self._detect({"LANG": "C", "LANGUAGE": "zh_TW"}), "zh_tw")                    # skips "C"
        self.assertEqual(self._detect({"LANG": "zh_CN.UTF-8"}), "en")                                  # Simplified -> English

    def test_detect_falls_back(self):
        self.assertEqual(self._detect({}), "en")                                    # nothing to go on -> English
        self.assertEqual(self._detect({"LANG": "C"}), "en")
        self.assertEqual(self._detect({}, ("zh_TW", "UTF-8")), "zh_tw")             # python locale as the last source
        with mock.patch.dict("os.environ", {}, clear=True), mock.patch("locale.getlocale", side_effect=ValueError):
            self.assertEqual(i18n.detect_system_language(), "en")

    def test_resolve_prefers_saved(self):
        with mock.patch.object(i18n, "detect_system_language", return_value="zh_tw"):
            self.assertEqual(i18n.resolve_language("en"), "en")
            self.assertEqual(i18n.resolve_language("zh_tw"), "zh_tw")
            self.assertEqual(i18n.resolve_language(None), "zh_tw")
            self.assertEqual(i18n.resolve_language("fr"), "zh_tw")                  # invalid saved value -> detect


class ServiceLanguageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.patch = mock.patch.object(svc, "SETTINGS", self.d / "settings.json")
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()
        i18n.set_language("zh_tw")

    def test_follows_system_until_chosen_then_remembers(self):
        with mock.patch.object(i18n, "detect_system_language", return_value="en"):
            app = svc.RelicService()
            self.assertEqual(app.lang, "en")
            self.assertEqual(i18n.get_language(), "en")
            self.assertFalse(app.language_info()["languageSaved"])
            self.assertNotIn("language", app.settings)                   # nothing stored until the user chooses
            app.save_settings({"language": "zh_tw"})
            self.assertEqual(i18n.get_language(), "zh_tw")
        # a new start: the saved choice beats the system language
        with mock.patch.object(i18n, "detect_system_language", return_value="en"):
            self.assertEqual(json.loads((self.d / "settings.json").read_text())["language"], "zh_tw")
            app2 = svc.RelicService()
            self.assertEqual(app2.lang, "zh_tw")
            self.assertTrue(app2.language_info()["languageSaved"])

    def test_invalid_language_is_ignored(self):
        with mock.patch.object(i18n, "detect_system_language", return_value="en"):
            app = svc.RelicService()
            app.save_settings({"language": "klingon"})
            self.assertNotIn("language", app.settings)
            self.assertEqual(app.lang, "en")

    def test_english_output(self):
        reg = self.d / "regulation.bin"
        reg.write_bytes(build_regulation())
        (self.d / "settings.json").write_text(json.dumps({"language": "en", "regulation": str(reg), "autoBackup": False}))
        app = svc.RelicService()
        info = app.init()
        self.assertEqual(info["language"], "en")
        self.assertEqual(info["catalog"]["合法"], "Legal")                   # the web UI gets the table
        self.assertEqual(info["groups"]["reward"], "Expedition rewards (10 groups)")
        self.assertIn("Regulation loaded", info["baseInfo"])
        self.assertIn("AS IS", info["disclaimer"]["text"])
        r = app.check({"effects": [7010500, 7340000], "curses": [], "mode": "normal", "dlc": True})
        self.assertTrue(all(not CJK.search(c["rule"] + c["msg"]) for c in r["checks"] if c["rule"] != "Basis"), r)
        bad = app.check({"effects": [7010500, 7010700], "curses": [], "mode": "normal", "dlc": True})
        self.assertIn("exclusive", json.dumps(bad["checks"]))
        sim = app.simulate({"effects": [7010500, 7340000], "curses": [], "mode": "normal", "dlc": True,
                            "groups": ["shop102", "reward"]})
        self.assertEqual(sorted({s["shape"] for f in sim["sim"] for s in f["shapes"]}), ["Delicate", "Grand", "Polished"])
        self.assertTrue(all(not CJK.search(f["label"]) for f in sim["sim"]))
        with self.assertRaises(svc.ServiceError) as cm:
            app.plan({"effects": [], "curses": [], "mode": "normal", "groups": ["reward"]}, app.baseline())
        self.assertEqual(str(cm.exception), "1-3 positive effects are required")
        app.save_settings({"language": "zh_tw"})
        self.assertEqual(app.init()["catalog"], {})                          # source language needs no table
        self.assertIn("免責聲明", app.init()["disclaimer"]["title"])


class HttpTests(unittest.TestCase):
    """The web UI talks to the server: language comes with /api/init and is changed through /api/settings."""

    def test_language_over_http(self):
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer

        from nrrelic.ui_server import make_handler
        with tempfile.TemporaryDirectory() as d, mock.patch.object(svc, "SETTINGS", Path(d) / "settings.json"), \
                mock.patch("nrrelic.backup.detect_regulation", return_value=[]):
            (Path(d) / "settings.json").write_text('{"language": "en"}')
            srv = ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: None)
            port = srv.server_address[1]
            srv.RequestHandlerClass = make_handler(svc.RelicService(), port)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                def call(path, body=None):
                    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method="POST" if body is not None else "GET",
                                                 data=json.dumps(body).encode() if body is not None else None,
                                                 headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(req) as r:
                        return json.loads(r.read())
                init = call("/api/init")
                self.assertEqual((init["language"], init["catalog"]["合法"]), ("en", "Legal"))
                self.assertEqual(init["languages"], {"zh_tw": "繁體中文", "en": "English"})
                r = call("/api/settings", {"language": "zh_tw"})
                self.assertEqual((r["language"], r["catalog"]), ("zh_tw", {}))
                self.assertEqual(call("/api/init")["disclaimer"]["title"], "免責聲明（請先閱讀）")
                self.assertEqual(json.loads((Path(d) / "settings.json").read_text())["language"], "zh_tw")
            finally:
                srv.shutdown()
                srv.server_close()
                i18n.set_language("zh_tw")


if __name__ == "__main__":
    unittest.main()
