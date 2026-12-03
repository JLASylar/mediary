"""Assemble the reception board and the awards list for a detail page."""

import logging
import threading
import time
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import DatabaseError
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext as _

from mediary_acclaim import pack, steam, wikidata

logger = logging.getLogger(__name__)

FRESH_DAYS = 30
EMPTY_RETRY_DAYS = 5
CACHE_PREFIX = "mediary-acclaim:v1:"
# A lookup is queued once; the page polls for this long, the marker outlives a busy worker.
POLL_SECONDS = 90
QUEUED_SECONDS = 600
# After a lookup failed (Wikidata down or slow) nothing asks again for this long.
FAILED_SECONDS = 600
LOOKUP_ATTEMPTS = 2
EMPTY = {"wikidata_id": "", "awards": [], "scores": [], "steam": {}}
# Wikidata reviewers that already have a live source of their own on the board.
LIVE_ELSEWHERE = {"Q105584", "Q21039459"}  # Rotten Tomatoes, OpenCritic
# Reviewers (by English name) the board already reads live, and ones that are audience votes.
SKIP_NAMES = ("internet movie database", "imdb", "the movie database", "tmdb", "myanimelist", "douban", "steam", "trakt")
# Critic outlets worth a row; Wikidata also records many small aggregators.
CRITIC_NAMES = ("metacritic", "allmovie", "allmusic", "pitchfork", "ign", "gamespot", "famitsu", "eurogamer", "edge",
                "game informer", "pc gamer", "rolling stone", "nme", "the guardian", "rogerebert", "empire", "cinemascore",
                "polygon", "destructoid", "kirkus", "publishers weekly", "sight and sound", "album of the year")
AUDIENCE_NAMES = ("letterboxd", "goodreads", "filmaffinity", "kinopoisk", "anilist", "rate your music", "boardgamegeek",
                  "allociné", "csfd", "librarything", "storygraph", "backloggd", "mobygames", "anidb", "kitsu", "bangumi")
SOURCE_NAMES = {
    "tmdb": "TMDB", "tvdb": "TheTVDB", "mal": "MyAnimeList", "igdb": "IGDB", "bgg": "BoardGameGeek",
    "hardcover": "Hardcover", "openlibrary": "Open Library", "mangaupdates": "MangaUpdates",
    "comicvine": "Comic Vine", "musicbrainz": "MusicBrainz", "googlebooks": "Google Books",
}


def enabled():
    """Return True unless MEDIARY_ACCLAIM is switched off."""
    return bool(getattr(settings, "MEDIARY_ACCLAIM", True))


def identifiers(item, metadata, media_type, source, media_id):
    """Public identifiers Wikidata can be asked about."""
    external = dict(getattr(item, "provider_external_ids", None) or {})
    external.update({k: v for k, v in ((metadata or {}).get("external_ids") or {}).items() if v})
    ids = {"wikidata": external.get("wikidata_id"), "imdb": external.get("imdb_id"), "tvdb": external.get("tvdb_id")}
    kind = "tv" if media_type in ("tv", "season", "episode") else media_type
    if source == "tmdb":
        ids["tmdb_tv" if kind in ("tv", "anime") and media_type != "movie" else "tmdb_movie"] = media_id
        if kind == "anime":
            ids["tmdb_movie"] = None
    if source == "mal":
        ids["mal_manga" if kind == "manga" else "mal_anime"] = media_id
    if external.get("mal_id"):
        ids.setdefault("mal_anime", external["mal_id"])
    if kind == "game":
        ids["steam"] = external.get("steam_app_id")
    if source == "openlibrary":
        ids["openlibrary"] = media_id
    if source == "bgg":
        ids["bgg"] = media_id
    if source == "comicvine":
        ids["comicvine"] = media_id
    if kind == "book":
        ids["isbn"] = list(getattr(item, "isbn", None) or (metadata or {}).get("isbn") or [])[:3]
    return {name: value for name, value in ids.items() if value}


def _year(metadata):
    for key in ("release_date", "first_air_date", "start_date", "publish_date", "date"):
        value = str((metadata or {}).get(key) or (metadata or {}).get("details", {}).get(key) or "")
        if len(value) >= 4 and value[:4].isdigit():  # noqa: PLR2004
            return int(value[:4])
    return None


def _lookup(ids, title, original_title, media_type, year):
    """Ask Wikidata and Steam. Raises wikidata.WikidataError when Wikidata is unreachable."""
    kind = "tv" if media_type in ("tv", "season", "episode") else media_type
    qid = wikidata.resolve(ids)
    if not qid:
        for name in dict.fromkeys(filter(None, (original_title, title))):
            qid = wikidata.search(name, kind, year)
            if qid:
                break
    data = wikidata.fetch(qid) if qid else {"awards": [], "scores": []}
    reviews = {}
    if kind == "game":
        reviews = steam.reviews(ids.get("steam") or data.get("steam_app") or "")
    return {"wikidata_id": qid, "awards": data["awards"], "scores": data["scores"], "steam": reviews}


def _stored(row):
    return {"wikidata_id": row.wikidata_id, "awards": row.awards, "scores": row.scores, "steam": row.steam}


def _fresh(row, now=None):
    if not (row and row.checked_at):
        return False
    wait = FRESH_DAYS if row.wikidata_id else EMPTY_RETRY_DAYS * (1 + min(row.failed_count, 5))
    return (now or timezone.now()) - row.checked_at < timedelta(days=wait)


def peek(item, media_type, source, media_id):
    """What is already known, without asking anyone: ``(data, fresh)``.

    ``data`` is None when nothing is stored; a stored answer past its date
    comes back with ``fresh`` False so the page can show it while it is renewed.
    """
    if item is not None and getattr(item, "pk", None):
        from mediary_acclaim.models import Acclaim

        try:
            row = Acclaim.objects.filter(item_id=item.pk).first()
        except DatabaseError:
            row = None
        return (_stored(row), _fresh(row)) if row and row.checked_at else (None, False)
    cached = cache.get(f"{CACHE_PREFIX}{source}:{media_type}:{media_id}")
    return (cached, cached is not None)


def peek_ids(cache_name):
    """``peek`` for things that are not catalogue items (music)."""
    cached = cache.get(f"{CACHE_PREFIX}{cache_name}")
    return (cached, cached is not None)


def _job_key(name):
    return f"{CACHE_PREFIX}job:{name}"


def _failed_key(name):
    return f"{CACHE_PREFIX}failed:{name}"


def queue(name, task_name, kwargs):
    """Have a worker look ``name`` up; return True while the page should poll.

    The lookup takes 5-40 s (Wikidata), so it never runs inside a page request.
    One marker per title keeps a reloaded page from queueing it twice.
    """
    if cache.get(_failed_key(name)):
        return False
    started = cache.get(_job_key(name))
    now = time.time()
    if started:
        return now - float(started) < POLL_SECONDS
    if not cache.add(_job_key(name), now, timeout=QUEUED_SECONDS):
        return False
    try:
        if str(getattr(settings, "CELERY_BROKER_URL", "") or "").startswith("memory"):
            # Local preview has no worker: a thread stands in for it.
            threading.Thread(target=_in_thread, args=(task_name, kwargs), daemon=True).start()
        else:
            from mediary_acclaim import tasks

            getattr(tasks, task_name).delay(**kwargs)
    except Exception:  # noqa: BLE001 - a broker that is down must not break the page
        logger.warning("Could not queue the acclaim lookup for %s", name)
        cache.delete(_job_key(name))
        return False
    # An eager worker (tests) has already finished and cleared the marker.
    return bool(cache.get(_job_key(name)))


def _in_thread(task_name, kwargs):
    from django.db import connection

    try:
        {"lookup_title": run_title, "lookup_music": run_music, "lookup_edition": run_edition}[task_name](**kwargs)
    finally:
        connection.close()


def douban_due(item):
    """Whether the item still waits for its first Douban lookup."""
    try:
        from mediary_douban import service as douban

        return douban.due_now(item)
    except Exception:  # noqa: BLE001 - the Douban app may be switched off or missing
        return False


def _douban(item):
    if douban_due(item):
        from mediary_douban import service as douban

        douban.refresh_now(item)


def _finish(name, attempt, also=None):
    """Run ``attempt`` up to LOOKUP_ATTEMPTS times, then clear the queue marker.

    ``also`` runs once before the marker goes, so the page keeps polling until
    it is done too.
    """
    data = EMPTY
    try:
        for _try in range(LOOKUP_ATTEMPTS):
            data = attempt()
            if not data.get("failed"):
                break
        if also:
            also()
    finally:
        if data.get("failed"):
            cache.set(_failed_key(name), 1, timeout=FAILED_SECONDS)
        cache.delete(_job_key(name))
    return "failed" if data.get("failed") else ("found" if data.get("wikidata_id") else "nothing")


def title_name(source, media_type, media_id):
    """Queue name of a catalogue title."""
    return f"{source}:{media_type}:{media_id}"


def run_title(source, media_type, media_id):
    """Worker side: look one catalogue title up and store the answer."""
    from app.models import Item
    from app.providers import services

    try:
        metadata = services.get_media_metadata(media_type, media_id, source)
    except Exception:  # noqa: BLE001 - identifiers on the item are enough to ask with
        metadata = {}
    item = Item.objects.filter(media_id=media_id, source=source, media_type=media_type).first()
    return _finish(title_name(source, media_type, media_id), lambda: load(item, metadata, media_type, source, media_id),
                   lambda: _douban(item))


def run_music(cache_name, ids, title, year=None):
    """Worker side: look a music artist, album or track up."""
    return _finish(cache_name, lambda: load_by_ids(cache_name, ids, title, "music", year))


def load(item, metadata, media_type, source, media_id):
    """Wikidata/Steam data for a title, asking them when nothing fresh is stored.

    Slow: called by the worker (``run_title``), never from a page request.
    """
    empty = {"wikidata_id": "", "awards": [], "scores": [], "steam": {}}
    if not enabled():
        return empty
    from mediary_acclaim.models import Acclaim

    now = timezone.now()
    row = None
    key = f"{CACHE_PREFIX}{source}:{media_type}:{media_id}"
    if item is not None and getattr(item, "pk", None):
        try:
            row = Acclaim.objects.filter(item_id=item.pk).first()
        except DatabaseError:
            row = None
        if row and row.checked_at:
            wait = FRESH_DAYS if row.wikidata_id else EMPTY_RETRY_DAYS * (1 + min(row.failed_count, 5))
            if now - row.checked_at < timedelta(days=wait):
                return {"wikidata_id": row.wikidata_id, "awards": row.awards, "scores": row.scores, "steam": row.steam}
    else:
        cached = cache.get(key)
        if cached is not None:
            return cached
    ids = identifiers(item, metadata, media_type, source, media_id)
    meta = metadata or {}
    title = meta.get("title") or getattr(item, "title", None)
    original = meta.get("original_title") or getattr(item, "original_title", None)
    try:
        released = getattr(item, "release_datetime", None)
        data = _lookup(ids, title, original, media_type, _year(meta) or getattr(released, "year", None))
    except wikidata.WikidataError as error:
        logger.warning("Wikidata lookup failed for %s %s: %s", media_type, media_id, error)
        if row:
            return {**_stored(row), "failed": True}
        # Nothing is stored, so a later lookup asks again.
        return {**empty, "failed": True}
    if item is not None and getattr(item, "pk", None):
        try:
            Acclaim.objects.update_or_create(item_id=item.pk, defaults={
                **data, "checked_at": now, "failed_count": 0 if data["wikidata_id"] else (row.failed_count + 1 if row else 1)})
        except DatabaseError:
            logger.warning("Could not store acclaim for item %s", item.pk)
    else:
        cache.set(key, data, timeout=FRESH_DAYS * 86400 if data["wikidata_id"] else EMPTY_RETRY_DAYS * 86400)
    return data


def load_by_ids(cache_name, ids, title, media_type, year=None):
    """Like ``load`` for things that are not catalogue items (music): cache only."""
    empty = {"wikidata_id": "", "awards": [], "scores": [], "steam": {}}
    if not enabled():
        return empty
    key = f"{CACHE_PREFIX}{cache_name}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    try:
        data = _lookup(ids, title, None, media_type, year)
    except wikidata.WikidataError as error:
        logger.warning("Wikidata lookup failed for %s: %s", cache_name, error)
        return {**empty, "failed": True}
    cache.set(key, data, timeout=(FRESH_DAYS if data["wikidata_id"] else EMPTY_RETRY_DAYS) * 86400)
    return data


# Score row key -> link brand that carries its page.
ROW_BRANDS = {"imdb": ("imdb",), "trakt": ("trakt",), "mal": ("mal", "myanimelist"), "douban": ("douban",),
              "opencritic": ("opencritic",), "steam": ("steam",), "rt-tomatometer": ("rottentomatoes",),
              "rt-popcornmeter": ("rottentomatoes",), "metacritic": ("metacritic",)}


def attach_links(board, sections, data):
    """Give score rows their page link; return the links no row took.

    ``sections`` is what the detail page's link menu used to show.
    """
    entries = [entry for section in sections or [] for entry in section.get("entries") or [] if entry.get("url")]
    used = set()
    rows = [*board.get("critics", []), *board.get("audience", [])]
    for row in rows:
        brands = ROW_BRANDS.get(row["key"], ())
        if row["key"] == "provider" and entries:
            match = entries[0]  # the first entry is the tracking source's own page
        else:
            name = row["name"].lower().replace(" ", "")
            match = next((entry for entry in entries
                          if entry.get("brand") in brands or str(entry.get("label", "")).lower().replace(" ", "") == name), None)
        if match:
            used.add(match["url"])
            row["url"] = row["url"] or match["url"]
        if row["url"]:
            used.add(row["url"])
    named = {row["name"].lower().replace(" ", "") for row in rows if row["url"]}
    rest = [{"label": entry["label"], "url": entry["url"]} for entry in entries
            if entry["url"] not in used and str(entry["label"]).lower().replace(" ", "") not in named]
    if data.get("wikidata_id"):
        rest.append({"label": "Wikidata", "url": f"https://www.wikidata.org/wiki/{data['wikidata_id']}"})
    # The same page can arrive twice (with and without "www."); one link per name is enough.
    seen, out = set(), []
    for link in rest:
        marks = {link["url"], str(link["label"]).lower()}
        if not marks & seen:
            seen |= marks
            out.append(link)
    return out


def _lang():
    code = (get_language() or "en").lower()
    if code.startswith("zh"):
        return "zh-hans" if "hans" in code or code in ("zh-cn", "zh-sg") else "zh-hant"
    return "en"


def label(labels):
    """Pick the label for the active language, falling back to English."""
    if not labels:
        return ""
    return labels.get(_lang()) or labels.get("en") or next(iter(labels.values()), "")


def _count(value):
    value = int(value or 0)
    if value >= 1_000_000:  # noqa: PLR2004
        return f"{value / 1_000_000:.1f}M"
    if value >= 10_000:  # noqa: PLR2004
        return f"{value / 1000:.0f}K"
    return f"{value:,}" if value else ""


def _entry(key, name, group, shown, norm, count="", url="", note=""):
    return {"key": key, "name": name, "group": group, "shown": shown, "norm": max(0, min(100, float(norm))),
            "count": count, "url": url or "", "note": note}


def board(data, context):
    """Every score source for the title, critics first, each on a 0-100 scale.

    ``context`` carries what the detail page already knows: ``metadata``,
    ``source``, ``imdb``, ``trakt``, ``mal``, ``opencritic``, ``douban``, ``rt``.
    """
    rows = []
    rt = context.get("rt") or {}
    for part, name, group in (("tomatometer", _("Tomatometer"), "critics"), ("popcornmeter", _("Popcornmeter"), "audience")):
        score = rt.get(part) or {}
        if score.get("value") is not None:
            counted = str(score.get("count") or "").isdigit()
            rows.append(_entry(f"rt-{part}", name, group, f"{score['value']}%", score["value"],
                               _count(score.get("count")) if counted else "", rt.get("url"),
                               "Rotten Tomatoes" if counted or not score.get("count") else f"Rotten Tomatoes · {score['count']}"))
    opencritic = context.get("opencritic") or {}
    if opencritic.get("score") is not None:
        rows.append(_entry("opencritic", "OpenCritic", "critics", str(opencritic["score"]), opencritic["score"],
                           "", opencritic.get("url"), opencritic.get("tier") or ""))
    for score in data.get("scores") or []:
        english = str((score.get("labels") or {}).get("en") or "").lower()
        if any(name in english for name in SKIP_NAMES):
            continue
        if score.get("by") in LIVE_ELSEWHERE:
            # Wikidata's copy only stands in when the live source has nothing.
            live = "rt-" if score["by"] == "Q105584" else "opencritic"
            if any(row["key"].startswith(live) for row in rows):
                continue
            rows.append(_entry(f"wd-{score['by']}", (score.get("labels") or {}).get("en") or "", "critics",
                               score["value"], score["norm"], "", score.get("url"), ""))
            continue
        note = _("%(count)s platforms") % {"count": score["platforms"]} if score.get("platforms", 0) > 1 else ""
        if any(name in english for name in AUDIENCE_NAMES):
            group = "audience"
        elif any(english == name or english.startswith(name + " ") or english.endswith(" " + name) for name in CRITIC_NAMES):
            group = "critics"
        else:
            continue
        # Brand names stay in their own spelling; only descriptive names are localised.
        name = (score.get("labels") or {}).get("en") or label(score.get("labels"))
        if not name:
            continue
        rows.append(_entry(f"wd-{score['by']}", name, group, score["value"], score["norm"], "", score.get("url"), note))
    metadata = context.get("metadata") or {}
    if metadata.get("score") not in (None, "", 0):
        try:
            value = float(metadata["score"])
            rows.append(_entry("provider", SOURCE_NAMES.get(context.get("source"), str(context.get("source") or "").upper()),
                               "audience", f"{value:.1f}", value * 10, _count(metadata.get("score_count"))))
        except (TypeError, ValueError):
            pass
    for key, name in (("imdb", "IMDb"), ("trakt", "Trakt"), ("mal", "MyAnimeList")):
        score = context.get(key) or {}
        if score.get("rating") is not None and not (key == "mal" and context.get("source") == "mal"):
            try:
                value = float(score["rating"])
            except (TypeError, ValueError):
                continue
            norm = value if key == "trakt" and value > 10 else value * 10  # noqa: PLR2004
            rows.append(_entry(key, name, "audience", f"{value:.1f}" if norm == value * 10 else f"{value:.0f}%", norm,
                               _count(score.get("rating_count")), score.get("url") or score.get("link")))
    douban = context.get("douban") or {}
    if douban.get("rating") is not None:
        rows.append(_entry("douban", _("Douban"), "audience", f"{float(douban['rating']):.1f}", float(douban["rating"]) * 10,
                           _count(douban.get("count")), douban.get("url")))
    steam_data = data.get("steam") or {}
    if steam_data.get("percent") is not None:
        rows.append(_entry("steam", "Steam", "audience", f"{steam_data['percent']}%", steam_data["percent"],
                           _count(steam_data.get("total")), f"https://store.steampowered.com/app/{steam_data['app_id']}/#app_reviews_hash"))
    if steam_data.get("metacritic") and not any("metacritic" in row["name"].lower() for row in rows):
        rows.insert(0, _entry("metacritic", "Metacritic", "critics", f"{steam_data['metacritic']}/100", steam_data["metacritic"],
                              "", steam_data.get("metacritic_url"), "PC"))
    critics = [row for row in rows if row["group"] == "critics"]
    audience = [row for row in rows if row["group"] == "audience"]
    mean = lambda group: round(sum(row["norm"] for row in group) / len(group)) if group else None  # noqa: E731
    return {"critics": critics[:8], "audience": audience[:8], "critics_mean": mean(critics),
            "audience_mean": mean(audience), "count": len(rows)}


def split_award_name(award_labels, body_labels=None):
    """``(awards body, category)`` for display, e.g. ("金球獎", "最佳戲劇類劇集")."""
    full = label(award_labels)
    body = label(body_labels) if body_labels else ""
    if not body:
        for mark in (" for ", " − ", " – ", " - ", "："):
            if mark in full:
                body = full.split(mark, 1)[0].strip()
                break
    category = full
    for name in filter(None, (body, (body_labels or {}).get("en"))):
        if full.startswith(name) and len(full) > len(name):
            category = full[len(name):].lstrip(" −–-:：").removeprefix("for ").strip() or full
            break
    if body and category == full:
        for mark in (" − ", " – ", " - ", "："):
            if mark in full:
                category = full.split(mark, 1)[1].strip() or full
                break
    if body and category == full:
        # Chinese names repeat the body as a prefix without a separator ("奧斯卡最佳影片獎").
        shared = 0
        while shared < min(len(body), len(full)) and body[shared] == full[shared]:
            shared += 1
        if shared >= 2 and len(full) - shared >= 2:  # noqa: PLR2004
            category = full[shared:].lstrip(" −–-:：·").removeprefix("for ").strip() or full
    return body, category


def awards(data, collapse_after=8, highlights=3):
    """Awards grouped by awarding body, wins first, plus totals."""
    groups, order = {}, []
    won = nominated = 0
    for entry in data.get("awards") or []:
        body, category = split_award_name(entry.get("award"), entry.get("body"))
        body = body or _("Other honours")
        if body not in groups:
            groups[body] = {"body": body, "rows": [], "won": 0, "nominated": 0}
            order.append(body)
        is_win = entry.get("kind") == "won"
        won += is_win
        nominated += not is_win
        groups[body]["won" if is_win else "nominated"] += 1
        groups[body]["rows"].append({"year": entry.get("year"), "category": category, "won": is_win, "body": body,
                                     "id": entry.get("id") or "",
                                     "people": [label(person) for person in entry.get("people") or [] if label(person)]})
    ordered = sorted((groups[name] for name in order), key=lambda g: (-g["won"], -(g["won"] + g["nominated"])))
    shown = 0
    for group in ordered:
        group["rows"].sort(key=lambda row: (not row["won"], -(row["year"] or 0)))
        for row in group["rows"]:
            row["extra"] = shown >= collapse_after
            shown += 1
        group["extra"] = all(row["extra"] for row in group["rows"])
    # The few lines a detail hero has room for: wins first, the newest first.
    flat = sorted((row for group in ordered for row in group["rows"]), key=lambda row: (not row["won"], -(row["year"] or 0)))
    return {"groups": ordered, "won": won, "nominated": nominated, "total": won + nominated,
            "hidden": max(0, shown - collapse_after), "highlights": flat[:highlights]}


def link_awards(awards_data):
    """Give each award line the page of its edition (needs a year and the category id)."""
    from django.urls import reverse

    for group in awards_data["groups"]:
        for row in group["rows"]:
            row["url"] = (reverse("mediary_award_edition", kwargs={"award": row["id"], "year": row["year"]})
                          if row.get("id") and row.get("year") else "")
    return awards_data


# ---- One edition of an award (a ceremony year).

EDITION_RECENT_DAYS = 7      # this year's and last year's lists still change
EDITION_SETTLED_DAYS = 180   # older ones hardly ever do
BODY_MEMO_DAYS = 90
# Wikidata identifier on a work -> (catalogue source, media type).
WORK_SOURCES = {"tmdb_movie": ("tmdb", "movie"), "tmdb_tv": ("tmdb", "tv"), "igdb": ("igdb", "game")}


def edition_name(award, year):
    return f"edition:{award}:{year}"


def _edition_row(award, year):
    """The stored edition a category (or body) id and year lead to, if any."""
    from mediary_acclaim.models import AwardEdition

    body = cache.get(f"{CACHE_PREFIX}body:{award}") or award
    try:
        row = AwardEdition.objects.filter(body_id=body, year=year).first()
        if row is None:
            # The category-to-body memo is only a cache: without it, the stored
            # editions of that year (a handful) say which one lists the category.
            for other in AwardEdition.objects.filter(year=year):
                if any(category.get("id") == award for category in (other.data or {}).get("categories") or []):
                    cache.set(f"{CACHE_PREFIX}body:{award}", other.body_id, timeout=BODY_MEMO_DAYS * 86400)
                    return other
        return row
    except DatabaseError:
        return None


def edition_peek(award, year):
    """``(data, fresh)`` for an edition, without asking anyone."""
    # A past ceremony of a well-known award is in the bundled pack: no lookup, no wait.
    packed = pack.lookup(award, year)
    if packed is not None:
        return packed, True
    row = _edition_row(award, year)
    if not (row and row.checked_at):
        return None, False
    settled = int(year) < timezone.now().year - 1
    keep = timedelta(days=EDITION_SETTLED_DAYS if settled else EDITION_RECENT_DAYS)
    return row.data, timezone.now() - row.checked_at < keep


def run_edition(award, year):
    """Worker side: read one edition from Wikidata and store it."""
    from mediary_acclaim.models import AwardEdition

    name = edition_name(award, year)
    outcome = "failed"
    try:
        for _try in range(LOOKUP_ATTEMPTS):
            try:
                body = cache.get(f"{CACHE_PREFIX}body:{award}") or pack.body_of(award) or wikidata.award_body(award)
                data = wikidata.edition(body, year, also=[award])
            except wikidata.WikidataError as error:
                logger.warning("Award edition lookup failed for %s %s: %s", award, year, error)
                continue
            cache.set(f"{CACHE_PREFIX}body:{award}", body, timeout=BODY_MEMO_DAYS * 86400)
            AwardEdition.objects.update_or_create(body_id=body, year=int(year), defaults={"data": data, "checked_at": timezone.now()})
            outcome = "found" if data["categories"] else "nothing"
            break
    finally:
        if outcome == "failed":
            cache.set(_failed_key(name), 1, timeout=FAILED_SECONDS)
        cache.delete(_job_key(name))
    return outcome


def edition_context(data, user=None, highlight=""):
    """Shape a stored edition for the page: categories, a tally of the works and what I have seen."""
    from django.apps import apps
    from django.urls import reverse

    from app.templatetags.app_tags import media_status_readable, slug

    body_labels = {key: value for key, value in (data.get("body") or {}).items() if key != "id"}
    body = label(body_labels)
    wanted = {}
    for category in data.get("categories") or []:
        for entry in category["entries"]:
            for name, (source, media_type) in WORK_SOURCES.items():
                if entry["work"].get(name):
                    wanted.setdefault((source, media_type), set()).add(str(entry["work"][name]))
                    break
    status = {}
    if user is not None and getattr(user, "is_authenticated", False):
        for (source, media_type), media_ids in wanted.items():
            try:
                model = apps.get_model("app", media_type)
                found = model.objects.filter(user=user, item__source=source, item__media_type=media_type,
                                             item__media_id__in=media_ids).values_list("item__media_id", "status")
                for media_id, value in found:
                    status[(source, media_type, str(media_id))] = value
            except (LookupError, DatabaseError):
                continue
    categories, works = [], {}
    for category in data.get("categories") or []:
        _body, name = split_award_name(category.get("name"), body_labels)
        rows = []
        for entry in category["entries"]:
            work = entry["work"]
            title = label(work.get("name"))
            key = next(((source, media_type, str(work[field])) for field, (source, media_type) in WORK_SOURCES.items()
                        if work.get(field)), None)
            url = reverse("media_details", kwargs={"source": key[0], "media_type": key[1], "media_id": key[2],
                                                   "title": slug(title) or "-"}) if key else ""
            mine = media_status_readable(status[key]) if key in status else ""
            rows.append({"title": title, "won": entry["won"], "url": url, "mine": mine,
                         "people": [label(person) for person in entry.get("people") or [] if label(person)]})
            if key:  # only catalogue works are tallied: people collect awards across many films
                slot = works.setdefault(work["id"], {"title": title, "url": url, "mine": mine, "won": 0, "nominated": 0})
                slot["won" if entry["won"] else "nominated"] += 1
        categories.append({"id": category["id"], "name": name, "rows": rows, "current": category["id"] == highlight,
                           "won": sum(row["won"] for row in rows)})
    leaders = sorted(works.values(), key=lambda work: (-work["won"], -(work["won"] + work["nominated"]), work["title"]))
    for work in leaders:
        work["total"] = work["won"] + work["nominated"]
    return {
        "body": body, "year": data.get("year"), "body_id": (data.get("body") or {}).get("id", ""),
        "categories": categories, "leaders": [work for work in leaders if work["total"] > 1][:8],
        "works": len(works), "seen": sum(1 for work in works.values() if work["mine"]),
        "entries": sum(len(category["rows"]) for category in categories),
    }
