# Portale web Albo Monitor

Il portale viene generato da GitHub Actions e pubblicato su **GitHub Pages**. Non richiede server o computer acceso. Il repository operativo privato e l'automazione Telegram non vengono modificati.

Indirizzo: https://sasciotto.github.io/albo-monitor-gualtieri-sicamino/

## Pubblicazione giornaliera

Ogni giorno alle **05:17 UTC** il workflow `.github/workflows/publish-pages.yml` visita l'Albo di Gualtieri Sicaminò, seleziona le pubblicazioni con inizio e fine compatibili con la data corrente e genera `site/data/albo.json` durante il build. Il file JSON è caricato come artifact di Pages: **non viene salvato nel repository**. GitHub può ritardare una schedulazione.

La pagina web mostra, nell'ordine:
1. **Codice dell'atto** (repertorio di formato amministrativo ammesso).
2. **Titolo** così come rilevato dallo scraper, dopo normalizzazione degli spazi.
3. **Inizio pubblicazione** e **fine pubblicazione**, ricavate dall'Albo e visualizzate nel formato italiano GG/MM/AAAA (nel JSON in ISO YYYY-MM-DD).
4. **Approfondimento**, un collegamento HTTPS verso la pagina del medesimo dominio istituzionale, oppure all'Albo generale se manca un collegamento di dettaglio.

La ricerca sul sito funziona per codice e titolo.

## Precauzioni di pubblicazione

Il portale utilizza **lo stesso filtro automatico di sensibilità del riepilogo Telegram** (`albo_monitor.report.is_sensitive`), escludendo gli atti segnalati. Scarta inoltre atti senza date di pubblicazione verificabili, scaduti o non ancora pubblicati, codici non numerici secondo la regola prevista e titoli vuoti. Non esporta database SQLite, documenti, allegati, nomi dei richiedenti o archivi storici.

**Il filtro per parole chiave non garantisce l'assenza di dati personali nei titoli.** L'esposizione dei titoli in un portale indipendente richiede una verifica della liceità del trattamento e della base giuridica. Per una messa in esercizio su larga scala è opportuno definire una revisione dei titoli o una politica redazionale più restrittiva. La pagina ha `noindex`, ma ciò non equivale a riservatezza.

Il portale è **indipendente e non ufficiale**. Non conferisce effetti di pubblicità legale: la fonte autentica resta l'Albo Pretorio del Comune. Se l'acquisizione fallisce, viene pubblicato un indice vuoto con stato di indisponibilità, non una copia obsoleta.

## Come verificare la pubblicazione

1. Nel repository pubblico aprire **Actions → Portale Albo Monitor (GitHub Pages)**.
2. Verificare che i job **build** e **deploy** siano verdi.
3. Aprire https://sasciotto.github.io/albo-monitor-gualtieri-sicamino/ e controllare codice, titolo, date di inizio e fine pubblicazione, link di approfondimento e ricerca.
4. Verificare i dati e il comportamento anche da cellulare.

Per adattare il sistema a un altro Comune occorre controllare la compatibilità dello scraper e adattare i controlli sul dominio ufficiale nello script Python e nel codice JavaScript.
