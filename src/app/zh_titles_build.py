"""Build /floppy/db/zh-titles.json (Mediary).

Run:  docker exec floppy python manage.py shell -c "from app import zh_titles_build as b; b.main()"
Options via env: ZH_ONLY=tmdb,igdb,bgg (default all)  ZH_REFRESH=1 (re-query entries that already exist).

Sources (official names first):
  tmdb movie/tv : /{movie|tv}/{id}/translations  hans = zh-CN, zh-SG   hant = zh-HK, zh-TW
  igdb game     : Steam store appdetails l=schinese / l=tchinese (official store names, CJK only), then IGDB
                  alternative_names whose comment mentions Chinese, then game_localizations
  bgg boardgame : BoardGameGeek alternate names containing CJK, split into hans / hant with OpenCC
Never touches Floppy's own title columns. Writes atomically; keeps entries it did not re-query.
"""
import json
import os
import re
import time

import requests

PATH = os.environ.get("ZH_TITLES_PATH", "/floppy/db/zh-titles.json")
CJK = re.compile(r"[㐀-鿿豈-﫿]")
UA = {"User-Agent": "Mozilla/5.0 (Mediary zh-titles)"}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def _cc():
    try:
        import opencc
        return opencc.OpenCC("t2s"), opencc.OpenCC("s2t")
    except Exception:  # noqa: BLE001
        return None, None


T2S, S2T = _cc()


def split_script(name):
    """Return ('hans'|'hant'|'both', name) for a CJK name."""
    if not T2S:
        return "both", name
    simp, trad = T2S.convert(name), S2T.convert(name)
    if simp == name and trad != name:
        return "hans", name
    if trad == name and simp != name:
        return "hant", name
    return "both", name


def put(entry, script, name):
    name = (name or "").strip()
    if not name or not CJK.search(name):
        return
    if script == "both":
        entry.setdefault("hans", name)
        entry.setdefault("hant", name)
    else:
        entry.setdefault(script, name)


def tmdb(items, data, refresh):
    from app.providers import credentials
    key = credentials.get("tmdb", "api_key")
    s = requests.Session()
    n = hit = 0
    for media_type, media_id in items:
        k = "tmdb|%s|%s" % (media_type, media_id)
        if k in data and not refresh:
            continue
        kind = "movie" if media_type == "movie" else "tv"
        try:
            r = s.get("https://api.themoviedb.org/3/%s/%s/translations" % (kind, media_id),
                      params={"api_key": key}, timeout=20)
            if r.status_code == 429:
                time.sleep(5)
                continue
            tr = r.json().get("translations", []) if r.ok else []
        except requests.RequestException:
            continue
        by = {(t.get("iso_639_1"), t.get("iso_3166_1")): (t.get("data") or {}) for t in tr}
        entry = {}
        for script, regions in (("hans", ("CN", "SG")), ("hant", ("HK", "TW"))):
            for reg in regions:
                d = by.get(("zh", reg)) or {}
                name = d.get("title") or d.get("name")
                if name and CJK.search(name):
                    entry[script] = name.strip()
                    break
        n += 1
        if entry:
            data[k] = entry
            hit += 1
        time.sleep(0.05)
    log("tmdb queried", n, "with chinese", hit)


def igdb_items(items, data, refresh):
    from app.providers import credentials, igdb
    todo = [mid for (_mt, mid) in items if refresh or "igdb|game|%s" % mid not in data]
    if not todo:
        log("igdb nothing to do")
        return
    token = igdb.get_access_token()
    cid = credentials.get("igdb", "client_id")
    h = {"Client-ID": cid, "Authorization": "Bearer %s" % token}
    meta = {}
    for i in range(0, len(todo), 200):
        ids = ",".join(str(int(x)) for x in todo[i:i + 200] if str(x).isdigit())
        body = ("fields id,name,alternative_names.name,alternative_names.comment,game_localizations.name,"
                "game_localizations.region.identifier,game_localizations.region.name,external_games.uid,"
                "external_games.category,external_games.external_game_source; where id = (%s); limit 500;" % ids)
        try:
            r = requests.post("https://api.igdb.com/v4/games", data=body, headers=h, timeout=30)
            for g in r.json() if r.ok else []:
                meta[str(g["id"])] = g
        except (requests.RequestException, ValueError):
            pass
        time.sleep(0.3)
    log("igdb metadata", len(meta), "of", len(todo))
    st = requests.Session()
    st.headers.update(UA)
    hit = steam_calls = 0
    for mid in todo:
        g = meta.get(str(mid)) or {}
        entry = {}
        steam = [e.get("uid") for e in g.get("external_games") or []
                 if (e.get("external_game_source") == 1 or e.get("category") == 1) and str(e.get("uid", "")).isdigit()]
        if steam:
            appid = steam[0]
            for script, lang in (("hans", "schinese"), ("hant", "tchinese")):
                for attempt in range(3):
                    try:
                        r = st.get("https://store.steampowered.com/api/appdetails",
                                   params={"appids": appid, "l": lang, "filters": "basic"}, timeout=20)
                        steam_calls += 1
                        if r.status_code == 429:
                            time.sleep(60)
                            continue
                        d = (r.json() or {}).get(str(appid)) or {}
                        name = ((d.get("data") or {}).get("name") or "").strip()
                        if name and CJK.search(name):
                            entry[script] = name
                        break
                    except (requests.RequestException, ValueError):
                        time.sleep(5)
                time.sleep(1.6)
        for alt in g.get("alternative_names") or []:
            comment = (alt.get("comment") or "").lower()
            name = alt.get("name") or ""
            if "chinese" not in comment and not CJK.search(name):
                continue
            if "traditional" in comment:
                put(entry, "hant", name)
            elif "simplified" in comment:
                put(entry, "hans", name)
            elif CJK.search(name) and not re.search(r"[぀-ヿ]", name):  # skip Japanese kana titles
                put(entry, *split_script(name))
        for loc in g.get("game_localizations") or []:
            region = json.dumps(loc.get("region") or {}).lower()
            name = loc.get("name") or ""
            if "china" in region or "chinese" in region or '"cn"' in region:
                put(entry, "hans", name)
            elif "taiwan" in region or "hong kong" in region or '"tw"' in region or '"hk"' in region:
                put(entry, "hant", name)
        if entry:
            data["igdb|game|%s" % mid] = entry
            hit += 1
    log("igdb games", len(todo), "with chinese", hit, "steam calls", steam_calls)


def bgg(items, data, refresh):
    from app.providers import credentials
    import xml.etree.ElementTree as ET
    token = credentials.get("bgg", "api_token") if hasattr(credentials, "get") else ""
    todo = [mid for (_mt, mid) in items if refresh or "bgg|boardgame|%s" % mid not in data]
    hit = 0
    for i in range(0, len(todo), 20):
        ids = ",".join(todo[i:i + 20])
        try:
            r = requests.get("https://boardgamegeek.com/xmlapi2/thing", params={"id": ids},
                             headers={**UA, **({"Authorization": "Bearer %s" % token} if token else {})}, timeout=30)
            root = ET.fromstring(r.content) if r.ok else None
        except (requests.RequestException, ET.ParseError):
            root = None
        for it in (root.findall("item") if root is not None else []):
            entry = {}
            for nm in it.findall("name"):
                if nm.get("type") == "alternate":
                    v = nm.get("value") or ""
                    if CJK.search(v) and not re.search(r"[぀-ヿ가-힯]", v):
                        put(entry, *split_script(v))
            if entry:
                data["bgg|boardgame|%s" % it.get("id")] = entry
                hit += 1
        time.sleep(5)
    log("bgg boardgames", len(todo), "with chinese", hit)


def main():
    from app.models import Item
    only = set(filter(None, os.environ.get("ZH_ONLY", "tmdb,igdb,bgg").split(",")))
    refresh = os.environ.get("ZH_REFRESH") == "1"
    try:
        data = json.load(open(PATH, encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    rows = set(Item.objects.filter(media_type__in=["movie", "tv", "anime", "game", "boardgame"])
               .values_list("source", "media_type", "media_id"))
    groups = {}
    for source, media_type, media_id in rows:
        groups.setdefault(source, []).append((media_type, str(media_id)))
    log("items", {k: len(v) for k, v in groups.items()}, "existing entries", len(data))

    def save():
        tmp = PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, PATH)

    if "tmdb" in only:
        tmdb(groups.get("tmdb", []), data, refresh)
        save()
    if "igdb" in only:
        igdb_items([x for x in groups.get("igdb", []) if x[0] == "game"], data, refresh)
        save()
    if "bgg" in only:
        bgg([x for x in groups.get("bgg", []) if x[0] == "boardgame"], data, refresh)
        save()
    log("done, entries", len(data))
