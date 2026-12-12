# Quanto conviene spostare il motore su CUDA?

12 dicembre 2026 · [T17](../../tasks/T17.md#fattibilità-di-cuda) · Motore 0.12.0, sorgenti `bf7e540`

**Per accelerare una singola partita a 2.000 persone terrei il motore su CPU.**
Due calcoli delle famiglie funzionano sulla RTX 5060 Ti e danno gli stessi
risultati per cinque mesi. Insieme assorbono lo **0,0082%** del mese sulla CPU.
La parte difficile di una migrazione completa riguarda l'ordine degli scambi,
il regolamento dei pagamenti e la contabilità esatta. La sola chiusura del
mese con archivio e vista richiede già **2,11 secondi** in media.

## Quanto lavoro richiederebbe

Stime orientative per una persona esperta del progetto e di CUDA, a tempo
pieno, con hardware NVIDIA disponibile. Gli intervalli indicano l'impegno
totale di ogni opzione e hanno incertezza crescente. Il criterio è mantenere
le regole economiche attuali. L'interfaccia utente rimane la stessa.

| Perimetro | Lavoro stimato | Interventi |
|---|---:|---|
| Prototipo su 2–4 funzioni indipendenti | 2–5 giorni | Adattare le formule, verificare tipi e soglie, misurare anche le copie. La sonda allegata copre due funzioni. |
| Motore ibrido utilizzabile e mantenibile | 3–6 settimane | Interfaccia comune CPU/GPU, buffer riusabili, funzioni aggregate, integrazione con il worker, test su due percorsi, installazione e ripiego su CPU. |
| Nucleo economico residente su GPU, eliminando NumPy dal calcolo | 6–12 mesi-persona o più | Riscrivere stato, aritmetica, mercati, credito, crisi, casualità e ripristino. Restano sull'host avvio, comandi, persistenza e servizio HTTP. |

Per l'ultima opzione stimerei 3–6 settimane per dati e casualità, 5–10 per
contabilità e arrotondamenti, 7–14 per mercati e pagamenti, 6–12 per le altre
fasi economiche e 5–10 per integrazione, salvataggi e regressioni. Il rischio
maggiore è spendere questi mesi e dover ancora eseguire in serie molte
operazioni sulla GPU. Un vincolo di identità assoluta fra architetture o
una nuova regola di allocazione richiederebbero una stima separata.

## Che cosa rallenta il mese

Scenario mensile T16, seed 42, 2.000 persone, 33 imprese, tre banche e
budget BC nominale dello scenario. Medie dei primi cinque `Simulation.step`
con preparazione della vista nella transazione, timer attivi e senza HTTP.
La pubblicazione è sottratta dal tempo del commit per evitare duplicazioni.

| Fase | Secondi per mese | Quota |
|---|---:|---:|
| Ordini, scambi e consumi finali | 1,896 | 42,8% |
| Registri, impronte, indici e SQLite | 1,535 | 34,6% |
| Preparazione della vista, incluso il checksum | 0,574 | 12,9% |
| Tutto il resto | 0,427 | 9,6% |
| **Mese** | **4,432** | **100%** |

Le quote sono arrotondate. Il tempo mediano del mese è 4,409 s.
Il solo commit con vista ha una mediana di 2,131 s e supera 2 s in tutti
e cinque i mesi. Con quei costi invariati e nessuna sovrapposizione, anche
accelerando di dieci volte **tutto** ciò che precede il commit si
arriverebbe a circa 2,34 s di media. Il [traguardo di 1 s](../PERFORMANCE_CALIBRATION_PLAN.md)
richiede quindi un intervento anche su registri e pubblicazione.

Le quattro funzioni di [decisions.py](../../src/economic_sim/agents/decisions.py)
sommano appena **0,458 ms** per mese, lo **0,0103%** del totale. Sono il budget
di consumo, la soddisfazione, la produzione potenziale e la revisione dei prezzi.
Le prime due costano 0,364 ms dentro il ciclo. Altre operazioni NumPy sono
distribuite nel progetto e restano fuori da questo conteggio.

## Prova sulla RTX 5060 Ti

La [sonda Python](cuda/probe.py) carica [due funzioni CUDA in PTX](cuda/households.ptx)
tramite il driver, un thread per famiglia, in doppia precisione. La prima
calcola le intenzioni di spesa prima della quantizzazione e la seconda la
soddisfazione dopo gli scambi. In mezzo, i mercati operano sulla CPU.

| Righe elaborate | NumPy | CUDA con copie di andata e ritorno | CUDA con dati già sulla GPU |
|---:|---:|---:|---:|
| 2.000 | 0,209 ms | 0,456 ms | 0,047 ms |
| 10.000 | 1,122 ms | 0,838 ms | 0,045 ms |
| 100.000 | 15,983 ms | 3,933 ms | 0,155 ms |

La tabella misura la coppia di funzioni isolata a caldo. Gli input sono
quelli del primo mese. Le ultime due righe replicano le osservazioni 5 e
50 volte per misurare il costo su più dati, senza simulare economie più grandi.
Il risultato a 100.000 righe corrisponde a circa **12 ms** risparmiati sulle
due funzioni. Da questo valore non si ricava il tempo di un mese a 100.000 persone.

I tempi sono mediane di cinque mediane. Ogni serie scarta 12 giri di
riscaldamento e ne misura 99 ruotando l'ordine dei tre casi. L'ordine
delle dimensioni si inverte fra le serie. A 2.000 righe le cinque mediane
con copie vanno da 0,454 a 0,945 ms, contro 0,207–0,220 ms per NumPy.
Sono esclusi inizializzazione, compilazione, allocazione dei buffer CUDA
e preparazione dei dati. NumPy alloca i propri risultati come nel motore.
Il tempo con copie include sette trasferimenti in ingresso e due in uscita,
sincroni rispetto alla disponibilità del risultato sulla CPU. L'ultima
colonna include lancio e sincronizzazione per funzione. Rappresenta il caso
favorevole in cui si possano lasciare anche i risultati in memoria video.
Trasferimenti raggruppati o dati statici residenti potrebbero cambiare i
tempi. Il massimo risparmio delle due funzioni nel ciclo resta il loro costo.

## Perché il passaggio completo richiede una riscrittura

1. **Stato e accessi.** [ColumnTable](../../src/economic_sim/agents/state.py)
   dispone già di colonne numeriche. Gli accessi producono copie immutabili
   e i servizi leggono spesso singoli elementi, trasformano array in liste
   e consultano dizionari. Occorrerebbe tenere sul dispositivo blocchi
   contigui per più fasi, indicizzati per ID, evitando viaggi per singolo
   agente. CuPy può aiutare con le formule. Dipende a sua volta da NumPy
   e gli array CuPy escludono gli oggetti Python come `Decimal`.
2. **Ordine e scarsità.** In [clear_market](../../src/economic_sim/markets/goods.py)
   si possono anticipare punteggi e preferenze. Se due clienti vogliono
   l'ultima unità, la riceve il primo nella permutazione in grado di pagare.
   Il secondo può provare un altro venditore. Un rifiuto interbancario può
   cambiare entrambi gli esiti. Anche prodotti diversi condividono le riserve
   delle stesse banche. Le operazioni atomiche GPU da sole non impongono
   quella priorità. Occorre serializzare i conflitti oppure dimostrare
   l'equivalenza di una nuova procedura per gruppi di ordini.
3. **Contabilità.** [Settlement.purchase](../../src/economic_sim/accounting/settlement.py)
   coordina depositi, eventuale rifinanziamento, riserve, costo medio e
   consegna. [Ledger.post](../../src/economic_sim/accounting/ledger.py)
   verifica il pareggio per entità e i vincoli prima della scrittura.
   [money.py](../../src/economic_sim/money.py) usa 50 cifre di precisione,
   arrotondamento al pari e passo di 0,000001 UM. Un intero con segno a
   64 bit in micro-UM arriva a circa 9,22 × 10¹² UM, mentre il contratto
   accetta moduli inferiori a 10²⁴ UM. Servirebbero aritmetica più ampia
   e verifiche su conversioni, prodotti, divisioni e somme intermedie.
4. **Riproducibilità e recupero.** [RandomStreams](../../src/economic_sim/random_utils.py)
   usa PCG64 e salva lo stato dei singoli flussi. Un percorso ibrido può
   riusare le permutazioni attuali. Eliminando NumPy occorrerebbe riprodurre
   anche le distribuzioni e l'ordine delle estrazioni o versionare la
   discontinuità. Le riduzioni numeriche possono cambiare gli esiti vicini
   a una soglia. [Rollback](../../src/economic_sim/accounting/step_transaction.py),
   [pubblicazione](../technical/t12_publication.md) e [checkpoint](../technical/t15_archive.md)
   richiedono un confine coerente tra GPU e CPU anche se un'operazione fallisce.

## Priorità

Per una partita interattiva proverei prima su 60 mesi la [patch sperimentale
CPU](cycle-costs.md). In due repliche di otto mesi sul runner a 2.000 persone
aveva portato la mediana da 4,804 a 3,540 s. È una prova precedente con
metodo diverso, separata dai timer qui riportati. Poi misurerei la
codifica dei registri e la preparazione delle scritture dei pagamenti.

Riconsidererei CUDA se aumentasse molto il lavoro matematico indipendente
per famiglia o se l'obiettivo diventasse eseguire molte simulazioni
indipendenti insieme. In quel caso confronterei scenari completati per ora
anche con più processi CPU separati, includendo il costo dei registri.
I mesi successivi della stessa partita dipendono dallo stato del mese precedente.

## Verifica e riproduzione

Windows build 26300, Ryzen 5 7600X, GeForce RTX 5060 Ti da 16 GB,
driver 610.88, compute capability 12.0, Python 3.11.9 e NumPy 2.2.6.
Con le dipendenze di sviluppo del progetto, dalla radice in PowerShell
sono stati eseguiti i seguenti comandi con esito 0.

```powershell
nvidia-smi --query-gpu=name,driver_version,memory.total,compute_cap --format=csv
.venv/Scripts/python.exe -m docs.reports.cuda.probe | Tee-Object -FilePath runs/cuda-study-1212/series.jsonl
.venv/Scripts/python.exe -m pytest -q tests/test_real_kernels.py tests/test_real_markets.py tests/test_accounting.py --basetemp=runs/cuda-study-1212/test-real
.venv/Scripts/ruff.exe check docs/reports/cuda/probe.py
.venv/Scripts/ruff.exe format --check docs/reports/cuda/probe.py
```

Per ripetere la sonda basta il comando Python senza `Tee-Object`. Per
registrare l'output in un nuovo percorso creare prima la directory.
Per i test scegliere una destinazione temporanea libera.

I [dati della misura](cuda/measurements.jsonl) riportano i timer CPU,
le 15 serie e i checksum. In un secondo run la sonda ha restituito al
motore gli array CUDA dopo un confronto byte per byte con NumPy per
entrambe le funzioni a ogni mese. I sei checksum dall'apertura al mese 5
coincidono. La validazione integrale è passata in entrambi i run.
Il secondo run esegue entrambi i calcoli per verifica e non misura
la velocità del motore ibrido. Sono passati anche 32 test CPU mirati.

Restano fuori dalla prova un intero motore CUDA, la ripresa da checkpoint
su GPU, le partite lunghe e il confronto tra driver o architetture. I
[vincoli D1](../technical/performance_and_vectorization.md), i sorgenti
del simulatore e le dipendenze dell'applicazione restano invariati.

### Riferimenti tecnici

- [NVIDIA, trasferimenti e limiti del parallelismo](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html)
- [NVIDIA, sincronizzazione delle copie e dei lanci](https://docs.nvidia.com/cuda/cuda-driver-api/api-sync-behavior.html)
- [CuPy, dipendenze](https://docs.cupy.dev/en/stable/install.html) e [differenze con NumPy](https://docs.cupy.dev/en/stable/user_guide/difference.html)
- [CuPy, generatori disponibili](https://docs.cupy.dev/en/stable/reference/random.html) e [NumPy, PCG64](https://numpy.org/doc/stable/reference/random/bit_generators/pcg64.html)
