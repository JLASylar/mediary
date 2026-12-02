"""Build or extend the bundled awards pack (see mediary_acclaim/pack.py)."""

import time
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from mediary_acclaim import pack, wikidata


class Command(BaseCommand):
    help = "Read the whole history of one or more awards bodies from Wikidata into the bundled pack."

    def add_arguments(self, parser):
        parser.add_argument("bodies", nargs="*", help="Wikidata ids of awards bodies (e.g. Q19020). None: refresh every body already packed.")
        parser.add_argument("--through", type=int, default=date.today().year - 2,
                            help="Last year to pack; later years stay live because their lists still change. Default: two years ago.")
        parser.add_argument("--min-entries", type=int, default=200,
                            help="A body with fewer winners and nominees on record than this is left out: a thin "
                                 "record would answer for years it knows nothing about. Default: 200.")
        parser.add_argument("--find", help="Search Wikidata for an awards body by name and print candidates, then stop.")

    def handle(self, *args, **options):
        if options["find"]:
            data = wikidata._get(wikidata.API, {"action": "wbsearchentities", "search": options["find"], "language": "en",
                                               "type": "item", "limit": 8, "format": "json"})
            for hit in data.get("search") or []:
                self.stdout.write(f"{hit['id']}\t{hit.get('label', '')}\t{hit.get('description', '')}")
            return
        bodies = options["bodies"] or sorted(pack.index()["bodies"])
        if not bodies:
            raise CommandError("Name at least one awards body.")
        for body in bodies:
            if not wikidata.QID.match(body):
                raise CommandError(f"Not a Wikidata id: {body}")
            started = time.time()
            try:
                found = wikidata.editions(body)
            except wikidata.WikidataError as error:
                self.stderr.write(f"{body}: failed ({error})")
                continue
            if not found["years"]:
                self.stderr.write(f"{body}: nothing on record, not packed")
                continue
            entries = sum(len(category["entries"]) for year, edition in found["years"].items()
                          if year <= options["through"] for category in edition["categories"])
            if entries < options["min_entries"]:
                pack.remove(body)
                self.stderr.write(f"{body} {found['body'].get('en', '')}: only {entries} entries on record, left out of the pack")
                continue
            meta = pack.write(body, found, options["through"], date.today().isoformat())
            self.stdout.write(f"{body} {found['body'].get('en', '')}: {meta['years']} years, {meta['entries']} entries, "
                              f"{len(found['categories'])} categories, {time.time() - started:.0f}s")
