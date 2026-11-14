# Prestazioni, scala e calibrazione — T10–T17

Piano richiesto il 13 novembre 2026. Stato autorevole in [IMPLEMENTATION_PLAN](../IMPLEMENTATION_PLAN.md).
Gli incarichi e le evidenze di ciascuna milestone sono riportati nel piano di implementazione.

## Obiettivi

- Caso interattivo principale: 2.000 persone. Obiettivi proposti: mediana del ciclo
  completo ≤1 s/step, p95 letture/conferme comandi ≤200 ms, picco ≤2 GiB su
  cinque anni del modello (60 mesi) incluso il checkpoint. La pausa completa al confine dello step.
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
| [T11](../tasks/T11.md) | Stato corrente separato da storico; impronta incrementale dei movimenti confermati; checksum/checkpoint versionati | T10. Confronto con ricostruzione indipendente, tamper/ordine/omissione, rollback, replay e import esplicito v1 senza sovrascrittura |
| [T12](../tasks/T12.md) | Snapshot immutabile fuori dal lock, dettagli su richiesta, storico UI incrementale e velocità comprensiva di pubblicazione. Passaggio a step mensili | T11. Due schede, riconnessione, pausa e politiche concorrenti, dati versionati, CSV completo, latenza e replay mensile |
| [T13](../tasks/T13.md) | Aggregati contabili derivati e cache invalidate dalle scritture | T12. Identità con riduzione indipendente, pagamenti rifiutati, crisi, rollback e ripresa; meno ricostruzioni misurate. [Report](reports/T13.md) |
| [T14](../tasks/T14.md) | Precalcolo offerte e score, riduzione delle conversioni e selezione batch dei candidati | T13. Stessi scambi, importi e RNG in scarsità, alle soglie e nei pagamenti interbancari. Misura sul core completo |
| [T15](../tasks/T15.md) | Archivio append-only a blocchi, indici periodo/agente, cache limitate, export e checkpoint progressivi | T11–T14. Portabilità di tutti i blocchi, verifica corruzione/interruzioni e picco RAM anche all'import; nessuna perdita dello storico |
| [T16](../tasks/T16.md) | Nuovo scenario: domanda finale/intermedia, produttività, organici, capacità, salari/prezzi e circolante calibrati insieme; scala CLI/UI coerente | T10 e T15. Cinque seed a 1k/2k, selezione a 12 mesi e conferma a 60. Occupazione, primari, margini, scorte e insolvenze per l'intero orizzonte |
| [T17](../tasks/T17.md) | Verifica integrata sulla nuova baseline e consegna | T16. 1k/60 e 2k/60 mesi, 10k/12 mesi. 100k dopo il gate risorse. Replay su due anni (24 = 10 + 14 mesi), build, installazione, browser e confronto con la baseline |

T10 è concluso: [risultati](reports/T10.md). Su richiesta del 13 novembre di contenere
i crediti, la visita browser aggiuntiva e ulteriori benchmark sono annullati. Le
misure disponibili bastano a prioritizzare T11; non ripetere la diagnosi generale.

Il [contratto logico dell'archivio](technical/t11_checkpoint.md) definito da T11
vale anche per i blocchi previsti in T15. Ogni task avrà una scheda mirata prima dello sviluppo.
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
periodi. I costi non lineari vanno indicati. La calibrazione può aumentare il carico:
T17 rimisura il prodotto dopo T16.

Parallelismo dei soli calcoli indipendenti e ledger a interi scalati sono eventuali task
successivi, subordinati ai colli residui misurati e a decisioni esplicite su semantica,
overflow, arrotondamenti e compatibilità. Il ledger D1 resta Decimal.

Ogni chiusura aggiorna piano, matrice di accettazione, decisioni, README e report; checkpoint
Git locali, nessun push/deploy. I risultati D1 storici restano etichettati con la loro versione.
