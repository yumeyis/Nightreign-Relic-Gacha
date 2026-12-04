# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""UI language: English / Traditional Chinese.

Source strings are written in Traditional Chinese and looked up verbatim in `i18n_en.EN` when the language is
English (gettext style, but the catalog is a plain dict). `t("... {n} ...", n=3)` translates, then `str.format`s.
A string without an English entry is returned unchanged (tests/test_i18n.py fails if a literal is missing).

Language choice: saved setting (settings.json "language") -> system language -> English.
Only Traditional Chinese systems (zh-TW / zh-HK / zh-MO / zh-Hant) get Chinese; anything else, including
Simplified Chinese or an undetectable locale, gets English.
"""
from __future__ import annotations

import locale
import os
import sys

ZH, EN = "zh_tw", "en"
LANGUAGES = {ZH: "繁體中文", EN: "English"}      # language names are shown in their own language, never translated

_current = EN


def normalize(code: str | None) -> str | None:
    """Map a locale tag ('zh_TW.UTF-8', 'zh-Hant-TW', 'en_US', ...) to a supported language, or None if unknown."""
    if not code:
        return None
    c = code.replace("_", "-").split(".")[0].split("@")[0].lower()
    if c in ("c", "posix", ""):
        return None
    if c in LANGUAGES:
        return c
    parts = c.split("-")
    if parts[0] == "zh":
        # Traditional script or a Traditional-Chinese region; plain "zh", zh-CN, zh-SG, zh-Hans are not Traditional
        if "hant" in parts[1:] or {"tw", "hk", "mo"} & set(parts[1:]):
            return ZH
        return EN
    return EN


def detect_system_language() -> str:
    """System UI language, English when it cannot be determined."""
    candidates: list[str | None] = []
    for var in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):      # explicit POSIX-style overrides come first
        v = os.environ.get(var)
        if v:
            candidates.extend(v.split(":"))
    if sys.platform == "win32":
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(85)
            if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, len(buf)):  # type: ignore[attr-defined]
                candidates.append(buf.value)
        except Exception:  # noqa: BLE001 - detection must never break start-up
            pass
    try:
        candidates.append(locale.getlocale()[0])
    except Exception:  # noqa: BLE001
        pass
    for c in candidates:
        lang = normalize(c)
        if lang:
            return lang
    return EN


def resolve_language(saved: str | None) -> str:
    return saved if saved in LANGUAGES else detect_system_language()


def set_language(lang: str) -> str:
    global _current
    _current = lang if lang in LANGUAGES else EN
    return _current


def get_language() -> str:
    return _current


def catalog() -> dict[str, str]:
    from .i18n_en import EN as CATALOG
    return CATALOG


def t(text: str, **kw) -> str:
    """Translate `text` (a Traditional Chinese source string) into the current language and format it."""
    if _current == EN:
        text = catalog().get(text, text)
    return text.format(**kw) if kw else text


def name_of(e: dict) -> str:
    """Effect display name in the current language."""
    if _current == EN:
        return e.get("name_en") or e.get("name_zh_tw") or "?"
    return e.get("name_zh_tw") or e.get("name_en") or "?"


def other_name_of(e: dict) -> str:
    """The name in the language that is not shown (used as a secondary label)."""
    return (e.get("name_zh_tw") if _current == EN else e.get("name_en")) or ""
