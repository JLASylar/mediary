"""Background lookups for the reception board (Wikidata, Steam)."""

from celery import shared_task

from mediary_acclaim import service


@shared_task(name="Mediary acclaim lookup", ignore_result=True)
def lookup_title(source, media_type, media_id):
    """Look one catalogue title up; the detail page is polling for the answer."""
    if not service.enabled():
        return "disabled"
    return service.run_title(source, media_type, media_id)


@shared_task(name="Mediary acclaim music lookup", ignore_result=True)
def lookup_music(cache_name, ids, title, year=None):
    """Look a music artist, album or track up."""
    if not service.enabled():
        return "disabled"
    return service.run_music(cache_name, ids, title, year)


@shared_task(name="Mediary award edition lookup", ignore_result=True)
def lookup_edition(award, year):
    """Read one year of an awards body from Wikidata (the edition page polls for it)."""
    if not service.enabled():
        return "disabled"
    return service.run_edition(award, year)


@shared_task(name="Mediary title art warm", ignore_result=True)
def warm_title_art(media_type, media_id):
    """Fetch a film's or series' artwork (its logo among it) so Home can show the title's lettering."""
    from app.providers import tmdb

    tmdb.carousel_media(media_type, media_id)


@shared_task(name="Mediary title art tone", ignore_result=True)
def measure_title_art(url):
    """Measure once whether a title's lettering is too dark to show on the dark stage as drawn."""
    from api.fork_views_title_art import measure

    measure(url)
