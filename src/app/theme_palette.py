"""Chart colours for the Mediary theme.

Upstream gives every media type and chart series a saturated Tailwind hue.
Under the Mediary theme (dark, warm, one amber accent) those are retoned on
the way out: the action colour becomes amber and every other hue keeps its
identity but is softened, so a chart reads as part of the page.
Other themes are returned unchanged.
"""

import colorsys
import re

from app import config

_ACCENT = "#f2b33d"
_HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def _soften(value):
    red, green, blue = (int(value[i : i + 2], 16) / 255 for i in (1, 3, 5))
    hue, _light, sat = colorsys.rgb_to_hls(red, green, blue)
    red, green, blue = colorsys.hls_to_rgb(hue, 0.68, min(sat, 0.52))
    return f"#{round(red * 255):02x}{round(green * 255):02x}{round(blue * 255):02x}"


def _build():
    table = {}
    for entry in config.COLORS.values():
        value = str(entry.get("hex", "")).lower()
        if _HEX.fullmatch(value):
            table[value] = _soften(value)
    for value in ("#4f46e5", "#818cf8", "#10b981", "#34d399", "#f59e0b", "#22c55e"):
        table.setdefault(value, _soften(value))
    table["#6366f1"] = _ACCENT
    table["#4f46e5"] = "#e0a02c"
    table["#818cf8"] = "#f2c15a"
    return table


_TABLE = _build()


def _swap(match):
    return _TABLE.get(match.group(0).lower(), match.group(0))


def retone(user, value):
    """Return `value` with chart colours retoned for the user's theme."""
    if getattr(user, "theme", None) != "mediary":
        return value
    return _walk(value)


def _walk(value):
    if isinstance(value, str):
        return _HEX.sub(_swap, value) if "#" in value and len(value) < 400_000 else value
    if type(value) is dict:
        return {key: _walk(item) for key, item in value.items()}
    if type(value) is list:
        return [_walk(item) for item in value]
    if isinstance(value, tuple) and type(value) is tuple:
        return tuple(_walk(item) for item in value)
    return value
