import React, { useCallback, useEffect, useRef, useState } from 'react';
import { MotionGlobalConfig } from 'motion';
import { mountRoot } from '../settings/root';
import { PeopleMap } from './PeopleMap.web.jsx';
import { withBasePath } from './basePath.web.js';
import { navigateWithPoster } from './viewTransition.web.js';

// Browser adapter for the detail-page people map. Data comes from
// /api/v1/people/graph/ (credits stored locally, limited to titles I track):
// `item=` for a title centre, `person=` for a person centre. Each answer holds
// both rings for its centre and is merged into one cache, so going back is
// instant. The 关系图 / 列表 switch hides the classic cast and crew rows
// (sections marked .mediary-cast-section) while the map shows; the choice is
// remembered per device.

const VIEW_KEY = 'mediary.detail.people';

function storage(value) {
  try {
    if (value === undefined) return window.localStorage.getItem(VIEW_KEY);
    window.localStorage.setItem(VIEW_KEY, value);
  } catch (error) { /* private mode */ }
  return null;
}

function newGraph() {
  return { titles: new Map(), people: new Map(), adj: new Map(), ready: new Set(), views: new Map() };
}

function link(graph, a, b) {
  if (!graph.adj.has(a)) graph.adj.set(a, new Set());
  if (!graph.adj.has(b)) graph.adj.set(b, new Set());
  graph.adj.get(a).add(b);
  graph.adj.get(b).add(a);
}

function merge(graph, body) {
  for (const t of body.titles || []) graph.titles.set(t.key, { ...graph.titles.get(t.key), ...t });
  for (const p of body.people || []) {
    const known = graph.people.get(p.key);
    graph.people.set(p.key, { ...known, ...p, count: Math.max(p.count || 0, known?.count || 0) });
  }
  for (const [a, b] of body.links || []) link(graph, a, b);
  // Each centre keeps the rings the server chose for it, so a map looks the same
  // however many other centres have been visited (and merged) before it.
  if (body.center) { graph.ready.add(body.center); graph.views.set(body.center, { ring: body.ring || [], links: body.links || [] }); }
}

function Adapter({ host, props }) {
  const { labels } = props;
  const graph = useRef(newGraph()).current;
  const [version, setVersion] = useState(0);
  const [center, setCenter] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [empty, setEmpty] = useState(false);
  const hasList = Boolean(document.querySelector('.mediary-cast-section'));
  const [view, setView] = useState(() => (hasList ? storage() || 'map' : 'map'));
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const root = `t:${props.item}`;

  useEffect(() => { MotionGlobalConfig.skipAnimations = reduced; }, [reduced]);

  useEffect(() => {
    const showMap = view === 'map' && !empty;
    document.documentElement.dataset.peopleView = showMap ? 'map' : 'list';
    return () => { delete document.documentElement.dataset.peopleView; };
  }, [view, empty]);

  const request = useCallback(async (id, options = {}) => {
    const push = options.push !== false;
    if (graph.ready.has(id)) { setCenter({ id, push, from: id, n: Math.random() }); return; }
    setLoading(true);
    setError(false);
    const query = id.startsWith('p:') ? `person=${encodeURIComponent(id.slice(2))}` : `item=${encodeURIComponent(id.slice(2))}`;
    try {
      const response = await fetch(withBasePath(`${props.graphPath}?${query}`), { credentials: 'same-origin', headers: { Accept: 'application/json' } });
      if (!response.ok) throw new Error(String(response.status));
      const body = await response.json();
      merge(graph, body);
      graph.ready.add(id);
      setVersion(v => v + 1);
      setCenter({ id, push, from: id, n: Math.random() });
      // Nobody shared with another title in the library: the map would be a lone star; keep the list.
      if (id === root) setEmpty(!(body.people || []).some(person => (person.count || 0) >= 2));
    } catch (err) {
      setError(true);
    } finally {
      setLoading(false);
    }
  }, [graph, props.graphPath, root]);

  useEffect(() => { request(root, { push: false }); }, [request, root]);

  const changeView = next => { storage(next); setView(next); };
  const onOpenTitle = useCallback((title, rect) => {
    if (title?.href) navigateWithPoster(withBasePath(title.href), rect, title.image);
  }, []);
  const onOpenPerson = useCallback(person => { if (person?.href) window.location.assign(withBasePath(person.href)); }, []);

  return <PeopleMap view={view} hasList={hasList} empty={empty && !loading} onView={changeView} labels={labels}
    graph={graph} version={version} center={center} reduced={reduced} loading={loading} error={error}
    onRequest={request} onOpenTitle={onOpenTitle} onOpenPerson={onOpenPerson} onReset={() => request(root)} />;
}

export function mountPeopleMap(host, props) {
  return mountRoot(host, <Adapter host={host} props={props || {}} />);
}
