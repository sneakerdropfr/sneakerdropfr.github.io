window.SDF_MORTS={};window.SDF_OFFRES={};
/* SneakerDropFR : sorties masquées à l'affichage (releases.json reste intact). ES5. */
(function () {
  var HIDE = ['IX6347-200']; // Air Max 95 Big Bubble Cacao Wow (date à confirmer)
  window.SDF_HIDE_SKUS = HIDE;
  function hidden(r) {
    if (!r) return false;
    var sku = String(r.sku || '').toUpperCase();
    var id = String(r.id || r.slug || '').toUpperCase();
    for (var i = 0; i < HIDE.length; i++) {
      if (sku === HIDE[i] || id.indexOf(HIDE[i]) !== -1) return true;
    }
    return false;
  }
  // Paires déjà sorties : jamais de lien mort ni de prix de sortie présenté comme le prix actuel d'un magasin.
  // La première ligne est remplie à chaque mise en ligne : liens morts, et offres en stock [heure du relevé, [nom, lien, prix affiché]...]
  var jour = new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 10);
  function magasins(r) {
    var d = String(r.date || '').slice(0, 10), o = window.SDF_OFFRES[r.id], out = [], i, m, c, k;
    if (!/^\d{4}-\d\d-\d\d$/.test(d) || d >= jour || !r.retailers || !r.retailers.length) return r;
    // Une autre vente est annoncée (ex. Nike SNKRS quelques jours après) : la carte affiche cette date et ces magasins
    for (i = 0; i < r.retailers.length; i++) {
      m = r.retailers[i]; k = String((m && m.date) || '').slice(0, 10);
      if (m && m.url && /^\d{4}-\d\d-\d\d$/.test(k) && k >= jour) out.push(m);
    }
    if (out.length) {
      out.sort(function (a, b) { return a.date < b.date ? -1 : a.date > b.date ? 1 : 0; });
      r.date = String(out[0].date).slice(0, 10); r.date_display = ''; r.retailers = out;
      return r;
    }
    if (o && Date.now() / 36e5 - o[0] < 42) {
      for (i = 1; i < o.length; i++) out.push({ name: o[i][0], url: o[i][1], price: o[i][2] });
    } else {
      for (i = 0; i < r.retailers.length; i++) {
        m = r.retailers[i];
        if (!m || !m.url || m.raffle || window.SDF_MORTS[m.url]) continue;
        c = {}; for (k in m) { if (k !== 'price') c[k] = m[k]; }
        c.price = ''; out.push(c);
      }
      if (!out.length && r.id) out.push({ name: 'Voir la fiche', url: '/sorties/' + r.id + '.html', price: '' });
    }
    r.retailers = out;
    return r;
  }
  function clean(list) {
    var out = [];
    for (var i = 0; i < list.length; i++) { if (!hidden(list[i])) out.push(magasins(list[i])); }
    return out;
  }
  window.sdfIsHidden = hidden;
  if (!window.fetch || !window.Response) return;
  var origFetch = window.fetch;
  window.fetch = function (input) {
    var url = typeof input === 'string' ? input : ((input && input.url) || '');
    var p = origFetch.apply(this, arguments);
    if (!/(releases|releases_past|weekly_data)\.json/.test(url)) return p;
    return p.then(function (res) {
      if (!res || !res.ok) return res;
      return res.clone().json().then(function (d) {
        if (Object.prototype.toString.call(d) === '[object Array]') d = clean(d);
        else if (d && d.drops && d.drops.length) d.drops = clean(d.drops);
        else if (d && d.releases && d.releases.length) d.releases = clean(d.releases);
        return new Response(JSON.stringify(d), {
          status: res.status, statusText: res.statusText,
          headers: { 'Content-Type': 'application/json' }
        });
      })['catch'](function () { return res; });
    });
  };
})();
