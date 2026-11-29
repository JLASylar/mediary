import React from 'react';
import { Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

// Mediary Home, native counterpart of MediaryHome.web.jsx. The web version
// relies on CSS 3D (the poster arc, the tilted wall) and scroll-linked sticky
// pinning, which React Native does not have; native draws the same sections
// flat: a paged deck of in-progress posters, the year's numbers, a horizontal
// strip of recently finished titles, a poster grid for the watchlist and the
// configured Home rows. Expo still mounts its own HomeView, so this is not on
// a native screen yet; it keeps the component contract so it can be adopted.

const palette = {
  page: '#0e0f13',
  surface: '#17181d',
  text: '#f5f1e8',
  muted: '#a39d90',
  accent: '#f2b33d',
  accentText: '#14110a',
  line: 'rgba(245, 241, 232, 0.12)',
};

function Poster({ item, width, onOpen, onQuick }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={item.title}
    onPress={() => onOpen?.(item)} onLongPress={() => onQuick?.(item)}
    style={[styles.poster, { width, height: width * 1.5 }]}>
    {item.image ? <Image source={{ uri: item.image }} style={StyleSheet.absoluteFill} resizeMode="cover" />
      : <Text style={styles.blank} numberOfLines={3}>{item.title}</Text>}
  </Pressable>;
}

function Section({ title, children }) {
  return <View style={styles.section}>
    {title ? <Text style={styles.sectionTitle}>{title}</Text> : null}
    {children}
  </View>;
}

export function MediaryHome({ model, labels = {}, onOpen, onAction, onQuick }) {
  const arc = model?.arc || [];
  const front = arc[0];
  return <ScrollView style={styles.page} contentContainerStyle={styles.content}>
    {front ? <Section>
      <Text style={styles.eyebrow}>{labels.nowWatching}</Text>
      <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false}>
        {arc.map(item => <View key={item.key} style={styles.deckItem}>
          <Poster item={item} width={200} onOpen={onOpen} onQuick={onQuick} />
          <Text style={styles.heroTitle} numberOfLines={2}>{item.title}</Text>
          {item.progressText ? <Text style={styles.muted}>{item.progressText}</Text> : null}
          {item.canIncrease ? <Pressable accessibilityRole="button" onPress={() => onAction?.(item, 'increase')} style={styles.primary}>
            <Text style={styles.primaryText}>{item.incLabel || labels.progressPlusOne}</Text>
          </Pressable> : null}
        </View>)}
      </ScrollView>
    </Section> : null}
    {model?.band ? <Section title={`${labels.thisYear} ${model.band.year}`}>
      <View style={styles.band}>
        {model.band.cells.map(cell => <View key={cell.key} style={styles.bandCell}>
          <Text style={styles.bandValue}>{cell.value}<Text style={styles.muted}> {cell.unit}</Text></Text>
          <Text style={styles.muted}>{cell.label}</Text>
        </View>)}
      </View>
    </Section> : null}
    {model?.done?.length ? <Section title={labels.recentlyFinished}>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.strip}>
        {model.done.map(item => <View key={item.key} style={styles.stripItem}>
          <Text style={styles.date}>{item.endDate ? `${item.endDate.slice(5, 7)}.${item.endDate.slice(8, 10)}` : ''}</Text>
          <Poster item={item} width={120} onOpen={onOpen} onQuick={onQuick} />
        </View>)}
      </ScrollView>
    </Section> : null}
    {model?.wall?.length ? <Section title={model.wallKind === 'plan' ? labels.watchlist : labels.backlog}>
      <View style={styles.grid}>
        {model.wall.slice(0, 12).map(item => <Poster key={item.key} item={item} width={96} onOpen={onOpen} onQuick={onQuick} />)}
      </View>
    </Section> : null}
    {(model?.rows || []).map(row => <Section key={row.id} title={row.title}>
      <View style={styles.grid}>
        {(row.items || []).slice(0, 6).map(item => <Poster key={item.key} item={item} width={96} onOpen={onOpen} onQuick={onQuick} />)}
      </View>
    </Section>)}
  </ScrollView>;
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: palette.page },
  content: { paddingBottom: 48 },
  section: { paddingHorizontal: 16, paddingTop: 28, gap: 12 },
  sectionTitle: { color: palette.text, fontSize: 24, fontWeight: '900' },
  eyebrow: { color: palette.accent, fontSize: 12, letterSpacing: 2 },
  deckItem: { width: 280, gap: 10, paddingRight: 24 },
  heroTitle: { color: palette.text, fontSize: 30, fontWeight: '900' },
  muted: { color: palette.muted, fontSize: 13 },
  primary: { alignSelf: 'flex-start', backgroundColor: palette.accent, borderRadius: 999, paddingHorizontal: 18, paddingVertical: 10 },
  primaryText: { color: palette.accentText, fontWeight: '600' },
  band: { flexDirection: 'row', flexWrap: 'wrap', borderTopWidth: 1, borderColor: palette.line },
  bandCell: { width: '50%', paddingVertical: 14, gap: 4 },
  bandValue: { color: palette.text, fontSize: 40, fontWeight: '500' },
  strip: { gap: 18 },
  stripItem: { gap: 6 },
  date: { color: palette.accent, fontSize: 22, fontWeight: '600' },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  poster: { borderRadius: 8, overflow: 'hidden', backgroundColor: palette.surface, justifyContent: 'center' },
  blank: { color: palette.muted, fontSize: 12, padding: 8, textAlign: 'center' },
});
