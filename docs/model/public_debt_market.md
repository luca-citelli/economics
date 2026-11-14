# Mercato primario del debito pubblico

Documento normativo corrente (revisione 3.2). Riferimenti storici: §8.6. I numeri sono conservati per continuità, non richiedono un documento monolitico. Vedi [indice](../INDEX.md).

### 8.6 Debito pubblico: asta primaria

D1 usa titoli **zero coupon a un anno del modello** (12 mesi o 52 settimane nei run storici), nominale unitario 1 UM. Nessuna cedola intermedia: il rendimento emerge dal prezzo di emissione e dal rimborso a nominale. Non esiste `government.bond_annual_rate` imposto dall'esterno.

Regola:

1. Il Governo stima fabbisogno di cassa, rimborsi imminenti e buffer. Con il prezzo dell'ultima asta, o un riferimento iniziale esplicito se manca, determina il nominale da offrire.
2. Ogni investitore invia quantità nominale e prezzo massimo, derivato dal rendimento minimo richiesto: `P_max = 1 / (1 + y_min) ** (T/P)`, con `T` periodi di durata e `P` periodi per anno.
3. I rendimenti richiesti dipendono da tassi BC, aspettative adattive sui tassi, rischio sovrano, concentrazione e preferenze. Le persone non acquistano oltre il budget assegnato.
4. Ordinare le offerte per prezzo decrescente. Escludere offerte inferiori al prezzo di riserva dell'emittente, derivato da un rendimento massimo accettato configurabile.
5. Asta a prezzo uniforme: prezzo dell'ultima offerta accettata; allocazione proporzionale fra offerte marginali allo stesso prezzo, con residui deterministici. In sottoscrizione parziale vale il peggior prezzo accettato; zero offerte valide significa zero emissione.
6. Regolare consegna titoli e pagamento al Tesoro. Rendimento di asta calcolato dal prezzo effettivo. Fabbisogno residuo e nominale invenduto sono visibili.

La BC, se abilitata, è un partecipante con un limite di spesa e un prezzo massimo espliciti. La sua partecipazione può influenzare il prezzo, ma non garantisce la copertura del deficit. Nel D1 si tratta di finanziamento monetario primario stilizzato, **non di una replica delle regole della BCE né del QE sul secondario**.

Nella baseline mensile e per default, una banca commerciale attiva sopra il
[requisito di leva](banks_and_credit.md) può offrire fino alle sue riserve
disponibili. Il regolamento scambia riserve con titoli al costo di acquisto,
con esposizione totale e patrimonio invariati. Il campo facoltativo
`bank_bond_budget_share` ha default 1 e consente di riprodurre limiti espliciti
dei profili storici. Il budget condiviso con le offerte dei depositanti
continua a evitare il doppio impiego delle riserve.

Titoli detenuti a costo ammortizzato nel ledger, con interessi maturati a ogni step fino al nominale; rendimento/valore indicativo separati. Rimborsi estinguono contemporaneamente attività e passività. Lo stock di debito mostra nominale e valore contabile distintamente. Nessuna liquidabilità automatica prima della scadenza senza mercato secondario.
