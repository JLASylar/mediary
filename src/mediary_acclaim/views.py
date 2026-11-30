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
    if board["count"] < 2 and not awards["total"]:  # noqa: PLR2004
        return HttpResponse("")
    return render(request, "mediary_acclaim/section.html", {
        "board": board, "awards": awards, "wikidata_id": data.get("wikidata_id"),
    })
