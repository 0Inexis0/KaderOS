"""Interface languages for KaderOS.

German texts in the code are the translation keys, so the German interface
of existing installations is exactly what the code says. Other languages
are JSON files in app/locales/<code>.json mapping German text to the
translation. Numbered placeholders ({0}, {1}) are filled after translation.
"""
import json
from pathlib import Path

import club_profile

LOCALES = Path(__file__).resolve().parent / "locales"
SOURCE_LANGUAGE = "de"
_state = {"language": None, "catalog": {}}


def load_catalog(language):
    if language == SOURCE_LANGUAGE:
        return {}
    try:
        data = json.loads((LOCALES / f"{language}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, str)}


def set_language(language):
    if language not in club_profile.LANGUAGES:
        language = "en"
    _state["language"] = language
    _state["catalog"] = load_catalog(language)


def language():
    if _state["language"] is None:
        set_language(club_profile.load().language)
    return _state["language"]


def tr(text, *values):
    """Translate German interface text into the club's language."""
    language()
    result = _state["catalog"].get(text, text)
    if values:
        try:
            return result.format(*values)
        except (IndexError, KeyError, ValueError):
            return text.format(*values)
    return result
