"""Pick which items to (re)check and store what Douban says about them."""

import logging
from datetime import timedelta

from django.apps import apps
from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from mediary_douban.client import DoubanBannedError, DoubanClient, DoubanError
from mediary_douban.matcher import SUPPORTED_MEDIA_TYPES, match_item, refresh_known
from mediary_douban.models import DoubanRating

logger = logging.getLogger(__name__)

REFRESH_AFTER = timedelta(days=7)        # a matched item is re-read at most weekly
NO_MATCH_RETRY = timedelta(days=30)      # nothing found: ask again in a month
MAX_ERROR_BACKOFF = timedelta(days=7)
MAX_CONSECUTIVE_ERRORS = 3


def enabled():
    """Whether the Douban provider is on (MEDIARY_DOUBAN)."""
    return bool(getattr(settings, "MEDIARY_DOUBAN", True))


def _tracked_item_ids():
    """Items someone tracks, for the media types Douban covers."""
    ids = set()
    for media_type in SUPPORTED_MEDIA_TYPES:
        try:
            model = apps.get_model("app", media_type)
        except LookupError:
            continue
        ids.update(model.objects.values_list("item_id", flat=True).distinct())
    return ids


def due_items(limit, now=None):
    """Items never checked first, then the stalest whose wait has passed."""
    now = now or timezone.now()
    item_model = apps.get_model("app", "Item")
    tracked = _tracked_item_ids()
    if not tracked:
        return []
    base = item_model.objects.filter(id__in=tracked, media_type__in=SUPPORTED_MEDIA_TYPES)
    fresh = list(base.filter(mediary_douban__isnull=True).order_by("id")[:limit])
    if len(fresh) >= limit:
        return fresh
    rows = (
        DoubanRating.objects.filter(item_id__in=tracked)
        .filter(
            Q(checked_at__isnull=True)
            | Q(douban_id__gt="", failed_count=0, checked_at__lte=now - REFRESH_AFTER)
            | Q(douban_id="", failed_count=0, checked_at__lte=now - NO_MATCH_RETRY)
            | Q(failed_count__gt=0),
        )
        .select_related("item")
        .order_by("checked_at")
    )
    stale = []
    for row in rows.iterator():
        if row.failed_count and row.checked_at and now - row.checked_at < error_backoff(row.failed_count):
            continue
        stale.append(row.item)
        if len(fresh) + len(stale) >= limit:
            break
    return fresh + stale


def error_backoff(failed_count):
    """Wait after ``failed_count`` errors in a row: 2, 4, 8 … hours, at most a week."""
    return min(timedelta(hours=2 ** min(failed_count, 8)), MAX_ERROR_BACKOFF)


def refresh_item(item, client, now=None):
    """Check one item and store the result. Raises DoubanBannedError to stop the run."""
    now = now or timezone.now()
    row, _created = DoubanRating.objects.get_or_create(item=item)
    try:
        if row.douban_id and row.matched_by != DoubanRating.MATCHED_BY_MANUAL:
            found = refresh_known(row, client) or match_item(item, client)
        elif row.douban_id:
            found = refresh_known(row, client)
        else:
            found = match_item(item, client)
    except DoubanBannedError:
        row.failed_count = min(row.failed_count + 1, 30)
        row.checked_at = now
        row.save(update_fields=["failed_count", "checked_at"])
        raise
    except DoubanError as error:
        row.failed_count = min(row.failed_count + 1, 30)
        row.checked_at = now
        row.save(update_fields=["failed_count", "checked_at"])
        logger.info("Douban lookup failed for item %s: %s", item.id, error)
        return None
    row.checked_at = now
    row.failed_count = 0
    if found:
        row.douban_id = found.douban_id
        row.kind = found.kind
        row.rating = found.rating
        row.rating_count = found.rating_count
        row.zh_title = found.zh_title or row.zh_title
        row.matched_by = found.matched_by or row.matched_by
    elif row.matched_by != DoubanRating.MATCHED_BY_MANUAL:
        row.douban_id = ""
        row.kind = ""
        row.rating = None
        row.rating_count = None
        row.matched_by = ""
    row.save()
    return row


def refresh_batch(limit=20, client=None):
    """Refresh up to ``limit`` due items. Returns a small summary dict."""
    summary = {"checked": 0, "matched": 0, "errors": 0, "banned": False}
    if not enabled():
        return summary
    client = client or DoubanClient()
    consecutive_errors = 0
    for item in due_items(limit):
        try:
            row = refresh_item(item, client)
        except DoubanBannedError:
            summary["banned"] = True
            break
        summary["checked"] += 1
        if row is None:
            summary["errors"] += 1
            consecutive_errors += 1
            if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                break
            continue
        consecutive_errors = 0
        if row.douban_id:
            summary["matched"] += 1
    return summary
