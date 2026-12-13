# Piano di implementazione D1

Aggiornamento 13 dicembre 2026. **D1 0.7.0 consegnato su Windows** con T09. Le prove di installazione e percorso browser della consegna sono nel [report T09](docs/reports/T09.md).

## Ripresa rapida

- Ultimo task **T17 DONE**. Baseline mensile verificata su cinque anni, replay 24 = 10 + 14 e installazione Windows collaudati. [Report T17](docs/reports/T17.md)
- Follow-up credito input **DONE** in 0.11.0. Erogazione per materie prime, acquisti e replay verificati. [Report](docs/reports/input-credit.md)
- Follow-up espansione T16 **DONE** in 0.12.0. Domanda persistente, cassa/quote/credito a rate e installazione differita, con misure del ciclo a 1.000 e 2.000. [Report](docs/reports/capacity-expansion.md)
- Piano d'investimento vettorizzato per quantità, vincoli e costi stimati. [Equivalenza e tempi](docs/reports/capacity-expansion.md#piano-degli-investimenti-per-colonne)
- Conversione dei registri a blocchi **DONE**. A 2.000 persone, mediana da 5,16 a 4,50 s e picco RAM di circa 254 MiB. Checksum identici e replay 12 = 8 + 4. [Report](docs/reports/archive-commit.md)
- Diagnosi del ciclo **DONE**. Prototipo isolato a 2.000 persone, mediana da 4,80 a 3,54 s su due prove di otto mesi. Patch sperimentale separata dal motore. [Misure e priorità](docs/reports/cycle-costs.md)
- Analisi di fattibilità CUDA **DONE**. Due calcoli delle famiglie equivalenti per cinque mesi, pari allo 0,0082% del tempo CPU a 2.000 persone. Sonda esterna, motore invariato. [Misure e stime di lavoro](docs/reports/cuda-feasibility.md)
- Controllo ID SQLite **DONE**. A 2.000 persone le letture per ID al mese 6 scendono da 53.767 a 8 e la mediana del ciclo da 4,583 a 4,389 s. [Risultati e riproduzione](docs/reports/sqlite-ids.md)
- Serializzazione specializzata **DONE**. Rispetto a `6439a16`, a 2.000 persone la mediana del mese pubblicato scende da 4,277 a 3,540 s (−17,2%). Checkpoint e CSV identici. [Risultati e riproduzione](docs/reports/record-serialization.md)
- A 2.000 persone per 60 mesi, picco di 281 MiB con checkpoint e p95 delle conferme di 16 ms. Mediana del ciclo di 8,16 s e p95 delle letture di 235 ms, sopra i target. [Report T17](docs/reports/T17.md)
- Codice esistente: `src/economic_sim/`, `frontend/`, `configs/`, `scripts/`, `tests/`.
- Stato macro: su cinque seed a 1.000 e 2.000 persone, disoccupazione T16 al 6,20–6,95% a 12 mesi e al 15,70–18,85% a 60 mesi. Tutti i run completano con invarianti.
- Scala a 10.000 persone con motore 0.10.0: aste bancarie fino alle riserve disponibili e leva superiore al 3%. Il prezzo d'asta lascia 8,37 milioni di UM da coprire al mese 12. [Follow-up T17](docs/reports/bank-leverage.md)
- A 100.000 persone, apertura verificata con picco di 1,24 GiB sul motore 0.9.0. [Report T17](docs/reports/T17.md)
- Tra le prossime attività su incarico rientrano la verifica delle singole ottimizzazioni su orizzonte lungo, la calibrazione dell'espansione e il dimensionamento dell'emissione rispetto al prezzo d'asta.

## Stato delle milestone

| ID | Task | Dipendenze | Stato | Evidenza di completamento |
|---|---|---|---|---|
| T01 | [Contratti e inizializzazione](tasks/T01.md) | Nessuna | DONE | [Report](docs/reports/T01.md): 52 test, Ruff, build, CLI e wheel verificati; `26986e7` |
| T02 | [Economia reale](tasks/T02.md) | T01 | DONE | [Report](docs/reports/T02.md): 86 test, Ruff, build, 52 settimane/CSV e invarianti; `210063a` |
| T03 | [Banche e politica monetaria](tasks/T03.md) | T01–T02 | DONE | Follow-up credito familiare/cross-bank; 109 test, run T03 52 settimane; [Report](docs/reports/T03.md) |
| T04 | [Governo e debito](tasks/T04.md) | T03 | DONE | [Report](docs/reports/T04.md) |
| T05 | [Capitale e crisi](tasks/T05.md) | T02–T04 | DONE | [Report](docs/reports/T05.md): 125 test, Ruff, build, quattro run CLI/52 settimane; `1ecb7a2` |
| T06 | [Runner e API](tasks/T06.md) | T01–T05 | DONE | [Report](docs/reports/T06.md): runner, API, checkpoint, replay 100=40+60 e suite completa |
| T07 | [Frontend interattivo](tasks/T07.md) | T06 | DONE | [Report](docs/reports/T07.md): build locale, browser reale, due schede, politica attiva/pendente, CSV e 139 test |
| T08 | [Calibrazione e robustezza](tasks/T08.md) | T01–T07 | DONE | [Report](docs/reports/T08.md): dizionario v2, 5 seed/scenari, 1.000/260, 10.000/52, 143 test, Ruff e audit CSV; checkpoint `ed8a0ec` |
| T09 | [Consegna](tasks/T09.md) | T08 | DONE | [Report](docs/reports/T09.md): 146 test, installazione pulita Windows, build installata, riavvio/ripresa deterministica e download CSV verificati; checkpoint `445fe4d` |

Gli ID con zero iniziale corrispondono a T1–T9 nella tabella riferimento §15. Non sono task aggiuntivi.

## Manutenzione autorizzata e sviluppi pianificati

| ID | Task | Stato | Evidenza |
|---|---|---|---|
| T10 | [Misure e lavoro](tasks/T10.md) | DONE | [Report](docs/reports/T10.md): 38 test, misure core/HTTP, diagnosi occupazione; browser aggiuntivo annullato su richiesta |
| T11 | [Checksum e contratto checkpoint](tasks/T11.md) | DONE | [Report](docs/reports/T11.md): 168 test, replay, conversione v1, equivalenza con 0.7.0, sonda snapshot e build. Checkpoint `20823e6` |
| T12 | [Pubblicazione, interfaccia e step mensili](tasks/T12.md) | DONE | Letture e comandi durante pubblicazione, browser a due schede, replay, CSV e latenza misurata. Checkpoint `9f5a1b7`. [Report](docs/reports/T12.md) |
| T13 | [Aggregati contabili](tasks/T13.md) | DONE | Riduzione indipendente, pagamenti rifiutati, crisi, rollback, ripresa e confronto con T12. Checkpoint `c1d0166`. [Report](docs/reports/T13.md) |
| T14 | [Mercati e conversioni](tasks/T14.md) | DONE | Scambi, importi e RNG equivalenti a T13, mediana core inferiore del 20,6% nel campione a 2.000 persone. [Report](docs/reports/T14.md) |
| T15 | [Archivio storico e memoria](tasks/T15.md) | DONE | Blocchi e indici persistiti, export e checkpoint v3 progressivi. Portabilità, rollback, corruzione e picchi RAM misurati. [Report](docs/reports/T15.md) |
| T16 | [Calibrazione dell'occupazione](tasks/T16.md) | DONE | 190 test, build e browser. Cinque seed per popolazione a 12 e 60 mesi con invarianti, deviazioni dalla fascia documentate. [Report](docs/reports/T16.md) |
| T17 | [Verifica integrata e scala](tasks/T17.md) | DONE | 60 mesi a 1.000 e 2.000, 12 a 10.000 con default sovrano e invarianti verificate, apertura a 100.000. Replay, build e Chrome su Windows. [Report](docs/reports/T17.md) |

## Regole di avanzamento

- Stati ammessi: `NOT_STARTED`, `IN_PROGRESS`, `BLOCKED`, `DONE`.
- Una milestone è DONE solo dopo le prove della scheda. Se il codice è scritto ma le prove non sono eseguibili, mantenere IN_PROGRESS/BLOCKED e motivare.
- Avanzamento sequenziale di default. È possibile definire in anticipo contratti di componenti successivi; non dichiararli implementati.
- Componenti economiche future sono disattivate esplicitamente nei profili incrementali, mai sostituite con transazioni gratuite.
- Alla fine del task aggiornare la riga, questo riepilogo iniziale, DECISIONS se necessario e docs/ACCEPTANCE.
- Conservare il dettaglio lungo in un report di task creato al completamento, con percorso riportato nella tabella. Non gonfiare indefinitamente il file caricato a ogni sessione.
- Revisioni economiche T01/T04/T05: verifica del ledger e delle contropartite; non sono richieste automatiche di approvazione dell'utente.

## Evidenze da registrare alla chiusura

Per ogni task registrare data, commit se disponibile, parti implementate, comando esatto di verifica, risultato/exit code, ambiente, limiti, regressioni note e prossimo passo. Non copiare tutto l'output dei test nel piano: collegare il report pertinente.

## Traguardi

- Fondamenta D0: T01 più infrastruttura tecnica iniziale; non dichiarare la demo interattiva pronta.
- Economia integrata da CLI: dopo T05, con le verifiche economiche pertinenti.
- Prima interazione browser reale: dopo T07.
- Primo deliverable D1: solo dopo T08–T09 e matrice di accettazione verificata.

## Vincolo trasversale aggiunto: efficienza NumPy

T01 ha predisposto stato per colonne/ID/RNG e confine ledger. T02 ha verificato kernel batch contro riferimenti scalari e undo del singolo step senza copia dei journal storici. T03–T05 preservano allocazioni e precisione; T06 estende isolamento/checkpoint al runner; T08 misura profiling ed equivalenza. Leggere il modulo performance solo nei task pertinenti.
