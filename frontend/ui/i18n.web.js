/** Web message adapter: Django's JavaScript catalog (jsi18n) installs a global
 * gettext on every page. Shared components call t()/tf() with the English
 * message; the msgids live in the djangojs catalogs.
 */
export function t(message) {
  return typeof globalThis.gettext === 'function' ? globalThis.gettext(message) : message;
}

/** Translate, then fill %(name)s placeholders (Django's named interpolation). */
export function tf(message, values = {}) {
  return t(message).replace(/%\((\w+)\)s/g, (match, key) => (key in values ? String(values[key]) : match));
}

/** Plural-aware translate (Django's ngettext), then fill %(name)s placeholders. */
export function tn(singular, plural, count, values = {}) {
  const message = typeof globalThis.ngettext === 'function'
    ? globalThis.ngettext(singular, plural, count)
    : (count === 1 ? singular : plural);
  return message.replace(/%\((\w+)\)s/g, (match, key) => (key in values ? String(values[key]) : match));
}

/** Translate with a message context (Django's pgettext): the same English
 * text can read differently per context, e.g. a status for a game or a book.
 */
export function tp(context, message) {
  return typeof globalThis.pgettext === 'function' ? globalThis.pgettext(context, message) : message;
}
