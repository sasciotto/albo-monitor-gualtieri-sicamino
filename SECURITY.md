# Sicurezza

Il progetto richiede un token Telegram per l'invio dei messaggi. Il token deve essere gestito come dato sensibile.

## Regole operative

- Non inserire token o identificativi reali nei file del repository.
- Usare i repository secrets di GitHub Actions per `ALBO_TELEGRAM_BOT_TOKEN` e `ALBO_TELEGRAM_DESTINATION_ID`.
- Usare una repository variable per `ALBO_BASE_URL` quando si monitora un Comune diverso da quello predefinito.
- Non pubblicare `.env`, database SQLite, log, report o cartelle locali.
- In caso di esposizione accidentale del token, revocarlo e generarne uno nuovo tramite BotFather.

## Dati trattati

Il progetto elabora informazioni pubblicate su un Albo Pretorio online. La disponibilità pubblica della fonte non elimina la necessità di valutare con attenzione conservazione, ridistribuzione e contenuto dei riepiloghi.


## Hardening del portale (dicembre 2026)

I riferimenti storici ora conservano soltanto l'indirizzo generale dell'Albo,
non gli URL con titoli e descrizioni. Il feed RSS utilizza anch'esso un
collegamento neutro; i dettagli restano consultabili per gli atti correnti.

**Questa modifica non rimuove i vecchi URL dalla cronologia Git, da eventuali
fork, copie o lettori RSS.** La necessita' di una bonifica della cronologia
deve essere valutata con il responsabile del trattamento, senza cancellazioni
automatizzate che potrebbero compromettere la tracciabilita'.

Le sintesi documentali approvate richiedono un revisore identificato
internamente, una data di verifica e riferimenti puntuali al documento,
oltre alla verifica della fonte e della privacy. L'identificativo del
revisore non e' pubblicato nel sito. Anche con questi controlli una
revisione umana reale resta indispensabile. Si raccomanda di proteggere
il branch principale con pull request e revisione indipendente.

Il workflow Telegram settimanale contenuto nel repository pubblico
richiede la variabile GitHub ALBO_PUBLIC_TELEGRAM_ENABLED=true.
Senza tale attivazione esplicita il job e' saltato, anche in caso di
avvio manuale. Il progetto Telegram privato non viene modificato.
Gli errori di invio non includono il token del bot.

Sono stati aggiunti controlli per alcuni dati identificativi comuni,
ma non rappresentano una garanzia di anonimizzazione automatica.
Dependabot propone aggiornamenti settimanali delle dipendenze Python
e delle GitHub Actions, soggetti a verifica prima dell'unione.
