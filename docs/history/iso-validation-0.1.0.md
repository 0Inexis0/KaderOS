# Saar-Fighters OS 0.1.0: ISO test report

Historical report from before the project was renamed to KaderOS. Built and
tested on 20 October 2026.

| Property | Result |
| --- | --- |
| File | `saar-fighters-os-0.1.0-2026.10.20-x86_64.iso` |
| Size | 3,177,283,584 bytes, about 3.0 GiB |
| SHA256 | `33ffe8d1dbdfc6177819db7c6118511308c3c714875823e8493066723981c3eb` |
| Base | Arch Linux, Archiso 91-1, SquashFS with Zstandard |
| Spotify | Flatpak `com.spotify.Client`, version `1.2.95.453.g0eeebbed` |

The downloaded file's checksum matched the build VM result, and exactly this file
was used in both final installation tests. Full
[Arch package versions](iso-arch-packages-0.1.0.txt) and
[Flatpak versions](iso-flatpak-packages-0.1.0.txt) are recorded.

## Installation with BIOS and UEFI

Two KVM VMs, each with 4 GiB RAM, 4 vCPUs and two independent 40 GiB drives. The
network was disconnected during installation and the following start.

- The live ISO starts with the German club desktop and its own installer.
- No preselected target drive; selection by device name, size and serial number.
- Password entered twice, erase confirmation and a second question with the drive
  details; *Cancel* is preselected.
- Installation on `SAAR_INSTALL_TARGET` through the real interface succeeded to
  100 percent in both VMs.
- The second drive `SAAR_KEEP_UNCHANGED` was compared with its reference while the
  VMs were off: `qemu-img compare` reports a full match for both.
- Then the ISO was removed and the system started from the installed drive.

![Installer without a preselected drive](../installer.png)

![Completed installation](../install-complete.png)

## Checking the installed system

`scripts/check-installed.py` passed all 16 checks in both VMs: ext4 root file
system and no live environment; automatic login, SDDM, NetworkManager and the club
desktop active; German locale; Spotify and its runtime installed and executable;
club account without sudo rights; maintenance password set and real sudo
authentication with it; live marker, passwordless installer permission and
helper entry removed; normal initramfs, EFI boot file and active swap file.

The firmware mode was confirmed through `/sys/firmware/efi`: one start under BIOS,
one under UEFI. `systemctl --failed` reported no failed system services. Spotify
was started from the tile in both installed systems.

![Club desktop after starting from the installed drive](../installed-desktop.png)

![Spotify starts from the installed system](../installed-spotify.png)

## Automated checks and limits

43 Python/Qt tests passed; shell syntax and `git diff --check` clean. Installer
checks cover drives in use, the live USB, swap/LVM, changed drive identity,
required confirmations, error handling, small screens and releasing the drive
lock before udev device detection.

Not tested: a physical USB start and the club laptop's own hardware, Wi-Fi and
Bluetooth connections and music playback on the club speakers. Secure Boot, dual
boot and drive encryption are not included.
