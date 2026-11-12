# Contratto diagnostico T10

Gli strumenti sono in `scripts/t10_diagnostics.py`, fuori dal core. Dipendenze già
presenti nell'ambiente di sviluppo: NumPy, HTTPX, Uvicorn, pytest. Nessuna modifica
allo scenario, alle regole dei prezzi, al ledger o al formato checkpoint 0.7.0/v1.

## Riproducibilità

La sonda congela `config.json` e il suo checksum, versione motore, percorso del
modulo importato, Python/NumPy, piattaforma, processore e CPU logiche. Replica
l'override popolazione/seed della UI: tre banche e tre imprese per prodotto nella
baseline; budget BC nominale invariato. Le dotazioni d'impresa usano la scala
normativa. Il profilo è quindi diverso dagli studi T08 che scalavano anche il
budget BC. Non mescolare serie ottenute dalle due convenzioni.

`--warmup N` esegue N settimane reali prima della finestra osservata, conservando
stato, RNG e storico. Non sono settimane inventate né scartate dal CSV. Nel modo
HTTP si crea poi un Runner sullo stato raggiunto: il tempo della sua inizializzazione
(checksum, cattura dettagli) è separato dal ciclo richiesto tramite HTTP.

## Tempi

- `step_seconds`: wall time di uno step con osservatori, senza snapshot facoltativo.
- `sampled_snapshot_seconds`: snapshot completo solo alle settimane richieste;
  `null` indica non misurato, non costo nullo.
- `inclusive_function_timings`: tempi inclusivi annidati, non additivi. Comprendono
  planner, mercati, produzione, credito, Tesoro, crisi, statistiche, validazione,
  bilanci, checksum, stato economico, snapshot e cattura/pubblicazione del runner.
- `--profile-next`: uno step successivo separato con cProfile, dopo la finestra
  ordinaria; i tempi del profiler non sono throughput normale.
- `command_to_publication_seconds`: POST step fino alla lettura HTTP della settimana
  conclusa in PAUSED, incluso intervallo di polling. `command_ack_seconds` misura
  la sola conferma POST. Le letture JSON includono decodifica HTTPX; il rendering
  React/browser è una prova distinta.
- Dopo lo step HTTP si richiedono metriche ed eventi completi come fa la UI corrente;
  questi tempi e byte sono riportati separatamente. Il primo ciclo non è una misura
  sufficiente del p95 stabile: indicare sempre quanti campioni sono disponibili.

L'Observer installa wrapper temporanei nel solo processo di sonda. I conteggi
aggiungono lavoro; non si dichiarano tempi del motore non strumentato. L'overhead
dei contatori non può essere usato come speedup di un'ottimizzazione futura.

## Imbuto lavoro

Per ogni impresa e settore si registrano posti iniziali configurati (ricalcolati
dallo schema anche dopo warmup), piano effettivo prima del lavoro, limite di posti
prefinanziabili, contratti che arrivano alla fase di paga, lavoratori pagati,
candidature e occupati a chiusura. Il piano dipende anche dalla domanda, non soltanto
dalla capacità. I pagati possono differire dagli occupati finali in presenza di crisi.

`eligible_active_pool` conta persone attive con salario di riserva compatibile
con l'offerta del venditore. Include occupati già vincolati: è un pool potenziale,
non le candidature. I pool delle imprese si sovrappongono e non si sommano.
Le candidature effettive sono quelle del matching; i contratti prima della paga
si contano dalle chiamate reali di pagamento, incluse quelle rifiutate.

## Supervisione e file

Il processo padre avvia un solo figlio e osserva memoria/tempo ogni 250 ms. La
misura memoria Windows usa WorkingSet e PeakWorkingSet; Linux usa VmRSS/VmHWM.
Su piattaforme non supportate resta `null`: non equivale al rispetto di un limite RAM.
Il limite è sorvegliato, non una prenotazione hardware: è possibile un overshoot
fra due campioni. Viene terminato soltanto il figlio creato dalla sonda.
Su Windows viene avviato direttamente l'interprete di base con i pacchetti della
venv: il supervisore deve osservare il PID del worker, non il launcher della venv.
I report precedenti alla correzione non hanno questa verifica: il riepilogo
esclude il loro picco del supervisore e conserva la misura interna del worker.

Il figlio salva `report.json` dopo ogni settimana osservata o warmup, tramite
sostituzione atomica; `process.log` conserva eventuali errori. Il padre scrive
`supervisor.json` con comando, limiti, campioni e exit code. Una directory di output
esistente viene rifiutata per non sovrascrivere prove precedenti.

- `COMPLETED`: finestra conclusa e validazione completa riuscita.
- `TERMINATED`: arresto economico del modello, distinto da successo della finestra.
- `ERROR`: errore software/strumento, mai nascosto come risultato economico.
- `TIME_LIMIT` / `MEMORY_LIMIT`: stato del supervisore autorevole anche se il
  report parziale del figlio riporta ancora RUNNING. Exit code della sonda 3.

Test: equivalenza stato/RNG/journal, imbuto della baseline, paga fallita, HTTP su
socket locale reale, identità PID e limiti tempo/memoria del supervisore. Nessun numero di prestazione viene
asserito in unit test; le misure dipendono dalla macchina.
