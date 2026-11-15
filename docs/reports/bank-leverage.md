# Offerte bancarie, leva e credito alle imprese

14 novembre 2026, follow-up T17. Motore 0.10.0, Windows e Python 3.11.9.

## Regole bancarie

Per default una banca attiva e sopra la soglia di leva può impegnare
le riserve disponibili nell'asta primaria. Il regolamento sostituisce
riserve con titoli contabilizzati al costo di acquisto. Il capitale
e l'esposizione totale restano uguali nell'istante dell'acquisto.
Gli scenari storici con limite esplicito e i salvataggi mantengono
la propria configurazione. Una nuova partita T16 usa il requisito
stretto del 3%. [Regola di asta](../model/public_debt_market.md)

L'esposizione del prestatore cresce se il prestito accredita un suo
depositante. Con un prestito tra banche il prestatore scambia riserve
con il credito. L'esposizione cresce presso la banca del depositante,
che riceve riserve e iscrive il deposito, quindi anche questa banca
deve avere spazio patrimoniale sufficiente. Le disponibilità della
banca prestatrice e i limiti sul debitore continuano ad applicarsi.
[Banche e credito](../model/banks_and_credit.md)

## Scadenza a 10.000 persone

Seed 42, 33 imprese e tre banche, stesso scenario fiscale di T17.

| Mese 12 | T17, tetto del 5% | Nuove regole |
|---|---:|---:|
| Incasso dell'asta | 143,76 mln UM | 275,88 mln UM |
| Nominale invenduto | 137,72 mln UM | 0 |
| Prezzo di aggiudicazione | 0,886525 UM | 0,919963 UM |
| Cassa del Tesoro dopo l'asta | 153,39 mln UM | 285,51 mln UM |
| Differenza rispetto al titolo in scadenza | 140,49 mln UM | 8,37 mln UM |

Le banche commerciali acquistano per 149,99 milioni di UM e la BC
per 125,89 milioni. Nel metodo corrente di prenotazione delle riserve,
le offerte bancarie impegnano la capacità disponibile prima delle offerte
dei propri correntisti. In questa asta le famiglie ricevono zero titoli.
Il rapporto capitale/esposizione delle tre banche al confine terminale
rimane fra 8,70% e 9,67%.

Il Tesoro offre 299.883.022 titoli, dimensionati al prezzo di riferimento
di 0,95 UM. Il prezzo di aggiudicazione più basso lascia cassa
insufficiente per il titolo di apertura da 293,88 milioni. Anche
con tutti i titoli offerti venduti, il run termina per default al mese 12.
La riconciliazione completa di saldi e registri è riuscita. Checksum
`436aed91242a8c105dbb0d9ac2b66ff040b203911bcb9a68bd22cbee4cb83d68`.
Al prezzo osservato servirebbero circa 309 milioni di unità per il
solo rimborso, condizionatamente alla domanda e al prezzo dopo un
aumento dell'offerta. Il dimensionamento dell'emissione e la gestione
della liquidità bancaria sono possibili oggetti di una prova successiva.
[Risultati T17](T17.md#scala-a-10000-persone)

## Diagnosi del credito alle imprese

Per la baseline storica T17 con seed 42, a 1.000 e 2.000 persone il CSV
mostra `business_credit` pari a zero in tutti i 60 mesi. Il registro
`credit_requests` dei due checkpoint finali contiene 264 e 933 richieste,
tutte con prefisso `primary:` (famiglie). Le approvazioni sono 18 e 63
rispettivamente. Le imprese hanno generato zero richieste nei due casi.

Nel motore 0.10.0 il modello confronta la cassa disponibile delle imprese prima del lavoro
con il monte salari pianificato. Richiede credito solo per l'eventuale
differenza. Nella baseline T16, a 1.000 persone, il deposito iniziale è
195.000 UM per impresa e il monte salari di apertura dell'impresa con
più addetti è 17.654 UM. Il bootstrap esige già questa copertura a
inizio partita. Le imprese finanziano gli input con liquidità già
disponibile. Il controllo di sostenibilità delle assunzioni considera
salari e input minimi; la richiesta di credito considera il solo
monte salari preventivo. L'acquisto di macchinari usa cassa disponibile
e gli eventuali proventi delle aste di quote. [Richieste di credito](../../src/economic_sim/finance.py) · [Piani delle imprese](../../src/economic_sim/agents/firms.py) · [Investimenti](../../src/economic_sim/markets/capital.py)

Con lo stesso seed e 1.000 persone, sonde di sei mesi con deposito iniziale
a 195.000, 100.000, 50.000 e 25.000 UM per impresa hanno dato zero richieste
aziendali e invarianti verificate. Anche il caso da 18.000 UM per 12 mesi
chiude con zero richieste e invarianti integre. Valori di 15.000 UM o
inferiori sono stati rifiutati in apertura per il primo monte salari.
In una sonda di meccanismo, al termine del mese 1 è stato vincolato
temporaneamente il deposito di un produttore alimentare lasciando
20.000 UM disponibili. Al mese 2 il motore ha richiesto ed erogato
8.196,123783 UM, presenti nello stock finale senza default aziendali.
La stessa prova con un pagamento che riduce la cassa a 1 UM porta
a un'erogazione e a un rimborso in liquidazione nello stesso mese:
lo stock finale torna a zero. Per diagnosticare la trasmissione del
credito vanno letti anche i flussi di erogazione e rimborso.

### Interventi da valutare

Dal motore 0.11.0 la richiesta di circolante considera anche gli input minimi.
[Report della modifica](input-credit.md)

1. Calibrare la cassa di apertura in mesi di salari e input per settore,
   e misurare i disavanzi nel tempo con uno scenario di incassi ritardati.
   I tagli uniformi provati fin qui mostrano che ridurre la dotazione,
   da solo, può lasciare la domanda di credito a zero.
2. Estendere il circolante al costo degli input minimi al netto delle
   scorte disponibili. Usare il piano di produzione e le attese di
   incasso per una linea a breve che si rimborsa con le vendite.
   Riconciliare l'erogazione con gli acquisti effettivi e verificare
   l'effetto su razionamento di lavoro e produzione.
3. Prevedere un prestito distinto per macchinari, con durata e piano
   di rimborso legati alla capacità aggiuntiva. È utile agli investimenti
   profittevoli con vendite attese sufficienti e cassa limitata. Va
   confrontato con l'emissione di quote, anche per rischio e insolvenze.

## Verifiche

- `.venv/Scripts/python.exe -m pytest -q --ignore=tests/test_runner_checkpoint.py --basetemp=runs/pytest-banking-complete` → 194 superati, exit 0, un avviso Starlette. Il file locale preesistente è conservato ed escluso come in T17.
- `.venv/Scripts/ruff.exe check src scripts tests --exclude tests/test_runner_checkpoint.py` → exit 0.
- `uv --cache-dir .uv-cache --offline lock --check` e
  `uv --cache-dir .uv-cache --offline build --out-dir dist/bank-leverage`
  → exit 0. Audit T09 superato su sdist e wheel 0.10.0.
- Caricamento del v3 reale `runs/t16-week-ui.json` di 0.9.0 e
  risalvataggio in v3 di 0.10.0: cadenza settimanale, periodo di apertura
  e configurazione conservati, checksum stabile dopo la rilettura del
  nuovo salvataggio.
- Sonde locali e tracce JSONL in `runs/bank-leverage/`. Da radice,
  `.venv/Scripts/python.exe -c "import runpy; runpy.run_path('runs/bank-leverage/sovereign_probe.py')"`
  riproduce la registrazione degli acquirenti al mese 12.
  `.venv/Scripts/python.exe runs/bank-leverage/corporate_probe.py 18000 --months 12`
  riproduce la prova di credito con dotazione ridotta.
