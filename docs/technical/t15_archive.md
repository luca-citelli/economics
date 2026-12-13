# T15 — Archivio a blocchi e checkpoint v3

Il motore 0.9.0 conserva il layout 2, il checksum economico 2 e il manifesto
logico [T11](t11_checkpoint.md). La modifica riguarda il formato fisico del
salvataggio e la persistenza dello storico del run.

## Archivio del run

Ogni run usa un database SQLite temporaneo nella directory temporanea di
sistema, con connessioni distinte per il worker e i lettori e modalità WAL.
Le sei sequenze mantengono gli offset originali. Una transazione SQLite
conferma tutte le aggiunte e i relativi indici dopo validazione e preparazione
della vista. Dopo la validazione, il worker converte una sola volta i record
di ciascun blocco nella rappresentazione JSON intermedia. Usa i dati convertiti
per scrivere il blocco, aggiornare gli indici ed estendere l'impronta canonica.
L'impronta ordina le chiavi e il blocco conserva l'ordine dei campi per il CSV.
La vista viene preparata con le nuove impronte mentre le scritture SQLite sono
ancora nella transazione aperta. Il runner pubblica la vista dopo il commit.
Al fallimento si annullano sia la transazione sia lo step,
compresi saldi, scorte, RNG e impronte. La pubblicazione contiene gli offset
visibili al suo confine, che valgono anche per letture iniziate prima dello
step seguente. L'archivio è temporaneo e la ripresa avviene dal checkpoint.

I blocchi scritti dal motore contengono fino a 512 record e 512 KiB di JSON.
Un record indivisibile, come la scrittura di apertura, può superare il
limite in un blocco singolo. La cache decodificata conserva fino a 32 blocchi
e usa un budget di 4 MiB misurato sul JSON dei blocchi. I record più grandi
del budget passano direttamente al lettore. Il peso effettivo degli oggetti
Python è maggiore del JSON. Restano in memoria la coda del periodo in corso,
lo stato operativo e le viste richieste.

Per le code del ledger e del registro fisico, sia al commit sia nel
checkpoint v3, i convertitori di `Transaction`, `Posting` e `PhysicalEntry`
emettono i campi nell'ordine di dichiarazione. I valori passano dalla
conversione canonica comune, inclusi gli importi a sei decimali e gli
scalari NumPy. Le sottoclassi e gli altri registri usano la conversione
generica. La verifica integrale ricalcola le impronte dai record decodificati
con il convertitore generico. Una modifica ai campi richiede di verificare
anche la [parità dei blocchi](../../tests/test_record_serialization.py).

Gli indici persistono offset per ID, periodi di metriche/eventi ed entità
coinvolte nelle transazioni contabili. Una transazione appare una volta per
entità, dalla più recente nella pagina agente. Il CSV legge due volte lo
stesso prefisso confermato, prima per le intestazioni e poi per le righe,
e l'HTTP lo invia a segmenti. Le viste diagnostiche Python esplicitamente
complete possono ancora materializzare tutti i record.

### Verifica degli ID già registrati

Il controllo dei duplicati del periodo in corso usa gli insiemi e le mappe
in memoria. Per lo storico, ciascun registro conserva al massimo un prefisso
risultato assente dall'indice SQLite, insieme al numero di record confermati.
Il prefisso comprende il separatore finale, quindi `w1:` e `w10:` sono distinti.
Un ID con prefisso presente o senza un prefisso riconosciuto richiede la
ricerca puntuale. La lettura di un offset rimane sempre puntuale.

Solo il commit riuscito di nuovi record fa avanzare il conteggio e invalida
la risposta memorizzata. Il rollback lascia invariato lo storico. La ripresa
ricrea i registri senza copiare questa informazione nel checkpoint.
[Misura delle letture](../reports/sqlite-ids.md)

## Checkpoint portabile

Il file `.json` v3 contiene un oggetto JSON UTF-8 per riga, terminato da LF.

1. Intestazione con `checkpoint_version` (primo campo, valore 3),
   `checksum_version`, `engine_version`, `layout_version`, `economic_checksum`,
   `state`, manifesto `archive` e `runtime`.
2. Blocchi nell'ordine T11. Ogni riga contiene `stream`, `start` (inclusivo),
   `end` (esclusivo), `digest` della catena logica a `end` e `records`.
   Le sequenze vuote compaiono nel manifesto. Un cambio di raggruppamento
   conserva conteggi, digest logici e checksum economico.
3. Riga `{"checksum":"…"}` con SHA-256 dei byte delle righe precedenti, inclusi
   i terminatori. Il file termina subito dopo questa riga.

Il salvataggio verifica le impronte mentre copia i blocchi, sincronizza un
temporaneo nella directory di destinazione e lo pubblica con sostituzione
atomica. L'import verifica offset, ordine, conteggi, impronte, checksum e
riconciliazione contabile/fisica. Ricostruisce per blocchi un nuovo archivio
privato e i suoi indici prima di sostituire il run attivo.

Il loader apre anche i v2 mensili di 0.9.0 e settimanali di 0.8.0 conservando
la cadenza. Il percorso v2 storico e la conversione v1 → v2 usano il vecchio
JSON monolitico. Un successivo salvataggio ordinario crea un v3 progressivo.
Il motore 0.12.0 legge i v3 dei motori 0.9.0, 0.10.0 e 0.11.0 e verifica l'impronta usando
la versione originaria. Dopo il caricamento la partita usa il motore
corrente e conserva i parametri economici nel file. La riproduzione
del seguito con le regole originali richiede la versione originale.

Il v3 conserva il contatore dei periodi di pressione sulla capacità
per impresa quando l'espansione persistente è attiva. I soli prestiti
ammortizzabili includono scadenza e quota di capitale per periodo.
