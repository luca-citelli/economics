# T12 — Pubblicazione e cadenza mensile

## Viste del runner

Il worker prepara la proiezione economica del periodo dopo la validazione del core
e prima che lo step restituisca il controllo. Il lock del runner scambia la vista,
e aggiorna i metadati del runner. Gli offset della vista delimitano metriche,
eventi e transazioni nel [registro T15](t15_archive.md).
Una lettura acquisisce la vista già pubblicata e prepara la risposta fuori dal
lock. Le colonne della vista hanno buffer in sola lettura. Da T13, il dettaglio
dell'agente usa il bilancio derivato e i saldi di deposito o riserva catturati al
confine. Gli scambi usano record immutabili. Una pagina di scritture agente si
ricava dai riferimenti alle transazioni confermate, dalla più recente.

Durante la preparazione resta leggibile la versione precedente. Una pausa
ricevuta in questa fase termina dopo la pubblicazione del periodo in corso.
Una politica o un ordine ricevuti nel frattempo possono essere assegnati dal
periodo successivo in avanti. Il runner prepara solo i comandi del periodo che
sta aprendo. I comandi futuri accettati restano nella coda runtime salvata con il
checkpoint, mentre le politiche attive contribuiscono allo stato economico.
Un errore di preparazione annulla lo step insieme alle scritture e al RNG.
La velocità effettiva usa l'intervallo fra pubblicazioni successive, inclusi
calcolo, preparazione e attese. La prima misura dopo un avvio va dall'avvio
dello step alla pubblicazione.

## HTTP e browser

Le rotte restano sotto `/api/runs` e dichiarano `schema_version: 1`. Le chiavi
`week`, `effective_week`, `from_week` e `to_week` sono indici di periodo.
`step_unit` specifica `month` o `week`. Anche
`weekly_bond_purchase_budget` conserva il nome del contratto e specifica
il budget del singolo periodo nella valuta del modello. Gli ordini una tantum
usano l'importo trasmesso.

| Risorsa | Contratto corrente |
|---|---|
| `snapshot` e WebSocket `events` | `markets` espone ID, periodo e conteggi di offerte/scambi. `state_version` identifica il confine economico e `sequence_number` ordina anche gli aggiornamenti di stato del runner. |
| `markets/{id}` | Dettaglio opzionalmente vincolato alla `state_version`. La vista contiene il mercato completo di default. La UI chiede gli ultimi 12 scambi con `trade_limit=12&include_offers=false`. |
| `agents/{id}` | Colonne, saldi, bilancio e pagina di scritture. Una richiesta può indicare `state_version`. |
| `metrics` e `event-history` | Intervallo inclusivo, delimitato da `from_week` e `to_week`. I metadati identificano l'ultimo confine visibile al momento della lettura e le righe sono limitate all'intervallo chiesto. |
| `export/metrics.csv` | Tutte le righe confermate, con `step_unit=month` nei CSV mensili. |

Il dettaglio vincolato a una versione riceve HTTP 409 se nel frattempo il run
è avanzato. La scheda richiede il dettaglio del mercato selezionato per la
versione mostrata. Il dettaglio dell'agente indica il periodo in cui è stato
letto. Il browser mantiene un cursore per run e recupera insieme gli intervalli
mancanti di metriche ed eventi. Una riconnessione acquisisce la versione
corrente e completa gli intervalli mancanti. I fotogrammi WebSocket possono
essere accorpati e l'ultima disconnessione fa scattare la pausa a confine.

## Calendario e conversione degli scenari

API e CLI usano il mese per le nuove partite. La CLI accetta `--step-unit week`
per riprodurre gli scenari storici. In Python `load_config(path)` segue il
campo `simulation.step_unit` del file. Le partite ripristinate seguono la
cadenza registrata. Un mese equivale a 1/12 dell'anno del modello.

I valori dei file YAML con schema 1 sono quotati nella base settimanale T08.
Al caricamento di una partita mensile il motore prepara i parametri effettivi
una volta sola. Il checkpoint salva quei parametri direttamente, già convertiti.

- Il fattore 52/12 si applica a bisogni (media e deviazione), produttività,
  capacità per unità di capitale, salari e budget ricorrenti. Si applica anche
  alle scorte di apertura per avviare un intero ciclo produttivo, alla
  scala di utilità del lusso e alla cassa iniziale delle imprese (capitale
  circolante per anticipare salari e input). Prezzi unitari, depositi iniziali
  delle famiglie, capitale fisico e riserve naturali conservano le loro unità.
- I buffer in settimane si dividono per 52/12. Il buffer degli input ha un
  minimo di un ciclo. Revisione, preavviso, arretrati e liquidazioni
  si arrotondano al periodo intero superiore, con minimo uno. La revisione
  dei salari a 13 settimane passa a tre mesi. I bond durano un anno.
- Per deperimento, ammortamento, prelievi dal patrimonio, decadimento del
  salario di riserva e smoothing si usa `1 - (1 - q) ** (52/12)`.
  Limiti di variazione di prezzi e salari, quote in asta e limite di espansione
  del capitale restano parametri della decisione presa una volta per ciclo.
- I tassi finanziari annui usano `(1+r) ** (1/12) - 1`. Redditi, profitti e CPI
  usano 12 periodi per le conversioni e le finestre annuali. Le metriche
  dipendenti dalla frequenza hanno chiavi mensili, per esempio
  `inflation_monthly`, `credit_rejections_monthly`, `deprivation_months_mean`
  e `public_debt_to_gdp_12m`.

I risultati T08 descrivono la calibrazione settimanale. Per le verifiche
macroeconomiche mensili si applica il piano T16–T17.

## Checkpoint

Il motore 0.9.0 ricarica i v2 settimanali del motore 0.8.0 dopo aver
verificato il contenuto con la versione originale. Il salvataggio
scrive la stessa cadenza economica nel [formato T15](t15_archive.md).
Per v1 di 0.7.0 resta disponibile la conversione esplicita descritta nel
[contratto T11](t11_checkpoint.md).
