import React from 'react';
import { Image, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { Spinner } from './Spinner';

// Full-screen search overlay for the Mediary shell (opened by the top-bar pill,
// the phone tab, ⌘K / Ctrl+K and `/`). It keeps the header search's behaviour:
// a media-type choice (remembered by the adapter), saved-library suggestions,
// Enter for the library / online results page and barcode entry for book types.
// Presentation only; the adapter owns requests, keys, focus and animation.

const defaultPalette = {
  surface: '#17181d',
  surfaceStrong: '#22232a',
  border: 'rgba(245, 241, 232, 0.10)',
  text: '#f5f1e8',
  textMuted: '#a39d90',
  accent: '#f2b33d',
  accentContrast: '#14110a',
  hover: 'rgba(245, 241, 232, 0.07)',
  focusStyle: {},
  radius: 10,
};

const fill = (template, values) => String(template || '').replace(/%\((\w+)\)s/g, (match, key) => (
  Object.prototype.hasOwnProperty.call(values, key) ? String(values[key]) : match
));

function Highlight({ text, query, palette }) {
  const value = String(text || '');
  const needle = String(query || '').trim().toLowerCase();
  const at = needle ? value.toLowerCase().indexOf(needle) : -1;
  if (at < 0) return value;
  return <React.Fragment>
    {value.slice(0, at)}
    <Text style={{ color: palette.accent }}>{value.slice(at, at + needle.length)}</Text>
    {value.slice(at + needle.length)}
  </React.Fragment>;
}

export function SearchOverlay({
  query = '',
  mediaTypes = [],
  selectedType,
  barcodeTypes = [],
  results = [],
  status = 'idle',
  activeIndex = -1,
  compact = false,
  labels = {},
  palette: paletteOverrides,
  renderIcon,
  icons = {},
  inputRef,
  panelRef,
  error,
  onChangeQuery,
  onSelectType,
  onSelect,
  onHover,
  onSubmit,
  onBarcode,
  onClose,
  onKeyPress,
}) {
  const palette = { ...defaultPalette, ...paletteOverrides };
  const trimmed = query.trim();
  const ready = trimmed.length >= 2;
  const allTypes = selectedType?.value === 'all';
  // Same single action as the header search: "all" lists the whole library,
  // a media type searches online for that type.
  const footer = ready ? [allTypes
    ? { key: 'library', label: fill(labels.suggestionsSeeAll, { query: trimmed }) }
    : { key: 'online', label: fill(labels.suggestionsSearchOnline, { query: trimmed }) }] : [];
  const emptyLabel = allTypes ? labels.suggestionsEmptyAll : labels.suggestionsEmptyType;
  return <View dataSet={{ searchOverlay: 'layer' }} style={styles.layer}>
    <Pressable accessibilityRole="button" accessibilityLabel={labels.close} onPress={onClose}
      dataSet={{ searchOverlay: 'scrim' }} style={styles.scrim} />
    <View ref={panelRef} accessibilityRole="dialog" aria-modal aria-label={labels.search}
      dataSet={{ searchOverlay: 'panel', compact: compact ? '1' : '0' }}
      style={[styles.panel, compact && styles.panelCompact, {
        backgroundColor: palette.surface, borderColor: palette.border, borderRadius: compact ? 0 : palette.radius + 10,
      }]}>
      <View style={[styles.field, { borderColor: palette.border }]}>
        {icons.search && renderIcon ? <View aria-hidden>{renderIcon(icons.search, { color: palette.accent, size: 22 })}</View> : null}
        <TextInput ref={inputRef} value={query} onChangeText={onChangeQuery} onKeyPress={onKeyPress}
          accessibilityLabel={labels.inputLabel} placeholder={labels.placeholder}
          placeholderTextColor={palette.textMuted} autoFocus autoCorrect={false} autoCapitalize="none"
          role="combobox" aria-expanded={results.length > 0} aria-controls="search-overlay-results"
          aria-activedescendant={activeIndex >= 0 ? `search-overlay-option-${activeIndex}` : undefined}
          returnKeyType="search" onSubmitEditing={() => onSubmit?.('enter')}
          dataSet={{ searchOverlayInput: '1' }}
          style={[styles.input, { color: palette.text }]} />
        {status === 'loading' ? <Spinner size={18} color={palette.accent} /> : null}
        {onBarcode && barcodeTypes.includes(selectedType?.value) ? <Pressable accessibilityRole="button"
          accessibilityLabel={labels.scan} onPress={onBarcode}
          style={({ hovered, focused }) => [styles.closeButton, hovered && { backgroundColor: palette.hover }, focused && palette.focusStyle]}>
          {icons.camera && renderIcon ? renderIcon(icons.camera, { color: palette.textMuted, size: 20 }) : <Text style={{ color: palette.textMuted }}>▣</Text>}
        </Pressable> : null}
        <Pressable accessibilityRole="button" accessibilityLabel={labels.close} onPress={onClose}
          style={({ hovered, focused }) => [styles.closeButton, hovered && { backgroundColor: palette.hover }, focused && palette.focusStyle]}>
          {compact || !labels.esc
            ? (icons.close && renderIcon ? renderIcon(icons.close, { color: palette.textMuted, size: 20 }) : <Text style={{ color: palette.textMuted }}>×</Text>)
            : <Text style={[styles.kbd, { color: palette.textMuted, borderColor: palette.border }]}>{labels.esc}</Text>}
        </Pressable>
      </View>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.chipsScroll}
        contentContainerStyle={styles.chips} accessibilityRole="radiogroup" aria-label={labels.mediaTypes}>
        {mediaTypes.map(type => {
          const on = type.value === selectedType?.value;
          return <Pressable key={type.value} accessibilityRole="radio" aria-checked={on}
            onPress={() => onSelectType?.(type)}
            style={({ hovered, focused }) => [styles.chip, {
              backgroundColor: on ? palette.accent : hovered ? palette.hover : 'transparent',
              borderColor: on ? palette.accent : palette.border,
            }, focused && palette.focusStyle]}>
            <Text style={[styles.chipText, { color: on ? palette.accentContrast : palette.textMuted }]}>{type.display}</Text>
          </Pressable>;
        })}
      </ScrollView>
      <ScrollView style={styles.results} contentContainerStyle={styles.resultsContent}
        keyboardShouldPersistTaps="handled" nativeID="search-overlay-results" accessibilityRole="listbox"
        aria-label={labels.suggestions}>
        {!ready ? <Text style={[styles.hint, { color: palette.textMuted }]}>{labels.hint}</Text> : null}
        {ready && status === 'error' ? <Text style={[styles.hint, { color: palette.textMuted }]}>{labels.suggestionsError}</Text> : null}
        {error ? <Text style={[styles.hint, { color: palette.textMuted }]}>{error}</Text> : null}
        {ready && status === 'done' && !results.length ? <Text style={[styles.hint, { color: palette.textMuted }]}>
          {fill(emptyLabel, { query: trimmed })}
        </Text> : null}
        {results.map((result, index) => {
          const active = index === activeIndex;
          return <Pressable key={result.id} nativeID={`search-overlay-option-${index}`} accessibilityRole="option"
            aria-selected={active} onPress={() => onSelect?.(result)} onHoverIn={() => onHover?.(index)}
            dataSet={{ searchOverlayRow: '1' }}
            style={[styles.row, { backgroundColor: active ? palette.hover : 'transparent', borderRadius: palette.radius }]}>
            <View style={[styles.thumb, { backgroundColor: palette.surfaceStrong, borderRadius: 6 }]}>
              {result.image ? <Image source={{ uri: result.image }} style={styles.thumbImage} resizeMode="cover" /> : null}
            </View>
            <View style={styles.rowText}>
              <Text numberOfLines={1} style={[styles.rowTitle, { color: palette.text }]}>
                <Highlight text={result.title} query={trimmed} palette={palette} />
              </Text>
              {result.subtitle ? <Text numberOfLines={1} style={[styles.rowSub, { color: palette.textMuted }]}>{result.subtitle}</Text> : null}
            </View>
            {active ? <Text aria-hidden style={[styles.enter, { color: palette.accent }]}>↵</Text> : null}
          </Pressable>;
        })}
      </ScrollView>
      {footer.length ? <View style={[styles.footer, { borderColor: palette.border }]}>
        {footer.map(action => <Pressable key={action.key} accessibilityRole="button" onPress={() => onSubmit?.(action.key)}
          style={({ hovered, focused }) => [styles.footerButton, {
            backgroundColor: action.key === 'online' ? palette.accent : hovered ? palette.hover : 'transparent',
            borderColor: action.key === 'online' ? palette.accent : palette.border,
          }, focused && palette.focusStyle]}>
          <Text numberOfLines={1} style={[styles.footerText, { color: action.key === 'online' ? palette.accentContrast : palette.text }]}>
            {action.label}
          </Text>
        </Pressable>)}
      </View> : null}
    </View>
  </View>;
}

const styles = StyleSheet.create({
  layer: { position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, alignItems: 'center' },
  scrim: { position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: 'rgba(6, 7, 9, 0.72)' },
  panel: {
    marginTop: '10%', width: '92%', maxWidth: 760, maxHeight: '76%', borderWidth: 1, overflow: 'hidden',
    shadowColor: '#000', shadowOpacity: 0.7, shadowRadius: 60, shadowOffset: { width: 0, height: 40 },
  },
  panelCompact: { marginTop: 0, width: '100%', maxWidth: '100%', height: '100%', maxHeight: '100%', borderWidth: 0 },
  field: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingLeft: 20, paddingRight: 10, minHeight: 64, borderBottomWidth: 1 },
  input: { flex: 1, fontSize: 18, paddingVertical: 14, minWidth: 0 },
  closeButton: { minWidth: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 4 },
  kbd: { fontSize: 11, letterSpacing: 0.8, paddingHorizontal: 6, paddingVertical: 3, borderWidth: 1, borderRadius: 5 },
  chipsScroll: { flexGrow: 0 },
  chips: { flexDirection: 'row', gap: 6, paddingHorizontal: 16, paddingVertical: 12 },
  chip: { height: 32, paddingHorizontal: 14, borderRadius: 999, borderWidth: 1, justifyContent: 'center' },
  chipText: { fontSize: 13, fontWeight: '500' },
  results: { flexShrink: 1 },
  resultsContent: { paddingHorizontal: 10, paddingBottom: 10 },
  hint: { fontSize: 14, paddingHorizontal: 12, paddingVertical: 16 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 14, paddingHorizontal: 10, paddingVertical: 8, minHeight: 64 },
  thumb: { width: 36, height: 54, overflow: 'hidden' },
  thumbImage: { width: '100%', height: '100%' },
  rowText: { flex: 1, minWidth: 0 },
  rowTitle: { fontSize: 15, fontWeight: '500' },
  rowSub: { fontSize: 12, marginTop: 2 },
  enter: { fontSize: 16, paddingHorizontal: 6 },
  footer: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, padding: 12, borderTopWidth: 1 },
  footerButton: { flexGrow: 1, flexBasis: 200, minHeight: 44, paddingHorizontal: 16, borderRadius: 999, borderWidth: 1, justifyContent: 'center' },
  footerText: { fontSize: 14, fontWeight: '500', textAlign: 'center' },
});
