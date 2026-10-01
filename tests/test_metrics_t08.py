"""Controlli T08 su definizioni statistiche e controparti del ledger."""

from decimal import Decimal

import numpy as np
import pytest

from economic_sim.config import load_config
from economic_sim.metrics.weekly import _gini_nonnegative
from economic_sim.simulation import Simulation


def test_gini_only_for_nonnegative_income_with_positive_total():
    assert _gini_nonnegative([0, 0, 10, 10]) == pytest.approx(0.5)
    assert _gini_nonnegative([0, 0]) is None
    assert _gini_nonnegative([-1, 2]) is None


def test_weekly_income_saving_and_concentration_use_executed_flows():
    config = load_config("configs/t05-investment.yaml")
    sim = Simulation.from_config(config)
    row = sim.step()
    assert row["flow_saving"] == row["household_disposable_income"] - row["consumption"]
    assert row["wage_income"] == row["wages_gross"]
    assert row["household_disposable_income"] == (
        row["wage_income"]
        + row["deposit_interest_income"]
        + row["dividend_income"]
        - row["labor_tax"]
    )
    assert row["household_deposits"] <= row["private_deposits"]
    assert row["income_gross_mean"] >= row["income_mean"]
    assert row["income_gross_median"] >= row["income_median"]
    assert row["household_wealth_top10_share"] is not None
    assert row["credit_rejections_weekly"] == sum(
        value
        for key, value in row.items()
        if key.startswith("credit_rejections_")
        and key.endswith("_weekly")
        and key != "credit_rejections_weekly"
    )
    assert row["monetary_base"] == row["bank_reserves"]
    assert row["public_debt_to_gdp_52w"] is None
    assert row["gdp_discrepancy"] == Decimal("0.000000")
    assert row["inflation_weekly_annualized"] == pytest.approx(
        (1 + row["inflation_weekly"]) ** 52 - 1
    )
    for product in config.catalog.products:
        hhi = row[f"{product.name}.hhi_revenue"]
        if row[f"{product.name}.trades"]:
            assert hhi is not None and 0 < hhi <= 1
        else:
            assert hhi is None


def test_ledger_hold_index_preserves_available_balance():
    sim = Simulation.from_config(load_config("configs/t05-investment.yaml"))
    account = sim.deposits[int(sim.people.ids[0])].asset
    opening = sim.ledger.available(account)
    sim.ledger.reserve("t08-a", account, Decimal("1.000000"))
    sim.ledger.reserve("t08-b", account, Decimal("2.000000"))
    assert sim.ledger.available(account) == opening - Decimal("3.000000")
    sim.ledger.validate(full=False)
    sim.ledger.rebuild_held_totals()
    assert sim.ledger.available(account) == opening - Decimal("3.000000")
    sim.ledger.release("t08-a")
    sim.ledger.release("t08-b")
    assert sim.ledger.available(account) == opening
    sim.ledger.validate(full=False)


def test_cpi_reflects_supplier_quality_mix_without_hedonic_adjustment():
    config = load_config("configs/t05-investment.yaml")
    cheap = Simulation.from_config(config)
    quality_choice = Simulation.from_config(config)
    for sim in (cheap, quality_choice):
        mask = np.flatnonzero(sim.firms.column("product_id") == 1)
        prices = sim.firms.column("offered_price").copy()
        prices[mask] = [2.0, 3.0]
        sim.firms.replace_column("offered_price", prices)
    mask = np.flatnonzero(quality_choice.firms.column("product_id") == 1)
    qualities = quality_choice.firms.column("quality").copy()
    qualities[mask] = [1.0, 100.0]
    quality_choice.firms.replace_column("quality", qualities)
    observed = cheap.step()
    mixed = quality_choice.step()
    assert mixed["food.quality_sold_mean"] > observed["food.quality_sold_mean"]
    assert mixed["food.transacted_price"] > observed["food.transacted_price"]
    assert mixed["cpi"] > observed["cpi"]
