# FORK (Mediary): title lettering for the Home stage.
import io
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from PIL import Image
from rest_framework.test import APITestCase

from api import fork_views_title_art as title_art
from app.models import GameArtwork


def _png(colour, solid=False):
    """A picture of lettering: a band of ``colour`` on a clear ground, or a solid panel."""
    out = io.BytesIO()
    image = Image.new("RGBA", (40, 20), colour if solid else (0, 0, 0, 0))
    if not solid:
        image.paste(colour, (4, 6, 36, 14))
    image.save(out, "PNG")
    return out.getvalue()


class TitleArtTests(APITestCase):
    """Lettering comes from what is stored; nothing is fetched while the page waits."""

    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(username="art-user")
        self.client.force_authenticate(self.user)

    def get(self, *items):
        return self.client.get("/api/v1/title-art/", {"item": list(items)})

    @mock.patch("mediary_acclaim.tasks.measure_title_art.delay")
    def test_a_game_uses_its_stored_logo(self, measure):
        GameArtwork.objects.create(source="igdb", media_id="7", logo_url="https://cdn.cloudflare.steamstatic.com/steam/apps/1/logo.png", logo_provider="steam")
        GameArtwork.objects.create(source="igdb", media_id="8")
        body = self.get("game/igdb/7", "game/igdb/8", "game/igdb/9").json()
        self.assertEqual(list(body["art"]), ["game:igdb:7"])
        self.assertTrue(body["art"]["game:igdb:7"]["url"])
        self.assertFalse(body["art"]["game:igdb:7"]["dark"])
        self.assertEqual(body["pending"], [])
        measure.assert_called_once()

    @mock.patch("mediary_acclaim.tasks.measure_title_art.delay")
    @mock.patch("mediary_acclaim.tasks.warm_title_art.delay")
    def test_a_series_not_looked_up_yet_is_queued_once(self, warm, _measure):
        with mock.patch.object(title_art.tmdb, "peek_carousel_media", return_value=None):
            first = self.get("tv/tmdb/1399", "season/tmdb/1399").json()
            self.get("tv/tmdb/1399")
        self.assertEqual(first["art"], {})
        self.assertEqual(first["pending"], ["tv:tmdb:1399", "season:tmdb:1399"])
        warm.assert_called_once_with("tv", "1399")

    @mock.patch("mediary_acclaim.tasks.measure_title_art.delay")
    def test_a_film_takes_the_logo_in_the_readers_script(self, _measure):
        data = {"logos": ["/en.png", "/tw.png"], "logo_tags": {"/tw.png": "zh-TW", "/en.png": "en"}}
        with mock.patch.object(title_art.tmdb, "peek_carousel_media", return_value=data), \
                mock.patch.object(title_art.translation, "get_language", return_value="zh-hant"):
            body = self.get("movie/tmdb/5").json()
        self.assertIn("/tw.png", body["art"]["movie:tmdb:5"]["url"])

    def test_dark_lettering_is_measured_once_and_remembered(self):
        url = "https://image.tmdb.org/t/p/w500/dark.png"
        for colour, expected in (((10, 10, 10, 255), True), ((240, 240, 240, 255), False)):
            cache.clear()
            response = mock.Mock(content=_png(colour))
            with mock.patch("requests.get", return_value=response):
                self.assertEqual(bool(title_art.measure(url) & title_art.DARK), expected)
            self.assertEqual(title_art.is_dark(url), expected)
            self.assertFalse(title_art.is_boxed(url))

    def test_a_solid_panel_is_not_lettering(self):
        panel = "https://image.tmdb.org/t/p/w500/panel.png"
        with mock.patch("requests.get", return_value=mock.Mock(content=_png((200, 20, 20, 255), solid=True))):
            title_art.measure(panel)
        self.assertTrue(title_art.is_boxed(panel))
        data = {"logos": ["/panel.png", "/next.png"], "logo_tags": {}}
        with mock.patch("mediary_acclaim.tasks.measure_title_art.delay"):
            self.assertEqual(title_art.tmdb.order_logos(data, "zh-hant"), ["/next.png"])

    def test_junk_and_unknown_types_are_ignored(self):
        body = self.get("nonsense", "book/openlibrary/1", "a/b/c/d").json()
        self.assertEqual(body, {"art": {}, "pending": []})
