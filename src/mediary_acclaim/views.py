import logging

from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from app import detail_builders
from app.models import Item, MediaTypes
from app.providers import rottentomatoes, services
from mediary_acclaim import service

logger = logging.getLogger(__name__)


@require_GET
def fragment(request, source, media_type, media_id):
    """HTMX fragment: the reception board and awards of one title.

    Shows at once what the site already holds. Wikidata (and Steam for games)
    are asked by a worker; until it answers the fragment carries a poller,
    whose requests get 204 while the lookup runs. The answer is stored for 30
    days. Renders nothing when there is nothing to show and nothing pending.
    """
    if not service.enabled():
        return HttpResponse("")
    lookup_type = MediaTypes.TV.value if media_type == MediaTypes.SEASON.value else media_type
    try:
        metadata = services.get_media_metadata(lookup_type, media_id, source)
    except (services.ProviderAPIError, services.ProviderNotConfiguredError):
        metadata = {}
    except Exception:  # noqa: BLE001 - the page itself already reported provider trouble
        logger.warning("Acclaim: no metadata for %s %s", media_type, media_id)
        metadata = {}
    item = Item.objects.filter(media_id=media_id, source=source, media_type=lookup_type).first()
    data, fresh = service.peek(item, lookup_type, source, media_id)
    pending = False
    if not fresh or service.douban_due(item):
        pending = service.queue(service.title_name(source, lookup_type, media_id), "lookup_title",
                                {"source": source, "media_type": lookup_type, "media_id": str(media_id)})
        if not pending:
            data = service.peek(item, lookup_type, source, media_id)[0] or data
    if pending and request.GET.get("poll"):
        return HttpResponse(status=204)  # htmx leaves the page as it is and asks again
    data = data or service.EMPTY

    rt_scores = None
    if lookup_type in rottentomatoes.LINKED_MEDIA_TYPES and metadata:
        try:
            rt_scores = rottentomatoes.media_scores(metadata)
        except Exception:  # noqa: BLE001 - a scrape that fails only leaves two rows out
            rt_scores = None
    douban = None
    try:
        from mediary_douban import lookup as douban_lookup

        douban = douban_lookup.detail_score(item)
    except Exception:  # noqa: BLE001
        douban = None
    builders = {
        "imdb": detail_builders._build_imdb_rating_context,  # noqa: SLF001
        "trakt": detail_builders._build_trakt_popularity_context,  # noqa: SLF001
        "mal": detail_builders._build_mal_rating_context,  # noqa: SLF001
        "opencritic": detail_builders._build_opencritic_context,  # noqa: SLF001
    }
    stored = {}
    for name, build in builders.items():
        try:
            stored[name] = build(item, lookup_type)
        except Exception:  # noqa: BLE001
            stored[name] = None
    board = service.board(data, {"metadata": metadata, "source": source, "rt": rt_scores, "douban": douban, **stored})
    awards = service.awards(data)
    # The links that used to sit behind the hero's link button: each one that
    # belongs to a score row becomes that row's link, the rest are listed below.
    try:
        sections = detail_builders.build_detail_link_sections(
            metadata, media_type, source, source, item=item, viewer=request.user)
    except Exception:  # noqa: BLE001
        sections = []
    links = service.attach_links(board, sections, data)
    if not board["count"] and not awards["total"] and not links and not pending:
        return HttpResponse("")
    return render(request, "mediary_acclaim/section.html", {
        "board": board, "awards": awards, "links": links, "wikidata_id": data.get("wikidata_id"),
        "poll": request.path + "?poll=1" if pending else "",
    })


@require_GET
def music_fragment(request, kind, pk):
    """HTMX fragment: reception and awards of a music artist, album or track."""
    if not service.enabled():
        return HttpResponse("")
    from app.models import Album, Artist, Track

    ids, title, year = {}, "", None
    if kind == "artist":
        row = Artist.objects.filter(pk=pk).first()
        if row:
            ids, title = {"mb_artist": row.musicbrainz_id}, row.name
    elif kind == "album":
        row = Album.objects.filter(pk=pk).first()
        if row:
            ids, title = {"mb_release_group": row.musicbrainz_release_group_id}, row.title
            year = getattr(getattr(row, "release_date", None), "year", None)
    else:
        row = Track.objects.filter(pk=pk).first()
        if row:
            ids, title = {"mb_recording": row.musicbrainz_recording_id}, row.title
    if not row:
        return HttpResponse("")
    name = f"music:{kind}:{pk}"
    data, fresh = service.peek_ids(name)
    pending = False
    if not fresh or service.douban_due(item):
        pending = service.queue(name, "lookup_music", {
            "cache_name": name, "ids": {k: v for k, v in ids.items() if v},
            "title": title if kind == "album" else "", "year": year})
        if not pending:
            data = service.peek_ids(name)[0]
    if pending and request.GET.get("poll"):
        return HttpResponse(status=204)
    data = data or service.EMPTY
    board = service.board(data, {})
    awards = service.awards(data)
    if not board["count"] and not awards["total"] and not pending:
        return HttpResponse("")
    return render(request, "mediary_acclaim/section.html", {
        "board": board, "awards": awards, "links": [], "wikidata_id": data.get("wikidata_id"),
        "poll": request.path + "?poll=1" if pending else "",
    })
