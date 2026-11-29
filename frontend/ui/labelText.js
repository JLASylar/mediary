import { t } from './i18n';

/** Translate a component's table of default English labels.
 *
 * Call it while rendering, not at module load: the web catalog (Django's
 * jsi18n) may load after the bundle. Labels the server or an adapter passes
 * are already translated and are spread over the result unchanged.
 */
export function translateLabels(defaults) {
  const labels = {};
  for (const [key, value] of Object.entries(defaults)) {
    labels[key] = typeof value === 'string' ? t(value) : value;
  }
  return labels;
}
