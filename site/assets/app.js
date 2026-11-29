"use strict";
const $ = (id) => document.getElementById(id);
let records = [], loaded = false;
function showNotice(message) { $("notice").textContent=message; $("notice").hidden=!message; }
function displayDate(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return "—";
  const [year, month, day] = value.split("-");
  return day + "/" + month + "/" + year;
}
function render() {
  const q=$("search").value.trim().toLocaleLowerCase("it");
  const items=records.filter(a => !q || (a.titolo+" "+a.codice).toLocaleLowerCase("it").includes(q));
  const body=$("rows"); body.replaceChildren();
  for(const act of items){
    const tr=document.createElement("tr");
    for(const value of [act.codice,act.titolo,displayDate(act.inizio_pubblicazione),displayDate(act.fine_pubblicazione)]){
      const td=document.createElement("td");td.textContent=value;tr.appendChild(td);
    }
    const td=document.createElement("td");
    try {
      const url=new URL(act.link_istituzionale);
      if(url.protocol==="https:" && url.hostname==="comune.gualtieri.me.it" && !url.username && !url.password && (url.port===""||url.port==="443")){
        const a=document.createElement("a");a.href=url.href;a.target="_blank";a.rel="noopener noreferrer";a.textContent="Apri sull'Albo ↗";td.appendChild(a);
      } else {td.textContent="Consulta l'Albo ufficiale";}
    } catch {td.textContent="Consulta l'Albo ufficiale";}
    tr.appendChild(td);body.appendChild(tr);
  }
  $("count").textContent=items.length+" risultati";
  $("empty").hidden=items.length!==0;
}
async function load(){
  try{
    const response=await fetch("./data/albo.json",{cache:"no-store"});
    if(!response.ok)throw new Error("Dati non disponibili");
    const data=await response.json();
    const updated=new Date(data.aggiornato_utc);
    if(!Array.isArray(data.pubblicazioni)||!Number.isFinite(updated.getTime())||updated.getTime()>Date.now()+300000||Date.now()-updated.getTime()>36*3600000)throw new Error("Dati non aggiornati");
    records=data.pubblicazioni.filter(a=>a && typeof a.titolo==="string" && typeof a.codice==="string" && typeof a.link_istituzionale==="string" && typeof a.inizio_pubblicazione==="string" && typeof a.fine_pubblicazione==="string");
    loaded=true;
    $("total").textContent=records.length.toLocaleString("it-IT");
    $("updated").textContent=updated.toLocaleString("it-IT",{dateStyle:"medium",timeStyle:"short",timeZone:"Europe/Rome"});
    if(data.stato!=="ok")showNotice("L'acquisizione automatica non è riuscita. Riprova più tardi o consulta l'Albo ufficiale.");
    render();
  } catch(e) {
    records=[];$("total").textContent="—";$("updated").textContent="Non disponibile";$("count").textContent="Dati non disponibili";$("rows").replaceChildren();$("empty").hidden=true;
    showNotice("L'elenco non è al momento disponibile. Per consultare gli atti usa il collegamento all'Albo ufficiale.");
    console.error("Impossibile caricare l'indice",e);
  }
}
$("search").addEventListener("input",()=>{if(loaded)render();});
load();
