# Remote support and recovery

Settings contain the pages **Remote support** and **Recovery**. They are
delivered through the normal system update. Restart after the update to reload
the desktop.

## Remote support

The page reads the state of `saar-sshd.service` and the current local IPv4
addresses. It shows the SSH command for port 2222 and the `wartung` account. An
active service does not mean a connection from another device has been tested.
Both devices need a network in which they can reach each other.

Switching on or off asks for the maintenance password. Switching off creates
`/etc/saar-fighters/ssh/disabled` and stops and disables the service. Later
system updates respect this choice. Existing SSH sessions may continue; new
connections are refused after the stop. Switching on keeps key-only login and
the network limits.

The page shows the change only after successful approval and a fresh status
read. Remote support stays limited to the same Wi-Fi or LAN. Updates stop and
uninstall the Tailscale component that was briefly used before and remove its
address range from the SSH configuration. An existing SSH opt-out is kept.

Missing OpenSSH packages are installed with the full Arch update. The updater
first updates the desktop and installs the maintenance tools before package
updates start. A signature error triggers exactly one new download with an empty
temporary cache and `geo.mirror.pkgbuild.com`. Signature rules and the permanent
mirror list stay unchanged. If that also fails, the update is reported as failed.

**Migration when an old updater is blocked:** a very old updater can fail before
its GitHub step. Run `sudo python /usr/local/libexec/saar-update-custom.py` once.
The old helper then only replaces the files. Afterwards start the system update
from the dashboard; it now runs the new order including the maintenance setup.

## Restore the desktop

Before a desktop update, the previous project state is saved in
`/var/lib/saar-fighters-update/previous`. New backups contain file checksums. The
page shows the current and the saved version and only offers a restore for a
readable, structurally valid backup. Older backups without checksums are also
checked for syntax and local Python modules. This does not prove that the
version ran without problems on the specific laptop.

After explicit confirmation and the maintenance password, the app, taskbar,
design and related helpers are reset. The backup id is checked again so that an
update in between cannot silently pick another backup. A shared lock prevents
parallel updates and maintenance changes; the operation blocks normal suspend
and shutdown.

Personal files, browser profiles, the Spotify sign-in, system packages, SSH,
maintenance tools and the current updater are not reset. Restart the computer
afterwards. A later system update installs the newest release again.

If a file exchange fails, files already replaced are restored. After a power
loss or a failed rollback a maintenance marker stays in place, and further
changes are blocked until an administrator has checked the state.

## Automatic rollback

After a desktop update the updater leaves
`/var/lib/saar-fighters-update/pending-health.json`. After the next start the
club desktop confirms itself by writing its revision to
`~/.local/state/kaderos/healthy` once it has been on screen for 30 seconds.
`saar-update-guard.service` waits for that. Only time with an active club
session counts, so a computer that is switched off early is checked again at its
next start. Without a confirmation after five minutes of session time, the guard
restores the previous desktop, restarts the home screen and writes
`/var/lib/saar-fighters/auto-rollback.json`. That release is then skipped
(`rejected.json`) until a newer release is published. System packages and
personal data are never touched. Updates of Linux packages and apps continue
as normal.

Every new updater must pass `--self-test` before it is installed, so a release
whose updater does not even start can never replace a working one.

## From a terminal or over SSH

The `kaderos` command works without the desktop:

```bash
kaderos status    # installed release, last update, rollbacks
kaderos update    # same as the update button
kaderos restore   # back to the desktop before the last update
kaderos repair    # fresh updater from GitHub, reinstall the newest release
kaderos logs      # latest messages of the club desktop
```

Over SSH with the support key, `update`, `restore` and `repair` need no club
password; sudo only allows exactly these commands without arguments. Locally,
the maintenance password is asked. `repair` downloads `update_custom.py` of the
newest published release from GitHub, checks it with `--self-test`, reinstalls
that release even if it is already installed or was rolled back, and then runs
the full update. It keeps the older restore point. Releases before v0.4.0 cannot
repair yet.

## If the home screen no longer starts

The separate entry **KaderOS maintenance** (German: KaderOS Wartung) is installed outside
the desktop and kept during a restore. Open it through the KDE application
search, usually `Alt` + `Space`, and search for "maintenance" or "Wartung". It works like the
settings pages. This does not replace repairing a Linux system that no longer
boots.

## Implementation and tests

- The public status file `/var/lib/saar-fighters/surface-status.json` only
  contains version and backup information; the backup folder stays protected.
- Polkit allows changes only after admin approval through the fixed helper
  `/usr/local/libexec/saar-maintenance` with a limited set of actions.
- Tests cover restore, rollback on file errors, changed backups, missing modules
  and checksums, keeping user data, SSH opt-out and UI locks.
