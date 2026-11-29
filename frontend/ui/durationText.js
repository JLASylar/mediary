// A plain module (no platform adapter import): it reads Django's jsi18n
// `pgettext` global so the browser shares the server's "duration" messages.
// Without it (native apps, Node tests) durations stay as the formatter wrote them.
function t(message) {
  return typeof globalThis.pgettext === 'function' ? globalThis.pgettext('duration', message) : message;
}

// The unit letters of a formatted duration ("1h 44m", "151h 06min"), one
// message per spelling the formatters emit. This is the only place the
// browser translates them; the server's twin is app/detail_i18n.py.
const UNIT_MESSAGES = {
  mo: '%(count)smo',
  d: '%(count)sd',
  h: '%(count)sh',
  min: '%(count)smin',
  m: '%(count)sm',
  s: '%(count)ss',
};
const DURATION = /^\s*(?:\d[\d,]*\s?(?:mo|min|d|h|m|s)\s*)+$/;
const PART = /(\d[\d,]*)\s?(mo|min|d|h|m|s)/g;

/** Show a formatted duration in the active language.
 *
 * Text that is not purely a duration is returned unchanged, and so is a unit
 * the active language has no message for (English keeps "06min" as formatted).
 */
export function localizeDuration(value) {
  const text = value === null || value === undefined ? '' : String(value);
  if (!DURATION.test(text)) return value;
  const parts = [];
  for (const [token, number, unit] of text.matchAll(PART)) {
    const message = t(UNIT_MESSAGES[unit]);
    if (message === UNIT_MESSAGES[unit]) {
      parts.push(token);
    } else {
      const count = number.includes(',') ? number : String(Number(number));
      parts.push(message.replace('%(count)s', count));
    }
  }
  return parts.join(' ');
}
