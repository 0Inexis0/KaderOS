#!/usr/bin/env python3
"""Roll the desktop back if it does not start after an update.

The updater leaves pending-health.json behind. After the next start the club
desktop writes its revision to ~/.local/state/kaderos/healthy once it has been
on screen for a while. If the club session is active for GUARD_SECONDS without
that confirmation, the previous desktop is restored and that release is not
installed again until a newer one is published. System packages and personal
data are never touched.
"""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import pwd
import subprocess
import sys
import time


def _load_maintenance():
    # Loaded by path: the desktop has its own module with the same name.
    for path in (Path(__file__).resolve().parent / "maintenance.py",
                 Path("/opt/saar-fighters/system/maintenance.py")):
        if path.is_file():
            spec = importlib.util.spec_from_file_location("kaderos_system_maintenance", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
    raise ImportError("system/maintenance.py not found")


maintenance = _load_maintenance()

try:  # Messages in the club's language; English if that is unavailable.
    sys.path.append(str(Path(__file__).resolve().parents[1] / "app"))
    sys.path.append("/opt/saar-fighters/app")
    from i18n import tr
except Exception:  # noqa: BLE001 - messages must never stop maintenance
    def tr(text, *values):
        return text.format(*values) if values else text

USER = "saar"
GUARD_SECONDS = 300
STEP = 5


def run(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=30,
                          env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})


def session_active(command=run):
    try:
        result = command(["loginctl", "show-user", USER, "--property=State", "--value"])
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and result.stdout.strip() == "active"


def health_file(root=Path("/")):
    try:
        home = Path(pwd.getpwnam(USER).pw_dir)
    except KeyError:
        return None
    return root / home.relative_to("/") / ".local/state/kaderos/healthy"


def confirmed(revision, root=Path("/")):
    path = health_file(root)
    try:
        return path is not None and not path.is_symlink() and path.read_text()[:100].strip() == revision
    except OSError:
        return False


def roll_back(pending, root=Path("/"), command=run):
    state = root / "var/lib/saar-fighters-update"
    result = {"tag": pending.get("tag"), "revision": pending.get("revision"),
              "at": datetime.now(timezone.utc).isoformat()}
    try:
        maintenance.restore_surface(root)
        (state / "rejected.json").write_text(json.dumps(result) + "\n")
        result["restored"] = True
    except Exception as error:  # noqa: BLE001 - the outcome is recorded for the maintainer
        result.update(restored=False, error=str(error))
    public = root / "var/lib/saar-fighters"
    public.mkdir(parents=True, exist_ok=True, mode=0o755)
    maintenance.atomic_write(public / "auto-rollback.json", json.dumps(result).encode())
    if result["restored"] and root == Path("/"):
        try:
            command(["systemctl", "--user", "-M", f"{USER}@", "restart", "saar-home.service"])
        except (OSError, subprocess.SubprocessError):
            print(tr("The previous desktop starts after the next restart."), flush=True)
    return result


def check(root=Path("/"), command=run, sleep=time.sleep, seconds=GUARD_SECONDS):
    state = root / "var/lib/saar-fighters-update"
    marker = state / "pending-health.json"
    try:
        pending = json.loads(marker.read_text())
        revision = pending["revision"]
    except FileNotFoundError:
        return "nothing"
    except (OSError, ValueError, KeyError, TypeError):
        marker.unlink(missing_ok=True)
        return "invalid"
    installed = root / "opt/saar-fighters/.revision"
    if not installed.is_file() or installed.read_text().strip() != revision:
        # Restored or replaced by hand in the meantime.
        marker.unlink(missing_ok=True)
        return "replaced"
    watched = 0
    while watched < seconds:
        if confirmed(revision, root):
            marker.unlink(missing_ok=True)
            print(tr("The new desktop started successfully."), flush=True)
            return "healthy"
        # Only time with an active club session counts, so a computer that is
        # switched off early is checked again at its next start.
        if session_active(command):
            watched += STEP
        sleep(STEP)
    if confirmed(revision, root):
        marker.unlink(missing_ok=True)
        return "healthy"
    print(tr("The new desktop did not start. Restoring the previous desktop …"), flush=True)
    result = roll_back(pending, root, command)
    marker.unlink(missing_ok=True)
    print(tr("Previous desktop restored.") if result["restored"]
          else tr("Restoring failed: {0}", result.get("error")), flush=True)
    return "rolled-back" if result["restored"] else "failed"


def main():
    if sys.argv[1:] or os.geteuid() != 0:
        raise SystemExit(tr("Only started by the system."))
    check()


if __name__ == "__main__":
    main()
