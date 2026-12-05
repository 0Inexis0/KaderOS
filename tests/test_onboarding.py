"""Club setup assistant: draft in the user's folder, checked install under /etc."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "app"))
from PySide6.QtWidgets import QApplication  # noqa: E402
import club_profile  # noqa: E402
import i18n  # noqa: E402
import onboarding  # noqa: E402

spec = importlib.util.spec_from_file_location("club_setup", PROJECT / "system/club_setup.py")
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4"
       b"\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / "home/saar"
        (self.home / ".config/systemd/user").mkdir(parents=True)
        (self.home / ".config/systemd/user/saar-home.service").write_text(
            "[Service]\nEnvironment=LANGUAGE=de\nEnvironment=LANG=de_DE.UTF-8\nEnvironment=LC_ALL=de_DE.UTF-8\n")
        (self.root / "etc").mkdir()
        account = type("Account", (), {"pw_dir": "/home/saar", "pw_uid": os.getuid(), "pw_gid": os.getgid()})
        patcher = patch.object(setup.pwd, "getpwnam", return_value=account)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.chown = patch.object(setup.os, "chown")
        self.chown.start()
        self.addCleanup(self.chown.stop)

    def values(self, **extra):
        return {"name": "TSV Musterstadt", "website": "www.tsv.example", "language": "en",
                "theme": "red", **extra}

    def test_draft_is_installed_with_logo_language_and_theme(self):
        logo = self.root / "Vereinslogo.PNG"
        logo.write_bytes(PNG)
        onboarding.write_draft(self.values(), logo, self.home)
        profile = setup.apply(self.root, run=lambda args: subprocess.CompletedProcess(args, 0, "", ""))
        stored = json.loads((self.root / "etc/saar-fighters/club.json").read_text())
        self.assertEqual(stored["name"], "TSV Musterstadt")
        self.assertEqual(stored["theme"], "red")
        self.assertEqual(stored["logo"], "logo.png")
        self.assertFalse(stored["onboarding_pending"])
        self.assertEqual(stored["website"], "https://www.tsv.example")
        self.assertEqual((self.root / "etc/saar-fighters/logo.png").read_bytes(), PNG)
        self.assertEqual(profile.language, "en")
        self.assertEqual((self.root / "etc/locale.conf").read_text(), "LANG=en_GB.UTF-8\n")
        self.assertIn("LANGUAGE=en", (self.home / ".config/plasma-localerc").read_text())
        service = (self.home / ".config/systemd/user/saar-home.service").read_text()
        self.assertIn("Environment=LC_ALL=en_GB.UTF-8", service)
        self.assertNotIn("de_DE", service)
        self.assertEqual(club_profile.load(self.root / "etc/saar-fighters").logo,
                         self.root / "etc/saar-fighters/logo.png")

    def test_fake_logo_and_links_are_rejected(self):
        logo = self.root / "logo.png"
        logo.write_bytes(b"<html>not an image</html>")
        onboarding.write_draft(self.values(), logo, self.home)
        with self.assertRaises(RuntimeError):
            setup.apply(self.root)
        self.assertFalse((self.root / "etc/saar-fighters/club.json").exists())
        draft = onboarding.draft_dir(self.home)
        (draft / "logo.png").unlink()
        (draft / "logo.png").symlink_to("/etc/shadow")
        with self.assertRaises(RuntimeError):
            setup.apply(self.root)

    def test_name_is_required(self):
        with self.assertRaises(ValueError):
            onboarding.write_draft(self.values(name="x" * 81), None, self.home)
        folder = onboarding.write_draft(self.values(name=""), None, self.home)
        self.assertTrue((folder / "club.json").is_file())
        with self.assertRaises(RuntimeError):
            setup.apply(self.root)


class AssistantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        i18n._state["language"] = None

    def test_language_choice_translates_the_assistant_and_name_is_required(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "club.json").write_text('{"version": 1, "onboarding_pending": true}')
            with patch.dict(os.environ, {"KADEROS_PROFILE_DIR": temp}):
                i18n._state["language"] = None
                dialog = onboarding.ClubSetup(preview=True)
                self.assertEqual(dialog.next.text(), "Next")
                dialog.choose_language("de")
                self.assertEqual(dialog.next.text(), "Weiter")
                dialog.forward()
                dialog.forward()
                self.assertEqual(dialog.step, 1)
                self.assertTrue(dialog.message.text())
                dialog.name.setText("  TSV   Musterstadt ")
                for _ in range(4):
                    dialog.forward()
                self.assertEqual(dialog.step, 5)
                self.assertIn("TSV Musterstadt", dialog.summary.text())
                dialog.forward()
                dialog.reject()
                self.assertEqual(i18n.language(), "en")


if __name__ == "__main__":
    unittest.main()
