"""Verifiche del percorso impresa, banca, mercato e installazione."""

import pytest

from economic_sim import Simulation
from economic_sim.checkpoint import load_checkpoint, save_checkpoint
from economic_sim.config import load_config
from economic_sim.markets.capital import (
    capital_price,
    investment_cash,
    plan_investment,
    record_capacity_pressure,
)
from economic_sim.money import ZERO, money


@pytest.fixture
def sim():
    sim = Simulation.from_config(load_config("configs/t16-calibrated.yaml"))
    sim.step()
    return sim


def test_replacement_and_persistent_expansion_are_distinct(sim):
    firm, row = int(sim.firms.ids[0]), 0
    orders = sim.firms.column("previous_orders").copy()
    unfilled = sim.firms.column("previous_unfilled").copy()
    orders[row] = 2 * sim.opening_capacity[row]
    unfilled[row] = sim.opening_capacity[row]
    sim.firms.replace_column("previous_orders", orders)
    sim.firms.replace_column("previous_unfilled", unfilled)
    sim.output[row] = sim.opening_capacity[row]
    prior = [
        market.model_copy(update={"residual_supply": 10_000.0})
        if market.market_id in {"wholesale_energy", "materials"}
        else market
        for market in sim.market_results
    ]
    sim.expansion_streak[:] = 0
    for _ in range(2):
        record_capacity_pressure(sim)
    plan_investment(sim, prior)
    assert sim.investment_targets[row] == sim.replacement_targets[row] > 0
    assert firm not in sim.expansion_projects

    record_capacity_pressure(sim)
    plan_investment(sim, prior)
    assert sim.investment_targets[row] > sim.replacement_targets[row]
    assert sim.expansion_projects[firm] > ZERO

    scarce = [
        m.model_copy(update={"residual_supply": 0.0}) if m.market_id == "materials" else m
        for m in prior
    ]
    plan_investment(sim, scarce)
    assert sim.investment_targets[row] == sim.replacement_targets[row]
    sim.output[row] = sim.opening_capacity[row] * 0.8
    record_capacity_pressure(sim)
    assert sim.expansion_streak[row] == 0


def test_delivered_expansion_uses_term_loan_and_replays_through_installation(sim, tmp_path):
    row = 0
    firm = int(sim.firms.ids[row])
    sim.expansion_streak[row] = 3
    orders = sim.firms.column("previous_orders").copy()
    orders[row] = 2 * sim.opening_capacity[row]
    sim.firms.replace_column("previous_orders", orders)
    sim.market_results = [
        market.model_copy(update={"residual_supply": 10_000.0})
        if market.market_id in {"wholesale_energy", "materials"}
        else market
        for market in sim.market_results
    ]
    original_auction = sim.equity.run

    def limit_cash_after_auction():
        original_auction()
        assert firm in sim.expansion_projects
        # In questa prova la cassa eccedente copre la sostituzione.
        replacement = money(str(sim.replacement_targets[row] * float(capital_price(sim)))) + money(
            1
        )
        account = sim.deposits[firm].asset
        held = investment_cash(sim, row) - replacement
        assert held > ZERO
        sim.ledger.reserve("test:firm-funds-held", account, held)

    sim.equity.run = limit_cash_after_auction
    metrics = sim.step()
    sim.equity.run = original_auction
    sim.ledger.release("test:firm-funds-held")
    loan_id = f"expansion:{sim.week}:{firm}"
    loan = sim.loans[loan_id]
    principal = sim.ledger.balance(loan.debt_account)
    assert loan.amortization.maturity_week == sim.week + 24
    assert principal > ZERO
    assert metrics["investment_credit"] >= principal
    installed = sim.physical.quantity(firm, 11, "installed_capital")
    pending = sim.physical.quantity(firm, 11, "pending_capital")
    assert pending > sim.replacement_targets[row]
    assert metrics["expansion_capital_purchased"] > 0

    path = tmp_path / "expansion.json"
    save_checkpoint(sim, path)
    restored, _ = load_checkpoint(path)
    sim.step()
    restored.step()
    assert restored.economic_checksum() == sim.economic_checksum()
    assert sim.ledger.balance(loan.debt_account) < principal
    assert sim.opening_capacity[row] == pytest.approx(
        (installed + pending) * sim.products[0].capacity_per_capital
    )
    sim.validate()


def test_unpaid_zero_interest_installment_persists_and_can_be_cured(sim):
    firm = int(sim.firms.ids[0])
    banks = sim.config.banks.model_copy(update={"arrears_grace_weeks": 3})
    sim.config = sim.config.model_copy(update={"banks": banks})
    denied = sim.finance.request_credit(
        "test:installment-coverage",
        firm,
        240,
        annual_income=12_000,
        purpose="capacity_expansion",
        project_cash_flow=money(1),
    )
    assert denied.reason == "installment_coverage"
    loan = sim.finance.request_credit(
        "test:investment",
        firm,
        240,
        annual_income=12_000,
        purpose="capacity_expansion",
        project_cash_flow=money(1_000),
    )
    assert loan.status == "approved"
    sim._loans[loan.request_id] = sim.loans[loan.request_id].model_copy(update={"annual_rate": 0.0})
    account = sim.deposits[firm].asset
    sim.ledger.reserve("test:cash-locked", account, sim.ledger.available(account))
    sim.week += 1
    sim.finance.service_installment(loan.request_id)
    sim.crisis.run()
    unpaid = sim.loans[loan.request_id]
    assert unpaid.arrears == ZERO  # Interessi scaduti
    assert unpaid.principal_due(sim.ledger.balance(unpaid.debt_account), sim.week) == money(10)
    assert unpaid.status == "arrears" and unpaid.arrears_weeks == 1
    sim.ledger.release("test:cash-locked")
    sim.crisis.run()
    paid = sim.loans[loan.request_id]
    assert paid.status == "performing" and paid.arrears_weeks == 0
    assert sim.ledger.balance(paid.debt_account) == money(230)
    sim.week = paid.amortization.maturity_week
    sim.finance.service_installment(loan.request_id)
    assert sim.loans[loan.request_id].status == "closed"
    assert sim.ledger.balance(paid.debt_account) == ZERO
    sim.ledger.validate()
