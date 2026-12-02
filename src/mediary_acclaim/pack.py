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


@lru_cache(maxsize=4)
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


def write(body, found, through, packed):
    """Store one body's history and list it in the index (used by the management command)."""
    DIR.mkdir(parents=True, exist_ok=True)
    editions = {str(year): edition["categories"] for year, edition in sorted(found["years"].items()) if year <= through}
    payload = {"body": found["body"], "packed": packed, "through": through, "editions": editions}
    with gzip.GzipFile(DIR / f"{body}.json.gz", "wb", mtime=0) as raw:
        raw.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    current = {"bodies": dict(index()["bodies"]), "categories": dict(index()["categories"])}
    current["bodies"][body] = {"through": through, "packed": packed, "labels": found["body"],
                               "years": len(editions), "entries": sum(len(c["entries"]) for e in editions.values() for c in e)}
    for category in found["categories"]:
        current["categories"].setdefault(category, body)
    INDEX.write_text(json.dumps(current, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    index.cache_clear()
    _body.cache_clear()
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
    return True
