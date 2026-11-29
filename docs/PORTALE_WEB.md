# Portale Albo Monitor – Pubblicazioni e archivio storico

Il sito è pubblicato su GitHub Pages all'indirizzo:
https://sasciotto.github.io/albo-monitor-gualtieri-sicamino/

## Architettura

Il repository pubblico acquisisce tre volte al giorno l'Albo tramite GitHub Actions. Il sito presenta due viste:

- **Pubblicazioni correnti**: titolo originale, codice, **data emissione (Data atto)** quando disponibile, sola **scadenza della pubblicazione**, collegamento alla fonte ufficiale.
- **Archivio storico**: indice progressivo di tutti i rilevamenti pubblicabili dal momento dell'attivazione, con codice, categoria, argomento controllato, data dell'atto quando disponibile, date di pubblicazione e collegamento ufficiale. Durante il periodo corrente può mostrare il titolo rilevato in quella esecuzione; una volta scaduto, mostra un'etichetta sintetica (non l'originale).

Non è un archivio retroattivo di tutti gli atti degli anni precedenti: lo storico parte dalla prima esecuzione del nuovo workflow, salvo eventuali importazioni future verificate.

La data di emissione deriva dalla voce **"Data atto"** delle pagine di dettaglio istituzionali; non viene confusa con l'inizio pubblicazione. L'estrazione consulta fino a 90 pagine di dettaglio per esecuzione (massimo 3 richieste parallele) e memorizza nel file storico soltanto la data verificata. Se non è presente o il sito non risponde, il portale visualizza **Non disponibile** e non inventa il valore. Le date già acquisite sono riutilizzate nei controlli successivi. Nelle schede web appare solo la **scadenza** della pubblicazione; l'inizio resta nei dati interni per distinguere le pubblicazioni correnti.

L'archivio cumulativo è contenuto in `history/index.json` ed è aggiornato automaticamente dal workflow `.github/workflows/publish-pages.yml`. Il job richiede **contents: write** per registrare gli aggiornamenti dell'indice storico; non sono necessarie credenziali Telegram. La pagina è costruita da un artefatto statico `site/data/albo.json`, non salvato nel repository. Gli aggiornamenti sono programmati **tre volte al giorno, alle 05:17, 11:17 e 17:17 UTC**, corrispondenti alle **06:17, 12:17 e 18:17 italiane in inverno** e alle **07:17, 13:17 e 19:17 in estate**. GitHub può ritardare l'avvio o non garantire la puntualità assoluta. L'aggiornamento effettivo del sito avviene al termine di acquisizione e pubblicazione.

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
