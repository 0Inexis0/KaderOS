#!/usr/bin/env python3
"""One-time migration back to LAN-only maintenance."""
import os
from pathlib import Path
import subprocess
import sys

try:  # Messages in the club's language; English if that is unavailable.
    sys.path.append(str(Path(__file__).resolve().parents[1] / "app"))
    sys.path.append("/opt/saar-fighters/app")
    from i18n import tr
except Exception:  # noqa: BLE001 - messages must never stop maintenance
    def tr(text, *values):
        return text.format(*values) if values else text


def remove(root=Path("/"), run=subprocess.run):
    if (root / "etc/saar-live").exists():
        return
    config = root / "etc/saar-fighters/ssh/sshd_config"
    if config.is_file() and "100.64.0.0/10" in config.read_text():
        # Reuse validation, rollback, and the permanent SSH opt-out marker.
        run(["/usr/bin/python", "-I", "/opt/saar-fighters/system/configure_ssh.py"], check=True)
    installed = run(["pacman", "-Q", "tailscale"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if installed.returncode == 0:
        run(["systemctl", "disable", "--now", "tailscaled.service"], check=True)
        run(["pacman", "-R", "--noconfirm", "tailscale"], check=True)
        print(tr("Tailscale removed. Remote support is only available on the local network."), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] or os.geteuid() != 0:
        raise SystemExit(tr("Only start through the system update."))
    remove()
