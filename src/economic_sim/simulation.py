from dataclasses import fields
from decimal import Decimal
from types import MappingProxyType
from uuid import uuid4

import numpy as np

from economic_sim import __version__
from economic_sim.accounting.inventory import InventoryAccounting
from economic_sim.accounting.ledger import decode_transaction, encode_transaction
from economic_sim.accounting.physical import decode_physical_entry, encode_physical_entry
from economic_sim.accounting.settlement import Settlement
from economic_sim.accounting.step_transaction import StepTransaction
from economic_sim.agents.firms import plan
from economic_sim.agents.households import consume_households
from economic_sim.agents.production import operating_close, produce
from economic_sim.agents.state import LAYOUT_VERSION, AgentView, readonly_copy
from economic_sim.archive import (
    ArchiveStream,
    HistoryArchive,
    decode_credit,
    decode_events,
    decode_metrics,
)
from economic_sim.config import PHASES, Config
from economic_sim.contracts import Snapshot
from economic_sim.crisis import Crisis
from economic_sim.equity import EquityMarket
from economic_sim.finance import Finance
from economic_sim.history import (
    CHECKSUM_VERSION,
    archive_manifest,
    fingerprint_records,
    state_checksum,
)
from economic_sim.initialization import initialize
from economic_sim.markets.capital import buy_capital, plan_investment, record_capacity_pressure
from economic_sim.markets.labor import match_and_pay
from economic_sim.markets.resources import buy_resources
from economic_sim.metrics.weekly import collect, export_csv, firm_accounts, initialize_metrics
from economic_sim.money import ZERO, money, money_context
from economic_sim.serialization import canonical_value
from economic_sim.treasury import Treasury
from economic_sim.validation import validate_state


class Simulation:
    """Motore sincrono a proprietario unico, indipendente dal runner."""

    @classmethod
    def from_config(cls, config: Config):
        sim = cls._initialize(config)
        validate_state(sim)
        sim._attach_archive(HistoryArchive())
        sim._history_fingerprints = {}
        sim._commit_history()
        return sim

    @classmethod
    def _initialize(cls, config):
        # Rivalida anche oggetti costruiti con model_copy(update=...) senza validazione.
        config = Config.model_validate(config.model_dump())
        state = initialize(config)
        sim = cls()
        sim.config = config
        sim.run_id = str(uuid4())  # solo identità della sessione, esclusa dall'economia
        sim.week = 0
        sim.state_version = 0
        for field in fields(state):
            setattr(sim, field.name, getattr(state, field.name))
        sim.deposits = MappingProxyType(sim.deposits)
        sim.reserves = MappingProxyType(sim.reserves)
        sim._bonds = dict(sim.bonds)
        sim.bonds = MappingProxyType(sim._bonds)
        sim._share_issues = dict(sim.share_issues)
        sim.share_issues = MappingProxyType(sim._share_issues)
        sim._loans = {}
        sim.loans = MappingProxyType(sim._loans)
        sim.settlement = Settlement(sim.ledger, sim.deposits, sim.reserves, sim._loans)
        sim.finance = Finance(sim)
        sim.treasury = Treasury(sim)
        sim.equity = EquityMarket(sim)
        sim.crisis = Crisis(sim)
        if config.execution.profile in {"monetary_economy", "fiscal_economy", "complete_economy"}:
            sim.settlement.refinance = sim.finance.refinance
        sim.products = sorted(config.catalog.products, key=lambda p: p.id)
        sim.product_by_name = {p.name: p for p in sim.products}
        sim.inventory = InventoryAccounting(sim)
        sim._map_firm_physical_rows()
        sim.employment = {}
        sim.status = "PAUSED"
        sim.last_error = None
        sim.market_results = []
        sim.expansion_streak = np.zeros(len(sim.firms.ids), dtype=np.int64)
        sim.investment_activity = {}
        sim.events = []
        sim.event_history = []
        sim.phase_trace = []
        initialize_metrics(sim)
        return sim

    def _map_firm_physical_rows(self):
        self._firm_physical_rows = readonly_copy(
            [self.physical.entity_rows[int(firm)] for firm in self.firms.ids], np.intp
        )

    def _attach_archive(self, archive, counts=None):
        streams = (
            (self.ledger, "_journal", "ledger", decode_transaction, encode_transaction),
            (self.physical, "_journal", "physical", decode_physical_entry, encode_physical_entry),
            (self.finance, "_credit_history", "credit_requests", decode_credit, canonical_value),
            (self, "history", "metrics", decode_metrics, canonical_value),
            (self, "event_history", "events", decode_events, canonical_value),
            (self, "cpi_history", "cpi", float, canonical_value),
        )
        self._archive = archive
        for owner, attribute, name, decoder, encoder in streams:
            options = (
                {"pending": getattr(owner, attribute)}
                if counts is None
                else {"sealed": counts[name]}
            )
            stream = ArchiveStream(archive, name, decoder, encode=encoder, **options)
            setattr(owner, attribute, stream)
        if counts is not None:
            self._clear_history_indexes()

    def _clear_history_indexes(self):
        self.ledger._transaction_ids.clear()
        self.physical._transaction_ids.clear()
        self.finance._processed_requests.clear()

    def _commit_history(self, prepare_commit=None):
        with self._archive.stage(
            self._history_streams(), self.ledger.accounts, self._history_fingerprints
        ) as marks:
            self._history_fingerprints = marks
            if prepare_commit is not None:
                prepare_commit()
        self._clear_history_indexes()

    def validate(self, *, full=True):
        validate_state(self, full=full)
        if full:
            actual = self._fingerprint_history()
            expected = self._fingerprint_history(self._history_fingerprints)
            if actual != expected:
                raise ValueError("Impronte dei registri storici incoerenti")

    @money_context
    def step(self, *, prepare_opening=None, prepare_commit=None):
        """Esegue un ciclo, con eventuale preparazione del runner nella stessa transazione."""
        if self.config.execution.profile not in {
            "real_economy",
            "monetary_economy",
            "fiscal_economy",
            "complete_economy",
        }:
            raise ValueError("step richiede un profilo incrementale")
        if self.status != "PAUSED":
            raise ValueError(f"Simulazione in {self.status}: non può avanzare")
        if self.config.execution.profile == "real_economy" and self.loans:
            raise ValueError("Il profilo T02 non esegue il servizio dei prestiti")
        undo = StepTransaction(self)
        try:
            if prepare_opening is not None:
                prepare_opening()
            self.week += 1
            previous_markets = self.market_results
            self.events, self.market_results = [], []
            self.investment_activity = {}
            self.phase_trace = ["opening"]
            for firm_id in self.firms.ids:
                firm = int(firm_id)
                quantity = self.physical.quantity(firm, 11, "pending_capital")
                if quantity > 0:
                    self.inventory.install_capital(firm, quantity)
            f = len(self.firms.ids)
            self.output = np.zeros(f)
            self.output_costs = [ZERO] * f
            self.input_costs = [ZERO] * f
            self.inputs_used = np.zeros((f, 3))
            self.opening_capacity = np.array(
                [
                    self.physical.quantity(int(i), 11, "installed_capital")
                    * self.products[int(p) - 1].capacity_per_capital
                    for i, p in zip(self.firms.ids, self.firms.column("product_id"), strict=True)
                ]
            )
            start_accounts = firm_accounts(self)
            opening_profit = self.treasury.profit_snapshot()
            opening_dividend_profit = self.equity.distributable_profit_snapshot()
            self.treasury.open_week()
            labor, consumption, investment, depreciation, spoilage = {}, ZERO, ZERO, ZERO, ZERO
            for phase in PHASES:
                if not self.config.execution.phases[phase]:
                    self.phase_trace.append(f"{phase}:disabled")
                    self.events.append(f"noop:{phase}:T02")
                    continue
                self.phase_trace.append(phase)
                if phase == "financial_service":
                    self.finance.service()
                    if self.config.execution.profile in {"fiscal_economy", "complete_economy"}:
                        self.treasury.service_taxes()
                        self.treasury.accrue_bonds()
                elif phase == "treasury":
                    self.treasury.run()
                    if self.status == "TERMINATED":
                        break
                elif phase == "planning_credit":
                    plan(self)
                    plan_investment(self, previous_markets)
                    if self.config.execution.profile == "real_economy":
                        self.events.append("noop:dynamic_credit:T02")
                    else:
                        self.finance.finance_plans()
                elif phase == "labor_wages":
                    labor = match_and_pay(self)
                elif phase == "extraction":
                    produce(self, extraction=True)
                elif phase == "resources":
                    buy_resources(self)
                elif phase == "production":
                    produce(self, extraction=False)
                elif phase == "final_goods":
                    consumption = consume_households(self)
                    if self.config.execution.profile not in {"fiscal_economy", "complete_economy"}:
                        self.events.append("noop:government_purchases:T02")
                elif phase == "investment":
                    if self.config.execution.profile == "complete_economy":
                        self.equity.run()
                    else:
                        self.events.append("noop:primary_equity:T02")
                    investment = buy_capital(self)
                elif phase == "operating_close":
                    depreciation, spoilage = operating_close(self)
                    if self.config.real_economy.expansion_demand_periods:
                        record_capacity_pressure(self)
                elif phase == "crisis":
                    self.crisis.run()
                    investment += self.crisis.flows["liquidation_capital_investment"]
                    if self.status == "TERMINATED":
                        break
                elif phase == "distributions" and self.config.execution.profile in {
                    "fiscal_economy",
                    "complete_economy",
                }:
                    self.treasury.accrue_profit_tax(opening_profit)
                    if self.config.execution.profile == "complete_economy":
                        self.equity.distribute(opening_dividend_profit)
            metrics = (
                {
                    **self.period_index(),
                    **self.monetary_metrics(),
                }
                if self.status == "TERMINATED"
                else collect(
                    self,
                    start_accounts,
                    consumption,
                    investment,
                    depreciation,
                    spoilage,
                    labor,
                    undo.journal_offset,
                    undo.start_rejections,
                )
            )
            self.validate(full=False)
            if self.status != "TERMINATED" and metrics["gdp_discrepancy"] != ZERO:
                raise ValueError("PIL produzione/spesa non riconciliato")
            self.phase_trace.append("commit")
            self.event_history.append({**self.period_index(), "events": tuple(self.events)})
            self.weekly_metrics = metrics
            self.history.append(metrics.copy())
            self.state_version += 1
            result = metrics.copy()
            self._commit_history(prepare_commit)
            return result
        except Exception as exc:
            undo.rollback()
            self.status = "ERROR"
            self.last_error = f"{type(exc).__name__}: {exc}"
            raise

    def export_csv(self, path):
        export_csv(self, path)

    def period_index(self):
        if self.config.simulation.step_unit == "month":
            return {"week": self.week, "step_unit": "month"}
        return {"week": self.week}

    def agent(self, entity_id):
        for table in (self.people, self.firms, self.banks):
            if entity_id in table.id_to_row:
                account = self.deposits.get(entity_id)
                return AgentView(entity_id, table, self.ledger, account.asset if account else None)
        raise KeyError(entity_id)

    def deposit_projection(self, entity_ids):
        return readonly_copy(
            [float(self.ledger.balance(self.deposits[int(i)].asset)) for i in entity_ids],
            dtype="float64",
        )

    def _iteration_order(self):
        return {
            "deposits": list(self.deposits),
            "reserves": list(self.reserves),
            "employment": list(self.employment),
            "loans": list(self.loans),
            "bonds": list(self.bonds),
            "share_issues": list(self.share_issues),
            "central_bank_loans": list(self.finance.cb_loans),
        }

    def _history_streams(self):
        return {
            "ledger": self.ledger._journal,
            "physical": self.physical._journal,
            "credit_requests": self.finance._credit_history,
            "metrics": self.history,
            "events": self.event_history,
            "cpi": self.cpi_history,
        }

    def _fingerprint_history(self, prefixes=None):
        return fingerprint_records(self._history_streams(), prefixes)

    def _archive_manifest(self):
        return archive_manifest(self._fingerprint_history(self._history_fingerprints))

    def _current_state(self):
        config = self.config.model_dump(exclude={"runtime"})
        config["catalog"]["products"].sort(key=lambda p: p["id"])
        expansion = {}
        if config["real_economy"] is not None:
            if config["real_economy"]["expansion_demand_periods"]:
                expansion["expansion_streak"] = self.expansion_streak
            else:
                config["real_economy"].pop("expansion_demand_periods")
        return canonical_value(
            {
                **expansion,
                "schema_version": 2,
                "engine_version": __version__,
                "layout_version": LAYOUT_VERSION,
                "week": self.week,
                "config": config,
                "people": self.people.to_dict(),
                "firms": self.firms.to_dict(),
                "banks": self.banks.to_dict(),
                "government": self.government,
                "central_bank": self.central_bank,
                "ledger": self.ledger.to_dict(include_journal=False),
                "physical": self.physical.to_dict(include_journal=False),
                "rng": self.rng.states(),
                "deposits": dict(self.deposits),
                "reserves": dict(self.reserves),
                "loans": dict(self.loans),
                "central_bank_loans": self.finance.cb_loans,
                "credit_rejections": self.finance.rejections,
                "finance_flows": self.finance.flows,
                "active_policy": self.finance.policy,
                "pending_policy": self.finance.pending_policy,
                "bonds": dict(self.bonds),
                "treasury_state": {
                    "last_price": self.treasury.last_price,
                    "expected_policy_rate": self.treasury.expected_policy_rate,
                    "pending_cb_orders": self.treasury.pending_cb_orders,
                    "pending_budgets": self.treasury.pending_budgets,
                    "active_bond_purchase_budget": self.treasury.active_bond_purchase_budget,
                    "tax_due": self.treasury.tax_due,
                    "tax_arrears": self.treasury.tax_arrears,
                    "default_arrears": self.treasury.default_arrears,
                    "flows": self.treasury.flows,
                    "opening_balance": self.treasury.opening_balance,
                },
                "share_issues": dict(self.share_issues),
                "share_holdings": self.share_holdings,
                "equity_state": {
                    "last_results": self.equity.last_results,
                    "flows": self.equity.flows,
                    "profit_history": self.equity.profit_history,
                },
                "crisis_state": {
                    "liquidations": self.crisis.liquidations,
                    "closed_liquidations": sorted(self.crisis.closed_liquidations),
                    "resolved_banks": sorted(self.crisis.resolved_banks),
                    "resolved_this_week": sorted(self.crisis.resolved_this_week),
                    "defaulted_people": sorted(self.crisis.defaulted_people),
                    "loss_exposed_firms": sorted(self.crisis.loss_exposed_firms),
                    "tax_arrears_weeks": self.crisis.tax_arrears_weeks,
                    "asset_proceeds": self.crisis.asset_proceeds,
                    "flows": self.crisis.flows,
                },
                "employment": self.employment,
                "cpi_prices": self.cpi_prices,
                "cpi_ages": self.cpi_ages,
                "market_results": self.market_results,
                "phase_trace": self.phase_trace,
                "orders": self._iteration_order(),
                "product_input_order": [
                    [list(p.recipe), list(p.initial_inputs)] for p in self.products
                ],
            }
        )

    def economic_state(self):
        """Proiezione diagnostica completa, con gli stessi dati economici del formato v1."""
        state = self._current_state()
        state["schema_version"] = 1
        del state["orders"], state["product_input_order"]
        state["ledger"]["journal"] = [canonical_value(row) for row in self.ledger._journal]
        state["physical"]["journal"] = [canonical_value(row) for row in self.physical._journal]
        state["processed_credit_requests"] = {
            row.request_id: canonical_value(row) for row in self.finance._credit_history
        }
        state["history"] = [canonical_value(row) for row in self.history]
        state["event_history"] = [canonical_value(row) for row in self.event_history]
        state["cpi_history"] = list(self.cpi_history)
        return state

    def economic_checksum(self):
        return state_checksum(self._current_state(), self._archive_manifest())

    @money_context
    def monetary_metrics(self):
        metrics = {
            "private_deposits": sum(
                (self.ledger.balance(a.asset) for a in self.deposits.values()), ZERO
            ),
            "bank_reserves": sum(
                (self.ledger.balance(a.asset) for a in self.reserves.values()), ZERO
            ),
            "treasury_balance": self.ledger.balance(f"{self.government.id}:treasury"),
            "central_bank_liabilities": self.ledger.balance_sheet(self.central_bank.id)[
                "liabilities"
            ],
            "private_credit": sum(
                (self.ledger.balance(loan.asset_account) for loan in self.loans.values()), ZERO
            ),
            "household_credit": sum(
                (
                    self.ledger.balance(loan.asset_account)
                    for loan in self.loans.values()
                    if loan.purpose == "primary_needs"
                ),
                ZERO,
            ),
            "business_credit": sum(
                (
                    self.ledger.balance(loan.asset_account)
                    for loan in self.loans.values()
                    if loan.purpose in {"working_capital", "capacity_expansion"}
                ),
                ZERO,
            ),
            "public_debt_face": sum(
                (
                    bond.face_value
                    for bond in self.bonds.values()
                    if self.ledger.balance(bond.asset_account) > ZERO
                ),
                ZERO,
            ),
            "public_debt_carrying": sum(
                (self.ledger.balance(bond.liability_account) for bond in self.bonds.values()), ZERO
            ),
        }
        if self.config.real_economy and self.config.real_economy.expansion_demand_periods:
            metrics.update(self.investment_activity)
            metrics["investment_credit"] = sum(
                (
                    self.ledger.balance(loan.asset_account)
                    for loan in self.loans.values()
                    if loan.amortization is not None
                ),
                ZERO,
            )
        # D1 non modella banconote: la base monetaria è costituita dalle riserve.
        metrics["monetary_base"] = metrics["bank_reserves"]
        if hasattr(self, "finance"):
            metrics.update(
                central_bank_credit=sum(
                    (x.principal for x in self.finance.cb_loans.values() if x.status != "closed"),
                    ZERO,
                ),
                pledged_collateral=sum(
                    (
                        x.collateral_amount
                        for x in self.finance.cb_loans.values()
                        if x.status != "closed"
                    ),
                    ZERO,
                ),
                credit_rejections=sum(self.finance.rejections.values()),
                reserve_rate=self.finance.policy.reserve_rate,
                policy_rate=self.finance.policy.policy_rate,
                emergency_rate=self.finance.policy.emergency_rate,
            )
        if hasattr(self, "treasury"):
            metrics.update(self.treasury.flows)
            metrics.update(
                bond_auction_price=self.treasury.last_price,
                bond_auction_yield=(
                    money(Decimal(1) / self.treasury.last_price - 1)
                    if self.treasury.last_price
                    else None
                ),
                expected_bond_policy_rate=self.treasury.expected_policy_rate,
                sovereign_arrears=self.treasury.default_arrears,
                profit_tax_arrears=sum(self.treasury.tax_arrears.values(), ZERO),
                fiscal_deficit=(
                    self.treasury.flows["spending"]
                    + self.treasury.flows["bond_interest"]
                    - self.treasury.flows["labor_tax"]
                    - self.treasury.flows["profit_tax_accrued"]
                ),
                treasury_cash_change=(
                    self.ledger.balance(f"{self.government.id}:treasury")
                    - self.treasury.opening_balance
                ),
            )
        if hasattr(self, "equity"):
            metrics.update(self.equity.flows)
        if hasattr(self, "crisis"):
            metrics.update(self.crisis.flows)
        return metrics

    def metrics(self):
        return self.weekly_metrics.copy() if self.weekly_metrics else self.monetary_metrics()

    def snapshot(self, *, include_market_details=True):
        metrics = self.metrics()
        metrics.pop("step_unit", None)  # La cadenza è già presente nello snapshot.
        return Snapshot(
            schema_version=1,
            engine_version=__version__,
            run_id=self.run_id,
            step_unit=self.config.simulation.step_unit,
            week=self.week,
            state_version=self.state_version,
            status=self.status,
            checksum=self.economic_checksum(),
            checksum_version=CHECKSUM_VERSION,
            metrics=metrics,
            markets=(
                tuple(m.model_copy(deep=True) for m in self.market_results)
                if include_market_details
                else ()
            ),
            events=tuple(self.events) + ((f"error:{self.last_error}",) if self.last_error else ()),
            pending_commands=(),
        )

    def diagnostic_summary(self):
        self.validate()
        return canonical_value(
            {
                "snapshot": self.snapshot(),
                "counts": {
                    "people": len(self.people.ids),
                    "firms": len(self.firms.ids),
                    "extractive_firms": int(self.firms.column("extractive").sum()),
                    "banks": len(self.banks.ids),
                    "products": 11,
                },
                "balance_sheets": self.ledger.balance_sheets(),
                "ledger": self.ledger.to_dict(),
                "bonds": dict(self.bonds),
                "share_issues": dict(self.share_issues),
                "share_holdings": self.share_holdings,
                "equity_auctions": self.equity.last_results,
                "liquidations": self.crisis.liquidations,
                "resolved_banks": sorted(self.crisis.resolved_banks),
                "physical": self.physical.to_dict(),
                "phase_trace": self.phase_trace,
                "event_history": list(self.event_history),
                "limitations": [
                    "Profilo: " + self.config.execution.profile,
                    "Crisi e distribuzioni disponibili solo nel profilo complete_economy",
                    "Calibrazione proposta; non è il deliverable D1",
                ],
            }
        )

    def firm_diagnostics(self):
        """Vista finale per diagnosticare vincoli di cassa, lavoro e input nel run CLI."""
        rows = []
        for row, firm_id in enumerate(self.firms.ids):
            firm = int(firm_id)
            pid = int(self.firms.column("product_id")[row])
            rows.append(
                {
                    "id": firm,
                    "product": self.products[pid - 1].name,
                    "deposit": self.ledger.balance(self.deposits[firm].asset),
                    "equity": self.ledger.balance_sheet(firm)["equity"],
                    "offered_price": float(self.firms.column("offered_price")[row]),
                    "offered_wage": float(self.firms.column("offered_wage")[row]),
                    "observed_unit_cost": float(self.firms.column("observed_unit_cost")[row]),
                    "planned_workers": int(self.firms.column("planned_workers")[row]),
                    "paid_workers": int(self.paid_workers[row]),
                    "output": float(self.output[row]),
                    "target": float(self.production_targets[row]),
                    "inventory": {
                        p.name: self.physical.quantity(firm, p.id) for p in self.products
                    },
                    "installed_capital": self.physical.quantity(firm, 11, "installed_capital"),
                    "natural_reserve": self.physical.quantity(firm, pid, "natural_reserve"),
                }
            )
        return canonical_value(rows)
