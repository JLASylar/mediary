"""Copy for the Mediary 「记一笔」 quick log sheet and the detail page action bar.

Labels only; the sheet reads and writes through the public /api/v1/ endpoints.
"""

from django.utils.translation import pgettext

from app.mediary_home_model import mediary_home_labels

CTX = "mediary quick log"


def quicklog_labels():
    """Every string the quick log sheet shows, translated."""
    p = lambda text: pgettext(CTX, text)  # noqa: E731 - keeps the catalogue entries readable
    return {
        "title": p("Quick log"),
        "close": p("Close"),
        "back": p("Back to search"),
        "searchLabel": p("Search for a title"),
        "placeholder": p("What did you watch, play or read?"),
        "hint": p("Type at least two characters. Pick a type to also find titles not in your library."),
        "searching": p("Searching…"),
        "noResults": p("Nothing found. Try another type or spelling."),
        "pickTypeForNew": p("Pick a type above to find titles that are not in your library yet."),
        "typeLabel": p("Media type"),
        "allTypes": p("All"),
        "inLibrary": p("In your library"),
        "notInLibrary": p("Not in your library yet"),
        "addNew": p("Add to your library"),
        "loading": p("Loading…"),
        "now": p("Now: "),
        "noStatus": p("No status"),
        "statusLabel": p("Status"),
        "scoreLabel": p("Score"),
        "unrated": p("Not rated"),
        "progressLabel": p("Progress"),
        "progressMinus": p("One less"),
        "progressPlus": p("One more"),
        "fullEdit": p("Full edit"),
        "save": p("Save"),
        "saving": p("Saving…"),
        "saved": p("Logged: %(title)s"),
        "saveFailed": p("Could not save. Please try again."),
        "manualNotSupported": p("Add manual entries from their own page."),
        "types": {
            "movie": p("Movie"),
            "tv": p("TV show"),
            "anime": p("Anime"),
            "game": p("Game"),
            "book": p("Book"),
            "manga": p("Manga"),
        },
        "typeNames": {
            "season": p("Season"),
            "boardgame": p("Board game"),
            "comic": p("Comic"),
            "podcast": p("Podcast"),
            "music": p("Music"),
        },
        "units": {
            "episodes": p("episodes"),
            "chapters": p("chapters"),
            "pages": p("pages"),
            "issues": p("issues"),
        },
        "status": mediary_home_labels()["status"],
        # Detail page sticky bar
        "rate": p("Rate"),
        "plusOne": p("+1"),
        "plusOneLabel": p("Add one to progress"),
        "setStatus": p("Set status"),
        "progressSaved": p("Progress updated"),
        "actionBar": p("Quick actions"),
    }
