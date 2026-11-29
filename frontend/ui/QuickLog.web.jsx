import React, { useEffect, useLayoutEffect, useRef } from 'react';
import { animate } from 'motion';

// 「记一笔」 quick log sheet (Mediary P5): search → pick a title → status, 1–10
// score and progress in one sheet → save. Layout follows the Shelves prototype's
// quick-log sheet (design/redesign/shelves), recoloured for the Mediary theme.
// Web-only presentation: a bottom sheet / centred dialog with Motion springs.
// The native counterpart is QuickLog.native.jsx (same fields, RN primitives).

const STATUSES = ['In progress', 'Planning', 'Completed', 'Paused', 'Dropped'];

// Lucide (ISC) geometry, inlined so the sheet needs no icon font.
const ICONS = {
  search: [['circle', { cx: 11, cy: 11, r: 8 }], ['path', { d: 'm21 21-4.3-4.3' }]],
  close: [['path', { d: 'M18 6 6 18' }], ['path', { d: 'm6 6 12 12' }]],
  back: [['path', { d: 'm15 18-6-6 6-6' }]],
  plus: [['path', { d: 'M5 12h14' }], ['path', { d: 'M12 5v14' }]],
  minus: [['path', { d: 'M5 12h14' }]],
  check: [['path', { d: 'M20 6 9 17l-5-5' }]],
  expand: [['path', { d: 'M15 3h6v6' }], ['path', { d: 'M9 21H3v-6' }], ['path', { d: 'M21 3l-7 7' }], ['path', { d: 'M3 21l7-7' }]],
  'In progress': [['circle', { cx: 12, cy: 12, r: 10 }], ['path', { d: 'M9 9.003a1 1 0 0 1 1.517-.859l4.997 2.997a1 1 0 0 1 0 1.718l-4.997 2.997A1 1 0 0 1 9 14.996z' }]],
  Planning: [['path', { d: 'm19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z' }]],
  Completed: [['circle', { cx: 12, cy: 12, r: 10 }], ['path', { d: 'm9 12 2 2 4-4' }]],
  Paused: [['circle', { cx: 12, cy: 12, r: 10 }], ['line', { x1: 10, x2: 10, y1: 15, y2: 9 }], ['line', { x1: 14, x2: 14, y1: 15, y2: 9 }]],
  Dropped: [['circle', { cx: 12, cy: 12, r: 10 }], ['path', { d: 'm15 9-6 6' }], ['path', { d: 'm9 9 6 6' }]],
};

export function QlIcon({ name, className = '' }) {
  return <svg className={`ql-ic ${className}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
    {(ICONS[name] || []).map(([Tag, attrs], index) => <Tag key={index} {...attrs} />)}
  </svg>;
}

const statusLabel = (labels, family, status) => labels.status?.[status]?.[family] || status;

function ResultRow({ hit, labels, onPick, active }) {
  return <li>
    <button type="button" className={`ql-hit${active ? ' is-active' : ''}`} onClick={() => onPick(hit)} data-ql-hit={hit.inLibrary ? 'library' : 'provider'}>
      <span className="ql-hit-art">{hit.image ? <img src={hit.image} alt="" loading="lazy" onError={event => event.currentTarget.remove()} /> : null}</span>
      <span className="ql-hit-text">
        <span className="ql-hit-title">{hit.title}</span>
        <span className="ql-hit-sub">{hit.subtitle || (hit.inLibrary ? labels.inLibrary : labels.notInLibrary)}</span>
      </span>
      <span className="ql-hit-go" aria-hidden="true"><QlIcon name={hit.inLibrary ? 'check' : 'plus'} /></span>
    </button>
  </li>;
}

function SearchStage({ state, labels, inputRef, onQuery, onType, onPick }) {
  const { query, type, types, library, provider, status } = state;
  const empty = query.trim().length >= 2 && status === 'done' && !library.length && !provider.length;
  return <div className="ql-stage" data-ql-stage="search">
    <label className="ql-search">
      <QlIcon name="search" />
      <span className="sr-only">{labels.searchLabel}</span>
      <input ref={inputRef} type="search" value={query} placeholder={labels.placeholder} autoComplete="off" enterKeyHint="search"
        onChange={event => onQuery(event.target.value)} aria-describedby="ql-search-hint" />
    </label>
    <div className="ql-types" role="radiogroup" aria-label={labels.typeLabel}>
      {types.map(option => <button key={option.value} type="button" role="radio" aria-checked={type === option.value}
        className={type === option.value ? 'is-on' : ''} onClick={() => onType(option.value)}>{option.label}</button>)}
    </div>
    <p id="ql-search-hint" className="ql-hint">{query.trim().length < 2 ? labels.hint : status === 'loading' ? labels.searching : empty ? labels.noResults : ''}</p>
    {library.length ? <section className="ql-group" aria-label={labels.inLibrary}>
      <h3 className="ql-caps">{labels.inLibrary}</h3>
      <ul>{library.map(hit => <ResultRow key={hit.key} hit={hit} labels={labels} onPick={onPick} />)}</ul>
    </section> : null}
    {provider.length ? <section className="ql-group" aria-label={labels.addNew}>
      <h3 className="ql-caps">{labels.addNew}</h3>
      <ul>{provider.map(hit => <ResultRow key={hit.key} hit={hit} labels={labels} onPick={onPick} />)}</ul>
    </section> : null}
    {type === 'all' && query.trim().length >= 2 && status === 'done' ? <p className="ql-hint">{labels.pickTypeForNew}</p> : null}
  </div>;
}

function EditStage({ pick, draft, labels, onDraft, onBack, onSave, onOpenDetail, saving, canGoBack }) {
  const fam = pick.family;
  const score = draft.score == null ? null : Math.round(draft.score);
  const progress = draft.progress == null ? 0 : Number(draft.progress);
  return <div className="ql-stage" data-ql-stage="edit">
    <div className="ql-pick">
      {canGoBack ? <button type="button" className="ql-icon-btn ql-back" onClick={onBack} aria-label={labels.back}><QlIcon name="back" /></button> : null}
      <span className="ql-pick-art">{pick.image ? <img src={pick.image} alt="" /> : null}</span>
      <div className="ql-pick-text">
        <span className="ql-caps ql-amber">{pick.typeLabel}</span>
        <strong className="ql-pick-title">{pick.title}</strong>
        <span className="ql-pick-now">{pick.loading ? labels.loading : pick.tracked
          ? `${labels.now}${statusLabel(labels, fam, pick.status) || labels.noStatus}` : labels.notInLibrary}</span>
      </div>
    </div>
    <div className="ql-caps ql-label">{labels.statusLabel}</div>
    <div className="ql-status" role="radiogroup" aria-label={labels.statusLabel}>
      {STATUSES.map(status => <button key={status} type="button" role="radio" aria-checked={draft.status === status}
        className={draft.status === status ? 'is-on' : ''} onClick={() => onDraft({ status })} data-ql-status={status}>
        <QlIcon name={status} /><span>{statusLabel(labels, fam, status)}</span>
      </button>)}
    </div>
    <div className="ql-caps ql-label">{labels.scoreLabel}<span className="ql-score-now">{score == null ? labels.unrated : `${score} / 10`}</span></div>
    <div className="ql-score" role="radiogroup" aria-label={labels.scoreLabel}>
      {Array.from({ length: 10 }, (_, k) => k + 1).map(n => <button key={n} type="button" role="radio" aria-checked={score === n}
        className={score != null && n <= score ? 'is-on' : ''} onClick={() => onDraft({ score: score === n ? null : n })}>{n}</button>)}
    </div>
    {pick.episodic ? <React.Fragment>
      <div className="ql-caps ql-label">{labels.progressLabel}</div>
      <div className="ql-progress">
        <button type="button" className="ql-icon-btn" aria-label={labels.progressMinus} disabled={progress <= 0}
          onClick={() => onDraft({ progress: Math.max(0, progress - 1) })}><QlIcon name="minus" /></button>
        <input type="number" inputMode="numeric" min="0" aria-label={labels.progressLabel} value={draft.progress ?? ''}
          placeholder="0" onChange={event => onDraft({ progress: event.target.value === '' ? null : Math.max(0, Number(event.target.value)) })} />
        <span className="ql-progress-unit">{pick.progressUnit}</span>
        <button type="button" className="ql-icon-btn ql-plus" aria-label={labels.progressPlus}
          onClick={() => onDraft({ progress: progress + 1, status: draft.status || 'In progress' })}><QlIcon name="plus" /></button>
      </div>
    </React.Fragment> : null}
    <div className="ql-actions">
      {pick.href ? <button type="button" className="ql-btn ql-btn-ghost" onClick={onOpenDetail}><QlIcon name="expand" />{labels.fullEdit}</button> : null}
      <button type="button" className="ql-btn ql-btn-primary" onClick={onSave} disabled={saving || pick.loading} data-ql-save>
        <QlIcon name="check" />{saving ? labels.saving : labels.save}
      </button>
    </div>
  </div>;
}

export function QuickLogSheet({ phone, reduced, labels, search, pick, draft, saving, error, canGoBack, inputRef,
  onQuery, onType, onPick, onDraft, onBack, onSave, onClose, onOpenDetail }) {
  const sheetRef = useRef(null);
  const scrimRef = useRef(null);
  const pressed = useRef(false);
  useLayoutEffect(() => {
    if (reduced) return;
    if (scrimRef.current) animate(scrimRef.current, { opacity: [0, 1] }, { duration: 0.28 });
    if (sheetRef.current) {
      animate(sheetRef.current, phone ? { y: ['100%', '0%'] } : { opacity: [0, 1], y: [18, 0], scale: [0.97, 1] },
        { type: 'spring', visualDuration: phone ? 0.42 : 0.34, bounce: 0.08 });
    }
  }, [phone, reduced]);
  // Each stage change slides its content in.
  const stageKey = pick ? `edit-${pick.key}` : 'search';
  useLayoutEffect(() => {
    const node = sheetRef.current?.querySelector('.ql-stage');
    if (!node || reduced) return;
    animate(node, { opacity: [0, 1], x: [pick ? 18 : -18, 0] }, { duration: 0.26, ease: [0.22, 1, 0.36, 1] });
  }, [stageKey, reduced]);
  useEffect(() => {
    const onKey = event => { if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); onClose(); } };
    document.addEventListener('keydown', onKey, true);
    return () => document.removeEventListener('keydown', onKey, true);
  }, [onClose]);
  return <div className="ql-layer" data-quicklog>
    <div ref={scrimRef} className="ql-scrim" onPointerDown={() => { pressed.current = true; }}
      onClick={() => { if (pressed.current) onClose(); pressed.current = false; }} />
    <div ref={sheetRef} className={`ql-sheet${phone ? ' is-phone' : ''}`} role="dialog" aria-modal="true" aria-labelledby="ql-title">
      {phone ? <div className="ql-handle" aria-hidden="true" /> : null}
      <header className="ql-head">
        <h2 id="ql-title">{labels.title}</h2>
        <button type="button" className="ql-icon-btn" onClick={onClose} aria-label={labels.close}><QlIcon name="close" /></button>
      </header>
      <div className="ql-body">
        {pick ? <EditStage pick={pick} draft={draft} labels={labels} onDraft={onDraft} onBack={onBack} onSave={onSave}
          onOpenDetail={onOpenDetail} saving={saving} canGoBack={canGoBack} />
          : <SearchStage state={search} labels={labels} inputRef={inputRef} onQuery={onQuery} onType={onType} onPick={onPick} />}
        {error ? <p className="ql-error" role="alert">{error}</p> : null}
      </div>
    </div>
  </div>;
}
