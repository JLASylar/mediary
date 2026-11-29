from django import template

from mediary_douban import lookup

register = template.Library()


@register.simple_tag
def douban_score(item):
    """Douban score for the detail page (``{rating, count, url}``) or None; never raises."""
    try:
        return lookup.detail_score(item)
    except Exception:
        return None
