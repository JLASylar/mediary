// Locale helpers for the statistics components.
//
// The statistics cache stores weekday, month and hour labels in English
// ("Mon", "Dec", "12am") whatever language the page is shown in, so they are
// localized here with Intl at render time. English pages keep the cached
// labels unchanged.

const WEEKDAY_SHORT = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const WEEKDAY_LONG = [
  'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday',
];
const MONTH_SHORT = [
  'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
];
const HOUR_LABEL = /^(\d{1,2})\s?(am|pm)$/i;

/** The page language (web: <html lang>), or undefined for the device default. */
export function statisticsLocale() {
  if (typeof document === 'undefined') return undefined;
  return document.documentElement?.lang || undefined;
}

function isEnglish(locale) {
  return !locale || /^en\b/i.test(locale);
}

function formatter(locale, options) {
  try {
    return new Intl.DateTimeFormat(locale, { ...options, timeZone: 'UTC' });
  } catch (error) {
    return null;
  }
}

// 2024-01-01 is a Monday, so day index 0 is Monday.
function weekdayDate(index) {
  return new Date(Date.UTC(2024, 0, 1 + index));
}

function weekdayName(index, width, fallback) {
  const locale = statisticsLocale();
  if (index < 0 || isEnglish(locale)) return fallback;
  const format = formatter(locale, { weekday: width });
  return format ? format.format(weekdayDate(index)) : fallback;
}

/** "Mon" -> the short weekday name in the page language. */
export function localizeWeekdayShort(label) {
  return weekdayName(WEEKDAY_SHORT.indexOf(label), 'short', label);
}

/** "Monday" -> the full weekday name in the page language. */
export function localizeWeekdayLong(label) {
  return weekdayName(WEEKDAY_LONG.indexOf(label), 'long', label);
}

/** "Dec" -> the short month name in the page language. */
export function localizeMonthShort(label) {
  const index = MONTH_SHORT.indexOf(label);
  const locale = statisticsLocale();
  if (index < 0 || isEnglish(locale)) return label;
  const format = formatter(locale, { month: 'short' });
  return format ? format.format(new Date(Date.UTC(2024, index, 1))) : label;
}

/** Month number 0-11 -> the short month name in the page language. */
export function monthShortName(index) {
  return localizeMonthShort(MONTH_SHORT[index]);
}

/** "12am" / "6 PM" -> the hour in the page language's own clock. */
export function localizeHourLabel(label) {
  const match = HOUR_LABEL.exec(String(label));
  const locale = statisticsLocale();
  if (!match || isEnglish(locale)) return label;
  const hour = (Number(match[1]) % 12) + (match[2].toLowerCase() === 'pm' ? 12 : 0);
  const format = formatter(locale, { hour: 'numeric' });
  return format ? format.format(new Date(Date.UTC(2024, 0, 1, hour))) : label;
}

/** Localize one cached chart axis label: a weekday, a month or an hour. */
export function localizeAxisLabel(label) {
  if (typeof label !== 'string') return label;
  if (WEEKDAY_SHORT.includes(label)) return localizeWeekdayShort(label);
  if (MONTH_SHORT.includes(label)) return localizeMonthShort(label);
  if (WEEKDAY_LONG.includes(label)) return localizeWeekdayLong(label);
  return localizeHourLabel(label);
}
