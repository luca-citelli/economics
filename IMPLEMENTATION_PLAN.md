# Piano di implementazione D1

Aggiornamento: 2 novembre 2026. **T09 completato e D1 consegnato su Windows**: installazione pulita non editable, avvio locale, build installata e percorso browser completo verificati. Restano i limiti prestazionali T08 e macOS/Linux non collaudati; [report T09](docs/reports/T09.md).

## Ripresa rapida

- Task corrente: **T10 DONE**, 13 novembre 2026: [report](docs/reports/T10.md), [piano prestazioni e calibrazione T10–T17](docs/PERFORMANCE_CALIBRATION_PLAN.md). Ulteriori prove interrotte su richiesta dell'utente per contenere i crediti.
- Ultimo risultato: diagnostica esterna al core, misure 1.000/2.000/10.000 e imbuto lavoro; 38 test pertinenti passati. Nessuna accelerazione o nuova calibrazione ancora implementata. D1 storico resta consegnato.
- Codice esistente: `src/economic_sim/`, `frontend/`, `configs/`, `scripts/`, `tests/`.
- Stato macro: `t08-calibrated.yaml`, identico al candidato misurato, completa 1.000/260 con invarianti e soddisfazione primaria minima 0,934; il profilo T05 e i candidati precedenti sono documentati come collassati.
- Stato scala: 10.000/52 completo con invarianti, working set 13,73 GB e mediana 22,70 s/step. Il target indicativo 1 settimana/s e la reattività della pubblicazione non sono raggiunti a scala D1; limiti nel report.
- Prossimo passo: T11 su incarico, usando le misure già raccolte senza ripetere la diagnosi. Non presentare 10.000/100.000 persone come preset interattivi verificati.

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
| T11 | Checksum e contratto checkpoint | NOT_STARTED | Piano T10–T17 |
| T12 | Pubblicazione e interfaccia | NOT_STARTED | Piano T10–T17 |
| T13 | Aggregati contabili | NOT_STARTED | Piano T10–T17 |
| T14 | Mercati e conversioni | NOT_STARTED | Piano T10–T17 |
| T15 | Archivio storico e memoria | NOT_STARTED | Piano T10–T17 |
| T16 | Calibrazione dell'occupazione | NOT_STARTED | Piano T10–T17 |
| T17 | Verifica integrata e scala | NOT_STARTED | Piano T10–T17 |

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
