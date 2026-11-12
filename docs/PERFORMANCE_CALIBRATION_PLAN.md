# Prestazioni, scala e calibrazione — T10–T17

Piano richiesto il 13 novembre 2026. Stato autorevole in [IMPLEMENTATION_PLAN](../IMPLEMENTATION_PLAN.md).
L'incarico corrente comprende il salvataggio del piano e T10. Le milestone successive
restano pianificate; nessuna ottimizzazione o ricalibrazione è già verificata.

## Obiettivi

- Caso interattivo principale: 2.000 persone. Obiettivi proposti: mediana del ciclo
  completo ≤1 s/settimana, p95 letture/conferme comandi ≤200 ms, picco ≤2 GiB su
  260 settimane includendo checkpoint. La pausa completa al confine dello step.
- 10.000 persone: obiettivo concreto di scala, con throughput, RAM e latenza
  pubblicati separatamente. La fattibilità si verifica progressivamente.
- 100.000 persone: obiettivo esplorativo richiesto dall'utente, prima stime e sonde
  limitate, poi gate misurati. Nessuna promessa di interattività o simulazione lunga.
- Calibrazione: fascia iniziale proposta di disoccupazione 5–15%, da valutare con
  occupazione persistente, bisogni, margini, redditi e insolvenze su più seed.
  È un criterio di scelta dello scenario, mai un vincolo imposto agli scambi.
- Contabilità esatta, ordine degli scambi/RNG, atomicità e replay restano vincoli.
  La regola dei prezzi attuale resta il riferimento; nessuna nuova regola approvata.

## Sequenza e prove di uscita

| Task | Intervento | Dipendenze e prova di uscita |
|---|---|---|
| [T10](../tasks/T10.md) | Misure di riferimento per fase/core/HTTP/browser; imbuto lavoro; scala 1k/2k/10k e stima 100k | T09. Report riproducibile, invarianti e prova che gli osservatori non alterano l'economia; limiti risorse espliciti |
| T11 | Stato corrente separato da storico; impronta incrementale dei movimenti confermati; checksum/checkpoint versionati | T10. Confronto con ricostruzione indipendente, tamper/ordine/omissione, rollback, replay e import esplicito v1 senza sovrascrittura |
| T12 | Snapshot immutabile preparato fuori dal lock; pubblicazione breve; dettagli su richiesta; storico UI incrementale; velocità comprensiva di pubblicazione | T11. Due schede, riconnessione, pausa e politiche durante commit; dati tutti della medesima versione; CSV completo e latenza misurata |
| T13 | Aggregati contabili derivati e cache invalidate dalle scritture | T12. Identità con riduzione indipendente, pagamenti rifiutati, crisi, rollback e ripresa; meno ricostruzioni misurate |
| T14 | Precalcolo offerte/score, meno conversioni e oggetti, kernel batch indipendenti | T13. Stessi scambi/importi/RNG in scarsità, soglie e pagamenti cross-bank; beneficio end-to-end |
| T15 | Archivio append-only a blocchi, indici settimana/agente, cache limitate, export e checkpoint progressivi | T11–T14. Portabilità di tutti i blocchi, verifica corruzione/interruzioni e picco RAM anche all'import; nessuna perdita dello storico |
| T16 | Nuovo scenario: domanda finale/intermedia, produttività, organici, capacità, salari/prezzi e circolante calibrati insieme; scala CLI/UI coerente | T10 e T15. Cinque seed a 1k/2k, selezione 52 settimane e conferma 260; occupazione, primari, margini, scorte e insolvenze. Miglioramento solo iniziale insufficiente |
| T17 | Verifica integrata sulla nuova baseline e consegna | T16. 1k/260, 2k/260, 10k/52; 100k soltanto dopo gate risorse; replay 100=40+60, build/installazione/browser e report prima/dopo |

T10 è concluso: [risultati](reports/T10.md). Su richiesta del 13 novembre di contenere
i crediti, la visita browser aggiuntiva e ulteriori benchmark sono annullati. Le
misure disponibili bastano a prioritizzare T11; non ripetere la diagnosi generale.

T11 stabilisce anche il contratto logico di archivio che T15 implementerà; non si
progettano due formati incompatibili. Ogni task avrà una scheda mirata prima dello sviluppo.
Moduli coinvolti: `simulation`, `serialization`, `checkpoint`, `runner`, `api`,
`accounting`, `markets`, `agents`, frontend, scenari e strumenti diagnostici.

## Metodo e limiti

Prima delle ottimizzazioni si congela scenario/seed/versione e si conserva il riferimento
economico. Si confrontano dati e scritture, non soltanto checksum di formati diversi.
Le prove temporali senza profiler sono distinte dal profiling inclusivo; tempi annidati
non si sommano. Il numero di imprese e la scala dei budget devono accompagnare ogni misura.
Per la baseline T10 si replica l'override UI, che lascia nominale il budget BC; T08 lo
ridimensionava nei suoi studi. Questa differenza va registrata, non corretta durante la misura.

Le scale grandi procedono in processi isolati, con budget wall time/RAM e risultati
parziali persistiti. Il superamento del budget è un arresto della sonda, non un collasso
economico. Le proiezioni a 100k sono stime condizionate a numero di scambi, imprese e
settimane; i costi non lineari vanno indicati. La calibrazione può aumentare il carico:
T17 rimisura il prodotto dopo T16.

Parallelismo dei soli calcoli indipendenti e ledger a interi scalati sono eventuali task
successivi, subordinati ai colli residui misurati e a decisioni esplicite su semantica,
overflow, arrotondamenti e compatibilità. Il ledger D1 resta Decimal.

Ogni chiusura aggiorna piano, matrice di accettazione, decisioni, README e report; checkpoint
Git locali, nessun push/deploy. I risultati D1 storici restano etichettati con la loro versione.
