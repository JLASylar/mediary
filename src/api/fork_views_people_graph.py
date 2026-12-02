# FORK (Mediary): read-only people graph over the viewer's own library.
#
# The person endpoint (`people/<source>/<id>/`) asks the provider for the full
# filmography on every call, which is slow, rate limited and needs provider
# credentials. The Mediary library canvas ("people" clusters) and the detail
# page relationship map only need the credits already stored locally
# (`ItemPersonCredit`, filled whenever metadata is fetched) restricted to the
# titles the viewer tracks, so this view answers from the database alone.
# No model or migration: it only reads Item, Person, ItemPersonCredit and the
# per-type tracking tables.
from collections import Counter, defaultdict

from django.apps import apps
from django.db.models import Q
from django.urls import reverse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import views as drf_views
from rest_framework.response import Response

from app.models import Item, ItemPersonCredit, Person

# Media types whose items carry cast / crew credits, mapped to their tracking model.
CREDITED_TYPES = {
    "movie": "movie",
    "tv": "tv",
    "anime": "anime",
    "game": "game",
}
LIBRARY_PEOPLE_LIMIT = 400

# The detail-page map is a fixed-size picture: the same number of people round a
# title whatever the size of its credits, and a bounded second ring. Only the
# principal cast and the people who shaped the work are drawn; a film's two
# hundred stunt, effects and sound credits made the map dense on one title and
# empty on the next.
RING_ONE = 12  # people round a title
RING_ONE_BILLED = 6  # of those, the top-billed cast that always appear
RING_ONE_CREW = 2  # and the lead director / creator / writer / composer
CAST_POOL = 24  # billing depth searched for people shared with other titles
TITLES_PER_PERSON = 3  # second ring: other tracked titles drawn per person
RING_TWO = 20  # second ring, in total
PERSON_TITLES = 16  # titles round a person
PERSON_COWORKERS = 14  # second ring round a person
KEY_JOBS = (
    "Director", "Series Director", "Creator", "Writer", "Screenplay", "Story",
    "Original Story", "Novel", "Comic Book", "Series Composition",
    "Original Music Composer", "Music",
)
JOB_RANK = {job: index for index, job in enumerate(KEY_JOBS)}
PRINCIPAL = (
    Q(role_type="cast", sort_order__lt=CAST_POOL)
    | Q(role_type="cast", sort_order__isnull=True)
    | Q(role_type="crew", role__in=KEY_JOBS)
)


def item_key(media_type, source, media_id):
    """Return the library API's `item_id` form for an item."""
    return f"{media_type}/{source}/{media_id}"


def _tracked_filter(user, media_types):
    """Q matching items the user tracks in any of the given media types."""
    query = Q(pk__in=[])
    for media_type in media_types:
        model_name = CREDITED_TYPES.get(media_type)
        if not model_name:
            continue
        model = apps.get_model("app", model_name)
        query |= Q(pk__in=model.objects.filter(user=user).values("item_id"))
    return query


def _person_payload(person, count=None, role="", department=""):
    from app.templatetags.app_tags import image_url
    from app.templatetags.app_tags import slug as slug_value

    image = image_url(person.image or "")
    return {
        "key": f"p:{person.source}:{person.source_person_id}",
        "name": person.name,
        "image": "" if str(image).startswith("data:") else image,
        "department": department or person.known_for_department or "",
        "role": role,
        "count": count,
        "href": reverse(
            "person_detail",
            kwargs={
                "source": person.source,
                "person_id": person.source_person_id,
                "name": slug_value(person.name) or "person",
            },
        ),
    }


def _title_payload(item, user):
    from app.templatetags.app_tags import display_title, image_url, media_url

    image = image_url(item.image or "")
    return {
        "key": "t:" + item_key(item.media_type, item.source, item.media_id),
        "title": display_title(item, user) or item.title,
        "image": "" if str(image).startswith("data:") else image,
        "href": media_url(item),
        "mediaType": item.media_type,
        "year": item.release_datetime.year if item.release_datetime else None,
    }


def _counts(person_ids, tracked):
    """Distinct tracked items per person."""
    rows = (
        ItemPersonCredit.objects.filter(person_id__in=person_ids)
        .filter(item__in=Item.objects.filter(tracked).values("pk"))
        .values_list("person_id", "item_id")
        .distinct()
    )
    counts = Counter(person_id for person_id, _ in rows)
    return counts


class _Credit:
    """One credit of the centre title, stored or read from provider metadata."""

    __slots__ = ("department", "key", "person", "role", "role_type")

    def __init__(self, key, person, role_type, role, department):
        self.key, self.person, self.role_type, self.role, self.department = key, person, role_type, role, department


def _stored_credits(item):
    rows = (
        ItemPersonCredit.objects.filter(PRINCIPAL, item=item).select_related("person")
        .order_by("sort_order", "person__name")
    )
    return [_Credit(row.person_id, row.person, row.role_type, row.role, row.department) for row in rows]


def _metadata_credits(metadata, source):
    """Principal credits from a provider payload, for a title whose credits are not stored.

    A title opened from recommendations or search is not in the library, so
    nothing is stored for it; its page has the cast all the same. People already
    known keep their row (and their links to the library); the rest are shown
    from the payload and nothing is written.
    """
    from app.credits import _normalize_credit_rows

    if not isinstance(metadata, dict):
        return []
    cast = [row for row in _normalize_credit_rows(metadata.get("cast")) if row["name"]]
    cast.sort(key=lambda row: row["sort_order"] if row["sort_order"] is not None else CAST_POOL)
    crew = [row for row in _normalize_credit_rows(metadata.get("crew")) if row["name"] and row["role"] in KEY_JOBS]
    rows = [("cast", row) for row in cast[:CAST_POOL]] + [("crew", row) for row in crew]
    known = {
        person.source_person_id: person
        for person in Person.objects.filter(source=source, source_person_id__in=[row["person_id"] for _, row in rows])
    }
    credits = []
    for role_type, row in rows:
        person = known.get(row["person_id"])
        if person is None:
            person = Person(source=source, source_person_id=row["person_id"], name=row["name"], image=row["image"],
                            known_for_department=row["known_for_department"])
        credits.append(_Credit(person.pk or f"new:{row['person_id']}", person, role_type, row["role"], row["department"]))
    return credits


def _provider_metadata(media_type, source, media_id):
    """The title's provider payload (the detail page has just cached it), or None."""
    from app.providers import services

    try:
        return services.get_media_metadata(media_type, media_id, source)
    except Exception:  # noqa: BLE001 - without it the title simply has no map
        return None


def _centre(user, media_type, source, media_id, metadata=None, fetch=False):
    """``(item, credits, counts)`` of a centre title.

    ``counts`` is how many titles each person links: the tracked ones, plus this
    title when it is not one of them, so someone with a single film in the
    library still ties an untracked title to it.
    """
    item = Item.objects.filter(
        media_type=media_type, source=source, media_id=media_id, season_number__isnull=True,
    ).first() or Item.objects.filter(media_type=media_type, source=source, media_id=media_id).first()
    credits = _stored_credits(item) if item else []
    if not credits:
        if metadata is None and fetch:
            metadata = _provider_metadata(media_type, source, media_id)
        credits = _metadata_credits(metadata, source)
    tracked = _tracked_filter(user, CREDITED_TYPES)
    stored_ids = list({credit.key for credit in credits if isinstance(credit.key, int)})
    counts = _counts(stored_ids, tracked)
    if not (item and Item.objects.filter(tracked, pk=item.pk).exists()):
        for credit in credits:
            counts[credit.key] += 1
    return item, credits, counts, metadata


def item_has_shared_people(user, media_type, source, media_id, metadata=None):
    """True when someone credited on this item is credited on another title the user tracks."""
    if not getattr(user, "is_authenticated", False):
        return False
    _item, _credits, counts, _metadata = _centre(user, media_type, source, media_id, metadata)
    return any(count >= 2 for count in counts.values())  # noqa: PLR2004


def _main_role(credits):
    """Most frequent (role, department) of one person's credits."""
    if not credits:
        return "", ""
    ranked = Counter((role or "", department or "") for role, department in credits)
    return ranked.most_common(1)[0][0]


class PeopleGraphView(drf_views.APIView):
    """People and titles of the viewer's library, linked by stored credits.

    One of:
    - ``media_type``: people credited on at least two tracked titles of that
      type, each with the tracked item keys (library canvas clusters);
    - ``item`` (``media_type/source/media_id``): that title, its credited people
      with how many tracked titles each has, and those other titles;
    - ``person`` (``source:person_id``): that person's tracked titles and the
      other people credited on them who also appear elsewhere in the library.
    """

    @extend_schema(
        operation_id="getLibraryPeopleGraph",
        parameters=[
            OpenApiParameter(name="media_type", type=str, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="item", type=str, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="person", type=str, location=OpenApiParameter.QUERY),
        ],
        responses={200: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        """Return the requested slice of the library people graph."""
        params = request.query_params
        if params.get("media_type"):
            return self._library(request, params["media_type"])
        if params.get("item"):
            return self._centre_item(request, params["item"])
        if params.get("person"):
            return self._centre_person(request, params["person"])
        return Response({"detail": "media_type, item or person is required."}, status=400)

    def _library(self, request, media_type):
        if media_type not in CREDITED_TYPES:
            return Response({"people": [], "supported": False})
        tracked = _tracked_filter(request.user, [media_type])
        rows = (
            ItemPersonCredit.objects.filter(item__in=Item.objects.filter(tracked).values("pk"))
            .values_list(
                "person_id", "item__media_type", "item__source", "item__media_id",
                "role", "department",
            )
        )
        items_by_person = defaultdict(set)
        roles_by_person = defaultdict(list)
        for person_id, item_type, source, media_id, role, department in rows:
            items_by_person[person_id].add(item_key(item_type, source, media_id))
            roles_by_person[person_id].append((role, department))
        shared = sorted(
            (pid for pid, keys in items_by_person.items() if len(keys) >= 2),
            key=lambda pid: -len(items_by_person[pid]),
        )[:LIBRARY_PEOPLE_LIMIT]
        people = []
        for person in Person.objects.filter(pk__in=shared):
            role, department = _main_role(roles_by_person[person.pk])
            payload = _person_payload(person, len(items_by_person[person.pk]), role, department)
            payload["items"] = sorted(items_by_person[person.pk])
            people.append(payload)
        people.sort(key=lambda person: (-person["count"], person["name"]))
        return Response({"people": people, "supported": True})

    def _centre_item(self, request, key):
        parts = key.split("/")
        if len(parts) != 3:
            return Response({"detail": "item must be media_type/source/media_id."}, status=400)
        media_type, source, media_id = parts
        centre, credits, counts, metadata = _centre(request.user, media_type, source, media_id, fetch=True)
        if centre is None and not credits:
            return Response({"detail": "Unknown item."}, status=404)
        if centre is None:
            # Not in the catalogue yet: draw it from the payload, write nothing.
            centre = Item(media_type=media_type, source=source, media_id=media_id,
                          title=str((metadata or {}).get("title") or ""), image=str((metadata or {}).get("image") or ""))
        tracked = _tracked_filter(request.user, CREDITED_TYPES)
        people_by_id = {}
        roles = defaultdict(list)
        cast, crew = [], []
        for credit in credits:
            if credit.key not in people_by_id:
                people_by_id[credit.key] = credit.person
                (cast if credit.role_type == "cast" else crew).append(credit.key)
            roles[credit.key].append((credit.role, credit.department))
        # A series credits a director per episode: keep the lead of each job.
        crew.sort(key=lambda pid: min(JOB_RANK.get(role, 99) for role, _ in roles[pid]))
        cast = cast[:CAST_POOL]
        crew = crew[:8]
        # Always the top of the bill and the lead makers; the remaining places go
        # first to whoever links this title to others in the library, then by billing.
        ring = cast[:RING_ONE_BILLED] + crew[:RING_ONE_CREW]
        rest = [pid for pid in cast[RING_ONE_BILLED:] + crew[RING_ONE_CREW:]]
        order = {pid: index for index, pid in enumerate(rest)}
        rest.sort(key=lambda pid: (-min(counts.get(pid, 0), 2), -counts.get(pid, 0), order[pid]))
        ring += rest[:max(0, RING_ONE - len(ring))]

        centre_payload = _title_payload(centre, request.user)
        titles = {centre_payload["key"]: centre_payload}
        people, links = [], []
        person_keys = {}
        for pid in ring:
            role, department = _main_role(roles[pid])
            payload = _person_payload(people_by_id[pid], counts.get(pid, 0), role, department)
            person_keys[pid] = payload["key"]
            people.append(payload)
            links.append([payload["key"], centre_payload["key"]])

        # Ring two: other tracked titles of the people drawn. Titles that several
        # of them share come first (those are the relationships), then recent ones.
        shared = [pid for pid in ring if isinstance(pid, int) and counts.get(pid, 0) >= 2]  # noqa: PLR2004
        pairs = set(
            ItemPersonCredit.objects.filter(person_id__in=shared)
            .filter(item__in=Item.objects.filter(tracked).exclude(pk=centre.pk or 0).values("pk"))
            .values_list("person_id", "item_id")
        )
        by_item = defaultdict(list)
        for person_id, item_id in pairs:
            by_item[item_id].append(person_id)
        items = {item.pk: item for item in Item.objects.filter(pk__in=list(by_item))}
        ranked = sorted(
            by_item,
            key=lambda pk: (
                -len(by_item[pk]),
                -(items[pk].release_datetime.timestamp() if items[pk].release_datetime else 0),
                pk,
            ),
        )
        per_person = Counter()
        for pk in ranked:
            if len(titles) > RING_TWO:
                break
            open_people = [pid for pid in by_item[pk] if per_person[pid] < TITLES_PER_PERSON]
            if not open_people:
                continue
            payload = _title_payload(items[pk], request.user)
            if payload["key"] in titles:
                continue
            titles[payload["key"]] = payload
            for pid in by_item[pk]:
                per_person[pid] += 1
                links.append([person_keys[pid], payload["key"]])
        return Response({
            "center": centre_payload["key"],
            "ring": [person["key"] for person in people],
            "titles": list(titles.values()),
            "people": people,
            "links": links,
        })

    def _centre_person(self, request, key):
        source, _, person_id = key.partition(":")
        person = Person.objects.filter(source=source, source_person_id=person_id).first()
        if person is None:
            return Response({"detail": "Unknown person."}, status=404)
        tracked = _tracked_filter(request.user, CREDITED_TYPES)
        credits = list(
            ItemPersonCredit.objects.filter(person=person)
            .filter(item__in=Item.objects.filter(tracked).values("pk"))
            .select_related("item")
            .order_by("-item__release_datetime")
        )
        items = {}
        roles = []
        for credit in credits:
            items.setdefault(credit.item_id, credit.item)
            roles.append((credit.role, credit.department))
        total = len(items)
        items = dict(list(items.items())[:PERSON_TITLES])
        role, department = _main_role(roles)
        centre = _person_payload(person, total, role, department)
        titles = {}
        links = []
        for item in items.values():
            payload = _title_payload(item, request.user)
            titles[item.pk] = payload
            links.append([centre["key"], payload["key"]])
        # Ring two: the principal people of these titles who worked with this
        # person most often (and appear on at least two tracked titles).
        co_credits = list(
            ItemPersonCredit.objects.filter(PRINCIPAL, item_id__in=list(items))
            .exclude(person=person)
            .values_list("person_id", "item_id", "role", "department")
        )
        together = defaultdict(set)
        co_roles = defaultdict(list)
        for person_pk, item_pk, co_role, co_department in co_credits:
            together[person_pk].add(item_pk)
            co_roles[person_pk].append((co_role, co_department))
        counts = _counts(list(together), tracked)
        chosen = sorted(
            (pk for pk in together if counts.get(pk, 0) >= 2),
            key=lambda pk: (-len(together[pk]), -counts.get(pk, 0), pk),
        )[:PERSON_COWORKERS]
        people = [centre]
        for other in Person.objects.filter(pk__in=chosen):
            o_role, o_department = _main_role(co_roles[other.pk])
            payload = _person_payload(other, counts[other.pk], o_role, o_department)
            people.append(payload)
            for item_pk in sorted(together[other.pk]):
                links.append([payload["key"], titles[item_pk]["key"]])
        return Response({
            "center": centre["key"],
            "ring": [title["key"] for title in titles.values()],
            "titles": list(titles.values()),
            "people": people,
            "links": links,
        })
