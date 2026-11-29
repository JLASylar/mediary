import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { animate } from 'motion';
import { mountRoot } from '../settings/root';
import { Icon } from './Icon';
import { NavSheet, TabBar, TopNav } from './TopNav';
import { SearchOverlay } from './SearchOverlay';
import { QuickLogSheet } from './QuickLog.web.jsx';
import { useQuickLog } from './useQuickLog.web.js';
import { requestBarcode } from './barcodeEntry.web';
import { createWebRequest } from './webRequest.web';
import { rootStyle } from './rootStyle.web';

// Browser adapter for the Mediary shell: theme tokens, hx-boost links, the
// condense-on-scroll state, ⌘K / Ctrl+K / `/` shortcuts, the suggestion
// requests and Motion entrances (skipped under prefers-reduced-motion).

const canvas = document.createElement('canvas');
canvas.width = canvas.height = 1;
const context = canvas.getContext('2d');

function rgba(value, fallback) {
  if (!context) return [0, 0, 0, 1];
  context.clearRect(0, 0, 1, 1);
  context.fillStyle = fallback;
  context.fillStyle = (value || '').trim() || fallback;
  context.fillRect(0, 0, 1, 1);
  const [red, green, blue, alpha] = context.getImageData(0, 0, 1, 1).data;
  return [red, green, blue, alpha / 255];
}

const css = ([red, green, blue], alpha) => `rgba(${red}, ${green}, ${blue}, ${alpha})`;

function readPalette() {
  const style = rootStyle();
  const token = (name, fallback) => style.getPropertyValue(name).trim() || fallback;
  const color = (name, fallback) => css(rgba(token(name, fallback), fallback), 1);
  const page = rgba(token('--color-page-bg', '#0e0f13'), '#0e0f13');
  // Glass paints a transparent page token over a fixed gradient; fall back to the sidebar tone.
  const base = page[3] < 0.5 ? rgba(token('--color-sidebar', '#0e0f13'), '#0e0f13') : page;
  const text = rgba(token('--color-text', '#f5f1e8'), '#f5f1e8');
  const accent = color('--color-accent', '#f2b33d');
  const radius = Number.parseFloat(token('--theme-radius', '10')) || 10;
  return {
    base,
    page: css(base, 1),
    surface: color('--color-surface', '#17181d'),
    surfaceStrong: color('--color-surface-strong', '#22232a'),
    border: css(text, 0.11),
    hover: css(text, 0.07),
    text: css(text, 1),
    textMuted: color('--color-text-muted', '#a39d90'),
    accent,
    accentContrast: color('--color-accent-contrast', '#14110a'),
    focusStyle: { outlineStyle: 'solid', outlineWidth: 2, outlineColor: accent, outlineOffset: 2 },
    radius,
  };
}

function usePalette() {
  const [palette, setPalette] = useState(readPalette);
  useEffect(() => {
    const update = () => setPalette(readPalette());
    const observer = new MutationObserver(update);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'style'] });
    const scheme = window.matchMedia('(prefers-color-scheme: dark)');
    scheme.addEventListener('change', update);
    return () => {
      observer.disconnect();
      scheme.removeEventListener('change', update);
    };
  }, []);
  return palette;
}

function useMedia(query) {
  const [matches, setMatches] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const media = window.matchMedia(query);
    const update = () => setMatches(media.matches);
    update();
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, [query]);
  return matches;
}

// The bar condenses once the page has moved; hysteresis stops it flickering at the threshold.
function useCondensed() {
  const [condensed, setCondensed] = useState(() => window.scrollY > 24);
  useEffect(() => {
    let frame = 0;
    const onScroll = () => {
      if (frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        setCondensed(value => (value ? window.scrollY > 8 : window.scrollY > 24));
      });
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }, []);
  return condensed;
}

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// Motion entrance for a panel that just mounted. Native has no equivalent hook;
// shared components only expose the ref.
function useEntrance(kind) {
  return useCallback(node => {
    if (!node || reducedMotion()) return;
    const from = kind === 'sheet' ? { y: [48, 0], opacity: [0, 1] }
      : kind === 'search' ? { y: [-14, 0], scale: [0.985, 1], opacity: [0, 1] }
        : { y: [-6, 0], opacity: [0, 1] };
    animate(node, from, { type: 'spring', stiffness: 520, damping: 40, mass: 0.9 });
  }, [kind]);
}

function submitForm(action, fields) {
  const form = document.createElement('form');
  form.method = 'post';
  form.action = action;
  for (const [name, value] of Object.entries(fields)) {
    const input = document.createElement('input');
    input.type = 'hidden';
    input.name = name;
    input.value = value;
    form.appendChild(input);
  }
  document.body.appendChild(form);
  form.submit();
}

function HtmxBridge({ host }) {
  useEffect(() => {
    host.setAttribute('hx-boost', 'true');
    const process = () => window.htmx?.process?.(host);
    process();
    const observer = new MutationObserver(process);
    observer.observe(host, { childList: true, subtree: true });
    return () => observer.disconnect();
  }, [host]);
  return null;
}

const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || '');

function useSearch(search) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState(search.query || '');
  const [type, setType] = useState(search.selectedType);
  const [state, setState] = useState({ status: 'idle', results: [] });
  const [active, setActive] = useState(-1);
  const [error, setError] = useState(null);
  const request = useMemo(() => createWebRequest(), []);
  const boxId = useMemo(() => window.crypto?.randomUUID?.() || `box-${Date.now().toString(36)}`, []);

  useEffect(() => {
    if (!open) return undefined;
    const trimmed = query.trim();
    setActive(-1);
    if (trimmed.length < 2) {
      setState({ status: 'idle', results: [] });
      return undefined;
    }
    const controller = new AbortController();
    setState(current => ({ ...current, status: 'loading' }));
    const timer = setTimeout(async () => {
      try {
        const path = new URL(search.suggestionsUrl, window.location.origin).pathname;
        const data = await request(path, {
          query: { q: trimmed, media_type: type.value, format: 'json', sid: boxId },
          signal: controller.signal,
        });
        const results = (Array.isArray(data?.suggestions) ? data.suggestions : []).map((item, index) => ({
          id: `${index}-${item.url}`,
          title: item.title,
          subtitle: item.subtitle,
          url: item.url,
          image: item.image ? new URL(item.image, window.location.origin).toString() : null,
        }));
        setState({ status: 'done', results });
      } catch (failure) {
        if (failure?.name !== 'AbortError') setState({ status: 'error', results: [] });
      }
    }, 180);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [open, query, type, request, search.suggestionsUrl, boxId]);

  const submit = useCallback((value = query) => {
    const trimmed = value.trim();
    if (!trimmed) return;
    const url = new URL(search.action, window.location.origin);
    url.searchParams.set('q', trimmed);
    url.searchParams.set('media_type', type.value);
    window.location.assign(url.toString());
  }, [query, type, search.action]);

  const selectType = useCallback(next => {
    setType(next);
    if (!search.typeUrl) return;
    const csrf = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || '';
    fetch(new URL(search.typeUrl, window.location.origin), {
      method: 'PUT',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
      body: JSON.stringify({ media_type: next.value }),
    }).catch(() => {});
  }, [search.typeUrl]);

  const barcode = useCallback(async () => {
    setError(null);
    try {
      const result = await requestBarcode({ labels: search.labels });
      if (result?.status === 'decoded' && result.isbn) {
        setQuery(result.isbn);
        submit(result.isbn);
      } else if (result && result.status !== 'cancelled') {
        setError(search.labels.barcodeUnreadable);
      }
    } catch (failure) {
      setError(`${search.labels.barcodeFailed}${failure?.message || search.labels.tryAgain}`);
    }
  }, [search.labels, submit]);

  return { open, setOpen, query, setQuery, type, selectType, state, active, setActive, submit, barcode, error };
}

function TopNavView({ host, props }) {
  const palette = usePalette();
  const compact = useMedia('(max-width: 767.98px)');
  const condensed = useCondensed();
  const [menu, setMenu] = useState(null);
  const search = useSearch(props.search);
  const [toast, setToast] = useState(null);
  const quick = useQuickLog({ labels: props.quickLog || {}, suggestionsUrl: props.search.suggestionsUrl, onToast: setToast });
  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(() => setToast(null), 2600);
    return () => clearTimeout(timer);
  }, [toast]);
  const inputRef = useRef(null);
  const restoreFocus = useRef(null);
  const menuEntrance = useEntrance('menu');
  const sheetEntrance = useEntrance('sheet');
  const searchEntrance = useEntrance('search');

  const barPalette = useMemo(() => ({
    ...palette,
    bar: css(palette.base, compact || condensed ? 0.92 : 0.62),
  }), [palette, compact, condensed]);

  const linkProps = useCallback(href => ({ href }), []);
  const renderIcon = useCallback((spec, options) => <Icon spec={spec} {...options} />, []);
  const toggleMenu = useCallback(key => setMenu(current => (current === key ? null : key)), []);
  const closeMenu = useCallback(() => setMenu(null), []);

  const openSearch = useCallback(() => {
    restoreFocus.current = document.activeElement;
    setMenu(null);
    quick.close();
    search.setOpen(true);
  }, [search, quick]);
  const openQuickLog = useCallback(() => {
    restoreFocus.current = document.activeElement;
    setMenu(null);
    search.setOpen(false);
    quick.openSheet();
  }, [search, quick]);
  const closeQuickLog = useCallback(() => {
    quick.close();
    restoreFocus.current?.focus?.();
  }, [quick]);
  const closeSearch = useCallback(() => {
    search.setOpen(false);
    restoreFocus.current?.focus?.();
  }, [search]);

  // ⌘K / Ctrl+K anywhere; `/` when not typing. Escape closes whatever is open.
  useEffect(() => {
    const onKey = event => {
      const target = event.target;
      const typing = target && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));
      if ((event.metaKey || event.ctrlKey) && !event.altKey && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        event.stopPropagation();
        if (search.open) closeSearch(); else openSearch();
      } else if (event.key === '/' && !typing && !search.open && !event.metaKey && !event.ctrlKey) {
        event.preventDefault();
        event.stopPropagation();
        openSearch();
      } else if (event.key === 'Escape') {
        if (search.open) closeSearch();
        else if (menu) setMenu(null);
      }
    };
    // Capture: the legacy `/` shortcut (searchShortcut.js) must not see the key first.
    document.addEventListener('keydown', onKey, true);
    return () => document.removeEventListener('keydown', onKey, true);
  }, [search.open, menu, openSearch, closeSearch]);

  // Close desktop popovers on an outside click.
  useEffect(() => {
    if (!menu || compact) return undefined;
    const onPointer = event => { if (!host.contains(event.target)) setMenu(null); };
    document.addEventListener('pointerdown', onPointer);
    return () => document.removeEventListener('pointerdown', onPointer);
  }, [menu, compact, host]);

  // Scroll lock while a sheet or the overlay is up.
  useEffect(() => {
    const locked = search.open || quick.open || (compact && menu);
    document.documentElement.dataset.topnavLocked = locked ? '1' : '0';
    return () => { document.documentElement.dataset.topnavLocked = '0'; };
  }, [search.open, quick.open, compact, menu]);

  useEffect(() => { setMenu(null); }, [compact]);

  const onLogout = useCallback(() => {
    submitForm(props.account.logoutAction, { csrfmiddlewaretoken: props.csrfToken });
  }, [props]);
  const onToggleTheme = useCallback(() => {
    if (typeof window.floppyToggleTheme === 'function') window.floppyToggleTheme();
    setMenu(null);
  }, []);
  const onNavigate = useCallback(() => setMenu(null), []);

  const results = search.state.results;
  const onKeyPress = useCallback(event => {
    const key = event.nativeEvent?.key || event.key;
    if (key === 'ArrowDown' || key === 'ArrowUp') {
      event.preventDefault();
      if (!results.length) return;
      // -1 is the text field itself: Enter there runs the search, as in the header search.
      search.setActive(index => (key === 'ArrowDown'
        ? Math.min(index + 1, results.length - 1)
        : Math.max(index - 1, -1)));
    }
  }, [results, search]);

  const onSubmit = useCallback(kind => {
    const picked = kind === 'enter' ? results[search.active] : null;
    if (picked?.url) window.location.assign(new URL(picked.url, window.location.origin).toString());
    else search.submit();
  }, [results, search]);

  const labels = useMemo(() => ({
    ...props.search.labels,
    close: props.labels.close,
    mediaTypes: props.labels.mediaTypes,
    placeholder: props.labels.searchHint,
    hint: props.labels.searchHint,
    esc: 'Esc',
  }), [props]);

  return <React.Fragment>
    <HtmxBridge host={host} />
    <TopNav model={props} compact={compact} condensed={condensed} openMenu={compact ? null : menu}
      shortcut={isMac ? '⌘K' : 'Ctrl K'} palette={barPalette} renderIcon={renderIcon} linkProps={linkProps}
      onToggleMenu={toggleMenu} onNavigate={onNavigate} onOpenSearch={openSearch}
      onLogout={onLogout} onToggleTheme={onToggleTheme} panelRef={menuEntrance}
      onQuickLog={props.quickLog ? openQuickLog : undefined} />
    {compact ? <TabBar model={props} openMenu={menu} palette={barPalette} renderIcon={renderIcon}
      linkProps={linkProps} onToggleMenu={toggleMenu} onOpenSearch={openSearch}
      onQuickLog={props.quickLog ? openQuickLog : undefined} /> : null}
    {compact && menu ? <div data-topnav-layer="sheet">
      <NavSheet model={props} kind={menu} palette={palette} renderIcon={renderIcon} linkProps={linkProps}
        onClose={closeMenu} onNavigate={onNavigate} onLogout={onLogout} onToggleTheme={onToggleTheme}
        panelRef={sheetEntrance} />
    </div> : null}
    {search.open ? <div data-topnav-layer="search">
      <SearchOverlay query={search.query} mediaTypes={props.search.mediaTypes} selectedType={search.type}
        barcodeTypes={props.search.barcodeTypes} results={results} status={search.state.status}
        activeIndex={search.active} compact={compact} labels={labels} palette={palette}
        renderIcon={renderIcon} icons={{ search: props.icons.search, close: props.icons.close, camera: props.icons.camera }}
        inputRef={inputRef} panelRef={searchEntrance} error={search.error}
        onChangeQuery={search.setQuery} onSelectType={search.selectType}
        onSelect={result => window.location.assign(new URL(result.url, window.location.origin).toString())}
        onHover={search.setActive} onSubmit={onSubmit} onBarcode={search.barcode}
        onClose={closeSearch} onKeyPress={onKeyPress} />
    </div> : null}
    {quick.open ? <div data-topnav-layer="quicklog">
      <QuickLogSheet phone={compact} reduced={reducedMotion()} labels={props.quickLog} search={quick.search} pick={quick.pick}
        draft={quick.draft} saving={quick.saving} error={quick.error} canGoBack={quick.canGoBack} inputRef={quick.inputRef}
        onQuery={quick.setQuery} onType={quick.setType} onPick={hit => quick.choose(hit)} onDraft={quick.setDraft}
        onBack={quick.back} onSave={quick.save} onClose={closeQuickLog} onOpenDetail={quick.openDetail} />
    </div> : null}
    {toast ? <div className="ql-toast" role="status" aria-live="polite" data-ql-toast>{toast}</div> : null}
  </React.Fragment>;
}

export function mountTopNav(host, props) {
  return mountRoot(host, <TopNavView host={host} props={props} />);
}
