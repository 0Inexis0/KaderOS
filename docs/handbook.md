# KaderOS handbook

KaderOS is a simple club desktop on Arch Linux: large buttons instead of a
crowded desktop, in a matte design without outlines or glow effects. Normal
club use needs no terminal. A responsible person maintains the Arch base.

![KaderOS home screen in the test VM](desktop.png)

## Install on a club laptop

The ISO first starts as a live system to try things out. **Install on this
computer** opens the KaderOS installer. Spotify and the club desktop are
included, so the installation works without internet. The selected target
drive is erased completely.

You need an x86_64 computer with at least 4 GB RAM, a drive from 32 GB and a
USB stick from 8 GB. Turn Secure Boot off. See [installation](installation.md),
[building the ISO](iso-build.md) and the [0.2.0 test report](history/iso-validation-0.2.0.md).
ISO files are published as release assets, never committed to Git.

## Set up an existing Arch Linux

In a terminal on the intended club computer:

```bash
curl -fsSL https://github.com/0Inexis0/KaderOS/releases/latest/download/setup-arch.sh | sudo bash
```

Needs an installed Arch Linux x86_64, internet, `curl` and sudo rights. The
command asks you to type `SETUP` before it changes anything, installs the
packages including Spotify and lets you set your own maintenance password. It
never formats drives. SDDM, automatic login as `saar`, the system language and
NetworkManager are set up for the next start. Existing users and personal files
are kept. On a normal work computer, consider these changes to login and
networking carefully. Configuration backups are stored in
`/var/lib/saar-setup-backups/`. Existing foreign accounts named `saar` or
`wartung` are never taken over. Restart yourself after a successful setup.

For an empty computer, write the ISO to a USB stick and use the graphical
installer instead: [installation](installation.md).

## Using KaderOS

- **Apps** switches to a page inside the dashboard, below the status bar that
  always stays visible. It shows the configured shortcuts: Spotify, Internet,
  YouTube, Files and the club website (if the club has one). Six tiles fit on a
  page; with more shortcuts, previous and next buttons appear. Search covers all
  pages. *Back to home* or Escape returns to the start tiles.
- **Game modes** (Saar-Fighters profile only) starts Rocket Launch, the bundled
  offline airsoft game console, in the browser. A local Python server starts on
  demand on `127.0.0.1:18741` without terminal, admin rights, Node.js or
  internet. A busy foreign port is reported as an error and no other process is
  stopped. A second game window stays locked while the first is open. A running
  round keeps the slideshow away through a local heartbeat; after a lost
  heartbeat this protection expires after 90 seconds. *Game master* opens the
  settings after a game code is entered; this is an operating safeguard, not a
  separate admin login. Defaults: start code `8421`, defuse code `0000`, 20 s
  countdown and 50 s flight time. Own settings in
  `~/.config/saar-fighters/rocket-launch.json` survive updates.
- After five minutes without input on Plasma Wayland, a full-screen **slideshow**
  starts. Local pictures change every twelve seconds in random order without
  direct repeats. Moving the mouse, a key press or a click returns to the
  previous application; music keeps playing. Open settings and confirmation
  dialogs are not covered. The slideshow is not a lock screen. Detection uses
  Wayland's `ext-idle-notify`. In preview mode and on X11 it does not start
  automatically.
- The **music player** next to the settings shows track, artist, player and
  playback state. Cover art or the video thumbnail fills the tile; track and
  controls sit on a dark gradient. Clicking the picture or the expand button
  opens the full-screen player; *Collapse* or Escape returns without stopping
  playback. The large player shows cover, timeline, volume, shuffle, repeat and
  lyrics. Running playback has priority, Spotify wins a tie. Spotify and
  browsers with MPRIS support are detected. Seeking needs a reported track
  length and a valid track id; a track change discards an unsent seek. Lyrics
  come from the player metadata or from [LRCLIB](https://lrclib.net/docs), which
  receives title, artist, album and duration. Timestamps highlight the current
  line and a click jumps there if the player supports seeking. Manual scrolling
  pauses following for eight seconds; *Current line* resumes it at once.
- **Mute** mutes the current audio output; *Unmute* restores it. The state
  refreshes every three seconds.
- Spotify uses the system-wide Flatpak, otherwise Spotify in the browser.
  Internet, YouTube, the club website and Rocket Launch use Brave
  ([browser notes](browser.md)). Files opens Dolphin, for example for music and
  USB sticks. Brave, Spotify and Dolphin start maximized while the taskbar stays
  visible; dialogs keep their normal size.
- **Settings** groups Wi-Fi, Bluetooth, sound, display, power, system
  information, updates, remote support, recovery and system logs in one window
  with a sidebar. Leaving a page is blocked while device changes or maintenance
  actions run. Tick one or more audio outputs and press *Apply* to play on all
  of them at once; volume and mute control the active selection together. The
  shared output lasts for the current audio session. Bluetooth can be delayed.
  Display brightness is set from 0 to 100 percent per supported screen through
  KDE PowerDevil without admin rights.
- The **status bar** shows network, connected Bluetooth devices, charger and
  battery with percentage and charging state. Missing hardware and unknown
  values are shown explicitly. Details appear on hover.
- **Updates** show visible progress, ask for admin approval and report success
  or failure honestly. They update the whole Arch system, system-wide Flatpaks
  and the desktop from the newest KaderOS release. Desktop changes become active
  after a restart.
- **Restart** and **Shut down** ask for confirmation; *Cancel* is preselected.
- **Home** in the bottom panel brings the club desktop back to the front.
  Running apps stay reachable through the panel.

The club account `saar` logs in automatically and has no sudo rights. The
separate account `wartung` is used for administration. The ISO installation asks
for its own maintenance password.

## Club profiles and languages

`app/club_profile.py` reads `/etc/saar-fighters/club.json` (name, header text,
logo file in the same folder, website, language, features). Installations
without this file are treated as the original Saar-Fighters installation: German,
Saar-Fighters logo and website, Rocket Launch and the airsoft slideshow. A
damaged profile never stops the desktop from starting.

New installations (ISO and the Arch setup) write a neutral profile with
`onboarding_pending`. The home screen then opens the setup assistant
(`app/onboarding.py`): language, name, logo, colour and website. It writes a
draft to `~/.local/state/kaderos/club-draft/`; `saar-maintenance apply-club`
(maintenance password) checks it without following links (logo type and size,
profile rules) and installs `club.json` and the logo, sets the system language
and restarts the home screen. *Settings → Club* opens the assistant again. On the
Saar-Fighters laptop it offers to set the computer up for another club.

Colour designs (`app/theme.py`) turn the olive hues of the original palette
towards the club colour and keep every lightness; olive is the unchanged
original. New clubs get a calm backdrop instead of the camouflage.

Interface texts are written in English in the code and wrapped in `tr()`.
`app/locales/de.json` holds the German translations. `tests/test_i18n.py`
checks that every text has a German translation with matching placeholders.

## Architecture

The interface is a native Qt/PySide6 application. KDE Plasma handles windows,
audio, network and devices. A pinned taskbar entry opens the home screen; a user
service starts it at login and restarts it after a crash. A local socket
prevents duplicate instances.

All system actions use fixed programs and argument lists. Only the update helper
and, in the live system, the fixed installer helper run with admin rights; the
interface itself stays unprivileged. A separate Python process talks to
NetworkManager, BlueZ and UPower over D-Bus; audio runs through
PipeWire/PulseAudio. Wi-Fi passwords travel through process input and D-Bus,
never as command line arguments or log entries. Pairing codes must be confirmed
explicitly. During an update a systemd inhibitor blocks normal shutdown and
suspend.

The game files live in `app/rocket-launch/`; `app/rocket.py` serves them and the
validated configuration on loopback only.

## Run it locally

Needs Python, PySide6, QtSvg and dbus-next (on Arch:
`pyside6 qt6-svg python-dbus-next`). Preview mode changes no system settings and
opens no apps.

```bash
python app/main.py --preview
QT_QPA_PLATFORM=offscreen python app/main.py --screenshot build/home.png --size 1280x800
python -m unittest discover -s tests -v
```

Set `KADEROS_PROFILE_DIR` to a folder with a `club.json` to preview another club.

## Create a test VM

Host: KVM/QEMU, libvirt in user mode, GNOME Boxes, `genisoimage`, Python/PyYAML
and OpenSSL. Provide an official Arch cloud QCOW2 image and its independently
verified SHA256 checksum.

```bash
python scripts/create-vm.py --base /path/Arch-Linux-cloudimg.qcow2 --sha256 CHECKSUM
virsh -c qemu:///session define build/vm/domain.xml
virsh -c qemu:///session start saar-fighters-os
```

The VM has 4 vCPUs, 4 GiB RAM, a 40 GiB sparse disk and VirtIO graphics. Existing
VMs are never changed or overwritten. Cloud-init installs the base. Copy the host
time through the guest agent if needed:

```bash
virsh -c qemu:///session qemu-agent-command saar-fighters-os '{"execute":"guest-set-time"}'
python scripts/guest.py 'tail -n 10 /var/log/saar-bootstrap.log'
```

After `SAAR_BASE_READY`:

```bash
python scripts/deploy-vm.py
python scripts/guest.py 'flatpak install --system --noninteractive flathub com.spotify.Client'
python scripts/guest.py 'systemctl reboot'
```

## Roll out changes to the VM

```bash
python scripts/deploy-vm.py
python scripts/guest.py 'runuser -u saar -- env XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus systemctl --user daemon-reload; runuser -u saar -- env XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus systemctl --user restart saar-home'
```

The Plasma layout is created once at first login. To apply it again, remove
`/home/saar/.local/state/saar-layout-v1` and log in again.

`system/install.sh` only sets up the desktop in the VM or the ISO build. The
separate live installer in `installer/` partitions the explicitly selected drive
and sets up a bootable system.

## Releases and updates

There is one repository: [`0Inexis0/KaderOS`](https://github.com/0Inexis0/KaderOS).

- Development happens on `main`. Installed computers only install the newest
  **published release** (from v0.3.0). Releases older than v0.3.0 are ignored so
  no computer is downgraded.
- To release, publish a GitHub release with a tag `vX.Y.Z`. The *Release*
  workflow adds the install instructions and `setup-arch.sh` to it. Check the
  *Check launcher* workflow first.
- Without a new release, the update button still updates system packages and
  Flatpaks.
- The download is checked for complete files and valid syntax; the general
  setup script is not run again. The previous desktop stays in
  `/var/lib/saar-fighters-update/previous`. A failed file exchange is rolled
  back; package updates are not. A power loss during the exchange leaves
  `recovery.json` in the same folder for an administrator to check.
- **Never remove a file that a released updater requires.** Each release's
  updater checks its own `REQUIRED` list against newer releases.
  `tests/released-update-files.txt` records these files and
  `tests/test_update_compat.py` fails if one goes missing.
- Internal names (`/opt/saar-fighters`, `/etc/saar-fighters`, the `saar` and
  `wartung` accounts, `de.saarfighters.*` services) keep their historical names
  so that installed systems keep updating in place.
- The repository used to be called `saar-fighters`. GitHub redirects the old
  address, which older installations still use for their first update. Never
  create a new repository with that name.
- `python system/update_custom.py --check` downloads and validates the latest
  release without installing it.
- `scripts/package-release.py` splits a large ISO into GitHub-sized parts with
  download helpers.

## Maintenance and limits

- Arch is a rolling release. Check updates before club events and keep a current
  backup. The update button replaces neither backups nor reading Arch news for
  bigger changes.
- No forced update or restart while music is playing.
- The club account is a convenience, not a tamper-proof public kiosk. Normal
  computer use is possible through the started apps.
- Spotify must be signed in once with a suitable account. Credentials and tokens
  never belong in the repository.
- VM tests do not replace checking the real Wi-Fi and Bluetooth chips, speakers,
  battery life or performance of the club laptop.
- In the default club power profile, screen and session stay on when idle, also
  on battery. Dimming, screen off, locking and idle suspend are disabled until
  another power profile is chosen. Manual actions, closing the lid and critical
  battery protection are unchanged.
- The Wi-Fi dialog supports visible WPA2/WPA3 Personal and open/OWE networks.
  Hidden networks, 802.1X and special setups are configured by an administrator.

## Display, power, system information and notifications

- *Set up display* opens KDE display settings in a separate window for
  resolution, scaling, rotation, arrangement and mirroring.
- Power offers club mode, laptop mode and custom settings. Laptop mode dims
  after two minutes, turns the screen off after five and requests standby after
  15 minutes. The choice is stored in `~/.config/saar-fighters/energy.json`.
- System information shows the installed desktop revision, kernel, architecture,
  used memory, free space on the system drive and the last successful update.
- The bell in the header opens notifications with app names, times and read
  state: up to 100 update results, power profile results, status errors, low
  battery (15 percent or less without charger) and low disk space (less than
  2 GiB or five percent). History is stored in
  `~/.local/state/saar-fighters/notifications.json`. A read-only helper also
  collects desktop notifications of other apps through
  `org.freedesktop.Notifications`; Plasma keeps showing its own popups.
- Previews use sample data and change neither devices, profiles nor stored
  notifications.

## Audio and system logs

- Wi-Fi, Bluetooth, sound and automatic Bluetooth audio switching have on/off
  switches. Remote support keeps its confirmed switch with admin approval.
- Every detected speaker has its own 0 to 100 percent slider. When a new
  Bluetooth audio output appears, playback switches to it within a few seconds
  (stored in `~/.config/saar-fighters/audio.json`).
- System logs show up to 500 journal entries of the current boot (system
  warnings or user session) plus local events of the club programs, using only
  existing read permissions. *Save as text* exports exactly the shown entries.

## Sources

- [Arch cloud images](https://wiki.archlinux.org/title/Arch_Linux_on_a_VPS)
- [Cloud-init](https://wiki.archlinux.org/title/Cloud-init)
- [KDE Plasma scripting](https://develop.kde.org/docs/plasma/scripting/api/)
- [Spotify on Linux](https://www.spotify.com/download/linux/)

Earlier test reports from the Saar-Fighters OS era are in [history](history/).
