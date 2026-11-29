# Portale web Albo Monitor

Il portale viene generato da GitHub Actions usando **GitHub Pages**. Non richiede un server o un computer acceso. L'automazione Telegram del repository privato non viene modificata.

## Prima pubblicazione
1. Aprire il repository pubblico: https://github.com/sasciotto/albo-monitor-gualtieri-sicamino
2. In **Settings → Pages → Build and deployment → Source**, scegliere **GitHub Actions**.
3. In **Actions** aprire **Portale Albo Monitor (GitHub Pages)** e selezionare **Run workflow**.
4. Controllare i job **build** e **deploy**. L'indirizzo previsto è https://sasciotto.github.io/albo-monitor-gualtieri-sicamino/ .

Il workflow è attivato anche quando i file del portale cambiano e ogni giorno alle **05:17 UTC**. GitHub può ritardare una schedulazione. Se il controllo fallisce, il portale segnala dati non disponibili e non ripropone informazioni precedenti.

## Come approvare un titolo
Per prudenza, il sito non espone automaticamente il titolo originale. Se un atto è stato valutato come idoneo, aprire `scripts/titoli-approvati.json` e aggiungere la coppia numero repertorio / titolo completo originale. L'approvazione vale **solo se il testo coincide esattamente**; in caso contrario compare "Pubblicazione amministrativa". Non approvare titoli contenenti dati personali o informazioni delicate.

Esempio fittizio da non lasciare nella configurazione reale:
```json
{"titoli_approvati":{"123/2026":"Manutenzione ordinaria delle strade comunali"}}
```

Sono esportati soltanto codici amministrativi con formato numerico, titoli verificati e collegamenti HTTPS allo stesso sito ufficiale. I dati sono selezionati solo durante il periodo di pubblicazione indicato dalla fonte. Atti segnalati dal filtro di sensibilità sono esclusi. **Non vengono pubblicati database SQLite, PDF, allegati, dati dei richiedenti, tipologie, CSV o storico**.

Il filtro automatico e il controllo dei codici non garantiscono da soli la conformità legale. Anche un codice può consentire di identificare un interessato; prima della pubblicazione verificare la base giuridica e considerare la limitazione della diffusione.

## Verifiche
- Controllare che il sito riporti sempre la dicitura **non ufficiale**.
- Verificare link alla fonte e assenza di informazioni personali nel JSON pubblico.
- Verificare il risultato da cellulare.
- Se serve un altro Comune, adattare il controllo host nel codice di esportazione e nel browser; non basta cambiare una variabile.

Per assistenza sulla pubblicazione: GitHub, Settings → Pages e la scheda Actions.
