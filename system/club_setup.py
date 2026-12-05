#!/usr/bin/env python3
"""Install the club details that the setup assistant left as a draft.

Runs as root through `saar-maintenance apply-club`. The draft lies in the club
user's own folder, so every file is opened without following links, limited in
size and checked before anything under /etc changes.
"""
import json
import os
from pathlib import Path
import pwd
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET

try:  # Messages in the club's language; English if that is unavailable.
    sys.path.append(str(Path(__file__).resolve().parents[1] / "app"))
    sys.path.append("/opt/saar-fighters/app")
    from i18n import tr
except Exception:  # noqa: BLE001 - messages must never stop maintenance
    def tr(text, *values):
        return text.format(*values) if values else text
import club_profile  # noqa: E402

USER = "saar"
DRAFT = ".local/state/kaderos/club-draft"
LOGOS = {"logo.png": b"\x89PNG\r\n\x1a\n", "logo.jpg": b"\xff\xd8\xff", "logo.gif": b"GIF8", "logo.svg": None}
LOCALES = {"en": "en_GB.UTF-8", "de": "de_DE.UTF-8"}


def command(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=300,
                          env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})


def read_user_file(path, limit, uid):
    """Read a regular file owned by the club user without following links."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as error:
        raise RuntimeError(tr("The club details could not be read.")) from error
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid not in (uid, 0) or info.st_size > limit:
            raise RuntimeError(tr("The club details could not be read."))
        return stream.read(limit + 1)


def check_logo(name, data):
    if name not in LOGOS or len(data) > 4 * 1024 * 1024:
        raise RuntimeError(tr("The logo must be a PNG, JPG, GIF or SVG file of at most 4 MB."))
    magic = LOGOS[name]
    if magic is not None and not data.startswith(magic):
        raise RuntimeError(tr("The logo must be a PNG, JPG, GIF or SVG file of at most 4 MB."))
    if magic is None:
        try:
            if not ET.fromstring(data).tag.endswith("svg"):
                raise ValueError
        except (ET.ParseError, ValueError) as error:
            raise RuntimeError(tr("The logo must be a PNG, JPG, GIF or SVG file of at most 4 MB.")) from error


def write(path, data, mode=0o644, owner=None):
    if path.is_symlink():
        raise RuntimeError(tr("Unexpected link: {0}", path))
    temporary = path.with_name("." + path.name + ".kaderos-new")
    temporary.unlink(missing_ok=True)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
    if owner is not None:
        os.chown(temporary, *owner)
    os.chmod(temporary, mode)
    os.replace(temporary, path)


def user_config(home, relative):
    """A file in the club user's config folder, only if no link leads elsewhere."""
    path = home / relative
    if path.parent.resolve() != path.parent or not path.parent.is_dir():
        return None
    return path


def set_language(language, home, owner, root=Path("/"), run=command):
    locale = LOCALES[language]
    wanted = locale.split(".")[0].lower() + ".utf8"
    if root == Path("/") and wanted not in run(["locale", "-a"]).stdout.lower().split():
        generated = root / "etc/locale.gen"
        text = generated.read_text() if generated.is_file() else ""
        if f"{locale} UTF-8" not in text.splitlines():
            write(generated, (text.rstrip("\n") + f"\n{locale} UTF-8\n").encode())
        run(["locale-gen"])
    write(root / "etc/locale.conf", f"LANG={locale}\n".encode())
    localerc = user_config(home, ".config/plasma-localerc")
    if localerc is not None:
        write(localerc, f"[Formats]\nLANG={locale}\n[Translations]\nLANGUAGE={language}\n".encode(), owner=owner)
    service = user_config(home, ".config/systemd/user/saar-home.service")
    if service is not None and service.is_file() and not service.is_symlink():
        lines = []
        for line in service.read_text().splitlines():
            if line.startswith("Environment=LANGUAGE="):
                line = f"Environment=LANGUAGE={language}"
            elif line.startswith(("Environment=LANG=", "Environment=LC_ALL=")):
                line = line.split("=", 2)[0] + "=" + line.split("=", 2)[1] + "=" + locale
            lines.append(line)
        write(service, ("\n".join(lines) + "\n").encode(), owner=owner)


def apply(root=Path("/"), run=command):
    if (root / "etc/saar-live").exists():
        raise RuntimeError(tr("This feature is only available on the installed computer."))
    account = pwd.getpwnam(USER)
    home = root / Path(account.pw_dir).relative_to("/")
    draft = home / DRAFT
    if draft.is_symlink() or not draft.is_dir() or draft.stat().st_uid not in (account.pw_uid, 0):
        raise RuntimeError(tr("The club details could not be read."))
    data = json.loads(read_user_file(draft / "club.json", 64 * 1024, account.pw_uid))
    logo_name = data.get("logo") or ""
    target = root / "etc/saar-fighters"
    target.mkdir(parents=True, exist_ok=True, mode=0o755)
    staged_logo = None
    if logo_name:
        if logo_name not in LOGOS:
            raise RuntimeError(tr("The logo must be a PNG, JPG, GIF or SVG file of at most 4 MB."))
        logo = read_user_file(draft / logo_name, 4 * 1024 * 1024, account.pw_uid)
        check_logo(logo_name, logo)
        staged_logo = target / ("new-" + logo_name)
        write(staged_logo, logo)
    data["onboarding_pending"] = False
    try:
        # parse() only looks for the logo next to club.json under its final name.
        profile = club_profile.parse({**data, "logo": staged_logo.name if staged_logo else ""}, target)
        if not profile.name:
            raise ValueError("name")
    except (ValueError, TypeError) as error:
        if staged_logo:
            staged_logo.unlink(missing_ok=True)
        raise RuntimeError(tr("The club details are incomplete.")) from error
    if staged_logo:
        os.replace(staged_logo, target / logo_name)
    for name in LOGOS:
        if name != logo_name:
            (target / name).unlink(missing_ok=True)
    stored = club_profile.to_json(profile, logo_name)
    write(target / "club.json", (json.dumps(stored, ensure_ascii=False, indent=2) + "\n").encode())
    set_language(profile.language, home, (account.pw_uid, account.pw_gid), root, run)
    if root == Path("/"):
        run(["systemctl", "--user", "-M", f"{USER}@", "daemon-reload"])
    print(tr("Club details saved."), flush=True)
    return profile
