# Matrice di accettazione D1

Aggiornamento 14 novembre 2026. **D1 0.7.0 consegnato sul target Windows**.
T12 passa a step mensili per le nuove partite. Gli esiti T08–T09 riguardano
la baseline settimanale. [Report T09](reports/T09.md), [Report T12](reports/T12.md)

Le prove di dettaglio sono nelle schede task e in riferimento §14. La matrice non può ridurre il perimetro di riferimento §2.3.

| ID | Requisito | Task | Implementazione | Evidenza richiesta | Stato corrente |
|---|---|---|---|---|---|
| A01 | Una economia, Governo/BC/valuta unici; popolazione e banche configurabili | T01 | `config.py, initialization.py` | `test_config.py`, `test_initialization.py`; [report](reports/T01.md) | Verificato T01 |
| A02 | Ledger a contropartite, bilanci di apertura e registri proprietari coerenti | T01 | `accounting/ledger.py, initialization.py` | `test_opening_accounts_and_ownership`, costi fisici e diagnostica CLI; [report](reports/T01.md) | Verificato T01 |
| A03 | Credito/depositi/riserve distinti, settlement atomico | T01/T03 | `accounting/settlement.py, finance.py` | `test_accounting.py`, erogazione cross-bank e invariato stock aggregato di riserve; [report T03](reports/T03.md) | Verificato T01/T03 |
| A04 | Bisogni primari/secondari/lusso e budget finiti | T02 | `agents/households.py, agents/decisions.py` | `test_real_kernels.py`, priorità/limiti fisici in `test_real_simulation.py`; [report T02](reports/T02.md) | Verificato T02 |
| A05 | Lavoro, salari emergenti, occupazione unica | T02 | `markets/labor.py` | Matching a turni, salari unici, revisioni e settlement fallito in `test_real_simulation.py`; trattenuta T04 in `test_treasury.py` | Verificato T02/T04 |
| A06 | Produzione vincolata da input, capitale e lavoro; giacimenti | T02 | `agents/production.py, accounting/physical.py` | Quattro fattori mancanti, energia pregressa, costo medio e invarianti su 52 settimane; [report T02](reports/T02.md) | Verificato T02 |
| A07 | Mercati distinti e prezzi transati, offerti e domanda non evasa | T02 | `markets/, contracts.py` | `test_real_markets.py`, prezzi e CPI senza scambi; acquisti pubblici in `test_treasury.py` | Verificato T02/T04 |
| A08 | Credito rolling per imprese e fabbisogni primari delle persone; confronto di massimo K banche e vincoli finanziari | T03 | `finance.py` | `test_household_primary_shortfall_requests_rolling_credit`, `test_credit_compares_other_banks_and_settles_reserves`, rifiuti/limiti in `test_finance.py`; [report T03](reports/T03.md) | Verificato T03 follow-up |
| A09 | Strumenti BC, interessi e facilities con collateral | T03/T07 | `finance.py, frontend/src/components.tsx` | `test_finance.py`, policy accesso/cap/haircut e percorso browser; [report T07](reports/T07.md) | Verificato T03/T07 |
| A10 | Tasse, conto Tesoro, acquisti pubblici | T04 | `treasury.py` | `test_treasury.py`, run 53 settimane; [report T04](reports/T04.md) | Verificato T04 |
| A11 | Asta bond e acquisti BC effettivi | T04 | `treasury.py` | Prezzo marginale, pareggi, budget e invenduto in `test_treasury.py`; [report T04](reports/T04.md) | Verificato T04 |
| A12 | Scadenza pubblica, costo ammortizzato e deficit non finanziato | T04 | `treasury.py` | Rimborso dopo 52 settimane e default controllato in `test_treasury.py`; [report T04](reports/T04.md) | Verificato T04 |
| A13 | Quote societarie, diluizione e dividendi | T05 | `equity.py, crisis.py` | Asta fallita/riuscita, pareggi, proprietari e dividendi in `test_equity_crisis.py`; scenario investimento CLI; [report T05](reports/T05.md) | Verificato T05 |
| A14 | Investimento reale e capacità da t+1 | T02/T05 | `markets/capital.py, agents/production.py` | Acquisti al costo T02 e raccolta che compra capitale installato da t+1 in `test_scenario_equity_proceeds_buy_capital_effective_next_week`; [report T05](reports/T05.md) | Verificato T02/T05 |
| A15 | Default imprese, liquidazioni e perdite | T05 | `crisis.py` | Arretrati sanati, compratore reale/assente, riparto chirografario e quote in natura in `test_equity_crisis.py`; scenario crisi CLI; [report T05](reports/T05.md) | Verificato T05 |
| A16 | Risoluzione bancaria e distinzione liquidità/solvibilità | T05 | `crisis.py, finance.py` | Caso `E=−20`, target 10, H 30, depositi insufficienti, prestiti persistenti, quote proprie e stress bancario CLI; [report T05](reports/T05.md) | Verificato T05 |
| A17 | Pausa, +1, +N, automatico e velocità | T06/T07 | `runner.py, frontend/src/components.tsx` | Manuale/batch/automatico e pausa in corso | Runner e controlli UI verificati T06/T07; `PAUSING` osservato nel browser |
| A18 | Comandi idempotenti e politiche a confine di step | T06 | `runner.py, contracts.py` | Duplicati, concorrenza e settimana assegnata | Verificato T06; [report](reports/T06.md) |
| A19 | Step atomico, errori e terminazioni distinti | T06 | `accounting/step_transaction.py, runner.py` | Rollback in fase risorse/commit T02 e crisi T05, default sovrano T04 e crisi bancaria irrisolta T05; runner in T06 | Core e runner verificati T02/T04–T06; [report T06](reports/T06.md) |
| A20 | Checkpoint/ripresa deterministica | T06/T11/T15/T17 | `checkpoint.py` | Stato, registri ordinati, RNG, checksum e CSV | Replay 100 = 40 + 60 nel [report T11](reports/T11.md). Replay mensile v3 24 = 10 + 14 tramite HTTP, con politica pendente, nel [report T17](reports/T17.md). |
| A21 | API, snapshot e riconnessione | T06/T07 | `api.py, frontend/src/main.tsx` | Eventi persi, recupero e due schede | API/WebSocket T06 e due schede/reload/recupero storico browser T07 verificati; [report T07](reports/T07.md) |
| A22 | Dashboard, pannello BC, mercati e agenti su dati reali | T07 | `frontend/src/main.tsx, frontend/src/components.tsx` | Percorso browser e ispezione UI | Verificato T07 su build FastAPI a 430/1280 px, politica pendente/attiva e dati motore; [report](reports/T07.md) |
| A23 | Salvataggi ed export di tutti i periodi | T06/T07/T12/T15/T17 | `checkpoint.py, runner.py, api.py` | CSV completo e checkpoint riproducibile | Prefisso CSV stabile durante l'avanzamento. CSV completi su 60 mesi e download browser identico all'export HTTP. [T15](reports/T15.md), [T17](reports/T17.md) |
| A24 | Metriche definite: CPI/PIL, lavoro, credito, distribuzione | T08 | `metrics/weekly.py` | [Dizionario v2](technical/t08_metric_dictionary.md), test T08, CPI imputato e bridge PIL esatto; [report](reports/T08.md) | Verificato T08: 143 test e audit 86 CSV/6.378 settimane, incluso export con gli ultimi indicatori |
| A25 | Scenari e almeno cinque seed nei principali | T08 | `scripts/t08_study.py, configs/` | [Report](reports/T08.md), cinque seed appaiati, inclusi default e collassi | Verificato per scenari a 100 persone; sensibilità alla scala documentata |
| A26 | Baseline a cinque anni, prestazioni misurate | T08/T17 | `scripts/t17_verify.py, configs/t16-calibrated.yaml` | Tempi, p95, memoria, macchina/versioni | 60 mesi verificati a 1.000 e 2.000 persone. A 2.000: mediana 8,16 s, p95 letture 235 ms, p95 conferme 16 ms, picco 281 MiB con checkpoint. [Report T17](reports/T17.md) |
| A27 | Installazione locale e build servita da backend | T09/T17 | `cli.py, api.py, scripts/start.*, pyproject.toml` | Installazione pulita e smoke test | Verificato Windows, con installazione pulita 0.9.0 da sdist, percorso browser mensile e CSV coerente. [Report T09](reports/T09.md), [report T17](reports/T17.md) |
| A28 | Target Windows e istruzioni macOS/Linux | T09 | `scripts/start.*, README.md` | Piattaforme testate e limiti dichiarati; [report T09](reports/T09.md) | Windows verificato; script POSIX controllato in Git Bash, istruzioni macOS/Linux presenti ma piattaforme NON ESEGUITE |
| A29 | Niente feature D2/D3 fittiziamente funzionanti | T07/T09 | `frontend/src/, README.md` | Audit UI, scope e README | Verificato T07/T09: UI e README coerenti con §2.3, nessun controllo attivo fittizio D2/D3 |

I percorsi Python nella colonna Implementazione sono relativi a `src/economic_sim/`, salvo prefissi espliciti `scripts/`, `configs/` e `frontend/`.

## Regole per l'evidenza

- Un nome di test non prova il superamento: riportare comando eseguito, risultato e versione del codice.
- Se un ambiente non permette una prova, indicare NON ESEGUITO e motivare; non segnarla verificata.
- I report possono essere creati in `docs/reports/` durante lo sviluppo. Non creare adesso risultati vuoti che sembrino report eseguiti.
- Una revisione documentale prova coerenza delle istruzioni, non funzionamento o plausibilità empirica del simulatore.
- Quando cambia una feature già verificata, rivalutare le prove interessate; non ripetere indiscriminatamente l'intera suite se non risolve un rischio concreto.

## Accettazione finale

T09 può dichiarare D1 completo soltanto quando le righe pertinenti sono verificate e i criteri riferimento §14.4 soddisfatti. Se il lavoro è pronto ma manca un gate ambientale, consegnare il risultato descrivendo il gate ancora aperto senza falsificare lo stato.

## Requisiti prestazionali aggiunti nell'integrazione

| ID | Requisito | Task | Implementazione | Evidenza richiesta | Stato corrente |
|---|---|---|---|---|---|
| A30 | Stato per colonne e layout compatibile NumPy | T01 | `agents/state.py` | `test_column_mapping_isolation_and_no_duplicate_balances`; [contratti](technical/t01_contracts.md) | Verificato T01 |
| A31 | Kernel batch con riferimento scalare | T02/T08 | `agents/decisions.py, agents/production.py` | Riferimenti scalari a 1/257/5.000 righe in `test_real_kernels.py`; kernel 1.000/10.000 e profilo per fase nel [report T08](reports/T08.md) | Equivalenza e confronto kernel verificati; percorso end-to-end misurato |
| A32 | Precisione monetaria e buffer/rollback coerenti | T01/T06 | `accounting/, checkpoint.py` | Budget esatti T01/T02, pareggi microquote/UM e rollback stato quote/crisi/eventi T05; [report T05](reports/T05.md) | Core e concorrenza/checkpoint verificati T01–T06; [report T06](reports/T06.md) |
| A33 | Profiling e benchmark di scala | T08 | `scripts/t08_profile.py, scripts/t08_kernels.py, scripts/t08_runner_probe.py` | Costi per fase, kernel vs end-to-end, 10.000/52 e stima 100.000; [report](reports/T08.md) | Verificato: 10.000/52 con invarianti; 13,73 GB e mediana 22,70 s/step. Reattività runner misurata, limite pubblicazione esplicito |
| A34 | Diagnostica prestazioni e cause della disoccupazione | T10 | `scripts/t10_diagnostics.py, scripts/t10_summary.py` | Equivalenza osservatori, imbuto lavoro e paghe fallite, HTTP reale, limiti risorse; [report](reports/T10.md) | Verificato: 38 test pertinenti, 1k/2k fino a 13 settimane, sonda 10k/1. Browser aggiuntivo annullato su richiesta; 100k stimato. Nessun miglioramento prestazionale o macro ancora consegnato |
| A35 | Impronte ordinate e checkpoint v2 | T11 | `history.py, simulation.py, checkpoint.py` | Ricostruzione indipendente, snapshot senza lettura dei registri confermati, modifica/riordino/omissione, rollback, conversione v1 senza sostituzione | Verificato con prova v1 emessa da 0.7.0, comandi pendenti e controlli di integrità. [Report T11](reports/T11.md) |
| A36 | Pubblicazione fuori dal lock, storico per intervalli e dettagli versionati | T12 | `runner.py, publication.py, api.py, frontend/src/useRun.ts` | Letture e comandi durante la preparazione, rollback, due schede, riconnessione, CSV e latenza | Verificato. Sonda 2.000/5 mesi con p95 letture 326 ms e mediana ciclo 5,11 s. Target prestazionali ancora aperti. [Report T12](reports/T12.md) |
| A37 | Cadenza mensile e ripresa dei salvataggi settimanali | T12 | `config.py, finance.py, treasury.py, metrics/weekly.py, checkpoint.py` | 12 step per anno, tassi e scadenze, metriche annuali, replay e caricamento del formato precedente | Verificato con run annuale, replay 12 = 11 + 1, import settimanale v2 del motore 0.8.0 e conversione v1. [Report T12](reports/T12.md) |
| A38 | Aggregati contabili esatti e invalidazione dopo scritture | T13 | `accounting/ledger.py, accounting/step_transaction.py, checkpoint.py, publication.py` | Riduzione indipendente, rifiuti, crisi, rollback, ripresa e misura prima/dopo | Verificato: 41 → 0 riduzioni globali per i bilanci al mese 6, checksum uguali da 0 a 6 mesi e invarianti complete. [Report T13](reports/T13.md) |
| A39 | Precalcolo e conversioni dei mercati con equivalenza economica | T14 | `markets/, agents/households.py, money.py, accounting/settlement.py, treasury.py` | Scarsità, soglie, rifiuti interbancari, ordine/RNG, confronto T13 e misura del ciclo completo | Verificato: a 2.000 persone checksum uguali da 0 a 6 mesi, stato completo coincidente al mese 6, mediana core 3,878 → 3,079 s. [Report T14](reports/T14.md) |
| A40 | Archivio indicizzato e checkpoint progressivo | T15 | `archive.py, checkpoint.py, publication.py, runner.py` | Prefissi confermati, indici periodo/agente, portabilità e corruzione, rollback su interruzione e picchi RAM | Verificato. Per 2.000 persone e sei mesi, picco salvataggio 1.200 → 226 MiB e import 1.061 → 216 MiB. Mediana core 2,83 → 4,53 s. [Report T15](reports/T15.md) |
| A41 | Calibrazione dell'occupazione e scala CLI/UI | T16 | `configs/t16-calibrated.yaml, configs/products-t16.yaml, config.py, cli.py, api.py, frontend/src/` | Cinque seed a 1.000 e 2.000 persone, selezione a 12 mesi e conferma a 60, invarianti e cadenza visibile | Verificato. Tutti i casi completati con invarianti. Fascia 5–15% per tutti i seed al mese 12, con deviazioni pluriennali documentate. CLI/API equivalenti all'apertura e cadenze verificate in Chrome. [Report T16](reports/T16.md) |
| A42 | Verifica di scala mensile | T17 | `scripts/t17_verify.py, configs/t16-calibrated.yaml` | 10.000/12, esito economico e invarianti, gate a 100.000 | 10.000 fino al mese 12 con default sovrano, invarianti integre e CSV completo. A 100.000 apertura verificata. [Report T17](reports/T17.md) |
| A43 | Offerte bancarie fino alle riserve disponibili e leva superiore al 3% | T17 follow-up | `treasury.py, finance.py, equity.py, configs/t16-calibrated.yaml` | Asta oltre il vecchio tetto, bilanci, soglia esatta e prestito tra banche | Test di soglia, allocazione e riconciliazione. A 10.000 tutti i titoli offerti sono venduti. Resta uno scarto di cassa di 8,37 milioni di UM al mese 12. [Report](reports/bank-leverage.md) |
