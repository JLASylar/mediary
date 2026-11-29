"""Copy for the Mediary Home island (the signature sections above the Home rows).

The island reads its data from the existing JSON API; this module only supplies
translated labels and a few links, so the page stays upstream-mergeable.
"""

from django.urls import reverse
from django.utils.translation import pgettext

CTX = "mediary home"


def _status_labels(watch, play, read):
    return {"watch": watch, "play": play, "read": read}


def mediary_home_labels():
    """Return every string the Mediary Home island shows, translated."""
    p = lambda text: pgettext(CTX, text)  # noqa: E731 - keeps the catalogue entries readable
    return {
        "region": p("Now watching and playing"),
        "nowWatching": p("Now watching"),
        "nowPlaying": p("Now playing"),
        "nowReading": p("Now reading"),
        "recentlyFinished": p("Recently finished"),
        "planned": p("Up next on your list"),
        "previous": p("Previous"),
        "next": p("Next"),
        "hint": p("Drag, scroll or use the arrow keys to browse. Open the front poster for details."),
        "details": p("Details"),
        "progressPlusOne": p("Progress +1"),
        "nextEpisode": p("Watched the next episode"),
        "progress": p("Progress"),
        "thisYear": p("This year"),
        "asOf": p("As of %(date)s."),
        "films": p("Films finished"),
        "series": p("Series finished"),
        "games": p("Games finished"),
        "hours": p("Hours watched and played"),
        "finished": p("Finished this year"),
        "unitTitles": p("titles"),
        "unitHours": p("hours"),
        "unitGames": p("games"),
        "seeAll": p("See all %(count)s"),
        "watchlist": p("Watchlist"),
        "backlog": p("Still going"),
        "queued": p("waiting"),
        "wallHintHover": p("Move your pointer over the wall and the posters lift. Open any of them directly."),
        "wallHintTouch": p("Scroll and the wall tilts with you. Open any poster directly."),
        "openList": p("Open the list"),
        "shelves": p("Your shelves"),
        "shelvesHint": p("These are the rows from your Home settings."),
        "editShelves": p("Edit Home rows"),
        "all": p("All"),
        "rowEmpty": p("Nothing here yet."),
        "rowFailed": p("This row could not be loaded."),
        "retry": p("Retry"),
        "quickActions": p("Quick actions"),
        "moreActions": p("More actions"),
        "score": p("Score"),
        "clearScore": p("Clear score"),
        "close": p("Close"),
        "saved": p("Saved"),
        "statusSaved": p("%(title)s: %(status)s"),
        "scoreSaved": p("Scored %(score)s"),
        "scoreCleared": p("Score cleared"),
        "progressSaved": p("Progress updated"),
        "failed": p("Could not save. Please try again."),
        "empty": p("Nothing in progress yet. Start something from your library and it will appear here."),
        "openLibrary": p("Open your library"),
        "status": {
            "In progress": _status_labels(p("Watching"), p("Playing"), p("Reading")),
            "Planning": _status_labels(p("Want to watch"), p("Want to play"), p("Want to read")),
            "Completed": _status_labels(p("Watched"), p("Beaten"), p("Read")),
            "Paused": _status_labels(p("Paused"), p("Paused"), p("Paused")),
            "Dropped": _status_labels(p("Dropped"), p("Dropped"), p("Dropped")),
        },
        "types": {
            "movie": p("Film"),
            "tv": p("Series"),
            "season": p("Season"),
            "anime": p("Anime"),
            "manga": p("Manga"),
            "game": p("Game"),
            "book": p("Book"),
            "comic": p("Comic"),
            "boardgame": p("Board game"),
        },
    }


def mediary_home_props(home_props):
    """Home props plus what the Mediary island needs on top of them."""
    props = dict(home_props or {})
    props["mediary"] = {
        "labels": mediary_home_labels(),
        "historyHref": reverse("history"),
        "statisticsHref": reverse("statistics"),
        # The island appends ?status=... for the type it links to.
        "libraryHref": reverse("medialist", args=["movie"]).rsplit("/", 1)[0] + "/",
        "settingsHref": props.get("settingsUrl") or "/settings/home-screen",
    }
    return props
