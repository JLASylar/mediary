"""Mediary P5/P6: quick log labels, detail hero + action bar, field labels, credits."""

import json
import re
from datetime import UTC, datetime
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import translation

from app.detail_secondary_props import sidebar_labels
from app.models import Item, MediaTypes, Movie, Sources, Status
from app.templatetags.mediary_tags import is_no_synopsis_text
from mediary_douban import lookup
from mediary_douban.models import DoubanRating

METADATA = {
    "media_id": "238",
    "title": "Test Movie",
    "media_type": MediaTypes.MOVIE.value,
    "source": Sources.TMDB.value,
    "image": "http://example.com/image.jpg",
    "synopsis": "No synopsis available.",
    "genres": [],
    "details": {"release_date": "2020-03-05", "runtime": "2h 6min"},
    "related": {},
}


class DetailPageTests(TestCase):
    def setUp(self):
        lookup.reset_cache()
        self.user = get_user_model().objects.create_user(username="p5", password="pass-12345")
        self.client.login(username="p5", password="pass-12345")
        self.item = Item.objects.create(media_id="238", source=Sources.TMDB.value, media_type=MediaTypes.MOVIE.value,
                                        title="Test Movie", image="http://example.com/image.jpg")
        Movie.objects.create(item=self.item, user=self.user, status=Status.COMPLETED.value, progress=1, score=8,
                             end_date=datetime(2026, 3, 20, 18, 0, tzinfo=UTC))
        self.url = reverse("media_details", kwargs={"source": Sources.TMDB.value, "media_type": MediaTypes.MOVIE.value,
                                                    "media_id": "238", "title": "test-movie"})

    def get(self):
        with patch("app.providers.services.get_media_metadata", return_value=dict(METADATA)):
            return self.client.get(self.url).content.decode()

    def test_hero_backdrop_eyebrow_and_facts(self):
        content = self.get()
        self.assertIn('class="mediary-hero-bg"', content)
        self.assertIn('data-mediary-hero="eyebrow"', content)
        self.assertIn('data-mediary-hero="facts"', content)
        # The hero lists the full facts once: the release date carries the year.
        self.assertRegex(content, r'data-fact="release_date"><dt>[^<]*</dt><dd>[^<]*2020')
        self.assertNotIn("detail-promoted-fact__value", content)
        self.assertRegex(content, r"<dd>\s*2h 6min\s*</dd>")

    def test_action_bar_props(self):
        content = self.get()
        match = re.search(r'<script id="mediary-detail-action-props" type="application/json">(.*?)</script>', content, re.DOTALL)
        self.assertIsNotNone(match)
        props = json.loads(match.group(1))
        self.assertEqual(props["model"]["identity"], {"mediaType": "movie", "source": "tmdb", "mediaId": "238", "seasonNumber": None})
        self.assertTrue(props["model"]["tracked"])
        self.assertEqual(props["model"]["state"]["status"], Status.COMPLETED.value)
        self.assertEqual(props["model"]["state"]["score"], 8.0)
        self.assertFalse(props["model"]["canIncrease"])  # a movie has no +1
        self.assertIn("data-detail-action-bar-root", content)

    def test_douban_chip_only_with_a_cached_score(self):
        self.assertNotIn("data-mediary-douban-score", self.get())
        DoubanRating.objects.create(item=self.item, douban_id="1292052", kind="movie", rating=9.1, rating_count=50)
        content = self.get()
        self.assertIn("data-mediary-douban-score", content)
        self.assertIn("https://movie.douban.com/subject/1292052/", content)

    @override_settings(MEDIARY_DOUBAN=False)
    def test_douban_off_shows_nothing(self):
        DoubanRating.objects.create(item=self.item, douban_id="1292052", kind="movie", rating=9.1, rating_count=50)
        self.assertNotIn("data-mediary-douban-score", self.get())

    def test_credits_are_a_page_not_a_line_under_every_page(self):
        content = self.get()
        self.assertNotIn('data-mediary-credits="footer"', content)
        self.assertIn(reverse("mediary_thanks"), content)


class CreditsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="p6", password="pass-12345")
        self.client.login(username="p6", password="pass-12345")

    @override_settings(MEDIARY_SOURCE_URL="https://example.org/mediary")
    def test_about_page_credits_and_source_setting(self):
        content = self.client.get(reverse("about")).content.decode()
        self.assertIn('data-mediary-credits="about"', content)
        self.assertIn('href="https://example.org/mediary"', content)
        self.assertIn("AGPL-3.0", content)


class ThanksPageTests(TestCase):
    @override_settings(MEDIARY_SOURCE_URL="https://example.org/mediary")
    def test_open_to_signed_out_visitors_with_upstream_and_source(self):
        response = self.client.get(reverse("mediary_thanks"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn('data-mediary-credits="thanks"', content)
        self.assertIn("https://github.com/dannyvfilms/Floppy", content)
        self.assertIn("https://github.com/FuzzyGrim/Yamtrack", content)
        self.assertIn('href="https://example.org/mediary"', content)
        self.assertIn("AGPL-3.0", content)


class LabelTests(TestCase):
    def test_detail_field_labels_are_translated(self):
        with translation.override("zh-hans"):
            fields = sidebar_labels()["fields"]
        self.assertEqual(fields["release_date"], "上映日期")
        self.assertEqual(fields["runtime"], "片长")

    def test_no_synopsis_placeholder(self):
        self.assertTrue(is_no_synopsis_text("No synopsis available"))
        self.assertTrue(is_no_synopsis_text(" No synopsis available. "))
        self.assertFalse(is_no_synopsis_text("A real synopsis."))

    def test_topnav_carries_quick_log(self):
        from django.test import RequestFactory

        from app.topnav_model import topnav_model

        user = get_user_model().objects.create_user(username="nav", password="pass-12345")
        request = RequestFactory().get("/")
        request.user = user
        with translation.override("zh-hans"):
            model = topnav_model(request, user, "movie", {"suggestionsUrl": "/search/suggestions"})
        self.assertEqual(model["labels"]["quickLog"], "记一笔")
        self.assertEqual(model["quickLog"]["title"], "记一笔")
        self.assertIn("plus", model["icons"])
        self.assertEqual(set(model["quickLog"]["status"]), {"In progress", "Planning", "Completed", "Paused", "Dropped"})


class SeasonsBelongToTheirSeriesTests(TestCase):
    """Under Mediary a season is not a media type of its own."""

    def test_seasons_are_listed_only_when_the_setting_asks(self):
        from django.contrib.auth import get_user_model
        from django.test import override_settings

        from app.models import MediaTypes

        user = get_user_model().objects.create_user(username="season-menu", password="pass-12345")
        self.assertTrue(user.season_enabled)
        with override_settings(MEDIARY_SEASON_TYPE=False):
            self.assertFalse(user.seasons_listed)
            self.assertNotIn(MediaTypes.SEASON.value, user.get_enabled_media_types())
            self.assertNotIn(MediaTypes.SEASON.value, user.get_sidebar_media_types())
            self.assertNotIn(MediaTypes.SEASON.value, user.get_active_media_types())
            self.assertIn(MediaTypes.TV.value, user.get_enabled_media_types())
        with override_settings(MEDIARY_SEASON_TYPE=True):
            self.assertIn(MediaTypes.SEASON.value, user.get_enabled_media_types())
