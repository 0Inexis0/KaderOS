"""Club colour designs.

The desktop was designed in matte olive. Other designs keep every
lightness and contrast of that palette and only turn its olive hues
towards the club colour, so all pages stay readable without per-page
colour tables. The olive design is the unchanged original.
"""
import colorsys
import re

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QWidget

import club_profile

# name: (hue in degrees, saturation factor); None keeps the original.
THEMES = {
    "olive": None,
    "blue": (212, 1.25),
    "teal": (178, 1.1),
    "green": (128, 1.15),
    "red": (356, 1.3),
    "orange": (26, 1.3),
    "purple": (272, 1.15),
    "graphite": (215, 0.15),
}
HEX = re.compile(r"#([0-9a-fA-F]{6})\b")
OLIVE = (35, 116)  # hue range of the original palette
_state = {"theme": None, "cache": {}}


def shift(hex_color, theme):
    spec = THEMES.get(theme)
    if spec is None:
        return hex_color
    value = hex_color.lstrip("#")
    r, g, b = (int(value[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    degrees = h * 360
    if s < 0.03 or not OLIVE[0] <= degrees <= OLIVE[1]:
        return hex_color
    hue, factor = spec
    # Keep a little of the original hue variation between surfaces.
    degrees = (hue + (degrees - 75) * 0.4) % 360
    r, g, b = colorsys.hls_to_rgb(degrees / 360, l, min(1.0, s * factor))
    return "#%02x%02x%02x" % tuple(round(c * 255) for c in (r, g, b))


def current():
    if _state["theme"] is None:
        set_theme(club_profile.load().theme)
    return _state["theme"]


def set_theme(name):
    _state["theme"] = name if name in THEMES else "olive"
    _state["cache"] = {}


def color(hex_color):
    """Return a colour of the original olive palette in the club design."""
    theme = current()
    if THEMES[theme] is None:
        return hex_color
    cache = _state["cache"]
    key = hex_color.lower()
    if key not in cache:
        cache[key] = shift(key, theme)
    return cache[key]


def qcolor(hex_color):
    """QColor of a colour of the original palette, in the club design."""
    return QColor(color(hex_color))


# Style sheets that start with this marker keep their colours, for example the
# colour samples of the setup assistant.
EXACT = "/* exact colours */"


def recolor(text):
    """Recolour every #rrggbb colour in a style sheet or SVG document."""
    if not text or THEMES[current()] is None or text.startswith(EXACT):
        return text
    return HEX.sub(lambda m: color(m.group(0)), text)


_installed = {}


def install():
    """Apply the club design to every style sheet set from now on."""
    if _installed:
        return
    widget_set = QWidget.setStyleSheet
    app_set = QApplication.setStyleSheet
    _installed["widget"], _installed["app"] = widget_set, app_set
    QWidget.setStyleSheet = lambda self, sheet: widget_set(self, recolor(sheet))
    QApplication.setStyleSheet = lambda self, sheet: app_set(self, recolor(sheet))
