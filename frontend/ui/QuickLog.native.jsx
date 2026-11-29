import React from 'react';
import { Image, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';

// 「记一笔」 quick log, native counterpart of QuickLog.web.jsx. Same props and
// stages (search → pick → status / 1–10 score / progress → save) drawn with
// React Native primitives and no Motion springs (the web sheet's entrance uses
// DOM animation). Expo does not mount it yet; it keeps the component contract
// so the app can adopt it with its own transport.

const STATUSES = ['In progress', 'Planning', 'Completed', 'Paused', 'Dropped'];
const palette = {
  surface: '#17181d', text: '#f5f1e8', muted: '#a39d90', accent: '#f2b33d', accentText: '#14110a',
  line: 'rgba(245, 241, 232, 0.14)',
};
const statusLabel = (labels, family, status) => labels.status?.[status]?.[family] || status;

function Hit({ hit, onPick }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={hit.title} onPress={() => onPick(hit)} style={styles.hit}>
    <View style={styles.hitArt}>{hit.image ? <Image source={{ uri: hit.image }} style={styles.fill} /> : null}</View>
    <View style={styles.hitText}>
      <Text numberOfLines={1} style={styles.hitTitle}>{hit.title}</Text>
      {hit.subtitle ? <Text numberOfLines={1} style={styles.muted}>{hit.subtitle}</Text> : null}
    </View>
  </Pressable>;
}

export function QuickLogSheet({ labels, search, pick, draft, saving, error, onQuery, onType, onPick, onDraft, onBack, onSave, onClose }) {
  const score = draft?.score == null ? null : Math.round(draft.score);
  const progress = Number(draft?.progress || 0);
  return <View accessibilityViewIsModal style={styles.sheet}>
    <View style={styles.head}>
      <Text accessibilityRole="header" style={styles.title}>{labels.title}</Text>
      <Pressable accessibilityRole="button" accessibilityLabel={labels.close} onPress={onClose} style={styles.round}><Text style={styles.text}>×</Text></Pressable>
    </View>
    <ScrollView contentContainerStyle={styles.body} keyboardShouldPersistTaps="handled">
      {!pick ? <React.Fragment>
        <TextInput value={search.query} onChangeText={onQuery} placeholder={labels.placeholder} placeholderTextColor={palette.muted}
          accessibilityLabel={labels.searchLabel} style={styles.input} autoFocus />
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.row}>
          {search.types.map(option => <Pressable key={option.value} accessibilityRole="radio" accessibilityState={{ checked: search.type === option.value }}
            onPress={() => onType(option.value)} style={[styles.chip, search.type === option.value && styles.chipOn]}>
            <Text style={search.type === option.value ? styles.chipOnText : styles.muted}>{option.label}</Text>
          </Pressable>)}
        </ScrollView>
        {search.library.length ? <Text style={styles.caps}>{labels.inLibrary}</Text> : null}
        {search.library.map(hit => <Hit key={hit.key} hit={hit} onPick={onPick} />)}
        {search.provider.length ? <Text style={styles.caps}>{labels.addNew}</Text> : null}
        {search.provider.map(hit => <Hit key={hit.key} hit={hit} onPick={onPick} />)}
      </React.Fragment> : <React.Fragment>
        <View style={styles.pick}>
          <View style={styles.pickArt}>{pick.image ? <Image source={{ uri: pick.image }} style={styles.fill} /> : null}</View>
          <View style={styles.hitText}>
            <Text style={[styles.caps, { color: palette.accent }]}>{pick.typeLabel}</Text>
            <Text style={styles.pickTitle}>{pick.title}</Text>
            <Pressable accessibilityRole="button" onPress={onBack}><Text style={styles.muted}>{labels.back}</Text></Pressable>
          </View>
        </View>
        <Text style={styles.caps}>{labels.statusLabel}</Text>
        <View style={styles.wrap}>
          {STATUSES.map(status => <Pressable key={status} accessibilityRole="radio" accessibilityState={{ checked: draft.status === status }}
            onPress={() => onDraft({ status })} style={[styles.status, draft.status === status && styles.chipOn]}>
            <Text style={draft.status === status ? styles.chipOnText : styles.text}>{statusLabel(labels, pick.family, status)}</Text>
          </Pressable>)}
        </View>
        <Text style={styles.caps}>{labels.scoreLabel}</Text>
        <View style={styles.row}>
          {Array.from({ length: 10 }, (_, k) => k + 1).map(n => <Pressable key={n} accessibilityRole="radio" accessibilityState={{ checked: score === n }}
            onPress={() => onDraft({ score: score === n ? null : n })} style={[styles.score, score != null && n <= score && styles.chipOn]}>
            <Text style={score != null && n <= score ? styles.chipOnText : styles.muted}>{n}</Text>
          </Pressable>)}
        </View>
        {pick.episodic ? <View style={styles.row}>
          <Pressable accessibilityRole="button" accessibilityLabel={labels.progressMinus} onPress={() => onDraft({ progress: Math.max(0, progress - 1) })} style={styles.round}><Text style={styles.text}>−</Text></Pressable>
          <Text style={styles.pickTitle}>{progress} {pick.progressUnit}</Text>
          <Pressable accessibilityRole="button" accessibilityLabel={labels.progressPlus} onPress={() => onDraft({ progress: progress + 1 })} style={styles.round}><Text style={styles.text}>+</Text></Pressable>
        </View> : null}
        <Pressable accessibilityRole="button" disabled={saving} onPress={onSave} style={styles.save}>
          <Text style={styles.chipOnText}>{saving ? labels.saving : labels.save}</Text>
        </Pressable>
      </React.Fragment>}
      {error ? <Text accessibilityRole="alert" style={{ color: '#f87171' }}>{error}</Text> : null}
    </ScrollView>
  </View>;
}

const styles = StyleSheet.create({
  sheet: { backgroundColor: palette.surface, borderTopLeftRadius: 22, borderTopRightRadius: 22, maxHeight: '88%' },
  head: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', padding: 18, paddingBottom: 8 },
  title: { color: palette.text, fontSize: 22, fontWeight: '700' },
  body: { paddingHorizontal: 18, paddingBottom: 24, gap: 10 },
  input: { height: 50, borderRadius: 25, borderWidth: 1, borderColor: palette.line, color: palette.text, paddingHorizontal: 18, fontSize: 16 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  chip: { borderWidth: 1, borderColor: palette.line, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 6 },
  chipOn: { backgroundColor: palette.accent, borderColor: palette.accent },
  chipOnText: { color: palette.accentText, fontWeight: '600' },
  caps: { color: palette.muted, fontSize: 11, letterSpacing: 2, marginTop: 6 },
  text: { color: palette.text },
  muted: { color: palette.muted, fontSize: 13 },
  hit: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 6 },
  hitArt: { width: 42, height: 60, borderRadius: 7, overflow: 'hidden', backgroundColor: palette.line },
  fill: { width: '100%', height: '100%' },
  hitText: { flex: 1, minWidth: 0, gap: 2 },
  hitTitle: { color: palette.text, fontWeight: '600' },
  pick: { flexDirection: 'row', gap: 14, padding: 12, borderRadius: 18, borderWidth: 1, borderColor: palette.line },
  pickArt: { width: 64, height: 92, borderRadius: 10, overflow: 'hidden', backgroundColor: palette.line },
  pickTitle: { color: palette.text, fontSize: 18, fontWeight: '700' },
  status: { minWidth: 96, minHeight: 44, borderRadius: 14, borderWidth: 1, borderColor: palette.line, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 10 },
  score: { flex: 1, height: 38, borderRadius: 10, borderWidth: 1, borderColor: palette.line, alignItems: 'center', justifyContent: 'center' },
  round: { width: 42, height: 42, borderRadius: 21, borderWidth: 1, borderColor: palette.line, alignItems: 'center', justifyContent: 'center' },
  save: { marginTop: 10, height: 50, borderRadius: 25, backgroundColor: palette.accent, alignItems: 'center', justifyContent: 'center' },
});
