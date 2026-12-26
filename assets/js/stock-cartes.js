window.SDF_STOCK={};
// Stock réel des cartes (accueil, sorties). La première ligne est remplie à chaque mise en ligne à partir de stock.json.
// id : [magasin le moins cher, prix, 1 = prix converti, nombre de magasins, nombre de tailles, heure du relevé (heures depuis 1970)]
function sdfStock(id){var s=window.SDF_STOCK[id];return s&&Date.now()/36e5-s[5]<42?s:null}
function sdfStockTexte(id){
  var s=sdfStock(id); if(!s) return '';
  var p=s[1].toLocaleString('fr-FR',{minimumFractionDigits:s[1]%1?2:0,maximumFractionDigits:2})+' €';
  var n=String(s[0]).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]});
  return '✅ En stock : '+(s[3]>1?s[3]+' magasins':n)+' · '+s[4]+(s[4]>1?' tailles':' taille')+' · '+(s[2]?'env. ':s[3]>1?'dès ':'')+p;
}
