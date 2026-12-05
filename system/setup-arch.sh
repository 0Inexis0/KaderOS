#!/usr/bin/env bash
# Public entry point for an ALREADY INSTALLED Arch Linux. Never partitions disks.
set -euo pipefail
export PATH=/usr/bin:/bin
[[ $EUID == 0 ]] || { echo 'Please run with sudo.'; exit 1; }
[[ $# == 0 ]] || { echo 'No arguments allowed.'; exit 1; }
[[ -f /etc/arch-release && $(uname -m) == x86_64 ]] || { echo 'Needs an installed Arch Linux (x86_64).'; exit 1; }
[[ ! -d /run/archiso && ! -e /etc/saar-live ]] || { echo 'For a new installation, please use the KaderOS ISO.'; exit 1; }
[[ -e /dev/tty ]] || { echo 'Please run this in an interactive terminal.'; exit 1; }
exec 9>/run/saar-setup.lock
flock -n 9 || { echo 'A setup is already running.'; exit 1; }
for account in saar wartung; do
    if id "$account" &>/dev/null && [[ ! -f /var/lib/saar-existing-arch ]]; then
        echo "Account $account already exists. Stopping to protect existing accounts."
        exit 1
    fi
done
if [[ -e /opt/saar-fighters && ! -f /var/lib/saar-existing-arch ]]; then
    echo 'KaderOS is already installed: please use the update button.'
    exit 1
fi
cat <<'INFO'
Set up KaderOS on this Arch Linux

- Arch and its packages are updated; KDE Plasma, Brave and Spotify are installed.
- Club user saar with automatic login, and the administrator wartung.
- SDDM becomes the login manager from the next start.
- German keyboard and the Europe/Berlin time zone.
- NetworkManager manages the network after the restart.
- Existing users and personal files are kept.
- NO drives are formatted. The computer does not restart by itself.

INFO
read -r -p 'Type SETUP to continue: ' consent </dev/tty
[[ $consent == SETUP ]] || { echo 'Cancelled, nothing was changed.'; exit 1; }
read -r -p 'Desktop language, en (English) or de (Deutsch) [en]: ' language </dev/tty
[[ $language == de ]] || language=en
# No credential helpers, private keys or GitHub account are needed on this PC.
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0
pacman -Syu --needed --noconfirm git
stage=$(mktemp -d /var/tmp/saar-setup.XXXXXX)
trap 'rm -rf -- "$stage"' EXIT
# Install the newest published release, never the development branch.
release_url=$(curl -fsSL -o /dev/null -w '%{url_effective}' https://github.com/0Inexis0/KaderOS/releases/latest)
tag=${release_url##*/}
[[ $tag =~ ^v[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}$ ]] || { echo 'No valid KaderOS version found.'; exit 1; }
echo "Installing KaderOS $tag …"
git -c core.hooksPath=/dev/null -c advice.detachedHead=false clone --depth=1 --single-branch --branch "$tag" \
    https://github.com/0Inexis0/KaderOS.git "$stage/source"
source_dir=$stage/source
revision=$(git -C "$source_dir" rev-parse HEAD)
packages=(plasma-desktop kscreen powerdevil power-profiles-daemon systemsettings plasma-nm plasma-pa bluedevil breeze-gtk sddm xorg-server
    mesa pyside6 python-dbus-next qt6-svg qt6-tools qt6-translations upower libpulse
    networkmanager bluez bluez-utils pipewire pipewire-pulse wireplumber rtkit kwallet
    dolphin konsole flatpak vlc vlc-plugins-all noto-fonts tailscale qrencode
    noto-fonts-emoji ttf-dejavu polkit-kde-agent sudo xdg-utils)
pacman -S --needed --noconfirm "${packages[@]}"
backup=/var/lib/saar-setup-backups/$(date +%Y%m%d-%H%M%S)
mkdir -p "$backup"
chmod 700 "$backup"
for path in /etc/locale.conf /etc/vconsole.conf /etc/localtime /etc/sddm.conf.d \
    /usr/share/wayland-sessions/plasma.desktop /usr/lib/firefox/distribution/policies.json \
    /etc/polkit-1/rules.d/40-saar-admin.rules; do
    if [[ -e $path || -L $path ]]; then cp -a --parents "$path" "$backup/"; fi
done
readlink /etc/systemd/system/display-manager.service > "$backup/previous-display-manager" || true
for service in NetworkManager systemd-networkd systemd-networkd-wait-online; do
    systemctl is-enabled "$service" > "$backup/$service.enabled" || true
done
id saar &>/dev/null || useradd -m -G audio,video -s /bin/bash -c Club saar
id wartung &>/dev/null || useradd -m -G wheel -s /bin/bash -c Wartung wartung
# Marker permits a failed setup to be retried without treating its own users as strangers.
touch /var/lib/saar-existing-arch
usermod -L saar
echo 'Choose a password for the administrator wartung:'
passwd wartung </dev/tty >/dev/tty 2>&1
install -d /etc/sudoers.d
printf 'wartung ALL=(ALL:ALL) ALL\n' > /etc/sudoers.d/40-saar-wartung
chmod 440 /etc/sudoers.d/40-saar-wartung
visudo -cf /etc/sudoers.d/40-saar-wartung
mkdir -p /opt/saar-fighters
for folder in app system installer; do
    rm -rf -- "/opt/saar-fighters/$folder"
    cp -a "$source_dir/$folder" /opt/saar-fighters/
done
cp "$source_dir/LICENSE" /opt/saar-fighters/
chmod -R go-w /opt/saar-fighters
printf '%s\n' "$revision" > /opt/saar-fighters/.revision
touch /var/lib/saar-base-ready
# A new club starts neutral; the club's own name, logo and colours are set in the desktop.
install -d -m 755 /etc/saar-fighters
if [[ ! -e /etc/saar-fighters/club.json ]]; then
    printf '{"version": 1, "language": "%s", "features": ["slideshow"], "onboarding_pending": true}\n' \
        "$language" > /etc/saar-fighters/club.json
    chmod 644 /etc/saar-fighters/club.json
fi
bash /opt/saar-fighters/system/install.sh --existing-arch
printf 'KEYMAP=de-latin1\n' > /etc/vconsole.conf
ln -sfn /usr/share/zoneinfo/Europe/Berlin /etc/localtime
flatpak install --system --noninteractive flathub com.spotify.Client com.brave.Browser com.rustdesk.RustDesk
# Only change next-boot activation. Do not terminate the current desktop/network.
old_display=$(readlink -f /etc/systemd/system/display-manager.service || true)
if [[ -n $old_display && ${old_display##*/} != sddm.service ]]; then
    systemctl disable "${old_display##*/}"
fi
systemctl enable sddm NetworkManager bluetooth
systemctl disable systemd-networkd systemd-networkd-wait-online || true
systemctl set-default graphical.target
cat <<INFO

KaderOS is set up. Please restart the computer now.
Login: saar automatically; maintenance: wartung with the password you chose.
Previous system configuration backed up in: $backup
Later updates come through the desktop, without a GitHub account.
INFO
