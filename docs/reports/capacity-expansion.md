# Espansione della capacità produttiva

15 novembre 2026. Motore 0.12.0. [Scheda T17](../../tasks/T17.md)

La nuova baseline T16 distingue sostituzione ed espansione. Parte da
tre mesi consecutivi di domanda oltre capacità, razionamento osservato
e utilizzo almeno al 90%. La quantità è limitata da lavoro, input e
giacimenti stimati e l'aumento massimo resta il 5% del capitale per
periodo. Si confrontano due anni di margine incrementale con macchinari
e un ciclo di circolante. [Regola](../model/investments.md)

La cassa sopra il buffer e le eventuali nuove quote precedono il prestito.
La banca confronta la prima rata con il flusso incrementale e applica
i limiti ordinari. Il prestito a tasso fisso rientra in due anni.
La parte inutilizzata viene rimborsata dopo l'asta dei macchinari se
regolabile. Un rientro fallito genera un evento e lascia il residuo
nel debito del cliente. Rate non pagate, anche con interesse zero,
seguono il trattamento degli arretrati. La capacità cresce al mese
successivo per la sola quantità consegnata oltre la sostituzione.
[Contratto bancario](../model/banks_and_credit.md)

## Prestazioni

Windows build 26200, Ryzen 5 7600X, Python 3.11.9, NumPy 2.2.6.
T16, seed 42, 33 imprese. Un processo per caso, otto mesi a run,
esecuzioni seriali. Il tempo include `Simulation.step` e la preparazione
della vista `Publication.prepare`. La riconciliazione integrale avviene
fuori dal tempo campionato. Latenza HTTP, browser e salvataggio non
sono compresi.

| Persone | Mediana 0.11.0 → 0.12.0 | Delta | Picco di memoria prima → dopo |
|---:|---:|---:|---:|
| 1.000 | 2,624 → 2,636 s | +0,5% | 155,9 → 156,2 MiB |
| 2.000 | 5,285 → 5,175 s | −2,1% | 229,1 → 228,4 MiB |

Tutti i run completano con invarianti. Nel nuovo motore si registrano
acquisti di espansione nei mesi 5–8, per 39,69 unità di capitale
a 1.000 persone e 79,36 a 2.000. Gli ordini e gli scambi cambiano
con la strategia. Il confronto stima il costo sul prodotto, con un
solo seed ed elementi di variabilità temporale. Una differenza di
circa il 2% in otto campioni non permette di stimare un guadagno
stabile né di estrapolare a 10.000 persone o molte rate simultanee.

Il contatore aggiunge un intero per impresa. Il piano riusa le
ultime statistiche dei mercati e non rilegge la cronologia. Si
stimano costi e portata dei progetti soltanto sulle imprese che
superano la soglia. Finanziamento, consegna e rimborso riusano
conti, mercato e settlement esistenti.

Da radice, con un percorso nuovo per ogni caso:

```powershell
.venv/Scripts/python.exe -m scripts.expansion_probe runs/expansion/after-1000.jsonl --population 1000 --months 8
.venv/Scripts/python.exe -m scripts.expansion_probe runs/expansion/after-2000.jsonl --population 2000 --months 8
```

La sonda di riferimento è stata eseguita con lo stesso script sul
motore e sugli YAML del commit `c30d6a0`, prima della modifica.
I JSONL dei quattro casi sono in `runs/expansion/`.

## Verifica funzionale

La prova mirata esercita sostituzione, attesa della soglia, reset
quando scende l'utilizzo e blocco in caso di input scarsi.
Nel caso di consegna effettiva, si vincola parte della cassa di
un produttore prima di comprare macchinari. Il motore apre un
prestito a 24 rate, consegna il capitale e lo installa al periodo
successivo. Il ramo ripreso dal checkpoint coincide con il ramo
continuo per checksum. Una prova del servizio del debito verifica
rifiuto per copertura insufficiente, arretrato a tasso zero, cura
e saldo a scadenza.

La regola è attiva nelle nuove partite T16. I salvataggi precedenti
mantengono la strategia storica quando il parametro manca.
Sono stati importati tre file v3 reali di 0.9.0, 0.10.0 e 0.11.0.
Il file di 0.11.0 è stato salvato di nuovo e riletto in 0.12.0
con checksum stabile.

- `.venv/Scripts/python.exe -m pytest -q --ignore=tests/test_runner_checkpoint.py --basetemp=runs/pytest-expansion-release`
  → 200 superati, exit 0, un avviso Starlette. Il test locale
  preesistente è conservato ed escluso come in T17.
- `.venv/Scripts/ruff.exe check src scripts tests --exclude tests/test_runner_checkpoint.py`
  e `uv --cache-dir .uv-cache --offline lock --check` → exit 0.
- `uv --cache-dir .uv-cache --offline build --out-dir dist/expansion`
  e audit T09 della wheel e dello sdist 0.12.0 → exit 0.

## Piano degli investimenti per colonne

La sostituzione e l'eventuale espansione iniziano da una lettura
indicizzata delle scorte del registro fisico. La lettura copia solo
la colonna e le righe richieste. La mappa degli indici è derivata
dagli ID delle imprese all'apertura e alla ripresa del salvataggio.
Capitale richiesto, sostituzione ed eleggibilità sono calcolati per
colonne. Sui candidati raggruppati per prodotto, il limite di lavoro,
scorte e giacimento e i costi variabili lavorano su array. Il controllo
monetario in Decimal conserva la quantizzazione originale al micro-UM.

Il confronto scalare verificato nella suite copre strategie storica
e persistente, imprese inattive, input e assenza di prezzi transati.
Le misure isolate della fase usano stati della baseline T16 e alternano
la funzione del commit `3328980` e la funzione per colonne nello stesso
processo. Ogni mediana è su 11 blocchi di 250 chiamate. Le misure
riguardano il piano e lasciano fuori matching, contabilità e pubblicazione.

| Persone | Stato dopo il mese | Scalare | Per colonne |
|---:|---:|---:|---:|
| 1.000 | 1 | 69,63 µs | 11,33 µs |
| 1.000 | 8 | 247,92 µs | 194,85 µs |
| 2.000 | 1 | 93,23 µs | 12,01 µs |
| 2.000 | 8 | 215,34 µs | 177,72 µs |

Entrambe le scale hanno 33 imprese. Nei casi al mese 8, il piano
risparmia 38–53 µs, pari al 17–21% della fase isolata. L'ordine di
grandezza del ciclo completo rimane quello della misura precedente.
Gli otto mesi hanno checksum economici uguali in ogni coppia,
con la stessa sequenza di ordini, scritture e RNG. La riconciliazione
integrale è riuscita in tutti e quattro i run.
Riproduzione locale con `.venv/Scripts/python.exe runs/investment-vector/probe.py`.

- `.venv/Scripts/python.exe -m pytest -q tests/test_capacity_expansion.py --basetemp=runs/pytest-investment-vector-scalar`
  → 5 superati, exit 0.
- `.venv/Scripts/python.exe -m pytest -q --ignore=tests/test_runner_checkpoint.py --basetemp=runs/pytest-investment-vector-final`
  → 201 superati e una cancellazione durante la chiusura di un WebSocket
  in `test_fast_runner_observes_last_websocket_disconnect[True]`.
  La ripetizione isolata con
  `.venv/Scripts/python.exe -m pytest -q tests/test_t12_publication.py --basetemp=runs/pytest-investment-vector-publication`
  ha superato tutti i quattro casi, exit 0. Il test locale preesistente
  resta escluso.
