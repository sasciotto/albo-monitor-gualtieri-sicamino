"use strict";
const el = (id) => document.getElementById(id);
const SOURCE = "https://comune.gualtieri.me.it/albo-pretorio";
let view = "current";
let current = [];
let history = [];
let available = false;

function dateIT(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return "—";
  return value.slice(8, 10) + "/" + value.slice(5, 7) + "/" + value.slice(0, 4);
}
function todayRomeISO() {
  const values = {};
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "Europe/Rome", year: "numeric", month: "2-digit", day: "2-digit"
  }).formatToParts(new Date());
  for (const part of parts) values[part.type] = part.value;
  return values.year + "-" + values.month + "-" + values.day;
}
function appendManualRefreshLink() {
  const notice = el("alert");
  notice.appendChild(document.createTextNode(" "));
  const link = create("a", "", "Avvia un controllo manuale su GitHub");
  link.href = "https://github.com/sasciotto/albo-monitor-gualtieri-sicamino/actions/workflows/publish-pages.yml";
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  notice.appendChild(link);
}
function officialLink(value) {
  try {
    const u = new URL(value);
    if (u.protocol === "https:" && u.hostname === "comune.gualtieri.me.it" && !u.username && !u.password && (!u.port || u.port === "443")) return u.href;
  } catch (_) {}
  return SOURCE;
}
function create(tag, name, text) {
  const node = document.createElement(tag);
  if (name) node.className = name;
  if (text !== undefined) node.textContent = text;
  return node;
}
function addDate(parent, label, value) {
  const span = create("span", "", label + ": ");
  const time = create("time", "", dateIT(value));
  time.dateTime = value;
  span.appendChild(time);
  parent.appendChild(span);
}
function entryCard(item, archived) {
  const article = create("article", "entry");
  const body = create("div", "entry-main");
  const meta = create("div", "entry-top");
  meta.appendChild(create("span", "code", item.codice));
  if (archived) {
    meta.appendChild(create("span", "category", item.categoria || "Attività amministrativa"));
    const status = item.stato === "corrente" ? "In pubblicazione" : "Pubblicazione conclusa";
    meta.appendChild(create("span", "state" + (item.stato === "corrente" ? "" : " done"), status));
  }
  body.appendChild(meta);
  const titleRow = create("div", "title-row");
  titleRow.appendChild(create("h3", "", item.titolo || "Atto amministrativo"));
  const issue = create("div", "issued-date");
  issue.appendChild(create("span", "issued-label", "Data emissione"));
  if (typeof item.data_emissione === "string" && /^\d{4}-\d{2}-\d{2}$/.test(item.data_emissione)) {
    const time = create("time", "", dateIT(item.data_emissione));
    time.dateTime = item.data_emissione;
    issue.appendChild(time);
  } else {
    issue.appendChild(create("span", "unknown-date", "Non disponibile"));
  }
  titleRow.appendChild(issue);
  body.appendChild(titleRow);
  const dates = create("p", "dates");
  addDate(dates, "Scadenza pubblicazione", item.fine_pubblicazione);
  body.appendChild(dates);
  article.appendChild(body);
  const a = create("a", "entry-link", "Approfondisci ↗");
  a.href = officialLink(item.link_istituzionale);
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.setAttribute("aria-label", "Consulta la fonte ufficiale per l'atto " + item.codice);
  article.appendChild(a);
  return article;
}
function yearsFor(list) {
  return [...new Set(list.map(x => (x.inizio_pubblicazione || "").slice(0, 4)).filter(x => /^\d{4}$/.test(x)))].sort().reverse();
}
function setYearOptions() {
  const select = el("year");
  select.replaceChildren(new Option("Tutti gli anni", "all"));
  for (const year of yearsFor(view === "current" ? current : history)) select.add(new Option(year, year));
}
function draw() {
  const q = el("search").value.trim().toLocaleLowerCase("it");
  const year = el("year").value;
  const list = view === "current" ? current : history;
  const items = list.filter(x => {
    const haystack = [x.codice, x.titolo, x.categoria, x.argomento].filter(Boolean).join(" ").toLocaleLowerCase("it");
    return (!q || haystack.includes(q)) && (year === "all" || x.inizio_pubblicazione.startsWith(year));
  });
  const container = el("items");
  container.replaceChildren();
  const batch = document.createDocumentFragment();
  for (const item of items) batch.appendChild(entryCard(item, view === "history"));
  container.appendChild(batch);
  el("result-count").textContent = items.length + (items.length === 1 ? " risultato" : " risultati");
  el("empty").hidden = items.length !== 0;
  if (items.length === 0) el("empty").textContent = view === "history" && history.length === 0
    ? "L'archivio viene costruito progressivamente dai prossimi controlli giornalieri. Nessun atto ancora registrato."
    : "Nessuna pubblicazione trovata. Prova a modificare i filtri.";
}
function switchTab(next) {
  view = next;
  for (const name of ["current", "history"]) {
    const tab = el("tab-" + name);
    const active = name === next;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
  }
  el("list-panel").setAttribute("aria-labelledby", "tab-" + next);
  el("section-description").textContent = next === "current"
    ? "Atti individuati come attualmente pubblicati nell'Albo Pretorio ufficiale."
    : "Indice dei rilevamenti giornalieri. Dopo la scadenza i titoli originali non vengono conservati automaticamente nell'archivio.";
  el("search").value = "";
  setYearOptions();
  draw();
}
async function load() {
  const refresh = el("refresh-data");
  if (refresh) {
    refresh.disabled = true;
    refresh.textContent = "Caricamento…";
  }
  el("alert").hidden = true;
  el("last-update").closest(".metric").classList.remove("metric-late");
  try {
    // Versione unica per ogni richiesta: evita dati JSON riutilizzati dalla cache.
    const response = await fetch("./data/albo.json?refresh=" + Date.now(), {cache: "no-store"});
    if (!response.ok) throw new Error("File dati non disponibile");
    const data = await response.json();
    const updated = new Date(data.aggiornato_utc);
    if (!Number.isFinite(updated.getTime()) || updated.getTime() - Date.now() > 300000) throw new Error("Data aggiornamento non valida");
    // In caso di ritardi, non presentare come correnti gli atti gia' scaduti.
    const today = todayRomeISO();
    current = Array.isArray(data.pubblicazioni) ? data.pubblicazioni.filter(x => x && typeof x.codice === "string" && typeof x.titolo === "string" && typeof x.inizio_pubblicazione === "string" && typeof x.fine_pubblicazione === "string" && x.inizio_pubblicazione <= today && x.fine_pubblicazione >= today) : [];
    history = Array.isArray(data.archivio) ? data.archivio.filter(x => x && typeof x.codice === "string" && typeof x.titolo === "string" && typeof x.inizio_pubblicazione === "string" && typeof x.fine_pubblicazione === "string") : [];
    available = true;
    el("current-total").textContent = current.length.toLocaleString("it-IT");
    el("history-total").textContent = history.length.toLocaleString("it-IT");
    el("last-update").textContent = updated.toLocaleString("it-IT", {dateStyle:"medium",timeStyle:"short",timeZone:"Europe/Rome"});
    // Il massimo intervallo programmato fra due controlli è 12 ore.
    // Una tolleranza di 2 ore evita falsi allarmi durante la notte.
    const stale = Date.now() - updated.getTime() > 14 * 3600000;
    if (data.stato !== "ok" || stale) {
      const message = data.stato !== "ok"
        ? "L'ultima acquisizione automatica non è riuscita: le pubblicazioni correnti potrebbero essere incomplete. Consulta l'Albo ufficiale. L'archivio registrato resta consultabile."
        : "Aggiornamento automatico in ritardo: l'ultimo controllo risale a oltre 14 ore fa. I dati mostrati potrebbero non riflettere le ultime pubblicazioni. Verifica l'Albo ufficiale.";
      el("alert").textContent = message;
      appendManualRefreshLink();
      el("alert").hidden = false;
      el("last-update").closest(".metric").classList.add("metric-late");
    }
    switchTab("current");
  } catch (error) {
    el("current-total").textContent = "—";
    el("history-total").textContent = "—";
    el("last-update").textContent = "Non disponibile";
    el("result-count").textContent = "Dati non disponibili";
    el("alert").textContent = "Il servizio non è al momento disponibile. Consulta l'Albo Pretorio ufficiale.";
    appendManualRefreshLink();
    el("alert").hidden = false;
    el("items").replaceChildren();
    el("empty").hidden = true;
    console.error(error);
  } finally {
    if (refresh) {
      refresh.disabled = false;
      refresh.textContent = "Ricarica dati";
    }
  }
}
for (const name of ["current", "history"]) el("tab-" + name).addEventListener("click", () => {if (available) switchTab(name);});
el("search").addEventListener("input", () => {if (available) draw();});
el("year").addEventListener("change", () => {if (available) draw();});
el("reset").addEventListener("click", () => {el("search").value=""; el("year").value="all"; if (available) draw();});
el("refresh-data").addEventListener("click", () => load());
load();
