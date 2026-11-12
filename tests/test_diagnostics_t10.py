import json
import os

import pytest

import economic_sim.simulation as engine
from economic_sim import Simulation
from scripts.t10_diagnostics import Observer, main, memory_bytes, scenario


def test_observer_preserves_economy_rng_journals_and_restores_functions():
    config = scenario("configs/t08-calibrated.yaml", 100, 42)
    reference, measured = Simulation.from_config(config), Simulation.from_config(config)
    original = engine.match_and_pay
    for _ in range(3):
        reference.step()
    with Observer(measured) as observer:
        for _ in range(3):
            measured.step()
            totals = observer.labor_report()["totals"]
            assert totals["paid"] == len(measured.employment)
            assert totals["employed_end_week"] == measured.metrics()["employed"]
        assert measured.economic_state() == reference.economic_state()
    assert engine.match_and_pay is original
    assert measured.economic_checksum() == reference.economic_checksum()


def test_bootstrap_funnel_explains_baseline_unemployment():
    sim = Simulation.from_config(scenario("configs/t08-calibrated.yaml", 1000, 42))
    with Observer(sim) as observer:
        sim.step()
        report = observer.labor_report()
    assert report["totals"]["configured"] == 393
    assert [report["totals"][key] for key in ("planned", "affordable", "matched", "paid")] == [
        375,
        375,
        375,
        375,
    ]
    energy = report["sectors"]["wholesale_energy"]
    assert energy["configured"] == 72
    assert energy["planned"] == 54
    assert sim.metrics()["unemployment_rate"] == 0.625


def test_funnel_distinguishes_matched_from_paid_when_settlement_fails(real_config):
    sim = Simulation.from_config(real_config)
    for bank, account in sim.reserves.items():
        sim.ledger.reserve(f"blocked:{bank}", account.asset, sim.ledger.available(account.asset))
    with Observer(sim) as observer:
        sim.step()
        report = observer.labor_report()
    totals = report["totals"]
    assert totals["matched"] > totals["paid"]
    assert totals["paid"] == sim.metrics()["employed"]
    assert totals["matched"] - totals["paid"] == sum(
        event.startswith("labor_suspended:") for event in sim.events
    )
    sim.validate()


def test_http_probe_real_server_and_supervision(tmp_path):
    output = tmp_path / "http"
    assert (
        main(
            [
                "--population",
                "100",
                "--weeks",
                "1",
                "--mode",
                "http",
                "--warmup",
                "1",
                "--max-seconds",
                "45",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    report = json.loads((output / "report.json").read_text())
    assert report["outcome"] == "COMPLETED"
    assert report["full_invariants"] == "verified"
    assert report["served_ui_bytes"] > 0
    supervisor = json.loads((output / "supervisor.json").read_text())
    assert supervisor["pid"] == report["pid"]
    if memory_bytes(os.getpid()) is not None:
        assert max(s["memory"]["peak"] for s in supervisor["samples"] if s["memory"]) > 10**7
    week = report["weeks"][0]
    assert week["week"] == 2
    assert len(report["warmup"]) == 1
    assert week["snapshot_bytes"] > 0
    assert week["http_read_seconds"]
    assert week["labor"]["totals"]["employed_end_week"] == week["metrics"]["employed"]
    with pytest.raises(FileExistsError):
        main(["--output", str(output)])


def test_supervisor_timeout_is_not_economic_failure(tmp_path):
    output = tmp_path / "timeout"
    assert main(["--max-seconds", "0.001", "--output", str(output)]) == 3
    result = json.loads((output / "supervisor.json").read_text())
    assert result["outcome"] == "TIME_LIMIT"


def test_supervisor_memory_limit_is_distinct(tmp_path):
    if memory_bytes(os.getpid()) is None:
        pytest.skip("Misura memoria non disponibile su questa piattaforma")
    output = tmp_path / "memory"
    assert main(["--max-memory-gib", "0.00001", "--output", str(output)]) == 3
    result = json.loads((output / "supervisor.json").read_text())
    assert result["outcome"] == "MEMORY_LIMIT"
