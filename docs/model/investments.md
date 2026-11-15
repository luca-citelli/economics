# Quote societarie e investimenti

Documento normativo corrente (revisione 3.2). Riferimenti storici: §8.7. I numeri sono conservati per continuità, non richiedono un documento monolitico. Vedi [indice](../INDEX.md).

### 8.7 Capitale di rischio: aste per nuove quote

D1 comprende finanziamento di imprese esistenti, senza mercato secondario e senza fondazione di nuove imprese.

1. L'impresa con progetto di investimento pubblica quote nuove massime, prezzo minimo, raccolta minima e uso previsto dei fondi. Quote frazionarie ammesse.
2. Il prezzo minimo si basa su patrimonio contabile e prospettive passate con una formula parametrica documentata; non è il prezzo obbligatorio della transazione.
3. La persona calcola un prezzo massimo usando dividendo sostenibile atteso e rendimento richiesto: ad esempio `P_max = expected_annual_dividend_per_share / required_return`, con `required_return > 0`. Dividendi attesi derivano da profitti passati smussati e payout previsto; nessuna conoscenza del futuro.
4. Per evitare simultaneità, le stime per quota usano le quote post-emissione annunciate massime. Nessun doppio conteggio dello stesso utile fra investitori.
5. Asta uniforme con regole marginali analoghe ai bond, nel rispetto dei budget. Se la raccolta minima non è raggiunta, annullare l'emissione e liberare integralmente i fondi vincolati.
6. Se l'asta riesce, accreditare i proventi, emettere quote e aggiornare tutte le percentuali proprietarie: i vecchi soci vengono diluiti. Le quote totali in circolazione devono coincidere con la somma delle detenzioni.
7. Gli investimenti reali usano cassa disponibile e finanziamenti effettivamente erogati. I nuovi macchinari diventano produttivi dallo step successivo.

La valutazione societaria è quindi un prezzo negoziato in un mercato primario, pur con aspettative molto semplici. Nessuna rivalutazione produce depositi. D1 riporta costo storico, ultimo prezzo di emissione e dividendi; non inventa una quotazione liquida in ogni periodo in assenza di scambi.

### Sostituzione ed espansione della capacità

La sostituzione programmata è pari al deprezzamento del capitale
installato. Con `expansion_demand_periods > 0`, l'espansione richiede
quel numero di periodi consecutivi con output almeno pari al 90%
della capacità di apertura, ordini sopra capacità e domanda finanziabile
inevasa. T16 usa tre mesi. La serie si azzera quando una condizione cade.
Con parametro zero si usa il piano storico sul solo periodo precedente.

La crescita desiderata colma la domanda osservata oltre la capacità
corrente, entro `investment_max_growth` del capitale per periodo.
La quantità aggiuntiva viene ridotta sulla base dei lavoratori attivi
senza contratto, dell'offerta residua più recente degli input e, per
l'estrazione, delle riserve naturali. Sono stime di fattibilità. L'accesso
effettivo a lavoro e input emerge dai mercati successivi.

Il ricavo unitario atteso usa il minore fra il prezzo offerto
dall'impresa e il prezzo transato del mercato nel periodo precedente.
Si deducono salari per unità, materie prime a prezzi di riferimento e
un accantonamento di manutenzione pari al deprezzamento dei macchinari
aggiuntivi stimato al prezzo d'acquisto. Si procede se il margine
incrementale di due anni del modello supera il costo dei macchinari
e di un ciclo di circolante aggiuntivo. È una verifica semplice a
prezzi e quantità costanti.

Alla fase investimenti, l'impresa usa la cassa sopra il buffer,
compresi i proventi di eventuali nuove quote. Se la sostituzione è
coperta e il progetto ha ancora un disavanzo, la banca può erogare un
prestito ammortizzabile, limitato dall'offerta acquistabile osservata
prima della sessione. Il debito sorge con l'erogazione. Se la consegna
effettiva richiede meno fondi, il motore tenta di restituire subito
l'eccedenza. Un regolamento di rientro fallito lascia il debito
esplicito e genera un evento. [Rate e vincoli](banks_and_credit.md)

Le consegne effettive sono attribuite prima alla sostituzione e poi
all'espansione. Restano tra il capitale in attesa fino all'apertura
successiva. Un ordine senza consegna lascia invariata la capacità
proveniente dagli acquisti.
