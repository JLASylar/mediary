# FORK (Mediary): a title's own lettering (its logo) for places that show the
# title large, such as the Home stage.
"""Title lettering for a handful of catalogue titles.

Read from what is already stored: a film's or series' logo comes from the
cached detail-page artwork (TMDB), a game's from its artwork row (Steam,
SteamGridDB …). Nothing is fetched while the page waits; a film or series that
has not been looked up yet is queued and reported as pending.
"""

import hashlib

from django.core.cache import cache
from django.utils import translation
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import views as drf_views
from rest_framework.response import Response

from app.image_cache import rewrite_image_url
from app.models import GameArtwork, MediaTypes, Sources
from app.providers import tmdb

MAX_ITEMS = 24
QUEUED_FOR = 10 * 60
TONE_KEPT_FOR = 90 * 24 * 60 * 60
# Mean brightness (0 to 1) of the lettering below which it is lost on a dark page.
DARK_BELOW = 0.3
TMDB_TYPES = {
    MediaTypes.MOVIE.value: MediaTypes.MOVIE.value,
    MediaTypes.TV.value: MediaTypes.TV.value,
    # A season carries its series' lettering.
    MediaTypes.SEASON.value: MediaTypes.TV.value,
}


def _queue(media_type, media_id):
    """Ask a worker for the artwork once; repeat visits do not queue it again."""
    if not cache.add(f"mediary-title-art-queued-{media_type}-{media_id}", 1, QUEUED_FOR):
        return
    from mediary_acclaim.tasks import warm_title_art

    warm_title_art.delay(media_type, str(media_id))


DARK, BOXED = 1, 2
# Share of the picture that is solid above which it is a panel with the title
# printed on it, not lettering that can sit on the page.
BOXED_ABOVE = 0.82


def tone_key(url):
    """Cache key of what the lettering at ``url`` looks like."""
    return "mediary-title-art-look-" + hashlib.sha1(url.encode()).hexdigest()  # noqa: S324


def look(url):
    """Return what is known of the picture (``DARK`` and ``BOXED`` bits), measured once by a worker.

    Until the measurement is in, the answer is 0 and the lettering is shown as
    drawn.
    """
    known = cache.get(tone_key(url))
    if known is None:
        if cache.add(tone_key(url) + "-queued", 1, QUEUED_FOR):
            from mediary_acclaim.tasks import measure_title_art

            measure_title_art.delay(url)
        return 0
    return int(known)


def is_dark(url):
    """Whether lettering is too dark for a dark page."""
    return bool(look(url) & DARK)


def is_boxed(url):
    """Whether the picture is a solid panel rather than lettering."""
    return bool(look(url) & BOXED)


def lettering(urls):
    """Drop the pictures known to be solid panels, keeping the order."""
    return [url for url in urls if url and not is_boxed(url)]


def measure(url):
    """Store whether the picture at ``url`` is mostly dark, and whether it is a solid panel."""
    import io

    import requests
    from PIL import Image

    from app.image_cache import is_approved_url

    if not is_approved_url(url):
        return 0
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        image = Image.open(io.BytesIO(response.content)).convert("RGBA")
    except (requests.RequestException, OSError):
        # Not readable as a picture (a vector logo, a missing file): shown as
        # drawn, and asked again another day.
        cache.set(tone_key(url), 0, 24 * 60 * 60)
        return 0
    image.thumbnail((64, 64))
    total = weight = 0.0
    pixels = list(image.getdata())
    for red, green, blue, alpha in pixels:
        opacity = alpha / 255
        total += opacity * (0.2126 * red + 0.7152 * green + 0.0722 * blue) / 255
        weight += opacity
    found = 0
    if weight > 0 and total / weight < DARK_BELOW:
        found |= DARK
    if pixels and weight / len(pixels) > BOXED_ABOVE:
        found |= BOXED
    cache.set(tone_key(url), found, TONE_KEPT_FOR)
    return found


def title_art(media_type, source, media_id, language=None):
    """Return ``(url or None, pending)`` for one title, from stored data only."""
    if source == Sources.IGDB.value and media_type == MediaTypes.GAME.value:
        logo = (
            GameArtwork.objects.filter(source=source, media_id=str(media_id))
            .exclude(logo_url="")
            .values_list("logo_url", flat=True)
            .first()
        )
        return (logo if logo and not is_boxed(logo) else None), False
    if source == Sources.TMDB.value and media_type in TMDB_TYPES:
        lookup_type = TMDB_TYPES[media_type]
        data = tmdb.peek_carousel_media(lookup_type, media_id)
        if data is None:
            _queue(lookup_type, media_id)
            return None, True
        paths = tmdb.order_logos(data, language)  # panels already left out
        if not paths:
            return None, False
        return tmdb.get_carousel_image_url(paths[0], size="w500"), False
    return None, False


class TitleArtView(drf_views.APIView):
    """Lettering for up to 24 titles, each given as ``media_type/source/media_id``."""

    @extend_schema(
        operation_id="getTitleArt",
        parameters=[OpenApiParameter(name="item", type=str, location=OpenApiParameter.QUERY, many=True)],
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        """Return ``{"art": {key: {"url", "dark"}}, "pending": [key]}``; a title without lettering is left out."""
        language = translation.get_language()
        art, pending = {}, []
        for raw in request.query_params.getlist("item")[:MAX_ITEMS]:
            parts = str(raw).split("/")
            if len(parts) != 3 or not all(parts):  # noqa: PLR2004
                continue
            media_type, source, media_id = parts
            url, waiting = title_art(media_type, source, media_id, language)
            key = f"{media_type}:{source}:{media_id}"
            if url:
                art[key] = {"url": rewrite_image_url(url), "dark": is_dark(url)}
            elif waiting:
                pending.append(key)
        return Response({"art": art, "pending": pending})
