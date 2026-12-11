"use strict";
/* Carica l'Osservatorio nella sua pagina senza modificare la home. */
(() => {
  const el=id=>document.getElementById(id);
  let loading=false,loaded=false;
  function formatTime(value){
    const t=new Date(value);
    return value&&Number.isFinite(t.getTime())?
      t.toLocaleString("it-IT",{dateStyle:"medium",timeStyle:"short",timeZone:"Europe/Rome"}):"—";
  }
  function showError(text){
    const node=el("observatory-alert");
    node.textContent=text||"";
    node.hidden=!text;
  }
  async function load(){
    if(loading)return;
    loading=true;
    const button=el("observatory-refresh");
    button.disabled=true;button.textContent="Caricamento…";
    try{
      const response=await fetch("./data/albo.json?refresh="+Date.now(),{cache:"no-store"});
      if(!response.ok)throw new Error("Indice non disponibile");
      const data=await response.json();
      if(!data||!Array.isArray(data.pubblicazioni)||!Array.isArray(data.archivio)||
          !Number.isFinite(new Date(data.aggiornato_utc).getTime()))throw new Error("Dati non validi");
      if(!window.AlboOsservatorio)throw new Error("Modulo non disponibile");
      window.AlboOsservatorio.currentApproved=
        Array.isArray(data.schede_approvate)?data.schede_approvate:[];
      window.AlboOsservatorio.render(data);
      el("observatory-updated").textContent="Ultimo aggiornamento: "+formatTime(data.aggiornato_utc);
      loaded=true;
      const stale=Date.now()-new Date(data.aggiornato_utc).getTime()>14*3600000;
      showError(data.stato!=="ok"?"L'ultima acquisizione non risulta riuscita. Verifica le fonti ufficiali.":
        stale?"I dati potrebbero essere in ritardo. Verifica il Centro di controllo.":"");
    }catch(_){
      if(!loaded){
        const panel=el("ob-panel");
        const message=document.createElement("p");
        message.className="ob-empty";
        message.textContent="Non è possibile leggere i dati dell'Osservatorio. Consulta l'Albo ufficiale.";
        panel.replaceChildren(message);
      }
      showError("Caricamento non riuscito. Consulta le pubblicazioni ufficiali o riprova.");
    }finally{
      loading=false;button.disabled=false;button.textContent="Ricarica dati";
    }
  }
  el("observatory-refresh").addEventListener("click",load);
  load();
  setInterval(()=>{if(document.visibilityState==="visible")load();},15*60*1000);
})();
