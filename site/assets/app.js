"use strict";
const el = (id) => document.getElementById(id);
const SOURCE = "https://comune.gualtieri.me.it/albo-pretorio";
const PAGE_LIMIT = 25;
const FRESH_HOURS = 14;
const NOTICE_SETTING = "albo-monitor-notify-v1";
const SEEN_SETTING = "albo-monitor-seen-v1";
const MONTH_NAMES = ["Gennaio","Febbraio","Marzo","Aprile","Maggio","Giugno","Luglio","Agosto","Settembre","Ottobre","Novembre","Dicembre"];
let view = "current", current = [], archive = [], news = [];
let dataState = "non_disponibile", lastUpdate = null, available = false;
let diagnosticData = null, diagnosticFetchError = false;
let shown = PAGE_LIMIT, loading = false, lastLoadAt = 0;

function dateIT(v) {
  return typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v)
    ? v.slice(8,10) + "/" + v.slice(5,7) + "/" + v.slice(0,4) : "—";
}
function formatTime(v) {
  if (!v) return "—";
  const d = new Date(v);
  return Number.isFinite(d.getTime())
    ? d.toLocaleString("it-IT", {dateStyle:"medium",timeStyle:"short",timeZone:"Europe/Rome"}) : "—";
}
function todayRomeISO() {
  const values = {};
  for (const p of new Intl.DateTimeFormat("en-US", {timeZone:"Europe/Rome",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date())) values[p.type] = p.value;
  return values.year + "-" + values.month + "-" + values.day;
}
function upcomingWindow() {
  const now = new Date();
  for (let d=0; d<3; d++) for (const hour of [5,11,17]) {
    const t = new Date(Date.UTC(now.getUTCFullYear(),now.getUTCMonth(),now.getUTCDate()+d,hour,17));
    if (t.getTime()>Date.now()) return formatTime(t.toISOString());
  }
  return "—";
}
function officialLink(v) {
  try {
    const u = new URL(v);
    if(u.protocol==="https:" && u.hostname==="comune.gualtieri.me.it" && !u.username && !u.password && (!u.port || u.port==="443")) return u.href;
  } catch(_) {}
  return SOURCE;
}
function create(tag, cls, value) {
  const n=document.createElement(tag); if(cls)n.className=cls;
  if(value!==undefined)n.textContent=value; return n;
}
function addDate(parent,label,value) {
  const p=create("span","",label+": "), t=create("time","",dateIT(value));
  if(dateIT(value)!=="—")t.dateTime=value; p.appendChild(t);parent.appendChild(p);
}
function showNotice(message, link) {
  const node=el("alert");node.textContent=message;
  if(link) {node.appendChild(document.createTextNode(" "));const a=create("a","","Verifica su GitHub");
    a.href="https://github.com/sasciotto/albo-monitor-gualtieri-sicamino/actions/workflows/publish-pages.yml";
    a.target="_blank";a.rel="noopener noreferrer";node.appendChild(a);}
  node.hidden=!message;
}
function asRecord(x) {
  return x && typeof x==="object" && ["codice","titolo","inizio_pubblicazione","fine_pubblicazione"].every(k=>typeof x[k]==="string");
}
function rowStatus(x) {
  const today=todayRomeISO();
  return x.inizio_pubblicazione>today?"futuro":x.fine_pubblicazione<today?"concluso":"corrente";
}
function tabData() {
  if(view==="history")return archive;
  const list=view==="news"?news:current;
  return list.filter(x=>rowStatus(x)==="corrente");
}
function entryCard(x) {
  const card=create("article","entry"), body=create("div","entry-main"), meta=create("div","entry-top");
  meta.appendChild(create("span","code",x.codice));
  if(x.categoria) meta.appendChild(create("span","category",x.categoria));
  if(view==="history"){
    meta.appendChild(create("span","state"+(rowStatus(x)==="corrente"?"":" done"),rowStatus(x)==="corrente"?"In pubblicazione":"Pubblicazione conclusa"));
  }
  body.appendChild(meta);
  const title=create("div","title-row");
  const expired=view==="history"&&rowStatus(x)!=="corrente";
  title.appendChild(create("h3","",expired?(x.categoria||"Atto amministrativo")+" · "+(x.argomento||"Attività amministrativa"):x.titolo));
  const issue=create("div","issued-date");
  issue.appendChild(create("span","issued-label","Data emissione"));
  if(dateIT(x.data_emissione)!=="—"){const t=create("time","",dateIT(x.data_emissione));t.dateTime=x.data_emissione;issue.appendChild(t);}
  else issue.appendChild(create("span","unknown-date","Non disponibile"));
  title.appendChild(issue);body.appendChild(title);
  const dates=create("p","dates");addDate(dates,"Scadenza pubblicazione",x.fine_pubblicazione);body.appendChild(dates);
  if(view==="news"&&x.rilevato_il)body.appendChild(create("p","news-seen","Prima rilevazione: "+formatTime(x.rilevato_il)));
  if(rowStatus(x)==="corrente" && window.AlboOsservatorio) {
    const explanation=window.AlboOsservatorio.explainTitle(x.titolo, x.categoria);
    const detail=create("details","entry-explanation");
    detail.appendChild(create("summary","","Comprendi il titolo"));
    detail.appendChild(create("p","",explanation.testo));
    detail.appendChild(create("p","explanation-caution",explanation.limite));
    body.appendChild(detail);
    const vetted=window.AlboOsservatorio.approvedFor(
      {schede_approvate: window.AlboOsservatorio.currentApproved || []}, x, todayRomeISO());
    if(vetted){
      const verified=create("details","entry-explanation");
      verified.appendChild(create("summary","","Sintesi documentale verificata"));
      verified.appendChild(create("p","",vetted.spiegazione));
      verified.appendChild(create("p","",vetted.cosa_emerge));
      verified.appendChild(create("p","explanation-caution",vetted.cosa_non_si_sa));
      for(const reference of vetted.riferimenti.slice(0,5)) {
        verified.appendChild(create("p","explanation-caution","Fonte nel documento: "+reference));
      }
      body.appendChild(verified);
    }
  }
  card.appendChild(body);
  const a=create("a","entry-link","Approfondisci ↗");a.href=officialLink(x.link_istituzionale);
  a.target="_blank";a.rel="noopener noreferrer";a.setAttribute("aria-label","Consulta la fonte ufficiale per l'atto "+x.codice);
  card.appendChild(a);return card;
}
function norm(s) {return String(s||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLocaleLowerCase("it");}
function filtered() {
  const q=norm(el("search").value.trim()), year=el("year").value,month=el("month").value;
  const category=el("category").value,topic=el("topic").value,state=el("state-filter").value;
  const from=el("date-from").value,to=el("date-to").value;
  const list=tabData().filter(x=>{
    const d=x.inizio_pubblicazione, text=norm([x.codice,x.titolo,x.categoria,x.argomento].join(" "));
    return (!q||text.includes(q)) && (year==="all"||d.slice(0,4)===year) &&
      (month==="all"||d.slice(5,7)===month) && (category==="all"||x.categoria===category) &&
      (topic==="all"||x.argomento===topic) && (view!=="history"||state==="all"||rowStatus(x)===state) &&
      (!from||d>=from)&&(!to||d<=to);
  });
  const sort=el("sort").value;
  list.sort((a,b)=>sort==="oldest"?a.inizio_pubblicazione.localeCompare(b.inizio_pubblicazione)||a.codice.localeCompare(b.codice)
    :sort==="code"?a.codice.localeCompare(b.codice,"it",{numeric:true})
    :b.inizio_pubblicazione.localeCompare(a.inizio_pubblicazione)||b.codice.localeCompare(a.codice));
  return list;
}
function fillSelect(id,options,label){
  const node=el(id),old=node.value;node.replaceChildren(new Option(label,"all"));
  for(const [v,t] of options)node.add(new Option(t,v));
  if([...node.options].some(x=>x.value===old))node.value=old;
}
function updateOptions(){
  const data=tabData(),uniq=k=>[...new Set(data.map(x=>x[k]).filter(Boolean))].sort((a,b)=>a.localeCompare(b,"it"));
  const years=[...new Set(data.map(x=>x.inizio_pubblicazione.slice(0,4)))].sort().reverse();
  const months=[...new Set(data.map(x=>x.inizio_pubblicazione.slice(5,7)))].sort();
  fillSelect("year",years.map(x=>[x,x]),"Tutti gli anni");
  fillSelect("month",months.map(x=>[x,MONTH_NAMES[Number(x)-1]||x]),"Tutti i mesi");
  fillSelect("category",uniq("categoria").map(x=>[x,x]),"Tutte le tipologie");
  fillSelect("topic",uniq("argomento").map(x=>[x,x]),"Tutti gli argomenti");
  el("state-field").hidden=view!=="history";
}
function draw(){
  if(!available)return;
  const all=filtered(),part=all.slice(0,shown),frag=document.createDocumentFragment();
  for(const x of part)frag.appendChild(entryCard(x));
  el("items").replaceChildren(frag);
  el("result-count").textContent=all.length+(all.length===1?" risultato":" risultati")+(all.length>shown?" · visualizzati "+part.length:"");
  el("empty").hidden=all.length!==0;
  if(!all.length)el("empty").textContent=view==="news"?"Nessuna nuova pubblicazione negli ultimi sette giorni.":"Nessun risultato. Modifica i filtri.";
  el("show-more").hidden=all.length<=shown;
}
function resetFilters(){
  for(const id of ["search","date-from","date-to"])el(id).value="";
  for(const id of ["year","month","category","topic","state-filter"])el(id).value="all";
  el("sort").value="newest";shown=PAGE_LIMIT;
}
function switchTab(name){
  view=name;
  for(const t of ["current","history","news"]){const tab=el("tab-"+t),active=t===name;
    tab.classList.toggle("active",active);tab.setAttribute("aria-selected",String(active));tab.tabIndex=active?0:-1;}
  el("list-panel").setAttribute("aria-labelledby","tab-"+name);
  el("section-description").textContent=name==="current"?"Atti attualmente presenti nell'Albo Pretorio ufficiale."
    :name==="history"?"Indice cumulativo ricercabile per anno, periodo, tipologia e argomento."
    :"Pubblicazioni correnti rilevate per la prima volta negli ultimi sette giorni.";
  resetFilters();updateOptions();draw();
}
function renderDiagnostic(){
  const result = diagnosticFetchError
    ? {level:"error",label:"Dati non disponibili",detail:"L'aggiornamento non è stato caricato. Consulta la pagina Controllo."}
    : window.AlboDiagnostica
      ? window.AlboDiagnostica.evaluate(diagnosticData)
      : {level:"error",label:"Stato non verificabile",detail:"Il modulo diagnostico non è disponibile."};
  el("diagnostic-card").dataset.level=result.level;
  el("diagnostic-state").textContent=result.label;
  el("diagnostic-detail").textContent=result.detail;
  const success=diagnosticData?.monitoraggio?.ultimo_successo_utc;
  el("diagnostic-last-success").textContent="Ultima acquisizione riuscita: "+formatTime(success);
}
function refreshStatus(){
  renderDiagnostic();
  if(!available || !lastUpdate)return;
  const stale=Date.now()-lastUpdate.getTime()>FRESH_HOURS*3600000;
  const failed=dataState!=="ok";
  el("last-update").closest(".metric").classList.toggle("metric-late",stale||failed);
  showNotice(failed?"L'ultimo controllo non è riuscito: verifica i dati presso l'Albo istituzionale."
    :stale?"Ultimo controllo risalente a oltre 14 ore fa. Per i dettagli visita il Centro di controllo.":"",failed||stale);
}

function saveLocal(key,value){try{localStorage.setItem(key,value);return true;}catch(_){return false;}}
function readLocal(key){try{return localStorage.getItem(key);}catch(_){return null;}}
function newsKeys(){return news.map(x=>x.codice+"|"+x.inizio_pubblicazione);}
function notifyIfNeeded(){
  if(readLocal(NOTICE_SETTING)!=="on"||!("Notification" in window)||Notification.permission!=="granted")return;
  const prev=readLocal(SEEN_SETTING), codes=newsKeys();
  if(prev!==null){
    let old=[];try{old=JSON.parse(prev);}catch(_){}
    if(!Array.isArray(old))old=[];
    const unseen=codes.filter(x=>!old.includes(x));
    if(unseen.length){try{new Notification("Albo Monitor: nuove pubblicazioni",
      {body:unseen.length+(unseen.length===1?" nuovo atto rilevato.":" nuovi atti rilevati."),tag:"albo-monitor-novita"});}catch(_){}}
  }
  saveLocal(SEEN_SETTING,JSON.stringify(codes));
}
function updateNotificationButton(){
  const button=el("enable-notify"),info=el("notification-help");
  if(!("Notification" in window)||!window.isSecureContext){
    button.disabled=true;button.textContent="Avvisi browser non disponibili";
    info.textContent="Il browser non supporta questa funzione. Puoi utilizzare il feed RSS.";
  }else if(readLocal(NOTICE_SETTING)==="on"&&Notification.permission==="granted"){
    button.disabled=false;button.textContent="Disattiva avvisi";
    info.textContent="Avvisi attivi soltanto mentre il portale è aperto, senza invio di dati a servizi esterni.";
  }else{
    button.disabled=false;button.textContent="Attiva avvisi nella scheda";
    info.textContent="Autorizzazione facoltativa: avvisi aggregati mentre il sito è aperto. Nessun recapito richiesto.";
  }
}
async function toggleNotifications(){
  if(!("Notification" in window))return;
  if(readLocal(NOTICE_SETTING)==="on")saveLocal(NOTICE_SETTING,"off");
  else{
    let permission=Notification.permission;
    if(permission==="default")permission=await Notification.requestPermission();
    if(permission!=="granted"){el("notification-help").textContent="Autorizzazione non concessa. Usa il feed RSS.";return;}
    saveLocal(NOTICE_SETTING,"on");saveLocal(SEEN_SETTING,JSON.stringify(newsKeys()));
  }
  updateNotificationButton();
}
async function load(quiet){
  if(loading)return;loading=true;
  const refresh=el("refresh-data");
  if(!quiet){refresh.disabled=true;refresh.textContent="Caricamento…";}
  try{
    const response=await fetch("./data/albo.json?refresh="+Date.now(),{cache:"no-store"});
    if(!response.ok)throw new Error("Dati non disponibili");
    const data=await response.json(), updated=new Date(data.aggiornato_utc);
    if(!Number.isFinite(updated.getTime())||updated.getTime()>Date.now()+300000||!Array.isArray(data.pubblicazioni)||!Array.isArray(data.archivio))throw new Error("Schema dati non valido");
    current=data.pubblicazioni.filter(asRecord);archive=data.archivio.filter(asRecord);
    news=Array.isArray(data.novita)?data.novita.filter(asRecord):[];
    diagnosticData=data;diagnosticFetchError=false;
    dataState=data.stato;lastUpdate=updated;lastLoadAt=Date.now();
    const loaded=available;available=true;
    el("current-total").textContent=tabDataCurrentCount().toLocaleString("it-IT");
    el("history-total").textContent=archive.length.toLocaleString("it-IT");
    el("last-update").textContent=formatTime(data.aggiornato_utc);
    el("news-badge").textContent=String(news.length);el("news-badge").hidden=!news.length;
    refreshStatus();
    if(window.AlboOsservatorio) window.AlboOsservatorio.currentApproved=
      Array.isArray(data.schede_approvate)?data.schede_approvate:[];
    notifyIfNeeded();
    if(loaded){updateOptions();draw();}else switchTab("current");
  }catch(error){
    diagnosticFetchError=true;renderDiagnostic();
    if(!available){el("current-total").textContent="—";el("history-total").textContent="—";
      el("last-update").textContent="Non disponibile";el("result-count").textContent="Dati non disponibili";el("items").replaceChildren();}
    showNotice("Impossibile leggere l'indice aggiornato. Controlla l'Albo ufficiale e GitHub Actions.",true);
    console.error("Errore lettura Albo Monitor:",error);
  }finally{loading=false;refresh.disabled=false;refresh.textContent="Ricarica dati";}
}
function tabDataCurrentCount(){return current.filter(x=>rowStatus(x)==="corrente").length;}
for(const name of ["current","history","news"])el("tab-"+name).addEventListener("click",()=>{if(available)switchTab(name);});
for(const id of ["search","year","month","category","topic","state-filter","date-from","date-to","sort"])
  el(id).addEventListener(id==="search"?"input":"change",()=>{shown=PAGE_LIMIT;draw();});
el("reset").addEventListener("click",()=>{resetFilters();draw();});
el("refresh-data").addEventListener("click",()=>load(false));
el("show-more").addEventListener("click",()=>{shown+=PAGE_LIMIT;draw();});
el("enable-notify").addEventListener("click",toggleNotifications);
updateNotificationButton();load(false);
setInterval(()=>{if(document.visibilityState==="visible"){load(true);refreshStatus();}},15*60*1000);
document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="visible"&&Date.now()-lastLoadAt>15*60*1000)load(true);});
