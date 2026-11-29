"""Provider navigation for capabilities exposed in the settings pages.

Keep credential metadata in the existing registry; this module describes the
other settings surfaces and their existing deep links.
"""

from django.utils.translation import gettext as _
from django.utils.translation import gettext_noop

from app.providers import credentials

# Values are the import modal slug and the media tags used by that modal.
IMPORTS = {
    "plex": ("Plex", "screen music"),
    "radarr": ("Radarr", "screen"),
    "sonarr": ("Sonarr", "screen"),
    "stremio": ("Stremio", "screen"),
    "audiobookshelf": ("Audiobookshelf", "books podcasts"),
    "kavita": ("Kavita", "reading"),
    "komga": ("Komga", "reading"),
    "storyteller": ("Storyteller", "reading"),
    "koreader": ("KOReader", "reading"),
    "mylar": ("Mylar3", "reading"),
    "kapowarr": ("Kapowarr", "reading"),
    "pocketcasts": ("Pocket Casts", "podcasts"),
    "gpodder": ("GPodder", "podcasts"),
    "lastfm": ("Last.fm", "music"),
    "koito": ("Koito", "music"),
    "trakt": ("Trakt", "screen"),
    "mdblist": ("MDBList", "screen"),
    "simkl": ("SIMKL", "screen anime_manga"),
    "mal": ("MyAnimeList", "anime_manga"),
    "anilist": ("AniList", "anime_manga"),
    "kitsu": ("Kitsu", "anime_manga"),
    "mangabaka": ("MangaBaka", "anime_manga"),
    "yamtrack_native": (
        "Yamtrack CSV",
        "screen anime_manga reading games podcasts music",
    ),
    "clz": ("CLZ", "screen reading games"),
    "hltb": ("HowLongToBeat", "games"),
    "playnite": ("Playnite", "games"),
    "grouvee": ("Grouvee", "games"),
    "steam": ("Steam", "games"),
    "xbox": ("Xbox", "games"),
    "psn": ("PlayStation", "games"),
    "imdb": ("IMDb", "screen"),
    "tvtime": ("TV Time", "screen"),
    "wetrakr": ("WeTrakr", "screen"),
    "goodreads": ("Goodreads", "reading"),
    "hardcover": ("Hardcover", "reading"),
    "storygraph": ("StoryGraph", "reading"),
    "youtube": ("YouTube", "screen"),
}

TRACKING = {
    "jellyfin": ("Jellyfin", "screen music"),
    "plex": ("Plex", "screen music"),
    "emby": ("Emby", "screen"),
    "kodi": ("Kodi", "screen"),
    "stremio": ("Stremio", "screen"),
    "seerr": ("Seerr", "screen"),
    "nuvio": ("Nuvio", "screen"),
    "navidrome": ("Navidrome", "music"),
}


# These import actions require a user-supplied export and cannot recur.
FILE_ONLY_IMPORTS = frozenset({
    "clz", "yamtrack_native", "hltb", "playnite", "grouvee", "imdb", "goodreads",
    "storygraph", "youtube", "wetrakr", "tvtime",
})
ONE_TIME_IMPORTS = FILE_ONLY_IMPORTS | {"mangabaka"}


# Persisted setup is distinct from file input and from an enabled operation.
ACCOUNT_IMPORTS = frozenset(
    {
        "plex",
        "radarr",
        "sonarr",
        "stremio",
        "audiobookshelf",
        "kavita",
        "komga",
        "storyteller",
        "koreader",
        "mylar",
        "kapowarr",
        "pocketcasts",
        "gpodder",
        "lastfm",
        "koito",
        "mdblist",
        "mal",
        "xbox",
        "psn",
    }
)
TAB_ORDER = (
    "overview",
    "connection",
    "metadata",
    "import",
    "tracking",
    "sync",
    "activity",
)
CAPABILITIES = ("metadata", "import", "tracking", "sync")
# Public access is independent of optional account credentials. Keep its scope
# explicit so a public feature never implies every provider API is public.
PUBLIC_ACCESS = {
    "steam": {
        "description": gettext_noop(
            "Game artwork uses a public API and does not require an API key."
        ),
        "capabilities": ("metadata",),
    },
}
MEDIA_CHOICES = (
    ("movie", gettext_noop("Movies")),
    ("tv", gettext_noop("TV Shows")),
    ("anime", gettext_noop("Anime")),
    ("manga", gettext_noop("Manga")),
    ("game", gettext_noop("Games")),
    ("boardgame", gettext_noop("Board Games")),
    ("book", gettext_noop("Books")),
    ("comic", gettext_noop("Comics")),
    ("music", gettext_noop("Music")),
    ("podcast", gettext_noop("Podcasts")),
    ("video", gettext_noop("Videos")),
)
IMPORT_MEDIA = {
    "plex": "movie tv music book",
    "radarr": "movie",
    "sonarr": "tv",
    "stremio": "movie tv",
    "audiobookshelf": "book podcast",
    "kavita": "book comic manga",
    "komga": "book comic",
    "storyteller": "book",
    "koreader": "book",
    "mylar": "comic",
    "kapowarr": "comic",
    "pocketcasts": "podcast",
    "gpodder": "podcast",
    "lastfm": "music",
    "koito": "music",
    "trakt": "movie tv",
    "mdblist": "movie tv",
    "simkl": "movie tv anime",
    "mal": "anime manga",
    "anilist": "anime manga",
    "kitsu": "anime manga",
    "mangabaka": "manga",
    "clz": "movie book comic game",
    "hltb": "game",
    "playnite": "game",
    "grouvee": "game",
    "steam": "game",
    "xbox": "game",
    "psn": "game",
    "imdb": "movie tv",
    "tvtime": "movie tv",
    "wetrakr": "movie tv",
    "goodreads": "book",
    "hardcover": "book",
    "storygraph": "book",
    "youtube": "video",
    "yamtrack_native": "movie tv anime manga game boardgame book comic music podcast video",
}
TRACKING_MEDIA = {
    "plex": "movie tv anime music book",
    "jellyfin": "movie tv anime music",
    "emby": "movie tv anime",
    "kodi": "movie tv anime",
    "stremio": "movie tv anime",
    "seerr": "movie tv",
    "nuvio": "movie tv",
    "navidrome": "music",
}
IMPORT_DESCRIPTIONS = {
    "plex": gettext_noop("Import watch and listen history from Plex."),
    "radarr": gettext_noop("Import owned movies from Radarr."),
    "sonarr": gettext_noop("Import owned TV shows from Sonarr."),
    "stremio": gettext_noop("Import watched movies and episodes from Stremio."),
    "audiobookshelf": gettext_noop("Import audiobook progress from Audiobookshelf."),
    "storyteller": gettext_noop("Import reading progress from Storyteller."),
    "koreader": gettext_noop("Sync book reading progress from a KOReader sync server."),
    "mylar": gettext_noop("Import owned comics from Mylar3."),
    "kapowarr": gettext_noop("Import owned comics from Kapowarr."),
    "pocketcasts": gettext_noop("Import podcast progress from Pocket Casts."),
    "gpodder": gettext_noop("Import podcast history from GPodder."),
    "lastfm": gettext_noop("Import listening history from Last.fm."),
    "koito": gettext_noop("Import listening history from a self-hosted Koito server."),
    "trakt": gettext_noop("Import movies and TV shows from Trakt."),
    "mdblist": gettext_noop("Import watch history and ratings from MDBList."),
    "simkl": gettext_noop("Import movies, TV shows and anime from Simkl."),
    "mal": gettext_noop("Import anime and manga from MyAnimeList."),
    "anilist": gettext_noop("Import anime and manga from AniList."),
    "kitsu": gettext_noop("Import anime and manga from Kitsu."),
    "mangabaka": gettext_noop("Import manga from a MangaBaka library."),
    "yamtrack": gettext_noop("Import a backup from Floppy."),
    "yamtrack_native": gettext_noop("Import a CSV export from Yamtrack."),
    "clz": gettext_noop("Import a CLZ (Collectorz) CSV or XML export."),
    "hltb": gettext_noop("Import games from HowLongToBeat."),
    "playnite": gettext_noop("Import a Playnite library CSV backup."),
    "grouvee": gettext_noop("Import games from Grouvee."),
    "steam": gettext_noop("Import games from Steam."),
    "xbox": gettext_noop("Sync played games and hours from Xbox."),
    "psn": gettext_noop("Sync played games and hours from PlayStation."),
    "imdb": gettext_noop("Import ratings from IMDB."),
    "tvtime": gettext_noop("Import watch history from a TV Time data export."),
    "wetrakr": gettext_noop("Import history, ratings, notes and lists from a WeTrakr data export."),
    "goodreads": gettext_noop("Import a backup from Goodreads."),
    "hardcover": gettext_noop("Import an export from Hardcover."),
    "storygraph": gettext_noop("Import an export from StoryGraph."),
    "youtube": gettext_noop("Import watch history from Google Takeout."),
    "kavita": gettext_noop("Sync book, comic and manga reading progress from Kavita."),
    "komga": gettext_noop("Sync book and comic reading progress from Komga."),
}

DESCRIPTIONS = {
    "playnite": gettext_noop("Import a Playnite library CSV backup."),
    "plex": gettext_noop("Import watch and listen history, receive playback events, and share webhook intake."),
    "jellyfin": gettext_noop("Import server history, receive playback events, and send watched state to your server."),
    "emby": gettext_noop("Receive playback events from your Emby server."),
    "kodi": gettext_noop("Receive playback events from Kodi."),
    "stremio": gettext_noop("Import watched state and track playback through the Floppy addon."),
    "seerr": gettext_noop("Receive request and approval events, with optional server request actions."),
    "nuvio": gettext_noop("Connect Nuvio playback tracking to Floppy's API."),
    "navidrome": gettext_noop("Receive listening scrobbles through the ListenBrainz-compatible API."),
    "musicbrainz": gettext_noop("Primary artist, album and track metadata for music."),
    "openlibrary": gettext_noop("Book search, editions and cover metadata."),
    "mangaupdates": gettext_noop("Manga catalog metadata from MangaUpdates."),
    "youtube": gettext_noop("Video metadata and watch-history file imports."),
}

# English msgids, like every description above: catalog() translates them for
# the language of the request, never at import time.
# Short, action-oriented summaries for the provider directory cards.
CARD_DESCRIPTIONS = {
    "anilist": gettext_noop("Import anime and manga lists."),
    "audiobookshelf": gettext_noop("Import audiobook progress."),
    "bgg": gettext_noop("Find metadata for board games."),
    "clz": gettext_noop("Import CLZ collection files."),
    "comicvine": gettext_noop("Find metadata for comics and issues."),
    "emby": gettext_noop("Track playback from your media server."),
    "goodreads": gettext_noop("Import reading history from a file."),
    "googlebooks": gettext_noop("Find book metadata and cover art."),
    "gpodder": gettext_noop("Import podcast listening history."),
    "gcd": gettext_noop("Find metadata for comics and issues."),
    "grouvee": gettext_noop("Import a game library from a file."),
    "hardcover": gettext_noop("Find books and import reads."),
    "hltb": gettext_noop("Import game history from a file."),
    "igdb": gettext_noop("Find game metadata and artwork."),
    "imdb": gettext_noop("Import your movie and TV ratings."),
    "jellyfin": gettext_noop("Import and track your plays."),
    "kapowarr": gettext_noop("Import comics from your collection."),
    "kavita": gettext_noop("Import your reading progress."),
    "kitsu": gettext_noop("Import anime and manga lists."),
    "kodi": gettext_noop("Track playback from your media player."),
    "koito": gettext_noop("Import music listening history."),
    "komga": gettext_noop("Import your reading progress."),
    "koreader": gettext_noop("Import your reading progress."),
    "lastfm": gettext_noop("Import listens and music data."),
    "libretro": gettext_noop("Find artwork for retro games."),
    "mangabaka": gettext_noop("Find manga and import your library."),
    "mangaupdates": gettext_noop("Find metadata for manga titles."),
    "mdblist": gettext_noop("Import your watch history and ratings."),
    "musicbrainz": gettext_noop("Find artist and album metadata."),
    "mal": gettext_noop("Import and sync anime and manga."),
    "mylar": gettext_noop("Import comics from your collection."),
    "navidrome": gettext_noop("Track your music listening."),
    "nuvio": gettext_noop("Playback tracking is not yet supported."),
    "openlibrary": gettext_noop("Find book metadata and cover art."),
    "opencritic": gettext_noop("Find critic scores for your games."),
    "playnite": gettext_noop("Import a game library from a file."),
    "psn": gettext_noop("Import your games and played hours."),
    "plex": gettext_noop("Import and track your plays."),
    "pocketcasts": gettext_noop("Import podcast progress."),
    "radarr": gettext_noop("Import movies from your library."),
    "screenscraper": gettext_noop("Find artwork for retro games."),
    "seerr": gettext_noop("Track requests and approvals."),
    "simkl": gettext_noop("Import your movies, shows and anime."),
    "sonarr": gettext_noop("Import TV shows from your library."),
    "steam": gettext_noop("Import your games and find artwork."),
    "steamgriddb": gettext_noop("Find game logos and backdrops."),
    "storygraph": gettext_noop("Import reading history from a file."),
    "storyteller": gettext_noop("Import your reading progress."),
    "stremio": gettext_noop("Import and track watched titles."),
    "thegamesdb": gettext_noop("Find logos and artwork for games."),
    "tvdb": gettext_noop("Find TV and anime metadata."),
    "tmdb": gettext_noop("Find metadata and sync ratings."),
    "trakt": gettext_noop("Import history and find trends."),
    "tvtime": gettext_noop("Import your watch history from a file."),
    "wetrakr": gettext_noop("Import and sync your activity."),
    "xbox": gettext_noop("Import your games and played hours."),
    "yamtrack_native": gettext_noop("Import a library from CSV."),
    "youtube": gettext_noop("Find videos and import history."),
}


def catalog():
    """Return declared capabilities without inferring them from credentials.

    Descriptions and media labels are translated here, so call this while the
    request's language is active and never cache the result across requests.
    """
    from app.config import MEDIA_TYPE_CONFIG
    from app.models import Sources

    result = {}
    for slug, (label, _tags) in IMPORTS.items():
        result[slug] = {
            "slug": slug,
            "label": label,
            "media_types": set(IMPORT_MEDIA[slug].split()),
            "import": True,
            "import_slug": "myanimelist" if slug == "mal" else slug,
            "connection": slug in ACCOUNT_IMPORTS,
        }
    for slug, (label, _tags) in TRACKING.items():
        item = result.setdefault(
            slug, {"slug": slug, "label": label, "media_types": set()}
        )
        item["media_types"].update(TRACKING_MEDIA[slug].split())
        item.update(tracking=True, connection=True, integration=True)
    for media_type, config in MEDIA_TYPE_CONFIG.items():
        if media_type in {"season", "episode", "comicissue"}:
            continue
        for source in config["sources"]:
            if source == Sources.MANUAL:
                continue
            slug = source.value
            item = result.setdefault(
                slug, {"slug": slug, "label": source.label, "media_types": set()}
            )
            item["media_types"].add(media_type)
            item.update(metadata=True, metadata_role="primary")
    for slug, spec in credentials.REGISTRY.items():
        item = result.setdefault(
            slug, {"slug": slug, "label": spec.label, "media_types": set()}
        )
        item.update(
            label=spec.label,
            description=_(spec.description),
            credential=True,
            connection=True,
            logo_slug=spec.logo_slug or slug,
        )
        if spec.group == credentials.GROUP_METADATA or slug in {"lastfm", "trakt"}:
            item["metadata"] = True
            item.setdefault("metadata_role", "supplemental")
            if not item["media_types"]:
                item["media_types"].update(
                    {"game"} if "games" in spec.media_tags else set()
                )
    result["jellyfin"]["import"] = True
    for slug in ("jellyfin", "emby", "kodi"):
        result[slug]["sync"] = True
    for slug in ("mal", "tmdb", "wetrakr", "simkl"):
        result[slug]["sync"] = True
    # Audiobookshelf supplies metadata for imported items, rather than acting as
    # the selectable search/default provider for books or podcasts.
    result["audiobookshelf"].update(metadata_role="imported", metadata_related_media={"book"})
    result["steam"].update(metadata=True, metadata_role="supplemental")
    result["trakt"]["media_types"].add("anime")
    result["libretro"] = {
        "slug": "libretro",
        "label": "Libretro",
        "media_types": {"game"},
        "description": _("Supplemental retro game artwork from the Libretro database."),
        "metadata": True,
        "metadata_role": "supplemental",
    }
    result["nuvio"].update(
        tracking=False,
        available=False,
        description=_(
            "A Floppy tracker has been proposed for Nuvio TV; no released Nuvio version supports it yet."
        ),
    )
    for item in result.values():
        slug = item["slug"]
        item["public_access"] = PUBLIC_ACCESS.get(slug)
        if "description" not in item:
            fallback = DESCRIPTIONS.get(slug) or IMPORT_DESCRIPTIONS.get(slug)
            item["description"] = (
                _(fallback)
                if fallback
                else _("Import your library and history from %(name)s.")
                % {"name": item["label"]}
            )
        if slug in DESCRIPTIONS and item.get("available", True):
            item["description"] = _(DESCRIPTIONS[slug])
        item["card_description"] = (
            _(CARD_DESCRIPTIONS[slug])
            if slug in CARD_DESCRIPTIONS
            else item["description"]
        )
        item["activity"] = bool(
            item.get("import")
            or item.get("sync")
            or slug in {"plex", "jellyfin", "stremio"}
        )
        item["capabilities"] = [key for key in CAPABILITIES if item.get(key)]
        item["tabs"] = [key for key in TAB_ORDER if key == "overview" or item.get(key)]
        item["media_labels"] = [
            _(label) for key, label in MEDIA_CHOICES if key in item["media_types"]
        ]
    return sorted(result.values(), key=lambda item: item["label"].casefold())


def activity_sources(slug):
    """Map a canonical provider to the existing import-history vocabulary."""
    return {
        "mal": {"myanimelist", "mal"},
        "jellyfin": {"jellyfin", "jellyfin_playback_reporting"},
        "yamtrack_native": {"yamtrack", "yamtrack_native"},
    }.get(slug, {slug})


_ACCOUNT_PROVIDERS = frozenset(
    {
        "plex",
        "jellyfin",
        "emby",
        "kodi",
        "stremio",
        "audiobookshelf",
        "kavita",
        "komga",
        "storyteller",
        "koreader",
        "pocketcasts",
        "gpodder",
        "lastfm",
        "koito",
        "mdblist",
        "mal",
        "xbox",
        "psn",
        "tmdb",
        "wetrakr",
    }
)
_SERVER_PROVIDERS = frozenset({"radarr", "sonarr", "mylar", "kapowarr"})


def provider_state(provider, user):
    """Describe saved setup and opt-ins without probing a remote service.

    Saved accounts and available API credentials are deliberately distinct from
    enabled operations. None of these labels promises that a service is healthy.
    """
    slug = provider["slug"]
    spec = credentials.REGISTRY.get(slug)
    credentials_available = bool(
        provider.get("credential") and credentials.is_configured(slug, user)
    )
    account = (
        getattr(user, f"{slug}_account", None)
        if slug in _ACCOUNT_PROVIDERS and slug != "jellyfin"
        else None
    )
    servers = (
        list(getattr(user, f"{slug}_instances").all())
        if slug in _SERVER_PROVIDERS
        else []
    )
    # Jellyfin may hold several connections (#2111). The first stands in where
    # one account's options are summarized; push and pull options are per
    # connection, and attention comes from any of them.
    if slug == "jellyfin":
        servers = list(user.jellyfin_accounts.all())
        account = servers[0] if servers else None
    account_saved = bool(account or servers)
    attention = bool(
        getattr(account, "connection_broken", False)
        or any(server.connection_broken for server in servers)
    )
    awaiting_authorization = bool(
        slug == "wetrakr"
        and account
        and account.device_code
        and not account.refresh_token
    )
    if slug == "seerr":
        account_saved = bool(
            user.seerr_url and user.seerr_api_key and user.seerr_user_id
        )
    if provider.get("available") is False:
        connection = "Not yet supported"
    elif attention:
        connection = "Needs attention"
    elif awaiting_authorization:
        connection = "Awaiting authorization"
    elif slug == "plex" and user.plex_webhook_last_received_at:
        connection = "Webhook events received"
    elif account_saved:
        connection = "Account saved"
    elif credentials_available and not (spec and spec.bundled_only):
        sources = {credentials.source_of(slug, field.name, user) for field in spec.fields if field.required} if spec else set()
        connection = "Bundled credentials available" if sources == {credentials.SOURCE_DEFAULT} else "Credentials available"
    elif provider.get("public_access"):
        connection = "Public API active"
    elif provider.get("connection"):
        connection = "Needs setup"
    else:
        connection = "No connection required"
    capabilities = dict.fromkeys(provider["capabilities"], "Available")
    if provider.get("import") and account_saved:
        capabilities["import"] = "Account saved"
    if slug == "jellyfin" and account:
        capabilities["import"] = (
            "Scheduled import enabled"
            if account.pull_history_enabled
            else "Scheduled import disabled"
        )
        capabilities["sync"] = (
            "Push options enabled"
            if account.push_watched_enabled or account.push_unwatched_enabled
            else "Push options disabled"
        )
    if slug == "seerr" and provider.get("tracking"):
        capabilities["tracking"] = "Enabled" if user.jellyseerr_enabled else "Disabled"
    if slug == "plex" and user.plex_webhook_last_received_at:
        capabilities["tracking"] = "Events received"
    if slug == "mal" and provider.get("sync"):
        capabilities["sync"] = (
            ("Enabled" if account.sync_enabled else "Disabled")
            if account
            else "Needs setup"
        )
    if slug in {"tmdb", "wetrakr", "simkl"} and provider.get("sync"):
        sync_saved, sync_waiting = account_saved, awaiting_authorization
        if slug == "simkl":
            # SIMKL's import has no saved account; this is the sending login.
            push_login = getattr(user, "simkl_account", None)
            sync_saved = bool(push_login)
            sync_waiting = bool(push_login and push_login.is_pending)
        bindings = user.sync_bindings.filter(
            client_kind=slug, status="active", kill_switch=False
        )
        enabled = any(
            "outbound" in (binding.approved_directions or [])
            and bool(binding.approved_capabilities)
            for binding in bindings
        )
        capabilities["sync"] = (
            ("Enabled" if enabled else "Not enabled")
            if sync_saved and not sync_waiting
            else "Needs setup"
        )
    return {
        "credentials_available": credentials_available,
        # An account a person links is separate from the API credentials Floppy
        # holds. Providers with one show "linked" and credentials separately.
        "account_linkable": slug in _ACCOUNT_PROVIDERS | _SERVER_PROVIDERS or slug == "seerr",
        "account_saved": account_saved,
        "attention": attention,
        "connection": connection,
        "connection_tone": "warning" if connection in {"Needs attention", "Awaiting authorization"} else
            "success" if connection in {"Account saved", "Credentials available", "Bundled credentials available", "Webhook events received", "Public API active"} else "neutral",
        "summary": connection if provider.get("connection") else "Available",
        "capabilities": capabilities,
    }
