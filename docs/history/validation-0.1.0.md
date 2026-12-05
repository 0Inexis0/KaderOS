# Development test report (20 October 2026)

Historical report from before the project was renamed to KaderOS. Tested in a
dedicated KVM VM shown with GNOME Boxes; other VMs were not changed.

## Automated

`python -m unittest discover -s tests -v`: **43 tests passed**.

- All six large tiles react to real Qt mouse events.
- Preview mode starts no programs or system actions.
- Controls fit at 800×540, 1024×600 and 1366×768.
- Cancelling shutdown triggers nothing; even a confirmed restart in preview mode
  leaves the host unchanged. Unknown power actions are rejected.
- Update success, program crash, error and refused approval are told apart.
- Updates only call the fixed privileged helper.
- Missing programs give visible feedback.

Device checks: no invented battery or adapter values; charging states; Wi-Fi
encryption and password limits; reuse of saved profiles; waiting for actual
network activation; passing passwords over D-Bus without a TTY; partial status
errors; rejecting unsolicited pairing; explicit code confirmation; clean search
stop and Bluetooth off/on; audio volume limits; clear errors. Hardware answers
are simulated in these tests.

## Checked in the running VM

- Automatic login as `saar`, Plasma/Wayland and the home screen.
- Firefox starts from the Internet tile and loads a page; returning works through
  the own *Home* Plasma widget.
- Spotify Flatpak `com.spotify.Client` `1.2.95.453.g0eeebbed` starts from the tile
  up to its login view.
- Own Wi-Fi, Bluetooth and audio dialogs open; missing adapters are detected.
- Live status from NetworkManager/UPower: cable with internet, no battery,
  unknown charger state. No sample data in real use.
- Audio as `saar`: volume changed from 40 to 35 percent, mute set and output
  selected, each read back and restored afterwards.
- German locale loaded after restart; Spotify and Firefox show German.
- The update dialog opens the polkit prompt for `wartung`; cancelling shows the
  refusal message. A full `pacman -Syu` and `flatpak update --system` run returned
  **0** and wrote `/var/lib/saar-last-update`.
- The club user is not in `wheel`; the update helper is `root:root` `0755`; the
  application code is `root:root` `0644`.
- A confirmed restart actually ran; SDDM, NetworkManager and `saar-home.service`
  were active again afterwards.

![Tested club desktop in the VM](../desktop.png)

![Audio dialog in the VM](../audio.png)

![Bluetooth dialog without a physical adapter](../bluetooth.png)

## Not yet checked on real hardware

Playback with the real Spotify account and speakers; physical Wi-Fi, Bluetooth
pairing and audio connectors; performance, graphics drivers, battery, lid and
power saving of the club laptop; bare-metal installation and recovery from USB.
