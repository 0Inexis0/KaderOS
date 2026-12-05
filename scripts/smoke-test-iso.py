#!/usr/bin/env python3
"""Boot a KaderOS ISO in QEMU and check the live desktop through the guest agent.

Used by the release pipeline before an ISO is attached to a release, and
usable locally:  python scripts/smoke-test-iso.py kaderos.iso --out /tmp/smoke
Nothing is installed; the VM has no disk. Results and a screenshot go to --out.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

OVMF = ("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_CODE.fd",
        "/usr/share/edk2/x64/OVMF_CODE.4m.fd", "/usr/share/edk2-ovmf/x64/OVMF_CODE.fd")


class Channel:
    """A JSON line protocol over a UNIX socket (QEMU guest agent or QMP)."""

    def __init__(self, path, deadline):
        while True:
            try:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self.sock.connect(str(path))
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(1)
        self.buffer = b""

    def receive(self, timeout):
        self.sock.settimeout(timeout)
        while b"\n" not in self.buffer:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("channel closed")
            self.buffer += chunk
        line, self.buffer = self.buffer.split(b"\n", 1)
        return json.loads(line) if line.strip() else self.receive(timeout)

    def call(self, command, arguments=None, timeout=10):
        message = {"execute": command}
        if arguments is not None:
            message["arguments"] = arguments
        self.sock.sendall(json.dumps(message).encode() + b"\n")
        while True:
            answer = self.receive(timeout)
            if "return" in answer or "error" in answer:
                if "error" in answer:
                    raise RuntimeError(answer["error"])
                return answer["return"]


def start_vm(iso, folder, firmware):
    kvm = os.access("/dev/kvm", os.R_OK | os.W_OK)
    command = ["qemu-system-x86_64", "-machine", "q35", "-accel", "kvm" if kvm else "tcg",
               "-cpu", "host" if kvm else "max", "-m", "4096", "-smp", "4",
               "-cdrom", str(iso), "-boot", "d", "-display", "none", "-device", "virtio-vga",
               "-nic", "user,model=virtio-net-pci",
               "-chardev", f"socket,path={folder / 'qga.sock'},server=on,wait=off,id=qga0",
               "-device", "virtio-serial",
               "-device", "virtserialport,chardev=qga0,name=org.qemu.guest_agent.0",
               "-qmp", f"unix:{folder / 'qmp.sock'},server=on,wait=off",
               "-serial", f"file:{folder / 'serial.log'}"]
    if firmware == "uefi":
        code = next((path for path in OVMF if Path(path).is_file()), None)
        if code is None:
            raise SystemExit("OVMF firmware not found")
        command += ["-drive", f"if=pflash,format=raw,readonly=on,file={code}"]
    print("Starting:", " ".join(command), flush=True)
    return subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=open(folder / "qemu.log", "wb"))


def guest_agent(folder, deadline):
    """Wait until the live system has started its guest agent."""
    while True:
        try:
            agent = Channel(folder / "qga.sock", deadline)
            token = int(time.time())
            agent.sock.sendall(json.dumps({"execute": "guest-sync", "arguments": {"id": token}}).encode() + b"\n")
            while agent.receive(5).get("return") != token:
                pass
            agent.call("guest-ping")
            return agent
        except (OSError, ConnectionError, ValueError, RuntimeError):
            if time.monotonic() > deadline:
                raise SystemExit("The live system did not start its guest agent in time.")
            time.sleep(5)


def run(agent, script, timeout=120):
    pid = agent.call("guest-exec", {"path": "/bin/bash", "arg": ["-c", script], "capture-output": True})["pid"]
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        result = agent.call("guest-exec-status", {"pid": pid})
        if result.get("exited"):
            output = base64.b64decode(result.get("out-data", "")).decode(errors="replace")
            output += base64.b64decode(result.get("err-data", "")).decode(errors="replace")
            return result.get("exitcode", 1), output.strip()
        time.sleep(1)
    return 124, "timed out"


USER_SERVICE = ("runuser -u saar -- env XDG_RUNTIME_DIR=/run/user/1000 "
                "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus systemctl --user")
CHECKS = {
    "login_manager": "systemctl is-active sddm",
    "club_session": "loginctl show-user saar --property=State --value | grep -qx active",
    "home_screen": USER_SERVICE + " is-active saar-home.service",
    "neutral_profile": "grep -q '\"onboarding_pending\": true' /etc/saar-fighters/club.json",
    "english_locale": "grep -qx 'LANG=en_GB.UTF-8' /etc/locale.conf",
    "kaderos_command": "test -x /usr/local/bin/kaderos && /usr/local/bin/kaderos help >/dev/null",
    "update_guard": "test -L /etc/systemd/system/graphical.target.wants/saar-update-guard.service",
    "tailscale_off": "command -v tailscale && ! systemctl is-enabled --quiet tailscaled",
    "apps": "flatpak info --system com.spotify.Client >/dev/null && flatpak info --system com.brave.Browser >/dev/null"
            " && flatpak info --system com.rustdesk.RustDesk >/dev/null",
    "installer": "test -x /usr/local/libexec/saar-install",
    # systemd tries to attach the virtual CD drive as a loop device; that only
    # happens when the ISO is a CD and says nothing about KaderOS.
    "no_failed_units": "failed=$(systemctl list-units --failed --no-legend --plain"
                       " | grep -v '^systemd-loop@.*-block-sr[0-9]*\\.service'); "
                       "test -z \"$failed\" || { echo \"$failed\"; false; }",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("iso", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--firmware", choices=("bios", "uefi"), default="uefi")
    parser.add_argument("--timeout", type=int, default=900, help="seconds until the desktop must run")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="kaderos-smoke-"))
    vm = start_vm(args.iso.resolve(), folder, args.firmware)
    results = {}
    try:
        deadline = time.monotonic() + args.timeout
        agent = guest_agent(folder, deadline)
        print("Guest agent answers.", flush=True)
        # The desktop needs a moment after the agent; retry until it runs.
        while True:
            code, _ = run(agent, CHECKS["home_screen"], 30)
            if code == 0 or time.monotonic() > deadline:
                break
            time.sleep(10)
        time.sleep(20)
        for name, script in CHECKS.items():
            code, output = run(agent, script)
            results[name] = {"ok": code == 0, "output": output[-2000:]}
            print(("PASS " if code == 0 else "FAIL ") + name + ("" if code == 0 else ": " + output[-500:]), flush=True)
        code, journal = run(agent, "journalctl -b -p warning --no-pager | tail -n 300", 60)
        (args.out / "journal-warnings.txt").write_text(journal + "\n")
        qmp = Channel(folder / "qmp.sock", time.monotonic() + 30)
        qmp.receive(10)
        qmp.call("qmp_capabilities")
        qmp.call("screendump", {"filename": str(args.out / f"live-{args.firmware}.png"), "format": "png"})
    finally:
        vm.kill()
        vm.wait()
        for name in ("serial.log", "qemu.log"):
            if (folder / name).exists():
                (args.out / name).write_bytes((folder / name).read_bytes())
    (args.out / f"results-{args.firmware}.json").write_text(json.dumps(results, indent=2) + "\n")
    failed = [name for name, result in results.items() if not result["ok"]]
    if failed or not results:
        raise SystemExit("Failed checks: " + ", ".join(failed or ["no checks ran"]))
    print("All live checks passed.")


if __name__ == "__main__":
    sys.exit(main())
