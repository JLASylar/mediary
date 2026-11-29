/** Native message adapter: the apps have no Django catalog yet, so messages
 * stay in English. Same API as i18n.web.js.
 */
export function t(message) {
  return message;
}

/** Fill %(name)s placeholders (Django's named interpolation). */
export function tf(message, values = {}) {
  return message.replace(/%\((\w+)\)s/g, (match, key) => (key in values ? String(values[key]) : match));
}

/** English plural choice, then fill %(name)s placeholders. */
export function tn(singular, plural, count, values = {}) {
  return (count === 1 ? singular : plural)
    .replace(/%\((\w+)\)s/g, (match, key) => (key in values ? String(values[key]) : match));
}

/** Same API as the web adapter's contextual translate; English stays as it is. */
export function tp(context, message) {
  return message;
}
