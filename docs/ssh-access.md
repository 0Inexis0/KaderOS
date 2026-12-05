# SSH remote support

The system update installs OpenSSH and sets up a separate service
`saar-sshd.service` on port **2222**. Login is as `wartung` with a maintainer
key only; password login and root login are disabled.

Which key may log in:

- `/etc/saar-fighters/ssh/maintainer_ed25519.pub`, if the club's maintainer put
  their own public key there;
- otherwise, only on the original Saar-Fighters computers, the project support
  key `system/ssh/support_ed25519.pub`.

Other clubs never get the project support key. Without a maintainer key, SSH
on the local network stays off; help over the internet works without one.

## Help over the internet (Tailscale)

For help from anywhere, the club opens *Settings → Remote support* and presses
**Request help** (maintenance password). KaderOS starts Tailscale and shows a
login link and a QR code. The club sends the link to its maintainer. The
maintainer opens it and signs in with their own Tailscale account; the computer
then joins the maintainer's tailnet as `kaderos-<club-name>`. No key or secret is
stored in the repository or on the computer before that.

Pairing turns on Tailscale SSH, so the maintainer needs no key on the club
computer; the tailnet decides who may log in:

```sh
tailscale ssh wartung@kaderos-club-name    # or the 100.x address
sudo kaderos update                        # no club password needed
```

While paired, `saar-sshd` on port 2222 also accepts the tailnet range
`100.64.0.0/10` for a maintainer key, if there is one.

**Stop help** logs out, stops Tailscale and removes the range again. Updates
keep a pairing (`/etc/saar-fighters/remote/tailscale-paired`) and stop
Tailscale everywhere else. Tip for maintainers: in the Tailscale admin console,
disable key expiry for club computers, or they drop out after 180 days.

**Screen help** opens RustDesk (Flathub `com.rustdesk.RustDesk`). The club
tells the maintainer the ID and one-time password shown there; on Wayland the
club confirms the screen sharing prompt.

## On an installed club laptop

1. Run the system update in Settings and wait for success.
2. On very old versions without this SSH extension, run the system update **a
   second time**. The first run replaces the old updater; only its next run can
   install OpenSSH and the new setup step.
3. The update output shows the local IP address and the host key fingerprint.

No terminal command and no restart on the laptop are needed. Both devices must
be in the same reachable local network; guest Wi-Fi and client isolation can
prevent connections. The update still needs the maintenance password. A failed
SSH start makes the update fail.

On the maintenance computer:

```sh
ssh -i ~/.ssh/saar_fighters_support_ed25519 -p 2222 wartung@LAPTOP-IP
```

Keep the private key only on the maintenance computer. Compare the first host
key with the fingerprint from the update output. Check any later change of
that key.

## Inspect the browser

After logging in over SSH, this fixed command returns a JSON report without an
extra password prompt:

```sh
sudo -n /usr/local/libexec/saar-diagnose-firefox
```

It reads package versions, RAM/swap, graphics devices, matching kernel messages
from the current and previous boot and selected metadata of the last ten local
crash reports. Browser URLs, cookies, passwords, session files and raw memory
dumps are not read. Nothing is uploaded. Other admin commands still need the
maintenance password.

## Scope and opt-out

**Settings → Remote support** shows the state and IP addresses and switches
remote support on or off with the maintenance password
([recovery and the separate maintenance tool](maintenance.md)).

- Allowed are IPv4 sources from `10.0.0.0/8`, `172.16.0.0/12`,
  `192.168.0.0/16` and localhost. IPv6 is disabled for this service.
- No router port forwarding, cloud tunnels or VPN accounts are set up.
- The normal `sshd` service and its configuration are not changed.
- In the live ISO remote support stays off. On installed systems it is enabled
  by the system update and keeps running after a restart.
- The included public key belongs to the operator of this repository. **If you
  run KaderOS on your own computers, replace it with your own public key before
  updating.** A copy of the repository gets no private key but otherwise
  installs the same access permission. Per-club keys are planned.

An administrator can switch remote support off permanently:

```sh
sudo touch /etc/saar-fighters/ssh/disabled
sudo systemctl disable --now saar-sshd.service
```

Later updates respect this file. To enable it again, an administrator removes the
file and runs the system update.

## Test limits

The automated tests check file setup, repetition, opt-out, the live system lock
and error cases. The Linux integration test starts a real OpenSSH server with
temporary test keys and tests successful and rejected logins. This does not
replace a connection to the actual club laptop.
