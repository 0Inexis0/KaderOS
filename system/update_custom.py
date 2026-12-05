#!/usr/bin/env python3
"""Install the latest KaderOS release without running its installation scripts.

The entry point is root-only. Functions accept a filesystem root for isolated
transaction tests; the command line never accepts paths, repositories or refs.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

try:  # Messages in the club's language; English if that is unavailable.
    sys.path.append(str(Path(__file__).resolve().parents[1] / "app"))
    sys.path.append("/opt/saar-fighters/app")
    from i18n import tr
except Exception:  # noqa: BLE001 - messages must never stop maintenance
    def tr(text, *values):
        return text.format(*values) if values else text

REPOSITORY = "https://github.com/0Inexis0/KaderOS.git"
LATEST_RELEASE = "https://api.github.com/repos/0Inexis0/KaderOS/releases/latest"
# Installed systems follow published releases, never the development branch.
# Older releases predate this updater and would be a downgrade.
MINIMUM_RELEASE = (0, 3, 0)
RELEASE_TAG = re.compile(r"v(\d{1,4})\.(\d{1,4})\.(\d{1,4})")
# Only these project-owned integration files are replaced. No account, boot,
# partition, network, authentication or desktop-preference setup is rerun.
INTEGRATIONS = (
    ("system/saar-update", "usr/local/libexec/saar-update", 0o755),
    ("system/update_custom.py", "usr/local/libexec/saar-update-custom.py", 0o755),
    ("system/de.saarfighters.update.policy", "usr/share/polkit-1/actions/de.saarfighters.update.policy", 0o644),
    ("system/de.saarfighters.Home.desktop", "usr/share/applications/de.saarfighters.Home.desktop", 0o644),
    ("system/plasmoid", "usr/share/plasma/plasmoids/de.saarfighters.home", None),
    ("system/desktoptheme/saar-olive", "usr/share/plasma/desktoptheme/saar-olive", None),
)
# Shell scripts without a .sh suffix that are syntax-checked before installing.
SHELL_SCRIPTS = ("saar-update", "saar-install", "saar-maintenance", "saar-repair", "kaderos")
REQUIRED = (
    "app/notification_window.py", "app/notification_bridge.py", "app/notification_watch.py",
    "system/configure_wallet.py",
    "app/system_settings.py", "app/settings_ui.py", "app/system_status.py", "app/notifications.py", "system/energy_profile.py",
    "system/update_packages.py",
    "system/remove_tailscale.py",
    "system/configure_stability.py", "app/spotify_launcher.py",
    "system/playback_status.py", "app/runtime_health.py",
    "system/configure_browser.py", "app/browser.py", "app/application_runner.py",
    "app/maintenance.py", "system/maintenance.py", "system/saar-maintenance",
    "system/de.saarfighters.maintenance.policy", "system/de.saarfighters.Maintenance.desktop",
    "system/configure_ssh.py", "system/diagnose_firefox.py",
    "system/ssh/sshd_config", "system/ssh/saar-sshd.service", "system/ssh/support_ed25519.pub",
    "app/rocket.py", "app/rocket-launch/index.html", "app/rocket-launch/config.json",
    "app/rocket-launch/js/main.js", "app/rocket-launch/js/missile.js",
    "app/rocket-launch/js/ui.js", "app/rocket-launch/js/map.js", "app/rocket-launch/js/audio.js",
    "app/rocket-launch/css/base.css", "app/rocket-launch/css/layout.css", "app/rocket-launch/css/map.css",
    "app/rocket-launch/assets/world-map.svg",
    "app/rocket-launch/assets/Explosion - Sound Effect.mp3",
    "app/rocket-launch/assets/Tactical Nuke Test Countdown and Explosion Sound Effect.mp3",
    "system/configure_display.py",
    "app/slideshow.py", "app/idle_watch.py", "app/assets/slideshow/credits.json",
    "app/assets/slideshow/airsoft-shooter.jpg", "app/assets/slideshow/airsoft-squad.jpg",
    "app/assets/slideshow/airsoft-team.jpg",
    "app/club_profile.py", "app/i18n.py", "app/locales/de.json", "app/locales/en.json",
    "app/main.py", "app/applications.py", "app/devices.py", "app/backend.py", "app/hardware.py", "app/brightness.py", "app/audio.py",
    "app/media.py", "app/media_content.py", "app/music_player.py",
    "app/assets/terrain.svg", "app/assets/home.svg", "app/assets/club-logo.gif",
    "installer/ui.py", "system/first-login.sh", "system/plasma-layout.js",
    "system/plasmoid/metadata.json", "system/plasmoid/contents/ui/main.qml",
    "system/desktoptheme/saar-olive/metadata.json",
    "system/desktoptheme/saar-olive/colors",
    "system/desktoptheme/saar-olive/widgets/panel-background.svg",
    "system/desktoptheme/saar-olive/widgets/tasks.svg",
)


def report(message):
    print(message, flush=True)


def latest_release(opener=urllib.request.urlopen):
    """Return the newest installable release tag, or None if there is none yet."""
    request = urllib.request.Request(LATEST_RELEASE, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "KaderOS-Updater"})
    try:
        with opener(request, timeout=30) as response:
            data = json.loads(response.read(1_000_000))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise RuntimeError(tr("Checking GitHub for releases failed (HTTP {0}). The desktop was not changed.", error.code)) from error
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise RuntimeError(tr("GitHub is not reachable. Check the internet connection; the desktop was not changed.")) from error
    tag = data.get("tag_name") if isinstance(data, dict) else None
    match = RELEASE_TAG.fullmatch(tag or "")
    if not match:
        raise RuntimeError(tr("Invalid release version on GitHub"))
    if tuple(map(int, match.groups())) < MINIMUM_RELEASE:
        return None
    return tag


def fetch_checkout(destination, tag):
    # Ignore inherited git config and disable interactive authentication/hooks.
    env = {"PATH": "/usr/bin:/bin", "HOME": str(destination.parent),
           "LANG": "C.UTF-8", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TERMINAL_PROMPT": "0"}
    try:
        subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "advice.detachedHead=false",
                        "clone", "--depth=1",
                        "--single-branch", "--branch", tag, "--", REPOSITORY,
                        str(destination)], env=env, check=True, timeout=180)
    except subprocess.CalledProcessError as error:
        raise RuntimeError(tr("GitHub download not possible. Check the internet connection and read access to the update repository; the desktop was not changed.")) from error
    revision = subprocess.check_output(["git", "-C", str(destination), "rev-parse", "HEAD"],
                                       env=env, text=True, timeout=15).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise RuntimeError(tr("Invalid GitHub version"))
    return revision


def validate_checkout(checkout):
    for name in REQUIRED + tuple(item[0] for item in INTEGRATIONS):
        if not (checkout / name).exists():
            raise RuntimeError(tr("Update incomplete: {0} is missing", name))
    for folder in ("app", "system", "installer"):
        if (checkout / folder).is_symlink() or not (checkout / folder).is_dir():
            raise RuntimeError(tr("Invalid project folder: {0}", folder))
        for path in (checkout / folder).rglob("*"):
            if path.is_symlink() or not (path.is_file() or path.is_dir()):
                raise RuntimeError(tr("File type not allowed: {0}", path.relative_to(checkout)))
            if path.suffix == ".py":
                ast.parse(path.read_text(), filename=str(path))
            elif path.suffix == ".json":
                json.loads(path.read_text())
            elif path.suffix in (".svg", ".policy"):
                ET.parse(path)
            elif path.suffix == ".sh" or path.name in SHELL_SCRIPTS:
                subprocess.run(["bash", "-n", str(path)], check=True, timeout=10)
    # The new updater must at least start, or no later release could repair it.
    updater = checkout / "system/update_custom.py"
    result = subprocess.run([sys.executable, "-I", str(updater), "--self-test"], capture_output=True,
                            text=True, timeout=60, env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
    if result.returncode != 0 or result.stdout.strip() != "self-test ok":
        raise RuntimeError(tr("The new updater does not start. The desktop was not changed."))


def remove(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


def copy(source, target, mode=None):
    if source.is_dir():
        shutil.copytree(source, target)
        for entry in [target, *target.rglob("*")]:
            entry.chmod(0o755 if entry.is_dir() or os.access(entry, os.X_OK) else 0o644)
    else:
        shutil.copyfile(source, target)
        target.chmod(mode or 0o644)


def install_checkout(checkout, revision, root=Path("/"), force=False):
    """Stage all replacements before touching installed files; rollback on error."""
    state = root / "var/lib/saar-fighters-update"
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    if (state / "recovery.json").exists():
        raise RuntimeError(tr("The previous update was interrupted. An administrator must check recovery.json."))
    # Each sibling backup stays on the target filesystem for atomic renames.
    records = []
    committed = []
    project = root / "opt/saar-fighters"
    if not project.is_dir() or project.is_symlink():
        raise RuntimeError(tr("The installed club desktop is missing or not a folder"))
    version_file = project / ".revision"
    same_revision = version_file.is_file() and version_file.read_text().strip() == revision
    if not force and same_revision and not (project / ".surface-restored.json").exists():
        return False
    with tempfile.TemporaryDirectory(prefix="prepare-", dir=state) as temp:
        payload = Path(temp) / "project"
        payload.mkdir()
        for folder in ("app", "system", "installer"):
            copy(checkout / folder, payload / folder)
        (payload / ".revision").write_text(revision + "\n")
        targets = [(payload, project, None)] + [
            (checkout / src, root / dst, mode) for src, dst, mode in INTEGRATIONS]
        # Preserve the live-only installer boundary on installed machines.
        if (root / "etc/saar-live").exists():
            targets.append((checkout / "installer/saar-install", root / "usr/local/libexec/saar-install", 0o755))
        try:
            for source, target, mode in targets:
                target.parent.mkdir(parents=True, exist_ok=True)
                staged = target.with_name(target.name + ".saar-new")
                backup = target.with_name(target.name + ".saar-previous")
                if staged.exists() or backup.exists() or staged.is_symlink() or backup.is_symlink():
                    raise RuntimeError(tr("Unfinished update at {0}", target))
                if target.is_symlink():
                    raise RuntimeError(tr("Unexpected link: {0}", target))
                records.append((target, staged, backup, target.exists()))
                copy(source, staged, mode)
            # Reserve space for the retained backup before changing the system.
            previous_new = Path(temp) / "previous"
            shutil.copytree(project, previous_new)
            manifest = {p.relative_to(previous_new).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in previous_new.rglob("*") if p.is_file()
                        and "__pycache__" not in p.parts and p.name != ".surface-manifest.json"}
            (previous_new / ".surface-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            journal = state / "recovery.json"
            journal.write_text(json.dumps([[str(p) if isinstance(p, Path) else p for p in row]
                                           for row in records], indent=2))
            for target, staged, backup, existed in records:
                committed.append((target, staged, backup, existed))
                if existed:
                    target.rename(backup)
                staged.rename(target)
        except BaseException:
            # Leave the journal and backups intact if rollback itself fails.
            for target, staged, backup, existed in reversed(committed):
                if backup.exists():
                    remove(target)
                    backup.rename(target)
                elif not existed:
                    remove(target)
            for _, staged, _, _ in records:
                remove(staged)
            (state / "recovery.json").unlink(missing_ok=True)
            raise
        # Retain the previous project before deleting any transaction backups.
        # A cleanup failure keeps recovery.json, so the next update stops safely.
        previous = state / "previous"
        if same_revision and previous.exists():
            # A repair reinstalls the same version; keep the older restore point.
            remove(previous_new)
        else:
            remove(previous)
            previous_new.rename(previous)
        (state / "current-revision").write_text(revision + "\n")
        for _, staged, backup, _ in records:
            remove(backup)
            remove(staged)
        (state / "recovery.json").unlink()
    return True


def state_dir(root=Path("/")):
    return root / "var/lib/saar-fighters-update"


def rejected_revision(root=Path("/")):
    """Revision that the update guard rolled back because the desktop did not start."""
    try:
        return json.loads((state_dir(root) / "rejected.json").read_text()).get("revision")
    except (OSError, ValueError, AttributeError):
        return None


def mark_pending(tag, revision, root=Path("/")):
    """Ask the update guard to confirm that the new desktop starts after the restart."""
    path = state_dir(root) / "pending-health.json"
    path.write_text(json.dumps({"tag": tag, "revision": revision}) + "\n")
    (state_dir(root) / "current-tag").write_text(tag + "\n")


def main():
    if sys.argv[1:] == ["--self-test"]:
        # Called on the downloaded updater before anything is installed.
        print("self-test ok")
        return
    if sys.argv[1:] not in ([], ["--check"], ["--repair"]):
        raise SystemExit(tr("Only start through the update button."))
    check_only = sys.argv[1:] == ["--check"]
    # A repair reinstalls the newest release even if it is already installed or
    # was rolled back, for example after files were damaged.
    repair = sys.argv[1:] == ["--repair"]
    if not check_only and os.geteuid() != 0:
        raise SystemExit(tr("Administrator approval required."))
    report(tr("Looking for the newest version on GitHub …"))
    tag = latest_release()
    if tag is None:
        report(tr("No new release available. The desktop stays unchanged."))
        if check_only:
            return
    else:
        with tempfile.TemporaryDirectory(prefix="saar-github-") as temporary:
            checkout = Path(temporary) / "source"
            report(tr("Downloading release {0} …", tag))
            revision = fetch_checkout(checkout, tag)
            report(tr("Checking release {0} ({1}) …", tag, revision[:12]))
            validate_checkout(checkout)
            if check_only:
                report(tr("Check successful. Nothing was installed."))
                return
            if revision == rejected_revision() and not repair:
                installed = None
            else:
                installed = install_checkout(checkout, revision, force=repair)
        if installed is None:
            report(tr("Release {0} was rolled back automatically because the desktop did not start with it. "
                      "The desktop stays on the previous version until a fixed release is published.", tag))
        elif installed:
            if repair:
                (state_dir() / "rejected.json").unlink(missing_ok=True)
            mark_pending(tag, revision)
            report(tr("Release {0} installed. Desktop and taskbar become active after a restart.", tag))
        else:
            report(tr("Release {0} is already up to date.", tag))
    # Also usable independently of pacman when system package updates fail.
    subprocess.run(["/usr/bin/python", "-I", "/opt/saar-fighters/system/maintenance.py", "install"], check=True)
    subprocess.run(["/usr/bin/python", "-I", "/opt/saar-fighters/system/remove_tailscale.py"], check=True)
    subprocess.run(["/usr/bin/python", "-I", "/opt/saar-fighters/system/configure_browser.py"], check=True)
    subprocess.run(["runuser", "-u", "saar", "--", "/usr/bin/python", "-I", "/opt/saar-fighters/system/configure_wallet.py"], check=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        report(tr("Update failed: {0}", error))
        sys.exit(1)
