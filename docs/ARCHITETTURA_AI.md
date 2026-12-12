# Motore documentale - progetto a due fornitori

## Obiettivo e stato attuale

Albo Monitor deve poter leggere i PDF pubblici idonei, ricostruire
le decisioni documentate e preparare spiegazioni controllabili,
senza dipendere da un unico fornitore di modelli linguistici.

Stato verificato:
- metadati degli atti e navigazione del portale gia' operativi;
- piloti PDF e OCR controllati gia' presenti;
- confronto privato OCR / trascrizione umana disponibile;
- bozze di spiegazione solo da estratti revisionati;
- due motori di generazione disponibili: OpenAI Responses API e
  Ollama locale su loopback;
- **non e' attivo il recupero autonomo completo dei PDF**;
- **non e' attiva alcuna analisi AI dei PDF integrali o pubblicazione
  automatica di sintesi**.

## Flusso documentale proposto

1. Individuazione link allegati autorizzati nella pagina istituzionale.
2. Lettura in memoria entro limiti di PDF, pagine e tempo.
3. Estrazione testo con pypdf, OCR locale delle sole pagine necessarie.
4. Metadati di provenienza: codice atto, data, pagina PDF, sezione,
   impronta del file, qualita' della lettura.
5. Selezione privacy e revisione dei passaggi da usare per la sintesi.
6. Invio esclusivamente dei passaggi approvati al motore selezionato.
7. Risultato JSON con fatti, limiti, motivazioni e riferimenti.
8. Verifica delle affermazioni contro le pagine originali.
9. Approvazione editoriale separata prima di una pubblicazione.

Un titolo o una decisione a contrarre non dimostrano l'inizio o la
fine dei lavori. Le lacune documentali devono rimanere lacune.

## Integrazione OpenAI

Il generatore facoltativo scripts/bozze_assistite.py utilizza la
Responses API con JSON strutturato, memorizzazione della risposta
disattivata tramite store=false e credenziali solo in ambiente
privato. Richiede simultaneamente:
- esecuzione con --invia --motore openai;
- ALBO_ANALISI_ESTERNA=abilitata;
- OPENAI_API_KEY e OPENAI_MODEL configurati;
- revisione_privacy=true e consenso_invio_esterno=true
  su ogni singolo estratto.

La fatturazione API e' separata dall'abbonamento ChatGPT.
Serve valutare la riservatezza dei dati prima di ogni invio.
Non inserire mai le credenziali nel frontend GitHub Pages.

## Integrazione locale Ollama

Il medesimo generatore supporta --motore ollama.
La destinazione e' fissata a 127.0.0.1:11434 e non puo' essere
sostituita da un endpoint esterno. Il processo deve girare sul
medesimo host del servizio Ollama. Prima dell'invocazione servono:
- esecuzione con --invia --motore ollama;
- ALBO_ANALISI_LOCALE=abilitata;
- OLLAMA_MODEL impostato al nome di un modello realmente installato;
- revisione_privacy=true e consenso_elaborazione_locale=true
  per ogni estratto.

Il processo invia i dati soltanto tramite la connessione locale e
richiede un JSON con gli stessi campi della versione OpenAI.
La risposta viene ricontrollata e salvata esclusivamente come bozza
non approvata. Il server Ollama non deve essere esposto direttamente
a Internet. Nessuna installazione/configurazione server e' stata
eseguita per questa modifica.

## Prova senza alcuna connessione AI

Preparare sul proprio dispositivo un file nella cartella privata
input_privati/richiesta.json, con un documento esempio costruito
solo con dati inventati e con i consensi corrispondenti al motore.

Verifica offline:
  PYTHONPATH=scripts python scripts/bozze_assistite.py --input input_privati/richiesta.json --motore ollama

Esecuzione locale esplicita, solo dopo configurazione dell'host:
  ALBO_ANALISI_LOCALE=abilitata OLLAMA_MODEL=NOME_INSTALLATO PYTHONPATH=scripts python scripts/bozze_assistite.py --input input_privati/richiesta.json --output bozze/analisi-locale.json --motore ollama --invia

Il file di input deve usare schema=1, documenti=[]; ogni documento
deve includere codice, inizio_pubblicazione, fonte istituzionale,
estratto_pubblico_approvato (fra 15 e 2400 caratteri),
revisione_privacy e il campo di consenso specifico del motore.
Nessun PDF o trascrizione deve essere versionato o condiviso nei log.

## Valutazione del server

Raccogliere, prima di scegliere un modello:
- sistema operativo e architettura;
- CPU, core e RAM disponibili;
- GPU, marca, modello, VRAM e driver;
- spazio disco libero;
- carico di lavoro concorrente e disponibilita' continua.

Confrontare 5-10 documenti revisionati usando OpenAI e Ollama
solo se idonei al trattamento per il percorso scelto.
Misurare: riferimenti corretti, errori numerici, informazioni
inventate, omissioni, tempo, memoria e costo per documento.

L'elaborazione dei PDF puo' essere locale anche utilizzando
OpenAI per la sola interpretazione di estratti minimizzati.
Il motore non deve decidere in autonomia la liceita' o la
pubblicabilita' di un documento. La decisione rimane editoriale.

## Misure di sicurezza

- Repository e pagina pubblica: solo dati minimizzati e approvati.
- PDF, testo OCR, bozze, log tecnici dettagliati e API key:
  mai nell'hosting GitHub Pages.
- L'operatore sceglie in modo esplicito il motore e autorizza
  il trattamento per ogni estratto.
- Non attivare un fallback automatico da locale a cloud:
  il guasto del server locale non autorizza un invio esterno.
- Nessun motore e' attivato nei workflow pubblici o schedulati.
- Nessuna modifica al repository Telegram privato.
