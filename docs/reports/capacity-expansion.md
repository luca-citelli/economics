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
