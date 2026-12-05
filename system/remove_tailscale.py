#!/usr/bin/env python3
"""Keep Tailscale off unless the club asked for remote help in the settings.

Tailscale was briefly enabled on every computer in 2026. It now stays installed
but only runs after an explicit pairing (system/remote_help.py).
"""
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


PAIRED = "etc/saar-fighters/remote/tailscale-paired"


def remove(root=Path("/"), run=subprocess.run):
    if (root / "etc/saar-live").exists() or (root / PAIRED).exists():
        return
    config = root / "etc/saar-fighters/ssh/sshd_config"
    if config.is_file() and "100.64.0.0/10" in config.read_text():
        # Reuse validation, rollback, and the permanent SSH opt-out marker.
        run(["/usr/bin/python", "-I", "/opt/saar-fighters/system/configure_ssh.py"], check=True)
    enabled = run(["systemctl", "is-enabled", "--quiet", "tailscaled.service"],
                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if enabled.returncode == 0:
        run(["systemctl", "disable", "--now", "tailscaled.service"], check=True)
        print(tr("Remote help over the internet is off until it is requested in the settings."), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] or os.geteuid() != 0:
        raise SystemExit(tr("Only start through the system update."))
    remove()
