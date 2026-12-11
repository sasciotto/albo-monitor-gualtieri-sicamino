"use strict";
/* Osservatorio amministrativo: riepiloghi interpretativi e date verificabili.
 * Non raccoglie dati degli utenti, non richiede servizi esterni e non
 * trasforma i titoli degli atti in resoconti di decisioni non documentate. */
(function (global) {
  const OFFICIAL = "https://comune.gualtieri.me.it/albo-pretorio";
  const SOURCE_HOST = "comune.gualtieri.me.it";
  const SECTION_NAMES = {digest: "Riepiloghi", calendar: "Calendario", council: "Consiglio comunale", procedures: "Procedure e lavori"};
  const TYPES = {
    emissione: "Data di emissione dell'atto",
    inizio: "Inizio pubblicazione",
    fine: "Fine pubblicazione all'Albo",
    seduta: "Seduta convocata"
  };
  let context = null, sessions = [], selectedView = "digest", selectedDay = "", month = "";
  let initialized = false, meetingsPromise = null;

  function officialLink(value) {
    try {
      const u = new URL(value);
      if (u.protocol === "https:" && u.hostname === SOURCE_HOST &&
          !u.username && !u.password && (!u.port || u.port === "443")) return u.href;
    } catch (_) {}
    return OFFICIAL;
  }
  function node(tag, name, value) {
    const n = document.createElement(tag);
    if (name) n.className = name;
    if (value !== undefined) n.textContent = value;
    return n;
  }
  function isISO(value) {
    if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
    const d = new Date(value + "T12:00:00Z");
    return Number.isFinite(d.getTime()) && d.toISOString().slice(0,10) === value;
  }
  function italianDate(iso) {
    return isISO(iso) ? iso.slice(8,10) + "/" + iso.slice(5,7) + "/" + iso.slice(0,4) : "—";
  }
  function todayRome() {
    const f = {};
    for (const x of new Intl.DateTimeFormat("en-US", {year:"numeric",month:"2-digit",
         day:"2-digit",timeZone:"Europe/Rome"}).formatToParts(new Date())) f[x.type]=x.value;
    return f.year + "-" + f.month + "-" + f.day;
  }
  function category(row) {
    return typeof row.categoria === "string" && row.categoria ? row.categoria : "Atto amministrativo";
  }
  function topic(row) {
    return typeof row.argomento === "string" && row.argomento ? row.argomento : "Attività amministrativa";
  }
  function key(row) { return row.codice + "|" + row.inizio_pubblicazione; }
  function currentAt(row, today) {
    return isISO(row.inizio_pubblicazione) && isISO(row.fine_pubblicazione) &&
      row.inizio_pubblicazione <= today && today <= row.fine_pubblicazione;
  }
  function liveCurrent(data, today) {
    return (Array.isArray(data.pubblicazioni) ? data.pubblicazioni : [])
      .filter(x => x && typeof x.codice === "string" && typeof x.titolo === "string" &&
        currentAt(x,today));
  }
  function safeHistoricalTitle(row) {
    return category(row) + " · " + topic(row);
  }
  function readableTitle(row, currentMap, today) {
    const live = currentMap.get(key(row));
    return live && currentAt(row,today) ? live.titolo : safeHistoricalTitle(row);
  }

  function approvedFor(data, act, today) {
    if (!act || !currentAt(act, today) || !Array.isArray(data.schede_approvate)) return null;
    return data.schede_approvate.find(x => x && x.stato === "approvato" &&
      x.codice === act.codice && x.inizio_pubblicazione === act.inizio_pubblicazione &&
      x.fonte === act.link_istituzionale &&
      x.metodo === "sintesi_documentale_revisionata" &&
      Array.isArray(x.riferimenti) && x.riferimenti.length > 0) || null;
  }
  function procedureGroups(data) {
    return (Array.isArray(data.procedure_collegate) ? data.procedure_collegate : [])
      .filter(x => x && typeof x.identificativo === "string" &&
        /^(?:CUP:[A-Z0-9]{15}|CIG:[A-Z0-9]{10})$/.test(x.identificativo) &&
        Array.isArray(x.atti) && x.atti.length >= 2);
  }
  function verifiedCard(parent, record) {
    const wrap=node("div","ob-approved-summary");
    wrap.appendChild(node("strong","","Sintesi documentale verificata"));
    for (const [label, value] of [
      ["Spiegazione", record.spiegazione], ["Cosa emerge", record.cosa_emerge],
      ["Cosa non è verificato", record.cosa_non_si_sa]
    ]) {
      if (typeof value !== "string") continue;
      const p=node("p","","");
      p.appendChild(node("b","",label+": "));
      p.appendChild(document.createTextNode(value));
      wrap.appendChild(p);
    }
    if (Array.isArray(record.riferimenti)) {
      for (const reference of record.riferimenti.slice(0,5)) {
        if(typeof reference==="string")wrap.appendChild(node("small","","Riferimento documentale: "+reference));
      }
    }
    wrap.appendChild(node("small","","Verificata il "+italianDate(record.verificato_il)+
      ", approvata il "+italianDate(record.approvato_il)+
      ". Interpretazione informativa, non sostituisce l'atto."));
    wrap.appendChild(link("Documento istituzionale",record.fonte));
    parent.appendChild(wrap);
  }
  function explainTitle(title, kind) {
    const t = String(title || "").toLocaleLowerCase("it");
    const c = String(kind || "").toLocaleLowerCase("it");
    const caution = "Il titolo da solo non conferma importi, beneficiari, tempi effettivi o conclusione dell'attività. Verifica l'atto ufficiale.";
    let text;
    if (/determina a contrarre|determinazione a contrarre|determina di contrarre/.test(t)) {
      text = "Il titolo richiama una determinazione relativa a una procedura contrattuale. Non dimostra da solo l'avvio materiale di lavori o l'avvenuta esecuzione.";
    } else if (/liquidazion/.test(t)) {
      text = "Il titolo riguarda una fase amministrativo-contabile di liquidazione di una spesa. Non equivale necessariamente alla prova di un pagamento già eseguito.";
    } else if (/impegno di spesa|impegno somme|impegno della spesa/.test(t)) {
      text = "Il titolo riguarda la prenotazione o l'assunzione di un impegno contabile, non necessariamente un pagamento effettuato.";
    } else if (/affidament|aggiudicazion/.test(t)) {
      text = "Il titolo riguarda una procedura di affidamento o aggiudicazione. Occorre leggere l'atto per stabilire l'esito preciso e distinguere l'affidamento dall'avvio dei lavori.";
    } else if (/convocazion/.test(t) && /consigl|seduta/.test(t)) {
      text = "Il titolo segnala una convocazione del Consiglio comunale. Non dimostra che la seduta si sia tenuta o che ogni punto sia stato approvato.";
    } else if (/verbali|verbale/.test(t) && /seduta|consigl/.test(t)) {
      text = "Il titolo fa riferimento ai verbali di una seduta. Per conoscere gli interventi o le decisioni effettive bisogna consultare il verbale e le deliberazioni.";
    } else if (/progettazion|progetto|lavori|manutenzion|intervento/.test(t)) {
      text = "Il titolo riguarda un progetto, un intervento o un'attività di manutenzione. Non permette da solo di confermare l'apertura del cantiere o l'ultimazione dei lavori.";
    } else if (/bilancio|variazion|rendiconto/.test(t)) {
      text = "Il titolo riguarda documenti contabili o finanziari dell'ente. Le cifre e gli effetti vanno verificati nel provvedimento.";
    } else if (/ordinanz/.test(t) || c === "ordinanza") {
      text = "Un'ordinanza dispone normalmente misure amministrative specifiche. Destinatari, area interessata e decorrenza richiedono la lettura del documento.";
    } else if (/deliberaz|delibera/.test(t) || c === "deliberazione") {
      text = "Una deliberazione è un provvedimento collegiale. Il titolo non permette sempre di sapere quali siano gli effetti pratici o se altri passaggi siano necessari.";
    } else if (/avviso|bando/.test(t) || c === "avviso" || c === "bando o gara") {
      text = "Il titolo indica una comunicazione pubblica o una procedura aperta al pubblico. Termini e requisiti vanno letti nell'avviso completo.";
    } else {
      text = "Questo titolo identifica l'oggetto generale di un atto amministrativo. Per conoscere le decisioni concrete è necessario consultare la fonte ufficiale.";
    }
    return {testo:text, limite:caution};
  }

  function digest(data, today) {
    const current=liveCurrent(data,today).sort((a,b)=>
      b.inizio_pubblicazione.localeCompare(a.inizio_pubblicazione) ||
      b.codice.localeCompare(a.codice));
    const since=new Date(today+"T12:00:00Z");
    since.setUTCDate(since.getUTCDate()-6);
    const cutoff=since.toISOString().slice(0,10);
    const recent=current.filter(x=>x.inizio_pubblicazione>=cutoff);
    const byTopic={};
    for (const x of current) byTopic[topic(x)] = (byTopic[topic(x)]||0)+1;
    const focus=new Set(["Lavori pubblici","Gare e affidamenti","Bilancio e tributi",
                         "Viabilità e trasporti","Ambiente","Urbanistica","Servizi pubblici"]);
    const selected=[...recent].sort((a,b)=>{
      const ap=focus.has(topic(a)) || ["Deliberazione","Ordinanza"].includes(category(a)) ? 1:0;
      const bp=focus.has(topic(b)) || ["Deliberazione","Ordinanza"].includes(category(b)) ? 1:0;
      return bp-ap || b.inizio_pubblicazione.localeCompare(a.inizio_pubblicazione);
    }).slice(0,6);
    return {current:current.length,recent:recent.length,topics:byTopic,selected,cutoff};
  }

  function calendarEvents(data, meetings, today) {
    const live=new Map(liveCurrent(data,today).map(x=>[key(x),x]));
    const all=Array.isArray(data.archivio)?data.archivio:[];
    const records=all.length?all:liveCurrent(data,today);
    const events=[];
    for (const item of records) {
      if (!item || typeof item.codice !== "string" || !isISO(item.inizio_pubblicazione) ||
          !isISO(item.fine_pubblicazione)) continue;
      const label=readableTitle(item,live,today);
      const common={codice:item.codice,titolo:label,categoria:category(item),
                    argomento:topic(item),link:officialLink(item.link_istituzionale)};
      if (isISO(item.data_emissione)) events.push({...common,data:item.data_emissione,tipo:"emissione"});
      events.push({...common,data:item.inizio_pubblicazione,tipo:"inizio"});
      events.push({...common,data:item.fine_pubblicazione,tipo:"fine"});
    }
    for (const m of meetings) {
      if (m && isISO(m.data) && typeof m.fonte === "string") {
        events.push({data:m.data,tipo:"seduta",codice:"",
          titolo:"Convocazione del Consiglio comunale" + (m.ora ? " · ore "+m.ora : ""),
          link:officialLink(m.fonte),categoria:"Consiglio comunale",argomento:"Convocazione pubblicata"});
      }
    }
    return events.sort((a,b)=>a.data.localeCompare(b.data)||a.tipo.localeCompare(b.tipo));
  }

  function filterCalendarEvents(events, filter) {
    if (filter === "procedure") {
      const topics = new Set(["Lavori pubblici", "Gare e affidamenti",
        "Viabilità e trasporti", "Urbanistica", "Servizi pubblici"]);
      return events.filter(x => x.tipo !== "seduta" &&
        (topics.has(x.argomento) || (typeof x.titolo === "string" &&
         /\b(?:lavori|manutenzione|affidamento|appalto|cantiere)\b/i.test(x.titolo))));
    }
    if (filter === "council") return events.filter(x => x.tipo === "seduta" ||
      String(x.link || "").includes("/tipologie/62758/") ||
      /consiglio comunale|seduta consiliare/i.test(String(x.titolo || "")));
    return events;
  }

  function councilActs(data, today) {
    const current=new Map(liveCurrent(data,today).map(x=>[key(x),x]));
    return (Array.isArray(data.archivio)?data.archivio:[]).filter(x=>x &&
      typeof x.link_istituzionale==="string" &&
      (x.link_istituzionale.includes("/tipologie/62758/") ||
       (current.has(key(x)) && /consiglio comunale|seduta consiliare/i.test(current.get(key(x)).titolo))))
      .map(x=>({...x,titolo:readableTitle(x,current,today)}))
      .sort((a,b)=>(b.data_emissione||b.inizio_pubblicazione).localeCompare(a.data_emissione||a.inizio_pubblicazione));
  }

  function link(label,url) {
    const a=node("a","",label+" ↗");
    a.href=officialLink(url);a.target="_blank";a.rel="noopener noreferrer";return a;
  }
  function article(item, showExplanation) {
    const card=node("article","ob-article");
    card.appendChild(node("strong","",item.titolo));
    const date=item.data_emissione ? "Emesso il "+italianDate(item.data_emissione) :
      "Pubblicato il "+italianDate(item.inizio_pubblicazione);
    card.appendChild(node("small","",item.codice+" · "+category(item)+" · "+date));
    if (showExplanation && item.titolo) {
      const vetted=context ? approvedFor(context,item,todayRome()) : null;
      if (vetted) verifiedCard(card,vetted);
      const details=node("details","");
      details.appendChild(node("summary","","Spiegazione del titolo"));
      const explanation=explainTitle(item.titolo,item.categoria);
      details.appendChild(node("p","",explanation.testo));
      details.appendChild(node("p","",explanation.limite));
      card.appendChild(details);
    }
    card.appendChild(link("Apri la fonte ufficiale",item.link_istituzionale));
    return card;
  }
  function sectionHead(title,parent) {
    parent.appendChild(node("h3","ob-section-title",title));
  }
  function renderDigest(root, data, today) {
    const d=digest(data,today);
    const counters=node("div","ob-digest-counters");
    for (const [label,num] of [["Pubblicazioni correnti",d.current],
                               ["Pubblicate negli ultimi 7 giorni",d.recent],
                               ["Argomenti rilevati",Object.keys(d.topics).length]]) {
      const x=node("div","ob-stat");
      x.appendChild(node("span","",label));x.appendChild(node("strong","",String(num)));
      counters.appendChild(x);
    }
    root.appendChild(counters);
    root.appendChild(node("p","quality-note","Periodo esaminato: dal "+italianDate(d.cutoff)+" al "+italianDate(today)+
      ". Le date indicano la pubblicazione, non l'inizio di procedure o lavori."));
    sectionHead("Argomenti delle pubblicazioni correnti",root);
    const topics=node("div","ob-digest-topics");
    for (const [name,num] of Object.entries(d.topics).sort((a,b)=>b[1]-a[1])) {
      topics.appendChild(node("span","ob-topic",name+" · "+num));
    }
    root.appendChild(topics);
    sectionHead("In evidenza fra le pubblicazioni recenti",root);
    root.appendChild(node("p","quality-note","Selezione automatica basata su data e categoria. Non esprime un giudizio di importanza politica o economica."));
    const entries=node("div","ob-entries");
    for (const item of d.selected) entries.appendChild(article(item,true));
    if (!d.selected.length) entries.appendChild(node("p","ob-empty","Non risultano pubblicazioni correnti iniziate negli ultimi sette giorni."));
    root.appendChild(entries);
  }
  function makeCalendar(root,data,today) {
    const events=calendarEvents(data,sessions,today);
    const toolbar=node("div","ob-calendar-heading");
    const title=node("h3","ob-section-title","Calendario delle date verificabili");
    toolbar.appendChild(title);
    const controls=node("div","ob-calendar-nav");
    const prev=node("button","","←");prev.type="button";prev.setAttribute("aria-label","Mese precedente");
    const next=node("button","","→");next.type="button";next.setAttribute("aria-label","Mese successivo");
    const label=node("span","ob-calendar-label");
    controls.append(prev,label,next);toolbar.appendChild(controls);root.appendChild(toolbar);
    const filterLabel=node("label","ob-calendar-filter-label","Mostra:");
    const filterSelect=node("select","ob-calendar-filter");
    filterSelect.setAttribute("aria-label","Filtra le date del calendario");
    for(const [value,text] of [["all","Tutte le date"],["procedure","Lavori e procedure"],["council","Consiglio comunale"]]) {
      const option=node("option","",text);option.value=value;filterSelect.appendChild(option);
    }
    filterLabel.appendChild(filterSelect);root.appendChild(filterLabel);
    root.appendChild(node("p","quality-note","Sono riportate emissione, inizio e fine pubblicazione degli atti e le date di seduta confermate da una convocazione. La fine della pubblicazione NON è la fine dei lavori."));
    const weekdays=node("div","ob-weekdays");
    for(const day of ["Lun","Mar","Mer","Gio","Ven","Sab","Dom"]) weekdays.appendChild(node("span","",day));
    root.appendChild(weekdays);
    const grid=node("div","ob-calendar-grid");root.appendChild(grid);
    const legend=node("p","ob-calendar-legend","Date atti e pubblicazioni · Scadenze di pubblicazione · Convocazioni consiliari");
    root.appendChild(legend);
    const list=node("div","ob-events");root.appendChild(list);
    function drawDays() {
      const first=new Date(month+"-01T12:00:00Z"), year=first.getUTCFullYear(),m=first.getUTCMonth();
      label.textContent=new Intl.DateTimeFormat("it-IT",{month:"long",year:"numeric",timeZone:"UTC"}).format(first);
      const offset=(first.getUTCDay()+6)%7,days=new Date(Date.UTC(year,m+1,0)).getUTCDate();
      const counted={};
      for(const e of filterCalendarEvents(events,filterSelect.value)) counted[e.data]=(counted[e.data]||0)+1;
      const frag=document.createDocumentFragment();
      for(let i=0;i<offset;i++){const blank=node("div","");blank.setAttribute("aria-hidden","true");frag.appendChild(blank);}
      for(let day=1;day<=days;day++) {
        const iso=month+"-"+String(day).padStart(2,"0"),n=node("button","ob-calendar-day");
        n.type="button";n.classList.toggle("is-selected",iso===selectedDay);
        n.classList.toggle("is-today",iso===today);
        n.setAttribute("aria-label",italianDate(iso)+": "+(counted[iso]||0)+" eventi registrati");
        n.appendChild(node("span","ob-day-number",String(day)));
        if(counted[iso])n.appendChild(node("span","ob-day-count",String(counted[iso])));
        n.addEventListener("click",()=>{selectedDay=iso;drawDays();drawEvents();});
        frag.appendChild(n);
      }
      grid.replaceChildren(frag);
    }
    function drawEvents() {
      list.replaceChildren();
      list.appendChild(node("h3","", "Eventi del "+italianDate(selectedDay)));
      const dayEvents=filterCalendarEvents(events,filterSelect.value).filter(x=>x.data===selectedDay);
      if(!dayEvents.length){list.appendChild(node("p","ob-empty","Nessun evento registrato. L'assenza di voci non dimostra l'assenza di attività comunali."));return;}
      for(const e of dayEvents) {
        const box=node("article","ob-event"+(e.tipo==="fine"?" is-deadline":e.tipo==="seduta"?" is-council":""));
        box.appendChild(node("strong","",TYPES[e.tipo]||"Evento"));
        box.appendChild(node("p","",e.titolo+" · "+(e.codice||e.categoria)));
        box.appendChild(link("Fonte istituzionale",e.link));
        list.appendChild(box);
      }
    }
    function shift(step) {
      const date=new Date(month+"-01T12:00:00Z");
      date.setUTCMonth(date.getUTCMonth()+step);
      month=date.toISOString().slice(0,7);
      selectedDay=month+"-01";drawDays();drawEvents();
    }
    prev.addEventListener("click",()=>shift(-1));next.addEventListener("click",()=>shift(1));
    filterSelect.addEventListener("change",()=>{drawDays();drawEvents();});
    drawDays();drawEvents();
  }
  function renderProcedures(root, data, today) {
    root.appendChild(node("p","ob-council-intro",
      "Collegamenti prudenziali tra atti ancora pubblicati che riportano lo stesso CUP o CIG nel titolo. Non sono stati verificati avanzamento fisico, esecuzione o ultimazione dei lavori."));
    const groups=procedureGroups(data);
    sectionHead("Procedure con almeno due atti collegabili",root);
    root.appendChild(node("p","quality-note","Le fasi elencate indicano esclusivamente termini presenti nei titoli. Le date sono date di emissione o pubblicazione, non scadenze dei lavori."));
    const items=node("div","ob-entries");
    for (const g of groups.slice(0,25)) {
      const card=node("article","ob-article");
      card.appendChild(node("strong","",g.identificativo+" · "+g.atti.length+" riferimenti"));
      for(const entry of g.atti) {
        const line=node("div","ob-procedure-event");
        const date=isISO(entry.data_emissione) ? entry.data_emissione : entry.inizio_pubblicazione;
        line.appendChild(node("b","",italianDate(date)+" · "+entry.fase_richiamata));
        line.appendChild(node("small","","Atto "+entry.codice));
        line.appendChild(link("Fonte ufficiale",entry.fonte));
        card.appendChild(line);
      }
      card.appendChild(node("p","quality-note","Stato dei lavori non determinabile dai soli riferimenti. Verificare sempre i singoli documenti."));
      items.appendChild(card);
    }
    if(!groups.length)items.appendChild(node("p","ob-empty","Non risultano al momento più atti correnti collegabili tramite lo stesso CUP o CIG esplicitamente riportato nei titoli. Questo non significa che non siano in corso lavori pubblici."));
    root.appendChild(items);
    sectionHead("Come leggere i passaggi amministrativi",root);
    root.appendChild(node("p","quality-note","Progettazione, affidamento, consegna, avanzamento, liquidazione e collaudo sono fasi diverse. La presenza di un titolo che le cita non conferma automaticamente l'esecuzione di una fase."));
  }
  function renderCouncil(root,data,today) {
    root.appendChild(node("p","ob-council-intro","Le sedute sotto indicate risultano da convocazioni ufficiali. Le convocazioni non provano che ogni punto sia stato discusso o approvato. Le deliberazioni datate nello stesso giorno sono riferimenti documentali, non verbali completi."));
    sectionHead("Sedute con convocazione verificata",root);
    const meetings=node("div","ob-meetings");
    if (!sessions.length) meetings.appendChild(node("p","ob-empty","Nessuna data di convocazione verificata disponibile nel registro iniziale."));
    const acts=councilActs(data,today);
    for(const s of sessions.slice().sort((a,b)=>b.data.localeCompare(a.data))) {
      const card=node("article","ob-meeting");
      card.appendChild(node("strong","","Seduta "+String(s.tipo||"consiliare").toLowerCase()+" · "+italianDate(s.data)+
        (s.ora?" · ore "+s.ora:"")));
      card.appendChild(node("small","",String(s.stato||"Convocazione pubblicata")));
      const agenda=Array.isArray(s.punti_verificati)?s.punti_verificati:[];
      if (!agenda.length) card.appendChild(node("p","","I punti all'ordine del giorno non sono ancora trascritti da allegati verificati. La convocazione non conferma decisioni o votazioni."));
      for (const p of agenda) {
        if (!p || typeof p.titolo_sintetico!=="string" || typeof p.stato!=="string") continue;
        const line=node("div","ob-procedure-event");
        line.appendChild(node("b","","Punto: "+p.titolo_sintetico));
        line.appendChild(node("small","","Stato documentato: "+p.stato));
        if (p.fonte) line.appendChild(link("Fonte",p.fonte));
        card.appendChild(line);
      }
      card.appendChild(link("Convocazione istituzionale",s.fonte));
      const related=acts.filter(a=>a.data_emissione===s.data).slice(0,8);
      if (related.length) {
        const h=node("p","","Deliberazioni e riferimenti consiliari datati "+italianDate(s.data)+":");
        card.appendChild(h);
        for(const act of related) {
          const line=node("div","ob-related");
          line.appendChild(node("span","",act.codice+" · "+act.titolo+" "));
          line.appendChild(link("Fonte",act.link_istituzionale));
          card.appendChild(line);
        }
      }
      meetings.appendChild(card);
    }
    root.appendChild(meetings);
    sectionHead("Altri riferimenti consiliari registrati",root);
    const docs=node("div","ob-council-docs");
    for (const act of acts.slice(0,12)) docs.appendChild(article(act,false));
    if (!acts.length) docs.appendChild(node("p","ob-empty","Nessun documento consiliare identificato nell'indice attualmente disponibile."));
    root.appendChild(docs);
    root.appendChild(node("p","quality-note","Le sedute sono aggiornate con verifica delle fonti. Le date di emissione dei provvedimenti non sono automaticamente la data di svolgimento del Consiglio."));
  }
  function draw() {
    const root=document.getElementById("ob-panel");
    if (!root || !context)return;
    const data=context, today=todayRome();
    const frag=document.createDocumentFragment();
    if(selectedView==="calendar")makeCalendar(frag,data,today);
    else if(selectedView==="council")renderCouncil(frag,data,today);
    else if(selectedView==="procedures")renderProcedures(frag,data,today);
    else renderDigest(frag,data,today);
    root.setAttribute("aria-labelledby","ob-tab-"+selectedView);
    root.replaceChildren(frag);
  }
  function init() {
    if(initialized)return;
    initialized=true;
    for(const view of ["digest","calendar","council","procedures"]) {
      const button=document.getElementById("ob-tab-"+view);
      if(!button)continue;
      button.addEventListener("click",()=>{
        selectedView=view;
        for(const name of ["digest","calendar","council","procedures"]) {
          const btn=document.getElementById("ob-tab-"+name);
          if(btn){btn.classList.toggle("is-active",name===view);btn.setAttribute("aria-selected",String(name===view));}
        }
        draw();
      });
    }
  }
  function render(data) {
    context=data;
    init();
    if(!month){month=todayRome().slice(0,7);selectedDay=todayRome();}
    draw();
    if(!meetingsPromise) {
      meetingsPromise=fetch("./data/sedute.json?refresh="+Date.now(),{cache:"no-store"})
        .then(r=>{if(!r.ok)throw Error("sedute non disponibili");return r.json();})
        .then(d=>{
          sessions=Array.isArray(d.sedute) ? d.sedute.filter(x=>x &&
            isISO(x.data) && typeof x.fonte==="string" &&
            officialLink(x.fonte)!==OFFICIAL) : [];
          if(selectedView!=="digest")draw();
        })
        .catch(()=>{sessions=[];if(selectedView!=="digest")draw();});
    }
  }
  global.AlboOsservatorio = {
    render,explainTitle,digest,calendarEvents,filterCalendarEvents,councilActs,italianDate,officialLink,
    approvedFor,procedureGroups
  };
})(globalThis);
