"""Chinese display titles (Mediary).

The map lives outside Floppy's own title columns (metadata refreshes rewrite those), in
/floppy/db/zh-titles.json: {"<source>|<media_type>|<media_id>": {"hans": "...", "hant": "..."}}.
It is written by zh_titles_build.py (nightly + after imports). Lookup rule:
the UI script first, then the other Chinese script, else None (Floppy shows its normal title).
"""
import json
import os
import threading
import time

from django.utils import translation

PATH = os.environ.get("ZH_TITLES_PATH", "/floppy/db/zh-titles.json")
_lock = threading.Lock()
_state = {"mtime": None, "checked": 0.0, "data": {}}


def _load():
    now = time.monotonic()
    if now - _state["checked"] < 30:
        return _state["data"]
    with _lock:
        _state["checked"] = now
        try:
            mtime = os.stat(PATH).st_mtime
        except OSError:
            _state["data"], _state["mtime"] = {}, None
            return _state["data"]
        if mtime != _state["mtime"]:
            try:
                with open(PATH, encoding="utf-8") as fh:
                    _state["data"] = json.load(fh)
                _state["mtime"] = mtime
            except (OSError, ValueError):
                pass
    return _state["data"]


def script_for_active_language():
    lang = (translation.get_language() or "").lower()
    if lang.startswith("zh-hant") or lang in {"zh-tw", "zh-hk", "zh-mo"}:
        return "hant"
    if lang.startswith("zh"):
        return "hans"
    return None


def _douban_title(source, media_type, media_id):
    """Mediary: Douban's Chinese title as the last source (src/mediary_douban); never raises."""
    try:
        from mediary_douban import lookup as douban
        return douban.zh_title(source, media_type, media_id)
    except Exception:  # noqa: BLE001 - optional source, the normal title is the fallback
        return None


def lookup(source, media_type, media_id):
    """Return the Chinese title for the active UI language, or None."""
    script = script_for_active_language()
    if not script or not media_id:
        return None
    entry = _load().get("%s|%s|%s" % (source, media_type, media_id))
    if not entry:
        return _douban_title(source, media_type, media_id)
    other = "hant" if script == "hans" else "hans"
    return entry.get(script) or entry.get(other) or None
