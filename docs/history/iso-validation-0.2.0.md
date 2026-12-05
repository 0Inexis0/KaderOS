# Saar-Fighters OS 0.2.0: test report of 23 October 2026

Historical report from before the project was renamed to KaderOS.

## Artifact

- File: `saar-fighters-os-0.2.0-2026.10.23-x86_64.iso`
- Size: 3,202,646,016 bytes (2.98 GiB).
- SHA256: `87e5d78d83881b3e15abd5663bbbc9e1c645419ee77f1fff72d339403584b911`
- Built with Archiso 91-1 in `saar-iso-builder` without changing host drives.
- Contains the olive/camouflage desktop, Fluent icons, the bottom taskbar with one
  home entry, the public updater and Spotify with its offline runtime.
- Spotify `1.2.95.453.g0eeebbed`, Freedesktop runtime `25.08.19`.
- Checksum identical after transfer from the build VM to the host.

## One-line setup on installed Arch

The published one-line setup was actually downloaded and run in
`saar-arch-setup-test`, a separate copy of an installed Arch base with existing
desktop packages. Only in this copy, the old club installation and its users were
removed first and a foreign test user with a control file was created.

- `EINRICHTEN` was confirmed and a test-only maintenance password was set through
  the interactive prompt.
- Package update, user creation, desktop configuration and Spotify succeeded; the
  process ended with status 0.
- After a restart: automatic login and the current club desktop.
- The control file of the existing user stayed unchanged.
- Real sudo authentication as `wartung` succeeded.
- Public update check with `--check` succeeded without GitHub access.
- A configuration backup was created in `/var/lib/saar-setup-backups/`.

## ISO installation

New VMs `saar-020-uefi` and `saar-020-bios`, each with an empty 40 GiB target
drive and a second drive with a control pattern. The network was disconnected
during installation and first start. Earlier test VMs were not overwritten.

The real Qt installer was automated through its controls: no preselected drive,
explicit selection of `SAAR_INSTALL_TARGET`, password entered twice, erase
checkbox and a separate destructive confirmation. Copying, partitioning and
boot loader setup were done by the unchanged privileged installer. Then the ISO
was ejected and the installed system started.

The final check used `scripts/check-installed.py`: file system, firmware, removed
live permissions, autologin, German language, Spotify, public updater, Git, icons,
user rights and a real maintenance password.

## Results

- BIOS: started from the installed drive without ISO, **20/20 checks passed**.
- UEFI: started from the installed drive without ISO, **20/20 checks passed**.
- Both control drives: `qemu-img compare` reports "Images are identical".
- UEFI installer: final state `done=true`, progress 100 percent.
- 53 Python/Qt tests passed; shell syntax and `git diff --check` clean.

![Installed desktop of ISO 0.2.0](../desktop.png)

## Limits

These tests do not replace starting from a physical USB stick or testing Wi-Fi,
Bluetooth, graphics and audio on the club laptop. Secure Boot must be off. The
installer only erases the explicitly confirmed target drive; dual boot and
encryption are not included. The Arch one-line setup formats no drives but
deliberately changes the login manager, system language and network management.
