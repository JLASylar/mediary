import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

// Detail page quick actions (Mediary P5, after the Gallery prototype's phone
// detail): status, score and "+1 progress" in one bar. Presentation only; the
// platform adapter decides placement (web: sticky above the phone tab bar),
// opens the quick log sheet for status / score and runs the +1 request.

const defaultPalette = {
  bar: 'rgba(14, 15, 19, 0.94)',
  surface: '#17181d',
  border: 'rgba(245, 241, 232, 0.12)',
  text: '#f5f1e8',
  textMuted: '#a39d90',
  accent: '#f2b33d',
  accentContrast: '#14110a',
  focusStyle: {},
};

function BarButton({ label, accessibilityLabel, icon, renderIcon, palette, primary, disabled, onPress, testKey }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={accessibilityLabel || label} aria-haspopup={primary ? undefined : 'dialog'}
    disabled={disabled} onPress={onPress} dataSet={{ detailActionBarButton: testKey }}
    style={({ hovered, focused, pressed }) => [styles.button, {
      backgroundColor: primary ? palette.accent : hovered || pressed ? palette.surface : 'transparent',
      borderColor: primary ? palette.accent : palette.border,
      opacity: disabled ? 0.55 : 1,
    }, focused && palette.focusStyle]}>
    {icon && renderIcon ? <View aria-hidden style={styles.icon}>{renderIcon(icon, { color: primary ? palette.accentContrast : palette.accent, size: 18 })}</View> : null}
    <Text numberOfLines={1} style={[styles.label, { color: primary ? palette.accentContrast : palette.text }]}>{label}</Text>
  </Pressable>;
}

export function DetailActionBar({ model, labels, palette: paletteOverrides, renderIcon, busy = false, onStatus, onRate, onIncrease }) {
  const palette = { ...defaultPalette, ...paletteOverrides };
  const statusText = model.statusLabel || labels.setStatus;
  const scoreText = model.score != null ? `${Math.round(model.score * 10) / 10}` : labels.rate;
  return <View accessibilityRole="toolbar" aria-label={labels.actionBar} dataSet={{ detailActionBar: '1' }}
    style={[styles.bar, { backgroundColor: palette.bar, borderColor: palette.border }]}>
    <BarButton testKey="status" label={statusText} accessibilityLabel={`${labels.statusLabel}: ${statusText}`}
      icon={model.icons?.status} renderIcon={renderIcon} palette={palette} onPress={onStatus} />
    <BarButton testKey="score" label={scoreText} accessibilityLabel={`${labels.scoreLabel}: ${model.score != null ? scoreText : labels.unrated}`}
      icon={model.icons?.star} renderIcon={renderIcon} palette={palette} onPress={onRate} />
    {model.canIncrease ? <BarButton testKey="increase" primary label={model.progressText ? `${labels.plusOne} · ${model.progressText}` : labels.plusOne}
      accessibilityLabel={labels.plusOneLabel} icon={model.icons?.plus} renderIcon={renderIcon} palette={palette}
      disabled={busy} onPress={onIncrease} /> : <BarButton testKey="log" primary label={labels.title}
      icon={model.icons?.plus} renderIcon={renderIcon} palette={palette} onPress={onStatus} />}
  </View>;
}

const styles = StyleSheet.create({
  bar: { flexDirection: 'row', gap: 8, paddingHorizontal: 12, paddingVertical: 10, borderTopWidth: 1 },
  button: {
    flex: 1, minWidth: 0, minHeight: 46, borderRadius: 14, borderWidth: 1, flexDirection: 'row',
    alignItems: 'center', justifyContent: 'center', gap: 8, paddingHorizontal: 10,
  },
  icon: { width: 18, height: 18, alignItems: 'center', justifyContent: 'center' },
  label: { fontSize: 15, fontWeight: '600', flexShrink: 1 },
});
