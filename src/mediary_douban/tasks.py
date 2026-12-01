import logging

from celery import shared_task
from django.core.cache import cache

from mediary_douban import service

logger = logging.getLogger(__name__)

LOCK_KEY = "mediary-douban-refresh-lock"
COOLDOWN_KEY = service.COOLDOWN_KEY
COOLDOWN_SECONDS = service.COOLDOWN_SECONDS


@shared_task(name="Mediary Douban refresh")
def refresh_douban(batch_size=15):
    """Slowly match / refresh Douban ratings (≤ 1 request per 3 s; see client)."""
    if not service.enabled():
        return "disabled"
    if cache.get(COOLDOWN_KEY):
        return "cooling down"
    if not cache.add(LOCK_KEY, "1", timeout=60 * 30):
        return "already running"
    try:
        summary = service.refresh_batch(limit=batch_size)
    finally:
        cache.delete(LOCK_KEY)
    if summary["banned"]:
        cache.set(COOLDOWN_KEY, "1", timeout=COOLDOWN_SECONDS)
        logger.warning("Douban asked us to back off; pausing Douban refreshes for 6 hours")
    return summary
