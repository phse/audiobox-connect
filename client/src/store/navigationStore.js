// Whether at least one in-app (client-side) navigation has happened yet in
// this session. router.back() only lands back inside the app if the current
// route was itself reached via such a navigation - a direct/deep link load
// (e.g. someone opening a shared collection URL in a fresh tab) has no prior
// in-app history, and back() would leave the app entirely. See goHome() in
// Library.vue, which falls back to router.push() while this is still false.
const state = {
  hasInAppHistory: false,
};

export default state;
