#!/usr/bin/env python3
"""Install Brave through the existing Flatpak channel and set desktop defaults."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

try:  # Messages in the club's language; English if that is unavailable.
    sys.path.append(str(Path(__file__).resolve().parents[1] / "app"))
    sys.path.append("/opt/saar-fighters/app")
    from i18n import tr
except Exception:  # noqa: BLE001 - messages must never stop maintenance
    def tr(text, *values):
        return text.format(*values) if values else text

APP_ID = "com.brave.Browser"


def desktop_home():
    import pwd
    return pwd.getpwnam("saar").pw_dir


def configure(run=subprocess.run, which=shutil.which):
    native = next((name for name in ("brave", "brave-browser", "brave-browser-stable") if which(name)), None)
    desktop = "brave-browser.desktop" if native else APP_ID + ".desktop"
    if not native:
        if not which("flatpak"):
            raise RuntimeError(tr("Flatpak is missing. Please update the system packages first."))
        installed = run(["flatpak", "info", "--system", APP_ID], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if installed.returncode:
            run(["flatpak", "remote-add", "--system", "--if-not-exists", "flathub",
                 "https://flathub.org/repo/flathub.flatpakrepo"], check=True)
            run(["flatpak", "install", "--system", "--noninteractive", "flathub", APP_ID], check=True)
        run(["flatpak", "info", "--system", APP_ID], stdout=subprocess.DEVNULL, check=True)
    # Keep existing Firefox profiles and running sessions intact. No profile migration.
    home = desktop_home()
    run(["runuser", "-u", "saar", "--", "env", "HOME=" + home,
         "XDG_CONFIG_HOME=" + home + "/.config", "xdg-mime", "default", desktop,
         "text/html", "x-scheme-handler/http", "x-scheme-handler/https"], check=True)
    print(tr("Brave is installed and set as the default browser."), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] or os.geteuid() != 0:
        raise SystemExit(tr("Only start through the system update."))
    if not Path("/etc/saar-live").exists():
        configure()
