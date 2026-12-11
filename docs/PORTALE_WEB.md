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


## Centro di monitoraggio

Il pannello **Centro di monitoraggio** mostra l'ultima acquisizione riuscita, la
prossima fascia programmata e quanti nuovi riferimenti sono stati identificati
nell'ultimo controllo. Espandendo la cronologia si visualizzano gli esiti e i
conteggi di dieci controlli. Il registro cumulativo si trova in
`history/monitor.json` e conserva solamente orari, esiti e contatori,
senza titoli, allegati o informazioni sui richiedenti.

Il controllo di riserva, definito in
`.github/workflows/watchdog-pages.yml`, viene programmato ogni quattro ore.
Interroga le ultime esecuzioni GitHub e, se da oltre 14 ore manca un controllo
riuscito e non ci sono tentativi recenti, invia una richiesta autorizzata per
eseguire il workflow principale. Usa il token temporaneo `GITHUB_TOKEN` del
repository, senza segreti esterni. **Anche questo controllo dipende dalla
schedulazione di GitHub Actions e non garantisce puntualità assoluta.**

## Ricerca avanzata e archivio storico

Le schede **Pubblicazioni correnti** e **Archivio storico** mantengono codice,
data di emissione quando presente, scadenza e collegamento al sito ufficiale.
La sezione espandibile **Ricerca avanzata e filtri** permette di combinare
parole chiave, anno, mese, categoria, argomento, intervallo di date di
pubblicazione, stato degli atti per l'archivio e ordinamento.
I risultati vengono mostrati in gruppi di 25, con pulsante
**Mostra altri risultati**. Tutti i filtri funzionano nel browser:
non è richiesta alcuna registrazione e nessuna query viene inviata
a un servizio terzo.

## Novità, RSS e avvisi

La sezione **Novità** include solo pubblicazioni ancora correnti che
sono state identificate per la prima volta negli ultimi sette giorni.
Il campo `rilevato_il` è memorizzato soltanto per gli atti nuovi
dopo l'introduzione della funzione: le vecchie registrazioni non sono
etichettate retroattivamente come nuove.

Il file `site/feed.xml` viene generato dopo ogni acquisizione riuscita.
È un feed **RSS 2.0** che pubblica soltanto codice, categoria,
argomento generale e collegamento istituzionale; non distribuisce i
titoli originali. Il feed non è un archivio permanente di titoli:
gli atti scaduti vengono esclusi alla successiva generazione.
I lettori RSS esterni possono trattenere copie del contenuto
già scaricato: il portale non può controllarne la conservazione.

Il pulsante **Attiva avvisi nella scheda** chiede il consenso
del browser, se disponibile. Le notifiche aggregate indicano
esclusivamente il numero di nuovi atti e funzionano solo
quando il sito rimane aperto. La preferenza e i codici già visti
sono conservati esclusivamente nella memoria locale del browser;
non vengono raccolti email, numeri telefonici o informazioni sugli
utenti. Non si tratta di notifiche push a sito chiuso.

## Test e controlli di sicurezza

Prima del deploy il workflow verifica:
- test Python della generazione del sito, migrazione dello storico e rilevamento dei nuovi atti;
- test del watchdog senza accessi alla rete;
- coerenza fra identificativi HTML e script JavaScript;
- sintassi JavaScript con Node.js;
- struttura JSON del portale, corrispondenza con lo storico e validità XML del feed RSS.

Se l'acquisizione fallisce, l'esecuzione principale risulta non riuscita
e la versione precedente del sito resta disponibile, con segnalazione
di ritardo dopo 14 ore dall'ultima acquisizione.
I nuovi dati storici permanenti non includono titoli originali.
Il filtro automatico non elimina ogni possibile rischio privacy:
occorre mantenere una valutazione editoriale e giuridica continua.

## Utilizzo essenziale

Aprire il sito e verificare lo stato nel pannello iniziale.
Scegliere **Pubblicazioni correnti**, **Archivio storico** o **Novità**;
usare la ricerca rapida o espandere i filtri.
Per seguire gli atti utilizzare il **feed RSS** oppure,
quando supportato, attivare gli avvisi nella scheda.
Il pulsante **Ricarica dati** legge la versione già presente su
GitHub Pages e non effettua una nuova acquisizione dal Comune.
Se il centro di monitoraggio segnala un ritardo, aprire
GitHub Actions e utilizzare **Run workflow**.


## Qualità dei dati e registro delle variazioni

Il lettore conserva le celle vuote e associa le colonne alle loro intestazioni
quando presenti; in caso di intestazioni incomplete segnala un errore invece
di spostare i dati fra le colonne. La scansione prosegue fino al termine
verificabile dell'elenco (massimo 30 pagine per impostazione predefinita).
In presenza di paginazione non conclusa, nessun atto leggibile o un numero
eccessivo di date assenti, non viene pubblicato un nuovo pacchetto del sito.

Il pannello "Qualità dell'acquisizione" mostra soltanto contatori aggregati:
pagine, righe esaminate, date mancanti, voci escluse e classificazioni
generiche, oltre a segnalazioni di variazioni quantitative sospette.
Questi indicatori non certificano la completezza assoluta dell'Albo ufficiale.

Il riconoscimento delle categorie usa prima la tipologia proveniente dalla
fonte, quindi, solo quando questa non è specifica, le denominazioni formali
all'inizio dell'oggetto (es. Determina, Deliberazione, Ordinanza, Decreto,
Avviso, Bando). Quando non è possibile dedurre una tipologia in modo
prudente viene mantenuta la voce "Atto amministrativo".

Il "Registro delle variazioni" confronta le ultime due istantanee complete
di pubblicazioni correnti. Rileva nuovi riferimenti, cambi di scadenza,
riclassificazioni e riferimenti che non compaiono più prima della scadenza.
Questi ultimi eventi NON dimostrano la revoca di un atto: vanno verificati
sulla fonte ufficiale. Alla prima acquisizione viene creata un'istantanea
di riferimento senza inventare modifiche retroattive.

Archivi di servizio:
- history/index.json: indice storico già esistente;
- history/monitor.json: cronologia degli esiti;
- history/snapshot.json: istantanea con solo codice, categoria e date;
- history/changes.json: fino a 300 eventi sintetici senza titoli o collegamenti.

La pagina mostra i 15 eventi più recenti. I codici possono consentire di
risalire ad atti riferiti a persone: la minimizzazione richiede comunque
verifica periodica della legittimità della conservazione e della diffusione.

I test verificano anche la conservazione delle celle vuote, il rilevamento
delle colonne riordinate, il limite della paginazione, la classificazione
dei titoli e l'assenza di titoli integrali nel registro delle variazioni.


## Prima integrazione dell'Osservatorio amministrativo (dicembre 2026)

La nuova area **Osservatorio amministrativo** presenta tre viste.

**Riepiloghi:** conteggi e argomenti delle pubblicazioni correnti, con una
selezione di atti pubblicati negli ultimi sette giorni. I criteri sono data,
categoria e argomento: non si tratta di una graduatoria di importanza politica.
La voce **Comprendi il titolo** mostra definizioni generali di espressioni
amministrative ricorrenti. Non pretende di riassumere l'intero provvedimento
o di conoscere importi e decisioni assenti dal titolo.

**Calendario:** navigazione per mese e giorno, con filtri Tutte le date,
Lavori e procedure, Consiglio comunale. Vengono mostrate solamente le date
di emissione reperite, quelle di inizio/fine pubblicazione e le convocazioni
consiliari esplicitamente registrate. La scadenza della pubblicazione
**non** corrisponde necessariamente alla scadenza di una gara o alla fine
effettiva dei lavori. Gli eventi di archivio scaduti mostrano solo
etichette sintetiche, mai il titolo originale.

**Consiglio comunale:** inizialmente vengono mostrate le convocazioni
verificate del 16 e 30 novembre 2026, con collegamento alla fonte.
Il file di curatela controllata è \`site/data/sedute.json\`: contiene
data, ora, tipo di seduta e collegamento istituzionale, senza trascrizioni
o allegati. I documenti riconducibili al Consiglio sono individuati
dalla tipologia ufficiale e, per atti correnti, da riferimenti espliciti
nel titolo. Se una deliberazione è datata nel giorno della seduta,
la pagina la mostra come atto datato, non come prova di discussione.
I singoli punti dell'ordine del giorno e gli interventi **non sono
ancora ricostruiti automaticamente**: occorre accedere agli allegati,
leggere i verbali e verificarli singolarmente.

La nuova interfaccia è realizzata con \`site/assets/osservatorio.js\`
e resta separata dal portale preesistente. Il codice non utilizza
servizi esterni, chiavi o sistemi di profilazione. I test
\`tests/test_osservatorio.js\` verificano glossario, calendario,
filtri per lavori, consiglio e trattamento prudente dei titoli scaduti.
La pubblicazione verifica anche il formato del registro sedute e
l'appartenenza degli URL al sito ufficiale.


## Analisi amministrativa estesa: interpretazione, documenti, sedute e procedure

Questa estensione si sviluppa su **tre livelli separati**, per evitare di
confondere una spiegazione lessicale con la conoscenza del testo ufficiale.

### Livello A – spiegazione orientativa dal titolo (attivo)

Le schede correnti mantengono **Comprendi il titolo**, con spiegazioni
prudenti e limiti espliciti. Questo non equivale a una lettura del documento.
In assenza di testo verificato non vengono dedotti importi, beneficiari,
effettiva aggiudicazione, avanzamento o completamento di lavori.

### Livello B – correlazioni tra procedure (attivo, con limiti)

Il generatore \`scripts/analisi_amministrativa.py\` ricerca negli atti
**ancora correnti** gli identificativi CUP/CIG che compaiono esplicitamente
nei titoli. La sezione **Procedure e lavori** raggruppa solamente almeno
**due atti con lo stesso identificativo valido**. Presenta codici, date,
fonti e fasi *richiamate nel titolo*, non stati reali di cantiere.

Quando un CUP/CIG non appare nel titolo, quando esiste un solo atto
riconducibile oppure quando gli atti sono scaduti, il sistema non
ricostruisce collegamenti. Questa limitazione protegge da correlazioni
inventate. Le date del calendario **non** equivalgono alle scadenze
contrattuali o all'inizio/fine dei lavori.

### Livello C – analisi documentale assistita e verifica editoriale

Il file \`editorial/approvate.json\` contiene inizialmente una lista vuota.
Il sito mostra una **Sintesi documentale verificata** solo se per un
atto ancora corrente esiste una scheda con:
- codice, inizio pubblicazione e URL istituzionale corrispondenti all'atto;
- \`stato: "approvato"\` e \`verifica_documentale: true\`;
- \`approvato_il\` valido e tre campi testuali controllati:
  \`spiegazione\`, \`cosa_emerge\`, \`cosa_non_si_sa\`.

Il generatore non pubblica schede in stato *bozza*, schede senza verifica
documentale o relative ad atti non correnti. Verifica inoltre la presenza
di email, codici fiscali, IBAN, numeri di telefono e marcatori HTML.
**Non è una garanzia completa di anonimizzazione**: prima del commit è
indispensabile una valutazione umana del contenuto e della liceità
della pubblicazione. Qualunque contenuto committato in un repository
pubblico può restare raggiungibile nella cronologia Git anche dopo
una successiva cancellazione.

### Modulo facoltativo di linguaggio naturale

Lo script \`scripts/bozze_assistite.py\` è preparato per produrre
localmente delle **bozze**, senza toccare il sito. Non è invocato dal
workflow GitHub Pages e non viene attivato automaticamente.

1. Preparare sul proprio dispositivo un file
   \`input_privati/richiesta.json\`, con struttura:
   \`{"schema":1,"documenti":[{"codice":"123/2026","inizio_pubblicazione":"2026-12-10","fonte":"https://comune.gualtieri.me.it/albo-pretorio","estratto_pubblico_approvato":"Testo dell'estratto pubblico gia' rivisto, con contenuto amministrativo generico e nessun dato personale.","revisione_privacy":true,"consenso_invio_esterno":true}]}\`.
   Il codice e la data nell'esempio sono fittizi. Il file privato
   **non va caricato nel repository pubblico**.
2. Con Python 3.12 eseguire il controllo *senza trasmissione*:
   \`PYTHONPATH=scripts python scripts/bozze_assistite.py --input input_privati/richiesta.json\`.
3. Solo dopo un'autorizzazione esplicita, configurare in un ambiente
   locale sicuro \`OPENAI_API_KEY\`, \`OPENAI_MODEL\` e
   \`ALBO_ANALISI_ESTERNA=abilitata\`; l'opzione \`--invia\`
   effettua le chiamate API. Il costo varia in base al modello e al testo.
   Il parametro \`store: false\` evita la memorizzazione volontaria
   delle risposte come oggetti persistenti nell'API, ma non elimina
   tutti gli obblighi di protezione dei dati e di valutazione del fornitore.
4. Le bozze vengono scritte in \`bozze/analisi.json\` e **non
   sono pubblicate**, anche dopo l'esecuzione dello script.
   Un revisore deve confrontare ogni affermazione con le fonti e
   predisporre autonomamente un'eventuale scheda editoriale approvata.

I percorsi \`bozze/\` e \`input_privati/\` sono esclusi da Git tramite
\`.gitignore\`. Non esiste un endpoint API pubblico e le chiavi non
sono inserite nel sito web, negli script versionati o nei file JSON.

### Consiglio comunale: punti previsti, discussi e deliberati

Il registro \`site/data/sedute.json\` supporta ora la pubblicazione
di \`punti_verificati\`, ma **resta vuoto** fino alla verifica di una
fonte ufficiale. Gli stati ammessi sono:
- \`previsto\`: risulta dall'ordine del giorno;
- \`discusso_documentato\`: risulta da un verbale verificato;
- \`deliberato_documentato\`: risulta da una deliberazione verificata.

Ogni punto richiede \`titolo_sintetico\` e \`fonte\` ufficiale.
Non bisogna dedurre un voto o una discussione dalla sola convocazione.
Non viene svolta alcuna elaborazione automatica di PDF, allegati o
trascrizioni delle sedute nella presente fase.

### Test ed evoluzione

I test impediscono di pubblicare schede non approvate, correlazioni senza
almeno due atti correnti, dati eccedenti nei collegamenti e punti
consiliari con fonti non ufficiali. I test del modulo esterno sono
svolti senza chiamare servizi reali.

**Non ancora attivati**: lettura integrale sistematica degli atti e dei
PDF, estrazione/trascrizione automatica degli interventi, invio a un
modello esterno durante gli aggiornamenti programmati e pubblicazione
automatica di riassunti. Queste attività richiedono una valutazione
privacy e fonti appropriate, oltre a un eventuale modello/chiave API.


## Hardening del portale pubblico - dicembre 2026

**Storico e RSS:** i link descrittivi delle pubblicazioni non vengono piu'
mantenuti nei 112 riferimenti storici. Al loro posto rimane l'URL generale
dell'Albo. Gli atti ancora correnti conservano nel sito il loro link diretto;
per un atto scaduto bisogna cercare il codice sulla fonte ufficiale. Il feed
RSS non distribuisce indirizzi contenenti slug descrittivi.

**Cronologia Git:** il ramo attuale non contiene piu' i precedenti URL
descrittivi nel file di archivio, ma i vecchi commit e le copie esterne
potrebbero conservarli. Non e' stata riscritta la cronologia condivisa.
La valutazione di una bonifica richiede un responsabile del trattamento.

**Approvazione delle sintesi:** non e' sufficiente lo stato approvato.
La scheda deve indicare un identificativo del revisore, la data della
verifica, l'attestazione di revisione privacy e da uno a cinque
riferimenti precisi al documento. Le date e i riferimenti vengono
mostrati nel sito; l'ID del revisore resta nel file redazionale.
Tale controllo non sostituisce una verifica umana realmente eseguita.

**Telegram pubblico:** il workflow settimanale e' protetto dalla
variabile ALBO_PUBLIC_TELEGRAM_ENABLED. Senza impostarla a true
non effettua invii; il repository privato non viene modificato.
L'invio evita di includere token o risposte grezze nei messaggi di errore.

**Altri controlli:** casi di test su privacy, dati identificativi, link
storici, RSS e credenziali Telegram. Sono predisposte proposte automatiche
di aggiornamento delle dipendenze tramite Dependabot.

**Interventi operativi ancora da decidere:** base giuridica, periodo di
conservazione dei metadati storici, eventuale bonifica Git e protezione
del branch principale mediante revisioni indipendenti.


## Organizzazione del sito in tre pagine

Albo Monitor e' diviso in tre sezioni autonome ma collegate dalla
navigazione principale.

**Pubblicazioni** (`site/index.html`, pagina iniziale):
la funzione principale **Esplora le pubblicazioni** appare in testa,
prima dei contatori riassuntivi. Conserva schede per pubblicazioni
correnti, archivio storico e novita'; ricerca semplice e avanzata,
date, filtri, RSS e notifiche facoltative. Il comando
**Comprendi il titolo** rimane disponibile per gli atti correnti.
In fondo sono presenti accessi diretti alle altre due sezioni.

**Controllo** (`site/controllo.html`): ospita il Centro di
monitoraggio, la Qualita' dell'acquisizione e il Registro delle
variazioni. Le informazioni provengono dal medesimo file pubblico
`data/albo.json`; `site/assets/controllo.js` carica e aggiorna
i tre pannelli e segnala eventuali ritardi oltre 14 ore.

**Osservatorio** (`site/osservatorio.html`): comprende i riepiloghi
dell'attivita' amministrativa, calendario navigabile, Consiglio
comunale e Procedure e lavori. `site/assets/osservatorio-page.js`
carica autonomamente `data/albo.json` e delega la visualizzazione
al modulo esistente `site/assets/osservatorio.js`.
Il registro delle sedute rimane in `site/data/sedute.json`.

Le tre pagine condividono la stessa grafica e il menu adattabile
a smartphone. I percorsi JSON, archivio e fonti istituzionali
non vengono duplicati. Le schede dell'Osservatorio non vengono
caricate nella home, per lasciare la ricerca prioritaria e veloce.

Nel workflow GitHub Pages vengono controllate la sintassi dei
quattro file JavaScript, l'esistenza degli elementi HTML utilizzati
dagli script, la navigazione fra tutte le pagine e la completezza
dei moduli nel pacchetto da pubblicare.


## Indicatore diagnostico sintetico in homepage

La pagina iniziale mostra sotto la consultazione delle pubblicazioni
un indicatore compatto **Stato diagnostico del servizio** con
l'ultima acquisizione riuscita e un accesso alla pagina Controllo.
Non sostituisce il monitoraggio dettagliato e non certifica la
completezza assoluta dell'Albo istituzionale.

La classificazione deriva esclusivamente dal pacchetto pubblico
`data/albo.json`, senza richieste a servizi esterni e senza invio
di dati a modelli linguistici. Gli esiti previsti sono:

- **Controllo regolare:** ultimo controllo riuscito, pacchetto e
  acquisizione recente entro 14 ore, paginazione completata e nessuna
  anomalia quantitativa dichiarata.
- **Attenzione:** aggiornamento in ritardo, ultimo successo non
  verificabile, paginazione incompleta o anomalie da approfondire.
- **Non disponibile / errore:** caricamento non riuscito, formato/data
  incoerenti oppure esito di acquisizione non riuscito.

L'indicatore si aggiorna durante i ricaricamenti della home e
ricalcola lo stato nel tempo, evitando uno stato verde quando
l'ultima acquisizione è troppo vecchia. Le regole isolate sono
in `site/assets/diagnostica.js` e sono verificate con
`tests/test_diagnostica.js`. Il riquadro è adattabile a smartphone
e rimane secondario rispetto a **Esplora le pubblicazioni**.


### Interpretazione degli avvisi sulla classificazione (dicembre 2026)

La segnalazione `tipologie_generiche` scatta quando almeno 15 atti sono
correnti e oltre il 65% non ha una tipologia amministrativa specifica.
Il riquadro sintetico e la pagina Controllo mostrano quanti atti risultano
classificati in modo generico e la relativa percentuale. L'avviso indica
una **limitazione dei filtri di classificazione**, non un guasto della
scansione o un errore degli atti comunali. Le segnalazioni di riduzione
significativa del numero degli atti restano prioritarie e vengono distinte
da questo indicatore.

La classificazione non viene forzata artificialmente solo per eliminare
l'avviso: l'assegnazione di categorie più specifiche richiede elementi
verificabili nella fonte ufficiale.


## Correzione del classificatore amministrativo (dicembre 2026)

**Causa verificata:** la colonna **Tipologia** dell'Albo comunale utilizza
anche nomi plurali come `Determine Dirigenziali`, `Determine Sindacali`,
`Delibere di Giunta Municipale` e `Ordinanze Sindacali`. La vecchia
ricerca riconosceva solo alcune forme singolari: gli atti venivano
erroneamente inseriti in `Atto amministrativo`.

La classificazione adesso privilegia esplicitamente le diciture ufficiali
singolari e plurali (determinazioni, deliberazioni, ordinanze, avvisi,
gare e decreti). **Le parole contenute nell'oggetto non prevalgono sulla
tipologia pubblicata.** Solo quando quest'ultima non permette una
corrispondenza si usa un incipit formale del titolo; altrimenti resta
la categoria generica. Nessuna deduzione automatica del tipo di atto da
termini come `lavori`, `affidamento` o `bilancio`.

Le categorie riconosciute sostituiscono le precedenti etichette generiche
per gli atti ancora pubblicati. Gli atti storici scaduti non vengono
riclassificati retroattivamente senza nuove fonti e mantengono lo
storico minimizzato. Il Registro delle variazioni potrà mostrare
`Classificazione aggiornata`: riguarda l'etichetta interna del portale,
non necessariamente un cambiamento amministrativo dell'atto.

Nei log tecnici vengono ora stampati soltanto conteggi aggregati di
classificazioni specifiche, generiche e anomalie. I test coprono le
etichette presenti sulla pagina ufficiale, il caso di titoli discordanti
e il flusso di estrazione dall'elenco: non pubblicano nuovi dati personali.


## Pilota per verificare la leggibilita' tecnica dei PDF (dicembre 2026)

Le pagine dell'Albo comunale riportano allegati PDF, spesso ospitati
sul servizio esterno mycity.s3.sbg.io.cloud.ovh.net. Alcuni allegati
sono grandi e possono contenere dati personali.

Il modulo scripts/verifica_pdf.py controlla soltanto due pagine
preselezionate relative a lavori pubblici e bilancio, quando avviato
esplicitamente con --live. Riconosce link PDF, dimensione e accesso
e misura il testo estraibile nelle prime tre pagine.
Un testo scarso e' indicato come testo_scarso_o_scansione:
non costituisce prova che il PDF sia una scansione.
Il pilota non esegue OCR.

I download di PDF di oltre 8 MB sono bloccati, come pure link su host
non autorizzati e redirect. I contenuti vengono elaborati soltanto
in memoria e non sono salvati in repository o artifact.
Nei log vengono mostrati solo contatori aggregati, mai testi,
nomi di persone, URL di allegati o titoli di provvedimenti.
Non viene chiamato nessun modello linguistico.

Il workflow .github/workflows/pdf-pilot.yml e' separato dal portale
Pages: si avvia una volta alla sua introduzione e successivamente
solo su richiesta manuale, senza programmazione periodica.
Un campione inaccessibile produce un esito non conclusivo, non una
conferma della leggibilita'.

OCR, accesso ai documenti su larga scala, analisi intelligente e
pubblicazione di risultati richiedono un progetto successivo con
valutazione privacy e controlli editoriali indipendenti.


### Esito reale del primo pilota PDF - 11 dicembre 2026

Workflow:
https://github.com/sasciotto/albo-monitor-gualtieri-sicamino/actions/runs/48866947177

La verifica ha raggiunto 2 pagine istituzionali su 2 e ha individuato
un PDF per ciascuna. Su due allegati preselezionati:
- 1 PDF supera il limite temporaneo di 8 MB e non e' stato analizzato.
- 1 PDF e' stato letto senza errori ma ha prodotto meno di 120 caratteri
  estratti dalle prime tre pagine: stato testo_scarso_o_scansione.
- 0 PDF hanno superato la soglia per testo_leggibile.
- 0 allegati sono risultati inaccessibili nel test.

Il risultato non dimostra che l'allegato sia una scansione:
puo' contenere poco testo oppure testo non estraibile con il metodo
utilizzato. Prima dell'analisi AI, sperimentare su un campione
selezionato un controllo della componente immagine e, ove
giuridicamente e tecnicamente ammesso, OCR temporaneo.
Per documenti oltre 8 MB occorrono limiti differenziati e gestione
delle risorse; non disabilitare automaticamente il controllo dimensionale.

La verifica e' stata eseguita in memoria e ha prodotto nei log solo
statistiche aggregate. Non sono stati pubblicati o archiviati i PDF
o il loro testo e non e' stato avviato alcun servizio AI esterno.


## Pilota OCR controllato (dicembre 2026)

Il modulo scripts/ocr_pilota.py estende il precedente pilota di
accessibilita' PDF senza attivare letture automatiche nel sito.
Il campione e' ristretto alle due pagine di atti amministrativi gia'
preselezionate nel modulo verifica_pdf.py (lavori pubblici e bilancio).
La selezione per argomento e titolo non equivale a revisione completa
di assenza di dati personali: e' richiesta un'ulteriore verifica prima
di ampliare il campione.

La prova legge al massimo un PDF entro 8 MB e esegue OCR sulla prima
pagina soltanto. Si prova prima l'estrazione normale con pypdf.
Quando il testo e' scarso, pypdfium2 renderizza la pagina in memoria
(massimo 4 milioni di pixel) e Tesseract italiano esegue OCR in locale
con un timeout di 25 secondi.

Nessun PDF, immagine renderizzata, trascrizione, titolo, link
dell'allegato o identificativo personale viene pubblicato o scritto
nel repository, in un artifact o nei log: soltanto stati e
contatori aggregati. Non vengono utilizzati servizi AI cloud,
OCR esterni o modelli linguistici.

Workflow .github/workflows/ocr-pilot.yml:
- isolato da GitHub Pages e dal sistema Telegram privato;
- esecuzione iniziale sulle modifiche al codice, poi manuale;
- nessuna pianificazione periodica e nessun caricamento di artifact;
- permessi contents: read, test senza rete e limite di 10 minuti.

L'indicazione di testo OCR individuato non prova ne' la qualita' della
trascrizione ne' la correttezza degli atti; un esito insufficiente
non autorizza inferenze sul contenuto del documento. Prima di
elaborare piu' documenti o produrre sintesi occorrono revisione
della base giuridica, privacy, verifiche editoriali, controlli
della provenienza e citazioni puntuali alle pagine dell'atto.

Le dimensioni massime e le esclusioni del pilota restano in vigore:
non viene effettuato download massivo e i PDF di grandi dimensioni
non sono analizzati mediante questo percorso.


### Esito reale del primo pilota OCR — 11 dicembre 2026

Workflow:
https://github.com/sasciotto/albo-monitor-gualtieri-sicamino/actions/runs/48868990651

Il controllo isolato ha completato con successo:
- 2 pagine istituzionali raggiunte, con PDF individuati in entrambe;
- esattamente 1 tentativo OCR sulla prima pagina di un PDF selezionato;
- 1 tentativo con testo significativo rilevato (soglia tecnica di 120
  caratteri alfanumerici riconosciuti);
- 0 errori di rendering o dell'OCR.
Sono stati superati 6 test PDF e 8 test OCR.

Questi risultati verificano il funzionamento del percorso tecnico
ma non l'accuratezza del contenuto riconosciuto. La prova non ha
salvato trascrizioni o documenti e non ha prodotto sintesi AI.
Il passaggio successivo deve prevedere revisione di accuratezza,
citazioni a pagine controllate e verifica privacy prima di ampliare
il numero dei documenti o pubblicare analisi.


## Accuratezza OCR e riferimenti ai PDF (dicembre 2026)

Il benchmark separato scripts/qualita_ocr.py genera localmente una
pagina artificiale in italiano a partire da un testo campione noto,
esegue Tesseract italiano e calcola CER (tasso di errore sui caratteri)
e WER (tasso di errore sulle parole) dopo una normalizzazione dichiarata.
La procedura non usa documenti comunali: il risultato misura
**esclusivamente l'accuratezza sul campione fittizio**. Un risultato
perfetto in tale prova non dimostra l'accuratezza sui PDF reali.

Il pilota OCR dei PDF comunali aggiunge soltanto indicatori aggregati
del TSV di Tesseract: numero di parole individuate e confidenza media
indicativa. La confidenza non e' un tasso di correttezza e non certifica
le affermazioni del documento. Il testo TSV viene elaborato in memoria:
nessuna parola viene esportata, archiviata o mostrata nei log.

### Riferimenti a pagine controllate da un revisore

Per un riferimento utilizzabile in una futura analisi, e' predisposto
scripts/riferimenti_pdf.py. Funziona **solo in locale** senza rete e
senza modelli linguistici; non e' integrato nel workflow Pages.
E' necessaria una verifica umana sul PDF e sulla correttezza della fonte
prima di dichiarare la pagina pertinente.

Procedura:
1. Clonare il repository sul proprio computer e installare il pacchetto
   pypdf (versione almeno 5, inferiore a 7).
2. Eseguire: python scripts/riferimenti_pdf.py --modello
3. Nella cartella locale input_privati copiare il modello come
   riferimenti_da_verificare.json, quindi inserire un PDF sotto
   input_privati/allegati. Non caricare questi file su GitHub.
4. Sostituire il codice dell'atto, la data, la fonte istituzionale e
   il percorso del PDF nel modello. Controllare manualmente che il file
   corrisponda alla pagina istituzionale e che il trattamento sia
   autorizzato. Indicare il revisore, la data, e confermare la
   verifica privacy e la verifica visiva di ciascuna pagina.
5. Eseguire: python scripts/riferimenti_pdf.py --verifica
6. Il risultato locale compare in bozze/riferimenti_verificati.json:
   riferimenti di pagina, sezione, numero totale di pagine, impronta
   del PDF e informazioni minime di revisione. Lo stato rimane
   bozza_da_approvare. Non viene creata alcuna sintesi e nulla viene
   pubblicato automaticamente.

Gli ingressi e le uscite si trovano solo in cartelle ignorate dal
repository. Lo script rifiuta riferimenti oltre il numero di pagine,
file fuori dalla cartella privata, documenti superiori a 8 MB,
documenti cifrati, attestazioni di revisione mancanti e campi di
contenuto OCR o altri estratti inattesi. L'impronta SHA-256 e' solo
un riferimento tecnico locale per identificare esattamente il PDF
revisionato. Non conferma che il testo sia stato letto correttamente.

L'attuale sistema editoriale pubblico continua a richiedere
approvazione esplicita, riferimenti e controllo privacy. Il nuovo
registro delle pagine resta separato: nessuna scheda viene promossa
automaticamente da bozza a documento approvato. Le conferme di
pagina e sezione devono essere verificate nel PDF originale
prima di essere utilizzate per affermazioni amministrative.


## Validazione OCR con trascrizione umana: percorso privato (11 dicembre 2026)

Il controllo reale della qualita' del testo richiede una **trascrizione
di riferimento effettuata da una persona** che abbia consultato la
pagina originale. Un punteggio Tesseract elevato, o il benchmark
artificiale senza errori, non sono validazioni del PDF comunale.
La lettura automatica dei PDF e la revisione editoriale rimangono
operazioni distinte.

### Il campione pilota da revisionare

Il codice 2026001276 (inizio pubblicazione 02/12/2026, determinazione
n. 733 del 01/12/2026, argomento lavori di adeguamento dell'impianto
scolastico) e' una prima candidatura tecnica, non un atto revisionato
o una prova di assenza di dati personali. Non si aggiungono
automaticamente altre fonti, PDF o dati personali al repository.
Il risultato precedente dell'OCR su una prima pagina
(411 parole Tesseract, confidenza indicativa 92,2/100) non misura
quante parole corrispondano al documento originale.

### Guida operativa per la revisione

1. Clonare il repository pubblico su un computer autorizzato.
   Preparare un ambiente Python locale con pypdf, pypdfium2 e Pillow
   e installare Tesseract con il pacchetto lingua italiana.
2. Eseguire python scripts/confronto_ocr_privato.py --modello:
   viene creato esclusivamente
   input_privati/modello_confronto_ocr.json, mai pubblicato.
3. Consultare il dettaglio ufficiale e verificare che la categoria,
   il documento e i dati non presentino criticita' privacy. Se non
   si puo' confermarlo, escludere l'atto senza procedere.
4. Copiare il PDF ufficiale revisionato nella cartella locale
   input_privati/allegati/campione.pdf (limite 8 MB).
   Aprirne visivamente la prima pagina e trascrivere fedelmente
   il suo testo nella cartella
   input_privati/trascrizioni/pagina_1.txt (minimo 60 parole,
   massimo 3500 caratteri); non inventare o correggere il testo
   amministrativo.
5. Copiare il modello come input_privati/confronto_ocr.json,
   controllare il numero della pagina e la sezione,
   inserire l'identificativo del revisore e la data, e impostare
   privacy_verificata: true e verificata_visivamente: true
   **soltanto** se le verifiche sono state davvero eseguite.
6. Eseguire python scripts/confronto_ocr_privato.py --confronta.
   Il programma renderizza una pagina del PDF in memoria,
   esegue Tesseract e confronta le parole riconosciute con
   la trascrizione della persona.
7. Il risultato locale si trova in
   bozze/riscontro_ocr_privato.json. Comprende soltanto
   la fonte, il codice, la pagina, la sezione, l'impronta SHA-256,
   CER, WER e l'esito. Non contiene trascrizione, testo OCR
   o PDF. Resta in stato bozza_privata_non_approvata.
   Un CER fino al 10% e un WER fino al 20% danno esclusivamente
   l'esito allineamento_campione, non l'approvazione dell'atto.

Le percentuali CER e WER si riferiscono **solo alla pagina
trascritta e confrontata**, non all'intero documento.
Il programma supporta un massimo di 3 documenti e di 3 pagine
per ciascuno, soltanto file PDF locali di 8 MB o meno.
Non scarica documenti e non effettua richieste di rete.

I dati privati devono rimanere esclusivamente in input_privati/
e bozze/, ignorate dal versionamento. Nessuna trascrizione deve
essere allegata a ticket pubblici, pull request o log. Se il
documento viene aggiornato, l'impronta SHA-256 cambia: serve una
nuova revisione della versione corretta.

### Confine di responsabilita'

L'esecuzione di un test automatico non puo' dichiarare di aver
compiuto una revisione visiva umana. Questa fase e' predisposta
e testata su contenuti fittizi, ma gli atti reali non diventano
approvati finche' un revisore autorizzato non completa il
controllo documentale, privacy e l'eventuale confronto manuale.

I risultati non sono collegati automaticamente a
editorial/approvate.json ne' a site/data/albo.json. Prima
di pubblicare una spiegazione serve inoltre verificare
ciascuna affermazione con le fonti puntuali e approvarla
separatamente.


## Laboratorio PDF - nuova pagina di verifica locale (dicembre 2026)

La pagina site/laboratorio.html e' raggiungibile dal quarto collegamento
della navigazione del portale e dalla scorciatoia in homepage.
E' un ambiente di controllo sperimentale, indipendente dal servizio
automatico di monitoraggio e dai workflow di acquisizione.

Utilizzo:
1. Selezionare un PDF dal dispositivo (massimo 8 MB).
   Il browser verifica il formato e mostra una visualizzazione temporanea
   dove supportata. Se la visualizzazione integrata non funziona,
   si puo' aprire il PDF in un'altra scheda.
2. Consultare visivamente una pagina e copiare il testo OCR
   precedentemente ottenuto tramite gli strumenti locali.
   Questa pagina NON esegue OCR automaticamente.
3. Trascrivere o correggere in una seconda casella il contenuto della
   stessa pagina, senza aggiungere interpretazioni.
   Il confronto richiede almeno 60 parole di riferimento e accetta
   massimo 3500 caratteri per ciascuna casella.
4. Indicare il numero della pagina (1-3) e la sezione.
   Premere Confronta i testi per ottenere CER, WER, numero di parole
   e posizione della prima differenza.
5. Se sono state svolte realmente, dichiarare la verifica visiva
   della pagina e la verifica privacy. Il pulsante di esportazione
   prepara esclusivamente un JSON locale contenente misure, pagina,
   sezione e impronta SHA-256 del PDF.
   Il JSON mantiene sempre lo stato bozza_privata_non_approvata
   e pubblicazione_autorizzata=false.

Il laboratorio non trasmette PDF o testi al server, non include
dipendenze esterne e non usa fetch, cookie, storage locale,
OCR cloud o servizi di intelligenza artificiale.
I dati esistono solo durante la sessione corrente. I collegamenti
temporanei ai PDF sono revocati alla sostituzione del file, allo
svuotamento o all'uscita dalla pagina.

La pagina NON puo' provare che un PDF corrisponda al suo atto
istituzionale, che la pagina indicata esista o che la sezione
selezionata sia corretta. Queste informazioni richiedono un
controllo umano. Anche le caselle di conferma attestano soltanto
la dichiarazione dell'operatore, non una certificazione automatica.

Le soglie usate per un allineamento indicativo sono CER <= 10% e
WER <= 20%; misurano la differenza tra due trascrizioni e non
l'esattezza amministrativa del documento.
Le schede pubbliche dell'Osservatorio continuano a richiedere
verifica della fonte, dei riferimenti, della privacy e
approvazione editoriale indipendente.

Il nuovo laboratorio e' validato in GitHub Actions con test
deterministici JavaScript e verifiche strutturali Python.
Il sistema Telegram privato non viene modificato.


## Prima prova guidata del Laboratorio: determinazione 733/2026

Il Laboratorio PDF presenta ora un campione istituzionale identificato
dalla pagina ufficiale (repertorio 2026001276, atto 733 del 1 dicembre
2026, pubblicazione 2-17 dicembre, lavori sull'impianto di riscaldamento
del plesso scolastico di Piazza Carmine). L'allegato indicato dalla
fonte e' DD_733_2026.pdf, circa 2,76 MB.

La prova guidata NON scarica il PDF nel sito, NON pubblica la
trascrizione e non dichiara che il suo contenuto sia privo di dati
personali. La fonte comunale deve essere verificata direttamente
e il file deve essere scaricato soltanto da una persona autorizzata.

### Preparazione del testo OCR sul computer

Per chi usa l'ambiente Python del repository:
1. Ottenere l'allegato dalla pagina ufficiale, controllare che sia
   quello giusto e che il trattamento locale sia consentito.
2. Collocarlo sul proprio computer in
   input_privati/allegati/campione.pdf. Non committarlo su GitHub.
3. Installare localmente Tesseract italiano e le dipendenze Python
   gia' previste per il pilota OCR (pypdf, pypdfium2 e Pillow).
4. Eseguire il comando:
   python scripts/ocr_test_locale.py --pagina 1 --conferma-trattamento
5. Aprire il risultato locale:
   input_privati/ocr_pagine/pagina_1.txt.
   Il programma non stampa il contenuto e non sovrascrive trascrizioni
   gia' presenti: per ripetere una prova, conservare prima
   l'esito originale e rimuovere esplicitamente il vecchio file.
6. Aprire il menu Laboratorio PDF, selezionare la copia locale
   del PDF e incollare il testo OCR nel primo campo.
   Trascrivere e controllare visivamente la stessa pagina nel
   secondo campo, quindi eseguire il confronto CER/WER.
7. Il solo punteggio non costituisce verifica documentale:
   controllare errori su cifre, numeri di atto, date, CIG e CUP,
   importi e riferimenti amministrativi, ove presenti.

Il modulo locale richiede un consenso esplicito dell'operatore
al trattamento locale, limita l'esecuzione alle pagine 1-3 e
ai PDF nella directory ignorata input_privati. Tutti i file OCR
rimangono in tale directory e non vengono inviati in rete.
Il contenuto puo' comunque comprendere dati personali: va gestito
secondo le regole applicabili e non condiviso pubblicamente.

**Risultato non ancora conseguito**: il confronto visivo completo
con una trascrizione corretta della pagina reale, e quindi CER/WER
effettivi del documento comunale. I punteggi precedenti sul PDF
(confidenza Tesseract 92,2/100) e sul benchmark artificiale (0% CER/WER)
non sostituiscono questo controllo. Non sono state approvate
spiegazioni documentali o schede dell'Osservatorio.
