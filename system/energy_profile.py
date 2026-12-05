"""Apply an explicit per-user choice; never needs root or changes lid actions."""
import json
from pathlib import Path
import subprocess
import sys
from configure_display import configure

try:  # Messages in the club's language; English if that is unavailable.
    sys.path.append(str(Path(__file__).resolve().parents[1] / "app"))
    sys.path.append("/opt/saar-fighters/app")
    from i18n import tr
except Exception:  # noqa: BLE001 - messages must never stop maintenance
    def tr(text, *values):
        return text.format(*values) if values else text


def apply(profile, config_dir):
    if profile not in ("club", "laptop", "custom"):
        raise ValueError("Unbekanntes Energieprofil")
    configure(config_dir, profile)
    path = Path(config_dir) / "saar-fighters/energy.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"profile": profile}), encoding="utf-8")
    temporary.replace(path)


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError(tr("Please choose exactly one power profile."))
        apply(sys.argv[1], Path.home() / ".config")
        result = subprocess.run(["systemctl", "--user", "restart", "plasma-powerdevil.service"],
                                timeout=12, capture_output=True)
        if result.returncode:
            raise RuntimeError(tr("Profile saved. The power service could not be reloaded. Please log out and in again."))
        print(tr("Power profile saved and power service reloaded."))
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(str(error))
        sys.exit(1)
