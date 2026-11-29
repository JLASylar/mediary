import React, { useCallback, useEffect, useState } from 'react';
import { mountRoot } from '../settings/root';
import { DetailActionBar } from './DetailActionBar';
import { Icon } from './Icon';
import { withBasePath } from './basePath.web.js';
import { family, openQuickLog } from './quickLog.web.js';
import { rootStyle } from './rootStyle.web';

// Browser adapter for the detail page action bar (phones only; CSS hides it from
// 768px, where the page's own controls sit beside the poster). Status and score
// open the shell's 「记一笔」 sheet on this title; +1 posts the same progress
// operation as Home's quick actions, then reloads the page so every section
// agrees. A save from the sheet for this title reloads too.

function palette() {
  const style = rootStyle();
  const token = (name, fallback) => style.getPropertyValue(name).trim() || fallback;
  const accent = token('--color-accent', '#f2b33d');
  return {
    surface: token('--color-surface', '#17181d'),
    text: token('--color-text', '#f5f1e8'),
    textMuted: token('--color-text-muted', '#a39d90'),
    accent,
    accentContrast: token('--color-accent-contrast', '#14110a'),
    focusStyle: { outlineStyle: 'solid', outlineWidth: 2, outlineColor: accent, outlineOffset: 2 },
  };
}

const sameItem = (a, b) => a && b && a.mediaType === b.mediaType && a.source === b.source && String(a.mediaId) === String(b.mediaId);

function Bar({ host, props }) {
  const [busy, setBusy] = useState(false);
  const labels = props.labels || {};
  const model = props.model || {};
  const fam = family(model.identity?.mediaType);
  const statusLabel = model.state?.status ? labels.status?.[model.state.status]?.[fam] || model.state.status : '';
  const renderIcon = useCallback((spec, options) => <Icon spec={spec} {...options} />, []);

  useEffect(() => {
    document.documentElement.dataset.detailActionBar = '1';
    const onSaved = event => { if (sameItem(event.detail?.identity, model.identity)) window.location.reload(); };
    window.addEventListener('mediary:quicklog-saved', onSaved);
    return () => {
      delete document.documentElement.dataset.detailActionBar;
      window.removeEventListener('mediary:quicklog-saved', onSaved);
    };
  }, [model.identity]);

  const open = useCallback(() => openQuickLog({
    identity: model.identity, title: model.title, image: model.image, href: model.href, tracked: model.tracked,
    state: { tracked: model.tracked, status: model.state?.status || (model.tracked ? null : 'Planning'),
      score: model.state?.score ?? null, progress: model.state?.progress ?? null },
  }), [model]);

  const increase = useCallback(async () => {
    if (!model.progressUrl || busy) return;
    setBusy(true);
    const csrf = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || '';
    const body = new URLSearchParams({ operation: 'increase' });
    if (window.crypto?.randomUUID) body.set('watch_operation_id', window.crypto.randomUUID());
    try {
      const response = await fetch(withBasePath(model.progressUrl), {
        method: 'POST', credentials: 'same-origin', headers: { 'X-CSRFToken': csrf, 'HX-Request': 'true' }, body,
      });
      if (!response.ok) throw new Error(String(response.status));
      window.location.reload();
    } catch (error) {
      setBusy(false);
      host.dataset.failed = '1';
    }
  }, [model.progressUrl, busy, host]);

  return <DetailActionBar model={{ ...model, statusLabel, score: model.state?.score ?? null }} labels={labels}
    palette={palette()} renderIcon={renderIcon} busy={busy} onStatus={open} onRate={open} onIncrease={increase} />;
}

export function mountDetailActionBar(host, props) {
  return mountRoot(host, <Bar host={host} props={props || {}} />);
}
