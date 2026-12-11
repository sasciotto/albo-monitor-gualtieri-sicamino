"use strict";
/* Pagina Controllo: sola lettura dei dati pubblici, senza servizi esterni. */
(() => {
  const el=id=>document.getElementById(id);
  const FRESH_HOURS=14;
  const MONTH_HOURS_UTC=[5,11,17];
  let lastData=null,loading=false;
  const make=(tag,cls,value)=>{
    const x=document.createElement(tag);if(cls)x.className=cls;
    if(value!==undefined)x.textContent=value;return x;
  };
  function formatTime(value){
    const t=new Date(value);
    return value&&Number.isFinite(t.getTime())?
      t.toLocaleString("it-IT",{dateStyle:"medium",timeStyle:"short",timeZone:"Europe/Rome"}):"—";
  }
  function dateIT(value){
    return typeof value==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(value)?
      value.slice(8,10)+"/"+value.slice(5,7)+"/"+value.slice(0,4):"—";
  }
  function upcomingWindow(){
    const now=new Date();
    for(let d=0;d<3;d++)for(const hour of MONTH_HOURS_UTC){
      const t=new Date(Date.UTC(now.getUTCFullYear(),now.getUTCMonth(),now.getUTCDate()+d,hour,17));
      if(t.getTime()>Date.now())return formatTime(t.toISOString());
    }
    return "—";
  }
  function alert(message){
    const box=el("control-alert");
    box.textContent=message||"";
    box.hidden=!message;
  }
  function monitor(data){
    const value=data.monitoraggio&&typeof data.monitoraggio==="object"?data.monitoraggio:{};
    const updated=new Date(data.aggiornato_utc);
    const validDate=Number.isFinite(updated.getTime())&&updated.getTime()<=Date.now()+300000;
    const stale=!validDate||Date.now()-updated.getTime()>FRESH_HOURS*3600000;
    const failed=data.stato!=="ok";
    const badge=el("monitor-status");
    badge.className="monitor-badge"+(failed?" is-error":stale?" is-late":"");
    badge.textContent=failed?"Acquisizione non riuscita":stale?"Controllo in ritardo":"Acquisizione recente";
    el("control-updated").textContent="Ultimo aggiornamento: "+formatTime(data.aggiornato_utc);
    el("last-success").textContent=formatTime(value.ultimo_successo_utc);
    el("next-window").textContent=upcomingWindow();
    el("last-added").textContent=Number.isInteger(value.nuovi_ultimo_controllo)?
      String(value.nuovi_ultimo_controllo):"—";
    const frag=document.createDocumentFragment(),hist=el("check-items");
    for(const entry of (Array.isArray(value.controlli)?value.controlli:[]).slice(0,10)){
      if(!entry||typeof entry!=="object")continue;
      const row=make("div","check-entry");
      row.appendChild(make("span","",formatTime(entry.timestamp_utc)));
      row.appendChild(make("b",entry.esito==="ok"?"":"check-bad",entry.esito==="ok"?"Riuscito":"Non riuscito"));
      row.appendChild(make("span","","Correnti: "+Number(entry.pubblicazioni_correnti||0)+
        " · Nuovi: "+Number(entry.nuovi_rilevamenti||0)));
      frag.appendChild(row);
    }
    hist.replaceChildren(frag);
    if(!hist.childNodes.length)hist.appendChild(make("p","","Nessun controllo registrato."));
    alert(failed?"L'ultima acquisizione non è riuscita: consulta l'Albo istituzionale e GitHub Actions."
      :stale?"L'ultimo controllo risale a oltre 14 ore fa. I dati potrebbero non riflettere tutte le pubblicazioni.":"");
  }
  function quality(data){
    const q=data.qualita&&typeof data.qualita==="object"?data.qualita:{};
    const count=k=>Number.isInteger(q[k])?q[k].toLocaleString("it-IT"):"—";
    el("quality-pages").textContent=count("pagine_lette");
    el("quality-rows").textContent=count("righe_esaminate");
    el("quality-dates").textContent=count("date_mancanti");
    el("quality-exclusions").textContent=Number.isInteger(q.esclusi_sensibili)?
      (q.esclusi_sensibili+Number(q.esclusi_non_validi||0)).toLocaleString("it-IT"):"—";
    el("quality-generic").textContent=count("tipologie_generiche");
    const warnings=Array.isArray(q.anomalie)?q.anomalie:[];
    const complete=q.paginazione_completa===true;
    const badge=el("quality-status");
    badge.className="monitor-badge"+(!complete?" is-error":warnings.length?" is-late":"");
    badge.textContent=!complete?"Verifica incompleta":
      warnings.includes("riduzione_significativa")?"Riduzione da verificare":
      warnings.includes("tipologie_generiche")?"Classificazione da approfondire":
      warnings.length?"Da controllare":"Scansione completa";
    const explanations=[];
    if(warnings.includes("riduzione_significativa"))explanations.push("Numero di pubblicazioni significativamente diminuito rispetto al controllo precedente.");
    if(warnings.includes("tipologie_generiche")){
      const total=Array.isArray(data.pubblicazioni)?data.pubblicazioni.length:0;
      const generic=q.tipologie_generiche;
      if(Number.isInteger(generic)&&generic>=0&&total>0&&generic<=total){
        explanations.push(generic+" atti su "+total+" ("+
          (generic*100/total).toFixed(1).replace(".",",")+
          "%) risultano classificati genericamente come “Atto amministrativo”. "+
          "È una limitazione dei filtri per tipologia, non un errore di acquisizione.");
      }else explanations.push("Molti atti presentano una tipologia generica.");
    }
    el("quality-note").textContent=complete?
      "La scansione ha raggiunto la fine dell'elenco verificabile. "+
      (explanations.length?explanations.join(" "):"Nessuna anomalia quantitativa secondo le soglie impostate.")
      :"La scansione completa non è confermata; consulta l'Albo istituzionale.";
  }
  function changes(data){
    const rows=Array.isArray(data.variazioni)?data.variazioni:[];
    const names={
      nuovo:"Nuovo riferimento",
      scadenza_modificata:"Scadenza modificata",
      categoria_modificata:"Classificazione aggiornata",
      non_rilevato_prima_scadenza:"Non rilevato prima della scadenza"
    };
    el("changes-total").textContent=rows.length+(rows.length===1?" variazione registrata":" variazioni registrate");
    const frag=document.createDocumentFragment(),box=el("changes-list");
    for(const x of rows.slice(0,15)){
      if(!x||typeof x.codice!=="string"||!Object.hasOwn(names,x.evento))continue;
      const row=make("div","change-entry");
      const details=make("div","");
      details.appendChild(make("strong","",names[x.evento]));
      details.appendChild(document.createTextNode(" · "));
      details.appendChild(make("span","change-code",x.codice));
      if(typeof x.prima==="string"&&typeof x.dopo==="string"){
        const safe=x.evento==="scadenza_modificata"?
          /^\d{4}-\d{2}-\d{2}$/.test(x.prima)&&/^\d{4}-\d{2}-\d{2}$/.test(x.dopo):
          x.prima.length<=60&&x.dopo.length<=60;
        if(safe){
          const from=x.evento==="scadenza_modificata"?dateIT(x.prima):x.prima;
          const to=x.evento==="scadenza_modificata"?dateIT(x.dopo):x.dopo;
          details.appendChild(make("span",""," · "+from+" → "+to));
        }
      }
      row.appendChild(details);
      row.appendChild(make("time","",formatTime(x.rilevato_utc)));
      frag.appendChild(row);
    }
    box.replaceChildren(frag);
    if(!box.childNodes.length){
      box.appendChild(make("p","change-blank","Nessuna variazione registrata nei controlli disponibili."));
    }
  }
  async function load(){
    if(loading)return;
    loading=true;
    const button=el("control-refresh");
    button.disabled=true;button.textContent="Caricamento…";
    try{
      const response=await fetch("./data/albo.json?refresh="+Date.now(),{cache:"no-store"});
      if(!response.ok)throw new Error("Dati non disponibili");
      const data=await response.json();
      if(!data||typeof data!=="object"||!Array.isArray(data.pubblicazioni)||
          !Array.isArray(data.archivio)||!data.monitoraggio||!data.qualita){
        throw new Error("Formato non valido");
      }
      lastData=data;
      monitor(data);quality(data);changes(data);
    }catch(_){
      if(!lastData){
        el("monitor-status").textContent="Dati non disponibili";
        el("monitor-status").className="monitor-badge is-error";
        el("quality-status").textContent="Non verificabile";
        el("quality-status").className="monitor-badge is-error";
      }
      alert("Impossibile caricare gli aggiornamenti. Consulta l'Albo ufficiale o le esecuzioni GitHub.");
    }finally{
      loading=false;button.disabled=false;button.textContent="Ricarica dati";
    }
  }
  el("control-refresh").addEventListener("click",load);
  load();
  setInterval(()=>{if(document.visibilityState==="visible")load();},15*60*1000);
  document.addEventListener("visibilitychange",()=>{
    if(document.visibilityState==="visible")load();
  });
})();
