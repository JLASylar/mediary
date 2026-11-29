"""Copy for the Mediary library canvas and the detail-page people map.

Both islands read their data from the JSON API (`/api/v1/media/<type>/`,
`/api/v1/people/graph/`); this module only supplies translated labels and
links, so the pages stay upstream-mergeable.
"""

from django.urls import reverse
from django.utils.translation import pgettext

from app.mediary_home_model import mediary_home_labels

CTX = "mediary canvas"

# Provider genre names (TMDB, IGDB, ...) seen in libraries. Several providers
# spell the same genre differently; they share a label so they share a cluster.
GENRES = {
    "Action": "Action",
    "Action & Adventure": "Action",
    "Adventure": "Adventure",
    "Animation": "Animation",
    "Comedy": "Comedy",
    "Crime": "Crime",
    "Documentary": "Documentary",
    "Drama": "Drama",
    "Family": "Family",
    "Kids": "Family",
    "Fantasy": "Fantasy",
    "History": "History",
    "Horror": "Horror",
    "Music": "Music",
    "Mystery": "Mystery",
    "Romance": "Romance",
    "Science Fiction": "Science fiction",
    "Sci-Fi": "Science fiction",
    "Sci-Fi & Fantasy": "Science fiction",
    "Thriller": "Thriller",
    "TV Movie": "TV movie",
    "War": "War",
    "War & Politics": "War",
    "Western": "Western",
    "Reality": "Reality",
    "Talk": "Talk show",
    "News": "News",
    "Soap": "Soap",
    "Indie": "Indie",
    "Simulator": "Simulation",
    "Role-playing (RPG)": "Role-playing",
    "Puzzle": "Puzzle",
    "Strategy": "Strategy",
    "Real Time Strategy (RTS)": "Strategy",
    "Turn-based strategy (TBS)": "Strategy",
    "Tactical": "Strategy",
    "Shooter": "Shooter",
    "Platform": "Platformer",
    "Arcade": "Arcade",
    "Racing": "Racing",
    "Sport": "Sports",
    "Fighting": "Fighting",
    "Visual Novel": "Visual novel",
    "Card & Board Game": "Card and board",
    "Hack and slash/Beat 'em up": "Action",
    "Point-and-click": "Adventure",
    "Quiz/Trivia": "Puzzle",
    "Pinball": "Arcade",
    "MOBA": "Strategy",
    # TMDB answers in the interface language, so Chinese libraries carry these too.
    "动作": "Action",
    "动作冒险": "Action",
    "冒险": "Adventure",
    "动画": "Animation",
    "喜剧": "Comedy",
    "犯罪": "Crime",
    "纪录": "Documentary",
    "剧情": "Drama",
    "家庭": "Family",
    "儿童": "Family",
    "奇幻": "Fantasy",
    "历史": "History",
    "恐怖": "Horror",
    "音乐": "Music",
    "悬疑": "Mystery",
    "爱情": "Romance",
    "科幻": "Science fiction",
    "科幻奇幻": "Science fiction",
    "惊悚": "Thriller",
    "电视电影": "TV movie",
    "战争": "War",
    "战争政治": "War",
    "西部": "Western",
    "真人秀": "Reality",
    "脱口秀": "Talk show",
}


def _genre_labels():
    labels = {}
    names = {}
    for raw, name in GENRES.items():
        if name not in names:
            names[name] = pgettext("mediary genre", name)
        labels[raw] = names[name]
    return labels


def mediary_canvas_labels():
    """Every string the library canvas shows, translated."""
    p = lambda text: pgettext(CTX, text)  # noqa: E731 - keeps the catalogue entries readable
    return {
        "region": p("Library canvas"),
        "view": p("View"),
        "grid": p("Grid"),
        "canvas": p("Canvas"),
        "groupBy": p("Cluster by"),
        "modes": {
            "genre": p("Genre"),
            "decade": p("Decade"),
            "rating": p("My rating"),
            "status": p("Status"),
            "people": p("People"),
        },
        "search": p("Find on the canvas"),
        "searchHint": p("Type a title, then press Enter to fly to it"),
        "matches": p("%(count)s matches"),
        "noMatch": p("No title matches"),
        "zoomIn": p("Zoom in"),
        "zoomOut": p("Zoom out"),
        "fit": p("Show everything"),
        "loading": p("Loading %(loaded)s of %(total)s"),
        "count": p("%(count)s titles"),
        "titlesUnit": p("%(count)s titles"),
        "empty": p("Nothing matches these filters."),
        "failed": p("The canvas could not load. Switch to the grid or try again."),
        "retry": p("Retry"),
        "hint": p("Drag to move, pinch or scroll to zoom. Tap a poster for details; long press or right click for quick actions."),
        "unknownGenre": p("Genre unknown"),
        "otherGenres": p("Other genres"),
        "unknownYear": p("Year unknown"),
        "decade": p("%(decade)ss"),
        "unrated": p("Not rated"),
        "noStatus": p("No status"),
        "loosePeople": p("Others"),
        "personSub": p("%(role)s · %(count)s in your library"),
        "openPerson": p("Open %(name)s"),
        "moreActions": p("More actions"),
        "lowPowerNote": p("Showing the fast grid on this device. Switch to the canvas any time."),
        "roles": {
            "Acting": p("Actor"),
            "Directing": p("Director"),
            "Writing": p("Writer"),
            "Sound": p("Composer"),
            "Camera": p("Cinematography"),
            "Production": p("Producer"),
            "Editing": p("Editor"),
            "Creator": p("Creator"),
            "Crew": p("Crew"),
        },
        "genres": _genre_labels(),
    }


def mediary_people_map_labels():
    """Every string the detail-page people map shows, translated."""
    p = lambda text: pgettext("mediary people map", text)  # noqa: E731
    canvas = mediary_canvas_labels()
    return {
        "region": p("People map"),
        "list": p("List"),
        "map": p("Map"),
        "view": p("Cast and crew view"),
        "count": p("%(name)s · %(count)s in your library"),
        "titles": p("%(count)s titles"),
        "back": p("Back"),
        "reset": p("Back to this title"),
        "openTitle": p("Open %(title)s"),
        "openPerson": p("Open the page of %(name)s"),
        "centre": p("Centred on %(name)s"),
        "hint": p("Click a person to centre the map on them. Hover or tap to trace a link."),
        "touchHint": p("Tap a person to trace their links, tap again to centre on them."),
        "loading": p("Loading the map…"),
        "empty": p("Nobody from this title appears elsewhere in your library yet."),
        "failed": p("The map could not be loaded."),
        "more": p("+%(count)s more"),
        "roles": canvas["roles"],
    }


def mediary_canvas_props(media_type, layout):
    """Props for the library canvas island on one media list page."""
    return {
        "mediaType": media_type,
        "serverLayout": layout,
        "apiPath": f"/api/v1/media/{media_type}/",
        "peoplePath": "/api/v1/people/graph/",
        "listPath": reverse("medialist", args=[media_type]),
        "labels": mediary_canvas_labels(),
        "quickLabels": mediary_home_labels(),
    }


def mediary_people_map_props(media_type, source, media_id):
    """Props for the people map island on a detail page."""
    return {
        "item": f"{media_type}/{source}/{media_id}",
        "graphPath": "/api/v1/people/graph/",
        "labels": mediary_people_map_labels(),
    }
