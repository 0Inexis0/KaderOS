"""Automatic rollback after an update whose desktop does not start, in a temp root."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "app"))
import health  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, PROJECT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = load("update_guard", "system/update_guard.py")
update = load("custom_update_guard", "system/update_custom.py")
maintenance = load("maintenance_guard", "system/maintenance.py")


class Session:
    def __init__(self, active=True):
        self.active = active
        self.calls = []

    def __call__(self, args):
        self.calls.append(args)
        state = "active" if self.active else "online"
        return subprocess.CompletedProcess(args, 0, state + "\n", "")


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / "var/lib/saar-fighters-update"
        self.state.mkdir(parents=True)
        self.project = self.root / "opt/saar-fighters"
        self.project.mkdir(parents=True)
        (self.project / ".revision").write_text("b" * 40 + "\n")
        self.home = self.root / "home/saar"
        account = type("Account", (), {"pw_dir": "/home/saar", "pw_uid": 1000})
        patcher = patch.object(guard.pwd, "getpwnam", return_value=account)
        patcher.start()
        self.addCleanup(patcher.stop)

    def pend(self, revision="b" * 40):
        (self.state / "pending-health.json").write_text(json.dumps({"tag": "v0.4.0", "revision": revision}))

    def test_nothing_pending_does_nothing(self):
        self.assertEqual(guard.check(self.root, Session(), sleep=lambda _: None), "nothing")

    def test_confirmed_desktop_clears_the_check(self):
        self.pend()
        self.assertTrue(health.confirm(self.home, self.project))
        with patch.object(guard.maintenance, "restore_surface") as restore:
            self.assertEqual(guard.check(self.root, Session(), sleep=lambda _: None), "healthy")
        restore.assert_not_called()
        self.assertFalse((self.state / "pending-health.json").exists())

    def test_old_confirmation_does_not_count(self):
        self.pend()
        (self.project / ".revision").write_text("a" * 40)
        health.confirm(self.home, self.project)
        (self.project / ".revision").write_text("b" * 40)
        with patch.object(guard.maintenance, "restore_surface") as restore:
            self.assertEqual(guard.check(self.root, Session(), sleep=lambda _: None, seconds=10), "rolled-back")
        restore.assert_called_once_with(self.root)
        rejected = json.loads((self.state / "rejected.json").read_text())
        self.assertEqual(rejected["revision"], "b" * 40)
        report = json.loads((self.root / "var/lib/saar-fighters/auto-rollback.json").read_text())
        self.assertTrue(report["restored"])
        self.assertFalse((self.state / "pending-health.json").exists())

    def test_failed_restore_is_reported_and_not_rejected(self):
        self.pend()
        with patch.object(guard.maintenance, "restore_surface", side_effect=RuntimeError("no backup")):
            self.assertEqual(guard.check(self.root, Session(), sleep=lambda _: None, seconds=10), "failed")
        report = json.loads((self.root / "var/lib/saar-fighters/auto-rollback.json").read_text())
        self.assertEqual(report["error"], "no backup")
        self.assertFalse((self.state / "rejected.json").exists())

    def test_time_without_a_club_session_does_not_count(self):
        self.pend()
        session = Session(active=False)
        sleeps = []

        def sleep(seconds):
            sleeps.append(seconds)
            if len(sleeps) == 50:
                # The club logs in late and the desktop then confirms itself.
                health.confirm(self.home, self.project)

        with patch.object(guard.maintenance, "restore_surface") as restore:
            self.assertEqual(guard.check(self.root, session, sleep=sleep, seconds=10), "healthy")
        restore.assert_not_called()

    def test_manually_replaced_version_is_not_rolled_back(self):
        self.pend("c" * 40)
        with patch.object(guard.maintenance, "restore_surface") as restore:
            self.assertEqual(guard.check(self.root, Session(), sleep=lambda _: None), "replaced")
        restore.assert_not_called()


class UpdaterGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "root"
        self.checkout = Path(self.temp.name) / "checkout"
        for folder in ("app", "system", "installer"):
            shutil.copytree(PROJECT / folder, self.checkout / folder,
                            ignore=shutil.ignore_patterns("__pycache__"))
        self.project = self.root / "opt/saar-fighters"
        self.project.mkdir(parents=True)
        (self.project / "old-version").write_text("working version")
        self.state = self.root / "var/lib/saar-fighters-update"

    def test_self_test_of_the_new_updater_runs_before_installing(self):
        update.validate_checkout(self.checkout)
        (self.checkout / "system/update_custom.py").write_text("raise SystemExit(3)\n")
        with self.assertRaises(RuntimeError):
            update.validate_checkout(self.checkout)

    def test_repair_reinstalls_and_keeps_the_older_restore_point(self):
        update.install_checkout(self.checkout, "a" * 40, self.root)
        (self.project / "app/main.py").write_text("damaged")
        self.assertFalse(update.install_checkout(self.checkout, "a" * 40, self.root))
        self.assertTrue(update.install_checkout(self.checkout, "a" * 40, self.root, force=True))
        self.assertNotEqual((self.project / "app/main.py").read_text(), "damaged")
        self.assertEqual((self.state / "previous/old-version").read_text(), "working version")

    def run_main(self, argv, revision="a" * 40):
        def fetch(destination, tag):
            shutil.copytree(self.checkout, destination)
            return revision
        state = self.root / "var/lib/saar-fighters-update"
        with patch.object(update, "latest_release", return_value="v0.4.0"), \
             patch.object(update, "fetch_checkout", side_effect=fetch), \
             patch.object(update, "state_dir", return_value=state), \
             patch.object(update, "rejected_revision", return_value=update.rejected_revision(self.root)), \
             patch.object(update, "install_checkout", return_value=True) as install, \
             patch.object(update.subprocess, "run") as run, \
             patch.object(update.os, "geteuid", return_value=0), \
             patch.object(update.sys, "argv", ["saar-update-custom.py", *argv]):
            run.return_value = subprocess.CompletedProcess([], 0, "self-test ok\n", "")
            update.main()
        return install

    def test_rolled_back_release_is_not_installed_again(self):
        self.state.mkdir(parents=True)
        (self.state / "rejected.json").write_text(json.dumps({"revision": "a" * 40}))
        self.run_main([]).assert_not_called()
        self.assertFalse((self.state / "pending-health.json").exists())

    def test_installed_release_waits_for_the_guard(self):
        self.state.mkdir(parents=True)
        self.run_main([]).assert_called_once()
        pending = json.loads((self.state / "pending-health.json").read_text())
        self.assertEqual(pending, {"tag": "v0.4.0", "revision": "a" * 40})
        self.assertEqual((self.state / "current-tag").read_text().strip(), "v0.4.0")

    def test_repair_installs_a_rolled_back_release_again(self):
        self.state.mkdir(parents=True)
        (self.state / "rejected.json").write_text(json.dumps({"revision": "a" * 40}))
        install = self.run_main(["--repair"])
        self.assertTrue(install.call_args.kwargs["force"])
        self.assertFalse((self.state / "rejected.json").exists())


class RescueToolTests(unittest.TestCase):
    def test_install_tools_adds_guard_repair_and_command(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "opt/saar-fighters"
            for folder in ("app", "system"):
                shutil.copytree(PROJECT / folder, project / folder, ignore=shutil.ignore_patterns("__pycache__"))
            maintenance.install_tools(root)
            self.assertTrue((root / "usr/local/bin/kaderos").stat().st_mode & 0o111)
            self.assertTrue((root / "usr/local/libexec/saar-repair").is_file())
            self.assertTrue((root / "usr/local/libexec/saar-update-guard.py").is_file())
            link = root / maintenance.GUARD_LINK
            self.assertEqual(str(link.readlink()), "/etc/systemd/system/saar-update-guard.service")
            maintenance.install_tools(root)

    def test_health_confirmation_without_revision_is_skipped(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertFalse(health.confirm(Path(temp) / "home", Path(temp)))


if __name__ == "__main__":
    unittest.main()
