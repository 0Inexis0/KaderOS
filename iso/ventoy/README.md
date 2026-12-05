# KaderOS with Ventoy

If booting fails with `EFI stub: Failed to decompress kernel` although the ISO
checksum is correct:

1. Copy the `ventoy` folder from the compatibility package onto the large Ventoy partition.
2. Put the ISO in the root folder of the stick and set its exact file name in
   `ventoy.json` (the example uses `kaderos-0.4.0-x86_64.iso`).
3. Eject the stick safely, start the target computer and pick the ISO as usual.

**Existing configuration:** do not overwrite an existing `ventoy/ventoy.json`.
Add the `custom_boot` entry instead and copy `saar-fighters.vcfg` next to it.
For another ISO name or subfolder, adjust the `file` path in `ventoy.json`.
To undo, remove only this `custom_boot` entry.

Ventoy loads kernel and initramfs directly with GRUB. Archiso's existing loop
mount hook then opens the ISO on the USB partition found by its UUID. The ISO
itself stays unchanged. Secure Boot must be off.

Tested on 24 October 2026 with Ventoy 1.1.17, QEMU/OVMF UEFI, USB mass storage
and Saar-Fighters OS 0.2.0, before the rename to KaderOS: the normal ISO selection reaches the live desktop
through the direct start. The test partition was FAT32; the physical stick uses
exFAT, whose driver is included in the ISO initramfs. The original laptop error
was not reproduced in the test environment; the effect on that laptop is not
confirmed yet.

Based on Ventoy 1.1.17 `custom_boot` in
[ventoy_plugin.c](https://github.com/ventoy/Ventoy/blob/v1.1.17/GRUB2/MOD_SRC/grub-2.04/grub-core/ventoy/ventoy_plugin.c).
