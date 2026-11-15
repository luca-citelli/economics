# Dizionario delle metriche T08, versione 2

Per la frequenza e le chiavi dei nuovi run mensili si applica il
[contratto T12](t12_publication.md#calendario-e-conversione-degli-scenari).

Tutte le righe sono pubblicate **una volta alla chiusura della settimana** nel medesimo
`metrics` di snapshot, storico HTTP e CSV. La settimana 0 espone solo le grandezze
monetarie di apertura. Gli importi sono `Decimal` a 0,000001 UM e stringhe nel JSON;
le quantità e i rapporti sono `float64`. Nel CSV `None` diventa cella vuota. `N/D`
indica un rapporto senza denominatore osservabile: non è zero. Lo stock è a fine
settimana salvo la capacità di produzione, misurata dopo l'installazione d'apertura.
Le voci di flusso si riferiscono alla sola settimana; i cumulati si ottengono
aggregando le settimane, senza sommare gli stock.

## Prezzi, mercati e produzione

Per ciascuno degli undici prodotti (`food`, `household_energy`, `mobility`,
`clothing`, `entertainment`, `travel`, `luxury`, `wholesale_energy`, `materials`,
`metals`, `capital`) le seguenti chiavi hanno prefisso `<prodotto>.`. La versione
di tutte queste definizioni è **2**. Quantità di prodotti diversi non sono sommabili.

| Suffisso | Tipo; unità; aggregazione / numeratore e denominatore | Mancante |
|---|---|---|
| `transacted_price` | Flusso osservato; UM/unità; somma costo scambi / somma unità scambiate | `N/D` senza scambi |
| `offered_price` | Offerte della sessione; UM/unità; media semplice dei prezzi offerti | `N/D` senza offerte |
| `quantity` | Flusso; unità del prodotto; somma quantità scambiate | 0 senza scambi |
| `trades` | Flusso; conteggio contratti eseguiti | 0 senza scambi |
| `desired_demand` | Flusso; unità; domanda finanziabile + non finanziabile | 0 senza ordini |
| `financeable_demand` | Flusso; unità; intenzione con budget disponibile | 0 senza ordini |
| `unfinanceable_demand` | Flusso; unità; intenzione priva di budget | 0 senza ordini |
| `unfilled_demand` | Flusso; unità; domanda finanziabile non eseguita | 0 senza ordini |
| `residual_supply` | Fine sessione; unità offerte invendute, prima del deperimento | 0 senza offerte |
| `coverage` | Rapporto; quantità / domanda finanziabile | `N/D` se domanda finanziabile 0 |
| `hhi_revenue` | Rapporto; somma per venditore di `(ricavi_venditore/ricavi_totali)^2` sugli scambi del prodotto | `N/D` se ricavi 0 |
| `quality_sold_mean` | Indice di qualità; media delle qualità fisse dei venditori ponderata per quantità eseguita | `N/D` senza scambi |
| `output` | Flusso; unità fisiche prodotte; somma imprese del prodotto | 0 se nessuna produzione |
| `production_cost` | Flusso; UM; salari e input capitalizzati nell'output del prodotto | 0 se nessuna produzione |
| `capacity_utilization` | Rapporto; output / capacità fisica d'apertura aggregata | 0 per convenzione se capacità 0 |

Solo i sette prodotti finali hanno anche `consumed` (flusso di unità acquistate e
consumate dalle persone), `satisfaction` (media di `min(consumato/richiesto,1)`;
`N/D` per il lusso illimitato) e `cpi_price_age` (settimane dall'ultimo scambio,
0 se il prezzo è osservato ora). Gli acquisti pubblici entrano in `quantity`
e ricavi ma non in `consumed`.

## Famiglie, lavoro e distribuzione

| Chiave | Tipo; unità; definizione | Mancante | Versione |
|---|---|---|---|
| `population`, `labor_force`, `employed` | Stock; persone; adulti, forza lavoro D1 uguale alla popolazione, occupati pagati | Mai | 1 |
| `unemployment_rate` | Rapporto; `(labor_force−employed)/labor_force` | Popolazione sempre positiva nello schema | 1 |
| `wages_gross`, `wages_net` | Flusso; UM; salari effettivamente pagati, prima/dopo trattenuta | 0 | 1 |
| `offered_wage_mean`, `new_contract_wage_mean`, `employed_wage_mean` | UM/persona/settimana; media delle offerte, dei nuovi contratti, dei contratti attivi pagati | `N/D` per nuovi contratti assenti; le altre secondo disponibilità | 1 |
| `labor_applications`, `vacancies` | Flusso; conteggio domande e posti non coperti | 0 | 1 |
| `wage_income`, `deposit_interest_income`, `dividend_income` | Flusso; UM; variazioni dei conti di reddito delle sole persone nel journal della settimana | 0 | 2 |
| `household_disposable_income` | Flusso; UM; somma dei tre redditi sopra meno trattenute `labor_tax` personali | 0, può essere negativo | 2 |
| `income_mean`, `income_median`, `income_p10`, `income_p90` | Flusso; UM/persona/settimana; statistica sul reddito disponibile individuale | Mai; reddito nullo incluso | 2 |
| `income_gross_mean`, `income_gross_median` | Flusso; UM/persona/settimana; reddito disponibile individuale più trattenuta sul lavoro della stessa settimana | Mai | 2 |
| `income_gini` | Rapporto; Gini dei redditi individuali solo se tutti non negativi e totale positivo | `N/D` con redditi negativi o massa nulla | 2 |
| `consumption`, `flow_saving` | Flusso; UM; consumo privato e reddito disponibile delle persone meno quel consumo | Possono essere negativi solo i risparmi | 2 per `flow_saving` |
| `household_deposits` | Stock; UM; somma dei depositi delle persone, sottoinsieme di `private_deposits` | Mai | 2 |
| `household_deposit_median` | Stock; UM/persona; mediana depositi individuali | Mai | 2 |
| `household_wealth_p10`, `household_wealth_median`, `household_wealth_p90` | Stock; UM/persona; quantili del patrimonio contabile per persona, comprendente attività non monetarie e debiti | Mai; valori negativi ammessi, nessun Gini | 2 |
| `household_wealth_top10_share` | Rapporto stock; somma patrimonio netto del 10% più ricco (arrotondato in alto a una persona) / patrimonio netto aggregato | `N/D` se patrimonio aggregato non positivo; può superare 1 se altri patrimoni sono negativi | 2 |
| `primary_satisfaction` | Rapporto; media del minimo individuale fra i tre bisogni primari | Mai | 1 |
| `primary_coverage` | Rapporto; quota di persone sopra soglia in tutti e tre i primari | Mai | 1 |
| `deprivation_weeks_mean` | Stock; settimane; media del contatore individuale | Mai | 1 |
| `deprived_count` | Flusso di condizione; persone sotto soglia in almeno un bisogno primario nella settimana | 0 | 2 |

Il reddito disponibile è ricostruito dai posting economici della settimana;
depositi e patrimonio sono stock e non vengono chiamati risparmio. Interessi
negativi possono rendere il reddito individuale negativo, quindi il Gini diventa
`N/D`. Il reddito non include nuove erogazioni di prestiti né vendita di attività.

## Prezzi aggregati e PIL

| Chiave | Tipo; unità; definizione | Mancante | Versione |
|---|---|---|---|
| `cpi`, `cpi_primary`, `cpi_secondary`, `cpi_luxury` | Indici base 100; costo del paniere fisso ai prezzi correnti imputati / costo ai prezzi di offerta iniziali | Mai | 1 |
| `cpi_imputed_share` | Rapporto; quota del costo del paniere base senza prezzo transato nella settimana | Mai | 1 |
| `cpi_max_price_age` | Stock informativo; settimane; età massima del prezzo imputato | Mai | 1 |
| `inflation_weekly` | Rapporto; `CPI_t/CPI_(t−1)−1` | Mai | 1 |
| `inflation_weekly_annualized` | Rapporto; `(CPI_t/CPI_(t−1))^52−1`, distinto dal dato osservato | Mai | 2 |
| `inflation_annual` | Rapporto; `CPI_t/CPI_(t−52)−1` | `N/D` prima della settimana 52 | 1 |
| `firm_revenue`, `firm_profit` | Flusso; UM; variazione dei conti ricavi e redditi meno spese delle imprese | 0 | 1 |
| `firm_gross_margin` | Flusso; UM; ricavi meno costo del venduto della settimana | Può essere negativo | 2 |
| `production_cost`, `intermediate_consumption_cost` | Flusso; UM; output capitalizzato e input usati al costo | 0 | 1 |
| `investment`, `government_consumption` | Flusso; UM; capitale fisico acquistato e beni finali comprati dal Governo | 0 | 1 |
| `inventory_change_at_cost` | Flusso; UM; variazione contabile delle scorte finali e intermedie | Può essere negativo | 1 |
| `spoilage`, `depreciation`, `liquidation_inventory_loss` | Flusso; UM; perdite inventari, ammortamento capitale e svalutazioni di liquidazione | 0 | 1 |
| `inventory_change_excluding_losses` | Flusso; UM; `inventory_change_at_cost + spoilage + liquidation_inventory_loss` | Può essere negativo | 1 |
| `gdp_production` | Flusso; UM; variazione ricavi + costo output − variazione costo del venduto − costo input | Può essere negativo | 1 |
| `gdp_expenditure` | Flusso; UM; `consumption + government_consumption + investment + inventory_change_excluding_losses` | Può essere negativo | 1 |
| `gdp_discrepancy` | Flusso; UM; produzione meno spesa, controllo esatto senza residuo correttivo | 0 richiesto per commit ordinario | 1 |
| `gdp_real_base_prices` | Flusso; UM della settimana 0, `Σ(output_i×prezzo_base_i)−Σ(input_r×prezzo_base_r)` | Può essere negativo | 1 |

Il costo delle scorte resta quello di acquisto/produzione nel ledger. Il PIL
operativo include output invenduto al costo e margini realizzati, esclude servizi
finanziari imputati. Il reale a prezzi base è una statistica fisica: non rivaluta
gli inventari contabili. Il CPI è sensibile al mix di fornitori e qualità vendute;
non contiene una correzione edonica. Un prezzo senza scambi rimane `None` nella
serie del mercato, anche quando il CPI usa l'ultimo prezzo valido.

## Moneta, credito, Tesoro, quote e crisi

Le chiavi seguenti sono tutte **versione 1** salvo indicazione. Una somma su
contratti include soltanto contratti attivi secondo il codice del motore.

| Chiave | Tipo; unità; definizione | Mancante |
|---|---|---|
| `private_deposits`, `bank_reserves`, `treasury_balance` | Stock; UM; somma depositi privati (persone e imprese), riserve bancarie, conto Tesoro presso BC, ciascuno dal ledger | Mai |
| `central_bank_liabilities` | Stock; UM; passività totali BC da bilancio, comprende riserve e conto Tesoro | Mai |
| `private_credit`, `household_credit`, `business_credit` | Stock; UM; principale contabile prestiti privati, per tutti / bisogni primari / circolante ed espansione | 0 |
| `investment_credit` | Stock; UM; parte di `business_credit` relativa ai macchinari di espansione | Assente nella strategia storica |
| `expansion_projects`, `replacement_capital_purchased`, `expansion_capital_purchased` | Flusso; conteggio dei progetti pianificati e quantità del bene capitale consegnate nel mercato ordinario per sostituzione o espansione | Assenti nella strategia storica |
| `public_debt_face`, `public_debt_carrying` | Stock; UM; nominale dei bond vivi e loro valore contabile ammortizzato | 0 |
| `public_debt_to_gdp_52w` | Versione 2; rapporto debito nominale / somma PIL operativo delle ultime 52 settimane concluse | `N/D` prima di 52 settimane o se PIL non positivo |
| `monetary_base` | Versione 2; stock UM; riserve bancarie presso BC, pari a `bank_reserves` nel D1 senza banconote; conto Tesoro escluso | Mai |
| `central_bank_credit`, `pledged_collateral` | Stock; UM; principale facility non chiuse e collateral vincolato | 0 |
| `credit_rejections` | Conteggio cumulato; tutte le richieste respinte per motivo nel registro fin dall'avvio | 0 |
| `credit_granted`, `principal_repaid` | Versione 2; flusso UM; posting di erogazione e rimborso capitale sui conti prestito del ledger | 0 |
| `credit_rejections_weekly` | Versione 2; flusso conteggi; incremento settimanale del registro rifiuti | 0 |
| `credit_rejections_<reason>_weekly` | Versione 2; flusso conteggi per ciascuno di `borrower_in_default`, `zero_income`, `debt_to_income`, `capital`, `concentration`, `liquidity`, `interest_coverage`, `no_active_lender`; l'espansione aggiunge `installment_coverage`. La somma coincide con `credit_rejections_weekly` | 0 |
| `loan_arrears` | Versione 2; stock UM; somma degli interessi arretrati dei contratti privati | 0 |
| `new_loan_rate`, `outstanding_loan_rate` | Versione 2; tasso annuo effettivo medio ponderato per principale residuo dei prestiti originati ora / vivi | `N/D` senza prestiti pertinenti |
| `bank_equity`, `bank_reserves_available` | Versione 2; stock UM; somma patrimonio contabile bancario e riserve non vincolate | 0 |
| `bank_leverage` | Versione 2; rapporto attività bancarie aggregate / patrimonio bancario aggregato | `N/D` se patrimonio non positivo |
| `bank_resolutions`, `firm_defaults`, `loan_writeoff_count` | Versione 2; flusso conteggi; eventi effettivi della settimana | 0 |
| `reserve_rate`, `policy_rate`, `emergency_rate`, `expected_bond_policy_rate` | Stock di policy/aspettativa; tasso annuo effettivo, non flusso settimanale | Mai |
| `tax`, `labor_tax`, `profit_tax`, `profit_tax_accrued` | Flusso; UM; incassi totali, trattenute, incassi imposte utili e imposte maturate | 0 |
| `spending`, `spending_rationed`, `funding_shortfall` | Flusso; UM; acquisti pubblici eseguiti, budget non spendibile, fabbisogno asta non coperto | 0 |
| `bond_offered`, `bond_unsold`, `bonds_issued` | Flusso; UM nominali; offerta, invenduto, assegnazione asta primaria | 0 |
| `bond_proceeds`, `bond_repaid`, `bond_interest` | Flusso; UM; cassa emissioni, capitale rimborsato e interessi maturati | 0 |
| `bond_auction_price`, `bond_auction_yield` | UM per unità nominale e tasso implicito; ultima asta riuscita, non nuova osservazione ogni settimana | `N/D` prima della prima asta |
| `sovereign_arrears`, `profit_tax_arrears` | Stock; UM; obbligazioni sovrane non soddisfatte e imposte dovute | 0 |
| `fiscal_deficit` | Flusso di competenza; UM; `spending + bond_interest − labor_tax − profit_tax_accrued` | Può essere negativo |
| `treasury_cash_change` | Flusso; UM; conto Tesoro di chiusura meno apertura | Può essere negativo |
| `equity_proceeds`, `equity_shares_issued`, `dividends` | Flusso; UM, quote, UM; raccolta primaria, quote emesse, dividendi distribuiti | 0 |
| `loan_writeoffs`, `deposit_haircuts`, `liquidation_recoveries`, `liquidation_capital_investment` | Flusso; UM; svalutazioni prestiti, perdite depositanti, realizzi e capitale usato da liquidazioni | 0 |
| `week` | Indice temporale; settimane concluse dall'apertura | Mai |

`deposit_interest_income` è solo la quota delle persone e può differire dal
flusso bancario totale. `credit_rejections` è cumulato; non va sommato lungo il
CSV. Il rapporto debito/PIL usa 52 osservazioni concluse e rimane `N/D` prima
di allora. I motivi dei rifiuti sono anche aggregati per settimana; il dettaglio
di ogni richiesta e la liquidità/capitale di ciascuna banca rimangono nei
dettagli agente/snapshot.
