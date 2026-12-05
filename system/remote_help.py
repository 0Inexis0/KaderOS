#!/usr/bin/env python3
"""Remote help over the internet with Tailscale, only when the club asks for it.

Pairing starts Tailscale and prints a login link. The club sends this link to
its maintainer, who opens it and signs in; the computer then joins the
maintainer's tailnet and SSH on port 2222 also accepts the tailnet address range
(still only with the support key). No secret is stored in the repository or on
the computer before the maintainer approves the link. Unpairing logs out,
stops Tailscale and removes the address range again.
"""
import json
from pathlib import Path
import re
import subprocess
import sys
import time

try:  # Messages in the club's language; English if that is unavailable.
    sys.path.append(str(Path(__file__).resolve().parents[1] / "app"))
    sys.path.append("/opt/saar-fighters/app")
    from i18n import tr
    import club_profile
except Exception:  # noqa: BLE001 - messages must never stop maintenance
    club_profile = None

    def tr(text, *values):
        return text.format(*values) if values else text

PAIRED = "etc/saar-fighters/remote/tailscale-paired"
SERVICE = "tailscaled.service"
LOGIN_UNIT = "kaderos-remote-pairing"
AUTH_URL = re.compile(r"https://login\.tailscale\.com/a/[A-Za-z0-9]+")


def command(args, check=False, timeout=60):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=check,
                          env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})


def hostname():
    """A readable device name for the maintainer, for example kaderos-tsv-musterstadt."""
    name = ""
    if club_profile is not None:
        try:
            name = club_profile.load().name
        except Exception:  # noqa: BLE001 - the name is only cosmetic
            name = ""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower().replace("ä", "ae").replace("ö", "oe")
                  .replace("ü", "ue").replace("ß", "ss")).strip("-")[:40].strip("-")
    return "kaderos-" + slug if slug else "kaderos"


def tailscale_status(run=command):
    try:
        result = run(["tailscale", "status", "--json"], timeout=15)
        data = json.loads(result.stdout or "{}")
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"state": "unavailable"}
    me = data.get("Self") or {}
    return {"state": data.get("BackendState", "unknown"),
            "url": data.get("AuthURL") if AUTH_URL.fullmatch(data.get("AuthURL") or "") else "",
            "addresses": [a for a in me.get("TailscaleIPs") or [] if "." in a],
            "name": me.get("HostName", ""),
            "network": (data.get("CurrentTailnet") or {}).get("Name", "")}


def status(root=Path("/"), run=command):
    result = {"installed": (root / "usr/bin/tailscale").is_file(), "paired": (root / PAIRED).exists()}
    if result["installed"] and result["paired"]:
        result.update(tailscale_status(run))
    return result


def reconfigure_ssh(run=command):
    run(["/usr/bin/python", "-I", "/opt/saar-fighters/system/configure_ssh.py"], check=True, timeout=300)


def pair(root=Path("/"), run=command, sleep=time.sleep, wait=45):
    if (root / "etc/saar-live").exists():
        raise RuntimeError(tr("Remote support is off in the live system."))
    if not (root / "usr/bin/tailscale").is_file():
        raise RuntimeError(tr("Tailscale is not installed yet. Please run the system update first."))
    marker = root / PAIRED
    marker.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
    marker.write_text("Requested in the club settings\n")
    run(["systemctl", "enable", "--now", SERVICE], check=True)
    reconfigure_ssh(run)
    current = tailscale_status(run)
    if current["state"] == "Running":
        print(tr("Remote help is already connected."), flush=True)
        return current
    # "tailscale up" waits until the maintainer has signed in, so it runs on its
    # own and this helper only reads the login link.
    run(["systemctl", "stop", LOGIN_UNIT + ".service"])
    run(["systemd-run", "--unit", LOGIN_UNIT, "--collect", "--property=RuntimeMaxSec=3600",
         "/usr/bin/tailscale", "up", "--reset", "--ssh", "--hostname", hostname(), "--accept-dns=false",
         "--accept-routes=false"], check=True)
    for _ in range(wait):
        current = tailscale_status(run)
        if current.get("url") or current["state"] == "Running":
            break
        sleep(1)
    if current["state"] == "Running":
        print(tr("Remote help is connected."), flush=True)
    elif current.get("url"):
        print(tr("Send this link to your maintainer: {0}", current["url"]), flush=True)
        print("KADEROS-PAIRING-URL " + current["url"], flush=True)
    else:
        raise RuntimeError(tr("Tailscale did not answer. Check the internet connection and try again."))
    return current


def unpair(root=Path("/"), run=command):
    run(["systemctl", "stop", LOGIN_UNIT + ".service"])
    if (root / "usr/bin/tailscale").is_file():
        run(["tailscale", "logout"], timeout=30)
    run(["systemctl", "disable", "--now", SERVICE], check=True)
    (root / PAIRED).unlink(missing_ok=True)
    reconfigure_ssh(run)
    print(tr("Remote help over the internet is switched off."), flush=True)
