from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from django.utils import translation

from mediary_acclaim import service, wikidata

LABELS = lambda en, zh="": {"en": en, "zh-hant": zh, "zh-hans": zh}  # noqa: E731


class ParseScoreTests(SimpleTestCase):
    """Scores recorded on Wikidata come in several notations."""

    def test_notations(self):
        self.assertEqual(wikidata.parse_score("95/100"), ("95/100", 95.0))
        self.assertEqual(wikidata.parse_score("9/10"), ("9/10", 90.0))
        self.assertEqual(wikidata.parse_score("97%"), ("97%", 97.0))
        self.assertEqual(wikidata.parse_score("4.5/5"), ("4.5/5", 90.0))
        self.assertEqual(wikidata.parse_score("8,5/10"), ("8,5/10", 85.0))

    def test_unknown_scale_is_dropped(self):
        self.assertIsNone(wikidata.parse_score("3"))
        self.assertIsNone(wikidata.parse_score("A-"))
        self.assertIsNone(wikidata.parse_score("12/10"))


class BoardTests(SimpleTestCase):
    """The board sorts sources into critics and audience on one scale."""

    def test_groups_and_means(self):
        data = {"scores": [
            {"by": "Q150248", "labels": LABELS("Metacritic"), "value": "90/100", "norm": 90.0, "platforms": 0},
            {"by": "Q1", "labels": LABELS("Letterboxd"), "value": "4/5", "norm": 80.0, "platforms": 0},
            {"by": "Q2", "labels": LABELS("Some Small Aggregator"), "value": "99/100", "norm": 99.0, "platforms": 0},
            {"by": "Q3", "labels": LABELS("Internet Movie Database"), "value": "9/10", "norm": 90.0, "platforms": 0},
        ], "steam": {"app_id": "1", "percent": 96, "total": 120000, "metacritic": 88}}
        board = service.board(data, {
            "metadata": {"score": 8.0, "score_count": 2000}, "source": "tmdb",
            "imdb": {"rating": 7.0, "rating_count": 1500000},
            "rt": {"tomatometer": {"value": 70, "count": "257 Reviews"}, "url": "https://example.test/rt"},
        })
        self.assertEqual([row["name"] for row in board["critics"]], ["Tomatometer", "Metacritic"])
        self.assertEqual([row["name"] for row in board["audience"]], ["Letterboxd", "TMDB", "IMDb", "Steam"])
        self.assertEqual(board["critics_mean"], 80)
        self.assertEqual(board["audience_mean"], round((80 + 80 + 70 + 96) / 4))
        imdb = next(row for row in board["audience"] if row["key"] == "imdb")
        self.assertEqual((imdb["shown"], imdb["count"]), ("7.0", "1.5M"))

    def test_wikidata_copy_only_stands_in_for_a_missing_live_source(self):
        data = {"scores": [{"by": "Q21039459", "labels": LABELS("OpenCritic"), "value": "95%", "norm": 95.0, "platforms": 0}]}
        self.assertEqual(len(service.board(data, {})["critics"]), 1)
        self.assertEqual(len(service.board(data, {"opencritic": {"score": 91}})["critics"]), 1)
        self.assertEqual(service.board(data, {"opencritic": {"score": 91}})["critics"][0]["shown"], "91")


class AwardsTests(SimpleTestCase):
    """Awards are grouped by body, wins first, with the body trimmed from each name."""

    DATA = {"awards": [
        {"kind": "nominated", "year": 1973, "award": LABELS("Academy Award for Best Director", "奧斯卡最佳導演獎"),
         "body": LABELS("Academy Awards", "奧斯卡金像獎"), "people": [LABELS("Francis Ford Coppola", "法蘭西斯·柯波拉")]},
        {"kind": "won", "year": 1973, "award": LABELS("Academy Award for Best Picture", "奧斯卡最佳影片獎"),
         "body": LABELS("Academy Awards", "奧斯卡金像獎"), "people": []},
        {"kind": "won", "year": 2015, "award": LABELS("The Game Awards − Best Role Playing"),
         "body": LABELS("The Game Awards", "遊戲大獎"), "people": []},
    ]}

    def test_chinese(self):
        with translation.override("zh-hant"):
            result = service.awards(self.DATA)
        self.assertEqual((result["won"], result["nominated"]), (2, 1))
        oscars = next(group for group in result["groups"] if group["body"] == "奧斯卡金像獎")
        self.assertEqual([(row["category"], row["won"]) for row in oscars["rows"]], [("最佳影片獎", True), ("最佳導演獎", False)])
        games = next(group for group in result["groups"] if group["body"] == "遊戲大獎")
        self.assertEqual(games["rows"][0]["category"], "Best Role Playing")

    def test_english_and_collapse(self):
        with translation.override("en"):
            result = service.awards(self.DATA, collapse_after=1)
        self.assertEqual(result["hidden"], 2)
        self.assertEqual(result["groups"][0]["rows"][0]["category"], "Best Picture")


class LoadTests(SimpleTestCase):
    """The switch turns every outside lookup off."""

    @override_settings(MEDIARY_ACCLAIM=False)
    def test_disabled(self):
        self.assertEqual(service.load(None, {}, "movie", "tmdb", "1")["awards"], [])


class LinkTests(SimpleTestCase):
    """Score rows take the links the hero's link menu used to hold."""

    def test_rows_take_their_links_and_the_rest_is_listed(self):
        board = service.board({"scores": []}, {"metadata": {"score": 8.0}, "source": "tmdb", "imdb": {"rating": 7.0, "rating_count": 10}})
        sections = [
            {"title": "Source", "entries": [{"label": "TMDB", "url": "https://tmdb.test/1", "brand": "tmdb"}]},
            {"title": "External links", "entries": [
                {"label": "IMDb", "url": "https://imdb.test/tt1", "brand": "imdb"},
                {"label": "JustWatch", "url": "https://justwatch.test/x", "brand": "justwatch"},
            ]},
        ]
        rest = service.attach_links(board, sections, {"wikidata_id": "Q1"})
        urls = {row["key"]: row["url"] for row in board["audience"]}
        self.assertEqual(urls, {"provider": "https://tmdb.test/1", "imdb": "https://imdb.test/tt1"})
        self.assertEqual([link["label"] for link in rest], ["JustWatch", "Wikidata"])

    def test_one_link_per_name(self):
        board = service.board({"scores": []}, {})
        sections = [{"title": "External links", "entries": [
            {"label": "Letterboxd", "url": "https://letterboxd.com/tmdb/100", "brand": "letterboxd"},
            {"label": "Letterboxd", "url": "https://www.letterboxd.com/tmdb/100", "brand": "letterboxd"},
        ]}]
        rest = service.attach_links(board, sections, {})
        self.assertEqual([link["url"] for link in rest], ["https://letterboxd.com/tmdb/100"])


class FailedLookupTests(SimpleTestCase):
    """A lookup Wikidata did not answer is not remembered as 'nothing found'."""

    def test_failed_lookup_is_flagged_and_not_cached(self):
        from unittest import mock

        from django.core.cache import cache

        with mock.patch.object(service, "_lookup", side_effect=wikidata.WikidataError("ReadTimeout")):
            data = service.load_by_ids("test:failed", {"mb_artist": "x"}, "", "music")
        self.assertTrue(data.get("failed"))
        self.assertIsNone(cache.get(f"{service.CACHE_PREFIX}test:failed"))


@override_settings(CELERY_BROKER_URL="redis://broker.test/0")
class QueueTests(SimpleTestCase):
    """Lookups run on a worker; the page only queues them and polls."""

    def setUp(self):
        from django.core.cache import cache

        cache.clear()

    def test_queued_once_and_polled(self):
        from unittest import mock

        from mediary_acclaim import tasks

        with mock.patch.object(tasks.lookup_music, "delay") as delay:
            self.assertTrue(service.queue("music:album:1", "lookup_music", {"cache_name": "music:album:1"}))
            self.assertTrue(service.queue("music:album:1", "lookup_music", {"cache_name": "music:album:1"}))
        delay.assert_called_once_with(cache_name="music:album:1")

    def test_polling_stops_after_the_window(self):
        from unittest import mock

        from mediary_acclaim import tasks

        with mock.patch.object(tasks.lookup_music, "delay"):
            service.queue("music:album:2", "lookup_music", {})
            with mock.patch.object(service.time, "time", return_value=service.time.time() + service.POLL_SECONDS + 1):
                self.assertFalse(service.queue("music:album:2", "lookup_music", {}))

    def test_broker_down_does_not_break_the_page(self):
        from unittest import mock

        from mediary_acclaim import tasks

        with mock.patch.object(tasks.lookup_music, "delay", side_effect=OSError("no broker")):
            self.assertFalse(service.queue("music:album:3", "lookup_music", {}))

    def test_worker_retries_then_remembers_the_failure_briefly(self):
        from unittest import mock

        from django.core.cache import cache

        from mediary_acclaim import tasks

        with mock.patch.object(tasks.lookup_music, "delay"):
            service.queue("music:artist:4", "lookup_music", {})
        with mock.patch.object(service, "_lookup", side_effect=wikidata.WikidataError("ReadTimeout")) as lookup:
            self.assertEqual(service.run_music("music:artist:4", {"mb_artist": "x"}, ""), "failed")
        self.assertEqual(lookup.call_count, service.LOOKUP_ATTEMPTS)
        self.assertIsNone(cache.get(f"{service.CACHE_PREFIX}job:music:artist:4"))
        with mock.patch.object(tasks.lookup_music, "delay") as delay:
            self.assertFalse(service.queue("music:artist:4", "lookup_music", {}))
        delay.assert_not_called()

    def test_worker_answer_is_what_the_page_reads(self):
        from unittest import mock

        found = {"wikidata_id": "Q1", "awards": [], "scores": [], "steam": {}}
        # Tests run tasks eagerly: queueing finishes the lookup, so nothing is left to poll.
        with mock.patch.object(service, "_lookup", return_value=found):
            self.assertFalse(service.queue("music:album:5", "lookup_music",
                                           {"cache_name": "music:album:5", "ids": {"mb_release_group": "x"}, "title": "T"}))
        self.assertEqual(service.peek_ids("music:album:5"), (found, True))


class ResolveTests(SimpleTestCase):
    """Identifiers are matched through Wikidata's statement search."""

    def test_identifiers_become_one_statement_search(self):
        from unittest import mock

        answer = {"query": {"search": [{"title": "Q1079"}]}}
        with mock.patch.object(wikidata, "_get", return_value=answer) as get:
            self.assertEqual(wikidata.resolve({"imdb": "tt0903747", "tmdb_tv": "1396", "unknown": "x"}), "Q1079")
        self.assertEqual(get.call_args.args[1]["srsearch"], "haswbstatement:P345=tt0903747|P4983=1396")

    def test_known_qid_asks_nobody(self):
        from unittest import mock

        with mock.patch.object(wikidata, "_get") as get:
            self.assertEqual(wikidata.resolve({"wikidata": "Q42", "imdb": "tt1"}), "Q42")
        get.assert_not_called()


def _item(qid):
    return {"snaktype": "value", "datavalue": {"value": {"id": qid}}}


def _label(text):
    return {"labels": {"en": {"value": text}}}


class FetchTests(SimpleTestCase):
    """Awards and scores are read from the entity API, not from SPARQL."""

    def test_statements_become_awards_scores_and_links(self):
        from unittest import mock

        when = {"snaktype": "value", "datavalue": {"value": {"time": "+2013-00-00T00:00:00Z"}}}
        work = {"claims": {
            "P166": [
                {"rank": "normal", "mainsnak": _item("Q10"), "qualifiers": {"P585": [when], "P1346": [_item("Q20")]}},
                {"rank": "deprecated", "mainsnak": _item("Q11")},
                {"rank": "normal", "mainsnak": {"snaktype": "somevalue"}},
            ],
            "P1411": [
                {"rank": "normal", "mainsnak": _item("Q10"), "qualifiers": {"P585": [when], "P2453": [_item("Q21")]}},
                {"rank": "normal", "mainsnak": _item("Q12")},
            ],
            "P444": [{"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": "90/100"}},
                      "qualifiers": {"P447": [_item("Q30")], "P400": [_item("Q40"), _item("Q41")]}}],
            "P1712": [{"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": "game/x"}}}],
            "P1733": [{"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": "292030"}}}],
        }}
        answers = {
            "Q1": work,
            "Q10": {**_label("Best Drama"), "claims": {"P31": [{"mainsnak": _item("Q50")}, {"mainsnak": _item("Q51")}]}},
            "Q12": _label("Best Cast"),
            "Q20": _label("Winner"), "Q21": _label("Nominee"), "Q30": _label("Metacritic"),
            "Q50": _label("television award category"), "Q51": _label("Golden Globes"),
        }
        asked = []

        def get(_url, params, _session=None):
            asked.append(params)
            return {"entities": {qid: answers.get(qid, {}) for qid in params["ids"].split("|")}}

        with mock.patch.object(wikidata, "_get", side_effect=get):
            data = wikidata.fetch("Q1")
        self.assertEqual({call["action"] for call in asked}, {"wbgetentities"})
        self.assertEqual(len(asked), 3)  # the work, its awards, every other name
        self.assertEqual([(a["id"], a["year"], a["kind"]) for a in data["awards"]],
                         [("Q10", 2013, "won"), ("Q12", None, "nominated")])
        won = data["awards"][0]
        self.assertEqual(won["people"], [{"en": "Winner", "zh-hant": "", "zh-hans": ""}])
        self.assertEqual(won["body"]["en"], "Golden Globes")
        self.assertEqual(data["scores"], [{"by": "Q30", "labels": {"en": "Metacritic", "zh-hant": "", "zh-hans": ""},
                                           "value": "90/100", "norm": 90.0, "platforms": 2,
                                           "url": "https://www.metacritic.com/game/x"}])
        self.assertEqual(data["steam_app"], "292030")

    def test_a_metered_answer_is_waited_out(self):
        from unittest import mock

        busy = mock.Mock(status_code=429, headers={"Retry-After": "2"})
        fine = mock.Mock(status_code=200, headers={})
        fine.json.return_value = {"entities": {}}
        session = mock.Mock()
        session.get.side_effect = [busy, fine]
        with mock.patch.object(wikidata.time, "sleep") as sleep:
            self.assertEqual(wikidata._get(wikidata.API, {}, session), {"entities": {}})
        sleep.assert_called_once_with(2)

    def test_a_long_wait_is_a_failure(self):
        from unittest import mock

        session = mock.Mock()
        session.get.return_value = mock.Mock(status_code=429, headers={"Retry-After": "600"})
        with mock.patch.object(wikidata.time, "sleep") as sleep, self.assertRaises(wikidata.WikidataError):
            wikidata._get(wikidata.API, {}, session)
        sleep.assert_not_called()


def _bind(**values):
    return {name: {"value": f"http://www.wikidata.org/entity/{value}" if str(value).startswith("Q") else value}
            for name, value in values.items() if value}


class EditionTests(SimpleTestCase):
    """One year of an awards body: categories, winners over nominees, what is in the library."""

    def fetch(self):
        from unittest import mock

        names = {"Q1": "Academy Awards", "Q10": "Academy Award for Best Picture", "Q11": "Academy Award for Best Actor",
                 "Q20": "Chicago", "Q21": "The Pianist", "Q30": "Adrien Brody", "Q31": "Martin Richards"}

        def get(_url, params, _session=None):
            if params.get("list") == "search":
                return {"query": {"search": [{"title": "Q10"}, {"title": "Q11"}]}}
            return {"entities": {qid: {"labels": {"en": {"value": names.get(qid, "")}}} for qid in params["ids"].split("|")}}

        def sparql(query, _session=None):
            if "P4947" in query:
                return [_bind(work="Q20", tmdb_movie="1574"), _bind(work="Q21", tmdb_movie="423")]
            if "p:P166" in query:
                return [_bind(award="Q10", subject="Q20", who="Q31"), _bind(award="Q11", subject="Q30", **{"for": "Q21"})]
            return [_bind(award="Q10", subject="Q20"), _bind(award="Q10", subject="Q21")]

        with mock.patch.object(wikidata, "_get", side_effect=get), mock.patch.object(wikidata, "_sparql", side_effect=sparql):
            return wikidata.edition("Q1", 2003)

    def test_a_win_replaces_the_nomination_and_an_acting_award_names_the_film(self):
        data = self.fetch()
        self.assertEqual(data["body"]["en"], "Academy Awards")
        picture = next(category for category in data["categories"] if category["id"] == "Q10")
        self.assertEqual([(entry["work"]["id"], entry["won"]) for entry in picture["entries"]], [("Q20", True), ("Q21", False)])
        self.assertEqual(picture["entries"][0]["work"]["tmdb_movie"], "1574")
        self.assertEqual(picture["entries"][0]["people"][0]["en"], "Martin Richards")
        actor = next(category for category in data["categories"] if category["id"] == "Q11")
        self.assertEqual((actor["entries"][0]["work"]["id"], actor["entries"][0]["people"][0]["en"]), ("Q21", "Adrien Brody"))

    def test_the_page_tallies_works_and_marks_the_opened_category(self):
        context = service.edition_context(self.fetch(), None, "Q11")
        self.assertEqual((context["body"], context["works"], context["seen"]), ("Academy Awards", 2, 0))
        self.assertEqual([category["name"] for category in context["categories"]], ["Best Actor", "Best Picture"])
        self.assertTrue(context["categories"][0]["current"])
        self.assertEqual(context["leaders"][0]["title"], "The Pianist")  # two honours; Chicago's win and nomination are one
        self.assertIn("/details/tmdb/movie/423/", context["categories"][0]["rows"][0]["url"])

    def test_award_lines_link_to_their_year(self):
        awards = service.link_awards(service.awards({"awards": [
            {"kind": "won", "year": 2003, "id": "Q10", "award": {"en": "Academy Award for Best Picture"}, "body": {"en": "Academy Awards"}, "people": []},
            {"kind": "nominated", "year": None, "id": "Q11", "award": {"en": "Some Prize"}, "body": None, "people": []},
        ]}))
        rows = [row for group in awards["groups"] for row in group["rows"]]
        self.assertEqual(sorted(row["url"] for row in rows), ["", "/awards/Q10/2003/"])
        self.assertEqual(awards["highlights"][0]["category"], "Best Picture")


class PackTests(SimpleTestCase):
    """Past ceremonies come from the bundled pack, with nobody asked."""

    def setUp(self):
        import tempfile
        from pathlib import Path

        from mediary_acclaim import pack

        self.pack = pack
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        folder = Path(self.dir.name)
        for target, value in (("DIR", folder), ("INDEX", folder / "index.json")):
            patcher = patch.object(pack, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        pack.index.cache_clear()
        pack._body.cache_clear()
        self.addCleanup(pack.index.cache_clear)
        self.addCleanup(pack._body.cache_clear)
        name = {"en": "Best Film", "zh-hant": "最佳影片", "zh-hans": "最佳影片"}
        entry = {"won": True, "work": {"id": "Q9", "name": {"en": "A Film", "zh-hant": "", "zh-hans": ""}}, "people": []}
        found = {"body": {"en": "Test Awards", "zh-hant": "測試獎", "zh-hans": "测试奖"}, "categories": ["Q2", "Q3"],
                 "years": {year: {"body": {}, "year": year, "categories": [{"id": "Q2", "name": name, "entries": [entry]}]}
                           for year in (1999, 2001, 2030)}}
        pack.write("Q1", found, through=2020, packed="2026-12-02")

    def test_a_category_or_the_body_leads_to_the_packed_year(self):
        for award in ("Q1", "Q2", "Q3"):
            data = self.pack.lookup(award, 2001)
            self.assertEqual(data["body"]["id"], "Q1")
            self.assertEqual(data["categories"][0]["entries"][0]["work"]["id"], "Q9")

    def test_a_covered_year_with_nothing_on_record_is_an_answer(self):
        self.assertEqual(self.pack.lookup("Q1", 2000)["categories"], [])

    def test_recent_years_and_unknown_awards_are_left_to_the_lookup(self):
        self.assertIsNone(self.pack.lookup("Q1", 2030))  # later than "through": its list may still change
        self.assertIsNone(self.pack.lookup("Q777", 2001))

    def test_neighbours_skip_empty_years(self):
        self.assertEqual(self.pack.neighbours("Q2", 2001), (1999, None))

    def test_the_page_opens_from_the_pack_without_a_task(self):
        with patch.object(service, "queue") as queue:
            data, fresh = service.edition_peek("Q2", 2001)
        self.assertTrue(fresh)
        self.assertEqual(data["year"], 2001)
        queue.assert_not_called()
