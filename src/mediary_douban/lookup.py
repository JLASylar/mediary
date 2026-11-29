"""Read side: Douban scores and Chinese titles for pages, never raising.

Lists and cards read a small in-process map that is rebuilt at most once a
minute (one query), so a grid of 200 cards costs no extra queries.
"""

import logging
import threading
import time

from django.db import DatabaseError

from mediary_douban import service

logger = logging.getLogger(__name__)

TTL_SECONDS = 60
_lock = threading.Lock()
_state = {"loaded": 0.0, "by_key": {}}


def _key(source, media_type, media_id):
    return f"{source}|{media_type}|{media_id}"


def _load():
    now = time.monotonic()
    if now - _state["loaded"] < TTL_SECONDS:
        return _state["by_key"]
    with _lock:
        if now - _state["loaded"] < TTL_SECONDS:
            return _state["by_key"]
        from mediary_douban.models import DoubanRating

        by_key = {}
        try:
            rows = DoubanRating.objects.exclude(douban_id="").values_list(
                "item__source", "item__media_type", "item__media_id",
                "rating", "rating_count", "zh_title", "douban_id", "kind",
            )
            for source, media_type, media_id, rating, count, zh_title, douban_id, kind in rows.iterator():
                by_key[_key(source, media_type, media_id)] = (rating, count, zh_title, douban_id, kind)
        except DatabaseError:
            logger.debug("Douban cache unavailable", exc_info=True)
        _state["by_key"] = by_key
        _state["loaded"] = now
    return _state["by_key"]


def reset_cache():
    """Forget the cached map (tests, or after writing rows)."""
    _state["loaded"] = 0.0
    _state["by_key"] = {}


def zh_title(source, media_type, media_id):
    """Douban's Simplified Chinese title for the item, or None."""
    if not service.enabled() or not media_id:
        return None
    entry = _load().get(_key(source, media_type, media_id))
    return (entry[2] or None) if entry else None


def card_score(source, media_type, media_id):
    """Douban score (float) for a card badge, or None."""
    if not service.enabled() or not media_id:
        return None
    entry = _load().get(_key(source, media_type, media_id))
    return entry[0] if entry and entry[0] is not None else None


def detail_score(item):
    """``{rating, count, url}`` for a detail page, or None. One query, no cache."""
    if item is None or not service.enabled() or not getattr(item, "pk", None):
        return None
    from mediary_douban.models import DoubanRating

    try:
        row = DoubanRating.objects.filter(item_id=item.pk).exclude(douban_id="").first()
    except DatabaseError:
        return None
    if row is None or row.rating is None:
        return None
    return {"rating": row.rating, "count": row.rating_count or 0, "url": row.url}
