"""Club profiles: existing installations keep Saar-Fighters, new clubs get their own."""
import json
import os
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import club_profile
from club_profile import SAAR_FIGHTERS, load, parse, to_json
from applications import application_catalog, gamemode_catalog


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)

    def write(self, data):
        (self.dir / "club.json").write_text(json.dumps(data) if not isinstance(data, str) else data,
                                            encoding="utf-8")

    def test_existing_installation_without_profile_stays_saar_fighters(self):
        profile = load(self.dir)
        self.assertIs(profile, SAAR_FIGHTERS)
        self.assertEqual(profile.header, "SAAR-FIGHTERS\nAS e.V.")
        self.assertEqual(profile.website, "https://www.saarfighters-as.de/")
        self.assertEqual(profile.language, "de")
        self.assertTrue(profile.logo.is_file())
        self.assertTrue(profile.has("rocket_launch"))
        self.assertFalse(profile.onboarding_pending)

    def test_legacy_catalog_is_unchanged(self):
        apps = application_catalog(SAAR_FIGHTERS)
        self.assertEqual([a.id for a in apps], ["spotify", "web", "youtube", "files", "club"])
        self.assertEqual(apps[-1].description, "Saar-Fighters AS e.V.")
        self.assertEqual([a.id for a in gamemode_catalog(SAAR_FIGHTERS)], ["rocket"])

    def test_preset_keeps_saar_fighters(self):
        self.write({"version": 1, "preset": "saar-fighters"})
        self.assertIs(load(self.dir), SAAR_FIGHTERS)

    def test_new_club(self):
        (self.dir / "logo.png").write_bytes(b"png")
        self.write({"version": 1, "name": "TV Musterstadt", "website": "tv-musterstadt.de",
                    "logo": "logo.png", "language": "en", "features": ["slideshow", "bogus"]})
        profile = load(self.dir)
        self.assertEqual(profile.name, "TV Musterstadt")
        self.assertEqual(profile.header, "TV MUSTERSTADT")
        self.assertEqual(profile.website, "https://tv-musterstadt.de")
        self.assertEqual(profile.logo, self.dir / "logo.png")
        self.assertEqual(profile.features, frozenset({"slideshow"}))
        self.assertFalse(profile.legacy)
        self.assertEqual(gamemode_catalog(profile), [])
        self.assertEqual(application_catalog(profile)[-1].description, "TV Musterstadt")

    def test_club_without_website_has_no_website_tile(self):
        self.write({"version": 1, "name": "SV Ohne Netz"})
        self.assertNotIn("club", [a.id for a in application_catalog(load(self.dir))])

    def test_logo_cannot_leave_profile_folder(self):
        for name in ("../etc/passwd", "/etc/passwd", ".hidden"):
            with self.assertRaises(ValueError):
                parse({"version": 1, "name": "X", "logo": name}, self.dir)

    def test_damaged_profile_still_starts(self):
        for broken in ("{", json.dumps({"version": 9}), json.dumps({"version": 1, "name": 5})):
            self.write(broken)
            profile = load(self.dir)
            self.assertFalse(profile.legacy)
            self.assertFalse(profile.onboarding_pending)

    def test_unknown_language_falls_back_to_english(self):
        self.write({"version": 1, "name": "X", "language": "xx"})
        self.assertEqual(load(self.dir).language, "en")

    def test_round_trip(self):
        self.write({"version": 1, "name": "FC Test", "language": "de", "features": [],
                    "onboarding_pending": True})
        profile = load(self.dir)
        self.assertTrue(profile.onboarding_pending)
        self.write(to_json(profile))
        self.assertEqual(load(self.dir), profile)

    def test_environment_selects_profile_folder(self):
        self.write({"version": 1, "name": "Env Club"})
        with patch.dict(os.environ, {"KADEROS_PROFILE_DIR": str(self.dir)}):
            self.assertEqual(club_profile.load().name, "Env Club")


class HomeProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_new_club_home_has_no_gamemodes_tile(self):
        from main import Home
        with tempfile.TemporaryDirectory() as temp:
            Path(temp, "club.json").write_text(json.dumps({"version": 1, "name": "TV Test",
                                                           "website": "https://example.org"}))
            with patch.dict(os.environ, {"KADEROS_PROFILE_DIR": temp}):
                home = Home(preview=True)
            try:
                self.assertNotIn("gamemodes", home.tiles)
                self.assertIn("TV Test", home.windowTitle())
                self.assertEqual(home.command_for("club")[-1], "https://example.org")
            finally:
                home.device_client.stop()
                home.close()
                home.deleteLater()

    def test_existing_home_unchanged(self):
        from main import Home
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"KADEROS_PROFILE_DIR": temp}):
            home = Home(preview=True)
        try:
            self.assertIn("gamemodes", home.tiles)
            self.assertEqual(home.windowTitle(), "Saar-Fighters · Startseite")
        finally:
            home.device_client.stop()
            home.close()
            home.deleteLater()


if __name__ == "__main__":
    unittest.main()
