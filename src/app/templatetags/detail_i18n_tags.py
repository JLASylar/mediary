"""Template filters that show provider vocabulary in the active language.

Thin wrappers over ``app.detail_i18n``; see that module for what each one
recognises. All of them return unrecognised values unchanged.
"""

from django import template

from app import detail_i18n

register = template.Library()


@register.filter
def localize_duration(value):
    """Show a formatted duration such as "1h 44m" in the active language."""
    return detail_i18n.localize_duration(value)


@register.filter
def localize_durations(value):
    """Translate the durations inside a longer text such as "Progress: 12h 05min"."""
    return detail_i18n.localize_durations_in(value)


@register.filter
def provider_status(value):
    """Show a provider status such as "Returning Series" in the active language."""
    return detail_i18n.localize_status(value)


@register.filter
def provider_format(value):
    """Show a provider format or game type such as "Remake" in the active language."""
    return detail_i18n.localize_format(value)


@register.filter
def localize_language(value):
    """Show a provider language name or ISO code in the active language."""
    return detail_i18n.localize_language(value)


@register.filter
def localize_country(value):
    """Show a provider country name or ISO code in the active language."""
    return detail_i18n.localize_country(value)


@register.filter
def credit_role(value):
    """Show a credit's department or job in the active language."""
    return detail_i18n.localize_credit_role(value)


@register.filter
def score_count(value):
    """Show a score chip's count text ("257 reviews") in the active language."""
    return detail_i18n.localize_score_count(value)


@register.filter
def critic_tier(value):
    """Show an OpenCritic tier ("Mighty") in the active language."""
    return detail_i18n.localize_critic_tier(value)


@register.filter
def import_note(value):
    """Show an importer's stock note ("Imported from Steam") in the active language."""
    return detail_i18n.localize_import_note(value)


@register.filter
def detail_value(value, key):
    """Show one provider detail value in the active language, by its field key."""
    return detail_i18n.localize_detail_value(key, value)


@register.filter
def promoted_country(value):
    """Show a country in the hero facts: its translated name, else the compact code."""
    from app.templatetags.app_tags import country_code, translate_detail_value

    return detail_i18n.localize_country(
        value, default=translate_detail_value(country_code(value)),
    )


@register.filter
def detail_field_label(key):
    """Return the heading for a provider detail field, by its key.

    The same labels the React sidebar card reads; a field with no label of its
    own falls back to its title-cased key looked up in the catalog.
    """
    from django.utils.translation import gettext, pgettext

    from app.detail_secondary_props import DETAIL_FIELD_LABELS

    label = dict(DETAIL_FIELD_LABELS).get(str(key))
    if label:
        return pgettext("detail field", label)
    return gettext(str(key).replace("_", " ").title())
