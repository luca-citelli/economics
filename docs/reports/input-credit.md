# Credito per le materie prime

15 novembre 2026. Motore 0.11.0. [Scheda T17](../../tasks/T17.md)

## Implementazione

Prima del lavoro, ogni impresa attiva calcola un unico fabbisogno
pari a salari pianificati più costo delle materie prime mancanti
per il piano, meno deposito disponibile. La richiesta usa i prezzi
di riferimento del periodo, il lavoro previsto e le scorte utilizzabili.
Per l'estrazione la nuova energia serve al ciclo successivo. Il calcolo
considera il consumo previsto della scorta attuale e limita il prossimo
ciclo al giacimento residuo stimato. [Regola del credito](../model/banks_and_credit.md)

La banca continua a valutare l'unica richiesta di circolante secondo i
limiti esistenti. L'erogazione va nel deposito dell'impresa. Le materie
prime si acquistano nel mercato delle risorse, alle sue condizioni di
prezzo e disponibilità. Il credito copre gli input minimi e il piano
acquisti può anche chiedere scorte di sicurezza. Interessi, eventuali
rimborsi di capitale e misure di crisi seguono i contratti del circolante.

Il motore usa gli stessi campi di configurazione e checkpoint. I
salvataggi v3 di 0.9.0 e 0.10.0 conservano stato e configurazione
all'import e proseguono con la regola corrente. [Archivio](../technical/t15_archive.md)

## Evidenza

- Nel caso di test con deposito libero già sufficiente ai salari,
  un produttore alimentare senza la sua scorta iniziale di energia
  chiede e ottiene 1.399,825605 UM. Compra 1.337,79 unità di energia
  sul mercato reale e lo stock di debito aziendale registra il prestito.
  Il caso con scorta sufficiente chiude senza prestito. L'estrattiva
  senza scorte può comprare energia finanziata al mese 1 e chiude il
  periodo con output zero. [Test](../../tests/test_finance.py)
- Nel caso alimentare, il run continuo e quello ripreso da checkpoint
  prima del mese 1 coincidono a fine passo, con invarianti verificate.
  Importati anche i v3 reali `runs/t16-week-ui.json` (0.9.0) e
  `runs/bank-leverage/converted-weekly-v3.json` (0.10.0).
- `.venv/Scripts/python.exe -m scripts.t16_study configs/t16-calibrated.yaml runs/input-credit/baseline-final-1000-42.jsonl --population 1000 --seed 42 --months 12 --max-seconds 300`
  conclude in pausa al mese 12, con riconciliazione completa. Il credito
  aziendale a fine mese resta zero nel caso base e la disoccupazione al
  mese 12 è 6,3%. Esito relativo a un solo seed.
- `.venv/Scripts/python.exe -m pytest -q --ignore=tests/test_runner_checkpoint.py --basetemp=runs/pytest-input-credit-final`
  → 197 superati, exit 0, un avviso Starlette. Test locale preesistente
  escluso e conservato come in T17.
- `.venv/Scripts/ruff.exe check src scripts tests --exclude tests/test_runner_checkpoint.py`,
  `uv --cache-dir .uv-cache --offline lock --check` e
  `uv --cache-dir .uv-cache --offline build --out-dir dist/input-credit`
  → exit 0. Audit T09 superato su sdist e wheel 0.11.0.

## Sviluppo proposto per l'espansione

Oggi il piano acquista beni capitali per sostituire il deprezzamento
e ampliare la capacità se gli ordini del periodo precedente la superano.
La T16 consente un'espansione aggiuntiva fino al 5% del capitale per
periodo. Le imprese possono usare cassa oltre il buffer operativo e
capitale raccolto via nuove quote. I macchinari diventano produttivi
al periodo successivo. [Piano d'investimento](../../src/economic_sim/markets/capital.py)

1. Distinguere sostituzione da espansione. Espandere dopo più periodi
   con impianti occupati e domanda osservata sopra capacità. Ridurre
   il progetto se il vincolo effettivo è l'accesso a lavoro o input.
2. Confrontare il costo dei macchinari e del circolante aggiuntivo
   con il margine atteso delle vendite incrementali. Finanziare prima
   con cassa sopra il buffer, poi con i proventi di un'asta di quote
   o, se implementato, con un prestito dedicato ammortizzabile. La
   banca valuta le rate rispetto ai flussi attesi del progetto.
3. Usare il finanziamento per le consegne effettive. Verificare il
   passaggio da pagamento e consegna alla capacità del periodo
   seguente. Misurare separatamente sostituzione, nuova capacità,
   produzione effettiva e insolvenze.

L'espansione e il prestito ammortizzabile sono stati realizzati nel
motore 0.12.0. [Report di implementazione](capacity-expansion.md)
