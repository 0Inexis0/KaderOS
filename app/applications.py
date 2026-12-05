"""Application and game-mode catalogs for the dashboard."""
from dataclasses import dataclass, replace

import club_profile
from i18n import tr


@dataclass(frozen=True)
class Application:
    id: str
    title: str
    description: str = ""
    icon: str = ""
    action: str = ""


GAMEMODES = (
    Application("rocket", "Rocket Launch", tr("Airsoft-Spiel starten"), "rocket", "rocket"),
)

SHORTCUTS = (
    Application("spotify", "Spotify", tr("Der Sound für euren Tag"), "music", "spotify"),
    Application("web", tr("Internet"), tr("Brave öffnen"), "web", "web"),
    Application("youtube", "YouTube", tr("Videos & Musik öffnen"), "youtube", "youtube"),
    Application("files", tr("Dateien"), tr("Musik, Bilder & USB-Sticks"), "folder", "files"),
    Application("club", tr("Vereinswebseite"), "Saar-Fighters AS e.V.", "club", "club"),
)


def application_catalog(profile=None):
    profile = profile or club_profile.load()
    apps = []
    for app in SHORTCUTS:
        if app.id == "club":
            if not profile.website:
                continue
            if not profile.legacy and profile.name:
                app = replace(app, description=profile.name)
        apps.append(app)
    return apps


def gamemode_catalog(profile=None):
    profile = profile or club_profile.load()
    return list(GAMEMODES) if profile.has("rocket_launch") else []
