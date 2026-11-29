"""Settings navigation as plain data for the shared React page composition.

The Django settings navigation, the Expo settings tab and the shared
``frontend/pages/SettingsView.jsx`` read the same groups, item order, labels,
permissions and URLs. Icons travel as parsed shapes, never as markup.
"""

from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_noop

from app.icon_specs import file_icon

# (group id, group title, [(item id, label, page id, icon file, url name)])
# Labels are English msgids, translated per request in settings_view_model.
SETTINGS_NAVIGATION = [
    (
        "general",
        gettext_noop("General"),
        [
            ("account", gettext_noop("Account"), "settingsAccount", "person", "account"),
            (
                "preferences",
                gettext_noop("Preferences"),
                "settingsPreferences",
                "vertical-sliders",
                "preferences",
            ),
            (
                "notifications",
                gettext_noop("Notifications"),
                "settingsNotifications",
                "bell",
                "notifications",
            ),
        ],
    ),
    (
        "display",
        gettext_noop("Display"),
        [
            ("appearance", gettext_noop("Appearance"), "settingsAppearance", "sun", "appearance"),
            ("cards", gettext_noop("Media Cards"), "settingsCards", "grid", "cards"),
            ("sidebar", gettext_noop("Sidebar"), "settingsSidebar", "sidebar", "sidebar"),
            ("home", gettext_noop("Home Screen"), "settingsHome", "house", "home_screen"),
        ],
    ),
    (
        "providers-data",
        gettext_noop("Providers & Data"),
        [
            ("providers", gettext_noop("Providers"), "providers", "database", "providers"),
            (
                "activity",
                gettext_noop("Activity"),
                "providerActivity",
                "clock",
                "provider_activity",
            ),
            (
                "data",
                gettext_noop("Data Management"),
                "settingsData",
                "database",
                "data_management",
            ),
            (
                "access",
                gettext_noop("Access & Tokens"),
                "settingsAccess",
                "padlock",
                "access_tokens",
            ),
        ],
    ),
    (
        "system",
        gettext_noop("System"),
        [
            ("advanced", gettext_noop("Advanced"), "settingsAdvanced", "shield-alert", "advanced"),
            (
                "users",
                gettext_noop("Users"),
                "settingsUsers",
                "persons",
                "manage_users",
            ),
            ("about", gettext_noop("About"), "settingsAbout", "info", "about"),
        ],
    ),
]

# Resolver url names that render under the settings shell.
PAGE_BY_URL_NAME = {
    "account": ("settingsAccount", "account"),
    "preferences": ("settingsPreferences", "preferences"),
    "notifications": ("settingsNotifications", "notifications"),
    "appearance": ("settingsAppearance", "appearance"),
    "cards": ("settingsCards", "cards"),
    "cards_type": ("settingsCards", "cards"),
    "cards_preview": ("settingsCards", "cards"),
    "sidebar": ("settingsSidebar", "sidebar"),
    "home_screen": ("settingsHome", "home"),
    "providers": ("providers", "providers"),
    "provider_detail": ("providers", "providers"),
    "provider_activity": ("providerActivity", "activity"),
    "data_management": ("settingsData", "data"),
    "rss_settings": ("settingsData", "data"),
    "access_tokens": ("settingsAccess", "access"),
    "oauth_applications": ("settingsAccess", "access"),
    "advanced": ("settingsAdvanced", "advanced"),
    "about": ("settingsAbout", "about"),
    "manage_users": ("settingsUsers", "users"),
}


def settings_view_model(request):
    """Return the shared settings page, navigation, URLs and icon shapes."""
    url_name = getattr(request.resolver_match, "url_name", "")
    page, active = PAGE_BY_URL_NAME.get(url_name, ("", ""))
    navigation = []
    for group_id, title, items in SETTINGS_NAVIGATION:
        navigation.append(
            {
                "id": group_id,
                "title": str(_(title)),
                "items": [
                    {
                        "id": item_id,
                        "label": str(_(label)),
                        "page": page_id,
                        "icon": icon,
                        "iconSpec": file_icon(icon),
                        "url": reverse(url_name_value),
                        **({"permission": "superuser"} if item_id == "users" else {}),
                    }
                    for item_id, label, page_id, icon, url_name_value in items
                    if item_id != "users" or request.user.is_superuser
                ],
            }
        )
    return {
        "page": page,
        "active": active,
        "navigation": navigation,
        "availablePages": [
            item["page"] for group in navigation for item in group["items"]
        ],
        "permissions": {"superuser": bool(request.user.is_superuser)},
        "labels": {
            "title": str(_("Settings")),
            "subtitle": str(_("Configure your account and preferences")),
            "menu": str(_("Menu")),
            "serverOnly": str(_("Server only")),
        },
        "icons": {"chevron": file_icon("chevron-down")},
    }
