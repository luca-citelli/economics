# Banche e credito

Documento normativo corrente (revisione 3.2). Riferimenti storici: §8.5. I numeri sono conservati per continuità, non richiedono un documento monolitico. Vedi [indice](../INDEX.md).

### 8.5 Credito: prezzo e razionamento

Un contratto registra debitore, banca, capitale, tasso annuale, data di revisione, arretrati, scopo, garanzie e stato. D1: credito rolling con revisione per periodo, interessi sul capitale a inizio periodo e nuovi utilizzi remunerati dallo step successivo. Il mancato rinnovo comporta un preavviso/rientro configurato, non cancellazione del debito.

Le banche pubblicano/offrono tassi specifici:

`loan_rate = max(policy_rate + funding_spread, reserve_rate) + operating_spread + expected_loss_rate + capital_premium`

La formula è una regola comportamentale proposta. Probabilità di default e perdita attesa devono avere lo stesso orizzonte annuale del tasso. Il merito creditizio usa redditi/copertura interessi, debito, patrimonio e precedenti arretrati; coefficiente e limiti sono espliciti.

Il cliente considera al massimo K banche, sceglie il minor costo fra offerte ammissibili e accetta una sola erogazione per lo stesso fabbisogno. Erogazioni parziali ammesse se il contratto lo prevede.

Un'impresa attiva chiede al massimo una volta per periodo il disavanzo fra il
proprio deposito disponibile e la somma di salari pianificati e input minimi.
Per gli input si usa la ricetta del piano, al netto delle scorte disponibili,
valutata ai prezzi di riferimento della fase di pianificazione. Per le
estrattive che consumano energia, il fabbisogno acquistabile copre il ciclo
successivo, tenendo conto delle scorte che il piano usa nel periodo corrente.
Il prestito viene accreditato prima del lavoro. Il mercato delle risorse
regola poi gli acquisti effettivi, con quantità e prezzi propri. La stima
finanzia un ciclo di input e lascia fuori l'accumulo facoltativo di scorte.

Le richieste delle persone coprono l'eventuale fabbisogno dei tre beni primari.
La stima familiare sottrae al costo del paniere primario la
liquidità disponibile e il reddito netto atteso per il periodo; non finanzia bisogni secondari,
lusso o acquisti di titoli. Il reddito atteso usa l'ultima stima netta e, se disponibile, il salario
netto del contratto corrente. Un reddito annuo atteso nullo non sostiene credito.

Il conto del cliente resta presso la banca scelta all'apertura. Se presta una banca diversa, il
credito verso il cliente e il deposito vengono creati insieme e le riserve sono trasferite dalla
banca prestatrice a quella del conto con un unico settlement. L'erogazione interbancaria non può
eccedere le riserve disponibili della banca prestatrice; in caso contrario si concede solo la quota
ammissibile o si registra un rifiuto di liquidità. Interessi e rimborsi di capitale dello stesso
prestito regolano le riserve nella direzione opposta. Nei pagamenti successivi si tenta il
rifinanziamento ammesso; se il settlement fallisce, l'obbligazione resta in arretrato. I parametri
di prezzo T03 sono comuni alle banche, quindi le offerte hanno lo stesso tasso; a parità di tasso
si preferisce la maggiore quota sostenibile e poi la banca del cliente.

Vincoli D1, semplificati e non presentati come normativa vigente:

- limite di leva `capitale / esposizione totale > min_equity_ratio`, 3% di default
  e nella baseline mensile T16. L'esposizione è il totale delle attività contabili.
  Nel profilo completo si deducono le azioni proprie sia dal capitale sia
  dall'esposizione. Il nuovo credito è limitato ai micro-UM che lasciano il
  rapporto strettamente sopra soglia;
- limite di concentrazione sul debitore;
- limiti debito/reddito o copertura del servizio del debito;
- liquidità e garanzie sufficienti per regolare deflussi plausibili;
- rendimento atteso superiore alla soglia di convenienza della banca.

Ogni rifiuto registra il vincolo che ha bloccato il credito. Il credito può essere razionato anche se il richiedente accetta un tasso elevato.

L'erogazione alla propria clientela fa crescere l'esposizione della banca
prestatrice. Nell'erogazione tra banche, il prestatore sostituisce riserve con
il credito e deve già superare la soglia. La banca del conto riceve nuove
riserve e depositi, quindi il suo margine di leva limita l'importo.
Le perdite possono portare una banca sotto soglia e attivare i limiti agli
acquisti di titoli, ai nuovi prestiti e ai dividendi. Le regole di crisi
restano nel [modulo di risoluzione](failures_and_bankruptcies.md).

I depositi ricevono un tasso definito dalla politica commerciale della banca, ad esempio `deposit_rate = pass_through × reserve_rate`, con parametri e limiti espliciti. Nel D1 niente trasferimenti speculativi fra banche per inseguire il tasso; la scelta della banca resta quella iniziale salvo risoluzione.

### Prestito per l'espansione

Il credito per i [beni capitali](investments.md) è distinto dal
circolante. Il tasso quotato resta fisso e non scende sotto zero.
La banca verifica che il flusso incrementale del progetto copra
capitale e interessi della prima rata moltiplicati per il coefficiente
di copertura configurato, con minimo uno. Si applicano anche i limiti
ordinari di leva, debito, concentrazione e liquidità.

Il capitale rientra in due anni del modello con quote di capitale
costanti al micro-UM, prima rata dal periodo successivo e saldo residuo
alla scadenza. Gli interessi si calcolano sul capitale a inizio periodo.
Gli arretrati di interessi restano distinti dal capitale non pagato.
Quest'ultimo è lo scarto tra debito residuo e saldo previsto dal piano.
Il settlement paga capitale e interessi insieme. Una rata mancata viene
ritentata in chiusura e concorre alle regole di crisi anche se il
tasso è zero.
