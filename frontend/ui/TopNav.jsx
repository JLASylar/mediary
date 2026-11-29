import React from 'react';
import { Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

// Mediary shell: a slim floating top bar (desktop), a compact bar plus a bottom
// tab bar (phone), and the menus they open. Presentation only: the platform
// adapter supplies links (`linkProps`), colours, icons, the open menu and the
// condensed state. Web-only polish (backdrop blur, fixed positioning, the
// condense transition) hangs off the `dataSet` hooks in `topnav.css`; native
// renders the same structure on solid surfaces.

const defaultPalette = {
  page: '#0e0f13',
  bar: 'rgba(14, 15, 19, 0.72)',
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

const DISPLAY_FONT = 'Oswald, "Noto Sans SC", sans-serif';

function NavIcon({ spec, renderIcon, color, size = 18 }) {
  if (!spec || !renderIcon) return null;
  return <View aria-hidden style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}>
    {renderIcon(spec, { color, size })}
  </View>;
}

function Wordmark({ model, linkProps, palette, compact }) {
  return <Pressable {...linkProps(model.homeHref)} accessibilityRole="link"
    accessibilityLabel={model.wordmark} dataSet={{ topnavWordmark: '1' }}
    style={({ focused }) => [styles.wordmark, focused && palette.focusStyle]}>
    <View style={styles.wordmarkRow}>
      {model.mark ? <Image source={{ uri: model.mark }} accessibilityIgnoresInvertColors
        style={compact ? styles.markCompact : styles.mark} resizeMode="contain" /> : null}
      <Text style={[styles.wordmarkText, compact && styles.wordmarkCompact, { color: palette.text }]}>
        {String(model.wordmark || '').toUpperCase()}
      </Text>
    </View>
  </Pressable>;
}

function Tab({ item, palette, linkProps, onPress, expanded, renderIcon, chevron }) {
  const link = onPress ? {} : linkProps(item.href);
  return <Pressable {...link} accessibilityRole={onPress ? 'button' : 'link'}
    aria-current={!onPress && item.active ? 'page' : undefined}
    aria-expanded={onPress ? Boolean(expanded) : undefined}
    aria-haspopup={onPress ? 'menu' : undefined}
    onPress={onPress} dataSet={{ topnavTab: item.key, active: item.active ? '1' : '0' }}
    style={({ hovered, focused }) => [styles.tab, {
      backgroundColor: item.active || expanded ? palette.hover : hovered ? palette.hover : 'transparent',
    }, focused && palette.focusStyle]}>
    <Text numberOfLines={1} style={[styles.tabText, { color: item.active || expanded ? palette.text : palette.textMuted }]}>
      {item.label}
    </Text>
    {onPress ? <NavIcon spec={chevron} renderIcon={renderIcon} color={palette.textMuted} size={14} /> : null}
    {item.active ? <View aria-hidden style={[styles.tabDot, { backgroundColor: palette.accent }]} /> : null}
  </Pressable>;
}

function MenuRow({ entry, palette, linkProps, renderIcon, onPress, onNavigate, nested, accent }) {
  const link = onPress ? {} : linkProps(entry.href);
  return <Pressable {...link} accessibilityRole={onPress ? 'button' : 'menuitem'}
    aria-current={entry.active ? 'page' : undefined}
    onPress={onPress || onNavigate}
    style={({ hovered, focused }) => [styles.menuRow, nested && styles.menuRowNested, {
      backgroundColor: entry.active ? palette.hover : hovered ? palette.hover : 'transparent',
      borderRadius: palette.radius - 2,
    }, focused && palette.focusStyle]}>
    {nested ? <View aria-hidden style={[styles.nestLine, { backgroundColor: palette.border }]} />
      : <NavIcon spec={entry.icon} renderIcon={renderIcon} color={entry.active || accent ? palette.accent : palette.textMuted} />}
    <Text numberOfLines={1} style={[styles.menuText, nested && styles.menuTextNested, {
      color: entry.active ? palette.text : nested ? palette.textMuted : palette.text,
    }]}>{entry.label}</Text>
    {entry.active ? <View aria-hidden style={[styles.rowDot, { backgroundColor: palette.accent }]} /> : null}
  </Pressable>;
}

function MenuList({ items, palette, linkProps, renderIcon, onNavigate }) {
  return items.map(entry => <React.Fragment key={entry.key || entry.href}>
    <MenuRow entry={entry} palette={palette} linkProps={linkProps} renderIcon={renderIcon} onNavigate={onNavigate} />
    {(entry.views || []).map(view => <MenuRow key={view.href} entry={view} nested palette={palette}
      linkProps={linkProps} renderIcon={renderIcon} onNavigate={onNavigate} />)}
  </React.Fragment>);
}

function AccountItems({ model, palette, linkProps, renderIcon, onLogout, onToggleTheme, onNavigate }) {
  const { account, labels, icons } = model;
  return <React.Fragment>
    {account.items.map(entry => <MenuRow key={entry.key} entry={entry} palette={palette}
      linkProps={linkProps} renderIcon={renderIcon} onNavigate={onNavigate} />)}
    {account.themeToggle ? <MenuRow entry={{ label: labels.toggleTheme, icon: icons.theme }} palette={palette}
      linkProps={linkProps} renderIcon={renderIcon} onPress={onToggleTheme} /> : null}
    <View style={[styles.divider, { backgroundColor: palette.border }]} />
    <MenuRow entry={{ label: labels.logout, icon: account.logoutIcon }} palette={palette}
      linkProps={linkProps} renderIcon={renderIcon} onPress={onLogout} />
  </React.Fragment>;
}

// A dropdown under a top-bar trigger. `panelRef` lets the web adapter animate it in.
function Popover({ children, palette, align = 'left', panelRef, label, wide }) {
  return <View ref={panelRef} accessibilityRole="menu" aria-label={label} dataSet={{ topnavMenu: '1' }}
    style={[styles.popover, wide && styles.popoverWide, align === 'right' ? styles.popoverRight : styles.popoverLeft, {
      backgroundColor: palette.surface, borderColor: palette.border, borderRadius: palette.radius + 4,
    }]}>
    <ScrollView style={styles.popoverScroll} contentContainerStyle={styles.popoverContent}>{children}</ScrollView>
  </View>;
}

function SearchPill({ model, palette, renderIcon, onOpenSearch, compact, shortcut }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={model.labels.search}
    aria-keyshortcuts="Control+K Meta+K /" onPress={onOpenSearch} dataSet={{ topnavSearch: '1' }}
    style={({ hovered, focused }) => [compact ? styles.searchIcon : styles.searchPill, {
      backgroundColor: hovered ? palette.hover : compact ? 'transparent' : 'rgba(245, 241, 232, 0.05)',
      borderColor: compact ? 'transparent' : palette.border,
    }, focused && palette.focusStyle]}>
    <NavIcon spec={model.icons.search} renderIcon={renderIcon} color={palette.textMuted} />
    {compact ? null : <React.Fragment>
      <Text numberOfLines={1} dataSet={{ topnavSearchHint: '1' }} style={[styles.searchText, { color: palette.textMuted }]}>
        {model.labels.searchHint}
      </Text>
      {shortcut ? <Text dataSet={{ topnavKbd: '1' }} style={[styles.kbd, { color: palette.textMuted, borderColor: palette.border }]}>{shortcut}</Text> : null}
    </React.Fragment>}
  </Pressable>;
}

// 「记一笔」: the quick log entry (Mediary P5). Shown only when the adapter wires it.
function QuickLogButton({ model, palette, renderIcon, onQuickLog }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={model.labels.quickLog} aria-haspopup="dialog"
    onPress={onQuickLog} dataSet={{ topnavQuicklog: '1' }}
    style={({ hovered, focused }) => [styles.quickLog, {
      backgroundColor: hovered ? palette.accent : 'transparent', borderColor: palette.accent,
    }, focused && palette.focusStyle]}>
    {({ hovered }) => <React.Fragment>
      <NavIcon spec={model.icons.plus} renderIcon={renderIcon} color={hovered ? palette.accentContrast : palette.accent} size={16} />
      <Text numberOfLines={1} style={[styles.quickLogText, { color: hovered ? palette.accentContrast : palette.accent }]}>{model.labels.quickLog}</Text>
    </React.Fragment>}
  </Pressable>;
}

export function TopNav({
  model,
  compact = false,
  condensed = false,
  openMenu = null,
  shortcut = 'Ctrl K',
  palette: paletteOverrides,
  renderIcon,
  linkProps = () => ({}),
  onToggleMenu,
  onNavigate,
  onOpenSearch,
  onLogout,
  onToggleTheme,
  onQuickLog,
  panelRef,
}) {
  const palette = { ...defaultPalette, ...paletteOverrides };
  const { labels, icons, account } = model;
  const menuProps = { palette, linkProps, renderIcon, onNavigate };
  return <View accessibilityRole="banner" dataSet={{ topnav: 'bar', condensed: condensed ? '1' : '0', compact: compact ? '1' : '0' }}
    style={[styles.bar, compact && styles.barCompact, {
      backgroundColor: palette.bar, borderColor: palette.border,
      borderRadius: compact ? 0 : palette.radius + 8,
    }]}>
    <Wordmark model={model} linkProps={linkProps} palette={palette} compact={compact} />
    {compact ? <View style={styles.spacer} /> : <View accessibilityRole="navigation" aria-label={labels.navigation} style={styles.tabs}>
      {model.sections.map(item => <View key={item.key} style={styles.anchor}>
        <Tab item={item} palette={palette} linkProps={linkProps} renderIcon={renderIcon} chevron={icons.chevron}
          expanded={openMenu === item.key}
          onPress={item.menu ? () => onToggleMenu?.(item.key) : undefined} />
        {item.menu && openMenu === item.key ? <Popover palette={palette} panelRef={panelRef} label={item.label} wide>
          <Text style={[styles.menuHeading, { color: palette.textMuted }]}>{labels.mediaTypes}</Text>
          <MenuList items={item.menu} {...menuProps} />
        </Popover> : null}
      </View>)}
      <View style={styles.anchor}>
        <Tab item={model.more} palette={palette} linkProps={linkProps} renderIcon={renderIcon} chevron={icons.chevron}
          expanded={openMenu === 'more'} onPress={() => onToggleMenu?.('more')} />
        {openMenu === 'more' ? <Popover palette={palette} panelRef={panelRef} label={model.more.label}>
          <MenuList items={model.more.menu} {...menuProps} />
        </Popover> : null}
      </View>
    </View>}
    <View style={styles.right}>
      {!compact && onQuickLog && model.icons.plus ? <QuickLogButton model={model} palette={palette} renderIcon={renderIcon} onQuickLog={onQuickLog} /> : null}
      <SearchPill model={model} palette={palette} renderIcon={renderIcon} onOpenSearch={onOpenSearch}
        compact={compact} shortcut={shortcut} />
      {compact ? null : <View style={styles.anchor}>
        <Pressable accessibilityRole="button" accessibilityLabel={labels.account}
          aria-expanded={openMenu === 'account'} aria-haspopup="menu" onPress={() => onToggleMenu?.('account')}
          style={({ hovered, focused }) => [styles.avatar, {
            backgroundColor: palette.surfaceStrong,
            borderColor: account.active || openMenu === 'account' ? palette.accent : hovered ? palette.textMuted : palette.border,
          }, focused && palette.focusStyle]}>
          <Text style={[styles.avatarText, { color: palette.text }]}>{account.initial}</Text>
        </Pressable>
        {openMenu === 'account' ? <Popover palette={palette} panelRef={panelRef} label={labels.account} align="right">
          {account.name ? <Text numberOfLines={1} style={[styles.accountName, { color: palette.text }]}>{account.name}</Text> : null}
          <AccountItems model={model} palette={palette} linkProps={linkProps} renderIcon={renderIcon}
            onLogout={onLogout} onToggleTheme={onToggleTheme} onNavigate={onNavigate} />
        </Popover> : null}
      </View>}
    </View>
  </View>;
}

// Phone: 首页 / 库 / 搜索 / 统计 / 我的. Library and Me open a bottom sheet.
export function TabBar({ model, openMenu, palette: paletteOverrides, renderIcon, linkProps = () => ({}), onToggleMenu, onOpenSearch, onQuickLog }) {
  const palette = { ...defaultPalette, ...paletteOverrides };
  const { labels, icons } = model;
  const home = model.sections.find(item => item.key === 'home') || model.sections[0];
  const library = model.sections.find(item => item.key === 'library');
  const stats = model.sections.find(item => item.key === 'statistics');
  const meActive = model.account.active || model.more.active
    || model.sections.some(item => !['home', 'library', 'statistics'].includes(item.key) && item.active);
  const tabs = [
    { key: 'home', label: home.label, icon: icons.home, active: !openMenu && home.active, href: home.href },
    { key: 'library', label: labels.library, icon: library?.icon, active: openMenu === 'library' || (!openMenu && library?.active), menu: true },
    // With quick log wired, the middle slot is the raised 「记一笔」 button; search stays in the top bar.
    onQuickLog && icons.plus
      ? { key: 'quicklog', label: labels.quickLogShort || labels.quickLog, icon: icons.plus, action: onQuickLog, raised: true }
      : { key: 'search', label: labels.search, icon: icons.search, action: onOpenSearch },
    { key: 'statistics', label: labels.statistics, icon: icons.stats, active: !openMenu && stats?.active, href: stats?.href },
    { key: 'me', label: labels.me, icon: icons.user, active: openMenu === 'me' || (!openMenu && meActive), menu: true },
  ];
  return <View accessibilityRole="navigation" aria-label={labels.navigation} dataSet={{ topnav: 'tabbar' }}
    style={[styles.tabbar, { backgroundColor: palette.bar, borderColor: palette.border }]}>
    {tabs.map(tab => {
      const press = tab.menu ? () => onToggleMenu?.(tab.key) : tab.action;
      const link = tab.href && !press ? linkProps(tab.href) : {};
      return <Pressable key={tab.key} {...link} accessibilityRole={press ? 'button' : 'link'}
        aria-current={tab.href && tab.active ? 'page' : undefined}
        aria-expanded={tab.menu ? openMenu === tab.key : undefined}
        onPress={press} dataSet={{ topnavTabbarItem: tab.key }}
        aria-haspopup={tab.raised ? 'dialog' : undefined}
        style={({ focused }) => [styles.tabbarItem, focused && palette.focusStyle]}>
        {tab.active ? <View aria-hidden dataSet={{ topnavTabbarMark: '1' }} style={[styles.tabbarMark, { backgroundColor: palette.accent }]} /> : null}
        {tab.raised ? <View dataSet={{ topnavTabbarRaised: '1' }} style={[styles.tabbarRaised, { backgroundColor: palette.accent, borderColor: palette.page }]}>
          <NavIcon spec={tab.icon} renderIcon={renderIcon} color={palette.accentContrast} size={22} />
        </View> : <NavIcon spec={tab.icon} renderIcon={renderIcon} color={tab.active ? palette.accent : palette.textMuted} size={22} />}
        <Text numberOfLines={1} style={[styles.tabbarText, { color: tab.raised ? palette.accent : tab.active ? palette.text : palette.textMuted }]}>{tab.label}</Text>
      </Pressable>;
    })}
  </View>;
}

// Phone bottom sheet for 库 (media types) and 我的 (everything else).
export function NavSheet({ model, kind, palette: paletteOverrides, renderIcon, linkProps = () => ({}), onClose, onNavigate, onLogout, onToggleTheme, panelRef }) {
  const palette = { ...defaultPalette, ...paletteOverrides };
  const { labels } = model;
  const menuProps = { palette, linkProps, renderIcon, onNavigate };
  const library = model.sections.find(item => item.key === 'library');
  const extras = model.sections.filter(item => !['home', 'library', 'statistics'].includes(item.key));
  return <View dataSet={{ topnav: 'sheet-layer' }} style={styles.sheetLayer}>
    <Pressable accessibilityRole="button" accessibilityLabel={labels.close} onPress={onClose}
      dataSet={{ topnav: 'scrim' }} style={styles.scrim} />
    <View ref={panelRef} accessibilityRole="menu" aria-label={kind === 'library' ? labels.library : labels.me}
      dataSet={{ topnav: 'sheet' }}
      style={[styles.sheet, { backgroundColor: palette.surface, borderColor: palette.border }]}>
      <View aria-hidden style={[styles.grabber, { backgroundColor: palette.border }]} />
      <Text style={[styles.sheetTitle, { color: palette.text }]}>{kind === 'library' ? labels.library : (model.account.name || labels.me)}</Text>
      <ScrollView style={styles.sheetScroll} contentContainerStyle={styles.popoverContent}>
        {kind === 'library'
          ? <MenuList items={library?.menu || []} {...menuProps} />
          : <React.Fragment>
            <MenuList items={[...extras, ...model.more.menu]} {...menuProps} />
            <View style={[styles.divider, { backgroundColor: palette.border }]} />
            <AccountItems model={model} palette={palette} linkProps={linkProps} renderIcon={renderIcon}
              onLogout={onLogout} onToggleTheme={onToggleTheme} onNavigate={onNavigate} />
          </React.Fragment>}
      </ScrollView>
    </View>
  </View>;
}

const styles = StyleSheet.create({
  bar: {
    flexDirection: 'row', alignItems: 'center', height: 56, paddingLeft: 22, paddingRight: 8,
    borderWidth: 1, gap: 18,
  },
  barCompact: { height: 56, paddingLeft: 16, paddingRight: 6, borderWidth: 0, borderBottomWidth: 1 },
  wordmark: { paddingVertical: 6, borderRadius: 6 },
  wordmarkRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  mark: { width: 22, height: 29 },
  markCompact: { width: 20, height: 26 },
  wordmarkText: { fontFamily: DISPLAY_FONT, fontWeight: '700', fontSize: 19, letterSpacing: 6.5 },
  wordmarkCompact: { fontSize: 17, letterSpacing: 5 },
  spacer: { flex: 1 },
  tabs: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: 2, minWidth: 0 },
  anchor: { position: 'relative' },
  tab: { flexDirection: 'row', alignItems: 'center', gap: 4, height: 36, paddingHorizontal: 13, borderRadius: 999 },
  tabText: { fontSize: 14, fontWeight: '500' },
  tabDot: { position: 'absolute', bottom: 3, left: '50%', marginLeft: -2, width: 4, height: 4, borderRadius: 2 },
  right: { flexDirection: 'row', alignItems: 'center', gap: 8, marginLeft: 'auto' },
  searchPill: {
    flexDirection: 'row', alignItems: 'center', gap: 10, height: 40, paddingLeft: 14, paddingRight: 8,
    borderRadius: 999, borderWidth: 1, minWidth: 220,
  },
  searchIcon: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', borderWidth: 1 },
  searchText: { flex: 1, fontSize: 13 },
  kbd: { fontFamily: DISPLAY_FONT, fontSize: 11, letterSpacing: 0.8, paddingHorizontal: 6, paddingVertical: 3, borderWidth: 1, borderRadius: 5 },
  avatar: { width: 40, height: 40, borderRadius: 20, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  avatarText: { fontFamily: DISPLAY_FONT, fontSize: 16, fontWeight: '600' },
  popover: {
    position: 'absolute', top: 46, minWidth: 220, maxWidth: 320, borderWidth: 1, overflow: 'hidden',
    shadowColor: '#000', shadowOpacity: 0.55, shadowRadius: 40, shadowOffset: { width: 0, height: 24 },
  },
  popoverWide: { minWidth: 260 },
  popoverLeft: { left: 0 },
  popoverRight: { right: 0 },
  popoverScroll: { maxHeight: 560 },
  popoverContent: { padding: 6 },
  menuHeading: { fontFamily: DISPLAY_FONT, fontSize: 11, letterSpacing: 2.4, paddingHorizontal: 12, paddingTop: 8, paddingBottom: 6 },
  menuRow: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 40, paddingHorizontal: 12, paddingVertical: 8 },
  menuRowNested: { minHeight: 34, paddingVertical: 6, paddingLeft: 21 },
  nestLine: { width: 1, alignSelf: 'stretch', marginRight: 6 },
  menuText: { flex: 1, fontSize: 14 },
  menuTextNested: { fontSize: 13 },
  rowDot: { width: 6, height: 6, borderRadius: 3 },
  divider: { height: 1, marginVertical: 6, marginHorizontal: 8 },
  accountName: { fontWeight: '600', fontSize: 14, paddingHorizontal: 12, paddingTop: 8, paddingBottom: 6 },
  tabbar: { flexDirection: 'row', borderTopWidth: 1 },
  tabbarItem: { flex: 1, minHeight: 58, alignItems: 'center', justifyContent: 'center', gap: 3, position: 'relative' },
  tabbarMark: { position: 'absolute', top: 0, width: 24, height: 2, borderRadius: 1 },
  tabbarText: { fontSize: 11 },
  tabbarRaised: { width: 46, height: 46, borderRadius: 23, marginTop: -22, borderWidth: 4, alignItems: 'center', justifyContent: 'center' },
  quickLog: { flexDirection: 'row', alignItems: 'center', gap: 6, height: 40, paddingLeft: 12, paddingRight: 14, borderRadius: 999, borderWidth: 1 },
  quickLogText: { fontSize: 13, fontWeight: '600' },
  sheetLayer: { position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, justifyContent: 'flex-end' },
  scrim: { position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: 'rgba(0, 0, 0, 0.55)' },
  sheet: { borderTopLeftRadius: 20, borderTopRightRadius: 20, borderWidth: 1, borderBottomWidth: 0, paddingTop: 8, maxHeight: '78%' },
  grabber: { alignSelf: 'center', width: 36, height: 4, borderRadius: 2, marginBottom: 8 },
  sheetTitle: { fontFamily: DISPLAY_FONT, fontSize: 18, fontWeight: '600', letterSpacing: 1, paddingHorizontal: 18, paddingBottom: 6 },
  sheetScroll: { flexGrow: 0 },
});
