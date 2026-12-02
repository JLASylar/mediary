"""The bundled awards pack: past ceremonies, kept in the project.

A ceremony that has happened does not change, so the settled years of the
well-known awards are read once from Wikidata (CC0) by
``manage.py mediary_awards_pack`` and shipped as one gzipped JSON file per
awards body under ``data/awards/``. A page for one of those years opens from
the file at once; only recent years and awards outside the pack are looked up.
"""

import gzip
import json
from functools import lru_cache
from pathlib import Path

DIR = Path(__file__).resolve().parent / "data" / "awards"
INDEX = DIR / "index.json"


@lru_cache(maxsize=1)
def index():
    """``{"bodies": {id: {"through": year, "labels": {...}}}, "categories": {category id: body id}}``."""
    try:
        return json.loads(INDEX.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"bodies": {}, "categories": {}}


@lru_cache(maxsize=32)
def _body(body):
    try:
        with gzip.open(DIR / f"{body}.json.gz", "rt", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def body_of(award):
    """The packed body an award id (a category or the body itself) belongs to, or ''."""
    found = index()
    if award in found["bodies"]:
        return award
    return found["categories"].get(award, "")


def lookup(award, year):
    """The packed edition for an award id and year, or None when the pack does not cover it.

    A covered year with nothing on record comes back with no categories, which
    is an answer too: nobody needs to be asked.
    """
    body = body_of(award)
    if not body:
        return None
    year = int(year)
    meta = index()["bodies"][body]
    if year > int(meta.get("through") or 0):
        return None
    data = _body(body)
    if data is None:
        return None
    edition = (data.get("editions") or {}).get(str(year))
    if edition:
        return {"body": {"id": body, **(data.get("body") or {})}, "year": year, "categories": edition}
    if meta.get("source") == "zhwiki":
        # A missing year here may be a ceremony whose page could not be read, not a year without one: ask.
        return None
    return {"body": {"id": body, **(data.get("body") or {})}, "year": year, "categories": []}


def neighbours(award, year):
    """``(previous, next)`` packed years with something on record around ``year`` (None where there is none)."""
    body = body_of(award)
    data = _body(body) if body else None
    if not data:
        return None, None
    years = sorted(int(key) for key in data.get("editions") or {})
    year = int(year)
    earlier = [one for one in years if one < year]
    later = [one for one in years if one > year]
    return (earlier[-1] if earlier else None), (later[0] if later else None)


# Catalogue ids a packed work may carry -> (source, media type); see wikidata.WORK_IDS.
WORK_FIELDS = {("tmdb", "movie"): "tmdb_movie", ("tmdb", "tv"): "tmdb_tv", ("igdb", "game"): "igdb"}


@lru_cache(maxsize=1)
def _by_work():
    """``{(field, id): [award, ...]}`` over the bodies compiled from ceremony pages.

    Wikidata lists a title's own honours for the awards it knows well; for the
    Chinese-language awards it has next to nothing on the title, while the
    compiled ceremonies name every nominee, so those are read back from here.
    """
    found = {}
    for body, meta in index()["bodies"].items():
        if meta.get("source") != "zhwiki":
            continue
        data = _body(body) or {}
        labels = data.get("body") or {}
        for year, edition in (data.get("editions") or {}).items():
            for category in edition:
                for entry in category["entries"]:
                    work = entry.get("work") or {}
                    for field in WORK_FIELDS.values():
                        if work.get(field):
                            found.setdefault((field, str(work[field])), []).append({
                                "kind": "won" if entry.get("won") else "nominated", "year": int(year),
                                # The year's page is reached by a Wikidata id: the category's when it has one, else the body's.
                                "id": category["id"] if str(category["id"]).startswith("Q") else body,
                                "award": category.get("name") or {}, "body": labels, "people": entry.get("people") or []})
    return found


def title_awards(source, media_type, media_id):
    """A catalogue title's wins and nominations at the compiled ceremonies, newest first."""
    field = WORK_FIELDS.get((source, media_type))
    rows = list(_by_work().get((field, str(media_id)), [])) if field else []
    return sorted(rows, key=lambda row: (-row["year"], row["kind"] != "won"))


def merge_title_awards(awards, source, media_type, media_id):
    """``awards`` (a title's honours from Wikidata) with the compiled ceremonies' fuller lists in place of its own lines for those bodies."""
    extra = title_awards(source, media_type, media_id)
    if not extra:
        return list(awards or [])
    compiled = {body for body, meta in index()["bodies"].items() if meta.get("source") == "zhwiki"}
    kept = [row for row in awards or [] if body_of(row.get("id") or "") not in compiled]
    return sorted([*kept, *extra], key=lambda row: (-(row.get("year") or 0), row.get("kind") != "won"))


def write(body, found, through, packed, source="wikidata"):
    """Store one body's history and list it in the index (used by the management command)."""
    DIR.mkdir(parents=True, exist_ok=True)
    editions = {str(year): edition["categories"] for year, edition in sorted(found["years"].items()) if year <= through}
    payload = {"body": found["body"], "packed": packed, "through": through, "editions": editions}
    with gzip.GzipFile(DIR / f"{body}.json.gz", "wb", mtime=0) as raw:
        raw.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    current = {"bodies": dict(index()["bodies"]), "categories": dict(index()["categories"])}
    current["bodies"][body] = {"through": through, "packed": packed, "labels": found["body"], "source": source,
                               "years": len(editions), "entries": sum(len(c["entries"]) for e in editions.values() for c in e)}
    for category in found["categories"]:
        current["categories"].setdefault(category, body)
    INDEX.write_text(json.dumps(current, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    index.cache_clear()
    _body.cache_clear()
    _by_work.cache_clear()
    return current["bodies"][body]


def remove(body):
    """Take a body out of the pack (its record turned out too thin to stand in for a lookup)."""
    current = {"bodies": dict(index()["bodies"]), "categories": dict(index()["categories"])}
    if current["bodies"].pop(body, None) is None:
        return False
    current["categories"] = {category: owner for category, owner in current["categories"].items() if owner != body}
    (DIR / f"{body}.json.gz").unlink(missing_ok=True)
    INDEX.write_text(json.dumps(current, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    index.cache_clear()
    _body.cache_clear()
    _by_work.cache_clear()
    return True
