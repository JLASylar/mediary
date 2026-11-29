import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { family, isEpisodic, loadState, saveQuickLog, searchLibrary, searchProvider } from './quickLog.web.js';

// State for the 「记一笔」 sheet, owned by the shell adapter (mountTopNav). Opened
// by the top bar / tab bar button, or by any page through the
// `mediary:quicklog` window event (the detail page's sticky action bar).

const UNIT = { tv: 'episodes', season: 'episodes', anime: 'episodes', manga: 'chapters', book: 'pages', comic: 'issues' };
const emptySearch = { status: 'idle', library: [], provider: [] };

export function useQuickLog({ labels, suggestionsUrl, onToast }) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [type, setType] = useState('all');
  const [results, setResults] = useState(emptySearch);
  const [pick, setPick] = useState(null);
  const [draft, setDraft] = useState({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [fromPage, setFromPage] = useState(false);
  const inputRef = useRef(null);
  const stateRequest = useRef(null);

  const types = useMemo(() => [{ value: 'all', label: labels.allTypes },
    ...Object.entries(labels.types || {}).map(([value, label]) => ({ value, label }))], [labels]);

  // Debounced search: library suggestions always, the provider only for a concrete type.
  useEffect(() => {
    if (!open || pick) return undefined;
    const trimmed = query.trim();
    if (trimmed.length < 2) { setResults(emptySearch); return undefined; }
    const controller = new AbortController();
    setResults(current => ({ ...current, status: 'loading' }));
    const timer = setTimeout(async () => {
      const [library, provider] = await Promise.all([
        searchLibrary(suggestionsUrl, trimmed, type, controller.signal).catch(() => []),
        type === 'all' ? Promise.resolve([]) : searchProvider(type, trimmed, controller.signal).catch(() => []),
      ]);
      if (controller.signal.aborted) return;
      const owned = new Set(library.map(hit => hit.key.replace(/^lib-/, '')));
      setResults({ status: 'done', library, provider: provider.filter(hit => !owned.has(hit.key.replace(/^prov-/, ''))) });
    }, 220);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [open, pick, query, type, suggestionsUrl]);

  const choose = useCallback(async (hit, preset = null) => {
    const mediaType = hit.identity.mediaType;
    const base = {
      key: hit.key, identity: hit.identity, title: hit.title, image: hit.image, href: hit.href || '',
      family: family(mediaType), typeLabel: labels.types?.[mediaType] || labels.typeNames?.[mediaType] || mediaType,
      episodic: isEpisodic(mediaType), progressUnit: labels.units?.[UNIT[mediaType]] || '',
    };
    setError('');
    if (preset) {
      setPick({ ...base, loading: false, tracked: preset.tracked, status: preset.status });
      setDraft({ status: preset.status, score: preset.score ?? null, progress: preset.progress ?? null });
      return;
    }
    setPick({ ...base, loading: true, tracked: hit.inLibrary, status: null });
    setDraft({ status: null, score: null, progress: null });
    stateRequest.current?.abort();
    const controller = new AbortController();
    stateRequest.current = controller;
    try {
      const state = await loadState(hit.identity, controller.signal);
      if (controller.signal.aborted) return;
      setPick(current => (current?.key === hit.key ? { ...current, loading: false, tracked: state.tracked, status: state.status } : current));
      setDraft({ status: state.tracked ? state.status : 'Planning', score: state.score, progress: state.progress });
    } catch (failure) {
      if (failure?.name === 'AbortError') return;
      setPick(current => (current?.key === hit.key ? { ...current, loading: false, tracked: false } : current));
      setDraft({ status: 'Planning', score: null, progress: null });
    }
  }, [labels]);

  const openSheet = useCallback((item = null) => {
    setOpen(true);
    setSaving(false);
    setError('');
    setFromPage(Boolean(item));
    if (item) {
      choose({ key: `page-${item.identity.mediaType}-${item.identity.mediaId}`, identity: item.identity, title: item.title,
        image: item.image || null, href: item.href || '', inLibrary: Boolean(item.tracked) }, item.state || null);
    } else {
      setPick(null);
      setQuery('');
      setResults(emptySearch);
      requestAnimationFrame(() => inputRef.current?.focus({ preventScroll: true }));
    }
  }, [choose]);

  const close = useCallback(() => { stateRequest.current?.abort(); setOpen(false); setPick(null); }, []);

  useEffect(() => {
    const onEvent = event => openSheet(event.detail?.item || null);
    window.addEventListener('mediary:quicklog', onEvent);
    return () => window.removeEventListener('mediary:quicklog', onEvent);
  }, [openSheet]);

  const back = useCallback(() => {
    setPick(null);
    setError('');
    requestAnimationFrame(() => inputRef.current?.focus({ preventScroll: true }));
  }, []);

  const save = useCallback(async () => {
    if (!pick) return;
    setSaving(true);
    setError('');
    try {
      await saveQuickLog(pick.identity, draft, pick.tracked);
      onToast?.(labels.saved.replace('%(title)s', pick.title));
      window.dispatchEvent(new CustomEvent('mediary:quicklog-saved', { detail: { identity: pick.identity } }));
      close();
    } catch (failure) {
      setError(failure?.message === 'manual' ? labels.manualNotSupported : labels.saveFailed);
    } finally {
      setSaving(false);
    }
  }, [pick, draft, labels, onToast, close]);

  const openDetail = useCallback(() => {
    if (pick?.href) window.location.assign(new URL(pick.href, window.location.origin).toString());
  }, [pick]);

  return {
    open, inputRef, pick, draft, saving, error, canGoBack: !fromPage,
    search: { query, type, types, ...results },
    setQuery, setType, choose, setDraft: patch => setDraft(current => ({ ...current, ...patch })),
    openSheet, close, back, save, openDetail,
  };
}
