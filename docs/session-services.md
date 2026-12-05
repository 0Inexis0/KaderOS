# Audio and wallet services

RTKit is part of the packages for updates, existing Arch installations and new
ISOs. PipeWire and pipewire-pulse can then request real-time priority for their
audio threads over D-Bus. RTKit is activated through D-Bus; a permanent
`systemctl enable` is not needed. Log in again or restart after installing so
the audio services request their priority again.

The earlier installer wrote `[Wallet] Enabled=false`. KDE, however, picks KWallet
as the secret portal. With the wallet disabled, its `ksecretd` exits with an
error instead of providing the requested service.

New installations enable KWallet. On existing installations
`configure_wallet.py` fixes the setting once in the `saar` account and backs up
the old configuration file. The marker is
`~/.local/state/saar-fighters/kwallet-enabled-v1`. Later personal changes are not
overwritten by updates. The migration runs in the desktop updater and at the
first login after the update, also with an old updater.

Wallet contents, passwords and browser profiles are not read or changed. No
wallet with an empty password is created and no automatic unlock is set up. On
first access, the normal KDE setup or unlock dialog may appear. `kwallet-pam`
would not unlock automatically with automatic login and no typed password, so it
is not installed as a supposed fix.

This change addresses the KWallet start error. Other portal messages about app
registration have other causes and are not fixed by it.

References: [PipeWire RT](https://docs.pipewire.org/page_module_rt.html),
[KDE ksecretd](https://github.com/KDE/kwallet/blob/master/src/runtime/ksecretd/main.cpp).
