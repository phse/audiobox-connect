import Vue from 'vue';

// register-service-worker's updated() hook (see ../registerServiceWorker.js)
// fires once a new service worker has installed and is sitting in "waiting"
// state - the browser won't hand it control on its own until every tab
// running the old version is closed, which for an installed PWA can mean
// "never" (see UpdateBanner.vue, which lets the user trigger it instead).
const state = Vue.observable({
  waitingWorker: null,
});

export default state;

export function setWaitingWorker(worker) {
  state.waitingWorker = worker;
}
