#!/usr/bin/env python3
"""Fixed maintenance operations. Recovery replaces only the desktop surface."""
import ast
import hashlib
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
import xml.etree.ElementTree as ET

try:  # Messages in the club's language; English if that is unavailable.
    sys.path.append(str(Path(__file__).resolve().parents[1] / "app"))
    sys.path.append("/opt/saar-fighters/app")
    from i18n import tr
except Exception:  # noqa: BLE001 - messages must never stop maintenance
    def tr(text, *values):
        return text.format(*values) if values else text

SURFACE = (
    ("app", "opt/saar-fighters/app"),
    ("system/plasmoid", "usr/share/plasma/plasmoids/de.saarfighters.home"),
    ("system/plasmoid", "opt/saar-fighters/system/plasmoid"),
    ("system/desktoptheme/saar-olive", "usr/share/plasma/desktoptheme/saar-olive"),
    ("system/desktoptheme/saar-olive", "opt/saar-fighters/system/desktoptheme/saar-olive"),
    ("system/plasma-layout.js", "opt/saar-fighters/system/plasma-layout.js"),
    ("system/maximize-apps.js", "opt/saar-fighters/system/maximize-apps.js"),
    ("system/configure_display.py", "opt/saar-fighters/system/configure_display.py"),
)
TOOLS = (
    ("system/maintenance.py", "usr/local/libexec/saar-maintenance-admin.py", 0o755),
    ("system/saar-maintenance", "usr/local/libexec/saar-maintenance", 0o755),
    ("app/maintenance.py", "usr/local/libexec/saar-maintenance-ui.py", 0o755),
    ("system/de.saarfighters.maintenance.policy", "usr/share/polkit-1/actions/de.saarfighters.maintenance.policy", 0o644),
    ("system/de.saarfighters.Maintenance.desktop", "usr/share/applications/de.saarfighters.Maintenance.desktop", 0o644),
)
# Rescue tools for a broken desktop or updater; installed when present so that
# a restored older desktop keeps them.
RESCUE = (
    ("system/update_guard.py", "usr/local/libexec/saar-update-guard.py", 0o755),
    ("system/saar-update-guard.service", "etc/systemd/system/saar-update-guard.service", 0o644),
    ("system/saar-repair", "usr/local/libexec/saar-repair", 0o755),
    ("system/kaderos", "usr/local/bin/kaderos", 0o755),
)
GUARD_LINK = "etc/systemd/system/graphical.target.wants/saar-update-guard.service"


def read_json(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def atomic_write(path, data, mode=0o644):
    if path.is_symlink():
        raise RuntimeError(tr("Unexpected link in the maintenance configuration"))
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".saar-", dir=path.parent)
    staged = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        staged.chmod(mode)
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


def revision(project):
    try:
        value = (project / ".revision").read_text().strip()
        if len(value) == 40 and all(c in "0123456789abcdef" for c in value):
            return value
    except OSError:
        pass
    return tr("Older installation")


def validate_surface(source):
    if source.is_symlink() or not (source / "app/main.py").is_file():
        raise RuntimeError(tr("No complete desktop backup available."))
    manifest_file = source / ".surface-manifest.json"
    if manifest_file.exists():
        manifest = read_json(manifest_file)
        if not manifest or "app/main.py" not in manifest:
            raise RuntimeError(tr("The backup checksums are missing."))
        for relative, expected in manifest.items():
            path = source / relative
            if Path(relative).is_absolute() or ".." in Path(relative).parts or not path.resolve().is_relative_to(source.resolve()):
                raise RuntimeError(tr("Invalid backup path"))
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise RuntimeError(tr("The backup does not match its checksums."))
    digest = hashlib.sha256((revision(source) + "\n").encode())
    checked = set()
    for relative, _ in SURFACE:
        path = source / relative
        if not path.exists():
            if relative in ("app", "system/plasmoid", "system/desktoptheme/saar-olive"):
                raise RuntimeError(tr("The backup is incomplete: {0}", relative))
            continue  # Older desktops did not have these optional helpers.
        for entry in [path, *sorted(path.rglob("*"))] if path.is_dir() else [path]:
            if entry.is_symlink() or not (entry.is_file() or entry.is_dir()):
                raise RuntimeError(tr("The backup contains links or files that are not allowed."))
            if entry.suffix == ".py":
                tree = ast.parse(entry.read_text(encoding="utf-8"))
                if entry.parent == source / "app":
                    for node in ast.walk(tree):
                        names = [a.name for a in node.names] if isinstance(node, ast.Import) else (
                            [node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
                        for name in names:
                            module = name.split(".")[0]
                            if (module not in sys.stdlib_module_names and module not in {"PySide6", "dbus_next", "shiboken6"}
                                    and not (source / "app" / (module + ".py")).exists()
                                    and not (source / "app" / module / "__init__.py").exists()):
                                raise RuntimeError(tr("The backup is missing a desktop module: {0}", module))
            elif entry.suffix == ".json":
                json.loads(entry.read_text(encoding="utf-8"))
            elif entry.suffix == ".svg":
                ET.parse(entry)
            if entry.is_file() and entry not in checked and "__pycache__" not in entry.parts:
                checked.add(entry)
                digest.update(entry.relative_to(source).as_posix().encode() + b"\0")
                digest.update(hashlib.sha256(entry.read_bytes()).digest())
    return digest.hexdigest()


def refresh(root=Path("/")):
    state = root / "var/lib/saar-fighters-update"
    project = root / "opt/saar-fighters"
    backup = state / "previous"
    restored = read_json(project / ".surface-restored.json")
    backup_version = (read_json(backup / ".surface-restored.json").get("revision", revision(backup))
                      if backup.exists() else tr("None"))
    data = {"current": restored.get("revision", revision(project)), "previous": backup_version,
            "available": False, "reason": tr("No backup yet."),
            "restored_at": restored.get("at")}
    try:
        identity = validate_surface(backup)
        if (state / "recovery.json").exists():
            data["reason"] = tr("An interrupted operation must be checked by an administrator first.")
        elif restored.get("backup_id") == identity:
            data["reason"] = tr("This backup has already been restored.")
        else:
            data.update(available=True, reason="", backup_id=identity)
    except (OSError, ValueError, SyntaxError, RuntimeError, ET.ParseError):
        if backup.exists():
            data["reason"] = tr("The existing backup is incomplete or damaged.")
    public = root / "var/lib/saar-fighters"
    if public.is_symlink():
        raise RuntimeError(tr("Invalid status folder"))
    public.mkdir(parents=True, exist_ok=True, mode=0o755)
    public.chmod(0o755)
    atomic_write(public / "surface-status.json", json.dumps(data, ensure_ascii=False).encode())
    return data


def install_tools(root=Path("/")):
    project = root / "opt/saar-fighters"
    for source, destination, mode in TOOLS:
        # A restored old app may not include this UI at all. Keep the current
        # independent rescue UI instead of downgrading or losing it on SSH setup.
        if (source == "app/maintenance.py" and (project / ".surface-restored.json").exists()
                and (root / destination).is_file()):
            continue
        atomic_write(root / destination, (project / source).read_bytes(), mode)
    for source, destination, mode in RESCUE:
        if (project / source).is_file():
            atomic_write(root / destination, (project / source).read_bytes(), mode)
    link = root / GUARD_LINK
    if (root / "etc/systemd/system/saar-update-guard.service").is_file() and not link.is_symlink():
        link.parent.mkdir(parents=True, exist_ok=True)
        link.unlink(missing_ok=True)
        link.symlink_to("/etc/systemd/system/saar-update-guard.service")
    return refresh(root)


def remove(path):
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def restore_surface(root=Path("/"), expected=None):
    state = root / "var/lib/saar-fighters-update"
    source = state / "previous"
    project = root / "opt/saar-fighters"
    if (root / "etc/saar-live").exists():
        raise RuntimeError(tr("Restoring is only possible on an installed computer."))
    if (state / "recovery.json").exists():
        raise RuntimeError(tr("An earlier operation was interrupted. An administrator must check it."))
    identity = validate_surface(source)
    if expected is not None and expected != identity:
        raise RuntimeError(tr("The backup has changed. Please reload the status."))
    if read_json(project / ".surface-restored.json").get("backup_id") == identity:
        raise RuntimeError(tr("This backup has already been restored."))
    records, committed = [], []
    journal = state / "recovery.json"
    marker = project / ".surface-restored.json"
    old_marker = marker.read_bytes() if marker.exists() else None
    try:
        for relative, destination in SURFACE:
            original = source / relative
            if not original.exists():
                continue
            target = root / destination
            staged = target.with_name(target.name + ".saar-restore-new")
            saved = target.with_name(target.name + ".saar-restore-old")
            if target.is_symlink() or staged.exists() or saved.exists() or staged.is_symlink() or saved.is_symlink():
                raise RuntimeError(tr("An earlier file exchange has not been cleaned up yet."))
            target.parent.mkdir(parents=True, exist_ok=True)
            records.append((target, staged, saved, target.exists()))
            if original.is_dir():
                shutil.copytree(original, staged)
            else:
                shutil.copy2(original, staged)
        atomic_write(journal, json.dumps([[str(p) if isinstance(p, Path) else p for p in r] for r in records]).encode(), 0o600)
        for target, staged, saved, existed in records:
            committed.append((target, staged, saved, existed))
            if existed:
                target.rename(saved)
            staged.rename(target)
        backup_version = read_json(source / ".surface-restored.json").get("revision", revision(source))
        atomic_write(marker, json.dumps({"backup_id": identity, "revision": backup_version,
                     "at": datetime.now(timezone.utc).isoformat()}).encode())
    except BaseException:
        for target, staged, saved, existed in reversed(committed):
            if saved.exists():
                remove(target)
                saved.rename(target)
            elif not existed:
                remove(target)
        if old_marker is None:
            marker.unlink(missing_ok=True)
        else:
            atomic_write(marker, old_marker)
        for _, staged, _, _ in records:
            remove(staged)
        journal.unlink(missing_ok=True)
        raise
    # Retain the immediate pre-restore files until every replacement succeeded.
    for _, staged, saved, _ in records:
        remove(saved)
        remove(staged)
    journal.unlink()
    refresh(root)
    print(tr("Desktop restored. Please restart the computer. Personal data and system packages were not changed."))


def system_module(name):
    """A module of system/, loaded by path because this file also runs as
    /usr/local/libexec/saar-maintenance-admin.py."""
    for path in (Path(__file__).resolve().parent / f"{name}.py",
                 Path(f"/opt/saar-fighters/system/{name}.py")):
        if path.is_file():
            spec = importlib.util.spec_from_file_location(f"kaderos_{name}", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
    raise RuntimeError(tr("Remote help is not installed yet. Please run the system update first."))


def remote_help():
    return system_module("remote_help")


def command(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=30,
                          env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})


def install_remote(root=Path("/")):
    if (root / "etc/saar-live").exists():
        raise RuntimeError(tr("Remote support is off in the live system."))
    # Keep Arch packages consistent. Never skip signature verification or perform
    # a partial upgrade to work around a broken Firefox package.
    subprocess.run(["/usr/bin/python", "-I", "/opt/saar-fighters/system/update_packages.py"], check=True)
    subprocess.run(["/usr/bin/python", "-I", "/opt/saar-fighters/system/configure_ssh.py"], check=True)


def status(root=Path("/"), run=command):
    result = {"surface": read_json(root / "var/lib/saar-fighters/surface-status.json"),
              "live": (root / "etc/saar-live").exists(), "ssh": {"state": "unknown", "addresses": [],
              "installed": (root / "usr/bin/ssh-keygen").is_file() and (root / "usr/bin/sshd").is_file(),
              "disabled": (root / "etc/saar-fighters/ssh/disabled").exists(),
              "has_key": (root / "etc/saar-fighters/ssh/authorized_keys").is_file()}}
    try:
        check = run(["systemctl", "show", "saar-sshd.service", "--property=ActiveState", "--value"])
        if check.returncode == 0:
            result["ssh"]["state"] = check.stdout.strip()
        addresses = run(["ip", "-j", "-4", "address", "show", "scope", "global"])
        networks = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
        for interface in json.loads(addresses.stdout or "[]"):
            for info in interface.get("addr_info", []):
                address = ipaddress.ip_address(info.get("local", "0.0.0.0"))
                if any(address in network for network in networks):
                    result["ssh"]["addresses"].append(str(address))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    try:
        result["internet"] = remote_help().status(root)
    except Exception:  # noqa: BLE001 - the SSH status must still be shown
        result["internet"] = {"installed": False, "paired": False}
    return result


def set_ssh(enabled, root=Path("/"), run=command):
    if (root / "etc/saar-live").exists():
        raise RuntimeError(tr("Remote support is off in the live system."))
    marker = root / "etc/saar-fighters/ssh/disabled"
    if not enabled:
        atomic_write(marker, b"Disabled in the club settings\n")
        result = run(["systemctl", "disable", "--now", "saar-sshd.service"])
        if result.returncode:
            raise RuntimeError(tr("Remote support could not be stopped."))
        print(tr("Remote support switched off. This setting is kept during updates."))
    else:
        old = marker.read_bytes() if marker.exists() else None
        marker.unlink(missing_ok=True)
        try:
            result = run(["/usr/bin/python", "-I", "/opt/saar-fighters/system/configure_ssh.py"])
            if result.returncode:
                raise RuntimeError(tr("Remote support could not be enabled. Please check the system update."))
        except BaseException:
            if old is not None:
                atomic_write(marker, old)
                run(["systemctl", "disable", "--now", "saar-sshd.service"])
            raise
        print(tr("Remote support switched on."))


def main():
    args = sys.argv[1:]
    if not args or args[0] not in ("status", "install", "restore", "restore-previous", "enable-ssh",
                                 "disable-ssh", "install-remote", "remote-pair", "remote-unpair", "apply-club"):
        raise SystemExit(tr("Maintenance action not allowed"))
    action = args[0]
    if action == "restore":
        if len(args) != 2 or len(args[1]) != 64 or any(c not in "0123456789abcdef" for c in args[1]):
            raise SystemExit(tr("Invalid backup id"))
    elif len(args) != 1:
        raise SystemExit(tr("Arguments not allowed"))
    if action == "status":
        print(json.dumps(status(), ensure_ascii=False))
        return
    if os.geteuid() != 0:
        raise SystemExit(tr("Maintenance password required"))
    if action == "install":
        install_tools()
        # Old system updaters call this freshly downloaded hook. Do not start
        # package downloads when the same helper is used just to toggle SSH.
        if os.environ.get("SAAR_UPDATE_INHIBITED") == "1":
            subprocess.run(["/usr/bin/python", "-I", "/opt/saar-fighters/system/configure_browser.py"], check=True)
    elif action == "restore":
        restore_surface(expected=args[1])
    elif action == "restore-previous":
        # For the terminal: restores the backup that the status shows.
        restore_surface()
    elif action == "install-remote":
        install_remote()
    elif action == "remote-pair":
        remote_help().pair()
    elif action == "remote-unpair":
        remote_help().unpair()
    elif action == "apply-club":
        system_module("club_setup").apply()
    else:
        set_ssh(action == "enable-ssh")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(tr("Maintenance failed: {0}", error), file=sys.stderr)
        sys.exit(1)
