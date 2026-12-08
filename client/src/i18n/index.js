// Minimal i18n: the language comes from <html lang>, which the build sets from
// APP_LANG in deploy/.env (→ VUE_APP_LANG, normalized in vue.config.js) and the
// backend may override at runtime (APP_LANG of the Docker container).
import Vue from 'vue';
import messages from './messages';

const SUPPORTED = ['en', 'de'];
const requested = (
  (typeof document !== 'undefined' && document.documentElement.lang)
  || process.env.VUE_APP_LANG || ''
).trim().toLowerCase();

export const lang = SUPPORTED.includes(requested) ? requested : 'en';
export const locale = lang === 'de' ? 'de-DE' : 'en-GB';

// t('upload.of', { n: 3 }) - placeholders are written {name}. An entry may
// be { one, other } for plurals, picked by params.n.
export function t(key, params = {}) {
  const entry = messages[key];
  let text = entry ? entry[lang] : key;
  if (text && typeof text === 'object') text = params.n === 1 ? text.one : text.other;
  return String(text).replace(/\{(\w+)\}/g, (m, name) => (
    params[name] !== undefined ? params[name] : m
  ));
}

Vue.prototype.$t = t;

export function escapeHtml(value) {
  return String(value == null ? '' : value)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
