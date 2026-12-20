/* SneakerDropFR — correctif automatique du contraste en mode nuit.
   Détecte les textes illisibles (texte clair sur fond clair, ou foncé sur fond foncé)
   et corrige le fond ou la couleur du texte. Tout est annulé au retour en mode clair. */
(function(){
  if (window.__sdfDarkFix) return; window.__sdfDarkFix = true;
  var D = document.documentElement, MARK = 'data-sdf-dk', fixed = [];
  function rgb(s){ var m = s && s.match(/[\d.]+/g); return m ? m.map(Number) : null; }
  function lum(c){ var a=[c[0],c[1],c[2]].map(function(v){v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)}); return .2126*a[0]+.7152*a[1]+.0722*a[2]; }
  function ratio(a,b){ var x=lum(a),y=lum(b); return (Math.max(x,y)+.05)/(Math.min(x,y)+.05); }
  function bgOf(el){
    while (el && el !== D){
      var cs = getComputedStyle(el), c = rgb(cs.backgroundColor);
      if (c && (c.length < 4 || c[3] > .5)) return {el: el, c: c};
      if (cs.backgroundImage && cs.backgroundImage !== 'none' && cs.backgroundImage.indexOf('gradient') < 0) return null; // fond image : on ne touche pas
      el = el.parentElement;
    }
    return {el: document.body, c: rgb(getComputedStyle(document.body).backgroundColor) || [15,15,15]};
  }
  function setP(el, p, v){
    if (!el.hasAttribute(MARK)) { el.setAttribute(MARK, '1'); fixed.push(el); }
    el.style.setProperty(p, v, 'important');
    var l = (el.getAttribute('data-sdf-dkp') || ''); if (l.indexOf(p) < 0) el.setAttribute('data-sdf-dkp', l + p + ',');
  }
  function hasText(e){ for (var n = e.firstChild; n; n = n.nextSibling) if (n.nodeType === 3 && n.textContent.trim().length > 1) return true; return false; }
  function pass(){
    var changed = 0, all = document.body ? document.body.getElementsByTagName('*') : [];
    for (var i = 0; i < all.length; i++){
      var e = all[i];
      if (!hasText(e) || /^(SCRIPT|STYLE|NOSCRIPT|OPTION)$/.test(e.tagName)) continue;
      if (!e.getClientRects().length) continue;
      var cs = getComputedStyle(e), fg = rgb(cs.color); if (!fg || (fg.length > 3 && fg[3] < .08)) continue;
      var b = bgOf(e); if (!b) continue;
      if (fg.length > 3) { var a = fg[3]; fg = [0,1,2].map(function(j){ return fg[j]*a + b.c[j]*(1-a); }); }
      if (ratio(fg, b.c) >= 3) continue;
      var lb = lum(b.c);
      if (lb > .55 && lum(fg) > .35 && b.el !== document.body && !b.el.hasAttribute('data-sdf-ph')){
        // texte clair sur un encadré blanc : on assombrit l'encadré
        setP(b.el, 'background-color', '#1a1a1a'); setP(b.el, 'border-color', '#2c2c2c');
      } else {
        setP(e, 'color', lb > .4 ? '#111111' : '#f0f0f0');
      }
      changed++;
    }
    return changed;
  }
  // Encadrés blancs ou gris très clairs restés en mode clair : on les assombrit
  function boxes(){
    var n = 0, all = document.body.getElementsByTagName('*');
    for (var i = 0; i < all.length; i++){
      var e = all[i];
      if (/^(A|BUTTON|IMG|PICTURE|SVG|INPUT|SELECT|TEXTAREA|VIDEO|IFRAME|CANVAS)$/i.test(e.tagName) || e.hasAttribute(MARK)) continue;
      var cs = getComputedStyle(e), c = rgb(cs.backgroundColor);
      if (!c || (c.length > 3 && c[3] < .6) || lum(c) < .7) continue;
      var r = e.getBoundingClientRect(); if (r.width < 50 || r.height < 28) continue;
      if (e.querySelector('img,picture,video,canvas,iframe')) continue;
      if (!(e.innerText || '').trim()) continue;
      setP(e, 'background-color', '#1a1a1a'); setP(e, 'border-color', '#2c2c2c'); n++;
    }
    return n;
  }
  // Photos des paires : fond clair même en mode nuit (sinon les paires noires disparaissent)
  var PHOTO_BG = '#f2f2f0';
  function photos(){
    var imgs = document.querySelectorAll('img'), n = 0;
    for (var i = 0; i < imgs.length; i++){
      var im = imgs[i], src = im.currentSrc || im.src || '';
      if (!/\/images\/|sneakernews|whentocop|bstn|solebox|snipes|cdn|product/i.test(src) || /logo|icon|favicon|\.svg/i.test(src)) continue;
      var ri = im.getBoundingClientRect(); if (ri.width < 50 || ri.height < 40) continue;
      var el = im.parentElement, best = null;
      for (var k = 0; k < 3 && el && el !== document.body; k++, el = el.parentElement){
        var r = el.getBoundingClientRect();
        if (r.width * r.height > ri.width * ri.height * 2.6 + 4000) break;
        var c = rgb(getComputedStyle(el).backgroundColor);
        if (c && (c.length < 4 || c[3] > .5)) { best = lum(c) > .6 ? null : el; break; } // premier fond opaque = cadre de la photo, on ne remonte pas jusqu'à la carte
      }
      if (!best) best = im.parentElement;
      if (best && !best.hasAttribute('data-sdf-ph')) {
        best.setAttribute('data-sdf-ph', '1'); setP(best, 'background-color', PHOTO_BG);
        var cs = getComputedStyle(im); if (cs.mixBlendMode === 'normal') setP(im, 'mix-blend-mode', 'multiply');
        n++;
      }
    }
    return n;
  }
  var busy = false, timer = null;
  function run(){
    if (busy) return; busy = true;
    try { if (D.getAttribute('data-theme') === 'dark') { boxes(); photos(); for (var k = 0; k < 3 && pass(); k++); } } catch(e) {}
    busy = false;
  }
  function undo(){
    fixed.forEach(function(el){ (el.getAttribute('data-sdf-dkp') || '').split(',').forEach(function(p){ if (p) el.style.removeProperty(p); }); el.removeAttribute(MARK); el.removeAttribute('data-sdf-dkp'); el.removeAttribute('data-sdf-ph'); });
    fixed = [];
  }
  function schedule(d){ clearTimeout(timer); timer = setTimeout(run, d || 250); }
  new MutationObserver(function(){ if (D.getAttribute('data-theme') === 'dark') { schedule(60); } else { undo(); } })
    .observe(D, {attributes: true, attributeFilter: ['data-theme']});
  function start(){
    schedule(50);
    new MutationObserver(function(ms){
      if (busy || D.getAttribute('data-theme') !== 'dark') return;
      for (var i = 0; i < ms.length; i++) if (ms[i].type === 'childList' && ms[i].addedNodes.length) { schedule(400); return; }
    }).observe(document.body, {childList: true, subtree: true});
    window.addEventListener('load', function(){ schedule(300); });
    document.addEventListener('load', function(e){ if (e.target && e.target.tagName === 'IMG' && D.getAttribute('data-theme') === 'dark') schedule(200); }, true);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
