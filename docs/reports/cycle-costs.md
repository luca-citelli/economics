# Dove si può accorciare il ciclo mensile

12 dicembre 2026 · [Incarico](../../tasks/T17.md#tempi-del-ciclo-dopo-la-conversione-a-blocchi) · [Patch sperimentale](cycle-costs.patch)

A 2.000 persone il prototipo riduce la mediana da **4,804 a 3,540 secondi**
per mese pubblicato. Il risparmio è di **1,264 secondi (26,3%)**. Il prototipo
è più veloce in tutti i 16 confronti mese per mese. Per arrivare a 1 s
restano da recuperare circa 2,54 s. Il motore in uso è rimasto invariato.

## Confronto con il runner

Windows build 26300, Ryzen 5 7600X, Python 3.11.9, NumPy 2.2.6. Riferimento
`9669905`, motore 0.12.0. Scenario mensile T16, seed 42, 33 imprese, tre banche,
budget BC nominale dello scenario. Ogni processo parte da zero ed esegue
gli stessi otto mesi. Si misura dal via del singolo step alla pubblicazione
della vista, senza profiler, HTTP o browser. Apertura, salvataggio, export e
riconciliazione finale sono fuori dal cronometro. Il picco RAM del processo
al mese 8 include l'apertura e precede l'eventuale salvataggio.

| Ordine delle esecuzioni | Mediana riferimento | Mediana prototipo | Variazione | Picco RAM riferimento / prototipo |
|---|---:|---:|---:|---:|
| Riferimento prima del prototipo | 4,999 s | 3,623 s | −27,5% | 253,0 / 248,0 MiB |
| Prototipo prima del riferimento | 4,645 s | 3,540 s | −23,8% | 253,5 / 246,9 MiB |

La mediana complessiva usa i 16 tempi di ciascuna versione. Il tempo totale
dei 16 cicli passa da 77,65 a 58,48 s. Si tratta di due ripetizioni degli
stessi otto mesi. I valori assoluti variano anche tra repliche dello stesso codice.
Il [confronto precedente](archive-commit.md) è una misura storica separata.

**Controllo a 1.000 persone.** Con seed 7, 33 imprese e otto mesi per
versione, la mediana scende da 2,194 a 1,643 s (−25,1%). Il checksum
finale coincide e le invarianti sono verificate. Qui `expansion_probe`
misura il core seguito dalla preparazione della vista senza runner.
È una sola coppia e resta separata dalla misura a 2.000.

## Dove passa il tempo

La sonda misura i primi cinque mesi di `Simulation.step` con preparazione
della vista dentro la transazione. La tabella usa le medie dei timer.
La riga dell'archivio sottrae la preparazione della vista per evitare
di contare due volte lo stesso tempo. Il sesto mese è riservato a cProfile.

| Attività | Riferimento | Quota iniziale | Prototipo |
|---|---:|---:|---:|
| Acquisti e consumi dei beni finali | 2,104 s | 44,5% | 1,560 s |
| Chiusura dei registri, impronte, indici e scrittura SQLite | 1,608 s | 34,0% | 1,282 s |
| Preparazione della vista, incluso il checksum | 0,602 s | 12,7% | 0,391 s |
| Lavoro e paghe | 0,144 s | 3,1% | 0,106 s |
| Metriche e validazione del mese | 0,163 s | 3,5% | 0,146 s |
| Altre operazioni | 0,107 s | 2,3% | 0,094 s |
| **Totale** | **4,729 s** | **100%** | **3,580 s** |

Gli arrotondamenti sono indipendenti. Nel riferimento il solo checksum
richiede in media 0,598 s dei 0,602 s di preparazione della vista. La
produzione richiede circa 2 ms e il calcolo del piano d'investimento 0,12 ms.
Anche dimezzare questi ultimi due costi farebbe risparmiare circa 1 ms.

## Interventi provati

1. **Conversione dei dati.** In `serialization.py` i tipi JSON primitivi
   passano direttamente. Una cache limitata conserva i nomi dei campi
   per classe. Gli enum, i valori NumPy e gli importi Decimal mantengono le
   rispettive conversioni. Al sesto mese le chiamate a `dataclasses.fields`
   scendono da 290.855 a 28.150.
2. **Saldi e scritture.** In `accounting/ledger.py` il segno viene applicato
   direttamente sul Decimal quantizzato con `copy_negate()` dove serve.
   La disponibilità coincide col saldo in assenza di vincoli. La sottrazione
   dei vincoli conserva il contesto monetario. Si riusano le transazioni
   immutabili con scritture già in tupla e si evita l'unione degli insiemi
   se mancano nuovi conti. Le aperture di `decimal.localcontext` passano da
   545.600 a 148.434. Restano 759.047 chiamate a `money` e 28.846 a `Ledger.post`.
3. **Controlli sui duplicati.** In `archive.py` una ricerca sull'indice verifica
   se esistono ID del periodo, ad esempio `w6:`. Se il prefisso è assente,
   il registro riusa l'esito finché il numero di record confermati non cambia.
   I duplicati del mese rimangono controllati in memoria. Per prefissi
   presenti e ID liberi resta la verifica puntuale. Su 53.767 verifiche
   al sesto mese, gli accessi a SQLite per gli ID scendono da 53.767 a
   2.090, di cui due per prefisso e 2.088 puntuali.

Tra il primo riferimento e il primo prototipo sono state misurate due
varianti cumulative, una volta ciascuna. La sola conversione ha dato
4,250 s di mediana, la conversione insieme alle modifiche contabili
4,195 s. Lo scarto fra queste due misure è inferiore alla variabilità
osservata nelle repliche. Il guadagno del solo intervento contabile
rimane incerto. Darei priorità alla conversione e alle ricerche per prefisso.

## Altri interventi da misurare

- **Ordini e scambi.** Precalcolare per classe i campi che richiedono i
  controlli speciali di `StrictModel.strict_literals`. Il profilo del
  prototipo conta ancora 26.616 invocazioni del validatore e 197.066
  chiamate complessive a `typing.get_origin`. Verificare che gli stessi
  dati non validi siano rifiutati, inclusi i caricamenti da JSON.
- **Archivio.** Provare una conversione specifica per transazioni, scritture
  e movimenti fisici, usando il convertitore generico come riferimento.
  Rimangono 1.658.956 invocazioni ricorsive e dirette di `canonical_value`
  e 132.551 chiamate a `json.dumps`. L'impronta richiede chiavi ordinate,
  mentre il blocco conserva l'ordine dei campi. Unificare le codifiche
  richiede una prova di equivalenza sui byte e sull'ordine del CSV.
- **Pagamenti.** Riutilizzare i conti già esistenti di vendite, costo del
  venduto e magazzino. Nel sesto mese il regolamento privato viene invocato
  12.432 volte. Misurare l'effetto sulle allocazioni e conservare la
  sequenza di disponibilità, rifinanziamento, pagamento e consegna.

Questi tre interventi ulteriori sono ipotesi. Prima di adottare la patch
conviene misurare il contributo di ciascuna modifica con prove alternate
e ripetere la verifica a 60 mesi. La prova breve non stabilisce il comportamento
su partite lunghe o a 10.000 persone.

## Equivalenza e verifiche

I sei processi del runner a 2.000 persone concordano su ciascun checksum
dall'apertura al mese 8. Le due sonde con timer concordano con il
riferimento fino al mese 6. Tutte le riconciliazioni integrali sono passate.
I sei CSV e i due salvataggi del primo confronto coincidono nei rispettivi gruppi.

| Controllo a 2.000 persone | Valore |
|---|---|
| Checksum economico al mese 8 | `c76ff71307497fd24a37b92300a228e37a674658971c593665dfcec8faa7d737` |
| SHA-256 checkpoint mese 8 | `937eba3cda4094ca381228a60f26d156f61572f882cb59b690cc73de7f8b309a` |
| SHA-256 CSV | `d7c9ba97e52fbfc25443bc1c7947509617ad774d0cb0a0b6430a152caee5aaab` |

Sul prototipo sono passati 66 test esistenti di contabilità, mercati,
archivio, ripresa, pubblicazione e runner. Un avviso di deprecazione
Starlette riguarda il client dei test. I tre test aggiuntivi della patch
sono passati anche sul riferimento. Coprono conversione e ordine dei tipi,
segno, fondi vincolati e precisione ridotta del chiamante, ID con prefissi
simili, rollback e successivo commit. La suite completa e il browser
non rientrano nella misura.

## Riproduzione

PowerShell dalla radice, con la versione di riferimento `9669905` e la sonda
di questo report. Usare una directory nuova. La patch si applica alla
sola copia sotto `runs`. I nomi delle directory delle prove sono riuniti
qui in un unico percorso di riproduzione. Le sonde e i test sono usciti con codice 0.

```powershell
$root = "runs/cycle-analysis-1212"
New-Item -ItemType Directory -Path $root
git archive --format=tar --output="$root/source.tar" 9669905 src/economic_sim
foreach ($version in 'ref','json','money','candidate') {
    $dir = New-Item -ItemType Directory -Path "$root/$version"
    tar.exe -xf "$root/source.tar" -C $dir.FullName
}
git apply --check --directory="$root/candidate" docs/reports/cycle-costs.patch
git apply --directory="$root/candidate" docs/reports/cycle-costs.patch
foreach ($version in 'json','money') {
    Copy-Item "$root/candidate/src/economic_sim/serialization.py" "$root/$version/src/economic_sim/serialization.py"
}
Copy-Item "$root/candidate/src/economic_sim/accounting/ledger.py" "$root/money/src/economic_sim/accounting/ledger.py"
$env:PYTHONPATH = (Resolve-Path "$root/ref/src").Path
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/base.jsonl" --months 8 --save-month 8
.venv/Scripts/python.exe -m scripts.cycle_profile "$root/profile"
.venv/Scripts/python.exe -m pytest -q "$root/candidate/tests/test_cycle_costs.py"
foreach ($version in 'json','money') {
    $env:PYTHONPATH = (Resolve-Path "$root/$version/src").Path
    .venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/$version.jsonl" --months 8
}
$env:PYTHONPATH = (Resolve-Path "$root/candidate/src").Path
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/ids.jsonl" --months 8 --save-month 8
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/repeat-ids.jsonl" --months 8
$env:PYTHONPATH = (Resolve-Path "$root/ref/src").Path
.venv/Scripts/python.exe -m scripts.archive_commit_probe "$root/repeat-base.jsonl" --months 8
.venv/Scripts/python.exe -m scripts.expansion_probe "$root/small-base.jsonl" --population 1000 --months 8 --seed 7
$env:PYTHONPATH = (Resolve-Path "$root/candidate/src").Path
.venv/Scripts/python.exe -m scripts.cycle_profile "$root/profile-ids"
.venv/Scripts/python.exe -m scripts.expansion_probe "$root/small-ids.jsonl" --population 1000 --months 8 --seed 7
.venv/Scripts/python.exe -m pytest -q tests/test_accounting.py tests/test_archive_t15.py tests/test_checkpoint_t11.py tests/test_real_markets.py tests/test_t12_publication.py tests/test_runner_api.py --basetemp="$root/pytest"
.venv/Scripts/python.exe -m pytest -q "$root/candidate/tests/test_cycle_costs.py"
Get-FileHash "$root/*.csv","$root/*.checkpoint.json"
$env:PYTHONPATH = (Resolve-Path src).Path
.venv/Scripts/ruff.exe check scripts/cycle_profile.py "$root/candidate/tests/test_cycle_costs.py" "$root/candidate/src/economic_sim/serialization.py" "$root/candidate/src/economic_sim/archive.py" "$root/candidate/src/economic_sim/accounting/ledger.py"
```

Le righe con `seconds` nei file del runner alimentano la mediana.
Per la prova a 1.000 usare `total_seconds`. Le fasi in `phases.jsonl`
sono inclusive e i conteggi del sesto mese si leggono con
`pstats.Stats` da `next.prof`. Il tempo rilevato da cProfile include
il costo della strumentazione.
