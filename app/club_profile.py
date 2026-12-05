"""Club profile: everything a club sees as its own (name, logo, website, language).

KaderOS is club-neutral. Each installation reads its club from
/etc/saar-fighters/club.json. Installations made before profiles existed have
no such file and keep the built-in Saar-Fighters profile, so they look and
behave exactly as before an update. The internal paths keep their historical
names because installed systems update in place.
"""
from dataclasses import dataclass, field, replace
import json
import os
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"
PROFILE_DIR = Path("/etc/saar-fighters")
PROFILE_FILE = "club.json"
LANGUAGES = ("en", "de")
FEATURES = ("rocket_launch", "slideshow")
# Colour designs, see theme.py. Olive is the original Saar-Fighters design.
THEMES = ("olive", "blue", "teal", "green", "red", "orange", "purple", "graphite")
DEFAULT_THEME = "blue"
PRODUCT = "KaderOS"


@dataclass(frozen=True)
class ClubProfile:
    name: str
    header: str
    website: str = ""
    logo: Path | None = None
    logo_description: str = ""
    language: str = "en"
    features: frozenset = field(default_factory=frozenset)
    onboarding_pending: bool = False
    legacy: bool = False
    theme: str = DEFAULT_THEME

    @property
    def title(self):
        return self.name or PRODUCT

    def has(self, feature):
        return feature in self.features


# The profile of every installation that predates club profiles.
SAAR_FIGHTERS = ClubProfile(
    name="Saar-Fighters",
    header="SAAR-FIGHTERS\nAS e.V.",
    website="https://www.saarfighters-as.de/",
    logo=ASSETS / "club-logo.gif",
    logo_description="Original-Logo der Saar-Fighters AS",
    language="de",
    features=frozenset({"rocket_launch", "slideshow"}),
    legacy=True,
    theme="olive",
)

# A fresh installation before its club has finished the setup assistant.
NEUTRAL = ClubProfile(name="", header=PRODUCT.upper(), language="en",
                      features=frozenset({"slideshow"}), onboarding_pending=True)


def profile_dir():
    return Path(os.environ.get("KADEROS_PROFILE_DIR", PROFILE_DIR))


def _text(data, key, limit):
    value = data.get(key, "")
    if not isinstance(value, str):
        raise ValueError(f"{key} must be text")
    value = value.strip()
    if len(value) > limit:
        raise ValueError(f"{key} is too long")
    return value


def _logo(directory, name):
    if not name:
        return None
    if not isinstance(name, str) or "/" in name or "\\" in name or name.startswith("."):
        raise ValueError("logo must be a file name inside the profile folder")
    path = directory / name
    return path if path.is_file() and not path.is_symlink() else None


def parse(data, directory):
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("unsupported club profile")
    if data.get("preset") == "saar-fighters":
        return SAAR_FIGHTERS
    name = _text(data, "name", 80)
    header = _text(data, "header", 60) or name.upper() or PRODUCT.upper()
    website = _text(data, "website", 300)
    if website and not website.startswith(("https://", "http://")):
        website = "https://" + website
    language = data.get("language", "en")
    if language not in LANGUAGES:
        language = "en"
    features = data.get("features", [])
    if not isinstance(features, list):
        raise ValueError("features must be a list")
    return ClubProfile(
        name=name, header=header, website=website,
        logo=_logo(directory, data.get("logo", "")),
        logo_description=f"Logo {name}" if name else "",
        language=language,
        features=frozenset(f for f in features if f in FEATURES),
        onboarding_pending=data.get("onboarding_pending") is True,
        theme=data.get("theme") if data.get("theme") in THEMES else DEFAULT_THEME,
    )


def load(directory=None):
    """Return the club profile; never raises so the desktop always starts."""
    directory = Path(directory) if directory else profile_dir()
    path = directory / PROFILE_FILE
    if not path.exists():
        # No profile file means the installation predates KaderOS profiles.
        return SAAR_FIGHTERS
    try:
        return parse(json.loads(path.read_text(encoding="utf-8")), directory)
    except (OSError, ValueError, TypeError):
        # A damaged profile must not lock a club out of its own desktop.
        return replace(NEUTRAL, onboarding_pending=False)


def to_json(profile, logo_name=""):
    """Serialize a profile in the on-disk format."""
    return {
        "version": 1,
        "name": profile.name,
        "header": profile.header,
        "website": profile.website,
        "logo": logo_name,
        "language": profile.language,
        "features": sorted(profile.features),
        "onboarding_pending": profile.onboarding_pending,
        "theme": profile.theme,
    }
