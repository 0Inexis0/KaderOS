"""Pairing with the maintainer's tailnet, with every command simulated."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("remote_help", PROJECT / "system/remote_help.py")
remote = importlib.util.module_from_spec(spec)
spec.loader.exec_module(remote)
spec = importlib.util.spec_from_file_location("configure_ssh_remote", PROJECT / "system/configure_ssh.py")
ssh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ssh)

URL = "https://login.tailscale.com/a/1a2b3c4d5e"


class Tailscale:
    def __init__(self, states):
        self.states = list(states)
        self.calls = []

    def __call__(self, args, check=False, timeout=60):
        self.calls.append(args)
        if args[:2] == ["tailscale", "status"]:
            state = self.states.pop(0) if len(self.states) > 1 else self.states[0]
            return subprocess.CompletedProcess(args, 0, json.dumps(state), "")
        return subprocess.CompletedProcess(args, 0, "", "")


class RemoteHelpTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "usr/bin").mkdir(parents=True)
        (self.root / "usr/bin/tailscale").touch()

    def test_pairing_shows_the_login_link_without_waiting_for_it(self):
        tailscale = Tailscale([{"BackendState": "Stopped"}, {"BackendState": "NeedsLogin"},
                               {"BackendState": "NeedsLogin", "AuthURL": URL}])
        result = remote.pair(self.root, tailscale, sleep=lambda _: None)
        self.assertEqual(result["url"], URL)
        self.assertTrue((self.root / remote.PAIRED).exists())
        self.assertIn(["systemctl", "enable", "--now", "tailscaled.service"], tailscale.calls)
        start = next(args for args in tailscale.calls if args[0] == "systemd-run")
        self.assertIn("--accept-dns=false", start)
        self.assertEqual(start[start.index("--hostname") + 1][:7], "kaderos")
        # SSH is reconfigured to add the tailnet range before the login starts.
        self.assertLess(tailscale.calls.index(["/usr/bin/python", "-I", "/opt/saar-fighters/system/configure_ssh.py"]),
                        tailscale.calls.index(start))

    def test_foreign_links_are_never_shown(self):
        tailscale = Tailscale([{"BackendState": "NeedsLogin", "AuthURL": "https://example.com/a/x"}])
        with self.assertRaises(RuntimeError):
            remote.pair(self.root, tailscale, sleep=lambda _: None, wait=3)

    def test_connected_device_reports_its_address(self):
        (self.root / remote.PAIRED).parent.mkdir(parents=True)
        (self.root / remote.PAIRED).touch()
        tailscale = Tailscale([{"BackendState": "Running", "Self": {"HostName": "kaderos-tsv",
                               "TailscaleIPs": ["100.101.1.2", "fd7a::1"]}}])
        status = remote.status(self.root, tailscale)
        self.assertEqual(status["state"], "Running")
        self.assertEqual(status["addresses"], ["100.101.1.2"])

    def test_unpairing_logs_out_and_removes_the_tailnet_from_ssh(self):
        (self.root / remote.PAIRED).parent.mkdir(parents=True)
        (self.root / remote.PAIRED).touch()
        tailscale = Tailscale([{}])
        remote.unpair(self.root, tailscale)
        self.assertFalse((self.root / remote.PAIRED).exists())
        self.assertIn(["tailscale", "logout"], tailscale.calls)
        self.assertIn(["systemctl", "disable", "--now", "tailscaled.service"], tailscale.calls)

    def test_live_system_never_pairs(self):
        (self.root / "etc").mkdir()
        (self.root / "etc/saar-live").touch()
        with self.assertRaises(RuntimeError):
            remote.pair(self.root, Tailscale([{}]))

    def test_ssh_accepts_the_tailnet_only_while_paired(self):
        source = PROJECT / "system"
        self.assertNotIn(b"100.64.0.0/10", ssh.sshd_config(self.root, source))
        (self.root / remote.PAIRED).parent.mkdir(parents=True)
        (self.root / remote.PAIRED).touch()
        self.assertIn(b"wartung@100.64.0.0/10", ssh.sshd_config(self.root, source))
        self.assertEqual(remote.PAIRED, ssh.TAILSCALE_PAIRED)


if __name__ == "__main__":
    unittest.main()
