# Stability check before use (October 2026)

Historical notes from before the project was renamed to KaderOS.

## Code review on 30 October 2026

The affected laptop was switched off. The following changes were prepared in the
source code but not yet installed or checked on the laptop. Browser shortcuts now
start Brave; the older Firefox findings below are no test of Brave and no proof
that a cause is fixed.

| Error / risk | Change | Check |
| --- | --- | --- |
| Dashboard and started apps shared the lifetime of QProcess or `saar-home.service`; stopping it could stop the apps. | Linux starts use their own systemd user services. Qt only waits for their result. Services end with the graphical session. | Call contract checked; service restart test on the laptop still open. |
| A failed QProcess start sends no `finished`; process objects stayed stored and blocked Rocket retries. | `FailedToStart` removes the object and frees the start again. | Three real failed starts in a row. |
| Device and idle helpers collected unread stderr in Qt; update and maintenance windows kept unlimited output. | Unused stderr goes to `/dev/null`; both text views keep at most 2,000 blocks. | Device helper with 1.4 MB stderr; limited text views. |
| Cancelling an audio request could leave a waiting `pactl` process; at worker end cancelled tasks were not awaited. | Timeout and cancellation stop and drain the helper; shutdown waits for tasks. | A real sleeping replacement process ended after cancellation. |
| Continuously slow cover or lyrics downloads avoided the idle timeout. | Additional absolute limit of ten seconds. | Local HTTP server with a slow continuous answer. |
| Very large LRC offsets raised ValueError or OverflowError. | Offset length limited; invalid offsets ignored. | Lyrics with 400 and 5,000 offset digits. |

The app helper reads stderr in limited blocks and only stores error categories
and exit codes, no URLs. Signal terminations count as errors. Browsers and
Spotify are never restarted automatically, which would hide crashes. The Rocket
HTTP server gets its own session service. App services need systemd 254 or newer
and a running user manager.

Local result: 268 tests run, 267 passed and one KDE test skipped because KDE
configuration programs were missing. This is not a long-term session test.

## Observations on 29 October 2026

The affected laptop has an Intel i5-7200U, Intel HD Graphics 620, about 3.7 GiB
usable RAM and 2 GiB swap. Spotify ended with SIGABRT after about 24 seconds;
Firefox content processes repeatedly showed SIGSEGV. No OOM event and no GPU hang
were logged for the last tab crash. The cause is not determined.

- `pacman -Qkk firefox glibc mesa`: no modified program files.
- OSTree check: 22,302 objects, no errors.
- Limited online memory test: 32 processes with 7 MiB locked RAM each, no memory
  errors reported. Not a complete RAM test and no proof of healthy hardware.
- Firefox with a fresh test profile: 120 seconds, 118 JavaScript heartbeats, no
  early exit. This tests neither the real profile, YouTube, Spotify audio nor
  hours of use.

## Reversible counter-checks

The update sets the documented Firefox policy `HardwareAcceleration` to `false`
and backs up the previous policy as `policies.before-stability.json`. Other
policies, profiles, bookmarks and sign-ins are kept. Software rendering can raise
CPU load.

The dashboard starts Spotify with `--disable-gpu` and `--audio-api=pulseaudio`,
using the existing PipeWire Pulse service. A start lock prevents competing starts
from the dashboard.

To undo: restore the backed-up policy, remove `HardwareAcceleration`, then disable
the stability migration in the updater. Never disable the sandbox or package
signature checks.

## Check after the update

1. Quit the browser and Spotify completely and open them again from the dashboard.
2. Play Spotify and the needed browser content at the same time; use YouTube,
   Rocket and the dashboard controls separately.
3. Run the fixed diagnostics command over SSH.
4. During a test of several hours, watch for crashes, memory use, kernel messages,
   audible dropouts and playback progress.

Further crashes mean the test failed; then plan a full offline RAM test and a
controlled software counter-check.

References: [Mozilla HardwareAcceleration policy](https://firefox-admin-docs.mozilla.org/reference/policies/hardwareacceleration/)
and [Spotify Flatpak start options and audio backend](https://github.com/flathub/com.spotify.Client#pipewire-and-pulseaudio).
