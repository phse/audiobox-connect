import Vue from 'vue';
import Router from 'vue-router';
import Library from './components/Library.vue';
import MyTonie from './components/MyTonie.vue';
import navState from './store/navigationStore';

Vue.use(Router);

const router = new Router({
  mode: 'history',
  base: process.env.BASE_URL,
  scrollBehavior(to, from, savedPosition) {
    // savedPosition is only set for real back/forward navigation (browser
    // buttons, router.back()/go()) - restore the scroll position from
    // before in that case, otherwise (e.g. clicking into a collection)
    // start at the top of the new view.
    return savedPosition || { x: 0, y: 0 };
  },
  routes: [
    {
      path: '/',
      name: 'collections',
      component: Library,
    },
    {
      path: '/collection/:collection',
      name: 'collection',
      component: Library,
    },
    {
      path: '/search',
      name: 'search',
      component: Library,
    },
    {
      path: '/mytonie',
      name: 'mytonie',
      component: MyTonie,
    },
  ],
});

router.beforeEach((to, from, next) => {
  if (from.name) navState.hasInAppHistory = true;
  next();
});

export default router;
