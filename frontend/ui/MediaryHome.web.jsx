import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { animate, inView, scroll, stagger } from 'motion';
import { attachWheelRow } from './wheelRow.web';

// Mediary Home (web presentation). Ported from the 放映厅 prototype
// (design/redesign/gallery): a full-bleed stage whose posters sit on a
// draggable 3D arc (a swipeable deck on phones), a data band with rolling
// numbers, a pinned "recently finished" strip that vertical scroll moves
// sideways, a tilted watchlist wall that lifts toward the pointer, and the
// user's configured Home rows as staggered poster shelves.
//
// Web-only presentation: CSS 3D transforms (perspective, preserve-3d),
// scroll-linked sticky pinning and pointer-distance lifts have no React
// Native equivalent, so the native counterpart (MediaryHome.native.jsx)
// renders the same sections flat. Data, requests and navigation come from the
// adapter (mountMediaryHome.jsx); this file only draws and animates.
// Motion (MIT) drives every animation; reduced motion is honoured through the
// `reduced` prop (the adapter also sets MotionGlobalConfig.skipAnimations).

const EASE = [0.22, 0.8, 0.2, 1];
const OUT = [0.16, 1, 0.3, 1];
const NBSP = String.fromCharCode(160);
const pad2 = n => String(n).padStart(2, '0');
const fmt = (template, values = {}) => String(template || '').replace(/%\((\w+)\)s/g, (_, key) => (values[key] ?? ''));
const isLatin = text => /^[\x20-\x7e]+$/.test(text || '');
const EN_TYPE = { movie: 'FILM', tv: 'SERIES', season: 'SEASON', anime: 'ANIME', manga: 'MANGA', game: 'GAME', book: 'BOOK', comic: 'COMIC', boardgame: 'BOARD GAME' };
const QUICK_STATUSES = ['In progress', 'Planning', 'Completed', 'Paused'];
const STATUS_TONE = { 'In progress': 'in', Planning: 'plan', Completed: 'done', Paused: 'paused', Dropped: 'dropped' };

// Lucide (ISC) icon geometry, inlined so the island needs no icon font.
const ICONS = {
  left: [['path', { d: 'm15 18-6-6 6-6' }]],
  right: [['path', { d: 'm9 18 6-6-6-6' }]],
  plus: [['path', { d: 'M5 12h14' }], ['path', { d: 'M12 5v14' }]],
  arrow: [['path', { d: 'M5 12h14' }], ['path', { d: 'm12 5 7 7-7 7' }]],
  more: [['circle', { cx: 12, cy: 12, r: 1 }], ['circle', { cx: 19, cy: 12, r: 1 }], ['circle', { cx: 5, cy: 12, r: 1 }]],
  star: [['path', { d: 'M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.123 2.123 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.123 2.123 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.122 2.122 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.122 2.122 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.122 2.122 0 0 0 1.597-1.16z' }]],
  'In progress': [['circle', { cx: 12, cy: 12, r: 10 }], ['path', { d: 'M9 9.003a1 1 0 0 1 1.517-.859l4.997 2.997a1 1 0 0 1 0 1.718l-4.997 2.997A1 1 0 0 1 9 14.996z' }]],
  Planning: [['path', { d: 'm19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z' }]],
  Completed: [['circle', { cx: 12, cy: 12, r: 10 }], ['path', { d: 'm9 12 2 2 4-4' }]],
  Paused: [['circle', { cx: 12, cy: 12, r: 10 }], ['line', { x1: 10, x2: 10, y1: 15, y2: 9 }], ['line', { x1: 14, x2: 14, y1: 15, y2: 9 }]],
  check: [['path', { d: 'M20 6 9 17l-5-5' }]],
};

function Ic({ name, className = '' }) {
  return <svg className={`mh-ic ${className}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
    {(ICONS[name] || []).map(([Tag, attrs], index) => <Tag key={index} {...attrs} />)}
  </svg>;
}

function Score({ value }) {
  if (value == null) return null;
  return <span className="mh-score"><Ic name="star" className="mh-ic-fill" />{Number(value) % 1 ? Number(value).toFixed(1) : Number(value)}</span>;
}

// Rolling digits (odometer). Columns are driven imperatively so a re-render
// never snaps a column that Motion is still rolling.
function Odo({ value, className = '', play = true, fromZero = false, delay = 0 }) {
  const text = String(value ?? '');
  const ref = useRef(null);
  const shown = useRef(null);
  useLayoutEffect(() => {
    const node = ref.current;
    if (!node) return;
    const cols = [...node.querySelectorAll('.mh-odo-col')];
    const digits = [...text].filter(ch => /\d/.test(ch)).map(Number);
    const start = shown.current && shown.current.length === text.length && !fromZero
      ? [...shown.current].filter(ch => /\d/.test(ch)).map(Number)
      : digits.map(() => 0);
    if (!play) {
      cols.forEach((col, i) => { col.style.transform = `translateY(-${start[i] * 10}%)`; });
      return;
    }
    cols.forEach((col, i) => {
      const from = shown.current === null && !fromZero ? digits[i] : start[i];
      col.style.transform = `translateY(-${from * 10}%)`;
      if (from !== digits[i]) {
        animate(col, { y: [`-${from * 10}%`, `-${digits[i] * 10}%`] },
          { type: 'spring', visualDuration: 0.9 + (cols.length - i) * 0.08, bounce: 0.08, delay: delay + i * 0.06 });
      }
    });
    shown.current = text;
  }, [text, play, fromZero, delay]);
  return <span ref={ref} className={`mh-odo ${className}`} aria-label={text} role="text">
    {[...text].map((ch, i) => /\d/.test(ch)
      ? <span key={`${text.length}-${i}`} className="mh-odo-col" aria-hidden="true">
        {'0123456789'.split('').map(d => <span key={d}>{d}</span>)}
      </span>
      : <span key={`${text.length}-${i}`} className="mh-odo-sep" aria-hidden="true">{ch}</span>)}
  </span>;
}

function useLongPress(onLong) {
  const timer = useRef(null);
  const fired = useRef(false);
  const origin = useRef(null);
  const clear = () => { clearTimeout(timer.current); timer.current = null; };
  return {
    fired,
    handlers: {
      onPointerDown(event) {
        if (event.pointerType !== 'touch') return;
        fired.current = false;
        origin.current = { x: event.clientX, y: event.clientY };
        const target = event.currentTarget;
        timer.current = setTimeout(() => { fired.current = true; onLong(target); }, 480);
      },
      onPointerMove(event) {
        if (!timer.current || !origin.current) return;
        if (Math.abs(event.clientX - origin.current.x) + Math.abs(event.clientY - origin.current.y) > 10) clear();
      },
      onPointerUp: clear,
      onPointerCancel: clear,
      onContextMenu(event) { if (event.nativeEvent?.pointerType !== 'mouse') event.preventDefault(); },
    },
  };
}

function statusLabel(labels, item, status = item.status) {
  return labels.status?.[status]?.[item.family] || status || '';
}

function eyebrowFor(labels, item) {
  if (item.status !== 'In progress') return { zh: labels.recentlyFinished, en: `FINISHED · ${EN_TYPE[item.mediaType] || ''}` };
  if (item.family === 'play') return { zh: labels.nowPlaying, en: 'NOW PLAYING' };
  if (item.family === 'read') return { zh: labels.nowReading, en: 'NOW READING' };
  return { zh: labels.nowWatching, en: 'NOW WATCHING' };
}

function MaskTitle({ text, className, logo, dark }) {
  const [failed, setFailed] = useState('');
  // The title's own lettering when there is one. The written title stays, small,
  // under it: the lettering may be in another language, and text is what a
  // screen reader and a page search find.
  if (logo && failed !== logo) {
    return <>
      <div className={`${className} mh-has-logo`} aria-hidden="true">
        <span className="mh-mask"><span><img className={`mh-hero-logo${dark ? ' is-dark' : ''}`} src={logo} alt="" draggable="false" decoding="async" onError={() => setFailed(logo)} /></span></span>
      </div>
      <h1 className="mh-hero-written">{text}</h1>
    </>;
  }
  if (isLatin(text)) {
    return <h1 className={`${className} mh-latin`}>
      {String(text).split(/\s+/).map((word, i) => <React.Fragment key={i}>
        {i ? ' ' : null}<span className="mh-mask mh-mask-inline"><span>{word}</span></span>
      </React.Fragment>)}
    </h1>;
  }
  return <h1 className={className}><span className="mh-mask"><span>{text}</span></span></h1>;
}

/* ───────── 1. stage: arc (desktop) / deck (phone) ───────── */
function Stage({ items, labels, reduced, phone, onOpen, onQuick, onAction, active }) {
  const stageRef = useRef(null);
  const arcRef = useRef(null);
  const bgRef = useRef(null);
  const copyRef = useRef(null);
  const uiRef = useRef(null);
  const cards = useRef([]);
  const state = useRef({ pos: 0, f: reduced ? 1 : 0, anim: null, cur: -1, drag: null });
  const [cur, setCur] = useState(0);
  // `shown` trails `cur`: the copy and the backdrop only change once the arc
  // rests on a title, so a drag across five posters does not replay five reveals.
  const [shown, setShown] = useState(0);
  const [intro, setIntro] = useState(!reduced);
  const hold = useRef({ hover: false, focus: false });
  // The loading silhouette stays until the arc actually starts to unfold (images decoded).
  const [launched, setLaunched] = useState(reduced);
  const firstCopy = useRef(true);
  const item = items[Math.min(shown, items.length - 1)];

  // Images past the first few are decoded one by one after the intro, so a
  // poster never decodes while it is sliding into view.
  const [warm, setWarm] = useState(4);
  useEffect(() => {
    if (!launched || warm >= items.length) return undefined;
    let dead = false;
    const src = items[warm]?.imageBig;
    const next = () => { if (!dead) setWarm(n => n + 1); };
    if (!src) { next(); return undefined; }
    const img = new Image();
    img.decoding = 'async';
    img.src = src;
    (img.decode ? img.decode().catch(() => {}) : Promise.resolve()).then(next);
    return () => { dead = true; };
  }, [launched, warm, items]);

  // Distances follow the card's real width (set in CSS from the viewport height).
  const geometry = useCallback(() => {
    const k = (cards.current[0]?.offsetWidth || (phone ? 216 : 300)) / (phone ? 216 : 300);
    return phone
      ? { step: 230 * k, k, deck: true }
      : { step: 236 * k, depth: 230 * k, rot: 20, lift: 10 * k, k };
  }, [phone]);

  const layout = useCallback(() => {
    const s = state.current;
    const g = geometry();
    cards.current.forEach((card, i) => {
      if (!card) return;
      const d = i - s.pos;
      const ad = Math.abs(d);
      const shade = card.lastElementChild;
      const ring = shade?.previousElementSibling;
      if (ring) ring.style.opacity = String(Math.max(0, 1 - ad * 2.2));
      if (g.deck) {
        if (d < -1.2 || d > 4.5) { card.style.visibility = 'hidden'; return; }
        card.style.visibility = '';
        let x; let y; let z; let rz; let scale; let opacity;
        if (d < 0) { x = d * 300 * g.k * s.f; y = -d * 18; z = 0; rz = d * 14; scale = 1; opacity = Math.max(0, 1 + d * 0.9); }
        else { x = d * 34 * g.k * s.f; y = -d * 12 * g.k * s.f; z = -d * 60 * s.f; rz = d * 3.5 * s.f; scale = 1 - d * 0.06 * s.f; opacity = Math.max(0, Math.min(1, 1.15 - d * 0.22)); }
        card.style.transform = `translate3d(${x}px, ${y}px, ${z}px) rotateZ(${rz}deg) scale(${scale})`;
        card.style.zIndex = String(200 - Math.round(d * 20));
        card.style.opacity = String(opacity);
        if (shade) shade.style.opacity = String(Math.min(0.7, Math.max(0, d) * 0.2));
        return;
      }
      if (ad > 6) { card.style.visibility = 'hidden'; return; }
      card.style.visibility = '';
      const sx = Math.sign(d);
      const x = sx * (ad < 1 ? ad * g.step * 1.12 : g.step * 1.12 + (ad - 1) * g.step * 0.7) * s.f;
      const z = -Math.pow(ad, 1.2) * g.depth * s.f;
      const ry = -Math.max(-58, Math.min(58, d * g.rot)) * s.f;
      const y = ad * ad * g.lift * s.f;
      card.style.transform = `translate3d(${x}px, ${y}px, ${z}px) rotateY(${ry}deg)`;
      card.style.zIndex = String(200 - Math.round(ad * 20));
      card.style.opacity = String(Math.max(0, Math.min(1, (1 - ad / 6.2)) * (ad < 0.5 ? 1 : s.f)));
      if (shade) shade.style.opacity = String(Math.min(0.78, ad * 0.24));
    });
    const idx = Math.max(0, Math.min(items.length - 1, Math.round(s.pos)));
    if (idx !== s.cur) { s.cur = idx; setCur(idx); }
  }, [geometry, items.length]);

  const go = useCallback((target, velocity = 0) => {
    const s = state.current;
    const to = Math.max(0, Math.min(items.length - 1, Math.round(target)));
    s.anim?.stop();
    // The copy and the backdrop leave with the poster: they follow the
    // destination, so the words turn over while the arc is still moving.
    setShown(to);
    const far = Math.abs(to - s.pos) > 3;
    // A long way (autoplay wrapping round) is one eased sweep; a step is a
    // critically damped spring, which lands without a wobble.
    s.anim = far
      ? animate(s.pos, to, { duration: 1.25, ease: [0.65, 0, 0.2, 1], onUpdate: v => { s.pos = v; layout(); } })
      : animate(s.pos, to, { type: 'spring', stiffness: 170, damping: 26, velocity, restDelta: 0.001, onUpdate: v => { s.pos = v; layout(); } });
  }, [items.length, layout]);

  // Backdrop: the front poster, blurred, cross-fades in a layer the effect owns.
  // The poster is blurred in a small canvas and stretched over the stage, which
  // gives the soft wash of colour without a full-screen CSS blur filter (the
  // filter made Safari repaint the whole stage on every drag and scroll frame).
  useEffect(() => {
    const wrap = bgRef.current;
    const src = item?.image || item?.imageBig;
    if (!wrap || !src) return undefined;
    let dead = false;
    const img = new Image();
    img.decoding = 'async';
    img.onload = () => {
      if (dead) return;
      // Blur by pyramid: halve down to 12 px wide, then double back up. Each
      // step is the browser's bilinear resample, so the result is a smooth wash.
      const scaled = (source, w, h) => {
        const c = document.createElement('canvas');
        c.width = w; c.height = h;
        const g = c.getContext('2d');
        g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
        g.drawImage(source, 0, 0, w, h);
        return c;
      };
      const crop = document.createElement('canvas');
      crop.width = 96; crop.height = 60;
      const sh = Math.min(img.naturalHeight, img.naturalWidth / (96 / 60));
      const sy = Math.max(0, (img.naturalHeight - sh) * 0.3);
      crop.getContext('2d').drawImage(img, 0, sy, img.naturalWidth, sh, 0, 0, 96, 60);
      let step = crop;
      for (const [w, h] of [[48, 30], [24, 15], [12, 8], [24, 15], [48, 30], [96, 60], [192, 120]]) step = scaled(step, w, h);
      const layer = step;
      layer.className = 'mh-bgl';
      const ctx = layer.getContext('2d');
      ctx.fillStyle = 'rgb(14 15 19 / 50%)';
      ctx.fillRect(0, 0, layer.width, layer.height);
      wrap.append(layer);
      const olds = [...wrap.children].slice(0, -1);
      animate(layer, { opacity: [0, 1] }, { duration: firstCopy.current ? 1.2 : 0.6, ease: 'easeOut' })
        .then(() => olds.forEach(node => node.remove()));
    };
    img.src = src;
    return () => { dead = true; };
  }, [item?.image, item?.imageBig]);

  // Intro: the arc unfolds from one stacked poster while turning to the first title.
  useEffect(() => {
    const s = state.current;
    if (!items.length) return undefined;
    let cancelled = false;
    if (reduced) { s.f = 1; s.pos = 0; layout(); setIntro(false); return undefined; }
    s.f = 0; s.pos = Math.min(2, items.length - 1); layout();
    const arc = arcRef.current;
    if (arc) arc.style.opacity = '0';
    const imgs = cards.current.slice(0, 1).map(card => card?.querySelector('img')).filter(Boolean);
    const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
    (async () => {
      await Promise.race([Promise.all(imgs.map(img => img.decode?.().catch(() => {}))), wait(500)]);
      if (window.__mhIntroDelay) await wait(window.__mhIntroDelay);
      if (cancelled) return;
      window.__mhIntroStarted = performance.now();
      setLaunched(true);
      if (arc) animate(arc, { opacity: [0, 1] }, { duration: 0.6 });
      animate(0, 1, { duration: 1.2, ease: OUT, onUpdate: v => { s.f = v; layout(); } });
      s.anim = animate(s.pos, 0, { duration: 1.4, ease: OUT, onUpdate: v => { s.pos = v; layout(); } });
      await wait(650);
      if (!cancelled) setIntro(false);
    })();
    return () => { cancelled = true; s.anim?.stop(); };
    // The intro plays once per mount; later item changes only re-layout.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [items.length > 0]);

  useEffect(() => { layout(); }, [layout, items]);

  // Copy: revealed once after the intro. On every change the old words lift
  // out through their mask while the new ones rise in behind them, so the
  // block is never empty and never cut.
  const lastCopy = useRef(null);
  useLayoutEffect(() => {
    const copy = copyRef.current;
    if (!copy || intro) return;
    const stage = stageRef.current;
    const old = lastCopy.current;
    lastCopy.current = null;
    if (reduced) return;
    const words = [...copy.querySelectorAll('.mh-hero-title .mh-mask > span')];
    const rows = [...copy.querySelectorAll('.mh-hero-eyebrow, .mh-hero-written, .mh-hero-meta, .mh-hero-prog, .mh-hero-actions')];
    const first = firstCopy.current;
    firstCopy.current = false;
    if (old && stage) {
      stage.querySelectorAll('.mh-stage-copy.is-leaving').forEach(node => node.remove());
      old.classList.add('is-leaving');
      old.setAttribute('aria-hidden', 'true');
      old.inert = true;
      stage.insertBefore(old, copy);
      animate([...old.querySelectorAll('.mh-hero-title .mh-mask > span')], { y: ['0%', '-105%'] }, { duration: 0.42, ease: [0.5, 0, 0.75, 0] });
      animate([...old.querySelectorAll('.mh-hero-eyebrow, .mh-hero-written, .mh-hero-meta, .mh-hero-prog, .mh-hero-actions')], { opacity: 0, y: -8 }, { duration: 0.26, ease: 'easeIn' })
        .then(() => old.remove());
      setTimeout(() => old.remove(), 600);
    }
    const wait = old ? 0.2 : 0;
    words.forEach(w => { w.style.transform = 'translateY(105%)'; });
    rows.forEach(r => { r.style.opacity = '0'; });
    animate(words, { y: ['105%', '0%'] }, { duration: first ? 0.9 : 0.72, ease: EASE, delay: stagger(first ? 0.07 : 0.05, { startDelay: wait }) });
    animate(rows, { opacity: [0, 1], y: [first ? 14 : 10, 0] }, { duration: first ? 0.6 : 0.5, ease: EASE, delay: stagger(first ? 0.07 : 0.05, { startDelay: (first ? 0.25 : 0.1) + wait }) });
    if (first && uiRef.current) animate([...uiRef.current.children], { opacity: [0, 1] }, { duration: 0.8, delay: stagger(0.08, { startDelay: 0.3 }) });
  }, [shown, intro, reduced, item?.key]);
  // Just before React swaps the keyed copy block, keep a clone of what it showed.
  const keepCopy = () => { if (copyRef.current && !reduced && !intro) lastCopy.current = copyRef.current.cloneNode(true); };
  const shownKey = useRef(null);
  if (item?.key !== shownKey.current) { if (shownKey.current != null) keepCopy(); shownKey.current = item?.key; }

  // Drag (pointer), with inertia and rubber-banded ends.
  useEffect(() => {
    const s = state.current;
    const arc = arcRef.current;
    if (!arc) return undefined;
    const onMove = event => {
      const d = s.drag;
      if (!d || event.pointerId !== d.id) return;
      const dx = event.clientX - d.x;
      if (!d.moved && Math.abs(dx) > 6 && Math.abs(dx) > Math.abs(event.clientY - d.y)) {
        d.moved = true; arc.setPointerCapture?.(event.pointerId); arc.classList.add('is-dragging');
      }
      if (!d.moved) return;
      const g = geometry();
      const span = g.deck ? g.step : g.step * 1.1;
      let p = d.pos - dx / span;
      if (p < 0) p *= 0.35;
      if (p > items.length - 1) p = items.length - 1 + (p - items.length + 1) * 0.35;
      const now = performance.now();
      d.v = -((event.clientX - d.lx) / span) / Math.max(1, now - d.lt) * 1000;
      d.lx = event.clientX; d.lt = now;
      s.pos = p;
      // One layout per frame, however fast the mouse reports.
      if (!d.raf) d.raf = requestAnimationFrame(() => { d.raf = 0; layout(); });
    };
    const onUp = event => {
      const d = s.drag;
      if (!d || event.pointerId !== d.id) return;
      s.drag = null; arc.classList.remove('is-dragging');
      if (d.raf) { cancelAnimationFrame(d.raf); layout(); }
      if (d.moved) {
        go(s.pos + d.v * 0.18, d.v);
        arc.dataset.block = '1';
        setTimeout(() => { delete arc.dataset.block; }, 60);
      }
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
    return () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
    };
  }, [geometry, go, items.length, layout]);

  // Horizontal wheel / Shift+wheel only, so the page keeps scrolling vertically.
  useEffect(() => {
    const stage = stageRef.current;
    if (!stage) return undefined;
    let timer = null;
    const onWheel = event => {
      if (Math.abs(event.deltaX) <= Math.abs(event.deltaY) && !event.shiftKey) return;
      event.preventDefault();
      const s = state.current;
      s.anim?.stop();
      s.pos = Math.max(-0.4, Math.min(items.length - 0.6, s.pos + (event.shiftKey ? event.deltaY : event.deltaX) / 260));
      layout();
      clearTimeout(timer);
      timer = setTimeout(() => go(s.pos), 110);
    };
    stage.addEventListener('wheel', onWheel, { passive: false });
    return () => { stage.removeEventListener('wheel', onWheel); clearTimeout(timer); };
  }, [go, items.length, layout]);

  useEffect(() => {
    if (!active) return undefined;
    const onKey = event => {
      if (event.defaultPrevented || event.target.closest?.('input, textarea, select, [contenteditable], [role="dialog"]')) return;
      const stage = stageRef.current;
      if (!stage || stage.getBoundingClientRect().bottom < 120) return;
      if (event.key === 'ArrowRight') { event.preventDefault(); go(state.current.cur + 1); }
      if (event.key === 'ArrowLeft') { event.preventDefault(); go(state.current.cur - 1); }
    };
    const onResize = () => layout();
    document.addEventListener('keydown', onKey);
    window.addEventListener('resize', onResize);
    return () => { document.removeEventListener('keydown', onKey); window.removeEventListener('resize', onResize); };
  }, [active, go, layout]);

  // Autoplay: one title every few seconds, wrapping round. It waits while the
  // pointer or keyboard focus is on the stage, while a card is being dragged, a
  // sheet is open, the tab is hidden or the stage has scrolled away.
  useEffect(() => {
    if (reduced || intro || !active || items.length < 2) return undefined;
    const stage = stageRef.current;
    let seen = true;
    const io = new IntersectionObserver(([entry]) => { seen = entry.intersectionRatio > 0.6; }, { threshold: [0, 0.6, 1] });
    if (stage) io.observe(stage);
    const timer = setInterval(() => {
      const s = state.current;
      if (!seen || document.hidden || s.drag || hold.current.hover || hold.current.focus) return;
      go(s.cur >= items.length - 1 ? 0 : s.cur + 1);
    }, 5200);
    return () => { clearInterval(timer); io.disconnect(); };
  }, [reduced, intro, active, items.length, go, cur]);

  const long = useLongPress(target => {
    const i = Number(target.dataset.index);
    if (i === state.current.cur) onQuick(items[i], target.getBoundingClientRect());
  });

  const onCardClick = (event, i) => {
    if (arcRef.current?.dataset.block || long.fired.current) { long.fired.current = false; event.preventDefault(); return; }
    const s = state.current;
    if (i === s.cur && Math.abs(s.pos - i) < 0.2) onOpen(items[i]);
    else go(i);
  };

  const eyebrow = item ? eyebrowFor(labels, item) : null;
  return <section ref={stageRef} className={`mh-stage${phone ? ' is-deck' : ''}`} aria-roledescription="carousel" aria-label={labels.region}
    onPointerMove={event => { hold.current.hover = event.pointerType === 'mouse' && Boolean(event.target.closest?.('.mh-arc-card, .mh-stage-copy, .mh-stage-btns')); }}
    onPointerLeave={() => { hold.current.hover = false; }}
    onFocus={event => { hold.current.focus = event.target.matches?.(':focus-visible') || false; }}
    onBlur={() => { hold.current.focus = false; }}>
    <div ref={bgRef} className="mh-hero-bg" aria-hidden="true" />
    {launched ? null : <div className="mh-arc" aria-hidden="true"><span className="mh-skel" /><span className="mh-skel mh-skel-back" /></div>}
    <div ref={arcRef} className="mh-arc" onPointerDown={event => {
      if (event.button !== 0) return;
      state.current.anim?.stop();
      const now = performance.now();
      state.current.drag = { x: event.clientX, y: event.clientY, pos: state.current.pos, lx: event.clientX, lt: now, v: 0, moved: false, id: event.pointerId };
    }}>
      {items.map((entry, i) => <button key={entry.key} type="button" ref={node => { cards.current[i] = node; }}
        className={`mh-arc-card${i === cur ? ' is-on' : ''}${entry.image ? '' : ' is-blank'}`} data-index={i}
        aria-label={entry.title} aria-current={i === cur ? 'true' : undefined}
        onClick={event => onCardClick(event, i)} {...long.handlers}>
        {entry.imageBig && i < warm ? <img src={entry.imageBig} alt="" draggable="false" decoding="sync" fetchpriority={i === 0 ? 'high' : undefined}
          onError={event => { event.currentTarget.remove(); }} /> : null}
        <span className="mh-arc-blank" aria-hidden="true">{entry.title}</span>
        <span className="mh-arc-ring" aria-hidden="true" />
        <span className="mh-arc-shade" />
      </button>)}
    </div>
    <div className="mh-stage-fade" aria-hidden="true" />
    <span className="mh-edge" aria-hidden="true">MEDIARY · NOW SHOWING</span>
    <div ref={copyRef} className="mh-stage-copy" key={item?.key || 'none'} style={intro ? { visibility: 'hidden' } : undefined}>
      {item ? <>
        <div className="mh-hero-eyebrow"><span className="mh-dot" /><span className="mh-caps mh-amber">{eyebrow.zh}</span><span className="mh-caps">{eyebrow.en}</span></div>
        <MaskTitle text={item.title} className="mh-hero-title" logo={item.logo} dark={item.logoDark} />
        <p className="mh-hero-meta">
          {item.progressText ? <span><b>{item.progressText}</b></span> : null}
          {item.typeLabel ? <span>{item.typeLabel}</span> : null}
          {item.score != null ? <span><Score value={item.score} /></span> : null}
        </p>
        {item.progressPct != null ? <div className="mh-hero-prog">
          <div className="mh-hero-prog-row"><span>{labels.progress}</span><span>{Math.round(item.progressPct * 100)}%</span></div>
          <div className="mh-bar"><i style={{ transform: `scaleX(${item.progressPct})` }} /></div>
        </div> : null}
        <div className="mh-hero-actions">
          {item.canIncrease ? <button type="button" className="mh-btn mh-btn-primary" onClick={() => onAction(item, 'increase')}>
            <Ic name="plus" />{item.incLabel || labels.progressPlusOne}
          </button> : null}
          <button type="button" className="mh-btn mh-btn-ghost" onClick={() => onOpen(item)}>{labels.details}<Ic name="arrow" /></button>
          <button type="button" className="mh-round" aria-label={labels.moreActions} aria-haspopup="dialog"
            onClick={event => onQuick(item, event.currentTarget.getBoundingClientRect())}><Ic name="more" /></button>
        </div>
      </> : null}
    </div>
    <div ref={uiRef} className="mh-stage-ui" style={intro ? { visibility: 'hidden' } : undefined}>
      <div className="mh-stage-count"><Odo value={pad2(cur + 1)} /><span>/ {pad2(items.length)}</span></div>
      <div className="mh-stage-btns">
        <button type="button" className="mh-round" aria-label={labels.previous} disabled={cur === 0} onClick={() => go(cur - 1)}><Ic name="left" /></button>
        <button type="button" className="mh-round" aria-label={labels.next} disabled={cur >= items.length - 1} onClick={() => go(cur + 1)}><Ic name="right" /></button>
      </div>
      <span className="mh-caps mh-stage-hint">{labels.hint}</span>
    </div>
  </section>;
}

/* ───────── 2. data band ───────── */
function Band({ band, labels, reduced }) {
  const ref = useRef(null);
  const [play, setPlay] = useState(reduced);
  useEffect(() => {
    const node = ref.current;
    if (reduced || !node) return undefined;
    [...node.children].forEach(child => { child.style.opacity = '0'; });
    return inView(node, () => {
      setPlay(true);
      animate([...node.children], { opacity: [0, 1], y: [16, 0] }, { duration: 0.6, ease: EASE, delay: stagger(0.07) });
    }, { amount: 0.4 });
  }, [reduced, Boolean(band)]);
  if (!band) return null;
  return <section className="mh-wrap">
    <div ref={ref} className="mh-band">
      <div className="mh-band-lead">
        <div><div className="mh-caps mh-amber">{labels.thisYear} · THIS YEAR</div><div className="mh-band-year">{band.year}</div></div>
        <p className="mh-band-lede">{fmt(labels.asOf, { date: band.asOf })}</p>
      </div>
      {band.cells.map((cell, i) => <div key={cell.key} className="mh-band-cell">
        <div className="mh-band-big"><Odo value={cell.value} play={play} fromZero={!reduced} delay={i * 0.08} />{cell.unit ? <span className="mh-band-unit">{cell.unit}</span> : null}</div>
        <div className="mh-band-lbl"><b>{cell.label}</b><span className="mh-caps">{cell.caps}</span></div>
      </div>)}
    </div>
  </section>;
}

/* ───────── 3. recently finished: a row that scrolls sideways on its own ─────────
   It used to pin the page and turn vertical scrolling into sideways travel,
   which held the page until the whole row had gone by. Now the page scrolls
   freely; the row moves when the wheel is over it (whole notches only, so a
   trackpad swipe still scrolls the page), by dragging, or with the arrows. */
function Strip({ items, total, href, labels, reduced, phone, onOpen, onQuick }) {
  const secRef = useRef(null);
  const scrollRef = useRef(null);
  const dragged = useRef(false);
  const [focus, setFocus] = useState(0);
  const [ends, setEnds] = useState({ start: true, end: false });
  const long = useLongPress(target => {
    const i = Number(target.dataset.index);
    onQuick(items[i], target.getBoundingClientRect());
  });
  useEffect(() => {
    const sec = secRef.current;
    const node = scrollRef.current;
    if (!sec || !node) return undefined;
    const frames = [...node.querySelectorAll('.mh-sframe')];
    const posters = frames.map(frame => frame.querySelector('.mh-sf-poster'));
    const bar = sec.querySelector('.mh-strip-prog i');
    // Frame centres are measured once (and on resize); a scroll frame only reads scrollLeft.
    let centres = []; let width = 1; let max = 0;
    const measure = () => {
      width = node.clientWidth || 1;
      max = Math.max(0, node.scrollWidth - width);
      centres = frames.map(frame => frame.offsetLeft + frame.offsetWidth / 2);
    };
    let raf = 0; let last = -1; let lastEnds = '';
    const paint = () => {
      raf = 0;
      const x = node.scrollLeft;
      if (bar) bar.style.transform = `scaleX(${max > 0 ? Math.min(1, x / max) : 1})`;
      const key = `${x <= 1}|${x >= max - 1}`;
      if (key !== lastEnds) { lastEnds = key; setEnds({ start: x <= 1, end: x >= max - 1 }); }
      const mid = width * (phone ? 0.5 : 0.42);
      let best = 0; let bestDistance = 1e9;
      centres.forEach((centre, i) => {
        const c = centre - x;
        const dist = (c - mid) / width;
        const a = Math.min(1, Math.abs(dist) * 1.6);
        if (!reduced) {
          frames[i].style.setProperty('--focus', (1 - a).toFixed(3));
          if (posters[i]) posters[i].style.transform = `perspective(1200px) rotateY(${(-dist * 18).toFixed(2)}deg) scale(${(1 - a * 0.14).toFixed(3)})`;
        }
        if (Math.abs(c - mid) < bestDistance && i < items.length) { bestDistance = Math.abs(c - mid); best = i; }
      });
      if (best !== last) { last = best; setFocus(best); }
    };
    const queue = () => { if (!raf) raf = requestAnimationFrame(paint); };
    const onResize = () => { measure(); queue(); };
    measure(); paint();

    const detachWheel = attachWheelRow(node);

    // Mouse drag, with a short glide on release. Touch scrolls natively.
    let drag = null; let glide = null;
    const onDown = event => {
      if (event.pointerType !== 'mouse' || event.button !== 0) return;
      glide?.stop();
      drag = { id: event.pointerId, x: event.clientX, left: node.scrollLeft, lx: event.clientX, lt: performance.now(), v: 0, moved: false };
    };
    const onMove = event => {
      if (!drag || event.pointerId !== drag.id) return;
      const dx = event.clientX - drag.x;
      if (!drag.moved && Math.abs(dx) < 6) return;
      if (!drag.moved) { drag.moved = true; node.classList.add('is-dragging'); }
      const now = performance.now();
      drag.v = (drag.lx - event.clientX) / Math.max(1, now - drag.lt);
      drag.lx = event.clientX; drag.lt = now;
      node.scrollLeft = drag.left - dx;
    };
    const onUp = event => {
      if (!drag || event.pointerId !== drag.id) return;
      const d = drag; drag = null;
      if (!d.moved) return;
      node.classList.remove('is-dragging');
      dragged.current = true;
      setTimeout(() => { dragged.current = false; }, 80);
      const from = node.scrollLeft;
      const to = Math.max(0, Math.min(max, from + d.v * 260));
      if (!reduced && Math.abs(to - from) > 4) glide = animate(from, to, { duration: 0.6, ease: [0.16, 1, 0.3, 1], onUpdate: v => { node.scrollLeft = v; } });
    };
    const noNativeDrag = event => event.preventDefault();

    node.addEventListener('scroll', queue, { passive: true });
    node.addEventListener('pointerdown', onDown);
    node.addEventListener('dragstart', noNativeDrag);
    window.addEventListener('pointermove', onMove, { passive: true });
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
    window.addEventListener('resize', onResize);
    const head = reduced ? [] : [...sec.querySelectorAll('.mh-sec-title > *')];
    head.forEach(el => { el.style.opacity = '0'; });
    const stop = reduced ? null : inView(sec, () => { animate(head, { opacity: [0, 1], y: [16, 0] }, { duration: 0.6, ease: EASE, delay: stagger(0.06) }); }, { amount: 0.2 });
    return () => {
      stop?.(); glide?.stop(); cancelAnimationFrame(raf);
      node.removeEventListener('scroll', queue);
      detachWheel();
      node.removeEventListener('pointerdown', onDown);
      node.removeEventListener('dragstart', noNativeDrag);
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
      window.removeEventListener('resize', onResize);
    };
  }, [items, reduced, phone]);

  const page = dir => {
    const node = scrollRef.current;
    if (node) node.scrollBy({ left: dir * node.clientWidth * 0.7, behavior: reduced ? 'auto' : 'smooth' });
  };
  const guard = (event, run) => { if (dragged.current || long.fired.current) { long.fired.current = false; event.preventDefault(); return; } run(); };

  if (!items.length) return null;
  return <section ref={secRef} className={`mh-strip${reduced ? ' is-static' : ''}`}>
    <div className="mh-strip-head mh-wrap">
      <div className="mh-sec-title"><h2>{labels.recentlyFinished}</h2><span className="mh-caps">RECENTLY FINISHED</span></div>
      <div className="mh-strip-side">
        <div className="mh-strip-count"><Odo value={pad2(focus + 1)} /><span>/ {pad2(items.length)}</span></div>
        {phone ? null : <div className="mh-strip-btns">
          <button type="button" className="mh-round" aria-label={labels.previous} disabled={ends.start} onClick={() => page(-1)}><Ic name="left" /></button>
          <button type="button" className="mh-round" aria-label={labels.next} disabled={ends.end} onClick={() => page(1)}><Ic name="right" /></button>
        </div>}
      </div>
    </div>
    <div ref={scrollRef} className="mh-strip-scroll">
      <div className="mh-strip-track">
        {items.map((entry, i) => <article key={entry.key} className="mh-sframe">
          <div className="mh-sf-date"><span>{entry.endDate ? `${entry.endDate.slice(5, 7)}.${entry.endDate.slice(8, 10)}` : '—'}</span><small>{entry.endDate?.slice(0, 4)}</small></div>
          <div className="mh-sf-poster-wrap">
            <button type="button" className={`mh-poster mh-sf-poster${entry.image ? '' : ' is-blank'}`} data-index={i}
              aria-label={entry.title} draggable="false" onClick={event => guard(event, () => onOpen(entry))} {...long.handlers}>
              {entry.image ? <img src={entry.image} alt="" loading="lazy" draggable="false" onError={event => { event.currentTarget.remove(); }} /> : null}
              <span className="mh-poster-blank" aria-hidden="true">{entry.title}</span>
            </button>
            <button type="button" className="mh-more" aria-label={`${labels.moreActions}: ${entry.title}`} aria-haspopup="dialog"
              onClick={event => onQuick(entry, event.currentTarget.getBoundingClientRect())}><Ic name="more" /></button>
          </div>
          <div className="mh-sf-cap"><span className="mh-t">{entry.title}</span><span className="mh-m">{entry.typeLabel} <Score value={entry.score} /></span></div>
        </article>)}
        {href ? <a className="mh-sframe mh-sf-more" href={href} draggable="false" onClick={event => { if (dragged.current) event.preventDefault(); }}><span>{fmt(labels.seeAll, { count: total })}</span><Ic name="arrow" /></a> : null}
      </div>
    </div>
    <div className="mh-strip-prog mh-wrap"><div className="mh-bar"><i /></div></div>
  </section>;
}

/* ───────── 4. watchlist wall: tilted plane, posters lift toward the pointer ───────── */
function Wall({ items, total, kind, href, labels, reduced, phone, hover, onOpen, onQuick }) {
  const wallRef = useRef(null);
  const planeRef = useRef(null);
  const cols = phone ? 5 : 11;
  const rows = phone ? 9 : 7;
  const cells = useMemo(() => {
    const out = [];
    for (let k = 0; k < cols * rows && items.length; k += 1) out.push(items[k % items.length]);
    return out;
  }, [items, cols, rows]);
  const [play, setPlay] = useState(reduced);
  const long = useLongPress(target => {
    const entry = items[Number(target.dataset.index) % items.length];
    onQuick(entry, target.getBoundingClientRect());
  });

  useEffect(() => {
    const wall = wallRef.current;
    const plane = planeRef.current;
    if (!wall || !plane) return undefined;
    const cleanups = [];
    const cards = [...plane.querySelectorAll('.mh-wcard')];
    const head = [...wall.querySelectorAll('.mh-wall-head > *')];
    if (!reduced) {
      [...head, ...cards].forEach(node => { node.style.opacity = '0'; });
      const word = wall.querySelector('.mh-wall-head h2 .mh-mask > span');
      if (word) word.style.transform = 'translateY(105%)';
      cleanups.push(inView(wall, () => {
        setPlay(true);
        animate(head, { opacity: [0, 1], y: [24, 0] }, { duration: 0.7, ease: EASE, delay: stagger(0.08) });
        if (word) animate(word, { y: ['105%', '0%'] }, { duration: 0.9, ease: EASE, delay: 0.1 });
        cards.forEach((card, i) => animate(card, { opacity: [0, 1] }, { duration: 0.7, delay: ((i % cols) + Math.floor(i / cols)) * 0.022 }));
      }, { margin: '0px 0px 30% 0px' }));
    }
    if (reduced) return () => cleanups.forEach(fn => fn?.());
    const base = { rx: 32, rz: -12 };
    let tilt = { x: 0, y: 0 };
    let progress = 0.5;
    const apply = () => {
      plane.style.transform = `translate(-50%,-50%) rotateX(${base.rx + tilt.y * -6}deg) rotateZ(${base.rz}deg) rotateY(${tilt.x * 6}deg) translateY(${(0.5 - progress) * 22}%)`;
    };
    cleanups.push(scroll(p => { if (Math.abs(p - progress) < 0.002) return; progress = p; apply(); }, { target: wall, offset: ['start end', 'end start'] }));
    apply();
    if (!hover) return () => cleanups.forEach(fn => fn?.());
    // Which poster is under the pointer comes from the browser's own hit test
    // (exact through the 3D tilt and at any scroll position), and its
    // neighbours are found on the grid. Nothing is measured, so nothing goes
    // stale while the page scrolls: that staleness used to lift the wrong
    // posters during a scroll and drop them again when it settled.
    const n = cards.length;
    const cur = new Float32Array(n);
    const tgt = new Float32Array(n);
    const shown = new Float32Array(n).fill(-1);
    const shades = cards.map(card => card.lastElementChild);
    const tiltGoal = { x: 0, y: 0 };
    const tiltNow = { x: 0, y: 0 };
    let raf = 0; let mx = 0; let my = 0; let inside = false; let scrolling = 0; let pitch = 0; let cellW = 1; let cellH = 1;
    const reach = 1.9; // in poster widths
    // gx, gy: the pointer's place on the grid, in columns and rows (fractions included).
    const size = () => {
      if (pitch) return;
      const gap = parseFloat(getComputedStyle(plane).rowGap) || 0;
      cellW = (cards[0].offsetWidth || 1) + gap; cellH = (cards[0].offsetHeight || 1) + gap; pitch = cellH / cellW;
    };
    const aim = (gx, gy) => {
      for (let i = 0; i < n; i += 1) {
        const dx = (i % cols) + 0.5 - gx;
        const dy = (Math.floor(i / cols) + 0.5 - gy) * pitch;
        tgt[i] = Math.max(0, 1 - Math.hypot(dx, dy) / reach);
      }
    };
    const aimCard = (card, fx, fy) => { const index = Number(card.dataset.index); aim((index % cols) + fx, Math.floor(index / cols) + fy); };
    const rest = () => { tgt.fill(0); };
    const frame = () => {
      raf = 0;
      let moving = false;
      for (let i = 0; i < n; i += 1) {
        const next = cur[i] + (tgt[i] - cur[i]) * 0.16;
        cur[i] = Math.abs(tgt[i] - next) < 0.002 ? tgt[i] : next;
        if (cur[i] !== tgt[i]) moving = true;
        const q = Math.round(cur[i] * 200) / 200;
        const dim = inside ? 0.62 - q * 0.62 : 0.25;
        const key = q + dim * 10;
        if (shown[i] === key) continue;
        shown[i] = key;
        cards[i].style.transform = q ? `translateZ(${(q * 120).toFixed(1)}px) scale(${(1 + q * 0.08).toFixed(4)})` : '';
        shades[i].style.opacity = dim.toFixed(3);
      }
      const tx = tiltNow.x + (tiltGoal.x - tiltNow.x) * 0.07;
      const ty = tiltNow.y + (tiltGoal.y - tiltNow.y) * 0.07;
      if (Math.abs(tx - tiltGoal.x) + Math.abs(ty - tiltGoal.y) > 0.0015) moving = true;
      tiltNow.x = tx; tiltNow.y = ty; tilt = tiltNow; apply();
      if (moving) raf = requestAnimationFrame(frame);
    };
    const wake = () => { if (!raf) raf = requestAnimationFrame(frame); };
    const onMove = event => {
      if (event.pointerType && event.pointerType !== 'mouse') return;
      mx = event.clientX; my = event.clientY; inside = true;
      size();
      const card = event.target.closest?.('.mh-wcard');
      if (card && plane.contains(card)) {
        const local = event.target === card;
        aimCard(card, local ? event.offsetX / (cellW || 1) : 0.5, local ? event.offsetY / (cellH || 1) : 0.5);
      } else if (event.target === plane) aim(event.offsetX / cellW, event.offsetY / cellH); // the gap between two posters
      else rest();
      // The plane only leans after a real pointer move: a move the browser
      // makes up because the page scrolled under a still mouse does not count.
      if (performance.now() - scrolling > 160) {
        const r = wall.getBoundingClientRect();
        tiltGoal.x = (mx - r.left) / r.width - 0.5; tiltGoal.y = (my - r.top) / r.height - 0.5;
      }
      wake();
    };
    const onLeave = () => { inside = false; rest(); tiltGoal.x = 0; tiltGoal.y = 0; wake(); };
    let hit = 0;
    const onScroll = () => {
      scrolling = performance.now();
      if (!inside || hit) return;
      hit = requestAnimationFrame(() => {
        hit = 0;
        const under = document.elementFromPoint(mx, my);
        const card = under?.closest?.('.mh-wcard');
        size();
        if (card && plane.contains(card)) aimCard(card, 0.5, 0.5);
        else if (!under || !wall.contains(under)) { inside = false; rest(); }
        wake();
      });
    };
    const onResize = () => { pitch = 0; };
    wall.addEventListener('pointermove', onMove, { passive: true });
    wall.addEventListener('pointerleave', onLeave);
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onResize);
    return () => {
      cleanups.forEach(fn => fn?.());
      cancelAnimationFrame(raf); cancelAnimationFrame(hit);
      wall.removeEventListener('pointermove', onMove);
      wall.removeEventListener('pointerleave', onLeave);
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onResize);
    };
  }, [cells, reduced, hover, cols]);

  if (!items.length) return null;
  const title = kind === 'plan' ? labels.watchlist : labels.backlog;
  return <section ref={wallRef} className="mh-wall">
    <div className="mh-wall-view">
      <div ref={planeRef} className="mh-wall-plane" style={{ gridTemplateColumns: `repeat(${cols}, 1fr)` }}>
        {cells.map((entry, k) => <button key={`${entry.key}-${k}`} type="button" className="mh-wcard" data-index={k}
          tabIndex={k < items.length ? 0 : -1} aria-hidden={k < items.length ? undefined : 'true'} aria-label={entry.title}
          onClick={event => { if (long.fired.current) { long.fired.current = false; event.preventDefault(); return; } onOpen(entry); }} {...long.handlers}>
          {entry.image ? <img src={entry.imageSmall || entry.image} alt="" loading="lazy" decoding="async" draggable="false" onError={event => { event.currentTarget.remove(); }} /> : null}
          <span className="mh-wcard-shade" />
        </button>)}
      </div>
    </div>
    <div className="mh-wall-head">
      <span className="mh-caps mh-amber">{kind === 'plan' ? 'WATCHLIST' : 'BACKLOG'}</span>
      <h2><span className="mh-mask"><span>{title}</span></span></h2>
      <div className="mh-wall-n"><Odo value={total} play={play} fromZero={!reduced} delay={0.2} /><span>{labels.queued}</span></div>
      <p>{hover ? labels.wallHintHover : labels.wallHintTouch}</p>
      {href ? <a className="mh-btn mh-btn-ghost" href={href}>{labels.openList}<Ic name="arrow" /></a> : null}
    </div>
  </section>;
}

/* ───────── 5. the user's Home rows, as staggered poster shelves ───────── */
function ShelfCard({ entry, labels, onOpen, onQuick }) {
  const long = useLongPress(target => onQuick(entry, target.getBoundingClientRect()));
  return <article className="mh-card">
    <div className="mh-card-art">
      <button type="button" className={`mh-poster${entry.image ? '' : ' is-blank'}`} aria-label={entry.title}
        onClick={event => { if (long.fired.current) { long.fired.current = false; event.preventDefault(); return; } onOpen(entry); }} {...long.handlers}>
        {entry.image ? <img src={entry.image} alt="" loading="lazy" draggable="false" onError={event => { event.currentTarget.remove(); }} /> : null}
        <span className="mh-poster-blank" aria-hidden="true">{entry.title}</span>
      </button>
      {entry.status ? <span className={`mh-sdot mh-st-${STATUS_TONE[entry.status] || 'none'}`}>{statusLabel(labels, entry)}</span> : null}
      <button type="button" className="mh-more" aria-label={`${labels.moreActions}: ${entry.title}`} aria-haspopup="dialog"
        onClick={event => onQuick(entry, event.currentTarget.getBoundingClientRect())}><Ic name="more" /></button>
    </div>
    <div className="mh-cap">
      <div className="mh-t">{entry.title}</div>
      {entry.progressPct != null ? <div className="mh-bar"><i style={{ transform: `scaleX(${entry.progressPct})` }} /></div> : null}
      <div className="mh-m"><span>{entry.progressText || entry.typeLabel}</span><Score value={entry.score} /></div>
    </div>
  </article>;
}

function Shelf({ row, labels, reduced, phone, canLoad, onOpen, onQuick, onLoadRow }) {
  const ref = useRef(null);
  useEffect(() => {
    const node = ref.current;
    // Until the stage has its data the page is one screen tall and every shelf
    // would count as "near the viewport"; wait, so rows do not race the hero.
    if (!node || !canLoad) return undefined;
    return inView(node, () => {
      if (row.state === 'idle') onLoadRow(row);
    }, { margin: '0px 0px 400px 0px' });
  }, [row.state, row.id, onLoadRow, canLoad]);
  const [inSight, setInSight] = useState(reduced);
  useEffect(() => {
    const node = ref.current;
    if (!node || reduced || row.state !== 'ready') return undefined;
    const cards = [...node.querySelectorAll('.mh-card')];
    cards.forEach(card => { card.style.opacity = '0'; });
    return inView(node, () => {
      setInSight(true);
      animate(cards, { opacity: [0, 1], y: [24, 0] }, { duration: 0.6, ease: EASE, delay: stagger(0.04) });
    }, { amount: 0.15 });
  }, [row.state, reduced]);
  const limit = phone ? 6 : 12;
  const items = (row.items || []).slice(0, limit);
  return <section ref={ref} className="mh-shelf mh-wrap" aria-label={row.title}>
    <header className="mh-shelf-head">
      {row.group ? <span className="mh-caps mh-amber">{row.group}</span> : null}
      <h3>{row.title || NBSP}</h3>
      {row.detail ? <p>{row.detail}</p> : null}
      <div className="mh-shelf-n">{row.total != null ? <><Odo value={row.total} play={row.state === 'ready' && inSight} fromZero={!reduced} /><span className="mh-caps">TITLES</span></> : null}</div>
      {row.href ? <a className="mh-link" href={row.href}>{labels.all}<Ic name="arrow" /></a> : null}
    </header>
    <div className="mh-shelf-body">
      {row.state === 'error' ? <div className="mh-shelf-note">{labels.rowFailed} <button type="button" className="mh-link" onClick={() => onLoadRow(row, true)}>{labels.retry}</button></div>
        : row.state === 'ready' && !items.length ? <div className="mh-shelf-note">{labels.rowEmpty}</div>
          : row.state !== 'ready' ? <div className="mh-shelf-grid" aria-busy="true">{Array.from({ length: phone ? 3 : 6 }, (_, i) => <div key={i} className="mh-card mh-card-skeleton"><div className="mh-poster" /></div>)}</div>
            : <div className="mh-shelf-grid">{items.map(entry => <ShelfCard key={entry.key} entry={entry} labels={labels} onOpen={onOpen} onQuick={onQuick} />)}</div>}
    </div>
  </section>;
}

/* ───────── quick sheet (status / score / progress +1) ───────── */
export function QuickSheet({ quick, labels, phone, onClose, onAction, onOpen }) {
  const sheetRef = useRef(null);
  const scrimRef = useRef(null);
  const [item, setItem] = useState(quick.item);
  const [pos, setPos] = useState(null);
  const pressed = useRef(false);
  useLayoutEffect(() => {
    const sheet = sheetRef.current;
    if (!sheet) return;
    if (!phone && quick.rect) {
      const r = quick.rect;
      let left = r.right - 320; let top = r.bottom + 8;
      if (left < 12) left = 12;
      if (left + 320 > window.innerWidth - 12) left = window.innerWidth - 332;
      if (top + sheet.offsetHeight > window.innerHeight - 12) top = Math.max(12, r.top - sheet.offsetHeight - 8);
      setPos({ left, top });
      animate(sheet, { opacity: [0, 1], y: [-8, 0], scale: [0.97, 1] }, { duration: 0.22, ease: EASE });
    } else {
      if (scrimRef.current) animate(scrimRef.current, { opacity: [0, 1] }, { duration: 0.3 });
      animate(sheet, { y: ['100%', '0%'] }, { type: 'spring', visualDuration: 0.45, bounce: 0.08 });
    }
    sheet.querySelector('button')?.focus({ preventScroll: true });
  }, [quick, phone]);
  useEffect(() => {
    const onKey = event => { if (event.key === 'Escape') { event.preventDefault(); onClose(); } };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);
  const act = async (kind, value) => {
    const done = await onAction(item, kind, value);
    if (done?.item) setItem(done.item);
    if (kind !== 'score' && done) onClose();
  };
  return <div className="mh-layer">
    {/* Only a press that starts on the scrim closes it: the finger lifting after a long press must not. */}
    <div ref={scrimRef} className={`mh-scrim${phone ? '' : ' is-clear'}`}
      onPointerDown={() => { pressed.current = true; }}
      onClick={() => { if (pressed.current) onClose(); pressed.current = false; }} />
    <div ref={sheetRef} className={`mh-qsheet${phone ? '' : ' is-desk'}`} role="dialog" aria-modal="true" aria-label={labels.quickActions}
      style={pos ? { left: pos.left, top: pos.top } : undefined}>
      {phone ? <div className="mh-handle" aria-hidden="true" /> : null}
      <div className="mh-q-head">
        {item.image ? <img src={item.image} alt="" /> : <span className="mh-q-thumb" />}
        <div><div className="mh-t">{item.title}</div><div className="mh-caps">{EN_TYPE[item.mediaType] || ''} · {statusLabel(labels, item) || '—'}</div></div>
      </div>
      <div className="mh-q-grid">
        {QUICK_STATUSES.map(status => <button key={status} type="button" className={item.status === status ? 'is-on' : ''}
          aria-pressed={item.status === status} onClick={() => act('status', status)}>
          <Ic name={status} />{statusLabel(labels, item, status)}
        </button>)}
      </div>
      <div className="mh-caps mh-q-label">{labels.score}</div>
      <div className="mh-q-rate" role="group" aria-label={labels.score}>
        {Array.from({ length: 10 }, (_, k) => k + 1).map(n => <button key={n} type="button" className={Math.round(item.score ?? -1) === n ? 'is-on' : ''}
          aria-pressed={Math.round(item.score ?? -1) === n} onClick={() => act('score', Math.round(item.score ?? -1) === n ? null : n)}>{n}</button>)}
      </div>
      <div className="mh-q-row">
        {item.canIncrease ? <button type="button" className="mh-btn mh-btn-ghost" onClick={() => act('increase')}><Ic name="plus" />{labels.progressPlusOne}</button> : null}
        <button type="button" className="mh-btn mh-btn-primary" onClick={() => { onClose(); onOpen(item); }}>{labels.details}<Ic name="arrow" /></button>
      </div>
    </div>
  </div>;
}

export function Toasts({ toasts }) {
  return <div className="mh-toasts" aria-live="polite">
    {toasts.map(toast => <Toast key={toast.id} toast={toast} />)}
  </div>;
}

function Toast({ toast }) {
  const ref = useRef(null);
  useLayoutEffect(() => {
    if (ref.current) animate(ref.current, { opacity: [0, 1], y: [16, 0], scale: [0.96, 1] }, { duration: 0.35, ease: EASE });
  }, []);
  useEffect(() => {
    if (!toast.leaving || !ref.current) return;
    animate(ref.current, { opacity: 0, y: 8 }, { duration: 0.25 });
  }, [toast.leaving]);
  return <div ref={ref} className={`mh-toast${toast.error ? ' is-error' : ''}`} role="status">
    <Ic name={toast.error ? 'more' : 'check'} /><span>{toast.message}</span>
  </div>;
}

// The wordmark is set to the exact width of its row: measured once at a known
// size, then scaled (and re-fitted when the row or the font changes).
function FootMark() {
  const ref = useRef(null);
  useLayoutEffect(() => {
    const foot = ref.current;
    const word = foot?.firstElementChild;
    if (!foot || !word) return undefined;
    const fit = () => {
      word.style.fontSize = '200px';
      const natural = word.scrollWidth;
      const room = foot.clientWidth - parseFloat(getComputedStyle(foot).paddingLeft) - parseFloat(getComputedStyle(foot).paddingRight);
      if (natural > 0 && room > 0) word.style.fontSize = `${(200 * room / natural).toFixed(2)}px`;
    };
    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(foot);
    document.fonts?.ready?.then(fit);
    return () => observer.disconnect();
  }, []);
  return <footer ref={ref} className="mh-foot" aria-hidden="true"><span>MEDIARY</span></footer>;
}

export function MediaryHome({ model, labels, reduced = false, phone = false, hover = true, onOpen, onAction, onLoadRow }) {
  const rootRef = useRef(null);
  const [quick, setQuick] = useState(null);
  const [toasts, setToasts] = useState([]);
  const [flush, setFlush] = useState(true);

  // Full bleed: span the whole viewport whatever container the island sits in,
  // and slide under the floating top bar when nothing is above the island.
  useLayoutEffect(() => {
    const root = rootRef.current;
    const host = root?.parentElement;
    if (!root || !host) return undefined;
    const place = () => {
      const width = document.documentElement.clientWidth;
      root.style.width = `${width}px`;
      root.style.marginLeft = '0px';
      const left = root.getBoundingClientRect().left;
      root.style.marginLeft = `${-left}px`;
      const before = [];
      for (let node = host.previousElementSibling; node; node = node.previousElementSibling) before.push(node);
      setFlush(!before.some(node => node.tagName !== 'SCRIPT' && node.tagName !== 'STYLE' && node.offsetHeight > 0));
    };
    place();
    window.addEventListener('resize', place);
    return () => window.removeEventListener('resize', place);
  }, []);

  const toast = useCallback((message, error = false) => {
    const id = Math.random().toString(36).slice(2);
    setToasts(list => [...list, { id, message, error }]);
    setTimeout(() => setToasts(list => list.map(t => (t.id === id ? { ...t, leaving: true } : t))), 2600);
    setTimeout(() => setToasts(list => list.filter(t => t.id !== id)), 2900);
  }, []);

  const runAction = useCallback(async (item, kind, value) => {
    try {
      const result = await onAction(item, kind, value);
      if (result?.message) toast(result.message);
      return result || {};
    } catch (error) {
      toast(error?.message || labels.failed, true);
      return null;
    }
  }, [onAction, toast, labels.failed]);

  const openQuick = useCallback((item, rect) => setQuick({ item, rect }), []);
  const closeQuick = useCallback(() => setQuick(null), []);

  const s = model;
  return <div ref={rootRef} className={`mh-root${flush ? ' is-flush' : ''}${phone ? ' is-phone' : ''}`} data-reduced={reduced ? '1' : '0'}>
    {s.arc.length ? <Stage items={s.arc} labels={labels} reduced={reduced} phone={phone} active={!quick}
      onOpen={onOpen} onQuick={openQuick} onAction={runAction} />
      : s.ready ? <section className="mh-stage mh-stage-empty"><div className="mh-wrap"><p className="mh-caps mh-amber">MEDIARY</p><h1 className="mh-hero-title">{labels.empty}</h1>
        {s.links?.library ? <a className="mh-btn mh-btn-primary" href={s.links.library}>{labels.openLibrary}<Ic name="arrow" /></a> : null}</div></section>
        : <section className="mh-stage mh-stage-loading" aria-busy="true" aria-label={labels.region}>
          {/* Where the arc will unfold: a stacked poster silhouette while the lists load. */}
          <div className="mh-arc" aria-hidden="true"><span className="mh-skel" /><span className="mh-skel mh-skel-back" /></div>
        </section>}
    <Band band={s.band} labels={labels} reduced={reduced} />
    <Strip items={s.done} total={s.doneTotal} href={s.links?.history} labels={labels} reduced={reduced} phone={phone} onOpen={onOpen} onQuick={openQuick} />
    <Wall items={s.wall} total={s.wallTotal} kind={s.wallKind} href={s.links?.wall} labels={labels} reduced={reduced} phone={phone} hover={hover} onOpen={onOpen} onQuick={openQuick} />
    {s.rows.length ? <div className="mh-shelves">
      <div className="mh-wrap mh-shelves-head">
        <div className="mh-sec-title"><h2>{labels.shelves}</h2><span className="mh-caps">YOUR SHELVES</span></div>
        <p>{labels.shelvesHint} {s.links?.settings ? <a className="mh-link" href={s.links.settings}>{labels.editShelves}<Ic name="arrow" /></a> : null}</p>
      </div>
      {s.rows.map(row => <Shelf key={row.id} row={row} labels={labels} reduced={reduced} phone={phone} canLoad={s.ready} onOpen={onOpen} onQuick={openQuick} onLoadRow={onLoadRow} />)}
    </div> : null}
    <FootMark />
    {quick ? <QuickSheet quick={quick} labels={labels} phone={phone} onClose={closeQuick} onAction={runAction} onOpen={onOpen} /> : null}
    <Toasts toasts={toasts} />
  </div>;
}
