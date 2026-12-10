# Portale Albo Monitor – Pubblicazioni e archivio storico

Il sito è pubblicato su GitHub Pages all'indirizzo:
https://sasciotto.github.io/albo-monitor-gualtieri-sicamino/

## Architettura

Il repository pubblico acquisisce tre volte al giorno l'Albo tramite GitHub Actions. Il sito presenta due viste:

- **Pubblicazioni correnti**: titolo originale, codice, **data emissione (Data atto)** quando disponibile, sola **scadenza della pubblicazione**, collegamento alla fonte ufficiale.
- **Archivio storico**: indice progressivo di tutti i rilevamenti pubblicabili dal momento dell'attivazione, con codice, categoria, argomento controllato, data dell'atto quando disponibile, date di pubblicazione e collegamento ufficiale. Durante il periodo corrente può mostrare il titolo rilevato in quella esecuzione; una volta scaduto, mostra un'etichetta sintetica (non l'originale).

Non è un archivio retroattivo di tutti gli atti degli anni precedenti: lo storico parte dalla prima esecuzione del nuovo workflow, salvo eventuali importazioni future verificate.

La data di emissione deriva dalla voce **"Data atto"** delle pagine di dettaglio istituzionali; non viene confusa con l'inizio pubblicazione. L'estrazione consulta fino a 90 pagine di dettaglio per esecuzione (massimo 3 richieste parallele) e memorizza nel file storico soltanto la data verificata. Se non è presente o il sito non risponde, il portale visualizza **Non disponibile** e non inventa il valore. Le date già acquisite sono riutilizzate nei controlli successivi. Nelle schede web appare solo la **scadenza** della pubblicazione; l'inizio resta nei dati interni per distinguere le pubblicazioni correnti.

L'archivio cumulativo è contenuto in `history/index.json` ed è aggiornato automaticamente dal workflow `.github/workflows/publish-pages.yml`. Il job richiede **contents: write** per registrare gli aggiornamenti dell'indice storico; non sono necessarie credenziali Telegram. La pagina è costruita da un artefatto statico `site/data/albo.json`, non salvato nel repository. Gli aggiornamenti sono programmati **tre volte al giorno, alle 05:17, 11:17 e 17:17 UTC**, corrispondenti alle **06:17, 12:17 e 18:17 italiane in inverno** e alle **07:17, 13:17 e 19:17 in estate**. GitHub può ritardare l'avvio o omettere completamente alcune esecuzioni programmate, anche se il cron è corretto. Le tre fasce sono configurate come eventi separati con fuso orario UTC esplicito, senza cambiare gli orari. L'aggiornamento effettivo del sito avviene al termine di acquisizione e pubblicazione.

## Sicurezza e protezione dati

Lo storico in Git **non contiene titoli originali degli atti** o dati dei richiedenti. Registra esclusivamente un numero di repertorio nel formato ammesso, una categoria amministrativa ricavata da un vocabolario controllato, un argomento generale ricavato da parole chiave, data dell'atto quando verificata, date di pubblicazione e un collegamento all'Albo istituzionale. Lo stesso filtro di sensibilità utilizzato da Telegram esclude le pubblicazioni segnalate. Non vengono pubblicati documenti PDF o allegati.

Gli identificativi, i collegamenti e anche i titoli correnti possono comunque consentire di individuare persone: **questa misura non è una garanzia di conformità al GDPR**. Occorre una valutazione della base giuridica, della minimizzazione e dell'eventuale conservazione. Ricordare che il contenuto committato in Git può permanere nella cronologia anche dopo la cancellazione dal file corrente: evitare di caricare informazioni riservate o nominative nello storico.

Le date degli atti sono interpretate nella zona oraria **Europe/Rome**. Gli atti con data iniziale futura, senza date verificabili o segnalati dal filtro non sono pubblicati. Se lo scraping fallisce, il sito segnala il problema, mantiene il precedente indice storico e non mostra pubblicazioni correnti potenzialmente obsolete.

## Aspetto e accessibilità

Il sito utilizza schede responsive al posto della vecchia tabella larga. Su smartphone le informazioni sono disposte verticalmente. Sono disponibili la ricerca per testo o codice, il filtro per anno e i pulsanti per passare fra le due viste. I contenuti dinamici sono inseriti come testo, non come HTML.

## Verifica del funzionamento

1. Nel repository pubblico aprire **Actions → Portale Albo Monitor (GitHub Pages)**.
2. Controllare che i job **build** e **deploy** siano verdi.
3. Aprire il sito, verificare entrambe le viste, ricerca, date e collegamenti.
4. Controllare `history/index.json`: deve contenere soltanto codici, categorie, argomenti, date e URL.
5. Controllare il sito da uno smartphone.

Il repository privato usato per le notifiche Telegram non viene modificato.

## Diagnostica degli aggiornamenti mancati

La data **Ultimo controllo effettuato** indica l'ultima acquisizione riuscita o tentata e **non** implica che il Comune abbia pubblicato nuovi atti. Trascorse oltre **14 ore** dall'ultimo controllo, il sito evidenzia un avviso di ritardo: il massimo intervallo programmato è 12 ore, più una tolleranza di due ore.

Verifica nel repository **Actions → Portale Albo Monitor (GitHub Pages)** che esistano esecuzioni con evento **schedule** alle tre fasce giornaliere. In assenza di tali esecuzioni il codice di scraping non è partito: è un problema di attivazione/schedulazione GitHub, non una conferma che non esistano nuove pubblicazioni. Aprire il workflow e premere **Run workflow** per forzare un controllo; controllare i job verdi **build** e **deploy**.

Nel log di **Acquisisci i dati e aggiorna archivio** il riepilogo indica quanti atti correnti sono stati selezionati, quante voci compongono l'archivio e quanti codici sono comparsi per la prima volta nello storico. La verifica automatica aggiunge anche il controllo di sintassi JavaScript.

Se per più fasce consecutive il workflow non viene avviato, consultare la documentazione GitHub sul comportamento non garantito degli eventi `schedule` e valutare un servizio esterno di schedulazione per generare chiamate autenticare a `workflow_dispatch` (richiede configurazione e token dedicato).

## Gestione dei controlli in ritardo

Se il cron GitHub non parte e il sito mostra l'avviso di ritardo, il proprietario può aprire [Portale Albo Monitor (GitHub Pages)](https://github.com/sasciotto/albo-monitor-gualtieri-sicamino/actions/workflows/publish-pages.yml) e scegliere **Run workflow**. È una misura manuale di ripristino, non un'automazione alternativa.

La pagina esclude dai **correnti** gli atti scaduti in base alla data odierna del fuso `Europe/Rome`, anche se il file JSON risale a un controllo precedente. Non elimina retroattivamente atti dallo storico. Il messaggio di ritardo rimane visibile oltre 14 ore dall'ultima acquisizione perché il portale non può garantire aggiornamenti in assenza di nuove esecuzioni GitHub.

## Ricarica dati e aggiornamento del browser

Il pulsante **Ricarica dati** legge nuovamente il file JSON già pubblicato su Pages, aggiungendo un parametro univoco a ogni richiesta per evitare copie memorizzate nel browser e nella cache. **Non avvia una nuova acquisizione dal Comune:** se l'ultimo workflow è vecchio, bisogna avviare un nuovo `Run workflow` su GitHub. All'apertura della pagina il file viene letto senza riutilizzare una copia locale. Se dopo una pubblicazione GitHub riuscita si visualizza ancora la versione precedente del sito, ricaricare la scheda del browser o aprirla in navigazione privata.
