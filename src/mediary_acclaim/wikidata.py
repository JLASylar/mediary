"""Wikidata: find the entity for a catalogue item, read its awards and scores.

Only public identifiers leave the server (an IMDb id, a Steam app id, a title).
"""

import re

import requests

SPARQL = "https://query.wikidata.org/sparql"
API = "https://www.wikidata.org/w/api.php"
USER_AGENT = "Mediary/1.0 (self-hosted media tracker; awards lookup)"
TIMEOUT = 25
QID = re.compile(r"^Q[1-9]\d*$")
LABEL_LANGS = ("zh-hant", "zh-tw", "zh-hk", "zh", "zh-hans", "zh-cn", "en", "mul")

# Identifier name (see service.identifiers) -> Wikidata property.
ID_PROPS = {
    "imdb": "P345",
    "tmdb_movie": "P4947",
    "tmdb_tv": "P4983",
    "tvdb": "P4835",
    "mal_anime": "P4086",
    "mal_manga": "P4087",
    "steam": "P1733",
    "igdb": "P5794",
    "openlibrary": "P648",
    "mb_release_group": "P436",
    "mb_artist": "P434",
    "mb_recording": "P4404",
    "bgg": "P2339",
    "comicvine": "P5905",
}
# Classes a title-search hit must belong to, per media type.
TYPE_CLASSES = {
    "movie": ("Q11424",),
    "tv": ("Q5398426", "Q15416"),
    "anime": ("Q1107", "Q5398426", "Q11424"),
    "game": ("Q7889",),
    "book": ("Q7725634", "Q47461344", "Q571"),
    "manga": ("Q21198342", "Q8274", "Q1004"),
    "comic": ("Q1004", "Q14406742", "Q21198342"),
    "boardgame": ("Q131436",),
    "music": ("Q482994", "Q2188189", "Q7366"),
}
# Award classes too general to serve as the name of an awards body.
GENERIC_BODY = re.compile(
    r"^(class of award|award|group of awards|film award|television award|literary award|"
    r"music award|video game award|science fiction award|science award|recurring event|"
    r"award ceremony|international award|prize|honorary title|category of .*award.*)$",
    re.IGNORECASE,
)
SCORE = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*(?:/\s*(\d+(?:[.,]\d+)?)|(%))?\s*$")


# Reviewer (English name, lower case) -> (identifier property, page URL pattern).
PAGES = {
    "metacritic": ("P1712", "https://www.metacritic.com/{}"),
    "rotten tomatoes": ("P1258", "https://www.rottentomatoes.com/{}"),
    "allmovie": ("P1562", "https://www.allmovie.com/movie/{}"),
    "letterboxd": ("P6127", "https://letterboxd.com/film/{}/"),
    "allmusic": ("P1729", "https://www.allmusic.com/album/{}"),
    "goodreads": ("P8383", "https://www.goodreads.com/work/{}"),
}


class WikidataError(Exception):
    """Wikidata did not answer usefully (network, HTTP or payload error)."""


def _get(url, params, session=None):
    try:
        response = (session or requests).get(
            url, params=params, timeout=TIMEOUT,
            headers={"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json, application/json"},
        )
    except requests.RequestException as error:
        raise WikidataError(type(error).__name__) from error
    if response.status_code != 200:  # noqa: PLR2004
        raise WikidataError(f"HTTP {response.status_code}")
    try:
        return response.json()
    except ValueError as error:
        raise WikidataError("bad JSON") from error


def _sparql(query, session=None):
    return _get(SPARQL, {"query": query, "format": "json"}, session)["results"]["bindings"]


def _quote(value):
    return '"' + str(value).replace("\\", "").replace('"', "").replace("\n", " ") + '"'


def _qid(binding, name):
    value = binding.get(name, {}).get("value", "")
    tail = value.rsplit("/", 1)[-1]
    return tail if QID.match(tail) else ""


def resolve(identifiers, session=None):
    """Return the QID matching any of ``{name: value}`` identifiers, or ''."""
    direct = str(identifiers.get("wikidata") or "")
    if QID.match(direct):
        return direct
    # Wikidata's statement search answers in about a second; the same question
    # as one SPARQL UNION took 7-25 s cold and timed out from the server.
    claims = [f"{ID_PROPS[name]}={value}" for name, value in identifiers.items()
              if name in ID_PROPS and value and re.fullmatch(r"[\w.:-]+", str(value))]
    if claims:
        data = _get(API, {"action": "query", "list": "search", "srsearch": "haswbstatement:" + "|".join(claims[:8]),
                          "srnamespace": 0, "srlimit": 3, "format": "json"}, session)
        for hit in (data.get("query") or {}).get("search") or []:
            if QID.match(str(hit.get("title") or "")):
                return hit["title"]
    parts = []
    for isbn in identifiers.get("isbn") or []:
        digits = re.sub(r"[^0-9Xx]", "", str(isbn))
        if len(digits) == 10:  # noqa: PLR2004
            parts.append(f"{{ ?ed wdt:P957 ?isbn10 . FILTER(REPLACE(?isbn10, '-', '') = {_quote(digits)}) . ?ed wdt:P629 ?item }}")
    if not parts:
        return ""
    rows = _sparql(f"SELECT DISTINCT ?item WHERE {{ {' UNION '.join(parts[:8])} }} LIMIT 3", session)
    found = [_qid(row, "item") for row in rows]
    return next((qid for qid in found if qid), "")


def search(title, media_type, year=None, session=None):
    """Title search, kept only when the hit is the right kind of work (and year)."""
    classes = TYPE_CLASSES.get(media_type)
    if not title or not classes:
        return ""
    data = _get(API, {"action": "wbsearchentities", "search": title, "language": "en", "uselang": "en",
                      "type": "item", "limit": 6, "format": "json"}, session)
    candidates = [hit["id"] for hit in data.get("search", []) if QID.match(hit.get("id", ""))]
    if not candidates:
        return ""
    values = " ".join(f"wd:{qid}" for qid in candidates)
    kinds = " ".join(f"wd:{qid}" for qid in classes)
    rows = _sparql(
        f"SELECT ?item (MIN(YEAR(?date)) AS ?year) WHERE {{ VALUES ?item {{ {values} }} VALUES ?kind {{ {kinds} }} "
        f"?item wdt:P31/wdt:P279* ?kind . OPTIONAL {{ ?item wdt:P577 ?date }} }} GROUP BY ?item", session)
    ok = {}
    for row in rows:
        qid = _qid(row, "item")
        found_year = row.get("year", {}).get("value")
        if qid and (not year or not found_year or abs(int(found_year) - int(year)) <= 1):
            ok[qid] = True
    return next((qid for qid in candidates if qid in ok), "")


def steam_app_id(qid, session=None):
    """Steam application id recorded on the entity, or ''."""
    if not QID.match(qid or ""):
        return ""
    rows = _sparql(f"SELECT ?app WHERE {{ wd:{qid} wdt:P1733 ?app }} LIMIT 1", session)
    return rows[0]["app"]["value"] if rows else ""


def parse_score(text):
    """'95/100', '9/10', '97%', '4.5/5' -> (shown, value out of 100) or None."""
    match = SCORE.match(str(text or ""))
    if not match:
        return None
    value = float(match.group(1).replace(",", "."))
    if match.group(3):
        scale = 100.0
    elif match.group(2):
        scale = float(match.group(2).replace(",", "."))
    elif value <= 5:  # noqa: PLR2004
        return None  # a bare small number has no known scale
    else:
        scale = 10.0 if value <= 10 else 100.0  # noqa: PLR2004
    if scale <= 0 or value > scale:
        return None
    return str(text).strip(), round(value / scale * 100, 1)


def _labels(qids, session=None):
    out = {}
    wanted = [qid for qid in dict.fromkeys(qids) if qid]
    for start in range(0, len(wanted), 50):
        data = _get(API, {"action": "wbgetentities", "ids": "|".join(wanted[start:start + 50]), "props": "labels",
                          "languages": "|".join(LABEL_LANGS), "format": "json"}, session)
        for qid, entity in (data.get("entities") or {}).items():
            labels = {code: value.get("value", "") for code, value in (entity.get("labels") or {}).items()}
            pick = lambda *codes: next((labels[c] for c in codes if labels.get(c)), "")  # noqa: E731
            out[qid] = {
                "en": pick("en", "mul"),
                "zh-hant": pick("zh-hant", "zh-tw", "zh-hk", "zh", "zh-hans", "zh-cn"),
                "zh-hans": pick("zh-hans", "zh-cn", "zh", "zh-hant", "zh-tw"),
            }
    return out


def fetch(qid, session=None):
    """Return ``{"awards": [...], "scores": [...]}`` for one entity."""
    if not QID.match(qid or ""):
        return {"awards": [], "scores": []}
    # Three small queries instead of one wide one: joined together, a nomination
    # with five nominees times the award's classes multiplies past any row limit.
    award_rows = _sparql(f"""
SELECT ?kind ?award ?year ?who WHERE {{
  {{ wd:{qid} p:P166 ?st . ?st ps:P166 ?award . BIND("won" AS ?kind) OPTIONAL {{ ?st pq:P1346 ?who }} }}
  UNION {{ wd:{qid} p:P1411 ?st . ?st ps:P1411 ?award . BIND("nominated" AS ?kind) OPTIONAL {{ ?st pq:P2453 ?who }} }}
  OPTIONAL {{ ?st pq:P585 ?date }} BIND(YEAR(?date) AS ?year)
}} LIMIT 3000""", session)
    score_rows = _sparql(f"""
SELECT ?score ?by ?platform WHERE {{
  wd:{qid} p:P444 ?st . ?st ps:P444 ?score . ?st pq:P447 ?by . OPTIONAL {{ ?st pq:P400 ?platform }}
}} LIMIT 500""", session)

    awards, scores, ids = {}, {}, []
    for row in score_rows:
        parsed = parse_score(row.get("score", {}).get("value"))
        by = _qid(row, "by")
        if not parsed or not by:
            continue
        entry = scores.setdefault(by, {"by": by, "values": [], "platforms": set()})
        entry["values"].append(parsed)
        if _qid(row, "platform"):
            entry["platforms"].add(_qid(row, "platform"))
        ids.append(by)
    for row in award_rows:
        kind = row.get("kind", {}).get("value")
        award = _qid(row, "award")
        if not award:
            continue
        year = row.get("year", {}).get("value")
        entry = awards.setdefault((award, year or ""), {
            "award": award, "year": int(year) if year else None, "kind": kind, "people": [], "parts": [], "classes": []})
        if kind == "won" and entry["kind"] != "won":
            entry["kind"], entry["people"] = "won", []  # the winners replace the nominee list
        who = _qid(row, "who")
        if who and kind == entry["kind"] and who not in entry["people"]:
            entry["people"].append(who)
    award_ids = list(dict.fromkeys(entry["award"] for entry in awards.values()))
    bodies = {}
    for start in range(0, len(award_ids), 80):
        values = " ".join(f"wd:{award}" for award in award_ids[start:start + 80])
        for row in _sparql(f"SELECT ?award ?part ?cls WHERE {{ VALUES ?award {{ {values} }} "
                           f"OPTIONAL {{ ?award wdt:P361 ?part }} OPTIONAL {{ ?award wdt:P31 ?cls }} }}", session):
            slot = bodies.setdefault(_qid(row, "award"), {"parts": [], "classes": []})
            for name, bucket in (("part", "parts"), ("cls", "classes")):
                value = _qid(row, name)
                if value and value not in slot[bucket]:
                    slot[bucket].append(value)
    for entry in awards.values():
        slot = bodies.get(entry["award"], {})
        entry["parts"], entry["classes"] = slot.get("parts", []), slot.get("classes", [])
        ids.extend([entry["award"], *entry["people"], *entry["parts"], *entry["classes"]])
    labels = _labels(ids, session)
    out_awards = []
    for entry in awards.values():
        body = next((qid for qid in entry["parts"] if labels.get(qid, {}).get("en")), "")
        if not body:
            body = next((qid for qid in entry["classes"]
                         if labels.get(qid, {}).get("en") and not GENERIC_BODY.match(labels[qid]["en"])), "")
        out_awards.append({
            "kind": entry["kind"], "year": entry["year"], "id": entry["award"],
            "award": labels.get(entry["award"]) or {"en": entry["award"]},
            "body": labels.get(body) if body else None,
            "people": [labels[qid] for qid in entry["people"][:6] if labels.get(qid, {}).get("en") or labels.get(qid, {}).get("zh-hant")],
        })
    out_awards.sort(key=lambda a: (-(a["year"] or 0), a["kind"] != "won", a["award"].get("en", "")))
    out_scores = []
    for entry in scores.values():
        norms = [norm for _shown, norm in entry["values"]]
        best = max(entry["values"], key=lambda pair: pair[1])
        out_scores.append({"by": entry["by"], "labels": labels.get(entry["by"]) or {"en": entry["by"]},
                           "value": best[0], "norm": round(sum(norms) / len(norms), 1), "platforms": len(entry["platforms"])})
    props = " ".join(f"wdt:{prop}" for prop, _pattern in PAGES.values())
    found = {}
    if out_scores:
        for row in _sparql(f"SELECT ?p ?v WHERE {{ VALUES ?p {{ {props} }} wd:{qid} ?p ?v }} LIMIT 40", session):
            found.setdefault(row["p"]["value"].rsplit("/", 1)[-1], row["v"]["value"])
    for score in out_scores:
        prop, pattern = PAGES.get(str(score["labels"].get("en") or "").lower(), ("", ""))
        if found.get(prop):
            score["url"] = pattern.format(found[prop])
    out_scores.sort(key=lambda s: -s["norm"])
    return {"awards": out_awards, "scores": out_scores}
