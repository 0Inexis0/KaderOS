"""Interface languages for KaderOS.

English texts in the code are the translation keys. Other languages are
JSON files in app/locales/<code>.json that map the English text to its
translation. Numbered placeholders ({0}, {1}) are filled after translation.
"""
import json
from pathlib import Path

import club_profile

LOCALES = Path(__file__).resolve().parent / "locales"
SOURCE_LANGUAGE = "en"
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
    """Translate English interface text into the club's language."""
    language()
    result = _state["catalog"].get(text, text)
    if values:
        try:
            return result.format(*values)
        except (IndexError, KeyError, ValueError):
            return text.format(*values)
    return result
