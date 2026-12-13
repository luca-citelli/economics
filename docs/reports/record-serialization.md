# Serializzazione dei registri contabili e fisici

13 dicembre 2026 · [T17](../../tasks/T17.md#serializzazione-specializzata-dei-registri) · [Archivio](../technical/t15_archive.md)

Con 2.000 persone la mediana del mese pubblicato scende da **4,277 a
3,540 secondi**. Il risparmio è di **0,737 s per mese (17,2%)** rispetto a
`6439a16`, che include già la [riduzione delle letture SQLite](sqlite-ids.md).
Il nuovo percorso è più veloce in tutti i 16 confronti a parità di mese.

## Dove si risparmia tempo

Alla creazione e alla ripresa ogni registro riceve il proprio convertitore.
Per `Transaction`, `Posting` e `PhysicalEntry` i campi vengono letti direttamente
in ordine di dichiarazione. La conversione comune restituisce subito i tipi
primitivi esatti e continua a trattare separatamente decimali, enum e scalari
NumPy. La misura include entrambi gli interventi. I blocchi restano limitati
in memoria e la riconciliazione integrale conserva il percorso generico.

Nel sesto mese, con profiler separato, i convertitori gestiscono 28.846
transazioni, 192.580 scritture e 37.426 movimenti fisici. Le chiamate a
`dataclasses.fields` scendono da 290.855 a 32.003 (−89,0%). Le 132.551
chiamate a `json.dumps` restano invariate. L'impronta richiede chiavi ordinate
e il blocco conserva l'ordine originale. Il prossimo intervento da valutare
è il costo di questa doppia codifica, a parità di byte.

## Misura del ciclo

Windows build 26300, Ryzen 5 7600X, Python 3.11.9, NumPy 2.2.6, SQLite 3.45.1.
Motore 0.12.0, scenario mensile T16, seed 42, 33 imprese e tre banche.
Quattro processi consecutivi eseguono ciascuno i mesi 1–8 senza profiler.
Il runner misura lo step fino alla pubblicazione della vista. Restano esclusi
apertura, HTTP, salvataggio, validazione integrale finale ed export.

| Ordine di esecuzione | Mediana prima | Mediana dopo | Variazione | Picco RAM prima / dopo |
|---|---:|---:|---:|---:|
| Riferimento poi modifica | 4,373 s | 3,528 s | −19,3% | 254,5 / 253,9 MiB |
| Modifica poi riferimento | 4,148 s | 3,558 s | −14,2% | 255,0 / 254,7 MiB |

La mediana complessiva usa i 16 tempi di ciascuna versione. Il tempo totale
passa da 67,83 a 56,90 s. Il picco di processo è rilevato al mese 8 prima
dell'eventuale salvataggio. La differenza fra le due repliche indica la
variabilità della misura su questa macchina e su un solo scenario.

## Compatibilità

I quattro run hanno gli stessi checksum dall'apertura al mese 8 e CSV
identici byte per byte. I checkpoint v3 al mese 8 sono identici, con SHA-256
`937eba3cda4094ca381228a60f26d156f61572f882cb59b690cc73de7f8b309a`.

Il motore aggiornato riparte dal checkpoint di `6439a16` al mese 8.
I cinque checksum dal mese 8 al 12 e il CSV finale coincidono con
l'esecuzione continua del riferimento. A 1.000 persone su 60 mesi
coincidono tutti i 61 checksum, inclusa l'apertura, e il CSV completo.
Il checksum finale è
`7e4e984b9d7b184ef883fe4ad505f6c4480f79b8de02f351c64ab0a49fccff8c`.

I [sei test mirati](../../tests/test_record_serialization.py) confrontano
anche i blocchi SQLite reali, i campi aggiunti da sottoclassi, i valori non
finiti, il checkpoint con code pendenti e il rollback di un errore durante
la conversione del registro fisico dopo la scrittura del ledger.

La suite eseguibile ha dato **211 successi**, inclusi i sei test nuovi, e
un avviso di deprecazione Starlette. Ruff ha verificato i sei file Python
modificati o aggiunti. L'unico modulo escluso, `tests/test_runner_checkpoint.py`,
fallisce già in raccolta per l'import di `RunnerCommand`. L'errore è stato
riprodotto con `pytest --collect-only -q tests/test_runner_checkpoint.py`
sia su `6439a16` sia sul motore aggiornato.

## Riproduzione

Usare PowerShell nella radice del progetto con una destinazione nuova.
Per i tempi conservare l'ordine delle prime quattro esecuzioni. Le altre
prove verificano le chiamate e l'equivalenza e possono sovrapporsi.

```powershell
$root = "runs/serialization-1213"
$base = New-Item -ItemType Directory -Path "$root/base"
git archive --format=tar --output="$root/source.tar" 6439a16 src/economic_sim
tar.exe -xf "$root/source.tar" -C $base.FullName
$ref = (Resolve-Path "$root/base/src").Path
$new = (Resolve-Path src).Path
$env:PYTHONPATH = $ref
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/ref1.jsonl" --months 8 --save-month 8
$env:PYTHONPATH = $new
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/new1.jsonl" --months 8 --save-month 8
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/new2.jsonl" --months 8
$env:PYTHONPATH = $ref
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/ref2.jsonl" --months 8
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/continuous.jsonl" --months 12
.venv/Scripts/python.exe -m scripts.cycle_profile "$root/profile-ref"
$env:PYTHONPATH = $new
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/resumed.jsonl" --months 4 --resume "$root/ref1.checkpoint.json"
.venv/Scripts/python.exe -m scripts.cycle_profile "$root/profile"
Get-FileHash "$root/*.checkpoint.json","$root/*.csv"
.venv/Scripts/python.exe -m pytest -q --ignore=tests/test_runner_checkpoint.py --basetemp="$root/suite"
.venv/Scripts/ruff.exe check src/economic_sim/accounting/ledger.py src/economic_sim/accounting/physical.py src/economic_sim/simulation.py src/economic_sim/archive.py src/economic_sim/serialization.py tests/test_record_serialization.py
```

Calcolare le mediane sulle righe con `seconds` dei file `ref1` e `ref2`,
poi `new1` e `new2`. Confrontare i campi `checksum` per mese e i conteggi di
`pstats.Stats` nei due file `next.prof`. Per riprodurre i 60 mesi usare la
definizione di `$probe` nella [misura SQLite](sqlite-ids.md#riproduzione).
A 1.000 persone esegue `Simulation.step` con `Publication.prepare` senza
traccia SQL e registra anche lo stato del motore.

```powershell
$env:PYTHONPATH = $ref
$probe | .venv/Scripts/python.exe - "$root/long-ref.jsonl" 1000 60
$env:PYTHONPATH = $new
$probe | .venv/Scripts/python.exe - "$root/long.jsonl" 1000 60
Get-FileHash "$root/long*.csv"
```
