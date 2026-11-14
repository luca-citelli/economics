import json
from decimal import Decimal

import pytest

from economic_sim import Simulation
from economic_sim.checkpoint import load_checkpoint, save_checkpoint
from economic_sim.config import Config, load_config
from economic_sim.finance import period_rate
from economic_sim.history import state_checksum
from economic_sim.money import money
from economic_sim.serialization import json_checksum


def test_monthly_calibration_and_interest():
    path = "configs/t08-calibrated.yaml"
    weekly = load_config(path, step_unit="week")
    monthly = load_config(path)
    assert monthly.simulation.steps_per_year == 12
    assert monthly.opening.offered_wage == money(520)
    assert monthly.government.weekly_budget_per_person == money(65)
    assert monthly.real_economy.contract_review_weeks == 3
    assert monthly.banks.arrears_grace_weeks == 1
    food = monthly.catalog.products[0]
    weekly_food = weekly.catalog.products[0]
    assert food.need_mean * 12 == pytest.approx(weekly_food.need_mean * 52)
    assert food.productivity * 12 == pytest.approx(weekly_food.productivity * 52)
    assert (1 - food.depreciation) ** 12 == pytest.approx((1 - weekly_food.depreciation) ** 52)
    assert food.initial_capital == weekly_food.initial_capital
    assert food.opening_price == weekly_food.opening_price
    assert (1 + period_rate(0.08, 12)) ** 12 == pytest.approx(Decimal("1.08"))

    data = monthly.model_dump()
    data["simulation"]["initial_population"] = 120
    sim = Simulation.from_config(Config.model_validate(data))
    person = int(sim.people.ids[0])
    deposit = sim.deposits[person]
    balance = sim.ledger.balance(deposit.asset)
    rate = sim.finance.policy.reserve_rate * sim.config.banks.deposit_rate_pass_through
    sim.week = 1
    sim.finance.service()
    assert sim.ledger.balance(deposit.asset) == balance + money(balance * period_rate(rate, 12))
    assert all(bond.maturity_week == 12 for bond in sim.bonds.values())


def test_monthly_year_boundary_and_checkpoint_replay(tmp_path):
    config = load_config("configs/t08-calibrated.yaml")
    data = config.model_dump()
    data["simulation"]["initial_population"] = 120
    sim = Simulation.from_config(Config.model_validate(data))
    for _ in range(11):
        row = sim.step()
        assert row["inflation_annual"] is None
        assert row["public_debt_to_gdp_12m"] is None
    path = tmp_path / "monthly.json"
    save_checkpoint(sim, path)
    resumed, _ = load_checkpoint(path)
    assert resumed.config == sim.config
    assert resumed.economic_checksum() == sim.economic_checksum()
    assert resumed.ledger.balance_sheets() == sim.ledger.balance_sheets()
    assert resumed.treasury.profit_snapshot() == sim.treasury.profit_snapshot()
    first, second = sim.step(), resumed.step()
    assert first == second
    assert first["week"] == sim.week == 12 and first["step_unit"] == "month"
    assert first["inflation_annual"] == pytest.approx(first["cpi"] / 100 - 1)
    gdp = sum(money(row["gdp_production"]) for row in sim.history)
    assert first["public_debt_to_gdp_12m"] == pytest.approx(float(first["public_debt_face"] / gdp))
    assert first["inflation_monthly_annualized"] == pytest.approx(
        (1 + first["inflation_monthly"]) ** 12 - 1
    )
    assert first["bond_repaid"] > 0
    sim.validate()
    resumed.validate()
    assert resumed.economic_state() == sim.economic_state()
    for name, run in (("direct", sim), ("resumed", resumed)):
        run.export_csv(tmp_path / f"{name}.csv")
    assert (tmp_path / "direct.csv").read_bytes() == (tmp_path / "resumed.csv").read_bytes()


def test_previous_v2_checkpoint_keeps_weekly_time(real_sim, tmp_path):
    real_sim.step()
    path = tmp_path / "weekly-v2.json"
    save_checkpoint(real_sim, path, version=2)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["engine_version"] = data["state"]["engine_version"] = "0.8.0"
    manifest = {key: data["archive"][key] for key in ("version", "streams")}
    data["economic_checksum"] = state_checksum(data["state"], manifest)
    del data["checksum"]
    data["checksum"] = json_checksum(data)
    path.write_text(json.dumps(data), encoding="utf-8")
    resumed, _ = load_checkpoint(path)
    assert resumed.config.simulation.step_unit == "week"
    assert resumed.snapshot().step_unit == "week"
    resumed.step()
    real_sim.step()
    assert resumed.economic_state() == real_sim.economic_state()
