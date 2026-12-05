#!/usr/bin/env python3
"""Undo the old installer wallet opt-out once, without touching stored secrets."""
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


def configure(config_dir, state_dir, run=subprocess.run):
    marker = state_dir / "saar-fighters/kwallet-enabled-v1"
    if marker.exists():
        return False
    config = config_dir / "kwalletrc"
    backup = config_dir / "kwalletrc.before-saar-wallet-fix"
    if config.is_symlink() or backup.is_symlink() or marker.is_symlink():
        raise RuntimeError(tr("Unexpected link in the wallet configuration"))
    config_dir.mkdir(parents=True, exist_ok=True)
    if config.exists() and not backup.exists():
        with backup.open("xb") as stream:
            stream.write(config.read_bytes())
        backup.chmod(0o600)
    run(["kwriteconfig6", "--file", str(config), "--group", "Wallet", "--key", "Enabled", "true"], check=True)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("Old installer opt-out corrected; future user choices are preserved.\n")
    marker.chmod(0o600)
    return True


if __name__ == "__main__":
    import pwd
    if sys.argv[1:] or pwd.getpwuid(os.getuid()).pw_name != "saar":
        raise SystemExit(tr("Only run as the club user."))
    configure(Path.home() / ".config", Path.home() / ".local/state")
