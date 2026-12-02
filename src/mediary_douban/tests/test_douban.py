"""Douban provider: matching, throttling, refresh bookkeeping and display. No live HTTP."""

from datetime import UTC, datetime, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.template import Context, Template
from django.test import TestCase, override_settings
from django.utils import timezone

from app.models import Item, MediaTypes, Movie, Sources, Status
from mediary_douban import lookup, service, tasks
from mediary_douban.client import (
    DoubanBannedError,
    DoubanClient,
    DoubanError,
    parse_search,
)
from mediary_douban.matcher import match_item, normalise, rating_of
from mediary_douban.models import DoubanRating

SEARCH_PAYLOAD = {
    "banned": "",
    "contents": {"items": [{"target_type": "topic", "target": {"id": None, "title": "a forum post"}}]},
    "subjects": {"items": [
        {"target_type": "movie", "target_id": "1292052", "layout": "subject",
         "target": {"id": "1292052", "title": "肖申克的救赎", "year": "1994",
                    "rating": {"count": 3369020, "max": 10, "star_count": 5.0, "value": 9.7}}},
        {"target_type": "tv", "target": {"id": "2373195", "title": "绝命毒师 第一季", "year": "2008",
                                         "rating": {"count": 397217, "max": 10, "value": 9.2}}},
    ]},
}


class FakeResponse:
    def __init__(self, payload, status=200):
        """Hold a canned payload."""
        self.payload = payload
        self.status_code = status

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, responses):
        """Answer with these responses in order."""
        self.responses = list(responses)
        self.calls = []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append((url, dict(params or {}), dict(headers or {})))
        return self.responses.pop(0)


class FakeClient:
    """Answers search / subject from dicts and records calls."""

    def __init__(self, searches=None, subjects=None):
        """Map queries / ids to payloads."""
        self.searches = searches or {}
        self.subjects = subjects or {}
        self.calls = []

    def search(self, query, search_type):
        self.calls.append(("search", query, search_type))
        return parse_search(self.searches.get(query, {}))

    def subject(self, kind, douban_id):
        self.calls.append(("subject", kind, douban_id))
        return self.subjects.get(douban_id)


def make_item(**fields):
    defaults = {
        "media_id": "278", "source": Sources.TMDB.value, "media_type": MediaTypes.MOVIE.value,
        "title": "The Shawshank Redemption", "image": "http://example.com/p.jpg",
        "release_datetime": datetime(1994, 9, 23, tzinfo=UTC),
    }
    defaults.update(fields)
    return Item.objects.create(**defaults)


class ParseAndNormaliseTests(TestCase):
    def test_parse_search_keeps_subjects_only(self):
        hits = parse_search(SEARCH_PAYLOAD)
        self.assertEqual([hit["id"] for hit in hits], ["1292052", "2373195"])
        self.assertEqual(hits[1]["kind"], "tv")

    def test_normalise_ignores_case_punctuation_and_season(self):
        self.assertEqual(normalise("Breaking Bad: Season 1"), normalise("breaking bad"))
        self.assertEqual(normalise("绝命毒师 第一季"), normalise("绝命毒师"))

    def test_rating_of_handles_missing_and_scales(self):
        self.assertEqual(rating_of({"rating": {"value": 9.7, "max": 10, "count": 5}}), (9.7, 5))
        self.assertEqual(rating_of({"rating": {"value": 0, "max": 10, "count": 0}}), (None, None))
        self.assertEqual(rating_of({"rating": {"value": 4, "max": 5, "count": 3}}), (8.0, 3))
        self.assertEqual(rating_of({"rating": None}), (None, None))


class MatcherTests(TestCase):
    def test_imdb_id_match_uses_search_hit_without_subject_fetch(self):
        item = make_item(provider_external_ids={"imdb_id": "tt0111161"})
        client = FakeClient(searches={"tt0111161": {"subjects": {"items": [SEARCH_PAYLOAD["subjects"]["items"][0]]}}})
        found = match_item(item, client)
        self.assertEqual((found.douban_id, found.rating, found.rating_count), ("1292052", 9.7, 3369020))
        self.assertEqual((found.zh_title, found.matched_by), ("肖申克的救赎", "imdb"))
        self.assertEqual([call[0] for call in client.calls], ["search"])

    def test_title_and_year_match_confirms_with_subject_original_title(self):
        item = make_item(media_id="1396", media_type=MediaTypes.TV.value, title="Breaking Bad",
                         release_datetime=datetime(2008, 1, 20, tzinfo=UTC))
        client = FakeClient(
            searches={"Breaking Bad": SEARCH_PAYLOAD},
            subjects={"2373195": {"id": "2373195", "title": "绝命毒师 第一季", "original_title": "Breaking Bad Season 1",
                                  "year": "2008", "rating": {"value": 9.2, "max": 10, "count": 397217}}},
        )
        found = match_item(item, client)
        self.assertEqual(found.douban_id, "2373195")
        self.assertEqual(found.kind, "tv")
        self.assertEqual(found.zh_title, "绝命毒师")
        self.assertEqual(found.matched_by, "title_year")

    def test_wrong_year_is_rejected(self):
        item = make_item(title="肖申克的救赎", release_datetime=datetime(2015, 1, 1, tzinfo=UTC))
        client = FakeClient(searches={"肖申克的救赎": SEARCH_PAYLOAD})
        self.assertIsNone(match_item(item, client))

    def test_different_title_is_not_accepted(self):
        item = make_item(title="Something Else", release_datetime=datetime(1994, 1, 1, tzinfo=UTC))
        client = FakeClient(searches={"Something Else": SEARCH_PAYLOAD},
                            subjects={"1292052": {"title": "肖申克的救赎", "original_title": "The Shawshank Redemption"}})
        self.assertIsNone(match_item(item, client))

    def test_unsupported_media_type(self):
        item = make_item(media_type=MediaTypes.MUSIC.value)
        self.assertIsNone(match_item(item, FakeClient()))


class ClientTests(TestCase):
    @override_settings(MEDIARY_DOUBAN_MIN_INTERVAL=3.0)
    def test_requests_are_spaced_and_carry_referer(self):
        clock = {"now": 1000.0}
        slept = []

        def sleep(seconds):
            slept.append(seconds)
            clock["now"] += seconds

        DoubanClient._last = 0.0
        session = FakeSession([FakeResponse(SEARCH_PAYLOAD), FakeResponse({"id": "1", "title": "x"})])
        client = DoubanClient(session=session, sleep=sleep, clock=lambda: clock["now"])
        client.search("x", "movie")
        client.subject("movie", "1")
        self.assertEqual(slept, [3.0])
        self.assertTrue(all(call[2]["Referer"].startswith("https://m.douban.com/") for call in session.calls))
        self.assertEqual(session.calls[1][1], {"for_mobile": "1"})

    def test_banned_field_and_http_errors(self):
        DoubanClient._last = 0.0
        quick = {"sleep": lambda _s: None}
        with override_settings(MEDIARY_DOUBAN_MIN_INTERVAL=0):
            with self.assertRaises(DoubanBannedError):
                DoubanClient(session=FakeSession([FakeResponse({"banned": "yes"})]), **quick).search("x", "movie")
            with self.assertRaises(DoubanBannedError):
                DoubanClient(session=FakeSession([FakeResponse({}, 429)]), **quick).search("x", "movie")
            with self.assertRaises(DoubanError):
                DoubanClient(session=FakeSession([FakeResponse({}, 500)]), **quick).search("x", "movie")
            self.assertIsNone(DoubanClient(session=FakeSession([FakeResponse({}, 404)]), **quick).subject("movie", "1"))


class RefreshTests(TestCase):
    def setUp(self):
        cache.clear()
        lookup.reset_cache()
        self.user = get_user_model().objects.create_user(username="douban", password="pass-12345")
        self.item = make_item(provider_external_ids={"imdb_id": "tt0111161"})
        Movie.objects.create(item=self.item, user=self.user, status=Status.COMPLETED.value, progress=1)
        self.untracked = make_item(media_id="999", title="Nobody tracks this")

    def client_with_match(self):
        return FakeClient(searches={"tt0111161": {"subjects": {"items": [SEARCH_PAYLOAD["subjects"]["items"][0]]}}},
                          subjects={"1292052": {"id": "1292052", "title": "肖申克的救赎",
                                                "rating": {"value": 9.6, "max": 10, "count": 100}}})

    def test_batch_matches_tracked_items_only_and_waits_a_week(self):
        summary = service.refresh_batch(limit=10, client=self.client_with_match())
        self.assertEqual(summary["matched"], 1)
        row = DoubanRating.objects.get(item=self.item)
        self.assertEqual((row.douban_id, row.rating, row.zh_title), ("1292052", 9.7, "肖申克的救赎"))
        self.assertFalse(DoubanRating.objects.filter(item=self.untracked).exists())
        self.assertEqual(service.due_items(10), [])
        row.checked_at = timezone.now() - timedelta(days=8)
        row.save()
        self.assertEqual(service.due_items(10), [self.item])
        service.refresh_batch(limit=10, client=self.client_with_match())
        row.refresh_from_db()
        self.assertEqual(row.rating, 9.6)  # known subject is re-read directly

    def test_errors_back_off_and_ban_stops_the_task(self):
        failing = mock.Mock()
        failing.search.side_effect = DoubanError("HTTP 500")
        service.refresh_batch(limit=10, client=failing)
        row = DoubanRating.objects.get(item=self.item)
        self.assertEqual(row.failed_count, 1)
        self.assertEqual(service.due_items(10), [])  # backing off for two hours
        banned = mock.Mock()
        banned.search.side_effect = DoubanBannedError("banned")
        row.checked_at = timezone.now() - timedelta(days=1)
        row.save()
        with mock.patch("mediary_douban.service.DoubanClient", return_value=banned):
            summary = tasks.refresh_douban(batch_size=5)
        self.assertTrue(summary["banned"])
        self.assertEqual(tasks.refresh_douban(batch_size=5), "cooling down")

    @override_settings(MEDIARY_DOUBAN=False)
    def test_disabled_does_nothing(self):
        self.assertEqual(tasks.refresh_douban(), "disabled")
        DoubanRating.objects.create(item=self.item, douban_id="1", rating=8.0, rating_count=3, zh_title="甲")
        lookup.reset_cache()
        self.assertIsNone(lookup.detail_score(self.item))
        self.assertIsNone(lookup.zh_title(self.item.source, self.item.media_type, self.item.media_id))


class DisplayTests(TestCase):
    def setUp(self):
        lookup.reset_cache()
        self.item = make_item()

    def render(self, item):
        return Template("{% load mediary_douban %}{% douban_score item as s %}"
                        "{% include 'mediary_douban/score_chip.html' with douban_score=s %}").render(Context({"item": item}))

    def test_chip_renders_cached_score(self):
        DoubanRating.objects.create(item=self.item, douban_id="1292052", kind="movie", rating=9.7, rating_count=1200)
        html = self.render(self.item)
        self.assertIn("data-mediary-douban-score", html)
        self.assertIn("9.7", html)
        self.assertIn("https://movie.douban.com/subject/1292052/", html)

    def test_nothing_when_unmatched_missing_or_failing(self):
        self.assertNotIn("data-mediary-douban-score", self.render(self.item))
        DoubanRating.objects.create(item=self.item, douban_id="", rating=None)
        self.assertNotIn("data-mediary-douban-score", self.render(self.item))
        self.assertNotIn("data-mediary-douban-score", self.render(None))
        with mock.patch("mediary_douban.lookup.detail_score", side_effect=RuntimeError("boom")):
            self.assertNotIn("data-mediary-douban-score", self.render(self.item))

    def test_zh_title_is_a_fallback_source(self):
        from django.utils import translation

        from app import zh_titles

        DoubanRating.objects.create(item=self.item, douban_id="1292052", rating=9.7, zh_title="肖申克的救赎")
        lookup.reset_cache()
        with translation.override("zh-hans"), mock.patch.object(zh_titles, "_load", return_value={}):
            self.assertEqual(zh_titles.lookup(self.item.source, self.item.media_type, self.item.media_id), "肖申克的救赎")
        with translation.override("en"):
            self.assertIsNone(zh_titles.lookup(self.item.source, self.item.media_type, self.item.media_id))

    @override_settings(MEDIARY_DOUBAN_CARD_BADGE=True)
    def test_card_badge(self):
        from app.media_card_model import _douban_chip

        self.assertIsNone(_douban_chip(self.item))
        DoubanRating.objects.create(item=self.item, douban_id="1", rating=8.04, rating_count=10)
        lookup.reset_cache()
        self.assertIn("8.0", _douban_chip(self.item)["text"])


GAME_PAYLOAD = {"subjects": {"items": [
    {"target_type": "game", "target": {
        "id": "21355730", "title": "巫师3：狂猎 The Witcher 3: Wild Hunt",
        "card_subtitle": "The Witcher III: Wild Hunt/猎魔人3：狂猎/巫师3/角色扮演/PC/CD Projekt RED Sp. z o.o./2015-05-19",
        "rating": {"count": 44280, "max": 10, "value": 9.5}}},
    {"target_type": "game", "target": {
        "id": "26682759", "title": "巫师3：狂猎 血与酒 The Witcher 3: Wild Hunt - Blood and Wine",
        "card_subtitle": "角色扮演/PC/2016-05-31", "rating": {"count": 13937, "max": 10, "value": 9.7}}},
]}}


@override_settings(MEDIARY_DOUBAN=True)
class GameMatchTests(TestCase):
    """Douban writes a game's two names as one title and its year in the subtitle."""

    def game(self, **fields):
        return make_item(media_id="292030", source=Sources.IGDB.value, media_type=MediaTypes.GAME.value,
                         title="The Witcher 3: Wild Hunt", release_datetime=datetime(2015, 5, 19, tzinfo=UTC), **fields)

    def test_year_and_aliases_come_from_the_subtitle(self):
        hit = parse_search(GAME_PAYLOAD)[0]
        self.assertEqual(hit["year"], "2015")
        self.assertIn("猎魔人3：狂猎", hit["aliases"])
        self.assertNotIn("2015-05-19", hit["aliases"])

    def test_the_latin_half_of_the_title_matches(self):
        client = FakeClient(searches={"The Witcher 3: Wild Hunt": GAME_PAYLOAD})
        match = match_item(self.game(), client)
        self.assertEqual((match.douban_id, match.kind, match.rating), ("21355730", "game", 9.5))
        self.assertEqual([call[0] for call in client.calls], ["search"])

    def test_an_expansion_is_not_the_game(self):
        only_dlc = {"subjects": {"items": [GAME_PAYLOAD["subjects"]["items"][1]]}}
        self.assertIsNone(match_item(self.game(), FakeClient(searches={"The Witcher 3: Wild Hunt": only_dlc})))

    def test_a_film_is_not_matched_through_its_subtitle(self):
        payload = {"subjects": {"items": [{"target_type": "movie", "target": {
            "id": "1", "title": "别的片子", "year": "1994", "card_subtitle": "The Shawshank Redemption/剧情"}}]}}
        client = FakeClient(searches={"The Shawshank Redemption": payload}, subjects={"1": {"id": "1", "title": "别的片子"}})
        self.assertIsNone(match_item(make_item(media_id="5"), client))


@override_settings(MEDIARY_DOUBAN=True)
class OnDemandTests(TestCase):
    def setUp(self):
        cache.clear()
        self.item = make_item(provider_external_ids={"imdb_id": "tt0111161"})
        self.found = FakeClient(searches={"tt0111161": {"subjects": {"items": [SEARCH_PAYLOAD["subjects"]["items"][0]]}}})

    def test_an_unchecked_item_is_looked_up_once(self):
        self.assertTrue(service.due_now(self.item))
        row = service.refresh_now(self.item, self.found)
        self.assertEqual(row.douban_id, "1292052")
        self.assertFalse(service.due_now(self.item))
        self.assertIsNone(service.refresh_now(self.item, self.found))
        self.assertEqual(len(self.found.calls), 1)

    def test_a_ban_starts_the_cooldown_and_never_raises(self):
        client = mock.Mock()
        client.search.side_effect = DoubanBannedError("HTTP 403")
        self.assertIsNone(service.refresh_now(self.item, client))
        self.assertTrue(cache.get(service.COOLDOWN_KEY))
        self.assertFalse(service.due_now(make_item(media_id="6")))

    def test_the_pause_starts_short_and_grows(self):
        cache.delete(service.COOLDOWN_LEVEL_KEY)
        self.assertEqual(service.pause(), 30 * 60)
        self.assertEqual(service.pause(), 60 * 60)
        for _again in range(6):
            longest = service.pause()
        self.assertEqual(longest, service.COOLDOWN_SECONDS)
        service.resumed()
        self.assertEqual(service.pause(), 30 * 60)
        cache.delete(service.COOLDOWN_KEY)
        cache.delete(service.COOLDOWN_LEVEL_KEY)

    def test_films_are_checked_before_games(self):
        user = get_user_model().objects.create_user(username="order", password="pass-12345")
        from app.models import Game

        game = make_item(media_id="1", source=Sources.IGDB.value, media_type=MediaTypes.GAME.value, title="A game")
        film = make_item(media_id="2", title="A film")
        Game.objects.create(item=game, user=user, status=Status.COMPLETED.value)
        Movie.objects.create(item=film, user=user, status=Status.COMPLETED.value, progress=1)
        self.assertLess(game.pk, film.pk)
        self.assertEqual(service.due_items(2), [film, game])
