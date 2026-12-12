# Quante letture SQLite servono per controllare i duplicati?

13 dicembre 2026 · [T17](../../tasks/T17.md#controllo-degli-id-nellarchivio-sqlite) · [Archivio](../technical/t15_archive.md)

A 2.000 persone le letture dell'indice degli ID nei primi sei mesi scendono
da **321.435 a 46** (−99,986%). Il tempo mediano del mese pubblicato nelle
prove senza contatori passa da **4,583 a 4,389 s** (−4,24%). Sono misure
distinte. Il motore continua a scrivere tutti i record e i relativi indici.

## Intervento isolato

Il riferimento è `bf7e540`, motore 0.12.0. Il solo file di produzione
modificato è [archive.py](../../src/economic_sim/archive.py). La verifica
per prefisso del [prototipo](cycle-costs.md) si applica anche a gruppi
come `deposit-interest:6:` e `bond:interest:6:`. Le modifiche sperimentali
a conversione e ledger restano separate.

Per `w6:` si cerca la prima riga del registro con ID nell'intervallo
`[w6:, w6;)` secondo l'ordinamento binario. Il piano SQLite usa la chiave
primaria `(stream, id)`. Un esito negativo vale per tutti i suffissi.
Ogni registro conserva soltanto l'ultimo prefisso assente e la lunghezza
dello storico a cui si riferisce. Un altro prefisso può sostituirlo.

Se il prefisso esiste, la verifica prosegue con una lettura puntuale.
In quel caso può servire una query aggiuntiva rispetto al riferimento.
Gli ID liberi restano ricercabili. Il controllo dei duplicati in memoria,
la verifica integrale degli offset, lo schema SQLite, le impronte e i
formati di checkpoint ed export restano invariati.

## Risultati

Windows build 26300, Ryzen 5 7600X, Python 3.11.9, SQLite 3.45.1 e NumPy 2.2.6.
Scenario T16 mensile, seed 42, 33 imprese, tre banche e budget BC nominale
dello scenario. Il conteggio osserva le SELECT sulla tabella `ids` della
connessione di lettura durante `Simulation.step` con preparazione della
vista. Apertura e riconciliazione integrale finale sono escluse.

| Mese | Prima | Dopo |
|---:|---:|---:|
| 1 | 53.477 | 6 |
| 2 | 53.445 | 8 |
| 3 | 53.546 | 8 |
| 4 | 53.611 | 8 |
| 5 | 53.589 | 8 |
| 6 | 53.767 | 8 |

Per misurare i tempi si eseguono in sequenza quattro processi senza
tracciamento, ciascuno sui primi otto mesi. Il runner misura lo step
fino alla pubblicazione, senza HTTP, salvataggio o validazione finale.
Il picco RAM è quello del processo al mese 8 prima del salvataggio.

| Ordine della coppia | Mediana prima | Mediana dopo | Delta | Picco prima / dopo |
|---|---:|---:|---:|---:|
| Riferimento poi modifica | 4,568 s | 4,295 s | −5,96% | 255,1 / 254,1 MiB |
| Modifica poi riferimento | 4,583 s | 4,399 s | −4,01% | 254,8 / 254,8 MiB |

La mediana complessiva usa i 16 tempi di ogni versione. La modifica è più
veloce in 12 confronti su 16. Il tempo totale passa da 73,67 a 70,68 s.
La variabilità tra repliche resta visibile. La misura riguarda una sola
configurazione e due ripetizioni degli stessi mesi.

I quattro run del runner hanno gli stessi checksum dall'apertura al mese 8
e gli stessi CSV. I due checkpoint del mese 8 sono identici, con SHA-256
`937eba3cda4094ca381228a60f26d156f61572f882cb59b690cc73de7f8b309a`.
Anche i due run con conteggio a sei mesi hanno checksum corrispondenti,
CSV identici e invarianti verificate.

## Ripresa, durata e test

Il motore aggiornato ha caricato il checkpoint di `bf7e540` al mese 8.
I checksum dei mesi 8–12 e i byte del CSV al mese 12 coincidono con
quelli del [run continuo precedente](archive-commit.md). A 1.000 persone,
la prova su 60 mesi ha dato lo stesso checksum a ogni confine, inclusa
l'apertura, e CSV identici byte per byte. La riconciliazione integrale
è passata sia dopo la ripresa sia nei due run lunghi. Il checksum finale è
`7e4e984b9d7b184ef883fe4ad505f6c4480f79b8de02f351c64ab0a49fccff8c`.
Le prove di durata, conteggio e ripresa si sono sovrapposte in parte.
I tempi riportati in tabella provengono soltanto dalle quattro esecuzioni
sequenziali del runner.

Sono passati 12 test dell'archivio, inclusi tre casi nuovi su letture
consecutive, prefissi simili, registri distinti, commit interrotto e
duplicati prima e dopo la ripresa. La suite eseguibile comprende questi
test e ha dato 205 successi, con un avviso di deprecazione Starlette.
Ruff e le sonde sopra descritte sono usciti con codice 0.

La raccolta completa resta bloccata da `tests/test_runner_checkpoint.py`.
`pytest --collect-only -q tests/test_runner_checkpoint.py` sul riferimento
e la raccolta completa sul codice aggiornato segnalano lo stesso import
di `RunnerCommand`, assente in `contracts.py`. Il file preesistente è
rimasto invariato ed è escluso soltanto dal comando di prova qui sotto.

Il guadagno del ciclo resta lontano dal target di un secondo. Il prossimo
intervento da valutare separatamente è la conversione dei record contabili
e fisici, a parità di JSON e checksum.

## Riproduzione

PowerShell dalla radice con una destinazione nuova. Per i tempi mantenere
l'ordine indicato. Per separare le letture dai tempi si usa una seconda
sonda che registra i checksum anche nella prova a 1.000 persone.

```powershell
$root = "runs/sqlite-ids-1213"
$base = New-Item -ItemType Directory -Path "$root/base"
git archive --format=tar --output="$root/source.tar" bf7e540 src/economic_sim
tar.exe -xf "$root/source.tar" -C $base.FullName
$env:PYTHONPATH = (Resolve-Path "$root/base/src").Path
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/ref1.jsonl" --months 8 --save-month 8
$env:PYTHONPATH = (Resolve-Path src).Path
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/new1.jsonl" --months 8 --save-month 8
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/new2.jsonl" --months 8
$env:PYTHONPATH = (Resolve-Path "$root/base/src").Path
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/ref2.jsonl" --months 8

$probe = @'
from collections import Counter
import json, sys
from pathlib import Path
import economic_sim
from economic_sim import Simulation
from economic_sim.config import load_config
from economic_sim.publication import Publication

path, n, months = sys.argv[1:]
sim = Simulation.from_config(load_config("configs/t16-calibrated.yaml", initial_population=int(n), seed=42))
view = Publication.prepare(sim)
counts = Counter()
def trace(sql):
    if " FROM ids WHERE " in sql:
        counts["prefix" if "id>=" in sql else "exact"] += 1
def publish():
    global view
    view = Publication.prepare(sim, view)
with open(path, "x", encoding="utf-8") as file:
    def emit(**kw):
        print(json.dumps(kw),file=file,flush=True)
    emit(source=economic_sim.__file__, week=0, checksum=view.snapshot["checksum"])
    if n == "2000":
        sim._archive.reader.set_trace_callback(trace)
    for _ in range(int(months)):
        counts.clear()
        sim.step(prepare_commit=publish)
        emit(week=sim.week, checksum=view.snapshot["checksum"], ids=counts, status=sim.status)
        if sim.status == "TERMINATED":
            break
    sim._archive.reader.set_trace_callback(None)
    sim.validate()
    sim.export_csv(Path(path).with_suffix(".csv"))
    emit(invariants=True, last=sim.week)
'@
foreach ($version in 'ref','new') {
    $env:PYTHONPATH = if ($version -eq 'ref') { (Resolve-Path "$root/base/src").Path } else { (Resolve-Path src).Path }
    $probe | .venv/Scripts/python.exe - "$root/$version-2000.jsonl" 2000 6
    $probe | .venv/Scripts/python.exe - "$root/$version-1000.jsonl" 1000 60
}
$env:PYTHONPATH = (Resolve-Path src).Path
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/resumed.jsonl" --months 4 --resume "$root/ref1.checkpoint.json"
Get-FileHash "$root/*.checkpoint.json","$root/*.csv"
.venv/Scripts/python.exe -m pytest -q --ignore=tests/test_runner_checkpoint.py --basetemp="$root/suite"
.venv/Scripts/ruff.exe check src/economic_sim/archive.py tests/test_archive_t15.py
```
