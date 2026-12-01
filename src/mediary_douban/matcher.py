"""Find the Douban subject for a catalogue item.

Order: the IMDb id (movies / TV, when the item has one), then the item's titles
(original title first) with the release year. A title hit is only accepted when
the subject's title or original title equals one of the item's titles after
normalising, and the years are within one of each other (Douban dates a TV show
by its first season). Every step is a throttled request, so the matcher stops at
the first confident hit and fetches at most ``MAX_SUBJECT_FETCHES`` subjects.
"""

import re
import unicodedata
from dataclasses import dataclass

CJK = re.compile(r"[㐀-鿿豈-﫿]")
SEASON_SUFFIX = re.compile(
    r"\s*(第[一二三四五六七八九十百零〇\d]+季|season\s*\d+|s\d{1,2})\s*$",
    re.IGNORECASE,
)
FIRST_SEASON = re.compile(r"\s*(第[一1]季|season\s*1|s0?1)\s*$", re.IGNORECASE)
# "中文名 Latin Name": the Chinese half, then the half that starts with a Latin letter or digit.
BILINGUAL = re.compile(r"^(.*[㐀-鿿豈-﫿][^A-Za-z]*?)\s+([A-Za-z0-9][^㐀-鿿豈-﫿]*)$")
MAX_SUBJECT_FETCHES = 2
MAX_TITLES = 2
DOUBAN_SCALE = 10

# Item media type -> (rexxar search type, accepted subject kinds)
KINDS = {
    "movie": ("movie", ("movie",)),
    "tv": ("movie", ("tv",)),
    "anime": ("movie", ("tv", "movie")),
    "book": ("book", ("book",)),
    "game": ("game", ("game",)),
}
SUPPORTED_MEDIA_TYPES = tuple(KINDS)


@dataclass
class Match:
    """One confident Douban hit for an item."""

    douban_id: str
    kind: str
    rating: float | None
    rating_count: int | None
    zh_title: str
    matched_by: str


def normalise(title):
    """Case-, width-, punctuation- and season-suffix-insensitive title key."""
    text = unicodedata.normalize("NFKC", str(title or "")).casefold().strip()
    text = SEASON_SUFFIX.sub("", text)
    return re.sub(r"[\W_]+", "", text)


def item_year(item):
    """Release year of the item, or None."""
    released = getattr(item, "release_datetime", None)
    return released.year if released else None


def item_titles(item):
    """Return the item's distinct titles, original title first."""
    seen, titles = set(), []
    for value in (getattr(item, "original_title", None), getattr(item, "title", None),
                  getattr(item, "localized_title", None)):
        key = normalise(value)
        if key and key not in seen:
            seen.add(key)
            titles.append(str(value).strip())
    return titles


def rating_of(payload):
    """``(value, count)`` from a rating dict; (None, n) when Douban has no score yet."""
    rating = payload.get("rating") if isinstance(payload, dict) else None
    if not isinstance(rating, dict):
        return None, None
    try:
        value = float(rating.get("value") or 0)
        scale = float(rating.get("max") or 10)
        count = int(rating.get("count") or 0)
    except (TypeError, ValueError):
        return None, None
    if value <= 0 or count <= 0:
        return None, count or None
    if scale and scale != DOUBAN_SCALE:
        value = value * 10 / scale
    return round(value, 1), count


def zh_title_of(subject, kind):
    """Douban's Chinese title, without a first-season suffix for TV."""
    title = str(subject.get("title") or "").strip()
    if not CJK.search(title):
        return ""
    if kind == "tv":
        title = FIRST_SEASON.sub("", title).strip()
    return title[:500]


def _years_match(year, subject_year):
    if not year:
        return True
    try:
        return abs(int(str(subject_year)[:4]) - year) <= 1
    except (TypeError, ValueError):
        return False


def _titles_match(subject, keys):
    for value in (subject.get("title"), subject.get("original_title")):
        if normalise(value) in keys:
            return True
    return any(normalise(alias) in keys for alias in subject.get("aka") or [])


def hit_keys(hit):
    """Title keys of a search hit.

    Douban writes a game as "巫师3：狂猎 The Witcher 3: Wild Hunt" and lists its
    other names in the subtitle, so each half and each alias counts as a title.
    """
    title = str(hit.get("title") or "")
    names = [title]
    if hit.get("kind") == "game":
        both = BILINGUAL.match(title)
        if both:
            names.extend(both.groups())
        names.extend(hit.get("aliases") or [])
    return {key for key in map(normalise, names) if key}


def _from_subject(subject, kind, douban_id, matched_by):
    value, count = rating_of(subject)
    return Match(str(douban_id), kind, value, count, zh_title_of(subject, kind), matched_by)


def match_item(item, client):
    """Return a ``Match`` for the item, or None when nothing is confidently it."""
    media_type = getattr(item, "media_type", "")
    if media_type not in KINDS:
        return None
    search_type, kinds = KINDS[media_type]
    year = item_year(item)

    imdb_id = str((getattr(item, "provider_external_ids", None) or {}).get("imdb_id") or "")
    if media_type in ("movie", "tv") and re.fullmatch(r"tt\d{5,10}", imdb_id):
        hits = [hit for hit in client.search(imdb_id, search_type) if hit["kind"] in kinds]
        if len(hits) == 1 or (hits and _years_match(year, hits[0]["year"])):
            hit = hits[0]
            value, count = rating_of(hit)
            return Match(hit["id"], hit["kind"], value, count, zh_title_of(hit, hit["kind"]), "imdb")

    titles = item_titles(item)
    keys = {normalise(title) for title in titles}
    fetched = 0
    for title in titles[:MAX_TITLES]:
        for hit in client.search(title, search_type):
            if hit["kind"] not in kinds or not _years_match(year, hit["year"]):
                continue
            if keys & hit_keys(hit):
                # Search hits carry title, year and rating: no subject fetch needed.
                value, count = rating_of(hit)
                return Match(hit["id"], hit["kind"], value, count, zh_title_of(hit, hit["kind"]),
                             "title_year" if year else "title")
            if fetched >= MAX_SUBJECT_FETCHES or not year:
                continue
            fetched += 1
            subject = client.subject(hit["kind"], hit["id"])
            if subject and _titles_match(subject, keys):
                return _from_subject(subject, hit["kind"], hit["id"], "title_year")
    return None


def refresh_known(row, client):
    """Re-read an already matched subject; None when Douban no longer has it."""
    subject = client.subject(row.kind or "movie", row.douban_id)
    if not subject:
        return None
    return _from_subject(subject, row.kind or "movie", row.douban_id, row.matched_by)
