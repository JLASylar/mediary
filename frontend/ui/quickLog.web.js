import { withBasePath } from './basePath.web.js';

// Browser transport for 「记一笔」 (quick log): library suggestions (the search
// overlay endpoint), provider search for titles not in the library yet, the
// item's tracking state, and one save through the public tracking API
// (POST media/<type>/ for a new title, PATCH media/<type>/<source>/<id>/ for a
// tracked one).

export const STATUS_BY_CODE = ['Planning', 'In progress', 'Paused', 'Completed', 'Dropped'];
// Types the provider search can add from the sheet (seasons and episodes cannot be searched).
export const QUICK_LOG_TYPES = ['movie', 'tv', 'anime', 'game', 'book', 'manga'];
const EPISODIC = new Set(['tv', 'season', 'anime', 'manga', 'book', 'comic']);

const segment = value => encodeURIComponent(value);
const csrf = () => document.cookie.match(/csrftoken=([^;]+)/)?.[1] || '';

export function family(type) {
  if (type === 'game' || type === 'boardgame') return 'play';
  return ['book', 'manga', 'comic', 'comicissue'].includes(type) ? 'read' : 'watch';
}

export function mediaPath(identity) {
  const coordinated = identity.mediaType === 'season' && identity.seasonNumber != null;
  return `/api/v1/media/${segment(coordinated ? 'tv' : identity.mediaType)}/${segment(identity.source)}/${segment(identity.mediaId)}`
    + (coordinated ? `/${segment(identity.seasonNumber)}` : '');
}

async function getJson(path, { signal, query } = {}) {
  const url = new URL(withBasePath(path), window.location.origin);
  Object.entries(query || {}).forEach(([key, value]) => { if (value != null && value !== '') url.searchParams.set(key, value); });
  const response = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' }, signal });
  if (!response.ok) {
    const error = new Error(`HTTP ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

const absolute = image => (image ? new URL(image, window.location.origin).toString() : null);

/** Library hits from the search overlay's suggestion endpoint (items the user already has). */
export async function searchLibrary(suggestionsUrl, query, type, signal) {
  const path = new URL(suggestionsUrl, window.location.origin).pathname;
  const data = await getJson(path, { signal, query: { q: query, media_type: type || 'all', format: 'json' } });
  return (Array.isArray(data?.suggestions) ? data.suggestions : [])
    .filter(hit => hit.identity?.mediaType && hit.identity?.source && hit.identity?.mediaId)
    .map(hit => ({
      key: `lib-${hit.identity.mediaType}-${hit.identity.source}-${hit.identity.mediaId}`,
      identity: { mediaType: hit.identity.mediaType, source: hit.identity.source, mediaId: String(hit.identity.mediaId), seasonNumber: null },
      title: hit.title,
      subtitle: hit.subtitle || '',
      image: absolute(hit.image),
      href: hit.url,
      inLibrary: true,
    }));
}

/** Catalogue hits (TMDB, IGDB …) for one media type; an unconfigured provider just yields nothing. */
export async function searchProvider(type, query, signal) {
  if (!QUICK_LOG_TYPES.includes(type)) return [];
  const data = await getJson(`/api/v1/search/${segment(type)}/`, { signal, query: { search: query, limit: 8 } });
  return (Array.isArray(data?.results) ? data.results : []).map(hit => ({
    key: `prov-${hit.media_type || type}-${hit.source}-${hit.media_id}`,
    identity: { mediaType: hit.media_type || type, source: hit.source, mediaId: String(hit.media_id), seasonNumber: null },
    title: hit.title,
    subtitle: [hit.year, Array.isArray(hit.platforms) ? hit.platforms.slice(0, 2).join(', ') : ''].filter(Boolean).join(' · '),
    image: absolute(hit.image),
    href: '',
    inLibrary: false,
  }));
}

/** Current tracking state: { tracked, status, score, progress }. */
export async function loadState(identity, signal) {
  try {
    const data = await getJson(`${mediaPath(identity)}/state/`, { signal });
    const latest = (data?.consumptions || [])[0] || null;
    const code = latest?.status;
    return {
      tracked: Boolean(data?.tracked),
      status: typeof code === 'number' ? STATUS_BY_CODE[code] || null : code || null,
      score: latest?.score ?? null,
      progress: latest?.progress ?? null,
    };
  } catch (error) {
    if (error?.name === 'AbortError') throw error;
    // Manual items answer 404 when untracked; treat as new.
    if (error?.status === 404) return { tracked: false, status: null, score: null, progress: null };
    throw error;
  }
}

export const isEpisodic = type => EPISODIC.has(type);

/** Save status / score / progress in one request. */
export async function saveQuickLog(identity, values, tracked) {
  const body = {};
  if (values.status) body.status = values.status;
  if (values.score !== undefined) body.score = values.score;
  if (values.progress != null && Number.isFinite(Number(values.progress))) body.progress = Number(values.progress);
  const path = tracked ? `${mediaPath(identity)}/` : `/api/v1/media/${segment(identity.mediaType === 'season' ? 'season' : identity.mediaType)}/`;
  if (!tracked) {
    if (identity.source === 'manual') throw new Error('manual');
    Object.assign(body, { source: identity.source, media_id: identity.mediaId });
    if (identity.seasonNumber != null) body.season_number = identity.seasonNumber;
    if (!body.status) body.status = 'Planning';
  }
  const response = await fetch(withBasePath(path), {
    method: tracked ? 'PATCH' : 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'X-CSRFToken': csrf() },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const error = new Error(`HTTP ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return true;
}

/** Ask the shell to open the quick log sheet, optionally on a given item (detail page bar). */
export function openQuickLog(item = null) {
  window.dispatchEvent(new CustomEvent('mediary:quicklog', { detail: { item } }));
}
