/* SneakerDropFR : nettoie les flux JSON lus côté navigateur (revendeurs bannis, fiches masquées, paires vides) */
(function(){
  var F=window.fetch; if(!F) return;
  var B=['stockx','goat','limited resell','klekt','restocks','laced','stadium goods','flight club','alias','bump','geturbrick'];
  var M=null;
  function mask(){ if(!M) M=F.call(window,'/scripts/fiches_masquees.json?t='+Date.now()).then(function(r){return r.ok?r.json():[];}).catch(function(){return [];}); return M; }
  function bad(r){ if(!r||typeof r!=='object') return false; var u=String(r.url||''); try{ u=decodeURIComponent(decodeURIComponent(u)); }catch(e){} var t=(String(r.name||'')+' '+(u.match(/https?:\/\/[^\/?#&]+/g)||[]).join(' ')).toLowerCase(); for(var i=0;i<B.length;i++){ if(t.indexOf(B[i])>=0) return true; } return false; }
  function num(v){ var n=parseFloat(String(v==null?'':v).replace(',','.').replace(/[^0-9.]/g,'')); return isNaN(n)?0:n; }
  function incomplete(e){
    if(e.retailers&&e.retailers.length) return false;
    var d=String(e.date||'').trim(), m=d.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
    if(m) d=m[3]+'-'+m[2]+'-'+m[1];
    if(!/^\d{4}-\d{2}-\d{2}$/.test(d)) return true;
    return d>=new Date().toISOString().slice(0,10) && !num(e.price);
  }
  /* Paire vendue plusieurs fois : une fois sa semaine passee, on affiche la prochaine vente d'un magasin (retailers[].date) */
  var MOIS=['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre'];
  function iso(d){ return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2); }
  function vente(e){
    var re=/^\d{4}-\d{2}-\d{2}$/, n=new Date(), auj=iso(n), i, ds=[], d='';
    var lundi=iso(new Date(n.getFullYear(),n.getMonth(),n.getDate()-(n.getDay()+6)%7));
    if(e.past||!re.test(e.date||'')||e.date>=lundi||!Array.isArray(e.retailers)) return e;
    for(i=0;i<e.retailers.length;i++){ var x=e.retailers[i]&&e.retailers[i].date; if(re.test(x||'')&&x>=lundi) ds.push(x); }
    if(!ds.length) return e;
    ds.sort();
    for(i=0;i<ds.length&&!d;i++){ if(ds[i]>=auj) d=ds[i]; }
    d=d||ds[ds.length-1];
    var p=d.split('-');
    return Object.assign({},e,{date:d,date_display:parseInt(p[2],10)+' '+MOIS[p[1]-1]+' '+p[0]});
  }
  function clean(x,ms){
    if(Array.isArray(x)){
      var out=[];
      for(var i=0;i<x.length;i++){
        var v=x[i];
        if(v&&typeof v==='object'&&!Array.isArray(v)&&v.id){
          if(Array.isArray(v.retailers)&&v.retailers.length){
            var k=v.retailers.filter(function(r){return !bad(r);});
            k=k.map(function(r){ return r&&/["<>\s]/.test(r.url||'')?Object.assign({},r,{url:r.url.replace(/["<>\s]/g,encodeURIComponent)}):r; });
            if(!k.length) continue;
            v=Object.assign({},v,{retailers:k});
          }
          if(ms.indexOf(v.id)>=0||incomplete(v)) continue;
        }
        if(v&&v.id) v=vente(v);
        out.push(clean(v,ms));
      }
      return out;
    }
    if(x&&typeof x==='object'){ var y={}; for(var key in x){ y[key]=clean(x[key],ms); } return y; }
    return x;
  }
  /* Données lues sur GitHub : si GitHub est en panne, bloqué ou trop lent, on lit la copie du site */
  function lire(ctx,args,s){
    var m=s.match(/^https:\/\/raw\.githubusercontent\.com\/sneakerdropfr\/sneakerdropfr\.github\.io\/main\/([\w-]+\.json)/);
    if(!m) return F.apply(ctx,args);
    var secours=function(){ return F.call(window,'/'+m[1]+'?t='+Date.now()); };
    return new Promise(function(ok,ko){
      var fini=false, fin=function(p){ if(!fini){ fini=true; p.then(ok,ko); } };
      var h=setTimeout(function(){ fin(secours()); },6000);
      F.apply(ctx,args).then(function(r){ clearTimeout(h); fin(r.ok?Promise.resolve(r):secours()); },function(){ clearTimeout(h); fin(secours()); });
    });
  }
  window.fetch=function(u){
    var s=String(u&&u.url?u.url:u);
    if(!/(releases|releases_past|weekly_data|bstn_upcoming)\.json/.test(s)) return F.apply(this,arguments);
    return Promise.all([lire(this,arguments,s),mask()]).then(function(a){
      var r=a[0]; if(!r.ok) return r;
      return r.clone().json().then(function(j){
        return new Response(JSON.stringify(clean(j,a[1]||[])),{status:200,headers:{'Content-Type':'application/json'}});
      }).catch(function(){return r;});
    });
  };
})();
