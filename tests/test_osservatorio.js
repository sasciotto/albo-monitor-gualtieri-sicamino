"use strict";
const assert = require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const code=fs.readFileSync("site/assets/osservatorio.js","utf8");
const ctx=vm.createContext({URL,Intl,Date});
vm.runInContext(code,ctx);
const ob=ctx.AlboOsservatorio;
assert.ok(ob);
assert.equal(ob.procedureGroups({procedure_collegate:[]}).length,0);
assert.equal(ob.procedureGroups({procedure_collegate:[{identificativo:"CIG:A123456789",atti:[{},{}]}]}).length,1);
assert.equal(ob.procedureGroups({procedure_collegate:[{identificativo:"CIG:<script>",atti:[{},{}]}]}).length,0);

const generic=ob.explainTitle("Lavori di manutenzione", "Atto amministrativo");
assert.ok(generic.testo.includes("Non permette"));
assert.ok(generic.limite.includes("titolo"));
assert.ok(ob.explainTitle("Determina a contrarre", "Determinazione").testo.includes("procedura contrattuale"));
assert.ok(ob.explainTitle("Convocazione Consiglio Comunale", "Avviso").testo.includes("non dimostra") === false); // testo specifico contiene "Non dimostra"
assert.ok(ob.explainTitle("Convocazione Consiglio Comunale", "Avviso").testo.includes("Non dimostra"));
assert.equal(ob.italianDate("2026-02-31"),"—");
assert.equal(ob.officialLink("https://example.com/atto"),"https://comune.gualtieri.me.it/albo-pretorio");

const today="2026-12-11";
const live={codice:"120/2026",titolo:"Manutenzione di strada comunale",categoria:"Determinazione",
    argomento:"Lavori pubblici",inizio_pubblicazione:"2026-12-10",fine_pubblicazione:"2026-12-25",
    data_emissione:"2026-12-09",link_istituzionale:"https://comune.gualtieri.me.it/albo-pretorio"};
const expired={...live,codice:"119/2026",titolo:"Titolo nominativo da non ripetere",
    inizio_pubblicazione:"2026-11-01",fine_pubblicazione:"2026-11-16"};
const data={pubblicazioni:[live,expired],archivio:[live,expired]};
const digest=ob.digest(data,today);
assert.equal(digest.current,1);
assert.equal(digest.recent,1);
assert.equal(digest.selected[0].codice,"120/2026");
const calendar=ob.calendarEvents(data,[],today);
assert.equal(calendar.length,6);
assert.equal(ob.filterCalendarEvents(calendar,"procedure").length,6); // due atti: emissione, inizio e fine
assert.equal(ob.filterCalendarEvents(calendar,"council").length,0);
assert.ok(calendar.some(x=>x.data==="2026-12-25"&&x.tipo==="fine"));
assert.ok(!calendar.some(x=>x.titolo.includes("Titolo nominativo")));
const withMeeting=ob.calendarEvents(data,[{data:"2026-11-30",ora:"16:00",fonte:"https://comune.gualtieri.me.it/notizie/1"}],today);
assert.ok(withMeeting.some(x=>x.tipo==="seduta"&&x.data==="2026-11-30"));
assert.equal(ob.filterCalendarEvents(withMeeting,"council").length,1);
const councilData={...data,archivio:[{...live,codice:"112/2026",link_istituzionale:
"https://comune.gualtieri.me.it/albo-pretorio/tipologie/62758/pubblicazioni/1234"}]};
assert.equal(ob.councilActs(councilData,today).length,1);
console.log("Osservatorio: 11 verifiche superate");
