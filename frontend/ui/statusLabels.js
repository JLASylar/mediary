// Tracking-status wording that follows the media type. English shows the same
// five labels for everything; a catalog can word them per family through the
// message context (a film is watched, a game played, a book read, an album
// listened to). The Python twin is src/app/media_verbs.py.
import { t, tp } from './i18n';

const FAMILY_BY_TYPE = {
  tv: 'watch', season: 'watch', episode: 'watch', movie: 'watch', anime: 'watch', video: 'watch',
  game: 'play', boardgame: 'play',
  book: 'read', manga: 'read', comic: 'read', comicissue: 'read',
  music: 'listen', podcast: 'listen',
};

export function verbFamily(mediaType) {
  return FAMILY_BY_TYPE[mediaType] || null;
}

// Every call is spelled out so the messages stay literal for extraction.
const BY_FAMILY = {
  watch: status => ({
    'In progress': tp('watch status', 'In progress'),
    Planning: tp('watch status', 'Planning'),
    Completed: tp('watch status', 'Completed'),
    Paused: tp('watch status', 'Paused'),
    Dropped: tp('watch status', 'Dropped'),
  }[status]),
  play: status => ({
    'In progress': tp('play status', 'In progress'),
    Planning: tp('play status', 'Planning'),
    Completed: tp('play status', 'Completed'),
    Paused: tp('play status', 'Paused'),
    Dropped: tp('play status', 'Dropped'),
  }[status]),
  read: status => ({
    'In progress': tp('read status', 'In progress'),
    Planning: tp('read status', 'Planning'),
    Completed: tp('read status', 'Completed'),
    Paused: tp('read status', 'Paused'),
    Dropped: tp('read status', 'Dropped'),
  }[status]),
  listen: status => ({
    'In progress': tp('listen status', 'In progress'),
    Planning: tp('listen status', 'Planning'),
    Completed: tp('listen status', 'Completed'),
    Paused: tp('listen status', 'Paused'),
    Dropped: tp('listen status', 'Dropped'),
  }[status]),
};

const GENERIC = status => ({
  'In progress': t('In progress'),
  Planning: t('Planning'),
  Completed: t('Completed'),
  Paused: t('Paused'),
  Dropped: t('Dropped'),
}[status]);

/** The readable label of a stored status value ("In progress", "Planning", …)
 * for one media type; an unknown type gets the plain label, an unknown status
 * is returned as it is.
 */
export function statusLabel(status, mediaType) {
  if (!status) return '';
  const lookup = BY_FAMILY[verbFamily(mediaType)];
  const worded = lookup && lookup(status);
  // A catalog without the family entry returns the English text; the plain
  // translated label is the better fallback then.
  return (worded && worded !== status ? worded : GENERIC(status)) || status;
}
