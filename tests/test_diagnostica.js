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
const genericData={...base,pubblicazioni:Array.from({length:60},()=>({})),
  qualita:{paginazione_completa:true,anomalie:["tipologie_generiche"],tipologie_generiche:49}};
const genericStatus=evalState(genericData,now);
assert.equal(genericStatus.label,"Classificazione da approfondire");
assert.ok(genericStatus.detail.includes("49 atti su 60 (81,7%)"),"Mostra la causa misurata");
assert.ok(genericStatus.detail.includes("L'acquisizione risulta riuscita."),"Distingue categoria e guasto");
const reduced={...genericData,qualita:{...genericData.qualita,
  anomalie:["tipologie_generiche","riduzione_significativa"]}};
assert.equal(evalState(reduced,now).label,"Riduzione delle pubblicazioni da verificare",
  "Riduzione consistente prevale sulla classificazione");
assert.equal(evalState({...base,qualita:{paginazione_completa:true,
  anomalie:["elemento_inatteso"]}},now).label,"Altre anomalie da verificare");
assert.equal(assess({...base,aggiornato_utc:"data-non-valida"}),"error","Data non valida");
assert.equal(assess({...base,aggiornato_utc:"2027-01-11T17:00:00Z"}),"error","Data futura non valida");
assert.equal(assess(null),"error","Nessun dato");
assert.equal(evalState(base,now).label,"Controllo regolare");
console.log("Diagnostica homepage: verifiche superate (classificazione, riduzione, guasti e ritardi)");
