import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { MotionGlobalConfig } from 'motion';
import { mountRoot } from '../settings/root';
import { MediaryHome } from './MediaryHome.web.jsx';
import { createRemoteHomeActions } from './homeTransportCore';
import { createWebRequest } from './webRequest.web';
import { saveQuickStatus } from './mediaCardQuickStatus.web.js';
import { withBasePath } from './basePath.web.js';

// Browser adapter for the Mediary Home island: reads the same JSON API the
// Expo app uses (library lists by status, statistics, Home rows) over the
// page's cookie session, maps entries to the plain items MediaryHome draws,
// and runs the quick actions (status, score, progress +1). Presentation and
// animation live in MediaryHome.web.jsx.

const STATUS_BY_CODE = ['Planning', 'In progress', 'Paused', 'Completed', 'Dropped'];
// Types with poster artwork; music, podcasts, videos and single episodes have
// square or landscape art that does not suit the poster sections.
const VISUAL = new Set(['movie', 'tv', 'season', 'anime', 'manga', 'game', 'book', 'comic', 'boardgame']);
const INCREASABLE = new Set(['tv', 'season', 'anime', 'manga', 'book', 'comic']);
const EPISODIC = new Set(['tv', 'season', 'anime']);

const fmt = (template, values = {}) => String(template || '').replace(/%\((\w+)\)s/g, (_, key) => (values[key] ?? ''));
const family = type => (type === 'game' || type === 'boardgame' ? 'play' : ['book', 'manga', 'comic', 'comicissue'].includes(type) ? 'read' : 'watch');
const usable = src => Boolean(src) && !String(src).startsWith('data:');

function sized(src, big) {
  if (!usable(src)) return '';
  if (src.includes('image.tmdb.org')) return src.replace(/\/(w\d+|original)\//, big === 'small' ? '/w185/' : big ? '/w780/' : '/w342/');
  if (src.includes('images.igdb.com')) return src.replace(/\/t_[a-z0-9_]+\//, big === 'small' ? '/t_cover_small_2x/' : big ? '/t_cover_big_2x/' : '/t_cover_big/');
  return src;
}

function fromEntry(entry, labels) {
  const it = entry.item || {};
  const type = it.media_type;
  const status = STATUS_BY_CODE[entry.status] || null;
  const total = entry.episodes_left != null ? Number(entry.progress || 0) + Number(entry.episodes_left) : null;
  const episodic = EPISODIC.has(type);
  return {
    key: `${type}:${it.source}:${it.media_id}:${it.season_number ?? ''}`,
    title: it.localized_title || it.title || '',
    image: sized(it.image, false),
    imageBig: sized(it.image, true),
    imageSmall: sized(it.image, 'small'),
    href: it.url,
    mediaType: type,
    family: family(type),
    typeLabel: labels.types?.[type] || '',
    status,
    score: entry.score,
    endDate: (entry.end_date || '').slice(0, 10),
    progressText: episodic && total ? `E${entry.progress} / ${total}` : '',
    progressPct: episodic && total ? Math.min(1, Number(entry.progress) / total) : null,
    canIncrease: status === 'In progress' && INCREASABLE.has(type),
    incLabel: episodic ? labels.nextEpisode : '',
    quick: { mediaType: type, source: it.source, mediaId: it.media_id, seasonNumber: it.season_number ?? null, instanceId: entry.consumption_id ?? null },
    progressUrl: `/progress_edit/${encodeURIComponent(type)}/${encodeURIComponent(entry.id)}`,
    watchOperationId: '',
  };
}

function fromCard(row, labels) {
  const card = row.card || {};
  const quick = card.quickStatus || {};
  const line = (card.lines || [])[0] || {};
  const text = line.progressText || (line.parts || []).map(part => part.text).join(' ').replace(/^\s*•\s*/, '');
  const pct = card.progressBar?.percent;
  return {
    key: row.id || card.href,
    title: card.title || '',
    image: sized(card.image?.src, false),
    imageBig: sized(card.image?.src, true),
    href: card.href,
    mediaType: card.mediaType,
    family: family(card.mediaType),
    typeLabel: labels.types?.[card.mediaType] || '',
    status: quick.status || card.statusChip?.status || null,
    score: card.score ?? null,
    endDate: '',
    progressText: text,
    progressPct: pct != null ? Math.max(0, Math.min(1, pct / 100)) : null,
    canIncrease: Boolean(row.progress?.canIncrease),
    incLabel: EPISODIC.has(card.mediaType) ? labels.nextEpisode : '',
    quick: quick.identity || null,
    progressUrl: row.progress?.url || '',
    watchOperationId: row.progress?.watchOperationId || '',
  };
}

function rowFields(row) {
  const title = [row.titleMain || row.title, row.titleDetail].filter(Boolean);
  return { title: title[0] || '', detail: title.slice(1).join(' · '), href: row.url || '', total: row.total ?? null };
}

// Rendered groups carry their rows; deferred groups only list row ids, whose
// title and items arrive with the row (loaded as the shelf nears the viewport).
function rowsFromProps(props) {
  const rows = [];
  for (const group of props.groups || []) {
    for (const row of group.rows || []) {
      rows.push({ id: row.rowId, group: group.label || '', ...rowFields(row), raw: row, state: Array.isArray(row.items) ? 'ready' : 'idle' });
    }
  }
  for (const group of props.deferredGroups || []) {
    for (const id of group.rowIds || []) {
      rows.push({ id, group: group.label || '', title: '', detail: '', href: '', total: null, raw: null, state: 'idle' });
    }
  }
  return rows;
}

function media() {
  const query = q => window.matchMedia(q).matches;
  return {
    reduced: query('(prefers-reduced-motion: reduce)'),
    phone: query('(max-width: 767.98px)'),
    hover: query('(hover: hover) and (pointer: fine)'),
  };
}

// The last stage and strip are kept in this browser, so Home paints at once on
// the next visit and the fresh lists replace it when they arrive.
const SNAP = 'mediary:home:v1:';
function readSnapshot(key) {
  try {
    const snap = JSON.parse(window.localStorage.getItem(SNAP + (key || '')) || 'null');
    return snap && Array.isArray(snap.arc) && snap.arc.length ? snap : null;
  } catch (error) { return null; }
}
function saveSnapshot(key, snap) {
  try { window.localStorage.setItem(SNAP + (key || ''), JSON.stringify(snap)); } catch (error) { /* private mode or full */ }
}
const artKey = item => (item.quick ? `${item.quick.mediaType}:${item.quick.source}:${item.quick.mediaId}` : '');
const withArt = (items, art) => items.map(item => {
  const found = art[artKey(item)] || {};
  const logo = found.url || '';
  const logoDark = Boolean(found.dark);
  return (item.logo || '') === logo && Boolean(item.logoDark) === logoDark ? item : { ...item, logo, logoDark };
});

// Keep the array the stage already has when the titles and their order are
// unchanged, so a refresh does not restart what is on screen.
function sameKeys(prev, next) {
  if (prev.length !== next.length || prev.some((item, i) => item.key !== next[i].key)) return next;
  const merged = prev.map((item, i) => (JSON.stringify(item) === JSON.stringify(next[i]) ? item : next[i]));
  return merged.every((item, i) => item === prev[i]) ? prev : merged;
}

function Adapter({ props }) {
  const labels = props.mediary?.labels || {};
  const links = props.mediary || {};
  const request = useMemo(() => createWebRequest({ csrfToken: props.csrfToken }), [props.csrfToken]);
  const home = useMemo(() => createRemoteHomeActions(request), [request]);
  const [env, setEnv] = useState(media);
  const [data, setData] = useState(() => {
    const snap = readSnapshot(props.mediary?.cacheKey);
    return { ready: Boolean(snap), arc: snap?.arc || [], done: snap?.done || [], doneTotal: snap?.doneTotal || 0, wall: [], wallTotal: 0, wallKind: 'plan', band: null, wallType: 'movie' };
  });
  const [rows, setRows] = useState(() => rowsFromProps(props));
  const cards = useRef(new Map());
  // Title lettering (a film's or game's own logo) by "type:source:id", kept
  // beside the lists so a fresh list does not drop what an earlier one had.
  const art = useRef(null);
  if (!art.current) {
    art.current = {};
    for (const item of data.arc) if (item.logo) art.current[artKey(item)] = { url: item.logo, dark: Boolean(item.logoDark) };
  }

  useEffect(() => {
    MotionGlobalConfig.skipAnimations = env.reduced;
  }, [env.reduced]);

  useEffect(() => {
    const queries = ['(prefers-reduced-motion: reduce)', '(max-width: 767.98px)', '(hover: hover) and (pointer: fine)'].map(q => window.matchMedia(q));
    const update = () => setEnv(media());
    queries.forEach(q => q.addEventListener('change', update));
    return () => queries.forEach(q => q.removeEventListener('change', update));
  }, []);

  // Home row cards carry localized progress text, the progress endpoint and the
  // watch operation id, so they refine the library entries they also show.
  const remember = useCallback(list => {
    for (const row of list) for (const item of row.items || []) {
      const mapped = fromCard(item, labels);
      if (mapped.href) cards.current.set(mapped.href, mapped);
    }
  }, [labels]);

  const refine = useCallback(item => {
    const card = cards.current.get(item.href);
    if (!card) return item;
    return {
      ...item,
      progressText: card.progressText || item.progressText,
      progressPct: card.progressPct ?? item.progressPct,
      canIncrease: item.status === 'In progress' && (card.canIncrease || item.canIncrease),
      progressUrl: card.progressUrl || item.progressUrl,
      watchOperationId: card.watchOperationId,
      quick: card.quick || item.quick,
    };
  }, []);

  const loadSignature = useCallback(async () => {
    const list = (query, path = '/api/v1/media/') => request(path, { query }).catch(() => ({ results: [], pagination: { total: 0 } }));
    const count = (type, query) => list({ ...query, limit: 1 }, `/api/v1/media/${type}/`).then(page => page.pagination?.total || 0);
    const year = new Date().getFullYear();
    const from = `${year}-01-01`;
    const visual = page => (page.results || []).filter(entry => VISUAL.has(entry.item?.media_type)).map(entry => refine(fromEntry(entry, labels)));
    // Second wave (counts, statistics, watchlist): held back until the stage has its
    // data, so six extra requests do not queue in front of the two the hero needs.
    const loadRest = () => Promise.all([
      list({ status: 0, sort: 'date_added', direction: 'desc', limit: 80 }),
      count('movie', { status: 3, completed_date_from: from }),
      count('tv', { status: 3, completed_date_from: from }),
      count('game', { status: 3, completed_date_from: from }),
      list({ status: 3, completed_date_from: from, limit: 1 }).then(page => page.pagination?.total || 0),
      request('/api/v1/statistics/overview/', { query: { range_name: 'This Year' } }).catch(() => null),
    ]);
    // First wave: the stage first (one request), then the strip.
    const progress = await list({ status: 1, sort: 'updated', direction: 'desc', limit: 24 });
    const donePage = list({ status: 3, sort: 'end_date', direction: 'desc', limit: 24 });
    let arc = visual(progress).sort((a, b) => Number(Boolean(b.image)) - Number(Boolean(a.image)));
    if (arc.length >= 5) setData(prev => ({ ...prev, ready: true, arc: sameKeys(prev.arc, withArt(arc.slice(0, 18), art.current)) }));
    const done = await donePage;
    const doneItems = visual(done).filter(item => item.image).slice(0, 10);
    if (arc.length < 5) arc = arc.concat(visual(done).filter(item => item.image).slice(0, 12 - arc.length));
    arc = withArt(arc.slice(0, 18), art.current);
    setData(prev => ({ ...prev, ready: true, arc: sameKeys(prev.arc, arc), done: doneItems, doneTotal: done.pagination?.total || doneItems.length }));
    saveSnapshot(props.mediary?.cacheKey, { arc, done: doneItems, doneTotal: done.pagination?.total || doneItems.length });
    // The titles' own lettering, from what the server already holds. A title
    // still being looked up is asked for once more a little later.
    const loadArt = async again => {
      const items = arc.filter(item => item.quick).map(item => `${item.quick.mediaType}/${item.quick.source}/${item.quick.mediaId}`);
      if (!items.length) return;
      const query = items.map(item => `item=${encodeURIComponent(item)}`).join('&');
      const response = await fetch(withBasePath(`/api/v1/title-art/?${query}`), { credentials: 'same-origin', headers: { Accept: 'application/json' } });
      if (!response.ok) return;
      const body = await response.json();
      art.current = { ...art.current, ...(body.art || {}) };
      arc = withArt(arc, art.current);
      setData(prev => ({ ...prev, arc: sameKeys(prev.arc, withArt(prev.arc, art.current)) }));
      saveSnapshot(props.mediary?.cacheKey, { arc, done: doneItems, doneTotal: done.pagination?.total || doneItems.length });
      if (again && (body.pending || []).length) setTimeout(() => loadArt(false).catch(() => {}), 8000);
    };
    loadArt(true).catch(() => {});

    const [plan, films, series, games, finished, stats] = await loadRest();
    let wall = visual(plan).filter(item => item.image);
    let wallKind = 'plan';
    let wallTotal = plan.pagination?.total || wall.length;
    if (wall.length < 12) {
      const paused = await list({ status: 2, sort: 'updated', direction: 'desc', limit: 60 });
      const more = visual(paused).filter(item => item.image);
      if (more.length) { wall = wall.concat(more).slice(0, 60); wallKind = wall.length ? 'backlog' : 'plan'; wallTotal += paused.pagination?.total || more.length; }
    }
    const tally = {};
    wall.forEach(item => { tally[item.mediaType] = (tally[item.mediaType] || 0) + 1; });
    const wallType = Object.entries(tally).sort((a, b) => b[1] - a[1])[0]?.[0] || 'movie';
    const minutes = stats && !stats.building ? Object.values(stats.statistics?.minutes_per_media_type || {}).reduce((sum, value) => sum + (Number(value) || 0), 0) : 0;
    const asOf = new Intl.DateTimeFormat(document.documentElement.lang || undefined, { month: 'long', day: 'numeric' }).format(new Date());
    const band = {
      year,
      asOf,
      cells: [
        { key: 'films', value: films, unit: labels.unitTitles, label: labels.films, caps: 'FILMS' },
        minutes > 0
          ? { key: 'hours', value: Math.round(minutes / 60), unit: labels.unitHours, label: labels.hours, caps: 'HOURS' }
          : { key: 'finished', value: finished, unit: labels.unitTitles, label: labels.finished, caps: 'FINISHED' },
        { key: 'series', value: series, unit: labels.unitTitles, label: labels.series, caps: 'SERIES' },
        { key: 'games', value: games, unit: labels.unitGames, label: labels.games, caps: 'GAMES' },
      ],
    };
    setData(prev => ({ ...prev, wall, wallTotal, wallKind, band, wallType }));
  }, [request, labels, refine]);

  useEffect(() => {
    remember((props.groups || []).flatMap(group => group.rows || []));
    loadSignature();
  }, [loadSignature, remember, props.groups]);

  const loadRow = useCallback(async (row, retry = false) => {
    if (!retry && row.state !== 'idle') return;
    setRows(list => list.map(r => (r.id === row.id ? { ...r, state: 'loading' } : r)));
    try {
      const loaded = await home.loadRow({ rowId: row.id, limit: props.itemsLimit || undefined });
      // A row the server has nothing to build for (a disabled type, say) is dropped, as HomeShelves does.
      if (!loaded) { setRows(list => list.filter(r => r.id !== row.id)); return; }
      remember([loaded]);
      setRows(list => list.map(r => (r.id === row.id ? { ...r, ...rowFields(loaded), raw: loaded, state: 'ready' } : r)));
    } catch (error) {
      setRows(list => list.map(r => (r.id === row.id ? { ...r, state: 'error' } : r)));
    }
  }, [home, props.itemsLimit, remember]);

  const shelves = useMemo(() => rows.map(row => ({
    ...row,
    items: row.state === 'ready' ? (row.raw.items || []).map(item => fromCard(item, labels)) : null,
  })), [rows, labels]);

  const refresh = useCallback(() => {
    loadSignature();
    rows.filter(row => row.state === 'ready').forEach(row => {
      home.loadRow({ rowId: row.id, limit: props.itemsLimit || undefined }).then(loaded => {
        if (!loaded) return;
        remember([loaded]);
        setRows(list => list.map(r => (r.id === row.id ? { ...r, ...rowFields(loaded), raw: loaded } : r)));
      }).catch(() => {});
    });
  }, [loadSignature, rows, home, props.itemsLimit, remember]);

  const quickPath = identity => {
    const segment = value => encodeURIComponent(value);
    const coordinated = identity.mediaType === 'season';
    return `/api/v1/media/${segment(coordinated ? 'tv' : identity.mediaType)}/${segment(identity.source)}/${segment(identity.mediaId)}`
      + (coordinated ? `/${segment(identity.seasonNumber)}` : '')
      + `/${identity.instanceId != null ? `history/${segment(identity.instanceId)}/` : ''}`;
  };

  const onAction = useCallback(async (item, kind, value) => {
    if (kind === 'status') {
      if (!item.quick) throw new Error(labels.failed);
      await saveQuickStatus({ identity: item.quick }, value, props.csrfToken);
      refresh();
      const next = { ...item, status: value };
      return { item: next, message: fmt(labels.statusSaved, { title: item.title, status: labels.status?.[value]?.[item.family] || value }) };
    }
    if (kind === 'score') {
      if (!item.quick) throw new Error(labels.failed);
      const response = await fetch(withBasePath(quickPath(item.quick)), {
        method: 'PATCH', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'X-CSRFToken': props.csrfToken || '' },
        body: JSON.stringify({ score: value }),
      });
      if (!response.ok) throw new Error(labels.failed);
      refresh();
      return { item: { ...item, score: value }, message: value == null ? labels.scoreCleared : fmt(labels.scoreSaved, { score: value }) };
    }
    if (kind === 'increase') {
      if (!item.progressUrl) throw new Error(labels.failed);
      const body = new URLSearchParams({ operation: 'increase' });
      if (item.watchOperationId) body.set('watch_operation_id', item.watchOperationId);
      const response = await fetch(withBasePath(item.progressUrl), {
        method: 'POST', credentials: 'same-origin',
        headers: { 'X-CSRFToken': props.csrfToken || '', 'HX-Request': 'true' }, body,
      });
      if (!response.ok) throw new Error(labels.failed);
      refresh();
      return { item, message: labels.progressSaved };
    }
    return null;
  }, [labels, props.csrfToken, refresh]);

  const onOpen = useCallback(item => { if (item?.href) window.location.assign(withBasePath(item.href)); }, []);

  const model = {
    ...data,
    rows: shelves,
    links: {
      history: links.historyHref,
      settings: links.settingsHref,
      library: links.libraryHref ? `${links.libraryHref}movie` : '',
      wall: links.libraryHref ? `${links.libraryHref}${data.wallType}?status=${data.wallKind === 'plan' ? 'Planning' : 'Paused'}` : '',
    },
  };
  return <MediaryHome model={model} labels={labels} reduced={env.reduced} phone={env.phone} hover={env.hover}
    onOpen={onOpen} onAction={onAction} onLoadRow={loadRow} />;
}

export function mountMediaryHome(host, props) {
  return mountRoot(host, <Adapter props={props || {}} />);
}
