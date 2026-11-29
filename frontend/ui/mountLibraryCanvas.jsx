import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { MotionGlobalConfig } from 'motion';
import { mountRoot } from '../settings/root';
import { LibraryCanvas, LibraryViewSwitch } from './LibraryCanvas.web.jsx';
import { saveQuickStatus } from './mediaCardQuickStatus.web.js';
import { withBasePath } from './basePath.web.js';
import { navigateWithPoster } from './viewTransition.web.js';

// Browser adapter for the Mediary library canvas on a media list page.
// - The 网格 / 画布 switch: the server keeps rendering the grid or table (the
//   layout preference, filters and htmx stay as they are); the canvas view
//   hides that content and draws the same filtered library instead.
// - Which view a device shows is remembered per device and media type in
//   localStorage, not in the account's layout preference: that preference is
//   shared with the API and the Expo app (grid / table only), and phones and
//   low-power devices should default to the fast grid while a desktop shows
//   the canvas.
// - Data: /api/v1/media/<type>/ with the page's current filter form, paged
//   200 at a time (progressive), plus /api/v1/people/graph/ for people clusters.
// - Quick actions reuse the Home quick sheet transport (status, score, +1).

const STATUS_BY_CODE = ['Planning', 'In progress', 'Paused', 'Completed', 'Dropped'];
const INCREASABLE = new Set(['tv', 'season', 'anime', 'manga', 'book', 'comic']);
const EPISODIC = new Set(['tv', 'season', 'anime']);
const PAGE = 200;
const CAP = 3000;
const fmt = (template, values = {}) => String(template || '').replace(/%\((\w+)\)s/g, (_, key) => (values[key] ?? ''));
const family = type => (type === 'game' || type === 'boardgame' ? 'play' : ['book', 'manga', 'comic', 'comicissue'].includes(type) ? 'read' : 'watch');
const usable = src => Boolean(src) && !String(src).startsWith('data:');

function hash01(text) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i += 1) { h ^= text.charCodeAt(i); h = Math.imul(h, 16777619); }
  return ((h >>> 0) % 10007) / 10007;
}

function sized(src, big) {
  if (!usable(src)) return '';
  if (src.includes('image.tmdb.org')) return src.replace(/\/(w\d+|original)\//, big ? '/w500/' : '/w185/');
  if (src.includes('images.igdb.com')) return src.replace(/\/t_[a-z0-9_]+\//, big ? '/t_cover_big_2x/' : '/t_cover_big/');
  return src;
}

function fromEntry(entry, quickLabels) {
  const it = entry.item || {};
  const type = it.media_type;
  const status = STATUS_BY_CODE[entry.status] || null;
  const total = entry.episodes_left != null ? Number(entry.progress || 0) + Number(entry.episodes_left) : null;
  const episodic = EPISODIC.has(type);
  const key = entry.item_id || `${type}/${it.source}/${it.media_id}`;
  const release = it.release_datetime ? new Date(it.release_datetime) : null;
  return {
    key,
    title: it.localized_title || it.title || '',
    altTitle: it.original_title || '',
    genres: [...(it.genres || []), ...(it.implied_genres || [])],
    year: release && !Number.isNaN(release.getTime()) ? release.getUTCFullYear() : null,
    score: entry.score ?? null,
    status,
    seed: hash01(key),
    thumb: sized(it.image, false),
    big: sized(it.image, true),
    image: sized(it.image, false),
    href: it.url,
    mediaType: type,
    family: family(type),
    typeLabel: quickLabels.types?.[type] || '',
    progressPct: status === 'In progress' && episodic && total ? Math.min(1, Number(entry.progress) / total) : null,
    canIncrease: status === 'In progress' && INCREASABLE.has(type),
    quick: { mediaType: type, source: it.source, mediaId: it.media_id, seasonNumber: it.season_number ?? null, instanceId: entry.consumption_id ?? null },
    progressUrl: `/progress_edit/${encodeURIComponent(type)}/${encodeURIComponent(entry.id)}`,
  };
}

function env() {
  const q = query => window.matchMedia(query).matches;
  const phone = q('(max-width: 767.98px)');
  const cores = navigator.hardwareConcurrency || 8;
  const memory = navigator.deviceMemory || 8;
  return { phone, reduced: q('(prefers-reduced-motion: reduce)'), lowPower: phone || cores <= 4 || memory <= 2 };
}

function storage(key, value) {
  try {
    if (value === undefined) return window.localStorage.getItem(key);
    window.localStorage.setItem(key, value);
  } catch (error) { /* private mode: the default view is used */ }
  return null;
}

// The page's current filters, as the filter toolbar would send them.
function filterParams() {
  const form = document.getElementById('filter-form');
  let params;
  if (form && typeof window.buildMediaListFilterParams === 'function') params = window.buildMediaListFilterParams(form);
  else params = new URLSearchParams(window.location.search);
  for (const key of ['layout', 'page', 'initial_load', 'format']) params.delete(key);
  return params;
}

function Adapter({ host, props }) {
  const { mediaType, labels, quickLabels } = props;
  const [device, setDevice] = useState(env);
  const viewKey = `mediary.library.view.${mediaType}`;
  const modeKey = `mediary.library.cluster.${mediaType}`;
  const [view, setView] = useState(() => storage(viewKey) || (env().lowPower ? 'grid' : 'canvas'));
  const [mode, setMode] = useState(() => storage(modeKey) || 'genre');
  const [data, setData] = useState({ items: [], total: 0, loaded: 0, loading: true, error: false });
  const [people, setPeople] = useState([]);
  const generation = useRef(0);
  const lastQuery = useRef('');

  useEffect(() => { MotionGlobalConfig.skipAnimations = device.reduced; }, [device.reduced]);
  useEffect(() => {
    const queries = ['(prefers-reduced-motion: reduce)', '(max-width: 767.98px)'].map(q => window.matchMedia(q));
    const update = () => setDevice(env());
    queries.forEach(q => q.addEventListener('change', update));
    return () => queries.forEach(q => q.removeEventListener('change', update));
  }, []);

  // The server grid / table stays in the page; the canvas view only hides it.
  useEffect(() => {
    document.documentElement.dataset.libraryView = view;
    return () => { delete document.documentElement.dataset.libraryView; };
  }, [view]);

  const load = useCallback(async () => {
    const run = generation.current + 1;
    generation.current = run;
    setData(prev => ({ ...prev, loading: true, error: false, loaded: 0 }));
    const params = filterParams();
    lastQuery.current = params.toString();
    params.set('limit', String(PAGE));
    const seen = new Map();
    let offset = 0; let total = 0;
    try {
      do {
        params.set('offset', String(offset));
        const response = await fetch(withBasePath(`${props.apiPath}?${params}`), { credentials: 'same-origin', headers: { Accept: 'application/json' } });
        if (!response.ok) throw new Error(String(response.status));
        const page = await response.json();
        if (run !== generation.current) return;
        total = Math.min(CAP, page.pagination?.total || 0);
        for (const entry of page.results || []) {
          const item = fromEntry(entry, quickLabels);
          if (!seen.has(item.key)) seen.set(item.key, item);
        }
        offset += PAGE;
        const items = [...seen.values()];
        setData({ items, total, loaded: Math.min(offset, total), loading: offset < total, error: false });
      } while (offset < total);
    } catch (error) {
      if (run === generation.current) setData(prev => ({ ...prev, loading: false, error: true }));
    }
  }, [props.apiPath, quickLabels]);

  const active = view === 'canvas';
  useEffect(() => {
    if (!active) return undefined;
    load();
    fetch(withBasePath(`${props.peoplePath}?media_type=${encodeURIComponent(mediaType)}`), { credentials: 'same-origin', headers: { Accept: 'application/json' } })
      .then(response => (response.ok ? response.json() : { people: [] }))
      .then(body => setPeople(body.people || []))
      .catch(() => setPeople([]));
    // Filter changes swap the server grid through htmx; read the new filters then.
    let timer = null;
    const onSwap = event => {
      const target = event.target;
      if (target && host.contains(target)) return;
      // Only a filter change reloads the canvas, not a modal or a card refresh.
      if (filterParams().toString() === lastQuery.current) return;
      clearTimeout(timer);
      timer = setTimeout(load, 120);
    };
    document.body.addEventListener('htmx:afterSettle', onSwap);
    return () => { clearTimeout(timer); document.body.removeEventListener('htmx:afterSettle', onSwap); };
  }, [active, load, mediaType, props.peoplePath, host]);

  const changeView = next => {
    storage(viewKey, next);
    setView(next);
  };
  const changeMode = next => {
    storage(modeKey, next);
    setMode(next);
  };

  const quickPath = identity => {
    const segment = value => encodeURIComponent(value);
    const coordinated = identity.mediaType === 'season';
    return `/api/v1/media/${segment(coordinated ? 'tv' : identity.mediaType)}/${segment(identity.source)}/${segment(identity.mediaId)}`
      + (coordinated ? `/${segment(identity.seasonNumber)}` : '')
      + `/${identity.instanceId != null ? `history/${segment(identity.instanceId)}/` : ''}`;
  };

  const patchItem = (key, patch) => setData(prev => ({ ...prev, items: prev.items.map(it => (it.key === key ? { ...it, ...patch } : it)) }));

  const onAction = useCallback(async (item, kind, value) => {
    if (kind === 'status') {
      await saveQuickStatus({ identity: item.quick }, value, props.csrfToken);
      const next = { ...item, status: value, canIncrease: value === 'In progress' && INCREASABLE.has(item.mediaType) };
      patchItem(item.key, { status: next.status, canIncrease: next.canIncrease });
      return { item: next, message: fmt(quickLabels.statusSaved, { title: item.title, status: quickLabels.status?.[value]?.[item.family] || value }) };
    }
    if (kind === 'score') {
      const response = await fetch(withBasePath(quickPath(item.quick)), {
        method: 'PATCH', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'X-CSRFToken': props.csrfToken || '' },
        body: JSON.stringify({ score: value }),
      });
      if (!response.ok) throw new Error(quickLabels.failed);
      patchItem(item.key, { score: value });
      return { item: { ...item, score: value }, message: value == null ? quickLabels.scoreCleared : fmt(quickLabels.scoreSaved, { score: value }) };
    }
    if (kind === 'increase') {
      const response = await fetch(withBasePath(item.progressUrl), {
        method: 'POST', credentials: 'same-origin',
        headers: { 'X-CSRFToken': props.csrfToken || '', 'HX-Request': 'true' }, body: new URLSearchParams({ operation: 'increase' }),
      });
      if (!response.ok) throw new Error(quickLabels.failed);
      return { item, message: quickLabels.progressSaved };
    }
    return null;
  }, [props.csrfToken, quickLabels]);

  const onOpen = useCallback((item, rect, field) => {
    if (!item?.href) return;
    const shot = field?.snapshot(item.key);
    navigateWithPoster(withBasePath(item.href), shot ? shot.rect : rect, shot ? shot.src : item.thumb);
  }, []);

  const note = !active && device.lowPower && !storage(viewKey) ? labels.lowPowerNote : '';
  return <>
    <LibraryViewSwitch view={view} labels={labels} onChange={changeView} note={note} />
    {active ? <LibraryCanvas items={data.items} people={people} total={data.total} loaded={data.loaded} loading={data.loading} error={data.error}
      labels={labels} quickLabels={quickLabels} mode={mode} onMode={changeMode} reduced={device.reduced} phone={device.phone}
      onOpen={onOpen} onAction={onAction} onRetry={load} /> : null}
  </>;
}

export function mountLibraryCanvas(host, props) {
  return mountRoot(host, <Adapter host={host} props={props || {}} />);
}
