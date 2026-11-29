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
CENTRE_PEOPLE_LIMIT = 40
PERSON_TITLES_LIMIT = 60
LIBRARY_PEOPLE_LIMIT = 400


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


def item_has_shared_people(user, media_type, source, media_id):
    """True when someone credited on this item is credited on another title the user tracks."""
    if not getattr(user, "is_authenticated", False):
        return False
    person_ids = list(
        ItemPersonCredit.objects.filter(
            item__media_type=media_type, item__source=source, item__media_id=media_id,
        ).values_list("person_id", flat=True).distinct()[:CENTRE_PEOPLE_LIMIT * 2]
    )
    if not person_ids:
        return False
    counts = _counts(person_ids, _tracked_filter(user, CREDITED_TYPES))
    return any(count >= 2 for count in counts.values())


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
        centre = Item.objects.filter(
            media_type=media_type, source=source, media_id=media_id, season_number__isnull=True,
        ).first() or Item.objects.filter(media_type=media_type, source=source, media_id=media_id).first()
        if centre is None:
            return Response({"detail": "Unknown item."}, status=404)
        tracked = _tracked_filter(request.user, CREDITED_TYPES)
        credits = list(
            ItemPersonCredit.objects.filter(item=centre).select_related("person")
            .order_by("sort_order", "person__name")
        )
        people_by_id = {}
        roles = defaultdict(list)
        for credit in credits:
            people_by_id.setdefault(credit.person_id, credit.person)
            roles[credit.person_id].append((credit.role, credit.department))
        counts = _counts(list(people_by_id), tracked)
        ranked = sorted(people_by_id, key=lambda pid: -counts.get(pid, 0))[:CENTRE_PEOPLE_LIMIT]
        links = []
        titles = {}
        centre_payload = _title_payload(centre, request.user)
        titles[centre_payload["key"]] = centre_payload
        people = []
        for pid in ranked:
            role, department = _main_role(roles[pid])
            payload = _person_payload(people_by_id[pid], counts.get(pid, 0), role, department)
            people.append(payload)
            links.append([payload["key"], centre_payload["key"]])
        # Ring two: the other tracked titles of the people who are shared.
        shared = [pid for pid in ranked if counts.get(pid, 0) >= 2]
        others = (
            ItemPersonCredit.objects.filter(person_id__in=shared)
            .filter(item__in=Item.objects.filter(tracked).exclude(pk=centre.pk).values("pk"))
            .select_related("item", "person")
            .order_by("-item__release_datetime")
        )
        per_person = Counter()
        seen_links = set()
        person_keys = {pid: f"p:{people_by_id[pid].source}:{people_by_id[pid].source_person_id}" for pid in shared}
        for credit in others:
            if per_person[credit.person_id] >= PERSON_TITLES_LIMIT:
                continue
            payload = titles.get("t:" + item_key(credit.item.media_type, credit.item.source, credit.item.media_id))
            if payload is None:
                payload = _title_payload(credit.item, request.user)
                titles[payload["key"]] = payload
            link = (person_keys[credit.person_id], payload["key"])
            if link in seen_links:
                continue
            seen_links.add(link)
            per_person[credit.person_id] += 1
            links.append(list(link))
        return Response({
            "center": centre_payload["key"],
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
        items = dict(list(items.items())[:PERSON_TITLES_LIMIT])
        role, department = _main_role(roles)
        centre = _person_payload(person, len(items), role, department)
        titles = {}
        links = []
        for item in items.values():
            payload = _title_payload(item, request.user)
            titles[item.pk] = payload
            links.append([centre["key"], payload["key"]])
        # Ring two: other people on these titles who also appear elsewhere in the library.
        co_credits = list(
            ItemPersonCredit.objects.filter(item_id__in=list(items))
            .exclude(person=person)
            .select_related("person")
        )
        co_people = {credit.person_id: credit.person for credit in co_credits}
        counts = _counts(list(co_people), tracked)
        co_roles = defaultdict(list)
        for credit in co_credits:
            co_roles[credit.person_id].append((credit.role, credit.department))
        people = [centre]
        seen = set()
        for credit in co_credits:
            if counts.get(credit.person_id, 0) < 2:
                continue
            other = co_people[credit.person_id]
            if credit.person_id not in seen:
                seen.add(credit.person_id)
                o_role, o_department = _main_role(co_roles[credit.person_id])
                people.append(_person_payload(other, counts[credit.person_id], o_role, o_department))
            link = [f"p:{other.source}:{other.source_person_id}", titles[credit.item_id]["key"]]
            if link not in links:
                links.append(link)
        return Response({
            "center": centre["key"],
            "titles": list(titles.values()),
            "people": people,
            "links": links,
        })
