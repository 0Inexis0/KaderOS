#!/usr/bin/env bash
# Deploy the shell to an already installed Arch test VM.
set -euo pipefail
[[ $EUID == 0 ]] || { echo "Run as root inside the VM."; exit 1; }
if [[ ${1:-} == --image && -e /etc/saar-live && -e /etc/mkinitcpio.conf.d/archiso.conf ]]; then
    : # Clean image root prepared by iso/configure-live.sh.
elif [[ ${1:-} == --existing-arch && -f /etc/arch-release && ! -e /etc/saar-live ]]; then
    : # Explicitly confirmed setup on an existing Arch installation.
else
    systemd-detect-virt --vm --quiet || { echo "Use the live ISO installer on physical machines."; exit 1; }
fi
[[ -f /var/lib/saar-base-ready ]] || { echo "Base provisioning is incomplete."; exit 1; }
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $root == /opt/saar-fighters ]] || { echo "Deploy project to /opt/saar-fighters first."; exit 1; }
# Existing installations also need the device worker and German translations.
for package in python-dbus-next qt6-translations upower libpulse git; do
    pacman -Q "$package" >/dev/null 2>&1 || pacman -S --needed --noconfirm "$package"
done
# The system language follows the club profile; without one it stays German.
language=$(/usr/bin/python -I -c 'import sys; sys.path.append("/opt/saar-fighters/app"); import i18n; print(i18n.language())' 2>/dev/null || echo de)
if [[ $language == en ]]; then system_locale=en_GB.UTF-8; else language=de system_locale=de_DE.UTF-8; fi
if ! locale -a | grep -qi "^${system_locale%.UTF-8}.utf8$"; then
    grep -qxF "$system_locale UTF-8" /etc/locale.gen || printf '\n%s UTF-8\n' "$system_locale" >> /etc/locale.gen
    locale-gen
fi
printf 'LANG=%s\n' "$system_locale" > /etc/locale.conf
# A club laptop must boot offline too. Keep time synchronization in the
# background, without making the desktop wait for an NTP server.
if [[ ${1:-} != --existing-arch ]]; then
    systemctl disable systemd-time-wait-sync.service
    systemctl reset-failed systemd-time-wait-sync.service || true
    mkdir -p /etc/cloud
    touch /etc/cloud/cloud-init.disabled
fi
install -Dm755 "$root/system/saar-update" /usr/local/libexec/saar-update
install -Dm755 "$root/system/update_custom.py" /usr/local/libexec/saar-update-custom.py
install -Dm644 "$root/system/de.saarfighters.update.policy" /usr/share/polkit-1/actions/de.saarfighters.update.policy
install -Dm644 "$root/system/de.saarfighters.Home.desktop" /usr/share/applications/de.saarfighters.Home.desktop
cat > /usr/local/bin/saar-home <<'EOF'
#!/usr/bin/env bash
exec /usr/bin/python /opt/saar-fighters/app/main.py "$@"
EOF
chmod 755 /usr/local/bin/saar-home
install -d /usr/share/plasma/plasmoids/de.saarfighters.home
cp -a "$root/system/plasmoid/." /usr/share/plasma/plasmoids/de.saarfighters.home/
install -d /usr/share/plasma/desktoptheme/saar-olive
cp -a "$root/system/desktoptheme/saar-olive/." /usr/share/plasma/desktoptheme/saar-olive/
mkdir -p /etc/sddm.conf.d
cat > /etc/sddm.conf.d/saar.conf <<'EOF'
[Autologin]
User=saar
Session=plasma.desktop
[General]
DisplayServer=x11
EOF
club=/home/saar
install -d -o saar -g saar "$club/.config/autostart" \
    "$club/.config/systemd/user/plasma-workspace.target.wants" \
    "$club/.local/share" "$club/Musik" "$club/Dokumente"
sed -e "s/LANGUAGE=de$/LANGUAGE=$language/" -e "s/=de_DE.UTF-8$/=$system_locale/" \
    "$root/system/saar-home.service" > "$club/.config/systemd/user/saar-home.service"
chmod 644 "$club/.config/systemd/user/saar-home.service"
ln -sf ../saar-home.service "$club/.config/systemd/user/plasma-workspace.target.wants/saar-home.service"
cat > "$club/.config/autostart/saar-layout.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=KaderOS setup
Name[de]=KaderOS Einrichtung
Exec=/bin/bash /opt/saar-fighters/system/first-login.sh
OnlyShowIn=KDE;
EOF
if [[ ! -f "$club/.local/state/saar-profile-v1" ]]; then
cat > "$club/.config/kdeglobals" <<'EOF'
[General]
font=Noto Sans,11,-1,5,50,0,0,0,0,0
[KDE]
SingleClick=false
[Icons]
Theme=breeze-dark
EOF
cat > "$club/.config/kxkbrc" <<'EOF'
[Layout]
Use=true
LayoutList=de
EOF
cat > "$club/.config/kscreenlockerrc" <<'EOF'
[Daemon]
Autolock=false
LockOnResume=false
EOF
cat > "$club/.config/kwalletrc" <<'EOF'
[Wallet]
Enabled=true
EOF
cat > "$club/.config/baloofilerc" <<'EOF'
[Basic Settings]
Indexing-Enabled=false
EOF
cat > "$club/.config/powerdevilrc" <<'EOF'
[AC][SuspendAndShutdown]
AutoSuspendAction=0
[AC][Display]
DimDisplayWhenIdle=false
TurnOffDisplayWhenIdle=false
EOF
mkdir -p "$club/.local/state"
touch "$club/.local/state/saar-profile-v1"
fi
cat > "$club/.config/plasma-localerc" <<EOF
[Formats]
LANG=$system_locale
[Translations]
LANGUAGE=$language
EOF
chown -R saar:saar "$club/.config" "$club/.local" "$club/Musik" "$club/Dokumente"
# Authentication is explicit, including on distributions with different defaults.
cat > /etc/polkit-1/rules.d/40-saar-admin.rules <<'EOF'
polkit.addAdminRule(function(action, subject) {
    return ["unix-user:wartung"];
});
EOF
if [[ ${1:-} != --image ]]; then
    flatpak remote-add --system --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo
fi
echo "KaderOS desktop installed."
/usr/bin/python -I "$root/system/maintenance.py" install
