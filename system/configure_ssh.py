#!/usr/bin/env python3
"""Apply the explicitly requested LAN maintenance access after a system update."""
import base64
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

try:  # Messages in the club's language; English if that is unavailable.
    sys.path.append(str(Path(__file__).resolve().parents[1] / "app"))
    sys.path.append("/opt/saar-fighters/app")
    from i18n import tr
    import club_profile
except Exception:  # noqa: BLE001 - messages must never stop maintenance
    def tr(text, *values):
        return text.format(*values) if values else text

SERVICE = "saar-sshd.service"
TAILSCALE_PAIRED = "etc/saar-fighters/remote/tailscale-paired"
NETWORKS = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
# Remote maintenance with the support key needs no club password for these
# fixed commands. sudo matches the arguments exactly.
SUDOERS = ('wartung ALL=(root) NOPASSWD: /usr/local/libexec/saar-diagnose-firefox ""\n'
           'wartung ALL=(root) NOPASSWD: /usr/local/libexec/saar-update ""\n'
           'wartung ALL=(root) NOPASSWD: /usr/local/libexec/saar-repair ""\n'
           'wartung ALL=(root) NOPASSWD: /usr/local/libexec/saar-maintenance restore-previous\n')


def public_key(text):
    fields = text.strip().split()
    if len(fields) not in (2, 3) or fields[0] != "ssh-ed25519":
        raise ValueError(tr("Invalid SSH maintenance key"))
    try:
        blob = base64.b64decode(fields[1], validate=True)
    except ValueError as error:
        raise ValueError(tr("Invalid SSH maintenance key")) from error
    if len(blob) != 51 or blob[:19] != b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20":
        raise ValueError(tr("Invalid SSH maintenance key"))
    return "ssh-ed25519 " + fields[1] + " saar-fighters-support\n"


def run(args):
    return subprocess.run(args, check=True, text=True, capture_output=True, timeout=60,
                          env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})


def local_addresses(data):
    addresses = set()
    for interface in data:
        for info in interface.get("addr_info", []):
            try:
                address = ipaddress.ip_address(info.get("local", ""))
            except ValueError:
                continue
            if any(address in network for network in NETWORKS):
                addresses.add(str(address))
    return sorted(addresses)


def sshd_config(root, source):
    text = (source / "ssh/sshd_config").read_text(encoding="utf-8")
    if (root / TAILSCALE_PAIRED).exists():
        # Remote help over the internet: also the maintainer's tailnet, still key-only.
        text, count = re.subn(r"(?m)^(AllowUsers .*)$", r"\1 wartung@100.64.0.0/10", text)
        if count != 1:
            raise RuntimeError(tr("Unexpected SSH configuration"))
    return text.encode()


def maintainer_key(root, source):
    """The SSH key that may log in, or None.

    A club can place its own maintainer's key in
    /etc/saar-fighters/ssh/maintainer_ed25519.pub. The project's support key in
    the repository belongs to the Saar-Fighters maintainer and is only used on
    their computers, never on other clubs' computers.
    """
    own = root / "etc/saar-fighters/ssh/maintainer_ed25519.pub"
    if own.is_file() and not own.is_symlink():
        return public_key(own.read_text(encoding="utf-8"))
    if club_profile.load(root / "etc/saar-fighters").legacy:
        return public_key((source / "ssh/support_ed25519.pub").read_text(encoding="utf-8"))
    return None


def configure(root=Path("/"), command=run):
    if (root / "etc/saar-live").exists():
        print(tr("SSH remote support stays off in the live system."), flush=True)
        return False
    if not (root / "var/lib/saar-base-ready").is_file():
        raise RuntimeError(tr("Not a set-up KaderOS installation"))
    directory = root / "etc/saar-fighters/ssh"
    if (directory / "disabled").exists():
        command(["systemctl", "disable", "--now", SERVICE])
        print(tr("SSH remote support was disabled by the administrator."), flush=True)
        return False
    command(["id", "wartung"])
    source = root / "opt/saar-fighters/system"
    key = maintainer_key(root, source)
    if key is None:
        command(["systemctl", "disable", "--now", SERVICE])
        (directory / "authorized_keys").unlink(missing_ok=True)
        print(tr("SSH on the local network needs a maintainer key. Help over the internet works without one."),
              flush=True)
        return False
    directory.mkdir(parents=True, exist_ok=True, mode=0o755)
    # sshd drops privileges when checking authorized_keys; all users may read the
    # public key, but only root may replace it. The host private key stays 0600.
    if directory.is_symlink():
        raise RuntimeError(tr("The SSH configuration must not be a link"))
    directory.chmod(0o755)
    host_key = directory / "host_ed25519"
    if host_key.is_symlink():
        raise RuntimeError(tr("Invalid SSH host key"))
    if not host_key.exists():
        command(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(host_key)])
    host_key.chmod(0o600)
    contents = {
        directory / "authorized_keys": (key.encode(), 0o644),
        directory / "sshd_config": (sshd_config(root, source), 0o644),
        root / "etc/systemd/system" / SERVICE: ((source / "ssh" / SERVICE).read_bytes(), 0o644),
        root / "usr/local/libexec/saar-diagnose-firefox": ((source / "diagnose_firefox.py").read_bytes(), 0o755),
        root / "etc/sudoers.d/60-saar-firefox-diagnose": (SUDOERS.encode(), 0o440),
    }
    changed = False
    # Stage each file beside its destination, including on separate /usr mounts.
    with tempfile.TemporaryDirectory(prefix="prepare-", dir=directory) as temporary:
        staged = []
        previous = []
        try:
            for index, (target, (content, mode)) in enumerate(contents.items()):
                if target.is_symlink():
                    raise RuntimeError(tr("Unexpected link: {0}", target))
                target.parent.mkdir(parents=True, exist_ok=True)
                fd, name = tempfile.mkstemp(prefix=".saar-ssh-", dir=target.parent)
                candidate = Path(name)
                staged.append((target, candidate, mode))
                with os.fdopen(fd, "wb") as stream:
                    stream.write(content)
                candidate.chmod(mode)
            command(["sshd", "-t", "-f", str(staged[1][1])])
            command(["visudo", "-cf", str(staged[4][1])])
            for target, candidate, mode in staged:
                old = (target.read_bytes(), target.stat().st_mode & 0o777) if target.exists() else None
                previous.append((target, old))
                if old is None or old[0] != candidate.read_bytes():
                    os.replace(candidate, target)
                    changed = True
                target.chmod(mode)
        except BaseException:
            for target, old in reversed(previous):
                if old is None:
                    target.unlink(missing_ok=True)
                else:
                    target.write_bytes(old[0])
                    target.chmod(old[1])
            raise
        finally:
            for _, candidate, _ in staged:
                if candidate.exists():
                    candidate.chmod(0o600)
                candidate.unlink(missing_ok=True)
    command(["systemctl", "daemon-reload"])
    command(["systemctl", "enable", "--now", SERVICE])
    if changed:
        command(["systemctl", "reload", SERVICE])
    command(["systemctl", "is-active", "--quiet", SERVICE])
    print(tr("SSH remote support active: maintenance key only, local IPv4 network only, port 2222."), flush=True)
    try:
        data = json.loads(command(["ip", "-j", "-4", "address", "show", "scope", "global"]).stdout)
        for address in local_addresses(data):
            print(tr("Connection: ssh -p 2222 wartung@{0}", address), flush=True)
        fingerprint = command(["ssh-keygen", "-lf", str(host_key) + ".pub"]).stdout.strip()
        print(tr("Host key: ") + fingerprint, flush=True)
    except (subprocess.SubprocessError, OSError, ValueError):
        print(tr("SSH is running; the local address could not be shown."), flush=True)
    return True


def main():
    if sys.argv[1:] or os.geteuid() != 0:
        raise SystemExit(tr("Only start through the system update button."))
    try:
        # This hook also runs from the already installed SSH updater on its first
        # update, before that older updater knows about the new maintenance tools.
        subprocess.run(["/usr/bin/python", "-I", "/opt/saar-fighters/system/maintenance.py", "install"], check=True)
        configure()
    except Exception as error:
        print(tr("SSH setup failed: {0}", error), file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
