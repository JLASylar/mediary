"""Template filters for wording that follows the media type (see app.media_verbs)."""

from django import template

from app import media_verbs

register = template.Library()


@register.filter
def media_status_for(media_status, media_type=None):
    """Return the readable status worded for the media type.

    ``{{ media.status|media_status_for:media.item.media_type }}``
    """
    return media_verbs.status_label(media_status, media_type)


@register.filter
def media_past_verb_for(media_type):
    """Return the past verb for a sentence about this media type."""
    return media_verbs.past_verb(media_type)


@register.filter
def now_playing_heading(card):
    """Return the Now Playing card heading, worded for a manual check-in's media type."""
    control = card.get("checkin_control") if hasattr(card, "get") else None
    media_type = control.get("media_type") if hasattr(control, "get") else None
    return media_verbs.now_heading(media_type)


@register.filter
def durations_local(value):
    """Return stored display text ("1h 44min", "3 plays") in the active language."""
    return media_verbs.display_text(value)
