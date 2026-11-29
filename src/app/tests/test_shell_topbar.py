"""The Mediary shell keeps its server values and fallback; the public header is unchanged."""

import json
import re

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.template.loader import render_to_string
from django.test import TestCase
from django.urls import reverse


def _props(test, html, prefix):
    match = re.search(
        rf'<script id="({prefix}-[0-9a-f]+)" type="application/json">(.*?)</script>',
        html,
        re.DOTALL,
    )
    test.assertIsNotNone(match)
    return json.loads(match.group(2))


class ShellTopbarTest(TestCase):
    """Signed-in and public shells carry props plus a usable fallback."""

    def setUp(self):
        """Sign in a user."""
        self.user = get_user_model().objects.create_user("shell-user", password="x")
        self.client.force_login(self.user)

    def test_signed_in_top_navigation_props_and_fallback(self):
        """The top bar replaces the sidebar and still offers every destination."""
        response = self.client.get(reverse("home"))
        html = response.content.decode()
        self.assertIn("data-topnav-root", html)
        self.assertNotIn("data-sidebar-root", html)
        self.assertNotIn("<aside", html)
        # Server fallback: wordmark and plain links until the island mounts.
        self.assertIn("topnav-fallback", html)
        self.assertIn("MEDIARY", html)

        props = _props(self, html, "topnav")
        keys = [section["key"] for section in props["sections"]]
        self.assertEqual(keys[:2], ["home", "library"])
        self.assertIn("statistics", keys)
        self.assertIn("calendar", keys)
        library = props["sections"][1]
        self.assertIn(reverse("medialist", kwargs={"media_type": "movie"}), [entry["href"] for entry in library["menu"]])
        more = {entry["key"] for entry in props["more"]["menu"]}
        self.assertEqual(more, {"collection", "custom", "history", "lists", "progress", "tags"})
        account = props["account"]
        self.assertEqual([entry["href"] for entry in account["items"]], [reverse("account"), reverse("appearance")])
        self.assertEqual(account["logoutAction"], reverse("account_logout"))
        # The light/dark flip only belongs to light and dark; Mediary is the default.
        self.assertFalse(account["themeToggle"])
        self.assertEqual(props["search"]["suggestionsUrl"], reverse("search_suggestions"))
        self.assertEqual(props["search"]["action"], reverse("search"))

    def test_active_section_follows_the_page(self):
        """The library section lights up on a media list; More on its pages."""
        props = _props(self, self.client.get(reverse("medialist", kwargs={"media_type": "movie"})).content.decode(), "topnav")
        library = next(section for section in props["sections"] if section["key"] == "library")
        self.assertTrue(library["active"])
        props = _props(self, self.client.get(reverse("lists")).content.decode(), "topnav")
        self.assertTrue(props["more"]["active"])

    def test_system_theme_renders_the_mediary_theme(self):
        """New users and "System default" users get the Mediary theme class."""
        self.assertEqual(self.user.theme, "mediary")
        self.user.theme = "system"
        self.user.save(update_fields=["theme"])
        html = self.client.get(reverse("home")).content.decode()
        self.assertRegex(html, r'<html[^>]*class="mediary ')
        self.user.theme = "nord"
        self.user.save(update_fields=["theme"])
        html = self.client.get(reverse("home")).content.decode()
        self.assertRegex(html, r'<html[^>]*class="nord ')
        self.user.theme = "light"
        self.user.save(update_fields=["theme"])
        props = _props(self, self.client.get(reverse("home")).content.decode(), "topnav")
        self.assertTrue(props["account"]["themeToggle"])

    def test_public_shell_props_and_sign_in(self):
        """The public header keeps the registration-gated sign-in destination."""
        html = render_to_string(
            "base_public.html",
            {"REGISTRATION": True, "user": AnonymousUser()},
        )
        self.assertIn("data-shell-root", html)
        props = _props(self, html, "shell")
        self.assertEqual(props["variant"], "public")
        self.assertFalse(props["showMenu"])
        self.assertEqual(props["signIn"]["href"], reverse("account_login"))
        self.assertIn("Sign In", html)
