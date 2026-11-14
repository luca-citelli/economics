# economics — laboratorio economico locale

Motore **0.8.0**, documentazione del modello 3.2. **D1 0.7.0 consegnato e verificato su Windows** il 2 novembre 2026. Limiti e prove nel [report T09](docs/reports/T09.md). Il giocatore controlla la banca centrale di un’economia chiusa: persone, imprese e banche scambiano beni, lavoro, credito, bond e nuove quote. Prezzi, salari e rendimenti derivano dalle scelte e dagli scambi del motore.

## Installazione per l’uso

Target iniziale: **Windows**, Python **3.11** (verificato 3.11.9), **uv** (verificato 0.7.5) e un browser moderno. macOS/Linux hanno istruzioni equivalenti, ma lo stato delle prove è nel [report T09](docs/reports/T09.md). La baseline da 1.000 persone ha raggiunto 6,69 GB di memoria nel benchmark T08: prevedere memoria libera adeguata.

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

Per arrestare: salvare in pausa, quindi premere Ctrl+C nel terminale. La simulazione in memoria non sopravvive al riavvio del processo.

## Prima partita, salvataggi ed export

1. Scegliere **Baseline calibrata T08**, seed 42, 1.000 persone e 3 banche. La partita parte alla settimana 0, in pausa. Gli scenari T05 sono diagnostici e non calibrati come baseline.
2. Usare +1, +N oppure Avvia. Ogni step è una settimana; 52 settimane sono un anno del modello. Velocità e massima velocità cambiano il ritmo, senza saltare settimane. La velocità richiesta non è garantita.
3. Nel pannello BC inserire i tassi annuali in frazione (`0.03` = 3%), modificare la bozza e premere Applica. Il server comunica la prima settimana disponibile; il pannello distingue politica pendente e attiva.
4. Premere Pausa e attendere `PAUSED`. Nella sezione Eventi e file salvare il checkpoint, per esempio `partita`: il file è `runs/partita.json` nella cartella estratta. Conservare una copia dei propri salvataggi.
5. Dopo il riavvio caricare lo stesso checkpoint dalla schermata iniziale. Il caricamento crea un nuovo run in pausa, conservando stato economico, RNG, storico e comandi pendenti.
6. Esporta CSV completo scarica tutte le settimane concluse, anche quando il grafico salta aggiornamenti.

Una sola simulazione è attiva per processo. Due schede condividono il run; chiudere tutti i client richiede pausa al confine successivo. Creare o caricare un run sostituisce quello in memoria, senza cancellare i checkpoint.

I salvataggi correnti usano **checkpoint v2, motore 0.8.0, layout 2**.
Per convertire un salvataggio v1 del motore 0.7.0 in PowerShell, dalla radice del progetto:

```powershell
.venv/Scripts/python.exe -m economic_sim.cli migrate-checkpoint runs/partita.json runs/partita-v2.json
```

La conversione verifica il file di origine e richiede un nuovo nome. Caricare
`partita-v2` dalla schermata iniziale. Diagnostica JSON e salvataggi hanno scopi
distinti: `init` e `run --output` esportano diagnostica, mentre **Salva** crea
un checkpoint ricaricabile. I campi senza valore sono vuoti nel CSV e `null`
nel JSON. [Contratto dei salvataggi](docs/technical/t11_checkpoint.md)

## Strumenti e limiti del modello

Il tasso sulle riserve remunera le riserve bancarie; il rifinanziamento concede liquidità contro collateral con cap e haircut. La facility d’emergenza resta distinta dal capitale delle banche: prestare liquidità non risolve automaticamente l’insolvenza. Gli acquisti BC partecipano alle aste **primarie**, con budget e limiti di prezzo; soltanto le assegnazioni eseguite cambiano i bilanci. Sono regole di un laboratorio stilizzato, non una replica normativa della BCE.

Fiscalità e shock reali appartengono agli scenari, separati dagli strumenti BC. Il D1 mantiene popolazione e imprese costanti; demografia, nuove imprese, mercati secondari, confronti affiancati e ricapitalizzazione pubblica sono estensioni D2/D3. Nessun controllo nominale rappresenta queste funzioni come disponibili.

La baseline T08 a seed 42 completa 260 settimane con invarianti e soddisfazione primaria minima 0,934. Non è una garanzia per ogni seed, scala o orizzonte. La contabilità coerente non costituisce validazione empirica. T05 e diversi candidati collassano economicamente; gli stress bancari sono prove contabili, non previsioni.

T08 misura 625,65 s per 1.000 persone/260 settimane, mediana 2,398 s/step, p95 3,198 s e picco 6,69 GB. Il target indicativo di una settimana/s non è raggiunto; la pubblicazione dello snapshot può introdurre latenza di secondi. Il benchmark 10.000/52 richiede 13,73 GB, mediana 22,70 s/step: non è un preset interattivo. Nessuna promessa per 100.000 persone. Dettagli e comandi riproducibili nel [report T08](docs/reports/T08.md).

## CLI e API

Dalla radice, in PowerShell, con l’ambiente installato:

```powershell
.venv/Scripts/python.exe -m economic_sim.cli validate configs/t08-calibrated.yaml
.venv/Scripts/python.exe -m economic_sim.cli init configs/t08-calibrated.yaml --output runs/week0.json
.venv/Scripts/python.exe -m economic_sim.cli run configs/t08-calibrated.yaml --steps 260 --csv runs/base-260.csv --output runs/base-260.json
.venv/Scripts/python.exe -m economic_sim.cli serve --project-dir . --port 8000
```

Su macOS/Linux sostituire `.venv/Scripts/python.exe` con `.venv/bin/python`. La CLI `run` è sincrona e autonoma; pausa e salvataggio/ripresa interattivi passano dal runner API/UI. `validate` controlla scenario/catalogo; gli errori di configurazione danno exit code 2. `TERMINATED` indica una crisi economica prevista; `ERROR` indica un errore software con rollback e diagnosi.

`serve --project-dir PATH` sceglie la directory che contiene `configs/` e `runs/`; il default è la directory corrente. Gli asset vengono dal package installato. Non avviare più worker sullo stesso servizio. I contratti HTTP, i comandi idempotenti e le restrizioni sui percorsi sono nei [contratti API](docs/technical/t06_contracts.md). La documentazione interattiva è disponibile su `/docs` del server locale.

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

## Risoluzione dei problemi

| Sintomo | Azione |
|---|---|
| `.venv` assente o dipendenza mancante | Dalla radice ripetere `uv sync --locked --no-dev --no-editable`; verificare Python 3.11 |
| PowerShell impedisce l’esecuzione di script | Su una copia locale fidata, usare `powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1` per quel solo processo; nessuna modifica permanente della policy |
| Porta già occupata | Arrestare la propria precedente istanza oppure scegliere `-Port 8123` / `--port 8123` |
| Scenario non trovato | Conservare `configs/` nell’archivio estratto e usare gli script o `serve --project-dir PATH` |
| Frontend/asset mancanti | Ripristinare la consegna completa; in sviluppo compilare la UI e reinstallare il package non editable |
| Errore TLS durante l’installazione | Usare i certificati di sistema con `--native-tls`; non disabilitare TLS |
| Server riavviato, run non trovato | Caricare un checkpoint; lo stato non salvato era soltanto in memoria |
| Checkpoint incompatibile o checksum errato | Usare la versione che lo ha creato o una copia integra; non modificare manualmente versioni/checksum |
| UI lenta o memoria elevata | Consultare le misure T08, ridurre l’orizzonte o provare una popolazione inferiore; le proprietà macro non sono garantite al cambio di scala |

## Diagnostica prestazioni e lavoro (T10)

Il [piano T10–T17](docs/PERFORMANCE_CALIBRATION_PLAN.md) copre prestazioni,
calibrazione e scala verso 10.000/100.000 persone. T10 misura la baseline attuale;
le ottimizzazioni e la nuova calibrazione sono milestone successive.
Il [report T10](docs/reports/T10.md) conserva le misure di riferimento.
T11 misura separatamente la costruzione dello snapshot con il checksum v2.
[Report T11](docs/reports/T11.md)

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

## Documentazione e stato di consegna

[Report T09](docs/reports/T09.md): comandi, piattaforme, prove della build installata e limiti. [Matrice D1](docs/ACCEPTANCE.md): requisiti ed evidenze. [Piano](IMPLEMENTATION_PLAN.md): stato autorevole; [decisioni](DECISIONS.md): scelte implementative.

[SPEC.md](SPEC.md) è la panoramica; [docs/INDEX.md](docs/INDEX.md) instrada alle regole correnti. Perimetro in [product_scope.md](docs/product_scope.md), istruzioni operative in [AGENTS.md](AGENTS.md). Nessun push, pubblicazione remota o installer desktop è compreso nel D1.
