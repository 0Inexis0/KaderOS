# Install from a USB stick

The ISO is meant for PCs and laptops with an **x86_64 processor**, at least
**4 GB RAM** and a **drive from 32 GB**. A USB stick from 8 GB is recommended.
UEFI and legacy BIOS are supported. Secure Boot must be off. The installation
replaces the selected drive completely; dual boot, encryption and keeping
existing user data are not included.

On an already installed Arch Linux you can use the
[one-line setup](../README.md#get-started) instead. It sets up the desktop
without formatting any drive.

## Prepare and try it out

1. Download the ISO and `SHA256SUMS` from the same
   [release](https://github.com/0Inexis0/KaderOS/releases/latest). On Linux,
   check it with `sha256sum -c SHA256SUMS`.
2. Write the ISO to the USB stick **as a disk image**. Simply copying the ISO
   file onto a normal stick is not enough. Writing the image erases the stick.
3. Start the club laptop from the USB stick through its boot menu.
4. The club desktop starts. Wi-Fi, Bluetooth and audio can be tried before
   anything is installed. Spotify still needs internet to sign in and stream.

## With Ventoy

With Ventoy, copy the ISO as a file onto the large USB partition. If booting
fails with `EFI stub: Failed to decompress kernel`, use the package
**`ventoy-compat-0.2.0.zip`** from
[release 0.2.0](https://github.com/0Inexis0/KaderOS/releases/tag/v0.2.0). It adds
a direct GRUB start and leaves the ISO unchanged. Follow the included
instructions and merge an existing `ventoy.json` instead of overwriting it. The
alternative start was tested with Ventoy 1.1.17 under virtual UEFI; its effect on
the laptop that showed the error is not confirmed yet.

## Install

1. Back up personal data on the target drive and connect the charger.
2. Click **Install on this computer** at the top.
3. Select the target drive by size, device name and, if shown, serial number.
   The USB stick you started from and drives in use cannot be selected. Search
   for drives again if needed.
4. Enter your own password for the **`wartung`** account twice. It is needed for
   updates and administration. There is no shared default password.
5. Confirm the erase and check the second question with the drive details. Only
   **Erase drive and install** starts the installation.
6. After the success message, restart and remove the USB stick.

The installation itself needs no internet. It copies the unchanged system files
from the ISO image, including Spotify and its runtime. Accounts, passwords,
Wi-Fi connections or Spotify sign-ins used while trying the live system are
**not** taken over. Sign in to Wi-Fi and Spotify again after installing.

## What is set up on the drive

- GPT partition table with BIOS boot area, 512 MiB EFI partition and ext4 system partition.
- GRUB for BIOS and UEFI; UEFI uses the portable default boot path.
- 2 GiB swap file; no hibernation.
- User `saar` with automatic login and without admin rights.
- Separate maintenance account with the password you chose.
- Language, keyboard and time zone (currently German and Europe/Berlin).
- The live installer permission is removed; updates ask for the maintenance password.

Normal shutdown and suspend are blocked during the installation and the window
cannot be closed. On an error no success is shown; start from the USB stick
again. An installation that has started may already have erased the target
drive. Technical diagnostics are in `/run/saar-install.log` in the live system
and contain no passwords.

The Wi-Fi and Bluetooth chip, graphics and power saving of the actual laptop
still need to be checked on that device.
