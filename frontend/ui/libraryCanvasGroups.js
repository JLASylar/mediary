// Cluster definitions for the Mediary library canvas (ported from the
// 星图 prototype, design/redesign/constellation/group.js). Pure data: no DOM,
// no browser API, so a native or test consumer can reuse it.
//
// An item is { key, title, genres[], year, score, status, seed, people[] };
// `labels` are the server-translated canvas labels (mediary_canvas_model.py).

export const MODES = ['genre', 'decade', 'rating', 'status', 'people'];
const ORDINAL = new Set(['decade', 'rating', 'status']);
const STATUS_ORDER = ['In progress', 'Planning', 'Paused', 'Completed', 'Dropped'];

const fmt = (template, values = {}) => String(template || '').replace(/%\((\w+)\)s/g, (_, key) => (values[key] ?? ''));

export function isOrdinal(mode) {
  return ORDINAL.has(mode);
}

export function sortItems(list) {
  return [...list].sort((a, b) => (b.score ?? -1) - (a.score ?? -1) || a.seed - b.seed);
}

export function genreLabel(raw, labels) {
  return labels.genres?.[raw] || raw;
}

function push(map, key, item, meta) {
  if (!map.has(key)) map.set(key, { key, items: [], ...meta });
  map.get(key).items.push(item);
}

// Returns ordered clusters: { key, label, sub, items, count, rank, person? }.
export function makeGroups(items, mode, { labels = {}, people = [], statusLabel = s => s } = {}) {
  const map = new Map();
  if (mode === 'genre') {
    const first = it => (it.genres?.length ? genreLabel(it.genres[0], labels) : '');
    const counts = new Map();
    for (const it of items) { const g = first(it); counts.set(g, (counts.get(g) || 0) + 1); }
    // Tiny genres would scatter into dozens of one-poster clusters.
    const min = items.length > 60 ? 4 : 2;
    for (const it of items) {
      const g = first(it);
      if (!g) push(map, 'g:?', it, { label: labels.unknownGenre, loose: true });
      else if (counts.get(g) < min) push(map, 'g:*', it, { label: labels.otherGenres, loose: true });
      else push(map, `g:${g}`, it, { label: g });
    }
  } else if (mode === 'decade') {
    for (const it of items) {
      if (!it.year) { push(map, 'd:?', it, { label: labels.unknownYear, rank: 99999 }); continue; }
      const decade = Math.floor(it.year / 10) * 10;
      push(map, `d:${decade}`, it, { label: fmt(labels.decade, { decade }), rank: -decade });
    }
  } else if (mode === 'rating') {
    for (const it of items) {
      const s = it.score == null ? null : Math.round(it.score);
      push(map, `r:${s ?? 'x'}`, it, { label: s == null ? labels.unrated : String(s), rank: s == null ? 11 : 10 - s, score: s });
    }
  } else if (mode === 'status') {
    for (const it of items) {
      const i = STATUS_ORDER.indexOf(it.status);
      push(map, `s:${it.status || 'none'}`, it, { label: it.status ? statusLabel(it.status) : labels.noStatus, rank: i < 0 ? 9 : i, status: it.status });
    }
  } else if (mode === 'people') {
    // Greedy: the people with most of these titles first; each title joins one cluster.
    const inSet = new Map(items.map(it => [it.key, it]));
    const taken = new Set();
    const ranked = people.map(p => ({ p, n: p.items.filter(k => inSet.has(k)).length }))
      .filter(x => x.n >= 3)
      .sort((a, b) => b.n - a.n || (a.p.department === 'Acting') - (b.p.department === 'Acting'));
    for (const { p } of ranked) {
      const mine = p.items.filter(k => inSet.has(k) && !taken.has(k));
      if (mine.length < 3) continue;
      for (const k of mine) { taken.add(k); push(map, p.key, inSet.get(k), { label: p.name, person: p }); }
    }
    for (const it of items) if (!taken.has(it.key)) push(map, 'p:*', it, { label: labels.loosePeople, loose: true });
  }
  const groups = [...map.values()];
  for (const g of groups) {
    g.items = sortItems(g.items);
    g.count = g.items.length;
    g.sub = g.person
      ? fmt(labels.personSub, { role: labels.roles?.[g.person.department] || labels.roles?.Crew || '', count: g.person.count })
      : fmt(labels.titlesUnit, { count: g.count });
  }
  groups.sort((a, b) => (a.rank ?? 0) - (b.rank ?? 0) || (!!a.loose - !!b.loose) || b.count - a.count);
  return groups;
}

// True when the people data can make at least two real clusters.
export function hasPeopleClusters(items, people) {
  if (!people?.length) return false;
  const keys = new Set(items.map(it => it.key));
  let clusters = 0;
  for (const p of people) {
    if (p.items.filter(k => keys.has(k)).length >= 3) clusters += 1;
    if (clusters >= 2) return true;
  }
  return false;
}

export function matchItems(items, query) {
  const q = String(query || '').trim().toLowerCase();
  if (!q) return null;
  return items.filter(it => it.title.toLowerCase().includes(q) || (it.altTitle || '').toLowerCase().includes(q));
}
