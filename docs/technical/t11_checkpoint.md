# Checkpoint v2 e registri storici

Il [contratto T15](t15_archive.md) specifica l'archivio fisico corrente
e il checkpoint v3. Il manifesto logico e le impronte qui descritti
valgono per entrambi i formati.

Il [contratto T12](t12_publication.md#checkpoint) specifica la cadenza mensile,
la lettura dei v2 settimanali e la versione corrente del motore.

Motore/package **0.8.0**, layout NumPy **2**, schema stato **2**, checksum
economico **2** e archivio logico **1**. Lo snapshot HTTP rimane nello schema 1
ed espone `checksum_version: 2`.

## Stato corrente e record

`state` contiene colonne degli agenti, conti e saldi, inventari, vincoli,
contratti, RNG, politiche, l'ultimo risultato dei mercati e i dati operativi
necessari al prossimo step. `state.orders` conserva l'ordine delle mappe di
depositi, riserve, occupazione, prestiti, bond, emissioni di quote e prestiti BC.
`state.product_input_order` registra le sequenze di chiavi di `recipe` e
`initial_inputs` per ciascun prodotto, nell'ordine del catalogo per ID.
Il profilo runtime, le conferme dei comandi, il contatore server e le code
runner sono in `runtime`, escluso dal checksum economico. Le politiche
economiche già programmate dal runner risiedono anche in `state`.

L'archivio logico conserva sei sequenze con offset a partire da zero.

| Nome | Record e ordine |
|---|---|
| `ledger` | Una transazione per record, in ordine di posting. Mantiene l'ordine delle righe dare/avere |
| `physical` | Un movimento per record. Movimenti della stessa transazione conservati nell'ordine di applicazione |
| `credit_requests` | Una decisione per prima richiesta, in ordine di registrazione. L'indice per ID viene ricostruito dai record |
| `metrics` | Una riga per settimana conclusa |
| `events` | Una riga per settimana conclusa, con eventi in ordine di emissione |
| `cpi` | Valore iniziale della settimana 0 e valori calcolati a chiusura |

Le dotazioni e le scritture iniziali contribuiscono alle impronte. Una settimana
terminale può concludersi prima del calcolo del CPI. Nel modello sincrono, le
operazioni dirette fuori dallo step compaiono nell'impronta alla lettura.
`Simulation.economic_state()` fornisce la proiezione diagnostica completa,
con la stessa struttura economica di 0.7.0 e la versione del motore corrente.

## Impronte

Per ogni sequenza con nome `name`, `H₀ = SHA-256(ASCII("economic-sim/archive/v1/" + name))`.
Per il record successivo, `Hᵢ₊₁ = SHA-256(Hᵢ || u64be(len(bytes)) || bytes)`,
dove `Hᵢ` è il digest binario di 32 byte, `u64be` è la lunghezza a 8 byte
big-endian e `bytes` è il JSON canonico UTF-8 del record. La codifica ordina le
chiavi, usa separatori compatti, conserva Unicode, rifiuta valori non finiti
e rappresenta gli importi Decimal con stringhe a sei decimali.

Il manifesto è `{"version":1,"streams":{name:{"count":N,"digest":hex(Hₙ)}}}`.
Il checksum economico è SHA-256 del JSON canonico dell'oggetto con
`checksum_version`, `state` e `archive` (qui il solo manifesto).
Ogni step estende le impronte sui soli record aggiunti, dopo le verifiche
del commit. L'undo ripristina la mappa delle impronte e tronca le code
di record, compreso l'indice delle richieste. A confine, lo snapshot usa
i conteggi e le impronte salvati senza serializzare i record già confermati.
`validate(full=True)` riconcilia anche i registri dall'inizio.

Il formato a blocchi suddivide ogni sequenza in blocchi contigui identificati da nome,
offset iniziale e numero di record. L'impronta a fine blocco è quella della
sequenza prefissata allo stesso offset finale. La suddivisione o la dimensione
dei blocchi lascia identico il manifesto per gli stessi record ordinati. I
punti di inizio/fine di ciascun blocco devono concatenarsi senza lacune,
sovrapposizioni o inversioni. [Layout fisico e indici](t15_archive.md)

## File, verifica e migrazione

Il JSON v2 contiene `checkpoint_version`, `checksum_version`, `engine_version`,
`layout_version`, `economic_checksum`, `checksum`, `state`, `archive` e `runtime`.
In questo file `archive.records` contiene tutte le sequenze del manifesto.
`checksum` copre l'intero oggetto JSON canonico escludendo solo il campo
`checksum`. Al caricamento si verificano versioni, checksum del file, checksum
economico, conteggi e impronte ricostruiti dai record; il ripristino verifica
inoltre la riconciliazione degli stock e la proiezione del nuovo motore.
Queste impronte verificano l'integrità rispetto al contenuto atteso; il formato
usa hash senza chiave o firma.

Il salvataggio ordinario scrive un temporaneo nella directory di destinazione,
chiama `fsync` e sostituisce il file. Il caricamento apre un nuovo run in pausa.
Per un checkpoint **v1 di 0.7.0/layout 2** usare esplicitamente
`economic-sim migrate-checkpoint ORIGINE DESTINAZIONE`. La conversione verifica
entrambi i checksum v1, le invarianti e la proiezione economica ripristinata.
Scrive il v2 su un nuovo percorso e conserva il file di origine, le sequenze,
la configurazione e l'idempotenza. Pubblica il temporaneo con rename senza
sostituzione su Windows o hard link nella stessa directory su POSIX, così una
destinazione comparsa durante l'operazione viene preservata.
