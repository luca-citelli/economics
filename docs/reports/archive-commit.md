# Conversione dei registri a blocchi

15 novembre 2026. [Incarico](../../tasks/T17.md#conversione-condivisa-dei-registri-a-blocchi)

Il worker riusa la rappresentazione JSON intermedia di ogni blocco per
l'archivio SQLite e per l'impronta incrementale. Conserva l'ordine dei
campi nel blocco e ordina le chiavi nel calcolo dell'impronta. SQLite
conferma tutti i blocchi dopo che la vista è stata preparata. Il test di
errore nella preparazione controlla che il lettore veda ancora il mese
precedente e che l'undo ripristini stato e impronte. Il test di errore
su disco interrompe la scrittura dopo l'inserimento di blocchi del ledger.
[Contratto](../technical/t15_archive.md)

## Misura a 2.000 persone

Windows build 26200, Ryzen 5 7600X, Python 3.11.9, NumPy 2.2.6. Scenario
T16, seed 42, 33 imprese, tre banche e budget BC nominale dello scenario.
Confronto fra `d3ce018` e la conversione a blocchi, entrambi con motore
0.12.0. Si confrontano i primi otto mesi di ciascun processo, misurati
dal runner dal via dello step allo scambio della vista. Il picco del
working set del processo, letto da Windows al confine del mese 8, include
l'apertura. La misura esclude traffico HTTP, browser, salvataggio e
riconciliazione integrale finale.

| Ordine | Mediana prima → dopo | Delta | Picco RAM prima → dopo |
|---|---:|---:|---:|
| Riferimento, ottimizzato | 5,179 → 4,519 s | −12,7% | 254,0 → 253,4 MiB |
| Ottimizzato, riferimento | 5,140 → 4,489 s | −12,7% | 253,7 → 254,4 MiB |

La mediana dei 16 mesi campionati per versione passa da 5,158 a 4,498 s
(−12,8%, circa 0,66 s in meno per mese). Lo scarto di RAM è inferiore a
1 MiB in entrambe le coppie e cambia segno. La misura riguarda un solo
scenario e seed nei primi otto mesi. Il ciclo resta sopra il target di 1 s.
Il regolamento dei beni finali resta il prossimo intervento da misurare.

## Equivalenza e ripresa

Checksum economici identici dall'apertura al mese 8. I due checkpoint al
mese 8 sono identici byte per byte, con SHA-256
`937eba3cda4094ca381228a60f26d156f61572f882cb59b690cc73de7f8b309a`.
La ripresa del file del riferimento con il motore ottimizzato riproduce
i checksum dei mesi 9–12 del run ottimizzato continuo. Al mese 12 entrambi
hanno checksum `e57c38d67a09c053b1f9f48e957c36e7b7fc2f2fd8ebf8957f1b547b32dfc1ea`.
Il CSV di riferimento coincide con il prefisso fino al mese 8 del CSV del
run ottimizzato. Il CSV del ramo ripreso coincide byte per byte con quello
del ramo continuo. La riconciliazione integrale è passata in tutti e tre i processi.

## Riproduzione

Da radice in PowerShell, usando una directory di misura nuova. La copia
del riferimento serve solo a importarne il package Python con la stessa
sonda, le stesse dipendenze e gli stessi YAML della versione nuova.

```powershell
$probeRoot = New-Item -ItemType Directory -Path runs/archive-commit-baseline
git archive --format=tar --output=runs/archive-commit-baseline/source.tar d3ce018 src
tar.exe -xf runs/archive-commit-baseline/source.tar -C $probeRoot.FullName
$env:PYTHONPATH = Join-Path $probeRoot.FullName src
.venv/Scripts/python.exe -m scripts.archive_commit_probe runs/archive-commit-baseline/baseline.jsonl --months 8 --save-month 8
$env:PYTHONPATH = (Resolve-Path src).Path
.venv/Scripts/python.exe -m scripts.archive_commit_probe runs/archive-commit-baseline/optimized.jsonl --months 12 --save-month 8
.venv/Scripts/python.exe -m scripts.archive_commit_probe runs/archive-commit-baseline/resumed.jsonl --months 4 --resume runs/archive-commit-baseline/baseline.checkpoint.json
.venv/Scripts/python.exe -m scripts.archive_commit_probe runs/archive-commit-baseline/repeat-optimized.jsonl
$env:PYTHONPATH = (Resolve-Path runs/archive-commit-baseline/src).Path
.venv/Scripts/python.exe -m scripts.archive_commit_probe runs/archive-commit-baseline/repeat-baseline.jsonl
```

Ogni JSONL registra il percorso del motore importato, il tempo del mese,
il checksum e la memoria. Confrontare i checksum da apertura a mese 8 e
da mese 8 a mese 12 per la ripresa. Confrontare i due checkpoint con
`Get-FileHash` e gli export con un confronto binario. Ripristinare
`$env:PYTHONPATH = (Resolve-Path src).Path` per le verifiche del checkout.

## Verifiche automatiche

- `.venv/Scripts/python.exe -m pytest -q --ignore=tests/test_runner_checkpoint.py --basetemp=runs/pytest-archive-commit-loopback -o faulthandler_timeout=30`
  → 202 superati, exit 0, un avviso di deprecazione Starlette. Esecuzione
  con loopback locale disponibile. Escluso il file locale preesistente
  indicato nel [README](../../README.md#sviluppo-e-build).
- `.venv/Scripts/ruff.exe check src scripts tests --exclude tests/test_runner_checkpoint.py`
  e `git diff --check` → exit 0.
