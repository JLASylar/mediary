"""Polite HTTP client for Douban's mobile JSON API (m.douban.com/rexxar).

Douban blocks datacenter IPs on its web pages, but the mobile JSON API answers
when the request carries a mobile Referer. Every request waits until at least
``MEDIARY_DOUBAN_MIN_INTERVAL`` seconds (default 3) have passed since the
previous one, in this process.
"""

import re
import threading
import time

import requests
from django.conf import settings

BASE = "https://m.douban.com/rexxar/api/v2"
USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
)
REFERERS = {
    "movie": "https://m.douban.com/movie/",
    "tv": "https://m.douban.com/movie/",
    "book": "https://m.douban.com/book/",
    "game": "https://m.douban.com/game/",
}
SUBJECT_KINDS = frozenset(REFERERS)
GAME_DATE = re.compile(r"^(?:19|20)\d\d(?:-\d\d){0,2}$")


class DoubanError(Exception):
    """Douban did not answer usefully (network, HTTP or payload error)."""


class DoubanBannedError(DoubanError):
    """Douban says we are rate limited or banned: stop and back off."""


HTTP_OK = 200
HTTP_NOT_FOUND = 404


def min_interval():
    """Seconds to wait between two requests (setting MEDIARY_DOUBAN_MIN_INTERVAL)."""
    return float(getattr(settings, "MEDIARY_DOUBAN_MIN_INTERVAL", 3.0))


class DoubanClient:
    """Throttled GETs against the rexxar API; one instance per refresh run."""

    _lock = threading.Lock()
    _last = 0.0

    def __init__(self, session=None, sleep=time.sleep, clock=time.monotonic, timeout=15):
        """Use an injected session / sleep / clock in tests; real ones otherwise."""
        self.session = session or requests.Session()
        self.sleep = sleep
        self.clock = clock
        self.timeout = timeout
        self.requests_made = 0

    def _wait_turn(self):
        with DoubanClient._lock:
            wait = DoubanClient._last + min_interval() - self.clock()
            if wait > 0:
                self.sleep(wait)
            DoubanClient._last = self.clock()

    def _get(self, path, params, kind):
        self._wait_turn()
        self.requests_made += 1
        try:
            response = self.session.get(
                f"{BASE}{path}",
                params=params,
                headers={
                    "User-Agent": USER_AGENT,
                    "Referer": REFERERS.get(kind, REFERERS["movie"]),
                    "Accept": "application/json",
                },
                timeout=self.timeout,
            )
        except requests.RequestException as error:
            raise DoubanError(type(error).__name__) from error
        if response.status_code in (403, 418, 429):
            msg = f"HTTP {response.status_code}"
            raise DoubanBannedError(msg)
        if response.status_code == HTTP_NOT_FOUND:
            return None
        if response.status_code != HTTP_OK:
            msg = f"HTTP {response.status_code}"
            raise DoubanError(msg)
        try:
            data = response.json()
        except ValueError as error:
            msg = "invalid JSON"
            raise DoubanError(msg) from error
        if not isinstance(data, dict):
            msg = "unexpected payload"
            raise DoubanError(msg)
        if data.get("banned"):
            msg = "banned"
            raise DoubanBannedError(msg)
        # Error envelopes look like {"msg": "...", "code": 1xxx}.
        if data.get("code") and data.get("msg") and "id" not in data:
            msg = f"code {data.get('code')}"
            raise DoubanError(msg)
        return data

    def subject(self, kind, douban_id):
        """Return the subject payload (title, original_title, year, rating …) or None."""
        if kind not in SUBJECT_KINDS or not str(douban_id).isdigit():
            return None
        return self._get(f"/{kind}/{douban_id}", {"for_mobile": "1"}, kind)

    def search(self, query, search_type):
        """Return subject hits ``[{kind, id, title, year, rating}]`` for a query."""
        data = self._get("/search", {"q": query, "type": search_type, "count": "5"}, search_type) or {}
        return parse_search(data)


def parse_search(data):
    """Flatten rexxar search results into subject hits.

    The payload nests hits as ``subjects.items[].target`` (``target_type`` movie,
    tv, book or game); ``contents`` holds forum posts and reviews and is ignored.
    """
    subjects = data.get("subjects") if isinstance(data, dict) else None
    items = subjects.get("items") if isinstance(subjects, dict) else subjects
    hits = []
    for entry in items or []:
        if not isinstance(entry, dict):
            continue
        target = entry.get("target") or {}
        kind = entry.get("target_type") or ""
        douban_id = str(target.get("id") or entry.get("target_id") or "")
        if kind not in SUBJECT_KINDS or not douban_id.isdigit():
            continue
        year, aliases = str(target.get("year") or ""), []
        if kind == "game":
            # A game hit has no year field: its subtitle lists the other names,
            # genres, platforms, studio and, last, the release date.
            parts = [part.strip() for part in str(target.get("card_subtitle") or "").split("/") if part.strip()]
            if parts and GAME_DATE.match(parts[-1]):
                year = year or parts.pop()[:4]
            aliases = parts
        hits.append({
            "kind": kind,
            "id": douban_id,
            "title": str(target.get("title") or ""),
            "year": year,
            "aliases": aliases,
            "rating": target.get("rating") if isinstance(target.get("rating"), dict) else None,
        })
    return hits
