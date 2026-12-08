/* eslint-disable no-console */

import { register } from 'register-service-worker';
import { setWaitingWorker } from './store/updateStore';
import playerState from './store/playerStore';

const UPDATE_CHECK_INTERVAL_MS = 60 * 1000;

if (process.env.NODE_ENV === 'production') {
  register(`${process.env.BASE_URL}service-worker.js`, {
    ready() {
      console.log('App is being served from cache by a service worker.');
    },
    registered(registration) {
      console.log('Service worker has been registered.');
      // register-service-worker only re-checks for updates on the initial
      // load - poll explicitly so a tab left open for a while still notices
      // a new deploy without the user having to close and reopen the app.
      setInterval(() => {
        registration.update();
      }, UPDATE_CHECK_INTERVAL_MS);
    },
    cached() {
      console.log('Content has been cached for offline use.');
    },
    updatefound() {
      console.log('New content is downloading.');
    },
    updated(registration) {
      console.log('New content is available; please refresh.');
      // Embedded in a dashboard (iframe, no one taps the banner there):
      // take the update right away - unless something is playing. Otherwise the
      // dashboard's voice assistant would talk to an old build without WebMCP.
      if (window.parent !== window && !playerState.audiobookId && registration.waiting) {
        navigator.serviceWorker.addEventListener('controllerchange', () => window.location.reload());
        registration.waiting.postMessage({ type: 'SKIP_WAITING' });
        setTimeout(() => window.location.reload(), 1500);
        return;
      }
      setWaitingWorker(registration.waiting);
    },
    offline() {
      console.log('No internet connection found. App is running in offline mode.');
    },
    error(error) {
      console.error('Error during service worker registration:', error);
    },
  });
}
