"""Mediary fork template helpers (credits / source links)."""

from django import template
from django.conf import settings

register = template.Library()

UPSTREAM = {
    "floppy": "https://github.com/dannyvfilms/Floppy",
    "yamtrack": "https://github.com/FuzzyGrim/Yamtrack",
}


@register.simple_tag
def mediary_source_url():
    """Return this fork's public source repository (AGPL-3.0 section 13), one setting."""
    return getattr(settings, "MEDIARY_SOURCE_URL", "") or ""


@register.simple_tag
def mediary_upstream_url(name):
    """Return an upstream project's repository URL."""
    return UPSTREAM.get(name, "")


@register.simple_tag
def mediary_credit_links():
    """Safe anchor HTML for the upstream projects, for use inside blocktranslate."""
    from django.utils.html import format_html

    def link(name, label):
        return format_html('<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>', UPSTREAM[name], label)

    return {"floppy": link("floppy", "Floppy"), "yamtrack": link("yamtrack", "Yamtrack")}


NO_SYNOPSIS = {"no synopsis available", "no synopsis available."}


def is_no_synopsis_text(value):
    """Tell whether text is the English placeholder providers store as data (pages translate it)."""
    return str(value or "").strip().casefold() in NO_SYNOPSIS


@register.filter
def is_no_synopsis(value):
    """Template filter form of is_no_synopsis_text."""
    return is_no_synopsis_text(value)


QUICK_LOG_TYPES = {"movie", "tv", "season", "anime", "game", "book", "manga", "comic", "boardgame"}
INCREASABLE = {"tv", "season", "anime", "manga", "book", "comic"}
PROGRESS_UNITS = {"tv": "episodes", "season": "episodes", "anime": "episodes", "manga": "chapters", "book": "pages",
                  "comic": "issues"}


@register.simple_tag(takes_context=True)
def mediary_detail_action_props(context):
    """Props for the phone detail action bar (status / score / +1), or None when it does not apply."""
    from django.urls import NoReverseMatch, reverse

    from app.icon_specs import file_icon
    from app.mediary_quicklog_model import quicklog_labels

    user = context.get("user")
    item = context.get("match_item")
    media_type = context.get("media_type")
    if (
        not getattr(user, "is_authenticated", False)
        or context.get("public_view")
        or item is None
        or media_type not in QUICK_LOG_TYPES
    ):
        return None
    instance = context.get("current_instance")
    status = str(getattr(instance, "status", "") or "") or None if instance else None
    score = getattr(instance, "score", None) if instance else None
    progress = getattr(instance, "progress", None) if instance else None
    progress_url = ""
    if instance is not None and media_type in INCREASABLE and status == "In progress":
        try:
            progress_url = reverse("progress_edit", kwargs={"media_type": media_type, "instance_id": instance.id})
        except NoReverseMatch:
            progress_url = ""
    media = context.get("media") or {}
    max_progress = media.get("max_progress") if isinstance(media, dict) else None
    labels = quicklog_labels()
    unit = labels["units"].get(PROGRESS_UNITS.get(media_type, ""), "")
    progress_text = ""
    if progress_url and progress is not None:
        progress_text = f"{int(progress)}/{max_progress} {unit}".strip() if max_progress else f"{int(progress)} {unit}".strip()
    try:
        href = context.get("request").path
    except AttributeError:
        href = ""
    from app.templatetags.app_tags import display_title, image_url

    return {
        "model": {
            "identity": {
                "mediaType": media_type,
                "source": item.source,
                "mediaId": str(item.media_id),
                "seasonNumber": item.season_number if media_type == "season" else None,
            },
            "title": str(display_title(item, user) or item.title),
            "image": image_url(item.image) if item.image else "",
            "href": href,
            "tracked": instance is not None,
            "state": {
                "status": status,
                "score": float(score) if score is not None else None,
                "progress": float(progress) if progress is not None else None,
            },
            "canIncrease": bool(progress_url),
            "progressUrl": progress_url,
            "progressText": progress_text,
            "icons": {"star": file_icon("star"), "plus": file_icon("plus"), "status": file_icon("chevron-down")},
        },
        "labels": labels,
    }


@register.simple_tag(takes_context=True)
def mediary_detail_trail(context):
    """Way back up from a season or an episode: the show, then the season.

    A season page only offered a switch to its sibling seasons and an episode
    page nothing at all, so there was no link back to the show. The show's
    address is the page's own path cut at ``/season/``.
    """
    from django.utils.translation import gettext as _

    from app import zh_titles

    request = context.get("request")
    path = getattr(request, "path", "") or ""
    if "/season/" not in path:
        return []
    show_path, _sep, rest = path.partition("/season/")
    media = context.get("media") or {}
    get = media.get if isinstance(media, dict) else lambda key, default=None: getattr(media, key, default)
    title = get("tv_title") or get("show_title") or get("title") or ""
    source = get("source") or context.get("source")
    media_id = get("media_id") or context.get("media_id")
    show_type = "anime" if "/anime/" in show_path else "tv"
    if not title and source and media_id:
        # Episode pages carry no show record; the stored item has its title.
        from app.models import Item

        title = (
            Item.objects.filter(media_type=show_type, source=source, media_id=str(media_id))
            .values_list("title", flat=True)
            .first()
            or ""
        )
    try:
        title = zh_titles.lookup(source, show_type, media_id) or title
    except Exception:  # a missing titles file must not break the page
        pass
    trail = [{"label": title or _("TV show"), "href": show_path, "kind": "show"}]
    season, _sep, episode = rest.partition("/episode/")
    if episode and season.isdigit():
        label = _("Specials") if season == "0" else _("Season %(number)s") % {"number": season}
        trail.append({"label": label, "href": f"{show_path}/season/{season}", "kind": "season"})
    return trail
