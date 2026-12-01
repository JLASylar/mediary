"""What the Mediary top navigation shows, as plain data for the shared React shell.

The links come from ``sidebar_model`` so the floating top bar, the phone tab bar
and the retired sidebar agree on the same destinations, order and active page.
Nothing the sidebar offered is dropped: media types (with their saved views)
sit under Library, the secondary pages under More, settings and logout under the
account menu.
"""

from django.templatetags.static import static
from django.utils.translation import gettext as _
from django.utils.translation import pgettext

from app.icon_specs import file_icon
from app.mediary_quicklog_model import quicklog_labels
from app.sidebar_model import sidebar_model

# Pages that get their own top-level slot; the rest of the sidebar's secondary
# links go under "More".
TOP_LEVEL = ("statistics", "calendar")


def _entry(item):
    entry = {
        "key": item.get("key") or item.get("pinKey") or item["href"],
        "label": str(item["label"]),
        "href": item["href"],
        "icon": item.get("icon"),
        "active": bool(item.get("active")),
    }
    views = item.get("views") or []
    if views:
        entry["views"] = [
            {"label": view["name"], "href": view["href"], "active": bool(view["current"])}
            for view in views
        ]
        entry["active"] = entry["active"] or any(view["current"] for view in views)
    return entry


def topnav_model(request, user, media_type, global_search):
    """Return sections, menus, account entries and labels for the top bar."""
    side = sidebar_model(request, user, media_type)
    primary = side["primary"]
    home = _entry(primary[0])
    discover = next(
        (_entry(item) for item in primary[1:] if item["type"] == "link" and "discover" in item["href"]),
        None,
    )
    types = [_entry(item) for item in primary[1:] if not (discover and item["href"] == discover["href"])]
    secondary = {item["pinKey"]: _entry(item) for item in side["secondary"]}

    library = {
        "key": "library",
        "label": pgettext("navigation", "Library"),
        "href": types[0]["href"] if types else home["href"],
        "icon": file_icon("four-square"),
        "active": any(entry["active"] for entry in types),
        "menu": types,
    }
    sections = [{**home, "key": "home"}, library]
    if discover:
        sections.append({**discover, "key": "discover"})
    sections += [{**secondary[key], "key": key} for key in TOP_LEVEL]
    more_items = [{**entry, "key": key} for key, entry in secondary.items() if key not in TOP_LEVEL]
    more = {
        "key": "more",
        "label": pgettext("navigation", "More"),
        "icon": file_icon("ellipsis"),
        "active": any(entry["active"] for entry in more_items),
        "menu": more_items,
    }

    name = (getattr(user, "username", "") or "").strip()
    bottom = side["bottom"]
    return {
        "wordmark": "Mediary",
        # The door-and-cat mark: the light variant sits on the light theme's pale bar.
        "mark": static(
            "img/mediary-mark-light.svg" if getattr(user, "theme", "") == "light" else "img/mediary-mark.svg",
        ),
        "homeHref": home["href"],
        "sections": sections,
        "more": more,
        "account": {
            "name": name,
            "initial": (name[:1] or "?").upper(),
            "items": [
                {**_entry(bottom["settings"]), "key": "settings"},
                {**_entry(bottom["appearance"]), "key": "appearance"},
                {**_entry(bottom["thanks"]), "key": "thanks"},
            ],
            "logoutAction": bottom["logoutAction"],
            "logoutIcon": bottom["logoutIcon"],
            "active": bool(bottom["settings"]["active"] or bottom["appearance"]["active"]),
            # Only light and dark flip; "system" now renders Mediary, not the OS scheme.
            "themeToggle": getattr(user, "theme", "") in ("light", "dark"),
        },
        "csrfToken": side["csrfToken"],
        "search": global_search,
        "icons": {
            "search": file_icon("magnifying-glass"),
            "chevron": file_icon("chevron-down"),
            "home": home["icon"],
            "stats": secondary["statistics"]["icon"],
            "user": file_icon("person"),
            "theme": file_icon("sun"),
            "close": file_icon("x"),
            "camera": file_icon("camera"),
            "plus": file_icon("plus"),
        },
        "labels": {
            "navigation": _("Navigation"),
            "home": home["label"],
            "library": pgettext("navigation", "Library"),
            "more": pgettext("navigation", "More"),
            "me": pgettext("navigation", "Me"),
            "search": _("Search"),
            "searchHint": pgettext("navigation", "Search your library…"),
            "statistics": secondary["statistics"]["label"],
            "logout": _("Logout"),
            "account": _("Account"),
            "close": _("Close"),
            "mediaTypes": _("Media types"),
            "toggleTheme": _("Toggle theme"),
            "quickLog": pgettext("mediary quick log", "Quick log"),
            "quickLogShort": pgettext("mediary quick log", "Log"),
        },
        # Mediary P5: the 「记一笔」 sheet the shell opens (top bar, tab bar, detail action bar).
        "quickLog": quicklog_labels(),
    }
