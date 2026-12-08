// App name shown in the browser tab, the navbar and when installed as a PWA.
// Set APP_NAME in deploy/.env (or VUE_APP_NAME in client/.env.local).
process.env.VUE_APP_NAME = process.env.VUE_APP_NAME || 'Audiobox Connect';
// Language of the user interface: APP_LANG in deploy/.env (or VUE_APP_LANG in
// client/.env.local), 'en' or 'de'. Anything else falls back to 'en'.
const appLang = (process.env.VUE_APP_LANG || '').trim().toLowerCase();
process.env.VUE_APP_LANG = ['en', 'de'].includes(appLang) ? appLang : 'en';

module.exports = {
  pwa: {
    name: process.env.VUE_APP_NAME,
    themeColor: '#343a40',
    msTileColor: '#343a40',
    appleMobileWebAppCapable: 'yes',
    appleMobileWebAppStatusBarStyle: 'black-translucent',
    iconPaths: {
      favicon32: 'img/icons/favicon-32x32.png',
      favicon16: 'img/icons/favicon-16x16.png',
      appleTouchIcon: 'img/icons/apple-touch-icon.png',
      maskIcon: null,
      msTileImage: null,
    },
    workboxOptions: {
      // Only precache the built app shell (JS/CSS/HTML/icons); API
      // responses and audio/cover files are runtime-fetched and must
      // never be cached, so listeners/covers stay live and storage
      // doesn't balloon with audio data.
      exclude: [/\.map$/, /^assets\//],
    },
  },
};
