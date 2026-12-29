/* SneakerDrop FR — common.js
   GA4 + tracking partagé sur toutes les pages */

window.dataLayer = window.dataLayer || [];
function gtag(){dataLayer.push(arguments);}
gtag('js', new Date());
gtag('config', 'G-1TQQ3RSJJV', { cookie_expires: 34128000, cookie_update: false });      // cookies gardés 13 mois au plus

function trackBSTN(product) {
  if (typeof gtag !== 'undefined') {
    gtag('event', 'click_bstn', { event_category: 'outbound', event_label: product, value: 1 });
  }
  try {
    if (localStorage.getItem('cookie-consent') !== 'accepted') return;      // rien n'est gardé sans accord
    var clicks = JSON.parse(localStorage.getItem('sdf_clicks') || '{}');
    clicks[product] = (clicks[product] || 0) + 1;
    localStorage.setItem('sdf_clicks', JSON.stringify(clicks));
  } catch(e) {}
}

function trackTelegram(source) {
  if (typeof gtag !== 'undefined') {
    gtag('event', 'telegram_click', { event_category: 'engagement', event_label: source || 'unknown' });
  }
}

function trackOutbound(retailer, product) {
  if (typeof gtag !== 'undefined') {
    gtag('event', 'click_retailer', { event_category: 'outbound', event_label: retailer + ' | ' + product, value: 1 });
  }
}

/* ══ Dark Mode Toggle ══ */
(function(){
  var PREF_KEY = 'theme-pref';
  function applyTheme(dark){
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
    var bs = document.querySelectorAll('#theme-toggle,#theme-toggle-fab,#theme-toggle-footer,#theme-toggle-btn');
    for(var i = 0; i < bs.length; i++) bs[i].textContent = dark ? '☀️' : '🌙';
  }
  function initTheme(){
    var btn = document.getElementById('theme-toggle');
    var stored = localStorage.getItem(PREF_KEY);
    var prefersDark = stored !== null ? stored === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches;
    applyTheme(prefersDark);
  }
  // Un seul gestionnaire pour tout le site : intercepté avant les anciens scripts des pages,
  // sinon deux bascules s'annulent (le mode nuit s'active puis se désactive aussitôt).
  if(!window.__sdfThemeBound){
    window.__sdfThemeBound = true;
    document.addEventListener('click', function(e){
      var t = e.target && e.target.closest ? e.target.closest('#theme-toggle,#theme-toggle-fab,#theme-toggle-footer,#theme-toggle-btn') : null;
      if(!t) return;
      e.stopPropagation();
      e.preventDefault();
      var next = document.documentElement.getAttribute('data-theme') !== 'dark';
      applyTheme(next);
      try { localStorage.setItem(PREF_KEY, next ? 'dark' : 'light'); } catch(err) {}
    }, true);
  }
  // Anti-flash : appliquer tout de suite
  try { var _s = localStorage.getItem(PREF_KEY); if(_s === 'dark' || (_s === null && window.matchMedia('(prefers-color-scheme: dark)').matches)) document.documentElement.setAttribute('data-theme','dark'); } catch(e) {}
  if(document.readyState === 'loading'){
    document.addEventListener('DOMContentLoaded', initTheme);
  } else {
    initTheme();
  }
})();
