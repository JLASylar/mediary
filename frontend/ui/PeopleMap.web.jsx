import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { animate } from 'motion';

// Radial people map (web only) for the Mediary detail page, ported from the
// 星图 prototype (design/redesign/constellation/radial.js).
// Centre = a title or a person; ring 1 = its neighbours; ring 2 = their other
// titles (or co-workers) that are in my library. Clicking a ring node
// re-centres with an animated re-layout (Motion); hover / tap highlights the
// path back to the centre. Drawn as SVG with imperative updates so 60+ nodes
// can tween every frame without React re-rendering them.
//
// Web-only: SVG <image> / clipPath and pointer events; a native counterpart
// would draw with react-native-svg, which Expo does not ship today.

const NS = 'http://www.w3.org/2000/svg';
const fmt = (template, values = {}) => String(template || '').replace(/%\((\w+)\)s/g, (_, key) => (values[key] ?? ''));
const trunc = (s, n) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);
let uid = 0;

function el(tag, attrs = {}, text) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  if (text != null) node.textContent = text;
  return node;
}

class RadialMap {
  constructor(host, graph, { reduced = false, labels = {}, onCenter, onOpenTitle } = {}) {
    Object.assign(this, { host, graph, reduced, labels, onCenter, onOpenTitle });
    this.clip = `pm-clip-${uid += 1}`;
    this.svg = el('svg', { class: 'pm-svg', role: 'group' });
    const defs = el('defs');
    const clip = el('clipPath', { id: this.clip, clipPathUnits: 'objectBoundingBox' });
    clip.appendChild(el('circle', { cx: 0.5, cy: 0.5, r: 0.5 }));
    defs.appendChild(clip);
    this.gR = el('g', { class: 'pm-rings' });
    this.gE = el('g', { class: 'pm-edges' });
    this.gN = el('g', { class: 'pm-nodes' });
    this.svg.append(defs, this.gR, this.gE, this.gN);
    host.appendChild(this.svg);
    this.state = new Map();
    this.history = [];
    this.svg.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') this.highlight(null); });
    this.touch = window.matchMedia('(hover: none)').matches;
  }

  destroy() { this.anim?.stop(); this.svg.remove(); }

  nb(id) { return [...(this.graph.adj.get(id) || [])]; }

  info(id) {
    if (id.startsWith('p:')) { const p = this.graph.people.get(id); return { kind: 'p', label: p?.name || '', img: p?.image, count: p?.count || 0, dept: p?.department || '', p }; }
    const t = this.graph.titles.get(id); return { kind: 't', label: t?.title || '', img: t?.image, t };
  }

  rank(id) {
    const f = this.info(id);
    if (f.kind === 'p') return f.count * 10 + (f.dept === 'Directing' ? 3 : f.dept === 'Sound' ? 2 : 0);
    return f.t?.year || 0;
  }

  build(center) {
    const { S } = this;
    const R1 = S * 0.285; const R2 = S * (this.small ? 0.415 : 0.445);
    // The server picks both rings for a centre (a fixed number of people round a
    // title, a bounded second ring); the map draws that selection as it is.
    const view = this.graph.views?.get(center) || { ring: this.nb(center), links: [] };
    const all1 = view.ring.filter(id => this.graph.people.has(id) || this.graph.titles.has(id));
    const r1 = all1.slice(0, this.small ? 10 : 12);
    const in1 = new Set(r1);
    const nodes = new Map();
    nodes.set(center, { id: center, ring: 0, x: 0, y: 0 });
    r1.forEach((id, i) => { const a = -Math.PI / 2 + (i / r1.length) * Math.PI * 2; nodes.set(id, { id, ring: 1, a, x: Math.cos(a) * R1, y: Math.sin(a) * R1 }); });
    const r2 = new Map(); const edges = r1.map(id => [center, id]);
    const limit = this.small ? 14 : 20;
    for (const [a, b] of view.links) {
      const inner = in1.has(a) ? a : in1.has(b) ? b : null;
      const outer = inner === a ? b : a;
      if (!inner || outer === center || in1.has(outer)) continue;
      if (!this.graph.people.has(outer) && !this.graph.titles.has(outer)) continue;
      if (!r2.has(outer)) { if (r2.size >= limit) continue; r2.set(outer, []); }
      r2.get(outer).push(inner); edges.push([inner, outer]);
    }
    // Ring-two angle = circular mean of its parents, then relaxed so nothing overlaps.
    const list = [...r2.entries()].map(([id, ps]) => { let sx = 0; let sy = 0; for (const p of ps) { sx += Math.cos(nodes.get(p).a); sy += Math.sin(nodes.get(p).a); } return { id, a: Math.atan2(sy, sx), ps }; });
    list.sort((a, b) => a.a - b.a);
    const minSep = Math.min((Math.PI * 2) / Math.max(1, list.length), 30 / R2);
    for (let it = 0; it < 80; it += 1) {
      for (let i = 0; i < list.length; i += 1) {
        const A = list[i]; const B = list[(i + 1) % list.length];
        if (A === B) break;
        let d = B.a - A.a; if (i === list.length - 1) d += Math.PI * 2;
        if (d < minSep) { const push = (minSep - d) / 2; A.a -= push; B.a += push; }
      }
    }
    for (const L of list) nodes.set(L.id, { id: L.id, ring: 2, a: L.a, x: Math.cos(L.a) * R2, y: Math.sin(L.a) * R2, ps: L.ps });
    return { center, nodes, edges, more: 0, R1, R2 };
  }

  size() {
    const w = this.host.clientWidth || 600;
    this.small = w < 520;
    this.S = this.small ? 470 : 660;
    this.svg.setAttribute('viewBox', `${-this.S / 2} ${-this.S / 2} ${this.S} ${this.S}`);
  }

  dims(kind, ring) {
    const k = this.small ? 1.18 : 1;
    if (kind === 'p') return { r: [50, 22, 12][ring] * k };
    const w = [74, 32, 21][ring] * k; return { w, h: w * 1.5 };
  }

  nodeContent(g, f, ring, d) {
    g.replaceChildren();
    const fs = this.small ? 15 : 12;
    if (f.kind === 'p') {
      g.appendChild(el('circle', { class: 'pm-hit', r: Math.max(d.r + 8, 22) }));
      if (f.img) g.appendChild(el('image', { href: f.img, x: -d.r, y: -d.r, width: d.r * 2, height: d.r * 2, 'clip-path': `url(#${this.clip})`, preserveAspectRatio: 'xMidYMid slice' }));
      else { g.appendChild(el('circle', { class: 'pm-mono-bg', r: d.r })); g.appendChild(el('text', { class: 'pm-mono', dy: '.35em', 'font-size': d.r * 0.9 }, f.label.slice(0, 1))); }
      g.appendChild(el('circle', { class: 'pm-frame', r: d.r }));
      if (ring === 1) {
        g.appendChild(el('text', { class: 'pm-nm', y: d.r + fs + 2, 'font-size': fs }, trunc(f.label, 7)));
        g.appendChild(el('text', { class: 'pm-ct', y: d.r + fs * 2 + 4, 'font-size': fs * 0.82 }, fmt(this.labels.titles, { count: f.count })));
      }
    } else {
      g.appendChild(el('rect', { class: 'pm-hit', x: -d.w / 2 - 6, y: -d.h / 2 - 6, width: d.w + 12, height: d.h + 12 }));
      g.appendChild(el('rect', { class: 'pm-pbg', x: -d.w / 2, y: -d.h / 2, width: d.w, height: d.h }));
      if (f.img) g.appendChild(el('image', { href: f.img, x: -d.w / 2, y: -d.h / 2, width: d.w, height: d.h, preserveAspectRatio: 'xMidYMid slice' }));
      g.appendChild(el('rect', { class: 'pm-frame', x: -d.w / 2, y: -d.h / 2, width: d.w, height: d.h }));
      if (ring === 1) g.appendChild(el('text', { class: 'pm-nm', y: d.h / 2 + fs + 2, 'font-size': fs * 0.92 }, trunc(f.label, 7)));
    }
    const title = el('title', {}, f.kind === 'p' ? fmt(this.labels.count, { name: f.label, count: f.count }) : f.label);
    g.appendChild(title);
    g.setAttribute('aria-label', title.textContent);
  }

  centerOn(id, { push = true, from = null } = {}) {
    if (push && this.L && this.L.center !== id) this.history.push(this.L.center);
    this.size();
    const prev = this.L;
    const L = this.build(id);
    this.L = L;
    this.gR.replaceChildren(el('circle', { r: L.R1, class: 'pm-ring' }), el('circle', { r: L.R2, class: 'pm-ring pm-r2' }));
    const old = new Map(this.state); const next = new Map();
    for (const [nid, n] of L.nodes) {
      const f = this.info(nid);
      let st = old.get(nid); old.delete(nid);
      if (!st) {
        const g = el('g', { class: `pm-node k-${f.kind}`, tabindex: 0, role: 'button' });
        g.dataset.id = nid;
        st = { g, x: 0, y: 0, s: 0, o: 0 };
        // New nodes emerge from the node that was clicked, or from their parent.
        const src = from && prev?.nodes.get(from) ? prev.nodes.get(from) : null;
        const par = n.ps ? prev?.nodes.get(n.ps[0]) : null;
        const o = par || src || { x: n.x * 0.3, y: n.y * 0.3 };
        st.x = o.x; st.y = o.y;
        g.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') this.highlight(nid); });
        // Keyboard focus traces the path; a tap's focus must not, or the first tap would already re-centre.
        g.addEventListener('focus', () => { if (g.matches(':focus-visible')) this.highlight(nid); });
        g.addEventListener('click', e => { e.stopPropagation(); this.click(nid); });
        g.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); this.click(nid, true); } });
        this.gN.appendChild(g);
      }
      st.dying = false;
      this.nodeContent(st.g, f, n.ring, this.dims(f.kind, n.ring));
      st.g.classList.toggle('pm-ring0', n.ring === 0);
      st.g.classList.toggle('pm-ring2', n.ring === 2);
      Object.assign(st, { fx: st.x, fy: st.y, fs: st.s, fo: st.o, tx: n.x, ty: n.y, ts: 1, to: 1, ring: n.ring });
      next.set(nid, st);
    }
    for (const [nid, st] of old) { Object.assign(st, { fx: st.x, fy: st.y, fs: st.s, fo: st.o, tx: st.x * 1.15, ty: st.y * 1.15, ts: 0.4, to: 0, dying: true }); next.set(nid, st); }
    this.state = next;
    this.gE.replaceChildren();
    this.edges = L.edges.map(([a, b]) => { const p = el('path', { class: `pm-edge${a === L.center ? ' pm-e1' : ''}` }); this.gE.appendChild(p); return { a, b, p }; });
    this.highlight(null);
    const apply = v => {
      for (const st of this.state.values()) {
        st.x = st.fx + (st.tx - st.fx) * v; st.y = st.fy + (st.ty - st.fy) * v; st.s = st.fs + (st.ts - st.fs) * v; st.o = st.fo + (st.to - st.fo) * v;
        st.g.setAttribute('transform', `translate(${st.x.toFixed(1)} ${st.y.toFixed(1)}) scale(${Math.max(0.01, st.s).toFixed(3)})`);
        st.g.style.opacity = st.o.toFixed(3);
      }
      for (const e of this.edges) {
        const A = this.state.get(e.a); const B = this.state.get(e.b);
        if (!A || !B) continue;
        // Ring-one to ring-two edges bow outward along the circle; centre spokes are straight.
        const mx = (A.x + B.x) / 2; const my = (A.y + B.y) / 2; const len = Math.hypot(mx, my) || 1; const bow = e.a === this.L.center ? 0 : 18;
        e.p.setAttribute('d', `M${A.x.toFixed(1)} ${A.y.toFixed(1)} Q${(mx + (mx / len) * bow).toFixed(1)} ${(my + (my / len) * bow).toFixed(1)} ${B.x.toFixed(1)} ${B.y.toFixed(1)}`);
      }
      this.gE.style.opacity = String(Math.min(1, v * 1.4));
    };
    this.anim?.stop();
    const fin = () => { for (const [nid, st] of this.state) if (st.dying) { st.g.remove(); this.state.delete(nid); } };
    if (this.reduced) { apply(1); fin(); } else this.anim = animate(0, 1, { duration: 0.95, ease: [0.22, 1, 0.36, 1], onUpdate: apply, onComplete: fin });
    this.onCenter?.(this.info(id), L, this.history.length);
  }

  highlight(id) {
    const { L } = this;
    if (!L) return;
    const on = new Set();
    if (id && id !== L.center) {
      const n = L.nodes.get(id); on.add(id); on.add(L.center);
      if (n?.ring === 1) for (const e of this.edges) if (e.a === id) on.add(e.b);
      if (n?.ring === 2) for (const p of n.ps) on.add(p);
    }
    this.svg.classList.toggle('is-focus', on.size > 0);
    for (const [nid, st] of this.state) st.g.classList.toggle('is-on', on.has(nid));
    for (const e of this.edges) e.p.classList.toggle('is-on', on.has(e.a) && on.has(e.b));
    this.hoverId = id;
  }

  click(id, keyboard = false) {
    if (!this.L) return;
    if (id === this.L.center) { const f = this.info(id); if (f.kind === 't') this.onOpenTitle?.(f.t, this.rectOf(id)); return; }
    // Touch: the first tap traces the path, the second re-centres.
    if (this.touch && !keyboard && this.hoverId !== id) { this.highlight(id); return; }
    this.request?.(id);
  }

  rectOf(id) {
    const st = this.state.get(id);
    const node = st?.g.querySelector('image') || st?.g;
    const r = node?.getBoundingClientRect();
    return r ? { left: r.left, top: r.top, w: r.width, h: r.height } : null;
  }

  back() { const id = this.history.pop(); if (id) this.request?.(id, { push: false }); }
}

/* ───────── React presentation ───────── */

// Mediary detail-page people map (web presentation): the title in the
// centre, its people around it and, for each person, the other titles in my
// library as a second ring. Click a person to re-centre on them; hover or tap
// traces the path. The 关系图 / 列表 switch beside the heading goes back to the
// classic cast / crew rows. Web-only (SVG radial above); data and navigation
// come from mountPeopleMap.jsx; the native counterpart is PeopleMap.native.jsx.

export function PeopleViewSwitch({ view, labels, onChange }) {
  return <div className="pm-switch" role="radiogroup" aria-label={labels.view}>
    {['map', 'list'].map(v => <button key={v} type="button" role="radio" aria-checked={view === v}
      className={view === v ? 'is-on' : ''} onClick={() => onChange(v)}>{labels[v]}</button>)}
  </div>;
}

function RadialView({ graph, version, center, labels, reduced, loading, error, onRequest, onOpenTitle, onOpenPerson, onReset }) {
  const hostRef = useRef(null);
  const mapRef = useRef(null);
  const [head, setHead] = useState(null);
  const [depth, setDepth] = useState(0);
  const handlers = useRef({});
  handlers.current = { onRequest, onOpenTitle };

  useLayoutEffect(() => {
    const map = new RadialMap(hostRef.current, graph, {
      reduced,
      labels,
      onCenter: (info, layout, historyDepth) => { setHead({ info, more: layout.more, empty: layout.nodes.size <= 1 }); setDepth(historyDepth); },
      onOpenTitle: (title, rect) => handlers.current.onOpenTitle(title, rect),
    });
    map.request = (id, options) => handlers.current.onRequest(id, options);
    mapRef.current = map;
    return () => { map.destroy(); mapRef.current = null; };
  }, [graph, reduced, labels]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !center || !graph.ready.has(center.id)) return;
    map.centerOn(center.id, { push: center.push !== false, from: center.from || null });
  }, [center, version, graph]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return undefined;
    let timer = null;
    const observer = new ResizeObserver(() => { clearTimeout(timer); timer = setTimeout(() => { if (map.L) map.centerOn(map.L.center, { push: false }); }, 150); });
    observer.observe(hostRef.current);
    return () => { observer.disconnect(); clearTimeout(timer); };
  }, []);

  const info = head?.info;
  const caption = !info ? '' : info.kind === 'p' ? fmt(labels.count, { name: info.label, count: info.count }) : info.label;
  return <div className="pm-root" data-reduced={reduced ? '1' : '0'}>
    <div className="pm-head">
      <p className="pm-caption" aria-live="polite">
        {info?.kind === 'p' && info.p?.href ? <a href={info.p.href} onClick={event => { event.preventDefault(); onOpenPerson(info.p); }} title={fmt(labels.openPerson, { name: info.label })}>{caption}</a> : caption}
        {head?.more > 0 ? <span className="pm-more">{fmt(labels.more, { count: head.more })}</span> : null}
      </p>
      <div className="pm-actions">
        {depth > 0 ? <button type="button" onClick={() => mapRef.current?.back()}>{labels.back}</button> : null}
        {depth > 0 ? <button type="button" onClick={onReset}>{labels.reset}</button> : null}
      </div>
    </div>
    <div ref={hostRef} className={`pm-host${head?.empty ? ' is-empty' : ''}`} aria-busy={loading ? 'true' : 'false'} aria-label={labels.region} role="region" />
    {loading && !head ? <p className="pm-note">{labels.loading}</p> : null}
    {error ? <p className="pm-note">{labels.failed}</p> : null}
    <p className="pm-hint">{window.matchMedia('(hover: none)').matches ? labels.touchHint : labels.hint}</p>
  </div>;
}

// The whole section: heading, the map / list switch (when the page has the classic rows) and the map.
export function PeopleMap({ view = 'map', hasList = false, empty = false, onView, labels, ...map }) {
  // A title whose people appear nowhere else in the library keeps the classic rows only.
  // It still says so: a map that is simply missing on some pages reads as broken.
  if (empty) return hasList ? <section className="pm-section pm-section-empty" aria-label={labels.region}>
    <header className="pm-section-head">
      <h2>{labels.region}</h2>
      <p className="pm-empty">{labels.empty}</p>
    </header>
  </section> : <p className="pm-note">{labels.empty}</p>;
  return <section className="pm-section" aria-label={labels.region}>
    <header className="pm-section-head">
      <h2>{labels.region}</h2>
      {hasList ? <PeopleViewSwitch view={view} labels={labels} onChange={onView} /> : null}
    </header>
    {view === 'map' ? <RadialView labels={labels} {...map} /> : null}
  </section>;
}
