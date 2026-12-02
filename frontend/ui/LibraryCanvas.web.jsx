import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { animate } from 'motion';
import { forceCollide, forceSimulation, forceX, forceY } from 'd3-force';
import { interpolateZoom } from 'd3-interpolate';
import { pointer, select } from 'd3-selection';
import { zoom as d3zoom, zoomIdentity } from 'd3-zoom';
import { hasPeopleClusters, isOrdinal, makeGroups, matchItems, MODES } from './libraryCanvasGroups.js';
import { QuickSheet, Toasts } from './MediaryHome.web.jsx';

// Mediary library canvas engine (web only): every poster of the current
// library view on one pannable, zoomable plane, re-clustered with animated
// transitions. Ported from the 星图 prototype (design/redesign/constellation/
// field.js; technique after Codrops "Infinite canvas" and Shirley Wu's
// clustered layouts, see AWWWARDS-NOTES.md §8).
//
// Web-only: it draws on a <canvas> 2D context (one drawImage per visible
// poster, so ~1000 posters stay at 60 fps where 1000 DOM nodes would not),
// uses d3-zoom (ISC) on DOM pointer/wheel events for the camera and d3-force
// (ISC) to pack clusters. Motion (MIT) drives a 0..1 progress for re-layouts
// and camera flights. There is no React Native canvas equivalent, so native
// keeps the grid (see LibraryCanvas.native.jsx).

const CW = 60;
const CH = 90;
const PX = 72;
const PY = 104;
const GOLD = Math.PI * (3 - Math.sqrt(5));
const MIN_K = 0.06;
const MAX_K = 5;
// Shared poster sheets: 96×144 px cells, 20×14 to a sheet (1920×2016 px).
const CELL_W = 96;
const CELL_H = 144;
const SHEET_COLS = 20;
const SHEET_ROWS = 14;
const SHEET_PER_FRAME = 24;
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const easeOut = t => 1 - (1 - t) ** 3;
const easeInOut = t => (t < 0.5 ? 4 * t * t * t : 1 - ((-2 * t + 2) ** 3) / 2);

// Hex cells ordered by distance from the centre: a cluster of n posters takes
// the first n cells, so it is a round "galaxy" rather than rows.
const CELLS = (() => {
  const cells = [];
  for (let r = -40; r <= 40; r += 1) {
    for (let q = -40; q <= 40; q += 1) {
      const x = (q + (r & 1) * 0.5) * PX;
      const y = r * PY;
      cells.push({ x, y, d: Math.hypot(x, y * 0.92) + (r & 1) * 0.01 + q * 0.0001 });
    }
  }
  return cells.sort((a, b) => a.d - b.d);
})();

function pack(n) {
  const cells = CELLS.slice(0, Math.max(1, n));
  let mx = 0; let my = 0;
  for (const c of cells) { mx += c.x; my += c.y; }
  mx /= cells.length; my /= cells.length;
  let R = 0;
  const out = cells.map(c => { const x = c.x - mx; const y = c.y - my; R = Math.max(R, Math.hypot(x, y)); return { x, y }; });
  return { cells: out, R: R + CH * 0.6 + 10 };
}

function lerpT(a, b, v) {
  return zoomIdentity.translate(a.x + (b.x - a.x) * v, a.y + (b.y - a.y) * v).scale(a.k + (b.k - a.k) * v);
}

class CanvasField {
  constructor(host, canvas, labelLayer, { reduced = false, onOpen, onQuick, onCluster, onStats } = {}) {
    Object.assign(this, { host, canvas, labelLayer, reduced, onOpen, onQuick, onCluster, onStats });
    this.ctx = canvas.getContext('2d');
    this.nodes = [];
    this.sheets = [];
    this.pendingSheet = [];
    this.byKey = new Map();
    this.t = zoomIdentity;
    this.prog = 1;
    this.hl = null;
    this.hover = null;
    this.clusters = [];
    this.pad = { t: 112, r: 32, b: 72, l: 32 };
    this.frames = [];
    this.dirty = true;
    this.alive = true;
    const style = getComputedStyle(host);
    this.colors = {
      card: style.getPropertyValue('--lc-card').trim() || '#16181f',
      line: style.getPropertyValue('--lc-line').trim() || 'rgba(245,241,232,0.10)',
      dot: style.getPropertyValue('--lc-dot').trim() || '#7b7f8c',
      accent: style.getPropertyValue('--lc-accent').trim() || '#f2b33d',
    };
    this.loop = this.loop.bind(this);
    this.resize();
    this.observer = new ResizeObserver(() => this.resize());
    this.observer.observe(host);
    this.initZoom();
    this.initPointer();
    this.statsTimer = setInterval(() => this.onStats?.({ fps: this.frames.length, drawn: this.drawn || 0, nodes: this.nodes.length }), 1000);
    requestAnimationFrame(this.loop);
  }

  destroy() {
    this.alive = false;
    this.anim?.stop();
    this.fly?.stop();
    this.observer.disconnect();
    clearInterval(this.statsTimer);
    this.sel?.on('.zoom', null);
  }

  // ---------- data ----------
  setItems(items) {
    const seen = new Set();
    for (const it of items) {
      seen.add(it.key);
      let n = this.byKey.get(it.key);
      if (!n) {
        n = { it, x: 0, y: 0, tx: 0, ty: 0, sx: 0, sy: 0, a: 0, ta: 0, sa: 0, s: 1, ts: 1, ss: 1, del: 0, bend: 0, hf: 1, lift: 0, img: null, ok: false, lt: 0, big: null, fresh: true };
        this.byKey.set(it.key, n);
        this.nodes.push(n);
        this.loadImage(n);
      } else {
        n.it = it;
      }
    }
    for (const n of this.nodes) n.gone = !seen.has(n.it.key);
    this.dirty = true;
  }

  loadImage(n) {
    if (!n.it.thumb) return;
    const img = new Image();
    img.decoding = 'async';
    img.referrerPolicy = 'no-referrer';
    // Decode away from the main thread before the first draw: drawing an image
    // that is loaded but not decoded stalls the frame it first appears in.
    img.onload = () => {
      const ready = () => { if (!this.alive) return; this.pendingSheet.push(n); this.dirty = true; };
      if (img.decode) img.decode().then(ready, ready); else ready();
    };
    img.src = n.it.thumb;
    n.img = img;
  }

  // Posters are copied once, small, onto a few shared sheets. A frame of the
  // whole library then samples a handful of textures instead of one per poster
  // (1,400 separate images per frame is what made dragging stutter); a poster
  // drawn larger than its sheet cell uses its own image again.
  flushSheet(now) {
    const queue = this.pendingSheet;
    for (let count = 0; queue.length && count < SHEET_PER_FRAME; count += 1) {
      const n = queue.shift();
      if (n.gone && n.a < 0.01) continue;
      let sheet = this.sheets[this.sheets.length - 1];
      if (!sheet || sheet.used >= SHEET_COLS * SHEET_ROWS) {
        const canvas = document.createElement('canvas');
        canvas.width = SHEET_COLS * CELL_W; canvas.height = SHEET_ROWS * CELL_H;
        sheet = { canvas, ctx: canvas.getContext('2d'), used: 0 };
        this.sheets.push(sheet);
      }
      const sx = (sheet.used % SHEET_COLS) * CELL_W; const sy = Math.floor(sheet.used / SHEET_COLS) * CELL_H;
      sheet.used += 1;
      try {
        sheet.ctx.drawImage(n.img, sx, sy, CELL_W, CELL_H);
        n.cell = { canvas: sheet.canvas, sx, sy };
      } catch (error) { n.cell = null; }
      n.ok = true; n.lt = now;
    }
    if (queue.length) this.dirty = true;
  }

  // ---------- size / camera ----------
  resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const W = this.host.clientWidth || 1;
    const H = this.host.clientHeight || 1;
    if (W === this.W && H === this.H && dpr === this.dpr) return;
    Object.assign(this, { W, H, dpr });
    this.canvas.width = Math.round(W * dpr);
    this.canvas.height = Math.round(H * dpr);
    this.canvas.style.width = `${W}px`;
    this.canvas.style.height = `${H}px`;
    this.pad = W < 640 ? { t: 136, r: 16, b: 72, l: 16 } : { t: 112, r: 32, b: 72, l: 32 };
    this.dirty = true;
  }

  initZoom() {
    this.zoom = d3zoom().scaleExtent([MIN_K, MAX_K])
      // Wheel is handled below (trackpad pans, pinch / mouse wheel zooms); double click opens posters, not zoom.
      .filter(e => !e.button && e.type !== 'wheel' && e.type !== 'dblclick')
      .on('zoom', e => { this.t = e.transform; this.dirty = true; if (e.sourceEvent) { this.stopFly(); this.userMoved = true; } })
      .on('start', e => { if (e.sourceEvent) this.canvas.classList.add('is-grabbing'); })
      .on('end', () => this.canvas.classList.remove('is-grabbing'));
    this.sel = select(this.canvas).call(this.zoom);
    this.canvas.addEventListener('wheel', e => {
      e.preventDefault();
      this.stopFly();
      this.userMoved = true;
      const trackpadPan = !e.ctrlKey && e.deltaMode === 0 && (Math.abs(e.deltaX) > 0.5 || (Math.abs(e.deltaY) < 40 && e.deltaY % 1 !== 0));
      if (trackpadPan) this.zoom.translateBy(this.sel, -e.deltaX / this.t.k, -e.deltaY / this.t.k);
      else {
        const f = Math.exp(-e.deltaY * (e.ctrlKey ? 0.012 : 0.0022) * (e.deltaMode === 1 ? 20 : 1));
        this.zoom.scaleBy(this.sel, f, pointer(e, this.canvas));
      }
    }, { passive: false });
  }

  initPointer() {
    let timer = null; let sx = 0; let sy = 0; let fired = false; let moved = false;
    const cancel = () => { clearTimeout(timer); timer = null; };
    this.canvas.addEventListener('pointermove', e => {
      if (Math.hypot(e.clientX - sx, e.clientY - sy) > 8) { moved = true; cancel(); }
      if (e.pointerType === 'mouse') this.setHover(this.hitClient(e.clientX, e.clientY));
    });
    this.canvas.addEventListener('pointerleave', () => this.setHover(null));
    this.canvas.addEventListener('pointerdown', e => {
      fired = false; moved = false; sx = e.clientX; sy = e.clientY; cancel();
      if (e.pointerType !== 'mouse') {
        const n = this.hitClient(sx, sy);
        if (n) timer = setTimeout(() => { fired = true; timer = null; navigator.vibrate?.(8); this.onQuick?.(n.it, this.clientRect(n)); }, 480);
      }
    });
    this.canvas.addEventListener('pointerup', cancel);
    this.canvas.addEventListener('pointercancel', cancel);
    this.canvas.addEventListener('contextmenu', e => {
      const n = this.hitClient(e.clientX, e.clientY);
      if (!n) return;
      e.preventDefault();
      if (!fired) this.onQuick?.(n.it, this.clientRect(n));
    });
    this.canvas.addEventListener('click', e => {
      if (fired || moved) { fired = false; return; }
      const n = this.hitClient(e.clientX, e.clientY);
      if (n) this.onOpen?.(n.it, this.clientRect(n));
    });
  }

  setHover(n) {
    if (n === this.hover) return;
    this.hover = n;
    this.dirty = true;
    this.canvas.style.cursor = n ? 'pointer' : '';
  }

  proj(n) {
    const t = this.t;
    const sc = t.k * n.s * (1 + n.lift * 0.1);
    return { px: t.x + n.x * t.k, py: t.y + n.y * t.k, w: CW * sc, h: CH * sc };
  }

  clientRect(n) {
    const p = n._p || this.proj(n);
    const box = this.canvas.getBoundingClientRect();
    return { x: box.left + p.px - p.w / 2, y: box.top + p.py - p.h / 2, w: p.w, h: p.h, left: box.left + p.px - p.w / 2, top: box.top + p.py - p.h / 2, right: box.left + p.px + p.w / 2, bottom: box.top + p.py + p.h / 2 };
  }

  hitClient(cx, cy) {
    const box = this.canvas.getBoundingClientRect();
    const x = cx - box.left; const y = cy - box.top;
    for (let i = this.nodes.length - 1; i >= 0; i -= 1) {
      const n = this.nodes[i]; const p = n._p;
      if (!p || n.a * n.hf < 0.25) continue;
      if (Math.abs(x - p.px) <= p.w / 2 && Math.abs(y - p.py) <= p.h / 2) return n;
    }
    return null;
  }

  // ---------- layout ----------
  // groups: [{ key, label, sub, items, count, person? }] in reading order.
  layout(groups, { ordinal = false, intro = false, fit = true } = {}) {
    const targets = new Map();
    const cl = groups.map((g, i) => { const pk = pack(g.count); return { g, i, r: pk.R, cells: pk.cells, x: 0, y: 0 }; });
    // Ordinal clusters (decade, rating, status) keep reading order left to right; nominal ones spiral out biggest first.
    let acc = 0;
    const total = cl.reduce((s, c) => s + c.r * 2 + 90, 0);
    for (const c of cl) {
      if (ordinal) { c.ox = acc + c.r - total / 2; acc += c.r * 2 + 90; c.x = c.ox; c.y = (c.i % 2 ? 1 : -1) * 20; }
      else { const rr = 260 * Math.sqrt(c.i); c.x = Math.cos(c.i * GOLD) * rr; c.y = Math.sin(c.i * GOLD) * rr * 0.7; }
    }
    const asp = clamp(this.W / this.H, 0.5, 2.2);
    // A portrait screen cannot fit an ordinal row legibly: wrap it into rows, still read left to right.
    const cols = this.W / this.H < 0.9 ? 2 : this.W / this.H < 1.3 ? 3 : cl.length;
    if (ordinal && cols < cl.length) {
      let y = 0; let prev = 0;
      for (let start = 0; start < cl.length; start += cols) {
        const row = cl.slice(start, start + cols);
        const rowR = Math.max(...row.map(c => c.r));
        y += start ? prev + rowR + 110 : 0;
        const width = row.reduce((sum, c) => sum + c.r * 2 + 70, -70);
        let x = -width / 2;
        for (const c of row) { c.x = x + c.r; c.y = y; x += c.r * 2 + 70; }
        prev = rowR;
      }
    } else {
      const sim = forceSimulation(cl).stop()
        .force('collide', forceCollide(d => d.r + 46).iterations(4))
        .force('x', forceX(d => (ordinal ? d.ox : 0)).strength(ordinal ? 0.6 : 0.05))
        .force('y', forceY(0).strength(ordinal ? 0.08 : 0.05 * asp));
      for (let i = 0; i < 260; i += 1) sim.tick();
    }
    for (const c of cl) c.g.items.forEach((it, i) => targets.set(it.key, { x: c.x + c.cells[i].x, y: c.y + c.cells[i].y, c }));
    for (const n of this.nodes) {
      const tg = targets.get(n.it.key);
      n.sx = n.x; n.sy = n.y; n.sa = n.a; n.ss = n.s;
      if (tg) { n.tx = tg.x; n.ty = tg.y; n.ta = 1; n.ts = 1; }
      else { n.tx = n.x * 1.2; n.ty = n.y * 1.2; n.ta = 0; n.ts = n.s * 0.6; }
      if ((intro || n.fresh) && tg) {
        // New posters rise out of their cluster's centre.
        const c = tg.c;
        n.sx = c.x + (n.tx - c.x) * 0.15; n.sy = c.y + (n.ty - c.y) * 0.15; n.sa = 0; n.ss = 0.4; n.x = n.sx; n.y = n.sy;
      }
      n.fresh = false;
      n.dist = Math.hypot(n.tx, n.ty);
      n.bend = ((n.it.seed ?? 0.5) - 0.5) * 0.5;
    }
    const live = this.nodes.filter(n => n.ta > 0);
    const maxD = Math.max(1, ...live.map(n => n.dist));
    for (const n of this.nodes) n.del = clamp(n.dist / maxD, 0, 1) * 0.38 + (n.it.seed ?? 0) * 0.08;
    // Draw order: bigger clusters underneath, so a hovered poster lifts over its neighbours.
    this.nodes.sort((a, b) => (a.ta - b.ta) || ((a.it.seed ?? 0) - (b.it.seed ?? 0)));
    this.clusters = cl.map(c => ({ key: c.g.key, label: c.g.label, sub: c.g.sub, person: c.g.person, x: c.x, y: c.y, r: c.r, count: c.g.count }));
    this.renderLabels();
    this.anim?.stop();
    this.prog = 0;
    this.dirty = true;
    const done = () => { this.prog = 1; for (const n of this.nodes) { n.x = n.tx; n.y = n.ty; n.a = n.ta; n.s = n.ts; } this.dirty = true; this.labelLayer.classList.remove('is-moving'); };
    if (this.reduced) done();
    else {
      this.labelLayer.classList.add('is-moving');
      this.anim = animate(0, 1, { duration: intro ? 1.6 : 1.2, ease: 'linear', onUpdate: v => { this.prog = v; this.dirty = true; }, onComplete: done });
    }
    if (fit) this.fitAll(intro ? 0 : 1, intro);
  }

  step() {
    const p = this.prog;
    if (p >= 1) return;
    for (const n of this.nodes) {
      const lp = clamp((p - n.del) / (1 - 0.46), 0, 1);
      const e = easeInOut(lp);
      const dx = n.tx - n.sx; const dy = n.ty - n.sy;
      const arc = Math.sin(Math.PI * e) * n.bend;
      n.x = n.sx + dx * e - dy * arc;
      n.y = n.sy + dy * e + dx * arc;
      n.a = n.sa + (n.ta - n.sa) * easeOut(lp);
      n.s = n.ss + (n.ts - n.ss) * e;
    }
  }

  bounds(test = n => n.ta > 0.5) {
    let x0 = Infinity; let y0 = Infinity; let x1 = -Infinity; let y1 = -Infinity; let any = false;
    for (const n of this.nodes) {
      if (!test(n)) continue;
      any = true;
      x0 = Math.min(x0, n.tx - CW / 2); x1 = Math.max(x1, n.tx + CW / 2);
      y0 = Math.min(y0, n.ty - CH / 2 - 44); y1 = Math.max(y1, n.ty + CH / 2);
    }
    return any ? { x0, y0, x1, y1 } : null;
  }

  viewFor(b, maxK = 1.6) {
    const p = this.pad; const W = this.W - p.l - p.r; const H = this.H - p.t - p.b;
    const k = clamp(Math.min(W / Math.max(1, b.x1 - b.x0), H / Math.max(1, b.y1 - b.y0)), MIN_K, maxK);
    const cx = (b.x0 + b.x1) / 2; const cy = (b.y0 + b.y1) / 2;
    return zoomIdentity.translate(p.l + W / 2 - cx * k, p.t + H / 2 - cy * k).scale(k);
  }

  fitAll(dur = 1, intro = false) {
    const b = this.bounds();
    if (b) this.flyTo(b, dur, intro);
  }

  flyTo(b, dur = 1, intro = false, maxK) {
    const T = this.viewFor(b, maxK);
    this.stopFly();
    if (this.reduced || dur === 0) {
      if (intro && !this.reduced) {
        // Arrive from slightly further out, so the first frame is already the whole library.
        const F = zoomIdentity.translate(T.x + (this.W / 2 - T.x) * 0.18, T.y + (this.H / 2 - T.y) * 0.18).scale(T.k * 0.82);
        this.zoom.transform(this.sel, F);
        this.fly = animate(0, 1, { duration: 1.8, ease: [0.16, 1, 0.3, 1], onUpdate: v => this.zoom.transform(this.sel, lerpT(F, T, v)), onComplete: () => { this.fly = null; } });
        return;
      }
      this.zoom.transform(this.sel, T);
      return;
    }
    const a = this.t; const { W, H } = this;
    const va = [(W / 2 - a.x) / a.k, (H / 2 - a.y) / a.k, W / a.k];
    const vb = [(W / 2 - T.x) / T.k, (H / 2 - T.y) / T.k, W / T.k];
    const iz = interpolateZoom.rho(1.2)(va, vb);
    this.fly = animate(0, 1, {
      duration: clamp((iz.duration / 1000) * 0.7, 0.6, 1.6) * dur,
      ease: [0.65, 0, 0.35, 1],
      onUpdate: v => { const [x, y, w] = iz(v); const k = W / w; this.zoom.transform(this.sel, zoomIdentity.translate(W / 2 - x * k, H / 2 - y * k).scale(k)); },
      onComplete: () => { this.fly = null; },
    });
  }

  stopFly() { this.fly?.stop(); this.fly = null; }

  flyToKeys(keys, maxK = 1.4) {
    // A camera the user aimed (search) is kept when the items re-cluster after an edit.
    this.userMoved = true;
    const set = new Set(keys);
    const b = this.bounds(n => set.has(n.it.key) && n.ta > 0.5);
    if (b) this.flyTo(b, 1, false, maxK);
  }

  zoomBy(f) {
    this.stopFly();
    const a = this.t; const { W, H } = this;
    const k = clamp(a.k * f, MIN_K, MAX_K);
    const cx = (W / 2 - a.x) / a.k; const cy = (H / 2 - a.y) / a.k;
    const T = zoomIdentity.translate(W / 2 - cx * k, H / 2 - cy * k).scale(k);
    if (this.reduced) { this.zoom.transform(this.sel, T); return; }
    this.fly = animate(0, 1, { duration: 0.45, ease: [0.3, 0.7, 0.2, 1], onUpdate: v => this.zoom.transform(this.sel, lerpT(a, T, v)), onComplete: () => { this.fly = null; } });
  }

  setHighlight(keys) { this.hl = keys ? new Set(keys) : null; this.dirty = true; }

  // ---------- cluster labels (DOM, so they stay crisp and focusable) ----------
  renderLabels() {
    this.labelLayer.replaceChildren();
    for (const c of this.clusters) {
      const el = document.createElement('button');
      el.type = 'button';
      el.className = `lc-label${c.person ? ' has-person' : ''}`;
      if (c.person) {
        if (c.person.image) {
          const img = document.createElement('img');
          img.alt = ''; img.src = c.person.image; img.referrerPolicy = 'no-referrer'; img.loading = 'lazy';
          el.appendChild(img);
        } else {
          const mono = document.createElement('i');
          mono.textContent = (c.person.name || '?').slice(0, 1);
          el.appendChild(mono);
        }
      }
      const text = document.createElement('span');
      text.className = 'lc-label-t';
      const b = document.createElement('b');
      b.textContent = c.label;
      const sub = document.createElement('span');
      sub.className = 'lc-label-s';
      sub.textContent = c.sub;
      text.append(b, sub);
      el.appendChild(text);
      el.addEventListener('click', () => {
        this.flyTo({ x0: c.x - c.r, x1: c.x + c.r, y0: c.y - c.r, y1: c.y + c.r }, 1, false, 2);
        this.onCluster?.(c);
      });
      this.labelLayer.appendChild(el);
      c.el = el;
    }
  }

  placeLabels() {
    const t = this.t; const boxes = [];
    const order = [...this.clusters].sort((a, b) => b.count - a.count);
    // Every cluster's poster disc on screen: a label may not cover a bigger cluster's posters.
    const discs = order.map(c => ({ c, x: t.x + c.x * t.k, y: t.y + c.y * t.k, r: Math.max(0, c.r * t.k - CH * 0.35 * t.k) }));
    for (const c of order) {
      if (!c.el) continue;
      const x = t.x + c.x * t.k;
      let y = t.y + (c.y - c.r) * t.k - 6;
      // A cluster that still fills the screen keeps its label pinned under the toolbar.
      const bottom = t.y + (c.y + c.r) * t.k - 40; const top = this.pad.t - 4;
      if (y < top && bottom > top + 40) y = Math.min(top, bottom);
      const rr = c.r * t.k; const small = rr < 90;
      if (c.small !== small) { c.small = small; c.el.classList.toggle('is-small', small); c.w = 0; }
      if (!c.w) { c.w = c.el.offsetWidth || 80; c.h = c.el.offsetHeight || 30; }
      const b = { x0: x - c.w / 2, x1: x + c.w / 2, y0: y - c.h, y1: y };
      let off = x < -200 || x > this.W + 200 || y < -60 || y > this.H + 200 || rr < 22;
      if (!off) for (const o of boxes) if (b.x0 < o.x1 + 6 && b.x1 > o.x0 - 6 && b.y0 < o.y1 + 2 && b.y1 > o.y0 - 2) { off = true; break; }
      if (!off) {
        for (const d of discs) {
          if (d.c === c || d.c.count < c.count || d.r <= 0) continue;
          const nx = clamp(d.x, b.x0, b.x1); const ny = clamp(d.y, b.y0, b.y1);
          if (Math.hypot(nx - d.x, ny - d.y) < d.r) { off = true; break; }
        }
      }
      if (!off) boxes.push(b);
      c.el.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0) translate(-50%, -100%)`;
      if (c.off !== off) { c.off = off; c.el.classList.toggle('is-off', off); c.el.tabIndex = off ? -1 : 0; }
    }
  }

  // ---------- render ----------
  loop(now) {
    if (!this.alive) return;
    requestAnimationFrame(this.loop);
    this.frames.push(now);
    while (this.frames.length && now - this.frames[0] > 1000) this.frames.shift();
    if (this.paused) return;
    if (!(this.prog < 1 || this.fly || this.dirty || this.easing)) return;
    this.flushSheet(now);
    this.step();
    this.draw(now);
    this.placeLabels();
    this.dirty = false;
  }

  draw(now) {
    const { ctx, W, H, dpr } = this;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    let easing = false; let drawn = 0;
    const { hl } = this;
    for (const n of this.nodes) {
      const thf = hl ? (hl.has(n.it.key) ? 1 : 0.12) : 1;
      if (Math.abs(n.hf - thf) > 0.01) { n.hf += (thf - n.hf) * (this.reduced ? 1 : 0.18); easing = true; } else n.hf = thf;
      const tl = n === this.hover ? 1 : 0;
      if (Math.abs(n.lift - tl) > 0.01) { n.lift += (tl - n.lift) * (this.reduced ? 1 : 0.24); easing = true; } else n.lift = tl;
      const p = this.proj(n);
      const a = n.a * n.hf;
      n._p = a < 0.01 ? null : p;
      if (a < 0.01 || p.px + p.w < 0 || p.px - p.w > W || p.py + p.h < 0 || p.py - p.h > H) continue;
      drawn += 1;
      const x = p.px - p.w / 2; const y = p.py - p.h / 2;
      ctx.globalAlpha = a;
      if (p.w < 5) { ctx.fillStyle = this.colors.dot; ctx.fillRect(x, y, Math.max(1, p.w), Math.max(1.5, p.h)); continue; }
      ctx.fillStyle = this.colors.card;
      ctx.fillRect(x, y, p.w, p.h);
      if (n.ok) {
        const fade = this.reduced ? 1 : Math.min(1, (now - n.lt) / 400);
        if (fade < 1) easing = true;
        ctx.globalAlpha = a * fade;
        let img = n.img;
        if (p.w > 150 && n.it.big && n.it.big !== n.it.thumb) {
          if (!n.big) { n.big = new Image(); n.big.referrerPolicy = 'no-referrer'; n.big.onload = () => { n.bigOk = true; this.dirty = true; }; n.big.src = n.it.big; }
          if (n.bigOk) img = n.big;
        }
        if (img === n.img && n.cell && p.w * dpr <= CELL_W * 1.3) ctx.drawImage(n.cell.canvas, n.cell.sx + 0.5, n.cell.sy + 0.5, CELL_W - 1, CELL_H - 1, x, y, p.w, p.h);
        else ctx.drawImage(img, x, y, p.w, p.h);
      }
      if (p.w > 14) { ctx.globalAlpha = a * 0.9; ctx.strokeStyle = this.colors.line; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, p.w - 1, p.h - 1); }
      if (p.w > 26 && n.it.progressPct != null) {
        ctx.globalAlpha = a;
        ctx.fillStyle = this.colors.line; ctx.fillRect(x, y + p.h + 4, p.w, 2);
        ctx.fillStyle = this.colors.accent; ctx.fillRect(x, y + p.h + 4, p.w * n.it.progressPct, 2);
      }
    }
    const h = this.hover;
    if (h && h._p) {
      const p = h._p;
      ctx.globalAlpha = 1;
      ctx.save();
      ctx.shadowColor = 'rgba(0,0,0,0.7)'; ctx.shadowBlur = 40; ctx.shadowOffsetY = 14;
      ctx.fillStyle = this.colors.card; ctx.fillRect(p.px - p.w / 2, p.py - p.h / 2, p.w, p.h);
      ctx.restore();
      if (h.ok) ctx.drawImage(h.bigOk ? h.big : h.img, p.px - p.w / 2, p.py - p.h / 2, p.w, p.h);
      ctx.strokeStyle = this.colors.accent; ctx.lineWidth = 1.25;
      ctx.strokeRect(p.px - p.w / 2 - 3.5, p.py - p.h / 2 - 3.5, p.w + 7, p.h + 7);
    }
    ctx.globalAlpha = 1;
    this.easing = easing;
    this.drawn = drawn;
  }

  // The poster's screen rect and image, for the shared-element page transition.
  // The poster leaves the canvas at once, so the old page's snapshot does not show it twice.
  snapshot(key) {
    const n = this.byKey.get(key);
    if (!n || !n._p) return null;
    const shot = { rect: this.clientRect(n), src: n.bigOk ? n.it.big : n.it.thumb };
    n.a = 0; n.ta = 0; this.hover = null;
    this.draw(performance.now());
    // Back from the detail page (bfcache): the poster returns to its place.
    window.addEventListener('pageshow', () => { n.a = 1; n.ta = 1; this.dirty = true; }, { once: true });
    return shot;
  }
}

/* ───────── React presentation ───────── */

// Mediary library canvas (web presentation). The 星图 prototype's library
// (design/redesign/constellation): every poster of the current filtered view
// on a pannable / zoomable plane, re-clustered by genre, decade, my rating,
// status or shared people with animated arcs; search highlights matches and
// flies the camera to them. Tap a poster for details; long press, right
// click or the quick sheet for status / score / progress +1.
//
// Web-only presentation (Canvas 2D + d3-zoom pointer handling, see
// libraryCanvasField.web.js); the native counterpart keeps the grid
// (LibraryCanvas.native.jsx). Data, requests and navigation come from the
// adapter (mountLibraryCanvas.jsx).

const fmt = (template, values = {}) => String(template || '').replace(/%\((\w+)\)s/g, (_, key) => (values[key] ?? ''));

const ICON = {
  plus: 'M12 5v14M5 12h14',
  minus: 'M5 12h14',
  fit: 'M3 9V5a2 2 0 0 1 2-2h4M15 3h4a2 2 0 0 1 2 2v4M21 15v4a2 2 0 0 1-2 2h-4M9 21H5a2 2 0 0 1-2-2v-4',
  search: 'M21 21l-4.3-4.3M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z',
  x: 'M18 6 6 18M6 6l12 12',
};

function Glyph({ name }) {
  return <svg className="lc-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false"><path d={ICON[name]} /></svg>;
}

export function LibraryCanvas({ items, people, total, loaded, loading, error, labels, quickLabels, mode, onMode, reduced = false, phone = false, onOpen, onAction, onRetry }) {
  const stageRef = useRef(null);
  const canvasRef = useRef(null);
  const labelRef = useRef(null);
  const fieldRef = useRef(null);
  const firstLayout = useRef(true);
  const [query, setQuery] = useState('');
  const [quick, setQuick] = useState(null);
  const [toasts, setToasts] = useState([]);
  const [stats, setStats] = useState(null);

  const peopleOk = useMemo(() => hasPeopleClusters(items, people), [items, people]);
  const modes = MODES.filter(m => m !== 'people' || peopleOk);
  const activeMode = modes.includes(mode) ? mode : 'genre';
  // One library page holds one media type, so its items share a verb family.
  const groupFamily = items.find(item => item?.family)?.family || 'watch';
  const statusLabel = useCallback(status => quickLabels.status?.[status]?.[groupFamily] || quickLabels.status?.[status]?.watch || status,
    [quickLabels, groupFamily]);
  const groups = useMemo(() => makeGroups(items, activeMode, { labels, people, statusLabel }), [items, activeMode, labels, people, statusLabel]);
  const matches = useMemo(() => matchItems(items, query), [items, query]);

  const toast = useCallback((message, isError = false) => {
    const id = Math.random().toString(36).slice(2);
    setToasts(list => [...list, { id, message, error: isError }]);
    setTimeout(() => setToasts(list => list.map(t => (t.id === id ? { ...t, leaving: true } : t))), 2600);
    setTimeout(() => setToasts(list => list.filter(t => t.id !== id)), 2900);
  }, []);

  const handlers = useRef({});
  handlers.current = { onOpen, openQuick: (item, rect) => setQuick({ item, rect }) };

  useLayoutEffect(() => {
    const field = new CanvasField(stageRef.current, canvasRef.current, labelRef.current, {
      reduced,
      onOpen: (item, rect) => handlers.current.onOpen(item, rect, fieldRef.current),
      onQuick: (item, rect) => handlers.current.openQuick(item, rect),
      onStats: setStats,
    });
    fieldRef.current = field;
    return () => { field.destroy(); fieldRef.current = null; };
  }, [reduced]);

  // Fill the rest of the viewport below the page header and filter bar.
  const rootRef = useRef(null);
  useLayoutEffect(() => {
    const root = rootRef.current;
    if (!root) return undefined;
    const place = () => {
      const top = root.getBoundingClientRect().top + window.scrollY;
      root.style.setProperty('--lc-top', `${Math.max(64, Math.min(top + 12, window.innerHeight * 0.45))}px`);
    };
    place();
    window.addEventListener('resize', place);
    return () => window.removeEventListener('resize', place);
  }, []);

  // Re-cluster whenever the items (another page arrived, a filter changed) or the mode change.
  useEffect(() => {
    const field = fieldRef.current;
    if (!field) return;
    field.setItems(items);
    if (!items.length) { field.layout([], {}); return; }
    const intro = firstLayout.current;
    firstLayout.current = false;
    field.layout(groups, { ordinal: isOrdinal(activeMode), intro, fit: !field.userMoved });
  }, [groups, items, activeMode]);

  useEffect(() => {
    const field = fieldRef.current;
    if (!field) return;
    field.setHighlight(matches ? matches.map(it => it.key) : null);
  }, [matches]);

  // Fly to the matches once typing pauses (Enter flies at once).
  useEffect(() => {
    if (!matches?.length) return undefined;
    const timer = setTimeout(() => fieldRef.current?.flyToKeys(matches.map(it => it.key)), 450);
    return () => clearTimeout(timer);
  }, [matches]);

  // Entrance of the toolbar, once.
  const barRef = useRef(null);
  useLayoutEffect(() => {
    if (reduced || !barRef.current) return;
    animate(barRef.current.children, { opacity: [0, 1], y: [8, 0] }, { duration: 0.4, delay: (i) => 0.05 * i, ease: [0.22, 1, 0.36, 1] });
  }, [reduced]);

  const pickMode = next => {
    if (next === activeMode) return;
    if (fieldRef.current) fieldRef.current.userMoved = false;
    onMode(next);
  };

  const runAction = useCallback(async (item, kind, value) => {
    try {
      const result = await onAction(item, kind, value);
      if (result?.message) toast(result.message);
      return result || {};
    } catch (err) {
      toast(err?.message || quickLabels.failed, true);
      return null;
    }
  }, [onAction, toast, quickLabels.failed]);

  const status = error ? labels.failed
    : loading && total ? fmt(labels.loading, { loaded, total })
      : fmt(labels.count, { count: items.length });

  return <div ref={rootRef} className={`lc-root${phone ? ' is-phone' : ''}`} data-reduced={reduced ? '1' : '0'} data-fps={stats?.fps ?? ''} data-drawn={stats?.drawn ?? ''}>
    <div ref={stageRef} className="lc-stage" role="region" aria-label={labels.region}>
      <canvas ref={canvasRef} className="lc-canvas" aria-label={labels.hint} role="img" />
      <div ref={labelRef} className="lc-labels" />
      <div ref={barRef} className="lc-bar">
        <div className="lc-modes" role="radiogroup" aria-label={labels.groupBy}>
          {modes.map(m => <button key={m} type="button" role="radio" aria-checked={m === activeMode}
            className={m === activeMode ? 'is-on' : ''} onClick={() => pickMode(m)}>{labels.modes[m]}</button>)}
        </div>
        <form className="lc-search" role="search" onSubmit={event => { event.preventDefault(); if (matches?.length) fieldRef.current?.flyToKeys(matches.map(it => it.key)); }}>
          <Glyph name="search" />
          <input type="search" value={query} placeholder={labels.search} aria-label={labels.search}
            onChange={event => setQuery(event.target.value)}
            onKeyDown={event => { if (event.key === 'Escape') { setQuery(''); event.currentTarget.blur(); } }} />
          {query ? <span className="lc-search-n" aria-live="polite">{matches?.length ? fmt(labels.matches, { count: matches.length }) : labels.noMatch}</span> : null}
          {query ? <button type="button" className="lc-search-x" aria-label={quickLabels.close} onClick={() => setQuery('')}><Glyph name="x" /></button> : null}
        </form>
      </div>
      <div className="lc-zoom" role="group">
        <button type="button" aria-label={labels.zoomIn} onClick={() => fieldRef.current?.zoomBy(1.5)}><Glyph name="plus" /></button>
        <button type="button" aria-label={labels.zoomOut} onClick={() => fieldRef.current?.zoomBy(1 / 1.5)}><Glyph name="minus" /></button>
        <button type="button" aria-label={labels.fit} onClick={() => { if (fieldRef.current) { fieldRef.current.userMoved = false; fieldRef.current.fitAll(1); } }}><Glyph name="fit" /></button>
      </div>
      <div className="lc-status" aria-live="polite">
        <span>{status}</span>
        {loading ? <i className="lc-progress" style={{ '--lc-p': total ? loaded / total : 0 }} /> : null}
        {error ? <button type="button" className="lc-retry" onClick={onRetry}>{labels.retry}</button> : null}
      </div>
      {!loading && !error && !items.length ? <p className="lc-empty">{labels.empty}</p> : null}
      {loading && !items.length ? <p className="lc-empty lc-loading" aria-hidden="true"><i className="lc-progress" style={{ '--lc-p': 0.15 }} /></p> : null}
      <p className="lc-hint">{labels.hint}</p>
    </div>
    {quick ? <div className="mh-root lc-quick-host"><QuickSheet quick={quick} labels={quickLabels} phone={phone}
      onClose={() => setQuick(null)} onAction={runAction} onOpen={item => onOpen(item, null, fieldRef.current)} /></div> : null}
    <div className="mh-root lc-quick-host"><Toasts toasts={toasts} /></div>
  </div>;
}

// The 网格 / 画布 switch shown above the library content in both views.
export function LibraryViewSwitch({ view, labels, onChange, note }) {
  return <div className="lc-switch-row">
    <div className="lc-switch" role="radiogroup" aria-label={labels.view}>
      {['grid', 'canvas'].map(v => <button key={v} type="button" role="radio" aria-checked={view === v}
        className={view === v ? 'is-on' : ''} onClick={() => onChange(v)}>{labels[v]}</button>)}
    </div>
    {note ? <span className="lc-switch-note">{note}</span> : null}
  </div>;
}
