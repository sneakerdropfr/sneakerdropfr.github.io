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
  function clean(list) {
    var out = [];
    for (var i = 0; i < list.length; i++) { if (!hidden(list[i])) out.push(list[i]); }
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
