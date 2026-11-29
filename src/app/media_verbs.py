"""Wording that depends on what you do with a title: watch, play, read or listen.

English mostly gets away with one word ("In Progress", "Completed", "Played")
for every media type. Other languages do not: in Chinese a film is 看, a game
is 玩, a book is 读 and an album is 听. Each label here is therefore looked up
with a message context per family, so a catalog can give four translations
while the English text stays exactly what it was.

Used by templates through ``app.templatetags.verb_tags`` and by the views that
build labels in Python. When the media type is unknown or mixed (a custom list,
the calendar, a filter over every type) the plain context-free label is used.
"""

import re

from django.utils.translation import gettext as _
from django.utils.translation import ngettext, pgettext

from app.models import MediaTypes, Status

WATCH = "watch"
PLAY = "play"
READ = "read"
LISTEN = "listen"

_FAMILY_BY_TYPE = {
    MediaTypes.TV.value: WATCH,
    MediaTypes.SEASON.value: WATCH,
    MediaTypes.EPISODE.value: WATCH,
    MediaTypes.MOVIE.value: WATCH,
    MediaTypes.ANIME.value: WATCH,
    MediaTypes.VIDEO.value: WATCH,
    MediaTypes.GAME.value: PLAY,
    MediaTypes.BOARDGAME.value: PLAY,
    MediaTypes.BOOK.value: READ,
    MediaTypes.MANGA.value: READ,
    MediaTypes.COMIC.value: READ,
    MediaTypes.COMIC_ISSUE.value: READ,
    MediaTypes.MUSIC.value: LISTEN,
    MediaTypes.PODCAST.value: LISTEN,
}


def verb_family(media_type):
    """Return "watch", "play", "read" or "listen", or None when unknown."""
    return _FAMILY_BY_TYPE.get(str(media_type or ""))


def _watch_status(status):
    return {
        Status.IN_PROGRESS.value: pgettext("watch status", "In Progress"),
        Status.PLANNING.value: pgettext("watch status", "Planning"),
        Status.COMPLETED.value: pgettext("watch status", "Completed"),
        Status.PAUSED.value: pgettext("watch status", "Paused"),
        Status.DROPPED.value: pgettext("watch status", "Dropped"),
    }.get(status)


def _play_status(status):
    return {
        Status.IN_PROGRESS.value: pgettext("play status", "In Progress"),
        Status.PLANNING.value: pgettext("play status", "Planning"),
        Status.COMPLETED.value: pgettext("play status", "Completed"),
        Status.PAUSED.value: pgettext("play status", "Paused"),
        Status.DROPPED.value: pgettext("play status", "Dropped"),
    }.get(status)


def _read_status(status):
    return {
        Status.IN_PROGRESS.value: pgettext("read status", "In Progress"),
        Status.PLANNING.value: pgettext("read status", "Planning"),
        Status.COMPLETED.value: pgettext("read status", "Completed"),
        Status.PAUSED.value: pgettext("read status", "Paused"),
        Status.DROPPED.value: pgettext("read status", "Dropped"),
    }.get(status)


def _listen_status(status):
    return {
        Status.IN_PROGRESS.value: pgettext("listen status", "In Progress"),
        Status.PLANNING.value: pgettext("listen status", "Planning"),
        Status.COMPLETED.value: pgettext("listen status", "Completed"),
        Status.PAUSED.value: pgettext("listen status", "Paused"),
        Status.DROPPED.value: pgettext("listen status", "Dropped"),
    }.get(status)


_STATUS_BY_FAMILY = {
    WATCH: _watch_status,
    PLAY: _play_status,
    READ: _read_status,
    LISTEN: _listen_status,
}


def _in_progress_value(family):
    """Return the stored spelling "In progress", for sentences that quote the value."""
    if family == WATCH:
        return pgettext("watch status", "In progress")
    if family == PLAY:
        return pgettext("play status", "In progress")
    if family == READ:
        return pgettext("read status", "In progress")
    if family == LISTEN:
        return pgettext("listen status", "In progress")
    return _("In progress")


def status_label(status, media_type=None, *, raw=False):
    """Return the readable tracking status, worded for the media type.

    Mirrors ``media_status_readable``: an empty status reads "No Status" and a
    value that is not a tracking status (provider data) is returned as it is.
    ``raw`` keeps the stored English spelling ("In progress") for sentences
    that have always quoted the value itself.
    """
    if not status:
        return _("No Status")
    try:
        value = Status(status).value
    except ValueError:
        return str(status)
    family = verb_family(media_type)
    generic = Status(value).label
    if raw and value == Status.IN_PROGRESS.value:
        generic = value
        label = _in_progress_value(family)
    else:
        lookup = _STATUS_BY_FAMILY.get(family)
        label = lookup(value) if lookup else None
    # A catalog without the family entry returns the English text; the plain
    # translated label is the better fallback then.
    if not label or label == generic:
        return _(generic)
    return label


def status_options(media_type=None):
    """Return every tracking status as ``(value, label)`` for the media type."""
    return [(value, status_label(value, media_type)) for value, _label in Status.choices]


def past_verb(media_type):
    """Return the lower-case past verb for a sentence: watched, played, read, listened."""
    family = verb_family(media_type)
    if family == PLAY:
        return _("played")
    if family == READ:
        # "read" is also the present tense, so the past needs its own entry.
        worded = pgettext("past tense", "read")
        return _("read") if worded == "read" else worded
    if family == LISTEN:
        return _("listened")
    return _("watched")


def done_label(media_type, *, listened=False):
    """Return the word shown before a history timestamp: Watched, Played, Read, Listened."""
    family = LISTEN if listened else verb_family(media_type)
    if family == WATCH:
        return _("Watched")
    if family == PLAY:
        return _("Played")
    if family == LISTEN:
        return _("Listened")
    worded = pgettext("past tense", "Read")
    return _("Read") if worded == "Read" else worded


def times_label(media_type, count):
    """Return "Watched once" / "Played 3 times" worded for the media type."""
    family = verb_family(media_type)
    once = count == 1
    if family == PLAY:
        if once:
            return pgettext("game activity", "Played once")
        return pgettext("game activity", "Played %(value_1)s times") % {"value_1": count}
    if family == READ:
        return _("Read once") if once else _("Read %(value_1)s times") % {"value_1": count}
    if family == LISTEN:
        return _("Listened once") if once else _("Listened %(value_1)s times") % {"value_1": count}
    return _("Watched once") if once else _("Watched %(value_1)s times") % {"value_1": count}


def now_heading(media_type=None):
    """Return the Home card heading for something in progress right now.

    English always reads "Now Playing". A manual check-in knows its media type,
    so a catalog can say "now watching", "now playing (a game)" or "now reading";
    without a type (media server playback) the plain heading is used.
    """
    family = verb_family(media_type)
    heading = None
    if family == WATCH:
        heading = pgettext("watch", "Now Playing")
    elif family == PLAY:
        heading = pgettext("play", "Now Playing")
    elif family == READ:
        heading = pgettext("read", "Now Playing")
    if not heading or heading == "Now Playing":
        return _("Now Playing")
    return heading


_PLAY_COUNT_RE = re.compile(r"(\d+) plays?")


def display_text(text):
    """Return stored English display text in the active language.

    The formatters and the history cache keep durations ("1h 44min") and board
    game play counts ("3 plays") in English because they are cached, compared
    and parsed back. Cards and history lines only show them, so they are
    translated here, at the point of display. Anything else is returned as is.
    """
    if not text:
        return text
    # Imported here: detail_i18n pulls in the statistics tables.
    from app.detail_i18n import localize_durations_in

    value = str(text)
    plays = _PLAY_COUNT_RE.fullmatch(value)
    if plays:
        count = int(plays.group(1))
        return ngettext("%(count)s play", "%(count)s plays", count) % {"count": count}
    return localize_durations_in(value)
