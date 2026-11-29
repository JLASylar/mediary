"""Display-time localisation of provider vocabulary on the detail pages.

Providers hand back English words (a TMDB status, an IGDB game type, a language
name, a credit's job) and the formatters build English duration strings
("1h 44m", "151h 06min"). Those values are cached, compared and parsed back
elsewhere, so they stay English in the data. The functions here turn them into
the active language only when a page shows them, and return anything they do
not recognise unchanged.

Every msgid a function can look up is declared in this module, so
``makemessages`` finds it.
"""

import re

from django.utils import translation
from django.utils.translation import (
    get_language_info,
    gettext,
    gettext_noop,
    ngettext,
    pgettext_lazy,
)

# The time-to-beat card labels detail_builders hands to the templates, which
# look them up with {% translate %}; declared here so makemessages keeps them.
GAME_LENGTH_LABELS = (
    gettext_noop("Main Story"),
    gettext_noop("Main + Extras"),
    gettext_noop("Completionist"),
    gettext_noop("All PlayStyles"),
    gettext_noop("Hastily"),
    gettext_noop("Normally"),
    gettext_noop("Completely"),
)


def _msgids(terms):
    """Return ``{key: English msgid}`` for a table of lazy terms."""
    with translation.override(None):
        return {key: str(term) for key, term in terms.items()}


class _Vocabulary:
    """A table of provider terms, each declared as a lazy catalog message."""

    def __init__(self, terms):
        self._terms = terms
        self._english = None

    def __contains__(self, key):
        return key in self._terms

    def msgid(self, key):
        """Return the English message for ``key``, or None when it is unknown."""
        if self._english is None:
            self._english = _msgids(self._terms)
        return self._english.get(key)

    def translate(self, key):
        """Return the active language's text, or None when there is none.

        None covers both an unknown key and a term the active language has no
        translation for, so callers can keep what they were given.
        """
        term = self._terms.get(key)
        if term is None:
            return None
        translated = str(term)
        return None if translated == self.msgid(key) else translated


# ---------------------------------------------------------------------------
# Durations
# ---------------------------------------------------------------------------

# One message per unit spelling the formatters emit (helpers.minutes_to_hhmm,
# helpers.minutes_to_hm, tmdb.get_readable_duration, stats long units). This is
# the single place the unit letters are translated.
_DURATION_UNITS = _Vocabulary({
    "mo": pgettext_lazy("duration", "%(count)smo"),
    "d": pgettext_lazy("duration", "%(count)sd"),
    "h": pgettext_lazy("duration", "%(count)sh"),
    "min": pgettext_lazy("duration", "%(count)smin"),
    "m": pgettext_lazy("duration", "%(count)sm"),
    "s": pgettext_lazy("duration", "%(count)ss"),
})
_DURATION_PIECE = r"\d[\d,]*\s?(?:mo|min|d|h|m|s)"
_DURATION_RUN_RE = re.compile(
    rf"(?<![\w.-]){_DURATION_PIECE}(?:\s{_DURATION_PIECE})*(?![\w-])",
)
_DURATION_PART_RE = re.compile(r"(\d[\d,]*)\s?(mo|min|d|h|m|s)")
_DURATION_FULL_RE = re.compile(rf"\s*{_DURATION_PIECE}(?:\s{_DURATION_PIECE})*\s*")


def _localize_duration_run(text):
    """Translate one run of "<number><unit>" tokens such as "151h 06min"."""
    parts = []
    for token in _DURATION_PART_RE.finditer(text):
        number, unit = token.groups()
        message = _DURATION_UNITS.translate(unit)
        if message is None:
            # No translation for the active language: keep the formatter's own
            # text ("06min" stays zero-padded in English).
            parts.append(token.group(0))
            continue
        digits = number.replace(",", "")
        # A translated unit reads as a plain number: "06min" -> "6 分".
        count = str(int(digits)) if "," not in number else number
        parts.append(message % {"count": count})
    return " ".join(parts)


def localize_duration(value):
    """Return a formatted duration ("1h 44m", "151h 06min") in the active language.

    Anything that is not purely a duration is returned unchanged.
    """
    if value is None or value == "":
        return value
    text = str(value)
    if not _DURATION_FULL_RE.fullmatch(text):
        return value
    return _localize_duration_run(text.strip())


def localize_durations_in(value):
    """Translate every duration inside a longer text ("Progress: 12h 05min")."""
    if value is None or value == "":
        return value
    return _DURATION_RUN_RE.sub(
        lambda match: _localize_duration_run(match.group(0)), str(value),
    )


# ---------------------------------------------------------------------------
# Provider status and format vocabulary
# ---------------------------------------------------------------------------

# TMDB (TV and movie), TVDB, TVmaze, MAL, MangaBaka and MangaUpdates statuses.
PROVIDER_STATUSES = _Vocabulary({
    "Returning Series": pgettext_lazy("provider status", "Returning Series"),
    "Continuing": pgettext_lazy("provider status", "Continuing"),
    "Running": pgettext_lazy("provider status", "Running"),
    "Airing": pgettext_lazy("provider status", "Airing"),
    "Currently Airing": pgettext_lazy("provider status", "Currently Airing"),
    "Ended": pgettext_lazy("provider status", "Ended"),
    "Finished": pgettext_lazy("provider status", "Finished"),
    "Finished Airing": pgettext_lazy("provider status", "Finished Airing"),
    "Completed": pgettext_lazy("provider status", "Completed"),
    "Complete": pgettext_lazy("provider status", "Complete"),
    "Canceled": pgettext_lazy("provider status", "Canceled"),
    "Cancelled": pgettext_lazy("provider status", "Cancelled"),
    "Discontinued": pgettext_lazy("provider status", "Discontinued"),
    "Pilot": pgettext_lazy("provider status", "Pilot"),
    "Planned": pgettext_lazy("provider status", "Planned"),
    "Rumored": pgettext_lazy("provider status", "Rumored"),
    "In Production": pgettext_lazy("provider status", "In Production"),
    "Post Production": pgettext_lazy("provider status", "Post Production"),
    "In Development": pgettext_lazy("provider status", "In Development"),
    "To Be Determined": pgettext_lazy("provider status", "To Be Determined"),
    "Released": pgettext_lazy("provider status", "Released"),
    "Upcoming": pgettext_lazy("provider status", "Upcoming"),
    "Not Yet Aired": pgettext_lazy("provider status", "Not Yet Aired"),
    "Not Yet Published": pgettext_lazy("provider status", "Not Yet Published"),
    "Publishing": pgettext_lazy("provider status", "Publishing"),
    "Currently Publishing": pgettext_lazy("provider status", "Currently Publishing"),
    "Releasing": pgettext_lazy("provider status", "Releasing"),
    "Ongoing": pgettext_lazy("provider status", "Ongoing"),
    "On Hiatus": pgettext_lazy("provider status", "On Hiatus"),
    "Hiatus": pgettext_lazy("provider status", "Hiatus"),
})

# IGDB game types, MAL anime/manga types, book print types and edition formats.
PROVIDER_FORMATS = _Vocabulary({
    "Main game": pgettext_lazy("provider format", "Main game"),
    "DLC": pgettext_lazy("provider format", "DLC"),
    "Expansion": pgettext_lazy("provider format", "Expansion"),
    "Bundle": pgettext_lazy("provider format", "Bundle"),
    "Standalone expansion": pgettext_lazy("provider format", "Standalone expansion"),
    "Mod": pgettext_lazy("provider format", "Mod"),
    "Episode": pgettext_lazy("provider format", "Episode"),
    "Season": pgettext_lazy("provider format", "Season"),
    "Remake": pgettext_lazy("provider format", "Remake"),
    "Remaster": pgettext_lazy("provider format", "Remaster"),
    "Expanded game": pgettext_lazy("provider format", "Expanded game"),
    "Port": pgettext_lazy("provider format", "Port"),
    "Fork": pgettext_lazy("provider format", "Fork"),
    "Pack": pgettext_lazy("provider format", "Pack"),
    "Update": pgettext_lazy("provider format", "Update"),
    "OVA": pgettext_lazy("provider format", "OVA"),
    "ONA": pgettext_lazy("provider format", "ONA"),
    "Special": pgettext_lazy("provider format", "Special"),
    "Tv Special": pgettext_lazy("provider format", "TV Special"),
    "TV Special": pgettext_lazy("provider format", "TV Special"),
    "Novel": pgettext_lazy("provider format", "Novel"),
    "Light Novel": pgettext_lazy("provider format", "Light Novel"),
    "One Shot": pgettext_lazy("provider format", "One Shot"),
    "Doujinshi": pgettext_lazy("provider format", "Doujinshi"),
    "Manhwa": pgettext_lazy("provider format", "Manhwa"),
    "Manhua": pgettext_lazy("provider format", "Manhua"),
    "Magazine": pgettext_lazy("provider format", "Magazine"),
    "Hardcover": pgettext_lazy("provider format", "Hardcover"),
    "Paperback": pgettext_lazy("provider format", "Paperback"),
    "Ebook": pgettext_lazy("provider format", "Ebook"),
    "eBook": pgettext_lazy("provider format", "Ebook"),
})


def _from_vocabulary(vocabulary, value):
    """Translate ``value`` when it is a known term, else fall back to the catalog."""
    if value is None or value == "":
        return gettext("Unknown")
    text = str(value)
    translated = vocabulary.translate(text.strip())
    if translated is not None:
        return translated
    # Unknown terms keep the earlier behaviour: a plain catalog lookup that
    # returns the provider's own text when there is no entry.
    return gettext(text)


def localize_status(value):
    """Return a provider status ("Returning Series") in the active language."""
    return _from_vocabulary(PROVIDER_STATUSES, value)


def localize_format(value):
    """Return a provider format or game type ("Remake") in the active language."""
    return _from_vocabulary(PROVIDER_FORMATS, value)


# ---------------------------------------------------------------------------
# Languages and countries
# ---------------------------------------------------------------------------

_LANGUAGE_TERMS = {
    "English": pgettext_lazy("language name", "English"),
    "Mandarin": pgettext_lazy("language name", "Mandarin"),
    "Chinese": pgettext_lazy("language name", "Chinese"),
    "Cantonese": pgettext_lazy("language name", "Cantonese"),
    "Japanese": pgettext_lazy("language name", "Japanese"),
    "Korean": pgettext_lazy("language name", "Korean"),
    "French": pgettext_lazy("language name", "French"),
    "German": pgettext_lazy("language name", "German"),
    "Spanish": pgettext_lazy("language name", "Spanish"),
    "Italian": pgettext_lazy("language name", "Italian"),
    "Portuguese": pgettext_lazy("language name", "Portuguese"),
    "Russian": pgettext_lazy("language name", "Russian"),
    "Arabic": pgettext_lazy("language name", "Arabic"),
    "Hindi": pgettext_lazy("language name", "Hindi"),
    "Bengali": pgettext_lazy("language name", "Bengali"),
    "Tamil": pgettext_lazy("language name", "Tamil"),
    "Telugu": pgettext_lazy("language name", "Telugu"),
    "Urdu": pgettext_lazy("language name", "Urdu"),
    "Persian": pgettext_lazy("language name", "Persian"),
    "Turkish": pgettext_lazy("language name", "Turkish"),
    "Thai": pgettext_lazy("language name", "Thai"),
    "Vietnamese": pgettext_lazy("language name", "Vietnamese"),
    "Indonesian": pgettext_lazy("language name", "Indonesian"),
    "Malay": pgettext_lazy("language name", "Malay"),
    "Tagalog": pgettext_lazy("language name", "Tagalog"),
    "Dutch": pgettext_lazy("language name", "Dutch"),
    "Swedish": pgettext_lazy("language name", "Swedish"),
    "Norwegian": pgettext_lazy("language name", "Norwegian"),
    "Danish": pgettext_lazy("language name", "Danish"),
    "Finnish": pgettext_lazy("language name", "Finnish"),
    "Icelandic": pgettext_lazy("language name", "Icelandic"),
    "Polish": pgettext_lazy("language name", "Polish"),
    "Czech": pgettext_lazy("language name", "Czech"),
    "Slovak": pgettext_lazy("language name", "Slovak"),
    "Hungarian": pgettext_lazy("language name", "Hungarian"),
    "Romanian": pgettext_lazy("language name", "Romanian"),
    "Bulgarian": pgettext_lazy("language name", "Bulgarian"),
    "Greek": pgettext_lazy("language name", "Greek"),
    "Ukrainian": pgettext_lazy("language name", "Ukrainian"),
    "Serbian": pgettext_lazy("language name", "Serbian"),
    "Croatian": pgettext_lazy("language name", "Croatian"),
    "Hebrew": pgettext_lazy("language name", "Hebrew"),
    "Latin": pgettext_lazy("language name", "Latin"),
    "Irish": pgettext_lazy("language name", "Irish"),
    "Welsh": pgettext_lazy("language name", "Welsh"),
    "Catalan": pgettext_lazy("language name", "Catalan"),
    "Mongolian": pgettext_lazy("language name", "Mongolian"),
    "Tibetan": pgettext_lazy("language name", "Tibetan"),
    "Swahili": pgettext_lazy("language name", "Swahili"),
    "Afrikaans": pgettext_lazy("language name", "Afrikaans"),
    "Sign Languages": pgettext_lazy("language name", "Sign Languages"),
    "No Language": pgettext_lazy("language name", "No Language"),
}
LANGUAGE_NAMES = _Vocabulary(_LANGUAGE_TERMS)
_LANGUAGE_BY_FOLDED_NAME = {name.casefold(): name for name in _LANGUAGE_TERMS}
# Provider spellings that mean a language already in the table.
_LANGUAGE_ALIASES = {
    "mandarin chinese": "Mandarin",
    "chinese (mandarin)": "Mandarin",
    "simplified chinese": "Chinese",
    "traditional chinese": "Chinese",
    "norwegian bokmål": "Norwegian",
    "norwegian bokmal": "Norwegian",
    "modern greek": "Greek",
    "farsi": "Persian",
    "filipino": "Tagalog",
    "castilian": "Spanish",
}
_LANGUAGE_CODE_MAX_LENGTH = 7


def _language_code_info(text):
    """Return Django's entry for an ISO language code, or None for anything else."""
    if len(text) > _LANGUAGE_CODE_MAX_LENGTH:
        return None
    try:
        return get_language_info(text.replace("_", "-"))
    except KeyError:
        return None


def localize_language(value):
    """Return a provider language name or ISO code in the active language."""
    if value is None or value == "":
        return gettext("Unknown")
    text = str(value).strip()
    folded = text.casefold()
    name = _LANGUAGE_BY_FOLDED_NAME.get(folded) or _LANGUAGE_ALIASES.get(folded)
    info = None if name else _language_code_info(text)
    if info:
        # "Simplified Chinese" and "Brazilian Portuguese" are not in the table;
        # only a code whose plain name is ("ja" -> "Japanese") uses it.
        name = _LANGUAGE_BY_FOLDED_NAME.get(str(info.get("name", "")).casefold())
    if name:
        translated = LANGUAGE_NAMES.translate(name)
        if translated is not None:
            return translated
    if info:
        return info["name_translated"]
    return gettext(text)


_COUNTRY_TERMS = {
    "US": pgettext_lazy("country name", "United States"),
    "GB": pgettext_lazy("country name", "United Kingdom"),
    "CN": pgettext_lazy("country name", "China"),
    "HK": pgettext_lazy("country name", "Hong Kong"),
    "TW": pgettext_lazy("country name", "Taiwan"),
    "MO": pgettext_lazy("country name", "Macao"),
    "JP": pgettext_lazy("country name", "Japan"),
    "KR": pgettext_lazy("country name", "South Korea"),
    "KP": pgettext_lazy("country name", "North Korea"),
    "FR": pgettext_lazy("country name", "France"),
    "DE": pgettext_lazy("country name", "Germany"),
    "IT": pgettext_lazy("country name", "Italy"),
    "ES": pgettext_lazy("country name", "Spain"),
    "PT": pgettext_lazy("country name", "Portugal"),
    "NL": pgettext_lazy("country name", "Netherlands"),
    "BE": pgettext_lazy("country name", "Belgium"),
    "CH": pgettext_lazy("country name", "Switzerland"),
    "AT": pgettext_lazy("country name", "Austria"),
    "IE": pgettext_lazy("country name", "Ireland"),
    "SE": pgettext_lazy("country name", "Sweden"),
    "NO": pgettext_lazy("country name", "Norway"),
    "DK": pgettext_lazy("country name", "Denmark"),
    "FI": pgettext_lazy("country name", "Finland"),
    "IS": pgettext_lazy("country name", "Iceland"),
    "PL": pgettext_lazy("country name", "Poland"),
    "CZ": pgettext_lazy("country name", "Czechia"),
    "HU": pgettext_lazy("country name", "Hungary"),
    "RO": pgettext_lazy("country name", "Romania"),
    "BG": pgettext_lazy("country name", "Bulgaria"),
    "GR": pgettext_lazy("country name", "Greece"),
    "UA": pgettext_lazy("country name", "Ukraine"),
    "RU": pgettext_lazy("country name", "Russia"),
    "TR": pgettext_lazy("country name", "Turkey"),
    "IL": pgettext_lazy("country name", "Israel"),
    "IR": pgettext_lazy("country name", "Iran"),
    "SA": pgettext_lazy("country name", "Saudi Arabia"),
    "AE": pgettext_lazy("country name", "United Arab Emirates"),
    "EG": pgettext_lazy("country name", "Egypt"),
    "ZA": pgettext_lazy("country name", "South Africa"),
    "NG": pgettext_lazy("country name", "Nigeria"),
    "IN": pgettext_lazy("country name", "India"),
    "PK": pgettext_lazy("country name", "Pakistan"),
    "BD": pgettext_lazy("country name", "Bangladesh"),
    "TH": pgettext_lazy("country name", "Thailand"),
    "VN": pgettext_lazy("country name", "Vietnam"),
    "ID": pgettext_lazy("country name", "Indonesia"),
    "MY": pgettext_lazy("country name", "Malaysia"),
    "SG": pgettext_lazy("country name", "Singapore"),
    "PH": pgettext_lazy("country name", "Philippines"),
    "AU": pgettext_lazy("country name", "Australia"),
    "NZ": pgettext_lazy("country name", "New Zealand"),
    "CA": pgettext_lazy("country name", "Canada"),
    "MX": pgettext_lazy("country name", "Mexico"),
    "BR": pgettext_lazy("country name", "Brazil"),
    "AR": pgettext_lazy("country name", "Argentina"),
    "CL": pgettext_lazy("country name", "Chile"),
    "CO": pgettext_lazy("country name", "Colombia"),
    "SU": pgettext_lazy("country name", "Soviet Union"),
}
COUNTRY_NAMES = _Vocabulary(_COUNTRY_TERMS)
# Other spellings providers use for the countries above.
_COUNTRY_ALIASES = {
    "usa": "US",
    "u.s.": "US",
    "u.s.a.": "US",
    "united states of america": "US",
    "uk": "GB",
    "u.k.": "GB",
    "great britain": "GB",
    "england": "GB",
    "korea": "KR",
    "republic of korea": "KR",
    "czech republic": "CZ",
    "mainland china": "CN",
    "people's republic of china": "CN",
    "hong kong sar china": "HK",
    "russian federation": "RU",
    "türkiye": "TR",
    "viet nam": "VN",
    "ussr": "SU",
}
_COUNTRY_CODE_BY_NAME = {}


def _country_code(text):
    """Return the ISO alpha-2 code for a provider's country name or code."""
    if len(text) == _COUNTRY_CODE_LENGTH and text.isalpha():
        return text.upper()
    if not _COUNTRY_CODE_BY_NAME:
        # Imported on first use: the statistics modules behind this table are
        # heavy, and this module is imported by the template tag libraries.
        from app.stats_music import COUNTRY_NAME_MAP

        _COUNTRY_CODE_BY_NAME.update(
            {name.casefold(): code for code, name in COUNTRY_NAME_MAP.items()},
        )
        _COUNTRY_CODE_BY_NAME.update(
            {name.casefold(): code for code, name in _msgids(_COUNTRY_TERMS).items()},
        )
        _COUNTRY_CODE_BY_NAME.update(_COUNTRY_ALIASES)
    return _COUNTRY_CODE_BY_NAME.get(text.casefold())


_COUNTRY_CODE_LENGTH = 2


def localize_country(value, default=None):
    """Return a provider country name or ISO alpha-2 code in the active language.

    A country outside the table, or a language with no translation for it,
    shows ``default`` when one is given and otherwise the text it came as.
    """
    if value is None or value == "":
        return gettext("Unknown")
    text = str(value).strip()
    translated = COUNTRY_NAMES.translate(_country_code(text))
    if translated is not None:
        return translated
    return gettext(text) if default is None else default


# ---------------------------------------------------------------------------
# Departments and jobs of credits
# ---------------------------------------------------------------------------

CREDIT_ROLES = _Vocabulary({
    # Departments (TMDB) and the catch-all labels the providers fall back to.
    "Acting": pgettext_lazy("credit role", "Acting"),
    "Actors": pgettext_lazy("credit role", "Actors"),
    "Directing": pgettext_lazy("credit role", "Directing"),
    "Writing": pgettext_lazy("credit role", "Writing"),
    "Production": pgettext_lazy("credit role", "Production"),
    "Editing": pgettext_lazy("credit role", "Editing"),
    "Camera": pgettext_lazy("credit role", "Camera"),
    "Sound": pgettext_lazy("credit role", "Sound"),
    "Art": pgettext_lazy("credit role", "Art"),
    "Costume & Make-Up": pgettext_lazy("credit role", "Costume & Make-Up"),
    "Visual Effects": pgettext_lazy("credit role", "Visual Effects"),
    "Lighting": pgettext_lazy("credit role", "Lighting"),
    "Crew": pgettext_lazy("credit role", "Crew"),
    "Creator": pgettext_lazy("credit role", "Creator"),
    # Jobs.
    "Actor": pgettext_lazy("credit role", "Actor"),
    "Actress": pgettext_lazy("credit role", "Actress"),
    "Self": pgettext_lazy("credit role", "Self"),
    "Director": pgettext_lazy("credit role", "Director"),
    "Series Director": pgettext_lazy("credit role", "Series Director"),
    "Co-Director": pgettext_lazy("credit role", "Co-Director"),
    "Assistant Director": pgettext_lazy("credit role", "Assistant Director"),
    "Writer": pgettext_lazy("credit role", "Writer"),
    "Screenplay": pgettext_lazy("credit role", "Screenplay"),
    "Teleplay": pgettext_lazy("credit role", "Teleplay"),
    "Story": pgettext_lazy("credit role", "Story"),
    "Original Story": pgettext_lazy("credit role", "Original Story"),
    "Novel": pgettext_lazy("credit role", "Novel"),
    "Book": pgettext_lazy("credit role", "Book"),
    "Comic Book": pgettext_lazy("credit role", "Comic Book"),
    "Characters": pgettext_lazy("credit role", "Characters"),
    "Series Composition": pgettext_lazy("credit role", "Series Composition"),
    "Producer": pgettext_lazy("credit role", "Producer"),
    "Executive Producer": pgettext_lazy("credit role", "Executive Producer"),
    "Co-Producer": pgettext_lazy("credit role", "Co-Producer"),
    "Co-Executive Producer": pgettext_lazy("credit role", "Co-Executive Producer"),
    "Associate Producer": pgettext_lazy("credit role", "Associate Producer"),
    "Showrunner": pgettext_lazy("credit role", "Showrunner"),
    "Casting": pgettext_lazy("credit role", "Casting"),
    "Editor": pgettext_lazy("credit role", "Editor"),
    "Director of Photography": pgettext_lazy("credit role", "Director of Photography"),
    "Original Music Composer": pgettext_lazy("credit role", "Original Music Composer"),
    "Music": pgettext_lazy("credit role", "Music"),
    "Composer": pgettext_lazy("credit role", "Composer"),
    "Production Design": pgettext_lazy("credit role", "Production Design"),
    "Art Direction": pgettext_lazy("credit role", "Art Direction"),
    "Costume Design": pgettext_lazy("credit role", "Costume Design"),
    "Character Designer": pgettext_lazy("credit role", "Character Designer"),
    "Animation Director": pgettext_lazy("credit role", "Animation Director"),
    "Author": pgettext_lazy("credit role", "Author"),
    "Illustrator": pgettext_lazy("credit role", "Illustrator"),
    "Narrator": pgettext_lazy("credit role", "Narrator"),
    "Translator": pgettext_lazy("credit role", "Translator"),
    "Developer": pgettext_lazy("credit role", "Developer"),
    "Publisher": pgettext_lazy("credit role", "Publisher"),
})
_CREDIT_ROLE_SEPARATOR = ", "


def localize_credit_role(value):
    """Return a credit's department or job in the active language.

    Only the known department and job names are translated, so a character
    name ("Walter White") is never looked up in the catalog. A list such as
    "Director, Writer" is translated when every part is known.
    """
    if not value:
        return value
    text = str(value)
    parts = text.split(_CREDIT_ROLE_SEPARATOR)
    if not all(part.strip() in CREDIT_ROLES for part in parts):
        return value
    return _CREDIT_ROLE_SEPARATOR.join(
        CREDIT_ROLES.translate(part.strip()) or part for part in parts
    )


# ---------------------------------------------------------------------------
# Score counts from Rotten Tomatoes ("257 reviews", "1,000+ Ratings")
# ---------------------------------------------------------------------------

_REVIEW_COUNT_RE = re.compile(r"([\d,]+)\s+reviews?", re.IGNORECASE)
_RATING_COUNT_RE = re.compile(r"([\d,]+\+?)\s+(verified\s+)?ratings?", re.IGNORECASE)
_FEWER_RATINGS_RE = re.compile(
    r"fewer than\s+([\d,]+)\s+(verified\s+)?ratings?", re.IGNORECASE,
)


# OpenCritic's rating tiers, shown beside its score.
CRITIC_TIERS = _Vocabulary({
    "Mighty": pgettext_lazy("critic tier", "Mighty"),
    "Strong": pgettext_lazy("critic tier", "Strong"),
    "Fair": pgettext_lazy("critic tier", "Fair"),
    "Weak": pgettext_lazy("critic tier", "Weak"),
})


def localize_critic_tier(value):
    """Return an OpenCritic tier ("Mighty") in the active language."""
    if not value:
        return value
    return CRITIC_TIERS.translate(str(value).strip()) or value


def _plural_number(count_text):
    """Return an int for plural selection from "1,000+"; 2 when it has no digits."""
    digits = re.sub(r"\D", "", count_text)
    return int(digits) if digits else 2


def _filled(message, english, count, original):
    """Fill a count message, keeping the provider's text when it has no translation."""
    return original if message in english else message % {"count": count}


def localize_score_count(value):
    """Return a score chip's count text in the active language.

    Handles the Rotten Tomatoes shapes: "257 reviews", "1,000+ Ratings",
    "250+ Verified Ratings" and "Fewer than 50 Ratings". Other text, and any
    of these in a language with no translation for it, is returned unchanged.
    """
    if not value:
        return value
    text = str(value).strip()
    match = _REVIEW_COUNT_RE.fullmatch(text)
    if match:
        count = match.group(1)
        message = ngettext("%(count)s review", "%(count)s reviews", _plural_number(count))
        return _filled(message, ("%(count)s review", "%(count)s reviews"), count, value)
    match = _FEWER_RATINGS_RE.fullmatch(text)
    if match:
        count, verified = match.groups()
        if verified:
            message = gettext("Fewer than %(count)s verified ratings")
            return _filled(message, ("Fewer than %(count)s verified ratings",), count, value)
        message = gettext("Fewer than %(count)s ratings")
        return _filled(message, ("Fewer than %(count)s ratings",), count, value)
    match = _RATING_COUNT_RE.fullmatch(text)
    if match:
        count, verified = match.groups()
        number = _plural_number(count)
        if verified:
            message = ngettext("%(count)s verified rating", "%(count)s verified ratings", number)
            return _filled(
                message, ("%(count)s verified rating", "%(count)s verified ratings"), count, value,
            )
        message = ngettext("%(count)s rating", "%(count)s ratings", number)
        return _filled(message, ("%(count)s rating", "%(count)s ratings"), count, value)
    return value


# ---------------------------------------------------------------------------
# Notes written by importers
# ---------------------------------------------------------------------------

# The stock notes the Steam, PlayStation, Xbox and Pocket Casts importers write.
_IMPORT_NOTE_RE = re.compile(
    r"Imported from (Steam|PlayStation Network|Xbox|Pocket Casts)",
)


def localize_import_note(value):
    """Return an importer's stock note ("Imported from Steam") in the active language.

    Only a note that is exactly the stock text is translated; a note the user
    edited is theirs and stays as written.
    """
    if not value:
        return value
    match = _IMPORT_NOTE_RE.fullmatch(str(value).strip())
    if not match:
        return value
    message = gettext("Imported from %(source)s")
    if message == "Imported from %(source)s":
        return value
    return message % {"source": match.group(1)}


# ---------------------------------------------------------------------------
# One entry point for a detail fact
# ---------------------------------------------------------------------------

DURATION_KEYS = frozenset({"runtime", "total_runtime", "playtime", "duration"})
STATUS_KEYS = frozenset({"status"})
COUNTRY_KEYS = frozenset(
    {"country", "countries", "production_countries", "origin_country"},
)
LANGUAGE_KEYS = frozenset({"language", "languages"})


def _each(value, translate):
    if isinstance(value, (list, tuple)):
        return [translate(entry) for entry in value]
    return translate(value)


def localize_detail_value(key, value):
    """Return one provider detail value in the active language, by its field key."""
    if key in DURATION_KEYS:
        return _each(value, localize_duration)
    if key in STATUS_KEYS:
        return _each(value, localize_status)
    if key == "format":
        return _each(value, localize_format)
    if key in COUNTRY_KEYS:
        return _each(value, localize_country)
    if key in LANGUAGE_KEYS:
        return _each(value, localize_language)
    return value
