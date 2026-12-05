import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("remove_tailscale", Path(__file__).resolve().parents[1] / "system/remove_tailscale.py")
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)


class RemoveTailscaleTests(unittest.TestCase):
    def test_unrequested_vpn_is_stopped_after_restricting_ssh(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = root / "etc/saar-fighters/ssh/sshd_config"
            config.parent.mkdir(parents=True)
            config.write_text("AllowUsers wartung@100.64.0.0/10")
            calls = []
            def run(args, **kwargs):
                calls.append(args)
                return subprocess.CompletedProcess(args, 0)
            migration.remove(root, run)
            self.assertEqual(calls, [
                ["/usr/bin/python", "-I", "/opt/saar-fighters/system/configure_ssh.py"],
                ["systemctl", "is-enabled", "--quiet", "tailscaled.service"],
                ["systemctl", "disable", "--now", "tailscaled.service"]])
            self.assertFalse(any(args[:2] == ["pacman", "-R"] for args in calls))

    def test_disabled_vpn_is_left_alone(self):
        with tempfile.TemporaryDirectory() as temporary:
            calls = []
            def run(args, **kwargs):
                calls.append(args)
                return subprocess.CompletedProcess(args, 1)
            migration.remove(Path(temporary), run)
            self.assertEqual(calls, [["systemctl", "is-enabled", "--quiet", "tailscaled.service"]])

    def test_requested_remote_help_is_kept(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / migration.PAIRED).parent.mkdir(parents=True)
            (root / migration.PAIRED).touch()
            def run(*args, **kwargs):
                self.fail("A paired computer must keep its remote help")
            migration.remove(root, run)

    def test_live_media_never_changes_services(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "etc").mkdir()
            (root / "etc/saar-live").touch()
            def run(*args, **kwargs):
                self.fail("Must not run a command on live media")
            migration.remove(root, run)
