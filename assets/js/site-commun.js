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
      if (v !== 'accepted') localStorage.removeItem('sdf_clicks');      // sans accord, l'ancien historique de clics est effacé
      if (!v) return null;
      if (!d) { localStorage.setItem(CLE + '-date', Date.now()); return v; }
      if (Date.now() - d > DUREE) { localStorage.removeItem(CLE); localStorage.removeItem(CLE + '-date'); localStorage.removeItem('sdf_clicks'); return null; }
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
    if (!fait) { window.gtag('js', new Date()); window.gtag('config', GA, { cookie_expires: 34128000, cookie_update: false }); }      // cookies gardés 13 mois au plus
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + GA;
    document.head.appendChild(s);
  }

  function arreter() {
    try { localStorage.removeItem('sdf_clicks'); } catch (e) {}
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
    if (v === 'accepted') { lancer(); return; }
    arreter();
    if (charge) location.reload();      // accord retiré : la page repart sans Google Analytics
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
    document.body.insertBefore(boite, document.body.firstChild);      // en premier au clavier, toujours affiché en bas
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

  /* Clics vers les magasins : même compteur que sur les fiches, pour toutes les autres pages. Aucun cookie, rien n'est gardé dans le navigateur. */
  var MAGASINS = { '104979': 'BSTN', '20964': 'Solebox', '122628': 'Snipes', '121522': 'Reebok', '86255': 'Salomon' };
  function clic(e) {
    try {
      if (e.type === 'auxclick' && e.button !== 1) return;
      var a = e.target.closest && e.target.closest('a[href]');
      if (!a || !/^https?:$/.test(a.protocol) || a.hostname === location.hostname) return;
      if (/(^|\.)(t\.me|tiktok\.com|instagram\.com|cnil\.fr|google\.com)$/.test(a.hostname)) return;
      var fiche = location.pathname.match(/\/sorties\/([^\/]+)\.html$/);
      if (fiche && a.matches('a.retailer, a.article__buy')) return;      // déjà compté par la fiche
      var carte = a.closest('article, li, [class*="card"]'), lien = carte && carte.querySelector('a[href*="sorties/"]');
      var id = fiche ? fiche[1] : lien ? lien.getAttribute('href').split('sorties/')[1].split('.html')[0] : 'page:' + location.pathname;
      var m = a.href.match(/[?&](?:awinmid|m)=(\d+)/);
      fetch('https://track.sneakerdropfr.fr/click', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, keepalive: true,
        body: JSON.stringify({ release_id: id, retailer: (/awin1\.com$/.test(a.hostname) && m && MAGASINS[m[1]]) || a.hostname.replace(/^www\./, ''), url: a.href, is_resell: false, is_raffle: false })
      }).catch(function () {});
    } catch (x) {}
  }
  document.addEventListener('click', clic, true);
  document.addEventListener('auxclick', clic, true);

  /* Pages vues : l'accueil et les fiches les comptent déjà, voici toutes les autres. Aucun cookie. */
  function page() {
    if (location.hostname !== 'sneakerdropfr.fr' || /^\/(index\.html)?$|^\/sorties\//.test(location.pathname)) return;
    fetch('https://track.sneakerdropfr.fr/pageview', { method: 'POST', headers: { 'Content-Type': 'application/json' }, keepalive: true, body: JSON.stringify({ page: location.pathname }) }).catch(function () {});
  }

  function debut() {
    page();
    var ancien = document.getElementById('cookie-banner');
    if (ancien) ancien.remove();
    var c = lire();
    if (c === 'accepted') lancer();
    else if (c === 'refused') arreter();
    else ouvrir();
    lienPied();
    var ici = document.querySelector('.sdf-menu a[aria-current]');
    if (ici) ici.parentNode.scrollLeft = ici.offsetLeft - ici.parentNode.offsetLeft - 16;      // la page ouverte reste visible dans le menu du téléphone
    signaler(document);
    new MutationObserver(function (ms) {
      ms.forEach(function (m) {
        Array.prototype.forEach.call(m.addedNodes, function (n) { if (n.nodeType === 1) signaler(n); });
      });
    }).observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', debut); else debut();
})();
