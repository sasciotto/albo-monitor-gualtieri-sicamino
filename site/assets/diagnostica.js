"use strict";
/* Stato sintetico derivato solo dai controlli pubblici. Non certifica la fonte ufficiale. */
(function(global) {
  const MAX_AGE_MS = 14 * 60 * 60 * 1000;
  const FUTURE_TOLERANCE_MS = 5 * 60 * 1000;
  function timestamp(value, now) {
    if (typeof value !== "string" || !value) return null;
    const time = Date.parse(value);
    return Number.isFinite(time) && time <= now + FUTURE_TOLERANCE_MS ? time : null;
  }
  function result(level, label, detail) {
    return {level, label, detail};
  }
  function evaluate(data, now = Date.now()) {
    if (!data || typeof data !== "object" || !Number.isFinite(now)) {
      return result("error", "Dati non disponibili", "Impossibile verificare lo stato del servizio.");
    }
    const updated = timestamp(data.aggiornato_utc, now);
    if (updated === null) {
      return result("error", "Stato non verificabile", "La data dell'ultimo controllo è assente o non valida.");
    }
    if (data.stato !== "ok") {
      return result("error", "Acquisizione non riuscita", "L'ultimo controllo ha segnalato un problema.");
    }
    const success = timestamp(data.monitoraggio?.ultimo_successo_utc, now);
    if (success === null) {
      return result("warning", "Verifica necessaria", "La data dell'ultima acquisizione riuscita non è verificabile.");
    }
    if (now - updated > MAX_AGE_MS || now - success > MAX_AGE_MS) {
      return result("warning", "Aggiornamento in ritardo", "L'ultima acquisizione riuscita risale a oltre 14 ore fa.");
    }
    const quality = data.qualita;
    if (!quality || quality.paginazione_completa !== true) {
      return result("warning", "Scansione da verificare", "Non è confermata la lettura completa delle pagine dell'Albo.");
    }
    if (Array.isArray(quality.anomalie) && quality.anomalie.length > 0) {
      if (quality.anomalie.includes("riduzione_significativa")) {
        return result("warning", "Riduzione delle pubblicazioni da verificare",
          "Il numero di atti rilevati è diminuito significativamente rispetto al controllo precedente.");
      }
      if (quality.anomalie.includes("tipologie_generiche")) {
        const generic = quality.tipologie_generiche;
        const total = Array.isArray(data.pubblicazioni) ? data.pubblicazioni.length : 0;
        const valid = Number.isInteger(generic) && generic >= 0 && total > 0 && generic <= total;
        const detail = valid ?
          generic + " atti su " + total + " (" + (generic * 100 / total).toFixed(1).replace(".", ",") +
          "%) hanno la categoria generica “Atto amministrativo”. L'acquisizione risulta riuscita." :
          "Molti atti hanno una categoria generica. L'acquisizione risulta riuscita.";
        return result("warning", "Classificazione da approfondire", detail);
      }
      return result("warning", "Altre anomalie da verificare",
        "Il controllo segnala dati da approfondire nella pagina dedicata.");
    }
    return result("success", "Controllo regolare", "Acquisizione recente e scansione completata, secondo i controlli disponibili.");
  }
  global.AlboDiagnostica = {evaluate};
})(globalThis);
