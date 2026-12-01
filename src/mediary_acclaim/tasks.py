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
