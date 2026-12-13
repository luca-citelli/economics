# Decisioni di progetto

Registro iniziale del 27 settembre 2026. «Baseline» indica una decisione incorporata nella specifica corrente, non un risultato empirico. Le nuove decisioni devono indicare motivazione, alternative, impatto, sezioni aggiornate e verifiche.

## Baseline

| ID | Decisione | Motivazione | Riferimento |
|---|---|---|---|
| D001 | Webapp locale, Python/FastAPI + React/TypeScript/Vite | Controlli interattivi e possibilità di hosting futuro senza riscrivere il motore | riferimento §3 |
| D002 | Un Governo, una BC, una valuta, economia chiusa | Perimetro iniziale richiesto; nessun settore estero implicito | §2 |
| D003 | Giocatore = BC; Governo autonomo | Separare strumenti monetari da fiscalità e shock sperimentali | §4, §9 |
| D004 | Tempo discreto, runner indipendente dal tempo economico | Riproducibilità fra step, batch e automatico. Calendario mensile in D059 | §5 |
| D005 | Mercati espliciti con razionamento e prezzi osservabili | I prezzi devono emergere dagli scambi | §8 |
| D006 | Moneta bancaria, riserve e Tesoro separati, ledger unico autorevole | Evitare doppio conteggio e trasferimenti senza contropartita | §6 |
| D007 | Popolazione adulta fissa nel D1 | Rinviare nuclei familiari, mortalità e successioni senza eliminarli dalla roadmap | §2.4, §7.4 |
| D008 | Bond zero coupon a un anno, asta uniforme, nessun secondario D1 | Prezzo/rendimento endogeni con contratti gestibili | §8.6 |
| D009 | Quote primarie di imprese esistenti e bene capitale fisico | Collegare raccolta finanziaria e aumento reale di capacità | §8.7, §7.3 |
| D010 | Acquisti BC primari stilizzati e facilities garantite | Prima implementazione esplicita; non presentarla come QE BCE | §9.2 |
| D011 | Conversione depositi in quote nella risoluzione D1, ricapitalizzazione pubblica D2 | Distinguere perdite, capitale e liquidità | §9.3 |
| D012 | Prezzi offerti, matching sequenziale randomizzato riproducibile | Mercati semplici ma completi senza order book universale | §8.3 |
| D013 | Conti Decimal, quantità float64; checkpoint JSON versionato | Precisione contabile e portabilità | §5.5, §6.1 |
| D014 | Nove milestone, lettura mirata, file comuni brevi | Ridurre contesto ripetuto mantenendo una fonte completa | docs/INDEX.md; docs/READING_GUIDE.md |
| D015 | Dati macro derivati, nessuna previsione economica garantita | Separare validità software e validazione del modello | §1, §11, §14 |

## Dettagli da definire nell'implementazione

Questi punti sono intenzionalmente assegnati a task; non sono segnaposto di documentazione dimenticati. Il proprietario non deve rispondere preventivamente a ogni parametro numerico. Lo sviluppatore adotta una scelta coerente, la documenta e la sottopone a verifica.

| ID | Dettaglio | Responsabile | Criterio |
|---|---|---|---|
| I001 | Versioni Python/Node e dipendenze precise | T01, T07 | Compatibilità Windows e lockfile riproducibile; nessuna versione inventata come installata |
| I002 | Ricette, unità dei prodotti, produttività, salari iniziali e deperimenti | T01; calibrazione T08 | Filiera avviabile, nessun ciclo senza input, valori con unità |
| I003 | Dotazioni e contropartite di apertura, proprietà iniziali | T01 | Bilanci riconciliati, quote non orfane; nessuna moneta gratuita durante gli step |
| I004 | Coefficienti comportamentali e limiti del credito | T01/T03; calibrazione T08 | Default documentati, regole interpretabili e test su estremi |
| I005 | Importi fiscali e cassa/nominale iniziali del Tesoro | T01/T04; calibrazione T08 | Scala coerente con popolazione, maturità e risorse |
| I006 | Trattamento completo di inventari e contabilità statistica del PIL | T02/T08 | Riconciliazione senza voce residua artificiale |
| I007 | Dettagli JSON di snapshot/comandi/checkpoint | T01 per contratto minimo, T06 per schema eseguibile | Tipizzazione, versioni, idempotenza, round trip |
| I008 | Limiti/haircut garanzie, grace period, liquidazioni e capitale target | T03/T05 | Risoluzione esplicita, niente recuperi impliciti |
| I009 | Macchina di riferimento e obiettivo prestazionale misurato | T08 | Report riproducibile; velocità richiesta diversa da effettiva |

## Come registrare una nuova decisione

Usare il prossimo ID D disponibile e indicare: data/task; problema; decisione; motivazione; effetti su API/contabilità/UI; sezioni e test interessati. Se cambia una regola già fissata nei moduli correnti, aggiornare il modulo normativo e le relative schede e registrare l'accordo sul cambiamento. Una nota in questo file non prevale da sola su una regola contraria.

Le decisioni implementative sono registrate sotto; benchmark e calibrazione macro T08 sono nel [report](docs/reports/T08.md).

## Integrazione documentale 3.2

- D016 — Fonte unica per argomento: i moduli in docs/model e docs/technical contengono le regole; SPEC è una panoramica e INDEX la mappa. Le schede task richiamano i moduli. Motivazione: lettura selettiva senza doppia manutenzione.
- D017 — Conservazione dei contenuti: le regole economiche 3.1 restano la baseline; v2 conservata solo come archivio storico. Il ciclo vecchio e i regimi monetari immediati della v2 non sostituiscono quelli aggiornati.
- D018 — Nessun gate decisionale nuovo per iniziare T01. I tre orientamenti di prodotto più rilevanti hanno default espliciti in docs/PRODUCT_DECISIONS.md; un cambio sostanziale richiede aggiornamento dei moduli e dei task interessati.

Le scelte residue I001–I009 sono dettagli tecnici/calibrazioni assegnati agli sviluppatori; non richiedono nove domande preventive al proprietario.

## Requisito aggiunto durante l'integrazione

- D019 — Richiesta esplicita del proprietario: predisporre il simulatore al calcolo vettoriale NumPy e all'efficienza. Adottato dal T01 layout per colonne e kernel separati; implementazione ibrida progressiva, non riscrittura futura obbligata. Specifica in docs/technical/performance_and_vectorization.md.
- D020 — Il ledger D1 rimane Decimal; NumPy tratta calcoli numerici e proiezioni non autorevoli. Un futuro ledger a interi scalati è una migrazione tecnica da misurare/validare separatamente, non una scelta imposta ora al proprietario.

I010 — T01 documenta layout/dtype/RNG e confine monetario; T02 implementa i primi kernel; T06 atomicità efficiente; T08 profila e misura la scala. Nessuna decisione bloccante del proprietario su dettagli NumPy.

## Decisioni implementative T01 — 27 settembre 2026

- **D021 — Toolchain Python.** Python 3.11.9, `uv` 0.7.5 verificati su Windows; NumPy 2.2.6, Pydantic 2.11.10, PyYAML 6.0.3, pytest 8.4.2 e Ruff 0.11.13 risolti in `uv.lock`, build Hatchling 1.27.0. Scelta conservativa di una sola minor Python al posto di compatibilità non provata. Nessuna dipendenza API/frontend. I001 risolto per Python; Node resta T07. Test, CLI, build e installazione wheel nel report.
- **D022 — Calibrazione e scala di apertura.** Catalogo completo con 11 prodotti, ricette esplicite, due cicli di input iniziali, capitale e giacimenti ereditati. Scala per impresa `N/N_ref × C_ref/C`, posti arrotondati per eccesso, cassa/capitale bancario/spesa pubblica pro capite. Alternativa respinta: stock campionati indipendentemente o capacità invariante al crescere della popolazione. Numeri, unità e motivazioni nei [contratti T01](docs/technical/t01_contracts.md); test base, input incompatibili e scale 100/123/2.000 persone. I002 definito, da calibrare in T08.
- **D023 — Controparti di apertura e proprietà.** Riserve di ogni banca = suoi depositi + capitale sottoscritto; BC detiene un bond ereditato alla pari che copre riserve e Tesoro. Patrimonio iniziale del Governo negativo ed esplicito; nessun conto di suspense. Imprese possiedono depositi, scorte e capitale al costo; ogni emittente ha un proprietario scelto da una permutazione delle persone. È una proprietà iniziale concentrata, sostituibile con distribuzione diffusa se richiesta da calibrazione. I003 risolto; I005 risolto per cassa/nominale di apertura e parametri fiscali, meccanismi T04. Verifiche per ogni entità/strumento/partecipazione, nessuna correzione monetaria implicita.
- **D024 — Autorità monetaria e stato numerico.** Ledger Decimal, contesto locale a 50 cifre e arrotondamento half-even al micro-UM; proiezioni float64 temporanee immutabili. ID stabili separati dalle righe; matrice fisica con 11 colonne, dataclass solo per contenitori/viste. Copie immutabili preferite alle viste condivise; nessuna promessa di accelerazione. Posting prepara delta/nuovi conti, senza copiare il journal; validatore diagnostico completo. I010 completato per T01. Test su aliasing, budget, riserve insufficienti e consegna atomica.
- **D025 — Contratti incrementali e determinismo.** Profilo `initialization_only` con tutte le fasi future false; nessuno step fittizio. Stream PCG64 nominati con numeri stabili, canonical JSON/SHA-256 e versioni schema/layout 1. Metadati di run e runtime esclusi dal checksum. Round trip degli schemi e degli stati RNG, esportazione diagnostica, niente import checkpoint anticipato. I007 risolto per contratti minimi; runner, idempotenza e ripresa restano T06.

Stato residuo: **I004 parziale**, propensioni/buffer e parametri bancari di base espliciti; regole e limiti decisionali T02/T03, calibrazione T08. **I006 resta T02/T08**: T01 registra costi delle dotazioni e primitive di vendita, senza produzione/PIL. I008/I009 non anticipati. Nessuna modifica al perimetro D1 o alle regole normative. Evidenze complete: [report T01](docs/reports/T01.md).

## Decisioni implementative T02 — 27 settembre 2026

- **D026 — Profilo reale incrementale esplicito.** `real_economy` attiva soltanto le fasi implementate; tasse, spesa e interessi zero, facilities disabilitate. Il bond ereditato T01 rimane congelato come contropartita delle riserve, senza servizio/emissione neppure alla settimana 52. Alternativa respinta: cancellare il debito d'apertura e sbilanciare il patrimonio, oppure simulare un Tesoro implicitamente finanziato. Fasi future e sottofasi non realizzate sono tracciate nei no-op. Schema, CLI e test di profilo documentati nei [contratti T02](docs/technical/t02_contracts.md).
- **D027 — Budget e consumo da patrimonio.** Separati risparmio sul reddito, buffer legato ai primari e prelievo esplicito dal patrimonio. Budget primari e secondari proporzionali ai rispettivi costi; scorte mancanti non liberano budget per lusso nella stessa settimana. Lusso con intenzione logaritmica crescente e concava, senza tetto fisico ma con budget finito. Alternativa respinta: usare tutti i depositi come reddito o introdurre quantità infinite. Nessun cambiamento alle estrazioni T01. Kernel batch e priorità verificati; formule/default nel contratto.
- **D028 — Piani e matching osservabili.** Ricette, unità e deperimenti T01 confermati senza ricalibrazione. Dopo il bootstrap, piani da vendite più domanda finanziabile non evasa, distribuita una sola volta fra venditori. Prezzi con segnali/costi laggati; costi smussati, variazioni limitate. Matching per prodotto, score adimensionale, permutation RNG e fornitori alternativi; salario emergente con contratti revisionati ogni 13 settimane e paga anticipata. Turni non finanziabili sospesi prima della prestazione, senza lavoro gratuito. Scelte semplici in alternativa a previsioni perfette o mobilità avanzata; test lavoro, scarsità, prezzi e riserve.
- **D029 — Inventari e capitale al costo.** Salari pagati in lavorazione, input al costo medio; produzione carica output, salari senza output spesati. Deperimento e ammortamento espliciti. Acquisti di macchinari direttamente in `pending_capital` al prezzo pagato, anche quando il compratore produce capitale; installazione soltanto all'apertura successiva. Evita la commistione con scorte di vendita e non anticipa emissioni T05. Test contabili di costo medio, mancanza dei fattori, estrazione e t+1.
- **D030 — Statistiche operative e bridge esplicito.** CPI con paniere configurato fisso, ultimo prezzo valido, quota imputata ed età; prezzo transato null senza scambi. PIL operativo con output invenduto al costo e margini realizzati, riconciliato indipendentemente con C+I+variazione scorte escludendo perdite. Eventuali differenze impediscono il commit, senza correzioni residuali. PIL reale a prezzi base separato. Alternativa respinta: sommare vendite intermedie o trattare un prezzo imputato come osservato. Dizionario T02-v1 nei contratti; revisione statistica e calibrazione rimangono T08.
- **D031 — Atomicità sincrona e versioni.** Motore 0.2.0, layout 2. Copia dello stato corrente e offset delle code append-only per l'undo; nessuna copia del journal storico. Errore ripristina anche RNG e stato numerico, impedisce altri step e conserva la diagnosi. Validazione corrente a ogni commit e completa alla chiusura CLI. Contratti snapshot estesi per metriche negative/null e mercati reali; replay 0.1.0 non promesso. Test di eccezione a metà fase e al commit, isolamento delle letture, determinismo e round trip. Runner, concorrenza e checkpoint restano T06.

Stato residuo: **I004 risolto per le decisioni T02**, credito T03 e calibrazione T08 ancora aperti. **I006 implementato/verificato per inventari e PIL operativo T02**, revisione statistica T08 aperta. **I010 verificato per i kernel T02**, profiling/scala T08 aperti. Il run 1.000 persone/52 settimane termina senza errori software ma con collasso dell'attività: non è stato mascherato né usato per dichiarare D1 robusto. Evidenze e diagnosi nel [report T02](docs/reports/T02.md).

## Decisioni implementative T03 — 28 settembre 2026

- **D032 — Prezzo e razionamento del credito.** Score annuale logistico batch, poi limiti esatti sequenziali su capitale, concentrazione, debt/income, copertura e liquidità. Una richiesta ha ID idempotente e una sola erogazione, anche parziale. I coefficienti/default sono nei contratti T03 e restano da calibrare in T08.
- **D033 — Facilities e policy.** Policy attiva distinta dalla coda futura; corridoio validato a ogni modifica. Facility settimanali con haircut 5% sui bond e 35% sui prestiti performing, cap 50% degli asset e hold autorevole sul collateral. Il settlement T03 tenta il rifinanziamento prima del rifiuto; T02 resta invariato.
- **D036 — Credito primario familiare e scelta del prestatore.** La richiesta familiare copre il costo dei tre bisogni primari meno deposito disponibile e reddito netto settimanale atteso; usa l'ID `primary:{week}:{person_id}` e non finanzia gli altri consumi. Si confrontano fino a K banche attive nell'ordine deterministico banca del cliente/ID. I prezzi T03 sono comuni a tutte le banche, quindi a parità di tasso prevalgono importo sostenibile, banca del cliente e ID minore. Un prestito cross-bank accredita il deposito presso la banca originaria e regola riserve per erogazione, interessi e rimborsi; l'importo iniziale è limitato alle riserve disponibili e i pagamenti futuri tentano il rifinanziamento ammesso. Limiti e prove in [contratti T03](docs/technical/t03_contracts.md).

## Decisioni implementative T04 — 28 settembre 2026

- **D034 — Asta, unità e budget condivisi.** Offerta/assegnazione di bond in unità nominali intere da 1 UM, prezzo Decimal al micro-UM; pareggi pro rata con resti frazionari e ID stabile. I budget delle offerte sono limitati al prezzo massimo e condividono le riserve della banca fra clienti e banca stessa. Il rendimento richiesto privatamente incorpora aspettativa adattiva dei tassi BC, rischio sovrano, concentrazione e preferenze, con coefficienti dichiarati nei [contratti T04](docs/technical/t04_contracts.md). La BC usa un budget/prezzo configurato oppure un ordine una tantum nella settimana designata, senza copertura automatica dell'invenduto. Alternativa respinta: allocare quantità su budget nominali distinti ignorando il settlement. Contratti, metriche e test in [T04](docs/technical/t04_contracts.md).
- **D035 — Fiscalità temporale e cassa pubblica.** Trattenuta salariale al pagamento; utile positivo incrementale di imprese/banche misurato rispetto all'apertura, rilevato alla chiusura e pagato in `t+1`, con credito/debito tributario e arretrati espliciti. Acquisti pubblici nella permutazione comune per prodotto, dal solo conto Tesoro disponibile dopo i rimborsi. Alternativa respinta: anticipare imposta su utili futuri o attribuire priorità fissa al Governo. Default sovrano è `TERMINATED`, distinto da rollback `ERROR`. Verifiche e limiti nel [report T04](docs/reports/T04.md).

## Decisioni implementative T05 — 28 settembre 2026

- **D037 — Quote primarie al costo storico.** Profilo `complete_economy` e parametri espliciti in [contratti T05](docs/technical/t05_contracts.md). Massimo offerto 10% delle quote in circolazione, prezzo minimo da patrimonio e profitto atteso da settimane già chiuse; quote frazionarie a sei decimali. Asta uniforme con pareggi pro rata, budget depositi vincolati e riserve cross-bank preallocate. Se manca raccolta minima, nessun posting e vincoli liberati. Alternativa respinta: prezzo di quota aggiornato senza transazione o cassa creata da rivalutazione. Impatto: `ShareIssue.last_issue_price`, registri e ledger aggiornati insieme; test su annullamento, pareggio, diluizione e riserve.
- **D038 — Liquidazione con domanda fisica e riparto.** Default dopo quattro settimane consecutive di interessi/imposte non pagati; arretrati sanati entro chiusura non incrementano il contatore. Sessioni di vendita scontate di input, capitale in inventario e capitale installato solo verso imprese con fabbisogno del piano; consegna come scorta o capitale pendente da `t+1`. Alla quarta settimana gli invenduti sono svalutati, imposte prima dei prestiti, poi eventuale garanzia entro valore/realizzi e chirografari pro rata, soci ultimi. Quote di altri emittenti possono essere trasferite in natura con riduzione esplicita del debito, poi ai soci; il credito T03 ordinario non include garanzie del cliente, quindi usa il riparto chirografario. Alternativa respinta: recupero monetario da un compratore inesistente. Impatto: contabilità delle perdite, PIL escluso per impianto usato, eventi e metriche; test su assenza di compratore, vendita reale, quote in natura e più creditori.
- **D039 — Conversione e distribuzione dopo perdite.** Banca con patrimonio negativo converte `H = E_target − E` di depositi disponibili, azzera i soci preesistenti e assegna nuove quote del valore totale E_target; perdita dei depositanti `H − E_target`, riserve invariate nella conversione. Quote proprie ricevute in natura sono dedotte dal patrimonio prudenziale e svalutate prima di H. Target ordinario 10% delle attività, con minimo positivo; liquidità verificata separatamente con facility garantita, terminazione controllata se insufficiente. Ogni banca una risoluzione per fase, ma può ripetere in una settimana futura se nuove perdite lo richiedono. Dividend payout 20% limitato a profitto netto distribuibile, cassa e capitale; guadagni da risoluzione/remissione non sono utili distribuibili né imponibili nel profilo T05. Alternativa respinta: ricapitalizzazione gratuita BC/Governo. Impatto: ledger, proprietà, stato crisi, checksum e CSV; test numerico `−20/10/30`, depositi insufficienti, quote proprie, prestiti sopravvissuti, dividendi e rollback.

I parametri sono default di modello in UM, quote e settimane, non dati empirici. I008 è definito per T05; calibrazione e prove multi-seed rimangono T08. Nessuna modifica alle regole normative o al perimetro D1.

## Decisioni implementative T06 — 29 settembre 2026

- **D040 — Proprietario unico e pubblicazione.** Un `RunService` possiede un `Runner` con un thread worker; `Simulation.step()` rimane sincrono e indipendente dall'orologio/API. Le richieste leggono copie dello stato pubblicato al commit, anche durante uno step. `serve` vincola Uvicorn a `127.0.0.1` e un worker. Alternativa respinta: eseguire `+N` nella richiesta HTTP o condividere direttamente array/ledger con i reader. Impatto: comandi, snapshot, agenti e storico in `runner.py`/`api.py`; prove di concorrenza, reattività, pausa e WebSocket in `test_runner_api.py`.
- **D041 — Checkpoint economico e ordine.** JSON v1 con checksum del file e dello stato economico, versioni schema/motore/layout, sostituzione atomica. L'ordine originale della configurazione e delle mappe che guidano l'iterazione viene salvato separatamente, perché il JSON canonico ordina le chiavi e altrimenti cambia l'ordine delle scritture pur lasciando uguali i saldi. Log ID/comandi e configurazione runtime restano fuori dal checksum economico. Alternativa respinta: pickle o copia dell'intero motore con lock/thread. Impatto: `checkpoint.py`, stato economico esteso a rifiuti di credito e risultati dell'ultimo mercato; prova 100 contro 40+60 e tamper test.
- **D042 — Offerte BC una tantum distinte.** Più ordini nella stessa settimana mantengono budget e limiti di prezzo propri nell'asta; un `bid_id` sintetico interno evita la collisione dell'ID della BC e le quantità sono riaggregate per holder prima dell'unico settlement. Alternativa respinta: sovrascrivere l'ordine precedente o sommare budget a un limite di prezzo arbitrario. Impatto: `treasury.py`, checkpoint e test su due offerte differenti.
- **D043 — Politiche, sequenze e throttling.** Gli ID duplicati restituiscono l'esito accettato originale; patch per settimana e sequenza server, validando tutti gli stati futuri coinvolti. Se uno step è in corso, `t+2` è il primo confine libero. WebSocket può saltare frame fino al limite UI configurato, mentre HTTP e CSV conservano ogni settimana. Alternativa respinta: bloccare le richieste durante lo step o accodare settimane arretrate quando la macchina è lenta. Impatto: `runner.py`, API v1, prove di determinismo manuale/batch/velocità e recupero tramite snapshot.

I007 è completo per T06: schemi eseguibili di comandi, snapshot e checkpoint nei [contratti T06](docs/technical/t06_contracts.md). I009 e la misura prestazionale alla scala D1 restano T08. Nessuna modifica al perimetro economico normativo.

## Decisioni implementative T07 — 30 settembre 2026

- **D044 — Toolchain e asset locali.** Node 24.14.0 e npm 11.9.0 verificati su Windows; React 18.3.1, TypeScript 5.8.3, Vite 5.4.21 e Recharts 2.15.4 fissati in `frontend/package-lock.json`. La build va in `src/economic_sim/web/`, viene servita da FastAPI e inclusa nella wheel 0.7.0; nessun font o servizio esterno è richiesto in esecuzione. `websockets` 14.2 aggiunto al runtime Python dopo la prova Uvicorn reale. La verifica di installazione pulita resta T09. I001 completato per la toolchain frontend verificata su Windows.
- **D045 — Politica delle facilities programmabile.** La patch monetaria include accesso d'emergenza, cap per banca e haircut su bond/prestiti, applicati al medesimo confine futuro dei tassi. `Finance.policy` è lo stato economico autorevole; lo snapshot distingue stato attivo e comandi pendenti. I parametri vengono validati nel corridoio e nell'intervallo 0–1; `refinance()` usa i valori attivi. Alternative respinte: modificare direttamente la configurazione immutabile durante uno step o lasciare controlli UI senza effetto. Impatto: contratto `PolicyPatch`, checkpoint economico, runner e test HTTP/facility.
- **D046 — Recupero UI da dati pubblicati.** La UI conserva solo `run_id` locale; dopo aggiornamenti WebSocket o riconnessione legge snapshot e storico HTTP senza interpolare settimane. Il runner pubblica inoltre inventari per prodotto, parametri pendenti, ultimi 100 comandi e storia degli eventi. Le transazioni agente sono paginate dalla più recente. Se il processo backend viene riavviato e il run in memoria non esiste, la UI riporta alla schermata iniziale e propone caricamento del checkpoint. Scelta coerente con una sola simulazione attiva, senza duplicare lo stato economico nel browser. Prove browser a due schede e confronto CSV nel [report T07](docs/reports/T07.md).

## Decisioni implementative T08 — 1 ottobre 2026

- **D047 — Metriche v2 derivate dalle controparti.** Il reddito disponibile delle persone somma posting settimanali di salario, interesse su depositi e dividendi meno imposta personale; il risparmio di flusso sottrae il consumo, mentre depositi/patrimonio rimangono stock. Base monetaria D1 = riserve bancarie, senza conto Tesoro; debito/PIL solo su 52 PIL conclusi positivi. Gini soltanto con redditi non negativi e totale positivo. Aggiunti HHI per ricavi di prodotto, qualità media venduta, redditi lordi/netti, quota patrimonio del 10% più ricco, credito per flusso/tasso/motivo di rifiuto, crisi e distribuzione. CPI nominale a paniere fisso usa ultimo prezzo imputato senza correzione edonica; il bridge PIL non riceve un residuo artificiale. Alternativa scartata: usare variazione dei depositi come reddito o interpretare `None` come zero. Effetti su CSV, snapshot e dizionario v2; test T08 e audit CSV nel [report](docs/reports/T08.md). La versione del motore resta 0.7.0 perché lo schema checkpoint non cambia; gli indicatori pubblicati aumentano.
- **D048 — Profili calibrati e confronto appaiato.** Parametri ordinari di apertura, produttività, bisogni, prezzi, salari, scorte, spesa e liquidità sono variati con YAML separati dal profilo T05; nessuna correzione diretta delle metriche target. Il profilo selezionato `t08-calibrated.yaml` fissa salario minimo operativo 80 UM, obiettivo scorte finali 2 settimane e input 3: il run 1.000/260 resta attivo, a differenza dei candidati con buffer inferiori. La scala T01 `N/1000 × 3/C` resta la regola delle imprese, e il runner sperimentale ridimensiona anche il budget nominale BC pro capite quando cambia N. Scenari principali su cinque seed appaiati nel profilo sperimentale da 100 persone; credito/tassi richiedono un profilo meno liquido per generare prestiti, e la crisi/investimento riusano i profili T05. Alternative scartate: chiamare efficace una stretta creditizia nel profilo in cui non viene chiesto credito, o equiparare il profilo da 100 persone al gate 1.000/260. Nessuna modifica a API o controparti; limiti macro e YAML nel report T08.
- **D049 — Indice dei vincoli e serializzazione del journal.** Il profiling individua costo di lookup dei fondi vincolati, `balance_sheets`, serializzazione profonda e conversione monetaria. Il ledger mantiene il totale vincolato per conto, aggiornato al commit e ricostruito da checkpoint/rollback; record di journal usano `slots`, e la serializzazione canonica visita campi dataclass senza `deepcopy` di `asdict`. Le scritture Decimal, l'ordine RNG/matching e i checksum deterministici restano quelli autorevoli. Alternative scartate: convertire il ledger a float, usare `np.vectorize` o vettorializzare il matching sequenziale. Effetti su ledger, checkpoint, stato economico e memoria; verifiche contabili, rollback e suite nel report T08. Non si attribuisce uno speedup alla sola modifica di serializzazione: sotto carico concorrente lo snapshot finale resta intorno a 3 s alla settimana 3. Il target indicativo di 1 settimana/s non è ancora raggiunto a 1.000 persone.

## Decisioni implementative T09 — 2 novembre 2026

- **D050 — Directory dati esplicita e avvio locale installato.** `serve --project-dir PATH` (default directory corrente) passa la radice a `create_app`; ogni app possiede un servizio e risolve soltanto YAML in `configs/` e JSON in `runs/`. Gli asset rimangono nel package installato. Gli script trovano la radice dalla propria posizione, usano direttamente `.venv`, diagnosticano prerequisiti e avviano in primo piano su loopback con un worker. Alternativa scartata: risalire da `__file__` dentro `site-packages` o usare `uv run` all’avvio con possibili operazioni di installazione. Contratti HTTP invariati; test su radice con spazi, directory corrente diversa e confinamento dei file.
- **D051 — Consegna sorgente con UI compilata e lock.** Lo sdist include esplicitamente codice, asset, scenari, script, test del progetto, documentazione e lockfile; esclude dipendenze locali, cache, run e il test utente non tracciato già escluso in T08. La wheel contiene codice/asset e viene usata con la directory dati della consegna. Installazione d’uso non editable; nessuna compilazione Node durante l’uso. Baseline predefinita UI/API aggiornata a T08, T05 resta diagnostico. Motore/package 0.7.0, checkpoint v1 e layout 2 sono conservati perché economia e formato non cambiano; la consegna è identificata dal checkpoint Git. Alternativa scartata: distribuire `node_modules`, incorporare percorsi personali o cambiare versione motore invalidando checkpoint senza necessità. Evidenze e limiti nel [report T09](docs/reports/T09.md).

## Decisioni T10 — 13 novembre 2026

- **D052 — Misure isolate e semantica invariata.** Il piano T10–T17 è salvato su incarico dell'utente, che richiede attenzione a prestazioni/calibrazione e scala 10.000/100.000. T10 usa osservatori temporanei in processi di sonda, senza modifiche al core o ai parametri. I wrapper chiamano le funzioni reali e non effettuano estrazioni RNG; l'equivalenza viene verificata su stato completo e journal. Tempi inclusivi, overhead degli osservatori, cProfile separato e campioni HTTP sono espliciti. Alternativa scartata: introdurre timer/stato diagnostico nel checksum economico o chiamare un tempo di step il tempo dell'interfaccia. Contratto in [t10_diagnostics](docs/technical/t10_diagnostics.md).
- **D053 — Scala di confronto e budget delle sonde.** Il riferimento replica la UI: override popolazione/seed, tre imprese per prodotto e budget nominale BC invariato. T08 applicava anche scala pro capite al budget BC negli studi: le serie non sono intercambiabili. Ogni sonda conserva la configurazione effettiva, ha supervisione tempo/RAM e output progressivo; i limiti risorse non sono fallimenti economici. 100.000 è un obiettivo esplorativo, non un preset verificato. Uniformare la scala economica compete a T16, dopo il confronto prestazionale sulla baseline congelata.
- **D054 — Chiusura diagnostica con evidenze sufficienti.** Su richiesta dell'utente del 13 novembre di contenere i crediti, non si aggiungono altri benchmark né la visita browser prevista: il report distingue HTTP reale da UI non verificata in T10. Si riutilizzano le misure concluse per T11. Il supervisore Windows è corretto per osservare l'interprete effettivo; i vecchi picchi del launcher sono esclusi, conservando quelli misurati dal worker. Correzione verificata nei test già conclusi, senza ripetere la matrice prestazionale.

## Decisioni T11 — 14 novembre 2026

- **D055 — Impronte per registro al commit.** Il costo del checksum v1 cresceva con tutta la cronologia. Il checksum v2 associa lo stato corrente ai conteggi e alle catene SHA-256 dei registri ordinati. Ogni avanzamento rilegge la sola coda e l'undo conserva le impronte precedenti. L'ordine delle mappe operative e delle ricette rientra nel checksum dello stato. Un hash semplice sull'intera rappresentazione era il riferimento v1 e richiedeva la rilettura dei record. La proiezione diagnostica completa resta disponibile per confrontare i dati economici. [Contratto e verifiche](docs/technical/t11_checkpoint.md)
- **D056 — File autonomo e migrazione con nuova destinazione.** Il motore/package 0.8.0 scrive il checkpoint v2 e pubblica la versione del checksum nello snapshot HTTP v1. Il JSON include i registri completi e un manifesto indipendente dalla futura suddivisione in blocchi, conservando la portabilità con un solo file. La conversione esplicita da v1 del motore 0.7.0 verifica entrambi i checksum originali, ripristina i dati e pubblica un file nuovo in modo atomico. Una migrazione automatica durante il caricamento nasconderebbe il cambio di formato e le regole di compatibilità. Replay, corruzione e concorrenza sulla destinazione coperti dalle prove T11. [Report](docs/reports/T11.md)

## Decisioni T12 — 14 novembre 2026

- **D057 — Confine di pubblicazione.** Il runner prepara snapshot, sorgenti del dettaglio e nuove righe di storico prima di acquisire il lock di pubblicazione. Un errore di preparazione resta nel perimetro dell'undo del core. I lettori ricevono il confine precedente fino alla sostituzione e serializzano le proprie risposte fuori dal lock. I comandi sono valutati sul confine pubblicato e i comandi da applicare sono acquisiti dal worker all'avvio dello step. Il tempo di preparazione contribuisce alla velocità effettiva. [Contratto](docs/technical/t12_publication.md)
- **D058 — Dettaglio e recupero per intervallo.** Lo snapshot porta conteggi mercato. La UI carica il dettaglio selezionato e le pagine degli agenti su richiesta. I registri metriche/eventi espongono intervalli inclusivi e la scheda accoda i soli periodi mancanti. Il WebSocket riceve la disconnessione anche durante l'invio degli aggiornamenti. Il CSV resta completo. [Contratto](docs/technical/t12_publication.md#http-e-browser)
- **D059 — Cadenza mensile e compatibilità.** Le nuove partite API e CLI eseguono 12 cicli completi l'anno. Il loader converte la base settimanale degli scenari in flussi e durate mensili e adegua il circolante iniziale delle imprese alla paga anticipata. Le decisioni di prezzi, salari e aste hanno frequenza mensile. I salvataggi settimanali mantengono la cadenza originaria e i nomi storici dell'API v1 identificano l'indice del periodo. Il motore passa a 0.9.0 e legge i checkpoint v2 del motore 0.8.0. Le prove macro T08 restano del modello settimanale. [Conversioni](docs/technical/t12_publication.md#calendario-e-conversione-degli-scenari)

## Decisioni T13 — 14 novembre 2026

- **D060 — Totali per entità e categoria.** Il commit del ledger aggiorna i totali Decimal dai delta dei saldi convalidati e invalida le righe di bilancio coinvolte. Un indice per entità e causale indirizza le letture selettive di scorte, vendite, costi e delle esclusioni dagli utili imponibili. La pubblicazione cattura copie dei bilanci e saldi di fine periodo. Rollback e import ricostruiscono gli indici dai conti ripristinati. Il checkpoint v2 e il checksum restano compatibili con il motore 0.9.0. La validazione completa riduce i saldi per conto e riconcilia il journal indipendentemente dagli aggregati. [Report T13](docs/reports/T13.md)

## Decisioni T14 — 14 novembre 2026

- **D061 — Precalcolo per sessione dei beni.** Il limite d'ordine per prodotto e le componenti invarianti del punteggio si calcolano una volta. La qualità individuale conserva l'ordine delle operazioni, gli spareggi usano gli ID e l'ammissibilità confronta prezzi Decimal. Il registro dei vincoli della sessione è indicizzato per compratore. Il settlement privato e il Tesoro restituiscono l'importo contabilizzato per compilare il trade.
- **D062 — Candidature batch e conversioni al micro-UM.** Il lavoro visita le imprese con posti liberi in ordine di salario Decimal e ID. In ciascun turno tutti i candidati ammissibili scelgono la stessa impresa, quindi una maschera NumPy seleziona in ordine di riga le persone da passare alla stessa permutazione. I salari di riserva uguali si convertono una volta. `money()` può riutilizzare Decimal già al micro-UM con modulo inferiore a `1e24`. Gli altri importi passano dalla validazione e quantizzazione a 50 cifre, half-even. Motore 0.9.0 e checkpoint v2 con gli stessi contratti economici e HTTP.

## Decisioni T15 — 14 novembre 2026

- **D063 — Archivio locale temporaneo.** SQLite integrato in Python conserva i blocchi e gli indici su disco. Il worker inserisce tutti i record del periodo in un'unica transazione dopo la preparazione della vista. Gli offset pubblicati delimitano i prefissi dei lettori concorrenti. Cache condivisa fino a 32 blocchi e 4 MiB di JSON, con gestione separata del singolo record indivisibile. [Contratto T15](docs/technical/t15_archive.md)
- **D064 — Checkpoint v3 in un file.** Un'intestazione, righe di blocchi ordinate e un checksum finale permettono di scrivere e leggere un singolo file in modo progressivo. Il checksum economico v2 identifica gli stessi dati del motore 0.9.0. I v2 storici restano importabili e la conversione esplicita v1 continua a produrre v2. L'export HTTP invia il CSV a segmenti dallo stesso confine. [Contratto T15](docs/technical/t15_archive.md)

## Decisioni T16 — 14 novembre 2026

- **D065 — Baseline mensile T16.** Catalogo e scenario separati dai profili storici. Lavoro per unità, capacità, fabbisogni intermedi e finali, prezzi iniziali, parametri di risposta e dotazioni sono calibrati congiuntamente. La fascia 5–15% guida la selezione sul primo anno. Le traiettorie più lunghe, comprese le deviazioni, sono evidenza economica. [Report T16](docs/reports/T16.md)
- **D066 — Scala condivisa e lingua dei periodi.** CLI e API usano gli stessi override nel loader e le stesse funzioni di apertura. Il budget BC resta nominale. La UI usa la cadenza dello snapshot anche nelle colonne temporali e nella descrizione delle scritture. I nomi dei campi dell'API v1 e i dati dei checkpoint conservano la forma storica. [Contratti](docs/technical/api_contracts.md)

## Decisioni T17 — 14 novembre 2026

- **D067 — Misura del ciclo pubblicato.** La sonda usa l'apertura e i comandi HTTP normali, con seed 42. Usa l'intervallo misurato dal runner per il ciclo completo e misura a parte le conferme dei comandi e le letture snapshot con polling ogni 150 ms. Salva in modo incrementale e riconcilia l'intero stato a fine run. Le prove usano processi distinti con limiti espliciti, con contesa fra sonde indicata nel report. [Report T17](docs/reports/T17.md)
- **D068 — Gate a 100.000 persone.** Limiti di 180 s e 4 GiB per l'apertura supervisionata. La proiezione del primo mese dalla misura a 10.000 supera il limite di memoria scelto. La sonda verifica API e invarianti iniziali, con zero mesi avanzati. [Report T17](docs/reports/T17.md)

- **D069 — Offerte bancarie e leva.** Nel motore 0.10.0 il default delle offerte
  bancarie è il saldo di riserva disponibile. La baseline T16 usa leva
  stretta del 3%. Gli acquisti di titoli sostituiscono attività a pari costo.
  Nei prestiti si verifica l'esposizione nel bilancio che cresce a seguito
  del settlement. Si conservano gli override espliciti degli scenari
  storici e i parametri dei salvataggi. [Report](docs/reports/bank-leverage.md)

## Credito per gli input — 15 novembre 2026

- **D070 — Circolante per salari e materie prime.** La richiesta unica per impresa
  copre il disavanzo stimato a listino per salari e input di un ciclo,
  con detrazione delle scorte libere. L'energia per l'estrazione si finanzia
  per il ciclo successivo al netto della scorta residua prevista. L'erogazione
  resta soggetta ai limiti di credito esistenti. Motore 0.11.0, con lettura
  dei salvataggi precedenti secondo il contratto v3.
  [Regola](docs/model/banks_and_credit.md) · [Report](docs/reports/input-credit.md)

## Espansione delle imprese — 15 novembre 2026

- **D071 — Progetto di espansione.** T16 richiede tre mesi di domanda
  ed utilizzo almeno al 90%. Risorse residue e lavoratori disponibili
  limitano la quantità. Il margine incrementale a due anni deve
  coprire macchinari e un ciclo di circolante. Il default zero negli
  altri profili conserva la strategia storica. [Regola](docs/model/investments.md)
- **D072 — Finanziamento a rate e consegna.** Prestito di due anni a
  tasso fisso per il disavanzo oltre cassa e proventi di eventuali
  nuove quote, con verifica della copertura della prima rata. Rientro
  dell'importo inutilizzato tentato dopo il mercato. Un saldo non
  restituito resta a debito e viene segnalato. I macchinari consegnati
  entrano in capacità al periodo successivo. Checkpoint 0.12.0 con
  persistenza del contatore e del piano rateale. [Report](docs/reports/capacity-expansion.md)

- **D073 — Piano degli investimenti per colonne.** Le quantità installate
  si leggono dal registro fisico con un indice derivato dagli ID delle imprese.
  NumPy calcola il piano per tutte le righe e raggruppa per prodotto i soli
  candidati. I costi sommano gli input nell'ordine della ricetta e la soglia di
  redditività usa gli stessi micro-UM di prima. Il regolamento segue l'ordine
  preesistente. Versione e formato dei salvataggi restano compatibili.
  [Misure](docs/reports/capacity-expansion.md#piano-degli-investimenti-per-colonne)

## Conversione dei registri a blocchi — 15 novembre 2026

- **D074 — Un'unica conversione per record.** La transazione SQLite inserisce i
  blocchi e i relativi indici e calcola le impronte sugli stessi dati convertiti.
  La codifica per l'impronta resta canonica. L'archivio conserva l'ordine dei campi.
  Il runner prepara la vista con le nuove impronte prima della conferma SQLite
  e la pubblica dopo. Se la preparazione fallisce, l'undo ripristina anche le
  impronte precedenti. Le code dei registri sono liberate alla conferma.
  I formati economico e checkpoint conservano le proprie versioni.
  [Contratto](docs/technical/t15_archive.md) · [Misure](docs/reports/archive-commit.md)

## Diagnosi del ciclo mensile — 12 dicembre 2026

- **D075 — Confronto su copie isolate.** Per stimare il margine di
  ottimizzazione si misura il runner senza strumenti, invertendo l'ordine
  delle versioni nella seconda coppia. Una sonda separata osserva le fasi
  e conta le chiamate sul mese seguente. La patch allegata al
  [report](docs/reports/cycle-costs.md) consente di ripetere l'esperimento
  su una copia di `9669905`. Il motore in uso e i contratti restano invariati.

## Fattibilità di CUDA — 12 dicembre 2026

- **D076 — Misura isolata su GPU.** La [sonda](docs/reports/cuda-feasibility.md)
  usa il driver CUDA solo nel processo diagnostico. Confronta gli array
  con NumPy prima di restituire i risultati GPU al simulatore e verifica
  i checksum mensili. Misura separatamente i calcoli con e senza copie.
  La quota osservata per le due funzioni è inferiore allo 0,01% del ciclo
  a 2.000 persone. Il D1 conserva il percorso CPU e il ledger Decimal.

## Controllo dei duplicati — 13 dicembre 2026

- **D077 — Prefisso assente nello storico.** Per registro si conserva
  l'ultimo prefisso di ID risultato assente sull'indice SQLite, valido
  finché non aumenta il conteggio confermato. Il controllo si applica
  anche a interessi e altre causali con il periodo dopo il nome.
  La ricerca resta puntuale per i prefissi presenti e gli ID liberi.
  I controlli in memoria degli ID pendenti restano attivi. Nessun nuovo
  indice o dato persistente nel checkpoint. [Verifiche](docs/reports/sqlite-ids.md)

## Serializzazione dei registri — 13 dicembre 2026

- **D078 — Conversione per tipo di record.** Ogni registro seleziona il
  convertitore alla creazione e alla ripresa. Per `Transaction`, `Posting`
  e `PhysicalEntry` la struttura è esplicita, così il motore evita
  l'ispezione dei campi su ogni record. I tipi JSON primitivi esatti
  passano direttamente. Importi, enum e scalari NumPy conservano le
  conversioni comuni. Il percorso generico resta il riferimento per
  la verifica integrale. Restano distinte le codifiche JSON per i blocchi
  e per le impronte. [Verifiche](docs/reports/record-serialization.md)
