"""The sidebar model still feeds the Mediary top navigation (app/topnav_model.py)."""

import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app.sidebar_model import ICON_DIR, file_icon, sidebar_model


class SidebarModelTest(TestCase):
    """The page carries the sidebar's props, and every icon it uses parses."""

    def setUp(self):
        """Sign in a user."""
        self.user = get_user_model().objects.create_user("sidebar-user", password="x")
        self.client.force_login(self.user)

    def props(self, path):
        """Return the sidebar model for the request at ``path``."""
        request = self.client.get(path).wsgi_request
        media_type = path.rstrip("/").rsplit("/", 1)[-1] if "/medialist/" in path else None
        return json.loads(json.dumps(sidebar_model(request, self.user, media_type), default=str))

    def test_links_and_active_page(self):
        """The movie list is active on its own page, and settings stays inactive."""
        props = self.props(reverse("medialist", kwargs={"media_type": "movie"}))
        movie = next(item for item in props["primary"] if item["href"].endswith("/movie"))
        self.assertTrue(movie["active"])
        self.assertFalse(props["bottom"]["settings"]["active"])
        self.assertEqual(props["userId"], str(self.user.pk))
        self.assertIn("calendar", props["pinKeys"])

    def test_every_icon_parses(self):
        """Each shipped SVG file reduces to shapes the React icon can draw."""
        for path in ICON_DIR.glob("*.svg"):
            with self.subTest(icon=path.name):
                spec = file_icon(path.stem)
                self.assertTrue(spec["children"])

    def test_lists_link_and_secondary_destinations(self):
        """The Lists entry points at the hub, is active there, and every peer resolves."""
        props = self.props(reverse("lists"))
        lists_item = next(item for item in props["secondary"] if item["type"] == "lists")
        self.assertEqual(lists_item["href"], reverse("lists"))
        self.assertTrue(lists_item["active"])

        for item in props["secondary"]:
            with self.subTest(label=item["label"]):
                self.assertEqual(self.client.get(item["href"]).status_code, 200)

    def test_shell_fallback_keeps_plain_links(self):
        """A failed React mount still leaves working links in the server top bar."""
        response = self.client.get(reverse("lists"))
        html = response.content.decode()
        self.assertIn("topnav-fallback", html)
        self.assertIn(f'href="{reverse("home")}"', html)
        self.assertIn(f'href="{reverse("account")}"', html)
        self.assertIn(f'href="{reverse("search")}"', html)

    def test_logout_get_requires_confirmation(self):
        response = self.client.get(reverse("account_logout"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.client.get(reverse("account")).wsgi_request.user.is_authenticated)
