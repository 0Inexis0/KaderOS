"""Interface languages: English source texts, complete German translation."""
import ast
import json
import os
from pathlib import Path
import re
import string
import sys
import tempfile
import unittest
from unittest.mock import patch

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
import i18n

CATALOG = json.loads((APP / "locales/de.json").read_text(encoding="utf-8"))


def placeholders(text):
    return sorted(f for _, f, _, _ in string.Formatter().parse(text) if f is not None)


def translated_keys():
    root = APP.parent
    for path in sorted([*APP.glob("*.py"), *(root / "system").glob("*.py"), *(root / "installer").glob("*.py")]):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == "tr"):
                first = node.args[0] if node.args else None
                yield path.name, node.lineno, first, len(node.args) - 1


class CatalogTests(unittest.TestCase):
    def test_every_interface_text_has_a_german_translation(self):
        missing = []
        for name, line, first, values in translated_keys():
            if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
                missing.append(f"{name}:{line} tr() needs a literal text")
            elif first.value not in CATALOG:
                missing.append(f"{name}:{line} {first.value!r}")
            elif len(placeholders(first.value)) != values:
                missing.append(f"{name}:{line} placeholder count")
        self.assertEqual(missing, [])

    def test_translations_keep_placeholders(self):
        for german, english in CATALOG.items():
            self.assertEqual(placeholders(german), placeholders(english), german)

    def test_source_texts_contain_no_german(self):
        german = re.compile(r"[äöüÄÖÜß]")
        self.assertEqual([e for e in CATALOG if german.search(e)], [])


class LanguageTests(unittest.TestCase):
    def tearDown(self):
        i18n._state.update(language=None, catalog={})

    def test_english_is_the_source_text(self):
        i18n.set_language("en")
        self.assertEqual(i18n.tr("Back"), "Back")
        self.assertEqual(i18n.tr("Page {0} of {1}", 1, 3), "Page 1 of 3")

    def test_german(self):
        i18n.set_language("de")
        self.assertEqual(i18n.tr("Back"), "Zurück")
        self.assertEqual(i18n.tr("Page {0} of {1}", 1, 3), "Seite 1 von 3")
        self.assertEqual(i18n.tr("Unknown text"), "Unknown text")

    def test_existing_installation_stays_german(self):
        with tempfile.TemporaryDirectory() as empty, \
                patch.dict(os.environ, {"KADEROS_PROFILE_DIR": empty}):
            self.assertEqual(i18n.language(), "de")

    def test_new_club_language_from_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "club.json").write_text(json.dumps({"version": 1, "name": "X", "language": "en"}))
            with patch.dict(os.environ, {"KADEROS_PROFILE_DIR": folder}):
                self.assertEqual(i18n.language(), "en")
                self.assertEqual(i18n.tr("Settings"), "Settings")


if __name__ == "__main__":
    unittest.main()
