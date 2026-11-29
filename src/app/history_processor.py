from django.apps import apps
from django.template.defaultfilters import pluralize
from django.utils.translation import gettext, pgettext

from app import config, helpers, media_verbs
from app.models import MediaTypes, Status
from app.templatetags import app_tags


def process_history_entries(history_records, media_type, media_entry_number, user):
    """Process all history records into timeline entries."""
    timeline_entries = []
    for record in history_records:
        entry = process_history_entry((record, record.prev_record), media_type, user)
        if entry["changes"]:
            entry["media_entry_number"] = media_entry_number
            timeline_entries.append(entry)

    return timeline_entries


def process_podcast_plays(plays, media_entry_number, user):
    """Build the activity timeline of a podcast tracker from its plays.

    One entry per listen. The entry id is the PodcastPlay id, which is what
    the delete route takes.
    """
    entries = []
    for play in plays:
        changes = []
        if play.start_date:
            changes.append(
                {
                    "description": gettext("Started on %(date)s")
                    % {"date": app_tags.datetime_format(play.start_date, user)},
                },
            )
        if play.end_date:
            changes.append(
                {
                    "description": gettext("Finished on %(date)s")
                    % {"date": app_tags.datetime_format(play.end_date, user)},
                },
            )
        if not changes:
            continue
        entries.append(
            {
                "id": play.id,
                "instance_id": play.podcast_id,
                "date": play.end_date or play.start_date,
                "changes": changes,
                "media_entry_number": media_entry_number,
            },
        )
    return entries


def process_history_entry(entry, media_type, user):
    """Process a single history entry to organize and format changes."""
    new_record, old_record = entry
    processed_entry = {
        "id": new_record.history_id,
        # The tracked row this entry describes, so the timeline can offer to
        # edit the play itself rather than only delete the record of it.
        "instance_id": new_record.id,
        "date": new_record.history_date,
        "changes": [],
    }

    if old_record is not None:
        return process_changed_entry(
            new_record,
            old_record,
            media_type,
            processed_entry,
            user,
        )
    return process_creation_entry(new_record, media_type, processed_entry, user)


def process_changed_entry(new_record, old_record, media_type, processed_entry, user):
    """Process an entry representing a change to existing media."""
    delta = new_record.diff_against(old_record)
    changes = organize_changes(delta.changes, media_type, user)
    apply_date_status_integration(changes, user)
    build_changes_list(changes, processed_entry)
    return processed_entry


def process_creation_entry(new_record, media_type, processed_entry, user):
    """Process an entry representing media creation."""
    history_model = apps.get_model(
        app_label="app",
        model_name=f"historical{media_type}",
    )

    changes = collect_creation_changes(new_record, history_model, media_type, user)
    apply_date_status_integration(changes, user)
    build_changes_list(changes, processed_entry)
    return processed_entry


def organize_changes(changes, media_type, user):
    """Organize changes into categories."""
    organized = {
        "date_changes": {"start_date": None, "end_date": None},
        "status_change": None,
        "other_changes": [],
    }

    end_date_change = None

    for change in changes:
        if change.field == "progress" and media_type == MediaTypes.MOVIE.value:
            continue
        # An episode's `dropped` flag mirrors its status, which is shown.
        if change.field == "dropped" and media_type == MediaTypes.EPISODE.value:
            continue

        change_data = {
            "description": format_description(
                change.field,
                change.old,
                change.new,
                media_type,
                user,
            ),
            "field": change.field,
            "old": change.old,
            "new": change.new,
        }

        if change.field == "status":
            organized["status_change"] = change_data
        elif change.field == "end_date":
            end_date_change = change_data
        elif change.field in organized["date_changes"]:
            organized["date_changes"][change.field] = change_data
        else:
            organized["other_changes"].append(change_data)

    if end_date_change:
        organized["date_changes"]["end_date"] = end_date_change

    return organized


def collect_creation_changes(new_record, history_model, media_type, user):
    """Collect changes for a creation entry."""
    organized = {
        "date_changes": {"start_date": None, "end_date": None},
        "status_change": None,
        "other_changes": [],
    }

    is_episode = media_type == MediaTypes.EPISODE.value
    # A finished episode play always says when it finished, even without a
    # date, and its status goes without saying. Any other status, such as an
    # open play, is shown instead (issue #1278).
    episode_finished = is_episode and getattr(new_record, "status", None) in {
        Status.COMPLETED.value,
        None,
    }

    for field in history_model._meta.get_fields():
        if (
            field.name.startswith("history_")
            or field.name == "id"
            or not hasattr(new_record, field.attname)
            or (field.name == "progress" and media_type == MediaTypes.MOVIE.value)
            # An episode's `dropped` flag mirrors its status.
            or (is_episode and field.name == "dropped")
            or (episode_finished and field.name == "status")
        ):
            continue

        value = getattr(new_record, field.attname, None)
        if not value and not (episode_finished and field.name == "end_date"):
            continue

        change_data = {
            "field": field.name,
            "new": value,
            "description": format_description(
                field.name,
                None,
                value,
                media_type,
                user,
            ),
        }

        if field.name == "status":
            organized["status_change"] = change_data
        elif field.name in organized["date_changes"]:
            organized["date_changes"][field.name] = change_data
        elif field.name not in ["item", "user", "related_tv"]:
            organized["other_changes"].append(change_data)

    return organized


def apply_date_status_integration(changes, user):
    """Integrate status changes with date changes where appropriate."""
    date_changes = changes["date_changes"]
    status_change = changes["status_change"]

    # Process start date with status
    if (
        date_changes["start_date"]
        and status_change
        and status_change["new"] == Status.IN_PROGRESS.value
    ):
        formatted_date = app_tags.datetime_format(
            date_changes["start_date"]["new"], user
        )
        date_changes["start_date"]["description"] = gettext(
            "Started on %(date)s"
        ) % {"date": formatted_date}
        changes["status_change"] = None

    # Process end date with status
    if (
        date_changes["end_date"]
        and status_change
        and status_change["new"] == Status.COMPLETED.value
    ):
        formatted_date = app_tags.datetime_format(
            date_changes["end_date"]["new"], user
        )
        date_changes["end_date"]["description"] = gettext(
            "Finished on %(date)s"
        ) % {"date": formatted_date}
        changes["status_change"] = None


def build_changes_list(changes, processed_entry):
    """Build the final changes list in the desired order."""
    # Add date changes
    if changes["date_changes"]["start_date"]:
        processed_entry["changes"].append(changes["date_changes"]["start_date"])
    if changes["date_changes"]["end_date"]:
        processed_entry["changes"].append(changes["date_changes"]["end_date"])

    # Add status if not integrated with dates
    if changes["status_change"]:
        processed_entry["changes"].append(changes["status_change"])

    # Add other changes
    processed_entry["changes"].extend(changes["other_changes"])


def _unit_text(media_type, count=None):
    """Return the progress unit for a sentence: "episode", "chapters", or its translation."""
    title = config.get_unit(media_type, short=False)
    translated = pgettext("progress unit", title)
    if translated != title:
        return translated
    return f"{title.lower()}{pluralize(count)}" if count is not None else title.lower()


def _status_set_text(new_value, media_type):
    """Describe a first status, worded for watching, playing, reading or listening."""
    family = media_verbs.verb_family(media_type) or media_verbs.WATCH
    texts = {
        media_verbs.WATCH: {
            Status.IN_PROGRESS.value: gettext("Marked as currently watching"),
            Status.COMPLETED.value: gettext("Marked as finished watching"),
            Status.PLANNING.value: gettext("Added to watching list"),
            Status.PAUSED.value: gettext("Marked as paused watching"),
        },
        media_verbs.PLAY: {
            Status.IN_PROGRESS.value: gettext("Marked as currently playing"),
            Status.COMPLETED.value: gettext("Marked as finished playing"),
            Status.PLANNING.value: gettext("Added to playing list"),
            Status.PAUSED.value: gettext("Marked as paused playing"),
        },
        media_verbs.READ: {
            Status.IN_PROGRESS.value: gettext("Marked as currently reading"),
            Status.COMPLETED.value: gettext("Marked as finished reading"),
            Status.PLANNING.value: gettext("Added to reading list"),
            Status.PAUSED.value: gettext("Marked as paused reading"),
        },
        media_verbs.LISTEN: {
            Status.IN_PROGRESS.value: gettext("Marked as currently listening"),
            Status.COMPLETED.value: gettext("Marked as finished listening"),
            Status.PLANNING.value: gettext("Added to listening list"),
            Status.PAUSED.value: gettext("Marked as paused listening"),
        },
    }[family]
    if new_value == Status.DROPPED.value:
        return gettext("Marked as dropped")
    return texts.get(new_value)


def _status_change_text(old_value, new_value, media_type):
    """Describe a status transition, worded for the media type."""
    family = media_verbs.verb_family(media_type) or media_verbs.WATCH
    planning, in_progress, completed, paused, dropped = (
        Status.PLANNING.value,
        Status.IN_PROGRESS.value,
        Status.COMPLETED.value,
        Status.PAUSED.value,
        Status.DROPPED.value,
    )
    transitions = {
        media_verbs.WATCH: {
            (planning, in_progress): gettext("Currently watching"),
            (in_progress, completed): gettext("Finished watching"),
            (in_progress, paused): gettext("Paused watching"),
            (paused, in_progress): gettext("Resumed watching"),
            (in_progress, dropped): gettext("Stopped watching"),
        },
        media_verbs.PLAY: {
            (planning, in_progress): gettext("Currently playing"),
            (in_progress, completed): gettext("Finished playing"),
            (in_progress, paused): gettext("Paused playing"),
            (paused, in_progress): gettext("Resumed playing"),
            (in_progress, dropped): gettext("Stopped playing"),
        },
        media_verbs.READ: {
            (planning, in_progress): gettext("Currently reading"),
            (in_progress, completed): gettext("Finished reading"),
            (in_progress, paused): gettext("Paused reading"),
            (paused, in_progress): gettext("Resumed reading"),
            (in_progress, dropped): gettext("Stopped reading"),
        },
        media_verbs.LISTEN: {
            (planning, in_progress): gettext("Currently listening"),
            (in_progress, completed): gettext("Finished listening"),
            (in_progress, paused): gettext("Paused listening"),
            (paused, in_progress): gettext("Resumed listening"),
            (in_progress, dropped): gettext("Stopped listening"),
        },
    }[family]
    text = transitions.get((old_value, new_value))
    if text:
        return text
    return gettext("Changed status from %(old)s to %(new)s") % {
        "old": media_verbs.status_label(old_value, media_type, raw=True),
        "new": media_verbs.status_label(new_value, media_type, raw=True),
    }


def format_description(field_name, old_value, new_value, media_type=None, user=None):
    """Format change description in a human-readable way.

    Provides natural language descriptions for various types of changes,
    taking into account the media type and status transitions. The wording
    follows the media type (watching, playing, reading, listening) and every
    sentence is a complete translatable message.
    """
    rating_scale_max = user.rating_scale_max if user else 10

    if field_name in {"start_date", "end_date"}:
        new_value = app_tags.datetime_format(new_value, user)
        old_value = app_tags.datetime_format(old_value, user)

    # If old_value is None, treat it as an initial setting
    if old_value is None:
        if field_name == "status":
            text = _status_set_text(new_value, media_type)
            if text:
                return text

        if field_name == "score":
            display_score = (
                user.format_score_for_display(new_value) if user else new_value
            )
            return gettext("Rated %(score)s/%(max)s") % {
                "score": display_score,
                "max": rating_scale_max,
            }

        if field_name == "progress" and media_type:
            verb = media_verbs.done_label(media_type)
            if media_type == MediaTypes.GAME.value:
                return gettext("%(verb)s for %(duration)s") % {
                    "verb": verb,
                    "duration": helpers.minutes_to_hhmm(new_value),
                }
            return gettext("%(verb)s up to %(unit)s %(number)s") % {
                "verb": verb,
                "unit": _unit_text(media_type),
                "number": new_value,
            }

        if field_name in ["start_date", "end_date"]:
            started = field_name == "start_date"
            if new_value:
                message = gettext("Started on %(date)s") if started else gettext("Finished on %(date)s")
                return message % {"date": new_value}
            return gettext("Started without date") if started else gettext("Finished without date")

        if field_name == "notes":
            return gettext("Added notes")

        if field_name == "entry_source":
            if new_value:
                return gettext("Added via %(source)s") % {"source": new_value}
            return gettext("Source not recorded")

        return gettext("Set %(field)s to %(value)s") % {
            "field": field_name.replace("_", " ").lower(),
            "value": new_value,
        }

    # Regular change (old_value to new_value)
    if field_name == "status":
        return _status_change_text(old_value, new_value, media_type)

    if field_name == "score":
        display_new = user.format_score_for_display(new_value) if user else new_value
        if old_value == 0:
            return gettext("Rated %(score)s/%(max)s") % {
                "score": display_new,
                "max": rating_scale_max,
            }
        display_old = user.format_score_for_display(old_value) if user else old_value
        return gettext("Changed rating from %(old)s to %(new)s") % {
            "old": display_old,
            "new": display_new,
        }

    if field_name == "progress":
        diff = new_value - old_value
        diff_abs = abs(diff)

        if media_type == MediaTypes.GAME.value:
            duration = helpers.minutes_to_hhmm(diff_abs)
            if diff > 0:
                return gettext("Added %(duration)s of playtime") % {"duration": duration}
            return gettext("Removed %(duration)s of playtime") % {"duration": duration}

        return gettext("Progress set to %(number)s %(unit)s") % {
            "number": new_value,
            "unit": _unit_text(media_type, new_value),
        }

    if field_name in ["start_date", "end_date"]:
        started = field_name == "start_date"
        if not new_value:
            return gettext("Removed start date") if started else gettext("Removed end date")
        if not old_value:
            # English keeps the historical wording "Ended on" for an end date.
            message = gettext("Started on %(date)s") if started else gettext("Ended on %(date)s")
            return message % {"date": new_value}
        message = (
            gettext("Start date changed to %(date)s")
            if started
            else gettext("End date changed to %(date)s")
        )
        return message % {"date": new_value}

    if field_name == "notes":
        if not old_value:
            return gettext("Added notes")
        if not new_value:
            return gettext("Removed notes")
        return gettext("Updated notes")

    if field_name == "entry_source":
        if not new_value:
            return gettext("Source cleared")
        return gettext("Source changed to %(source)s") % {"source": new_value}

    return gettext("Updated %(field)s from %(old)s to %(new)s") % {
        "field": field_name.replace("_", " ").lower(),
        "old": old_value,
        "new": new_value,
    }


# Recorded on history rows the user makes through the track form, so the
# status log can tell their edits apart from automatic ones (#1133).
USER_EDIT_REASON = "you"
STATUS_LOG_LENGTH = 5
STATUS_HISTORY_TAB_LENGTH = 50
_STATUS_LOG_SCAN = 500


def status_change_log(media, limit=STATUS_LOG_LENGTH):
    """Return the latest status changes of a tracked entry, newest first.

    Each change says what made it (the history change reason), so a user
    whose show keeps flipping back can see which sync did it.
    """
    history = getattr(media, "history", None)
    if history is None or not hasattr(history, "order_by"):
        return []

    rows = list(
        history.order_by("-history_date", "-history_id").values_list(
            "history_date",
            "status",
            "history_change_reason",
        )[:_STATUS_LOG_SCAN],
    )
    rows.reverse()

    changes = []
    previous_status = None
    for index, (history_date, status, reason) in enumerate(rows):
        if index == 0 or status != previous_status:
            changes.append(
                {
                    "date": history_date,
                    "old": previous_status if index else None,
                    "new": status,
                    "reason": reason or "",
                },
            )
        previous_status = status
    return list(reversed(changes))[:limit]
