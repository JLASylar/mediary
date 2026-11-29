import React, { useMemo } from 'react';
import { Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { makeGroups } from './libraryCanvasGroups.js';

// Library canvas, native counterpart of LibraryCanvas.web.jsx. The web canvas
// draws every poster on a <canvas> with d3-zoom pointer handling, which React
// Native has no equivalent for; native shows the same clusters (shared
// libraryCanvasGroups.js: genre, decade, my rating, status, people) as
// labelled poster rows, the "fast grid" the web also defaults to on phones.
// Expo keeps its own library screen, so this is not mounted on a native
// screen yet; it keeps the component contract so it can be adopted.

const palette = {
  page: '#0e0f13',
  surface: '#17181d',
  text: '#f5f1e8',
  muted: '#a39d90',
  accent: '#f2b33d',
  accentText: '#14110a',
};

// The 网格 / 画布 switch, same contract as the web one.
export function LibraryViewSwitch({ view, labels = {}, onChange }) {
  return <View style={styles.switch} accessibilityRole="radiogroup" accessibilityLabel={labels.view}>
    {['grid', 'canvas'].map(v => <Pressable key={v} accessibilityRole="radio" accessibilityState={{ checked: view === v }}
      onPress={() => onChange?.(v)} style={[styles.mode, view === v && styles.modeOn]}>
      <Text style={[styles.modeText, view === v && styles.modeTextOn]}>{labels[v] || v}</Text>
    </Pressable>)}
  </View>;
}

export function LibraryCanvas({ items = [], people = [], labels = {}, quickLabels = {}, mode = 'genre', onMode, onOpen, onQuick }) {
  const statusLabel = status => quickLabels.status?.[status]?.watch || status;
  const groups = useMemo(() => makeGroups(items, mode, { labels, people, statusLabel }), [items, mode, labels, people]);
  return <View style={styles.root}>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.modes}>
      {['genre', 'decade', 'rating', 'status', 'people'].map(m => <Pressable key={m} accessibilityRole="radio"
        accessibilityState={{ checked: m === mode }} onPress={() => onMode?.(m)} style={[styles.mode, m === mode && styles.modeOn]}>
        <Text style={[styles.modeText, m === mode && styles.modeTextOn]}>{labels.modes?.[m] || m}</Text>
      </Pressable>)}
    </ScrollView>
    <ScrollView>
      {groups.map(group => <View key={group.key} style={styles.group} accessibilityLabel={group.label}>
        <Text style={styles.groupTitle}>{group.label}<Text style={styles.groupSub}>{`  ${group.sub}`}</Text></Text>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.row}>
          {group.items.map(item => <Pressable key={item.key} accessibilityRole="button" accessibilityLabel={item.title}
            onPress={() => onOpen?.(item)} onLongPress={() => onQuick?.(item)} style={styles.poster}>
            {item.thumb ? <Image source={{ uri: item.thumb }} style={StyleSheet.absoluteFill} resizeMode="cover" />
              : <Text style={styles.blank} numberOfLines={3}>{item.title}</Text>}
          </Pressable>)}
        </ScrollView>
      </View>)}
    </ScrollView>
  </View>;
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: palette.page },
  switch: { flexDirection: 'row', gap: 4, alignSelf: 'flex-start', padding: 3, borderRadius: 20, backgroundColor: palette.surface },
  modes: { gap: 6, paddingHorizontal: 16, paddingVertical: 10 },
  mode: { height: 34, paddingHorizontal: 14, borderRadius: 17, justifyContent: 'center', backgroundColor: palette.surface },
  modeOn: { backgroundColor: palette.accent },
  modeText: { color: palette.muted, fontSize: 13 },
  modeTextOn: { color: palette.accentText, fontWeight: '600' },
  group: { paddingVertical: 10 },
  groupTitle: { color: palette.text, fontSize: 20, fontWeight: '600', paddingHorizontal: 16, marginBottom: 8 },
  groupSub: { color: palette.muted, fontSize: 12, fontWeight: '400' },
  row: { gap: 8, paddingHorizontal: 16 },
  poster: { width: 92, height: 138, borderRadius: 6, overflow: 'hidden', backgroundColor: palette.surface, justifyContent: 'flex-end' },
  blank: { color: palette.muted, fontSize: 11, padding: 6 },
});
