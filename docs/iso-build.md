# Build and test the ISO

The build uses the official [Archiso profile](https://gitlab.archlinux.org/archlinux/archiso)
as the base for BIOS and UEFI boot. Packages are installed fresh. The disk and
user profiles of a development VM are **not** the source of the ISO file system.

Last fully validated build: [0.2.0](history/iso-validation-0.2.0.md), still
under the old name. ISOs built by the release pipeline are not yet validated
the same way.

## Release pipeline

Publishing a release on GitHub builds the ISO automatically
(`.github/workflows/release.yml`). A GitHub runner starts a fresh, privileged
`archlinux` container, installs `archiso`, `flatpak` and `python` and runs
`iso/build.sh` with `KADEROS_CI=1` and the release version. GitHub accepts files
up to 2 GiB, so `scripts/package-release.py` splits the ISO into parts and writes
`download-iso.sh` and `download-iso.ps1`, which join the parts and check the
checksum. The parts, checksums, package lists and helpers are attached to the
release about an hour after publishing. `download-iso.sh` is uploaded last; a
release that has it has a complete ISO.

Before anything is attached, `scripts/smoke-test-iso.py` boots the ISO with
UEFI and with BIOS in QEMU on the runner and checks the live system through the
guest agent: login manager, club session and home screen, neutral English
profile, `kaderos` command, update guard, Tailscale off, Spotify, Brave and
RustDesk, installer and no failed units. A failed check stops the release
upload. Results, warnings from the journal and a screenshot of each boot are
kept as the `kaderos-iso-check` artifact.

*Actions → Release → Run workflow* makes a test ISO with version
`0.0.0-test`. It is kept as a workflow artifact for three days and never
touches a release.

New installations from the ISO start with a neutral club profile
(`/etc/saar-fighters/club.json` with `onboarding_pending`), in English.

## Build in a separate Arch VM

Root rights are only needed inside the build VM. Internet access is needed for
Arch packages, Spotify and its Flatpak runtime. Recommended: 8 GB RAM, 4 to 6
CPUs and at least 30 GB free space.

```bash
pacman -Syu --needed archiso flatpak python
KADEROS_VERSION=0.4.0 bash iso/build.sh /root/kaderos-build
```

The target folder must be new; existing build folders are never overwritten.
The result is in `/root/kaderos-build/out/`:

- the `*.iso` file
- `SHA256SUMS`
- `arch-packages.txt` and `flatpak-packages.txt`

Arch and Flathub are the package sources. New builds can contain other package
versions; the package lists document each build. The built-in accounts are
locked. The maintenance password is chosen during installation. Spotify is
installed into a fresh Flatpak store; no personal account data is included. The
file modes of this store are passed to Archiso's `file_permissions` so runtime
programs stay executable.

`iso/configure-live.sh` runs as a pacman hook inside the freshly built file
system. `system/install.sh --image` sets up the shared desktop. The hook is then
removed from the finished image. The installer only reads the unchangeable
SquashFS from the ISO, checks its SHA512 and creates a new system on the
explicitly confirmed drive.

## Separate test VMs

On the development computer with libvirt, KVM and OVMF:

```bash
python scripts/create-iso-test-vm.py /absolute/path/to.iso --firmware uefi
virsh -c qemu:///session start saar-iso-test-uefi
# Test BIOS separately as well:
python scripts/create-iso-test-vm.py /absolute/path/to.iso --firmware bios
virsh -c qemu:///session start saar-iso-test-bios
```

Each VM gets an empty target drive (`SAAR_INSTALL_TARGET`) and a second drive
(`SAAR_KEEP_UNCHANGED`) with a check pattern. Only the first drive may be erased
in the installation test. The VM creator refuses existing VM names and disk
files.

After installing, eject the virtual ISO and start **from the installed drive**.
Check autologin, desktop, language, packages, removed live permissions and the
unchanged second drive.

The guest agent and scripts support named test VMs:

```bash
SAAR_VM=saar-iso-test-uefi python scripts/guest.py 'lsblk -f'
```

VM passwords, build folders and ISO files stay outside Git. Use a new name for a
new version, for example `--name kaderos-030-uefi`.
