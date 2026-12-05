<div align="center">

# KaderOS

**A simple Linux desktop for clubs, built on Arch Linux.**

[![Release](https://img.shields.io/github/v/release/0Inexis0/KaderOS?style=flat-square&color=a5a77a)](https://github.com/0Inexis0/KaderOS/releases/latest)
![Arch Linux](https://img.shields.io/badge/Arch_Linux-x86__64-35372c?style=flat-square&logo=archlinux&logoColor=c3b48b)
![Languages](https://img.shields.io/badge/Languages-English_%7C_Deutsch-35372c?style=flat-square)

[**Download**](https://github.com/0Inexis0/KaderOS/releases/latest) · [Installation](docs/installation.md) · [Handbook](docs/handbook.md)

</div>

![KaderOS home screen](docs/desktop.png)

KaderOS turns a laptop into a shared club computer that anyone can use without
technical knowledge: large buttons instead of a crowded desktop, music, web,
YouTube, files, Wi-Fi, Bluetooth, sound, display and updates in one place.
Every club sets it up with its own name, logo, colours, website and language.

## Get started

**New computer:** download the ISO from the
[latest release](https://github.com/0Inexis0/KaderOS/releases/latest), write it
to a USB stick, start the computer from it and press *Install on this computer*.
Spotify is included and the installation works offline.

**Arch Linux already installed:**

```bash
curl -fsSL https://github.com/0Inexis0/KaderOS/releases/latest/download/setup-arch.sh | sudo bash
```

The command asks before changing anything and never formats drives. You choose
your own maintenance password.

> **Requirements:** x86_64 · 4 GB RAM · 32 GB drive · USB stick from 8 GB ·
> Secure Boot off. The ISO installer erases the drive you select.

## Updates

*Settings → Updates → Start update* keeps everything current. Installed
computers only ever install **published releases**, never unreleased
development work. System packages and Flatpaks are updated on every run, even
when there is no new release. No GitHub account is needed.

## Your club

On the first start a short assistant asks for the club's language, name,
logo, colour and website; *Settings → Club* changes them later. Nothing
technical is needed, only the maintenance password chosen during installation.
The details are stored in `/etc/saar-fighters/club.json`. Installations made
before club profiles existed keep their original Saar-Fighters look
automatically.

## Remote maintenance

Updates enable SSH access on the local network (port 2222), only with the
operator's SSH key. If you run KaderOS for your own computers, replace the
public key first. *Settings → Remote support → Request help* adds help over the
internet with Tailscale (a link or QR code for the maintainer), and *Screen
help* opens RustDesk. [Setup, diagnostics and opt-out](docs/ssh-access.md).

A desktop that does not start after an update is rolled back automatically,
and the `kaderos` command (status, update, restore, repair, logs) works over
SSH even when the desktop is broken
([maintenance and recovery](docs/maintenance.md)).

---

[Installation](docs/installation.md) · [Building the ISO](docs/iso-build.md) ·
[Image credits](docs/assets.md) · [MIT License](LICENSE)

KaderOS started as the club desktop of Saar-Fighters AS e.V.
