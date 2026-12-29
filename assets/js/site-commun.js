/* SneakerDrop FR — site-commun.js
   Mesure d'audience après accord seulement, bandeau cookies, liens affiliés signalés. */
(function () {
  if (window.__sdfCommun) return;
  window.__sdfCommun = true;
  var GA = 'G-1TQQ3RSJJV', CLE = 'cookie-consent', charge = false, boite = null;

  // Le choix est gardé 6 mois, puis la question est reposée. Un choix fait avant cette règle compte à partir d'aujourd'hui.
  var DUREE = 182 * 864e5;
  function lire() {
    try {
      var v = localStorage.getItem(CLE), d = +localStorage.getItem(CLE + '-date');
      if (!v) return null;
      if (!d) { localStorage.setItem(CLE + '-date', Date.now()); return v; }
      if (Date.now() - d > DUREE) { localStorage.removeItem(CLE); localStorage.removeItem(CLE + '-date'); return null; }
      return v;
    } catch (e) { return null; }
  }
  function ecrire(v) { try { localStorage.setItem(CLE, v); localStorage.setItem(CLE + '-date', Date.now()); } catch (e) {} }

  function lancer() {
    window['ga-disable-' + GA] = false;
    if (charge) return;
    charge = true;
    window.dataLayer = window.dataLayer || [];
    if (typeof window.gtag !== 'function') window.gtag = function () { window.dataLayer.push(arguments); };
    var fait = window.dataLayer.some(function (x) { return x && x[0] === 'config' && x[1] === GA; });
    if (!fait) { window.gtag('js', new Date()); window.gtag('config', GA); }
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + GA;
    document.head.appendChild(s);
  }

  function arreter() {
    window['ga-disable-' + GA] = true;
    document.cookie.split(';').forEach(function (c) {
      var n = c.split('=')[0].trim();
      if (!/^_ga/.test(n)) return;
      ['', '; domain=' + location.hostname, '; domain=.' + location.hostname.replace(/^www\./, '')].forEach(function (d) {
        document.cookie = n + '=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/' + d;
      });
    });
  }

  function choisir(v) {
    ecrire(v);
    if (boite) { boite.remove(); boite = null; }
    if (v === 'accepted') lancer(); else arreter();
  }

  function ouvrir() {
    if (boite) return;
    boite = document.createElement('div');
    boite.id = 'sdf-cookies';
    boite.setAttribute('role', 'region');
    boite.setAttribute('aria-label', 'Choix des cookies');
    boite.innerHTML = '<p>On aimerait mesurer l\'audience du site avec Google Analytics. <a href="/privacy.html">En savoir plus</a></p>' +
      '<div><button type="button" data-c="refused">Refuser</button><button type="button" data-c="accepted">Accepter</button></div>';
    boite.addEventListener('click', function (e) {
      var v = e.target.getAttribute && e.target.getAttribute('data-c');
      if (v) choisir(v);
    });
    document.body.appendChild(boite);
  }

  function lienPied() {
    var a = document.createElement('button');
    a.type = 'button';
    a.id = 'sdf-cookies-lien';
    a.textContent = 'Gérer les cookies';
    a.addEventListener('click', ouvrir);
    (document.querySelector('footer') || document.body).appendChild(a);
  }

  function signaler(racine) {
    var l = racine.querySelectorAll ? racine.querySelectorAll('a[href*="awin1.com"]') : [];
    var t = Array.prototype.slice.call(l);
    if (racine.matches && racine.matches('a[href*="awin1.com"]')) t.push(racine);
    t.forEach(function (a) {
      if (!/\bsponsored\b/.test(a.rel)) a.rel = (a.rel ? a.rel + ' ' : '') + 'sponsored';
    });
  }

  function debut() {
    var ancien = document.getElementById('cookie-banner');
    if (ancien) ancien.remove();
    var c = lire();
    if (c === 'accepted') lancer();
    else if (c === 'refused') arreter();
    else ouvrir();
    lienPied();
    signaler(document);
    new MutationObserver(function (ms) {
      ms.forEach(function (m) {
        Array.prototype.forEach.call(m.addedNodes, function (n) { if (n.nodeType === 1) signaler(n); });
      });
    }).observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', debut); else debut();
})();
