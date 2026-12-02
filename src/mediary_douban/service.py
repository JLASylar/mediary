"""Pick which items to (re)check and store what Douban says about them."""

import logging
from datetime import timedelta

from django.apps import apps
from django.conf import settings
from django.core.cache import cache
from django.db.models import Case, IntegerField, Q, Value, When
from django.utils import timezone

from mediary_douban.client import DoubanBannedError, DoubanClient, DoubanError
from mediary_douban.matcher import SUPPORTED_MEDIA_TYPES, match_item, refresh_known
from mediary_douban.models import DoubanRating

logger = logging.getLogger(__name__)

REFRESH_AFTER = timedelta(days=7)        # a matched item is re-read at most weekly
NO_MATCH_RETRY = timedelta(days=30)      # nothing found: ask again in a month
MAX_ERROR_BACKOFF = timedelta(days=7)
MAX_CONSECUTIVE_ERRORS = 3
COOLDOWN_KEY = "mediary-douban-cooldown"
COOLDOWN_LEVEL_KEY = "mediary-douban-cooldown-level"
COOLDOWN_FIRST = 30 * 60                 # first refusal: half an hour, then 1 h, 2 h, 4 h …
COOLDOWN_SECONDS = 6 * 60 * 60           # … and never longer than this
# Never-checked items are taken in this order: films and series have an IMDb id
# to match on and are what a Douban score is mostly read for; games come last.
TYPE_ORDER = ("movie", "tv", "anime", "book", "game")


def enabled():
    """Whether the Douban provider is on (MEDIARY_DOUBAN)."""
    return bool(getattr(settings, "MEDIARY_DOUBAN", True))


def pause():
    """Douban refused us: stop asking for a while, longer each time in a row.

    One refusal used to stop everything for six hours, detail pages included,
    while Douban was usually answering again within the hour.
    """
    level = int(cache.get(COOLDOWN_LEVEL_KEY) or 0)
    seconds = min(COOLDOWN_FIRST * 2 ** level, COOLDOWN_SECONDS)
    cache.set(COOLDOWN_KEY, "1", timeout=seconds)
    cache.set(COOLDOWN_LEVEL_KEY, level + 1, timeout=24 * 60 * 60)
    logger.warning("Douban asked us to back off; pausing Douban lookups for %d minutes", seconds // 60)
    return seconds


def resumed():
    """A run got through without a refusal: the next pause starts short again."""
    cache.delete(COOLDOWN_LEVEL_KEY)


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
    rank = Case(*[When(media_type=name, then=Value(place)) for place, name in enumerate(TYPE_ORDER)],
                default=Value(len(TYPE_ORDER)), output_field=IntegerField())
    fresh = list(base.filter(mediary_douban__isnull=True).annotate(rank=rank).order_by("rank", "id")[:limit])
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


def due_now(item):
    """Whether a detail page should have this item looked up straight away."""
    if item is None or not enabled() or not getattr(item, "pk", None):
        return False
    if getattr(item, "media_type", "") not in SUPPORTED_MEDIA_TYPES or cache.get(COOLDOWN_KEY):
        return False
    return not DoubanRating.objects.filter(item_id=item.pk).exists()


def refresh_now(item, client=None):
    """Look one never-checked item up on demand (a worker calls this). Never raises."""
    if not due_now(item):
        return None
    try:
        return refresh_item(item, client or DoubanClient())
    except DoubanBannedError:
        pause()
    except Exception:  # noqa: BLE001 - a score that could not be read only leaves a row out
        logger.warning("Douban lookup failed for item %s", item.pk, exc_info=True)
    return None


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
