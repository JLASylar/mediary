"""Wikidata: find the entity for a catalogue item, read its awards and scores.

Only public identifiers leave the server (an IMDb id, a Steam app id, a title).
"""

import re
import time

import requests

SPARQL = "https://query.wikidata.org/sparql"
API = "https://www.wikidata.org/w/api.php"
# Wikimedia asks API clients to name a contact; unnamed ones get 10 requests a minute.
USER_AGENT = "Mediary/1.0 (https://github.com/JLASylar/mediary)"
TIMEOUT = 25
BUSY_TRIES = 3  # a metered answer (429 or 503 with Retry-After) is waited out, at most twice
BUSY_WAIT = 60  # ... unless it asks for longer than its one-minute window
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
    r"award ceremony|international award|prize|honorary title|(?:.* )?award category|award for best .*|category of .*award.*)$",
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
    headers = {"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json, application/json"}
    for attempt in range(BUSY_TRIES):
        try:
            response = (session or requests).get(url, params=params, timeout=TIMEOUT, headers=headers)
        except requests.RequestException as error:
            raise WikidataError(type(error).__name__) from error
        # Wikimedia meters its APIs by the minute and says how long to wait.
        wait = response.headers.get("Retry-After", "")
        if response.status_code in (429, 503) and wait.isdigit() and int(wait) <= BUSY_WAIT and attempt < BUSY_TRIES - 1:
            time.sleep(int(wait) or 1)
            continue
        break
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


def _entities(qids, props, session=None):
    """Entities by id from the entity API, 50 a call (its limit).

    The same data through SPARQL took 15-30 s cold from the server and timed
    out; this endpoint answers in about a second.
    """
    out = {}
    wanted = [qid for qid in dict.fromkeys(qids) if QID.match(qid or "")]
    for start in range(0, len(wanted), 50):
        data = _get(API, {"action": "wbgetentities", "ids": "|".join(wanted[start:start + 50]), "props": props,
                          "languages": "|".join(LABEL_LANGS), "format": "json"}, session)
        if "error" in data:
            raise WikidataError(str((data["error"] or {}).get("code") or "API error"))
        for qid, entity in (data.get("entities") or {}).items():
            out[qid] = entity
            origin = (entity.get("redirects") or {}).get("from")
            if origin:  # asked for a merged entity: answer under the id we asked for too
                out[origin] = entity
    return out


def _names(entity):
    labels = {code: value.get("value", "") for code, value in (entity.get("labels") or {}).items()}
    pick = lambda *codes: next((labels[c] for c in codes if labels.get(c)), "")  # noqa: E731
    return {
        "en": pick("en", "mul"),
        "zh-hant": pick("zh-hant", "zh-tw", "zh-hk", "zh", "zh-hans", "zh-cn"),
        "zh-hans": pick("zh-hans", "zh-cn", "zh", "zh-hant", "zh-tw"),
    }


def _labels(qids, session=None):
    return {qid: _names(entity) for qid, entity in _entities(qids, "labels", session).items()}


def _statements(entity, prop):
    return [st for st in (entity.get("claims") or {}).get(prop) or [] if st.get("rank") != "deprecated"]


def _value(snak):
    if (snak or {}).get("snaktype") != "value":
        return None
    return (snak.get("datavalue") or {}).get("value")


def _snak_qid(snak):
    value = _value(snak)
    qid = str(value.get("id") or "") if isinstance(value, dict) else ""
    return qid if QID.match(qid) else ""


def _snak_year(snak):
    value = _value(snak)
    match = re.match(r"\+(\d{1,4})-", str(value.get("time") or "")) if isinstance(value, dict) else None
    return int(match.group(1)) if match else None


def _first_text(entity, prop):
    for statement in _statements(entity, prop):
        value = _value(statement.get("mainsnak"))
        if isinstance(value, str) and value:
            return value
    return ""


def fetch(qid, session=None):
    """Return ``{"awards": [...], "scores": [...], "steam_app": "..."}`` for one entity."""
    if not QID.match(qid or ""):
        return {"awards": [], "scores": [], "steam_app": ""}
    entity = _entities([qid], "claims", session).get(qid) or {}

    awards, scores, ids = {}, {}, []
    for statement in _statements(entity, "P444"):
        parsed = parse_score(_value(statement.get("mainsnak")))
        qualifiers = statement.get("qualifiers") or {}
        by = next(filter(None, map(_snak_qid, qualifiers.get("P447") or [])), "")
        if not parsed or not by:
            continue
        entry = scores.setdefault(by, {"by": by, "values": [], "platforms": set()})
        entry["values"].append(parsed)
        entry["platforms"].update(filter(None, map(_snak_qid, qualifiers.get("P400") or [])))
        ids.append(by)
    # Wins first: a nomination recorded for an award that was also won adds nothing.
    for kind, prop, who_prop in (("won", "P166", "P1346"), ("nominated", "P1411", "P2453")):
        for statement in _statements(entity, prop):
            award = _snak_qid(statement.get("mainsnak"))
            if not award:
                continue
            qualifiers = statement.get("qualifiers") or {}
            year = next(filter(None, map(_snak_year, qualifiers.get("P585") or [])), None)
            entry = awards.setdefault((award, year or ""), {
                "award": award, "year": year, "kind": kind, "people": [], "parts": [], "classes": []})
            if kind != entry["kind"]:
                continue
            for who in filter(None, map(_snak_qid, qualifiers.get(who_prop) or [])):
                if who not in entry["people"]:
                    entry["people"].append(who)
    award_entities = _entities([entry["award"] for entry in awards.values()], "labels|claims", session)
    labels = {award: _names(found) for award, found in award_entities.items()}
    for entry in awards.values():
        found = award_entities.get(entry["award"]) or {}
        for prop, bucket in (("P361", "parts"), ("P31", "classes")):
            for value in filter(None, (_snak_qid(st.get("mainsnak")) for st in _statements(found, prop))):
                if value not in entry[bucket]:
                    entry[bucket].append(value)
        ids.extend([*entry["people"], *entry["parts"], *entry["classes"]])
    labels.update(_labels([one for one in ids if one not in labels], session))
    out_awards = []
    for entry in awards.values():
        body = next((one for one in entry["parts"] if labels.get(one, {}).get("en")), "")
        if not body:
            body = next((one for one in entry["classes"]
                         if labels.get(one, {}).get("en") and not GENERIC_BODY.match(labels[one]["en"])), "")
        named = labels.get(entry["award"]) or {}
        out_awards.append({
            "kind": entry["kind"], "year": entry["year"], "id": entry["award"],
            "award": named if named.get("en") or named.get("zh-hant") else {"en": entry["award"]},
            "body": labels.get(body) if body else None,
            "people": [labels[one] for one in entry["people"][:6]
                       if labels.get(one, {}).get("en") or labels.get(one, {}).get("zh-hant")],
        })
    out_awards.sort(key=lambda a: (-(a["year"] or 0), a["kind"] != "won", a["award"].get("en", "")))
    out_scores = []
    for entry in scores.values():
        norms = [norm for _shown, norm in entry["values"]]
        best = max(entry["values"], key=lambda pair: pair[1])
        named = labels.get(entry["by"]) or {}
        out_scores.append({"by": entry["by"], "labels": named if named.get("en") or named.get("zh-hant") else {"en": entry["by"]},
                           "value": best[0], "norm": round(sum(norms) / len(norms), 1), "platforms": len(entry["platforms"])})
    for score in out_scores:
        prop, pattern = PAGES.get(str(score["labels"].get("en") or "").lower(), ("", ""))
        page = _first_text(entity, prop) if prop else ""
        if page:
            score["url"] = pattern.format(page)
    out_scores.sort(key=lambda s: -s["norm"])
    return {"awards": out_awards, "scores": out_scores, "steam_app": _first_text(entity, "P1733")}


# ---- One edition of an award (a ceremony year): every category, winners and nominees.

WORK_IDS = {"P4947": "tmdb_movie", "P4983": "tmdb_tv", "P5794": "igdb"}
MAX_CATEGORIES = 200


def award_body(award, session=None):
    """The awards body a category belongs to (its own id when it stands alone)."""
    if not QID.match(award or ""):
        return ""
    entity = _entities([award], "claims", session).get(award) or {}
    parts = [qid for qid in (_snak_qid(st.get("mainsnak")) for st in _statements(entity, "P361")) if qid]
    classes = [qid for qid in (_snak_qid(st.get("mainsnak")) for st in _statements(entity, "P31")) if qid]
    labels = _labels(parts + classes, session)
    body = next((qid for qid in parts if labels.get(qid, {}).get("en")), "")
    if not body:
        body = next((qid for qid in classes
                     if labels.get(qid, {}).get("en") and not GENERIC_BODY.match(labels[qid]["en"])), "")
    return body or award


def award_categories(body, session=None):
    """Categories of an awards body: everything that is part of it or an instance of it."""
    found, offset = [], 0
    while len(found) < MAX_CATEGORIES:
        data = _get(API, {"action": "query", "list": "search", "srsearch": f"haswbstatement:P361={body}|P31={body}",
                          "srnamespace": 0, "srlimit": 50, "sroffset": offset, "format": "json"}, session)
        found.extend(hit["title"] for hit in (data.get("query") or {}).get("search") or [] if QID.match(hit.get("title", "")))
        offset = (data.get("continue") or {}).get("sroffset")
        if not offset:
            break
    return list(dict.fromkeys(found))


def edition(body, year, also=(), session=None):
    """Winners and nominees of every category of ``body`` in ``year``.

    Returns ``{"body": {...}, "year": year, "categories": [{"id", "name",
    "entries": [{"won", "work": {"id", "name", ids...}, "people": [...]}]}]}``.
    """
    year = int(year)
    blank = {"en": "", "zh-hant": "", "zh-hans": ""}
    found = editions(body, year=year, also=also, session=session)
    return found["years"].get(year) or {"body": {"id": body, **(found["body"] or {**blank, "en": body})}, "year": year, "categories": []}


def editions(body, year=None, also=(), session=None, chunk=25):
    """Every recorded year of ``body`` (or just ``year``): ``{"body": labels, "categories": [ids], "years": {year: edition}}``.

    The whole history is what the bundled awards pack is built from; one year is
    what a page asks for when the pack does not have it.
    """
    categories = list(dict.fromkeys([*award_categories(body, session), *[qid for qid in also if QID.match(qid or "")]])) or [body]
    categories = categories[:MAX_CATEGORIES]
    when = f"FILTER(YEAR(?date) = {int(year)}) " if year else ""
    rows = []
    # Asked as two plain queries: wins and nominations in one UNION sharing the
    # statement variable never came back (60 s and counting). A whole history is
    # asked a few categories at a time so no single query runs long.
    step = len(categories) if year else chunk
    for start in range(0, len(categories), step):
        values = " ".join(f"wd:{qid}" for qid in categories[start:start + step])
        for won, prop, who_prop in ((True, "P166", "P1346"), (False, "P1411", "P2453")):
            for row in _sparql(
                    f"SELECT ?award ?subject ?who ?for ?date WHERE {{ VALUES ?award {{ {values} }} "
                    f"?subject p:{prop} ?st . ?st ps:{prop} ?award ; pq:P585 ?date . {when}"
                    f"OPTIONAL {{ ?st pq:{who_prop} ?who }} OPTIONAL {{ ?st pq:P1686 ?for }} }} LIMIT {4000 if year else 40000}", session):
                stamp = row.get("date", {}).get("value", "")
                found_year = int(year) if year else (int(stamp[:4]) if stamp[:4].isdigit() else 0)
                if found_year:
                    rows.append((found_year, won, _qid(row, "award"), _qid(row, "subject"), _qid(row, "who"), _qid(row, "for")))
    entries, order = {}, []
    for found_year, won, award, subject, who, work in rows:
        if not award or not subject:
            continue
        # An acting award sits on the person and names the film; a film award sits on the film.
        primary = work or subject
        people = [subject, who] if work else [who]
        key = (found_year, award, primary)
        if key not in entries:
            entries[key] = {"won": won, "work": primary, "people": []}
            order.append(key)
        entry = entries[key]
        entry["won"] = entry["won"] or won
        for person in people:
            if person and person != primary and person not in entry["people"]:
                entry["people"].append(person)
    works = list(dict.fromkeys(entry["work"] for entry in entries.values()))
    ids = {}
    for start in range(0, len(works), 150):
        part = " ".join(f"wd:{qid}" for qid in works[start:start + 150])
        optional = " ".join(f"OPTIONAL {{ ?work wdt:{prop} ?{name} }}" for prop, name in WORK_IDS.items())
        for row in _sparql(f"SELECT ?work ?{' ?'.join(WORK_IDS.values())} WHERE {{ VALUES ?work {{ {part} }} {optional} }}", session):
            slot = ids.setdefault(_qid(row, "work"), {})
            for name in WORK_IDS.values():
                value = row.get(name, {}).get("value")
                if value and name not in slot:
                    slot[name] = value
    used = list(dict.fromkeys(key[1] for key in order))
    labels = _labels(list(dict.fromkeys([body, *used, *works, *[person for entry in entries.values() for person in entry["people"]]])), session)
    blank = {"en": "", "zh-hant": "", "zh-hans": ""}
    body_labels = labels.get(body) or {**blank, "en": body}
    years = {}
    for found_year in sorted({key[0] for key in order}):
        out = []
        for award in used:
            listed = []
            for key in order:
                if key[0] != found_year or key[1] != award:
                    continue
                entry = entries[key]
                name = labels.get(entry["work"]) or blank
                if not (name.get("en") or name.get("zh-hant")):
                    continue
                listed.append({"won": entry["won"], "work": {"id": entry["work"], "name": name, **ids.get(entry["work"], {})},
                               "people": [labels[person] for person in entry["people"][:6]
                                          if labels.get(person, {}).get("en") or labels.get(person, {}).get("zh-hant")]})
            listed.sort(key=lambda item: (not item["won"], item["work"]["name"].get("en", "")))
            if listed:
                out.append({"id": award, "name": labels.get(award) or {**blank, "en": award}, "entries": listed})
        out.sort(key=lambda category: category["name"].get("en", ""))
        if out:
            years[found_year] = {"body": {"id": body, **body_labels}, "year": found_year, "categories": out}
    return {"body": body_labels, "categories": categories, "years": years}
