import Vue from 'vue';
import App from './App.vue';
import './assets/main.css';
import { startPrefs } from './lib/prefs';

Vue.config.productionTip = false;

startPrefs(); // the theme must be on the page before anything is drawn

new Vue({ render: (h) => h(App) }).$mount('#app');
