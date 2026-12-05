"""Small helpers for multilingual {zh, en, ms} objects."""
from typing import Optional

LANGS = ("zh", "en", "ms")


def pick_lang(lang: Optional[str], campus) -> str:
    """A supported language code; falls back to the campus default language."""
    if lang in LANGS:
        return lang
    return campus.branding.get("default_language") or "en"


def text_in(obj: Optional[dict], lang: str, fallback: str = "") -> str:
    """Text of a multilingual object in `lang`, falling back to en, then any language."""
    if not isinstance(obj, dict):
        return fallback
    for key in (lang, "en", *LANGS):
        value = obj.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return fallback


def all_langs(fn) -> dict:
    """Build {zh, en, ms} by calling fn(lang) for each language."""
    return {lang: fn(lang) for lang in LANGS}
