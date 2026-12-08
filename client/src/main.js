import 'bootstrap/dist/css/bootstrap.css';
import Vue from 'vue';
import App from './App.vue';
import router from './router';
import './i18n';
import './registerServiceWorker';
import startWebMcp from './webmcp';

Vue.config.productionTip = false;

new Vue({
  router,
  render: (h) => h(App),
}).$mount('#app');

// Steuerung durch KI-Agenten (WebMCP) und ein einbettendes Dashboard (iframe)
startWebMcp();
