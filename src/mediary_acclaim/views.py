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

    Loaded after the page because a first lookup asks Wikidata (and Steam for
    games); the answer is stored for 30 days. Renders nothing when there is
    neither a second score source nor an award to show.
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
    data = service.load(item, metadata, lookup_type, source, media_id)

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
    # Wikidata was slow or down: show what there is and ask once more in a few seconds.
    retry = request.path + "?retry=1" if data.get("failed") and not request.GET.get("retry") else ""
    if not board["count"] and not awards["total"] and not links and not retry:
        return HttpResponse("")
    return render(request, "mediary_acclaim/section.html", {
        "board": board, "awards": awards, "links": links, "wikidata_id": data.get("wikidata_id"), "retry": retry,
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
    data = service.load_by_ids(f"music:{kind}:{pk}", {k: v for k, v in ids.items() if v},
                               title if kind == "album" else "", "music", year)
    board = service.board(data, {})
    awards = service.awards(data)
    retry = request.path + "?retry=1" if data.get("failed") and not request.GET.get("retry") else ""
    if not board["count"] and not awards["total"] and not retry:
        return HttpResponse("")
    return render(request, "mediary_acclaim/section.html", {
        "board": board, "awards": awards, "links": [], "wikidata_id": data.get("wikidata_id"), "retry": retry,
    })
