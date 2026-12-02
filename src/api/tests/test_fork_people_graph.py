# FORK (Mediary): the read-only library people graph used by the library
# canvas ("people" clusters) and the detail-page people map.
from http import HTTPStatus as HTTP  # noqa: N814
from unittest import mock

from django.contrib.auth import get_user_model
from django.template import Context, Template
from django.test import RequestFactory
from django.urls import reverse
from rest_framework.test import APITestCase

from app.models import TV, Item, ItemPersonCredit, MediaTypes, Movie, Person, Sources
from app.signals import suppress_media_change_side_effects


class PeopleGraphTests(APITestCase):
    """Credits stored locally, limited to the viewer's tracked titles."""

    def setUp(self):
        with suppress_media_change_side_effects():
            self.user = get_user_model().objects.create_user(username="graph-user")
            self.other = get_user_model().objects.create_user(username="graph-other")
            self.items = {}
            for key, media_type in (("a", "movie"), ("b", "movie"), ("c", "movie"), ("d", "tv"), ("x", "movie")):
                self.items[key] = Item.objects.create(
                    media_id=f"g-{key}", source=Sources.TMDB.value, media_type=media_type, title=f"Title {key}",
                )
            for key in ("a", "b", "c"):
                Movie.objects.create(item=self.items[key], user=self.user, status="Completed")
            TV.objects.create(item=self.items["d"], user=self.user, status="Planning")
            # "x" is tracked by someone else only.
            Movie.objects.create(item=self.items["x"], user=self.other, status="Completed")
        self.director = Person.objects.create(source="tmdb", source_person_id="900", name="Director", known_for_department="Directing")
        self.actor = Person.objects.create(source="tmdb", source_person_id="901", name="Actor", known_for_department="Acting")
        self.single = Person.objects.create(source="tmdb", source_person_id="902", name="Only Once")
        credit = ItemPersonCredit.objects.create
        for key in ("a", "b", "c", "x"):
            credit(item=self.items[key], person=self.director, role_type="crew", role="Director", department="Directing")
        for key in ("a", "d"):
            credit(item=self.items[key], person=self.actor, role_type="cast", role="Hero", department="Acting")
        credit(item=self.items["a"], person=self.single, role_type="cast", role="Extra", department="Acting")
        self.client.force_login(self.user)
        self.url = reverse("api_people_graph")

    def get(self, **params):
        return self.client.get(self.url, params, HTTP_ACCEPT="application/json")

    def test_requires_a_mode(self):
        self.assertEqual(self.get().status_code, HTTP.BAD_REQUEST)

    def test_library_mode_lists_people_shared_by_tracked_titles(self):
        response = self.get(media_type=MediaTypes.MOVIE.value)
        self.assertEqual(response.status_code, HTTP.OK)
        people = {person["key"]: person for person in response.json()["people"]}
        # The director spans three tracked movies; the movie the other user tracks is not counted.
        self.assertEqual(set(people), {"p:tmdb:900"})
        self.assertEqual(people["p:tmdb:900"]["count"], 3)
        self.assertEqual(people["p:tmdb:900"]["items"], ["movie/tmdb/g-a", "movie/tmdb/g-b", "movie/tmdb/g-c"])
        self.assertEqual(people["p:tmdb:900"]["department"], "Directing")

    def test_library_mode_for_types_without_credits(self):
        response = self.get(media_type=MediaTypes.MUSIC.value)
        self.assertEqual(response.json(), {"people": [], "supported": False})

    def test_item_mode_returns_both_rings(self):
        response = self.get(item="movie/tmdb/g-a")
        self.assertEqual(response.status_code, HTTP.OK)
        body = response.json()
        self.assertEqual(body["center"], "t:movie/tmdb/g-a")
        counts = {person["key"]: person["count"] for person in body["people"]}
        self.assertEqual(counts, {"p:tmdb:900": 3, "p:tmdb:901": 2, "p:tmdb:902": 1})
        titles = {title["key"] for title in body["titles"]}
        self.assertEqual(titles, {"t:movie/tmdb/g-a", "t:movie/tmdb/g-b", "t:movie/tmdb/g-c", "t:tv/tmdb/g-d"})
        self.assertIn(["p:tmdb:901", "t:tv/tmdb/g-d"], body["links"])
        self.assertNotIn("t:movie/tmdb/g-x", titles)

    def test_person_mode_returns_tracked_titles_and_co_workers(self):
        body = self.get(person="tmdb:901").json()
        self.assertEqual(body["center"], "p:tmdb:901")
        self.assertEqual({title["key"] for title in body["titles"]}, {"t:movie/tmdb/g-a", "t:tv/tmdb/g-d"})
        # The director also works elsewhere in the library; the one-off extra does not make ring two.
        self.assertEqual([person["key"] for person in body["people"]], ["p:tmdb:901", "p:tmdb:900"])
        self.assertIn(["p:tmdb:900", "t:movie/tmdb/g-a"], body["links"])

    def test_an_untracked_title_is_drawn_from_its_provider_credits(self):
        # Opened from recommendations: nothing is stored for it, the page has the cast.
        payload = {"title": "Not Mine", "image": "", "cast": [
            {"person_id": "901", "name": "Actor", "character": "Lead", "order": 0},
            {"person_id": "950", "name": "Newcomer", "character": "Friend", "order": 1},
        ], "crew": [{"person_id": "900", "name": "Director", "job": "Director", "department": "Directing"},
                    {"person_id": "951", "name": "Grip", "job": "Key Grip", "department": "Crew"}]}
        people_before = Person.objects.count()
        with mock.patch("api.fork_views_people_graph._provider_metadata", return_value=payload):
            body = self.get(item="movie/tmdb/not-mine").json()
        self.assertEqual(body["center"], "t:movie/tmdb/not-mine")
        counts = {person["key"]: person["count"] for person in body["people"]}
        # The untracked title counts as one of each person's titles; the grip is not a principal.
        self.assertEqual(counts, {"p:tmdb:901": 3, "p:tmdb:950": 1, "p:tmdb:900": 4})
        self.assertIn("t:movie/tmdb/g-a", {title["key"] for title in body["titles"]})
        self.assertEqual(Person.objects.count(), people_before)
        self.assertFalse(Item.objects.filter(media_id="not-mine").exists())

    def test_unknown_centres(self):
        with mock.patch("api.fork_views_people_graph._provider_metadata", return_value=None):
            self.assertEqual(self.get(item="movie/tmdb/missing").status_code, HTTP.NOT_FOUND)
        self.assertEqual(self.get(person="tmdb:missing").status_code, HTTP.NOT_FOUND)
        self.assertEqual(self.get(item="nope").status_code, HTTP.BAD_REQUEST)

    def test_other_user_sees_only_their_library(self):
        self.client.force_login(self.other)
        body = self.get(item="movie/tmdb/g-x").json()
        self.assertEqual({title["key"] for title in body["titles"]}, {"t:movie/tmdb/g-x"})
        self.assertEqual({person["count"] for person in body["people"]}, {1})

    def test_people_map_tag_only_for_titles_with_shared_people(self):
        template = Template("{% load app_tags %}{% mediary_people_map_react media_type source media_id as props %}{{ props.item|default:'none' }}")
        request = RequestFactory().get("/")
        request.user = self.user
        shared = template.render(Context({"request": request, "media_type": "movie", "source": "tmdb", "media_id": "g-a"}))
        self.assertEqual(shared, "movie/tmdb/g-a")
        Movie.objects.filter(item=self.items["x"]).delete()
        lone = Item.objects.create(media_id="g-lone", source=Sources.TMDB.value, media_type="movie", title="Lone")
        ItemPersonCredit.objects.create(item=lone, person=self.single, role_type="cast", role="Extra", department="Acting")
        linked = template.render(Context({"request": request, "media_type": "movie", "source": "tmdb", "media_id": "g-lone"}))
        # Not tracked, but its one actor is in a tracked film: that is a link.
        self.assertEqual(linked, "movie/tmdb/g-lone")
        context = {"request": request, "media_type": "movie", "source": "tmdb", "media_id": "g-new",
                   "media": {"cast": [{"person_id": "999", "name": "Stranger", "order": 0}]}}
        self.assertEqual(template.render(Context(context)), "none")
        context["media"]["cast"].append({"person_id": "901", "name": "Actor", "order": 1})
        self.assertEqual(template.render(Context(context)), "movie/tmdb/g-new")

    def test_canvas_props_carry_labels_and_paths(self):
        template = Template("{% load app_tags %}{% mediary_canvas_react 'movie' 'grid' as props %}{{ props.apiPath }}|{{ props.labels.modes.decade }}|{{ props.labels.genres.Drama }}")
        request = RequestFactory().get("/")
        request.user = self.user
        rendered = template.render(Context({"request": request}))
        self.assertEqual(rendered, "/api/v1/media/movie/|Decade|Drama")
