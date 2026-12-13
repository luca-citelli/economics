# economics — laboratorio economico locale

Il motore **0.12.0** usa step mensili nelle nuove partite. Il giocatore controlla
la banca centrale di un’economia chiusa in cui persone, imprese e banche
scambiano beni, lavoro, credito, bond e nuove quote. Prezzi, salari e rendimenti
derivano dalle scelte e dagli scambi del motore. [Report T12](docs/reports/T12.md)

## Installazione per l’uso

Target iniziale: **Windows**, Python **3.11** (verificato 3.11.9), **uv** (verificato 0.7.5) e un browser moderno. macOS/Linux hanno istruzioni equivalenti e lo stato delle prove è nel [report T09](docs/reports/T09.md). Da T15 lo storico del run occupa spazio nella directory temporanea di sistema. [Misure di memoria](docs/reports/T15.md)

Aprire il terminale nella radice del progetto o nella cartella estratta
dall’archivio sorgente, quella con `pyproject.toml`, `configs/` e `scripts/`.

```sh
uv sync --locked --no-dev --no-editable
```

Il comando crea `.venv` e installa il package con le dipendenze fissate in `uv.lock`. L’installazione iniziale richiede Internet o una cache completa. Se il sistema usa certificati aziendali, utilizzare `uv --native-tls sync --locked --no-dev --no-editable`, mantenendo la verifica TLS.

La consegna contiene già la UI compilata. **Node/npm non servono per l’uso**. La wheel contiene codice e asset; gli scenari, gli script e il lockfile sono nell’archivio sorgente, da conservare insieme alla `.venv`.

Windows, PowerShell:

```powershell
.\scripts\start.ps1
# Porta alternativa:
.\scripts\start.ps1 -Port 8123
```

macOS/Linux, shell POSIX:

```sh
sh scripts/start.sh
# Porta alternativa:
sh scripts/start.sh --port 8123
```

Gli script funzionano anche richiamati con il loro percorso da un’altra directory. Controllano Python, dipendenze, scenario e asset, poi avviano in primo piano un solo backend con un solo worker su `127.0.0.1`. Aprire [http://127.0.0.1:8000/](http://127.0.0.1:8000/) o la porta scelta. **Dopo l’installazione, l’uso non richiede Internet**, account, cloud, API key o servizi LLM. Gli script non eseguono installazioni o aggiornamenti.

Per arrestare: salvare in pausa, quindi premere Ctrl+C nel terminale. Per riprendere dopo il riavvio, caricare il checkpoint.

## Prima partita, salvataggi ed export

1. Scegliere **Baseline mensile T16**, seed 42, 1.000 persone e 3 banche. La partita parte dal mese 0, in pausa.
2. Usare +1, +N oppure Avvia. Ogni step esegue un ciclo economico mensile. Dodici mesi formano un anno del modello. La velocità effettiva include la pubblicazione dei risultati.
3. Nel pannello BC inserire i tassi annuali in frazione (`0.03` = 3%), modificare la bozza e premere Applica. Il server comunica il mese assegnato e il pannello mostra separatamente la politica pendente e quella attiva.
4. Premere Pausa e attendere `PAUSED`. Nella sezione Eventi e file salvare il checkpoint, per esempio `partita`: il file è `runs/partita.json` nella cartella estratta. Conservare una copia dei propri salvataggi.
5. Dopo il riavvio caricare lo stesso checkpoint dalla schermata iniziale. Il caricamento crea un nuovo run in pausa, conservando stato economico, RNG, storico e comandi pendenti.
6. Esporta CSV completo scarica tutti i periodi conclusi. Le due schede recuperano autonomamente gli intervalli mancanti nei grafici e negli eventi.

Una sola simulazione è attiva per processo. Due schede condividono il run; chiudere tutti i client richiede pausa al confine successivo. Creare o caricare un run sostituisce quello in memoria, senza cancellare i checkpoint.

I salvataggi correnti usano **checkpoint v3, motore 0.12.0, layout 2**.
Il singolo file contiene anche tutti i blocchi dello storico. Puoi copiarlo
in `runs/` su un’altra installazione compatibile. I checkpoint v2 si aprono
direttamente con la cadenza originale, anche se settimanale. Un nuovo
salvataggio li scrive in formato v3. Il motore corrente apre anche i v3
di 0.9.0, 0.10.0 e 0.11.0 conservando la configurazione salvata e applica le regole
di esecuzione della versione installata.
Per convertire un salvataggio v1 del motore 0.7.0 in PowerShell, dalla radice del progetto:

```powershell
.venv/Scripts/python.exe -m economic_sim.cli migrate-checkpoint runs/partita.json runs/partita-v2.json
```

La conversione verifica il file di origine e richiede un nuovo nome. Caricare
`partita-v2` dalla schermata iniziale. Diagnostica JSON e salvataggi hanno scopi
distinti: `init` e `run --output` esportano diagnostica, mentre **Salva** crea
un checkpoint ricaricabile. I campi senza valore sono vuoti nel CSV e `null`
nel JSON. [Contratto dei salvataggi](docs/technical/t15_archive.md)

## Strumenti e limiti del modello

Il tasso sulle riserve remunera le riserve bancarie; il rifinanziamento concede liquidità contro collateral con cap e haircut. La facility d’emergenza resta distinta dal capitale delle banche: prestare liquidità non risolve automaticamente l’insolvenza. Gli acquisti BC partecipano alle aste **primarie**, con budget e limiti di prezzo; soltanto le assegnazioni eseguite cambiano i bilanci. Sono regole di un laboratorio stilizzato, non una replica normativa della BCE.

Fiscalità e shock reali appartengono agli scenari, separati dagli strumenti BC. Il D1 mantiene popolazione e imprese costanti; demografia, nuove imprese, mercati secondari, confronti affiancati e ricapitalizzazione pubblica sono estensioni D2/D3. Nessun controllo nominale rappresenta queste funzioni come disponibili.

La baseline T16 calibra congiuntamente lavoro, domanda, prezzi e filiera.
Le nuove partite con questa baseline richiedono alle banche un rapporto
capitale/esposizione superiore al 3%. All'asta del Tesoro possono offrire
fino alle riserve disponibili.
Le imprese chiedono circolante quando la cassa disponibile non copre
salari pianificati e materie prime minime al netto delle scorte.
[Regola del credito](docs/model/banks_and_credit.md)
Le nuove partite T16 distinguono sostituzione dei macchinari ed
espansione. L'espansione richiede tre mesi di domanda persistente,
convenienza economica e fattibilità fisica stimata. Cassa, quote
e prestiti a rate possono finanziare gli acquisti.
[Espansione e misure](docs/reports/capacity-expansion.md)
La disoccupazione, la copertura dei bisogni e le insolvenze dipendono dagli
scambi. La UI mostra mesi per le nuove partite e settimane quando si apre
un salvataggio settimanale. [Report T16](docs/reports/T16.md)

## CLI e API

Dalla radice, in PowerShell, con l’ambiente installato:

```powershell
.venv/Scripts/python.exe -m economic_sim.cli validate configs/t16-calibrated.yaml
.venv/Scripts/python.exe -m economic_sim.cli init configs/t16-calibrated.yaml --output runs/month0.json
.venv/Scripts/python.exe -m economic_sim.cli run configs/t16-calibrated.yaml --population 2000 --banks 3 --seed 42 --steps 12 --csv runs/base-12m.csv --output runs/base-12m.json
.venv/Scripts/python.exe -m economic_sim.cli serve --project-dir . --port 8000
```

Su macOS/Linux sostituire `.venv/Scripts/python.exe` con `.venv/bin/python`.
La CLI `run` è sincrona. Usare `--step-unit week` per riprodurre i run
settimanali di T08 con il relativo YAML. Gli override `--population`,
`--banks` e `--seed` seguono gli stessi controlli della schermata iniziale.
T16 è calibrato a 1.000 e 2.000 persone. Per popolazioni piccole il numero
di posti d'apertura arrotondati può superare la forza lavoro.
`validate` controlla scenario/catalogo e restituisce
exit code 2 per una configurazione invalida. `TERMINATED` indica una crisi
economica prevista. `ERROR` indica un errore software con rollback e diagnosi.

`serve --project-dir PATH` sceglie la directory che contiene `configs/` e
`runs/`. Il default è la directory corrente. Gli asset vengono dal package
installato. La documentazione interattiva è disponibile su `/docs` del server
locale. [Contratti HTTP](docs/technical/api_contracts.md)

## Sviluppo e build

Per modificare i sorgenti usare l’installazione di sviluppo dalla radice:

```sh
uv sync --locked
```

Per ricompilare la UI servono Node **24.14.0** e npm **11.9.0** (versioni verificate). Da `frontend/`:

```sh
npm ci --no-audit --no-fund
npm run build
```

La build scrive in `src/economic_sim/web/`. Per lo sviluppo interattivo, da `frontend/` usare `npm run dev` e avviare il backend in un secondo terminale sulla porta 8000; Vite usa un proxy locale per `/api` e WebSocket.

Dalla radice, verifiche e creazione della consegna:

```sh
uv run --locked pytest -q
uv run --locked ruff check src tests scripts
uv run --locked ruff format --check src tests scripts
uv build
```

Wheel e archivio sorgente sono in `dist/`. Dopo modifiche a codice o asset, una `.venv` d’uso non editable deve essere reinstallata con `uv sync --locked --no-dev --no-editable --reinstall-package economic-sim`. Gli archivi escludono cache, dipendenze frontend e run personali.

Nota sul checkout locale: il file utente non tracciato `tests/test_runner_checkpoint.py` usa una precedente API sperimentale, non fa parte della consegna ed è preservato. In questo checkout il comando della suite è `uv run --locked pytest -q --ignore=tests/test_runner_checkpoint.py`; nell’archivio pulito non serve l’esclusione.

Gli studi, gli scenari a cinque seed, profiling e audit CSV sono riproducibili con gli script e i comandi del [report T08](docs/reports/T08.md). Il [dizionario metriche v2](docs/technical/t08_metric_dictionary.md) definisce unità, formule e mancanti.

La sonda per tempi, RAM e ripresa del ciclo T16 a 2.000 persone si avvia con
`.venv/Scripts/python.exe -m scripts.archive_commit_probe runs/archive-commit/probe.jsonl`.
Il [report sulla conversione a blocchi](docs/reports/archive-commit.md) contiene i comandi del confronto.

Per localizzare i costi del mese T16 a 2.000 persone, eseguire
`.venv/Scripts/python.exe -m scripts.cycle_profile runs/cycle-profile` in una
directory di progetto con quella destinazione ancora libera. La sonda registra
cinque mesi con timer e profila il sesto separatamente. Il
[confronto dei tempi](docs/reports/cycle-costs.md) usa il runner senza profiler
e comprende una patch sperimentale separata dal motore.

La [prova CUDA](docs/reports/cuda-feasibility.md) confronta due calcoli delle
famiglie e verifica cinque mesi sullo scenario T16. Per ripeterla su Windows
x64 con driver NVIDIA compatibile, eseguire dalla radice
`.venv/Scripts/python.exe -m docs.reports.cuda.probe`. La sonda è facoltativa.
Il simulatore continua a funzionare su CPU.

Il [confronto delle letture SQLite](docs/reports/sqlite-ids.md) documenta la
verifica dei duplicati per prefisso e la misura del mese pubblicato.
Per provare prefissi, rollback e ripresa eseguire
`.venv/Scripts/python.exe -m pytest -q tests/test_archive_t15.py`.

Per verificare la [serializzazione specializzata](docs/reports/record-serialization.md)
di transazioni, scritture e movimenti fisici rispetto alla conversione
generica, eseguire `.venv/Scripts/python.exe -m pytest -q tests/test_record_serialization.py`.

## Risoluzione dei problemi

| Sintomo | Azione |
|---|---|
| `.venv` assente o dipendenza mancante | Dalla radice ripetere `uv sync --locked --no-dev --no-editable`; verificare Python 3.11 |
| PowerShell impedisce l’esecuzione di script | Su una copia locale fidata, usare `powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1` per quel solo processo; nessuna modifica permanente della policy |
| Porta già occupata | Arrestare la propria precedente istanza oppure scegliere `-Port 8123` / `--port 8123` |
| Scenario non trovato | Conservare `configs/` nell’archivio estratto e usare gli script o `serve --project-dir PATH` |
| Frontend/asset mancanti | Ripristinare la consegna completa; in sviluppo compilare la UI e reinstallare il package non editable |
| Errore TLS durante l’installazione | Usare i certificati di sistema con `--native-tls`; non disabilitare TLS |
| Server riavviato, run non trovato | Caricare l'ultimo checkpoint salvato |
| Checkpoint incompatibile o checksum errato | Usare la versione che lo ha creato o una copia integra; non modificare manualmente versioni/checksum |
| UI lenta o memoria elevata | Consultare le [misure T17](docs/reports/T17.md) e provare una popolazione inferiore |

## Diagnostica prestazioni e lavoro (T10)

Il [piano T10–T17](docs/PERFORMANCE_CALIBRATION_PLAN.md) copre prestazioni,
calibrazione e scala verso 10.000/100.000 persone. La sonda usa per default il
calendario settimanale di T10. Per misurare lo scenario mensile usare
`--step-unit month --steps N`. I report documentano le misure originali
e la pubblicazione di T12. [T10](docs/reports/T10.md), [T11](docs/reports/T11.md),
[T12](docs/reports/T12.md)

Dalla radice, con le dipendenze di sviluppo installate:

```powershell
.venv/Scripts/python.exe -m scripts.t10_diagnostics --population 2000 --weeks 13 --snapshot-weeks 1 13 --max-seconds 240 --max-memory-gib 4 --output runs/t10-core-example
.venv/Scripts/python.exe -m scripts.t10_diagnostics --population 2000 --mode http --warmup 12 --weeks 1 --max-seconds 240 --max-memory-gib 4 --output runs/t10-http-example
.venv/Scripts/python.exe -m pytest -q tests/test_diagnostics_t10.py
```

Usare una directory di output nuova per ciascuna prova. I file includono scenario
effettivo, misure, imbuto del lavoro e supervisione. I limiti fermano solo la sonda;
report parziali restano consultabili. La prova HTTP richiede accesso al loopback locale.
Il [contratto diagnostico](docs/technical/t10_diagnostics.md) definisce unità,
overhead, scala, mancanti e distinzione tra tempi annidati e ciclo completo.

Per riprodurre la misura T13 del core mensile con 2.000 persone e seed 42:

```powershell
.venv/Scripts/python.exe -m scripts.t13_probe --population 2000 --steps 5
```

La sonda cronometra cinque step e conta le ricostruzioni nel sesto. Il confronto
con i sorgenti T12 e i limiti della misura sono nel [report T13](docs/reports/T13.md).

La sonda T14 misura il ciclo core mensile e conta le chiamate dei mercati e
delle conversioni monetarie in uno step separato.

```powershell
.venv/Scripts/python.exe -m scripts.t14_probe --population 2000 --steps 5
```

Il confronto con T13 e la riproduzione della prova di equivalenza sono nel
[report T14](docs/reports/T14.md).

## Verifica integrata della baseline mensile (T17)

Con le dipendenze di sviluppo installate, dalla radice del repository:

```powershell
.venv/Scripts/python.exe -m scripts.t17_verify runs/t17-example --population 2000 --months 60
.venv/Scripts/python.exe -m scripts.t17_verify runs/t17-replay-example --replay
```

Le sonde usano il server locale e richiedono una directory nuova sotto
`runs/`. Salvano progressivamente tempi HTTP e di pubblicazione, checksum e
picco di memoria. A completamento verificano le invarianti ed esportano
il CSV. Il benchmark misura anche il checkpoint finale quando il run
conclude in pausa. Un arresto economico rimane visibile nel report.
I limiti predefiniti sono 30 minuti e 2 GiB per processo.
[Report T17](docs/reports/T17.md)

## Documentazione e stato di consegna

[Report T09](docs/reports/T09.md): comandi, piattaforme, prove della build installata e limiti. [Matrice D1](docs/ACCEPTANCE.md): requisiti ed evidenze. [Piano](IMPLEMENTATION_PLAN.md): stato autorevole; [decisioni](DECISIONS.md): scelte implementative.

[SPEC.md](SPEC.md) è la panoramica; [docs/INDEX.md](docs/INDEX.md) instrada alle regole correnti. Perimetro in [product_scope.md](docs/product_scope.md), istruzioni operative in [AGENTS.md](AGENTS.md). Nessun push, pubblicazione remota o installer desktop è compreso nel D1.
