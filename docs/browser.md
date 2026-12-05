# Brave as the dashboard browser

Internet, YouTube, the club website, the Spotify web fallback and Rocket Launch
use the same Brave start command. A native Brave installation is preferred.
Otherwise the system uses the Flathub app `com.brave.Browser` maintained by
Brave, matching the existing Flatpak management.

System updates install Brave when needed and then set the HTTP, HTTPS and HTML
associations for the user `saar`. If the installation fails, the previous
browser associations stay and the update reports an error. New ISO builds
contain Brave instead of Firefox.

Firefox is not uninstalled during a running session on existing installations.
Its profiles, bookmarks and sign-ins stay unchanged. Brave starts with its own
profile; personal browser data is not migrated automatically.

No sandbox flags are disabled. Switching browsers alone does not prove that
previously observed crashes are fixed. Video, music and the local Rocket game
must be checked on the laptop after installing.

[Brave's Linux installation options and notes on the Flatpak build](https://brave.com/linux/).
