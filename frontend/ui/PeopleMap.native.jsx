import React from 'react';
import { Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

// Detail-page people map, native counterpart of PeopleMap.web.jsx. The web map
// is an SVG radial with clip paths and pointer highlighting (react-native-svg
// is not in the Expo app), so native lists the same graph flat: each person of
// the centre with "N in your library" and a row of their other titles; tapping
// a person asks the adapter to re-centre on them. Expo keeps its own cast rows,
// so this is not mounted on a native screen yet.

const fmt = (template, values = {}) => String(template || '').replace(/%\((\w+)\)s/g, (_, key) => (values[key] ?? ''));

const palette = { text: '#f5f1e8', muted: '#a39d90', surface: '#17181d', accent: '#f2b33d', accentText: '#14110a' };

// The 关系图 / 列表 switch, same contract as the web one.
export function PeopleViewSwitch({ view, labels = {}, onChange }) {
  return <View style={styles.switch} accessibilityRole="radiogroup" accessibilityLabel={labels.view}>
    {['map', 'list'].map(v => <Pressable key={v} accessibilityRole="radio" accessibilityState={{ checked: view === v }}
      onPress={() => onChange?.(v)} style={[styles.option, view === v && styles.optionOn]}>
      <Text style={[styles.optionText, view === v && styles.optionTextOn]}>{labels[v] || v}</Text>
    </Pressable>)}
  </View>;
}

// graph: { titles: Map, people: Map, adj: Map } as built by the web adapter; center: 't:…' or 'p:…'.
export function PeopleMap({ graph, center, labels = {}, onRequest, onOpenTitle }) {
  if (!graph || !center) return null;
  const ring = [...(graph.adj.get(center) || [])];
  const title = id => graph.titles.get(id);
  const person = id => graph.people.get(id);
  return <ScrollView contentContainerStyle={styles.root} accessibilityLabel={labels.region}>
    {ring.map(id => {
      const p = person(id);
      const t = title(id);
      const others = [...(graph.adj.get(id) || [])].filter(other => other !== center);
      return <View key={id} style={styles.row}>
        <Pressable accessibilityRole="button" onPress={() => (p ? onRequest?.(id) : onOpenTitle?.(t))} style={styles.head}>
          {(p?.image || t?.image) ? <Image source={{ uri: p?.image || t?.image }} style={p ? styles.avatar : styles.thumb} /> : null}
          <Text style={styles.name}>{p ? fmt(labels.count, { name: p.name, count: p.count }) : t?.title}</Text>
        </Pressable>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.others}>
          {others.map(other => {
            const ot = title(other); const op = person(other);
            return <Pressable key={other} accessibilityRole="button" accessibilityLabel={ot?.title || op?.name}
              onPress={() => onRequest?.(other)} style={ot ? styles.poster : styles.avatarSmall}>
              {(ot?.image || op?.image) ? <Image source={{ uri: ot?.image || op?.image }} style={StyleSheet.absoluteFill} resizeMode="cover" /> : null}
            </Pressable>;
          })}
        </ScrollView>
      </View>;
    })}
  </ScrollView>;
}

const styles = StyleSheet.create({
  root: { paddingVertical: 8, gap: 14 },
  switch: { flexDirection: 'row', gap: 4, alignSelf: 'flex-start', padding: 3, borderRadius: 20, backgroundColor: palette.surface },
  option: { height: 30, paddingHorizontal: 14, borderRadius: 15, justifyContent: 'center' },
  optionOn: { backgroundColor: palette.accent },
  optionText: { color: palette.muted, fontSize: 13 },
  optionTextOn: { color: palette.accentText, fontWeight: '600' },
  row: { gap: 8 },
  head: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  avatar: { width: 36, height: 36, borderRadius: 18, backgroundColor: palette.surface },
  thumb: { width: 30, height: 45, borderRadius: 4, backgroundColor: palette.surface },
  name: { color: palette.text, fontSize: 15, fontWeight: '500' },
  others: { gap: 6, paddingLeft: 46 },
  poster: { width: 56, height: 84, borderRadius: 4, overflow: 'hidden', backgroundColor: palette.surface },
  avatarSmall: { width: 40, height: 40, borderRadius: 20, overflow: 'hidden', backgroundColor: palette.surface },
});
