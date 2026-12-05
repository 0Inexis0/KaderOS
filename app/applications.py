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
    Application("rocket", "Rocket Launch", tr("Start the airsoft game"), "rocket", "rocket"),
)

SHORTCUTS = (
    Application("spotify", "Spotify", tr("The sound for your day"), "music", "spotify"),
    Application("web", tr("Internet"), tr("Open Brave"), "web", "web"),
    Application("youtube", "YouTube", tr("Open videos & music"), "youtube", "youtube"),
    Application("files", tr("Files"), tr("Music, pictures & USB sticks"), "folder", "files"),
    Application("club", tr("Club website"), "Saar-Fighters AS e.V.", "club", "club"),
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
