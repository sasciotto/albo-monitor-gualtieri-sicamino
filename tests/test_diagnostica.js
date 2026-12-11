"use strict";
/* Modello diagnostico: test deterministici, senza richieste di rete. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const code=fs.readFileSync("site/assets/diagnostica.js","utf8");
const ctx=vm.createContext({Date,Number});
vm.runInContext(code,ctx);
const evalState=ctx.AlboDiagnostica.evaluate;
const now=Date.parse("2026-12-11T18:00:00Z");
const base={
  stato:"ok",
  aggiornato_utc:"2026-12-11T17:50:00Z",
  monitoraggio:{ultimo_successo_utc:"2026-12-11T17:50:00Z"},
  qualita:{paginazione_completa:true,anomalie:[]}
};
function assess(data){return evalState(data,now).level;}
assert.equal(assess(base),"success","Una scansione recente e completa risulta regolare");
assert.equal(assess({...base,stato:"non_disponibile"}),"error","Un controllo fallito non deve risultare verde");
assert.equal(assess({...base,aggiornato_utc:"2026-12-10T02:00:00Z"}),"warning","Ritardo del pacchetto");
assert.equal(assess({...base,monitoraggio:{ultimo_successo_utc:"2026-12-10T02:00:00Z"}}),"warning","Ritardo della scansione riuscita");
assert.equal(assess({...base,monitoraggio:{}}),"warning","Successo non verificabile");
assert.equal(assess({...base,qualita:{paginazione_completa:false,anomalie:[]}}),"warning","Scansione non completa");
assert.equal(assess({...base,qualita:{paginazione_completa:true,anomalie:["tipologie_generiche"]}}),"warning","Anomalie da approfondire");
assert.equal(assess({...base,aggiornato_utc:"data-non-valida"}),"error","Data non valida");
assert.equal(assess({...base,aggiornato_utc:"2027-01-11T17:00:00Z"}),"error","Data futura non valida");
assert.equal(assess(null),"error","Nessun dato");
assert.equal(evalState(base,now).label,"Controllo regolare");
console.log("Diagnostica homepage: 11 verifiche superate");
