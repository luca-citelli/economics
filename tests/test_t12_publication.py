import csv
import io
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from economic_sim import Simulation
from economic_sim.api import create_app
from economic_sim.config import load_config
from economic_sim.publication import Publication
from economic_sim.runner import Command, Runner
from economic_sim.serialization import canonical_value


def test_http_responsive_and_consistent_during_publication(monkeypatch):
    app = create_app()
    with TestClient(app) as client, ThreadPoolExecutor(max_workers=1) as callers:
        created = client.post(
            "/api/runs",
            json={
                "schema_version": 1,
                "config_path": "configs/t08-calibrated.yaml",
                "initial_population": 120,
            },
        ).json()
        run_id = created["run_id"]
        base = f"/api/runs/{run_id}"
        runner = app.state.service.current(run_id)
        agent_id = int(runner.sim.people.ids[0])
        preparing = threading.Event()
        release = threading.Event()
        original = Publication.prepare

        def hold_publication(sim, previous):
            if sim.week == 2:
                preparing.set()
                assert release.wait(15), "Pubblicazione non sbloccata"
            return original(sim, previous)

        def send(command_id, command_type, **args):
            result = client.post(
                base + "/commands",
                json={"schema_version": 1, "command_id": command_id, "type": command_type, **args},
            )
            result.raise_for_status()
            return result.json()

        def published(month):
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                version = runner.snapshot()
                if version["week"] >= month or version["status"] == "ERROR":
                    return version
                runner.wait_event(version["sequence_number"], 0.2)
            pytest.fail(f"Mese {month} non pubblicato")

        monkeypatch.setattr(Publication, "prepare", staticmethod(hold_publication))
        send("speed", "speed", max_speed=True)
        send("first", "step")
        assert published(1)["status"] == "PAUSED"
        previous_agent = runner.agent(agent_id, limit=2)
        send("batch", "batch", steps=5)

        def read_and_pause():
            assert preparing.wait(10)
            snapshot = client.get(base + "/snapshot").json()
            assert snapshot["status"] == "STEPPING"
            market = client.get(
                base + "/markets/food?state_version=1&trade_limit=2&include_offers=false"
            ).json()
            agent = client.get(f"{base}/agents/{agent_id}?limit=2&state_version=1").json()
            metrics = client.get(base + "/metrics?from_week=1&to_week=3").json()
            events = client.get(base + "/event-history?from_week=1&to_week=3").json()
            assert all(
                view["state_version"] == view["week"] == 1 and view["step_unit"] == "month"
                for view in (snapshot, market, agent, metrics, events)
            )
            assert len(metrics["rows"]) == len(events["rows"]) == 1
            assert len(market["market"]["trades"]) == 2
            food = next(row for row in snapshot["markets"] if row["market_id"] == "food")
            assert market["trade_count"] == food["trade_count"]
            assert "trades" not in food
            assert market["market"]["offers"] == []
            assert all(row["week"] <= 1 for row in agent["transactions"])
            assert agent["balance_sheet"] == previous_agent["balance_sheet"]
            assert agent["deposit"] == previous_agent["deposit"]
            late = send("policy", "policy", submitted_at="test", patch={"policy_rate": 0.03})
            assert late["effective_week"] == 3
            assert send("pause", "pause")["status"] == "PAUSING"
            assert client.get(base + "/snapshot").json()["week"] == 1

        assert preparing.wait(10)
        during_preparation = time.perf_counter()
        try:
            callers.submit(read_and_pause).result(timeout=10)
        finally:
            held_for = time.perf_counter() - during_preparation
            release.set()
        snapshot = published(2)
        assert snapshot["status"] == "PAUSED"
        assert 1 / snapshot["runner"]["effective_steps_per_second"] >= held_for
        assert snapshot["central_bank_controls"]["policy_rate"] == 0.02
        assert snapshot["pending_commands"][0]["effective_week"] == 3
        assert client.get(base + "/markets/food?state_version=1").status_code == 409
        assert client.get(f"{base}/agents/{agent_id}?state_version=1").status_code == 409

        send("last", "step")
        snapshot = published(3)
        assert snapshot["status"] == "PAUSED"
        assert snapshot["central_bank_controls"]["policy_rate"] == 0.03
        assert not snapshot["pending_commands"]
        metrics = client.get(base + "/metrics?from_week=2&to_week=3").json()
        events = client.get(base + "/event-history?from_week=2&to_week=3").json()
        assert [row["week"] for row in metrics["rows"]] == [2, 3]
        assert [row["week"] for row in events["rows"]] == [2, 3]
        exported = list(csv.DictReader(io.StringIO(client.get(base + "/export/metrics.csv").text)))
        assert [row["week"] for row in exported] == ["1", "2", "3"]
        assert {row["step_unit"] for row in exported} == {"month"}
        agent = runner.agent(agent_id, offset=10, limit=8)
        posted = [
            tx
            for tx in runner.sim.ledger._journal
            if any(
                runner.sim.ledger.accounts[p.account_id].entity_id == agent_id for p in tx.postings
            )
        ]
        assert agent["transactions"] == canonical_value(posted[::-1][10:18])
        sheets = runner.sim.ledger.balance_sheets()
        assert agent["balance_sheet"] == canonical_value(sheets[agent_id])
        agent["columns"]["needs"].clear()
        agent["balance_sheet"].clear()
        reread = runner.agent(agent_id)
        assert reread["columns"]["needs"]
        assert reread["balance_sheet"] == canonical_value(sheets[agent_id])


def test_publication_failure_rolls_back_economy_and_history(monkeypatch):
    sim = Simulation.from_config(load_config("configs/t05-investment.yaml", step_unit="month"))
    runner = Runner(sim)
    before = runner.snapshot()

    def fail(*_args):
        raise RuntimeError("errore preparazione")

    monkeypatch.setattr(Publication, "prepare", staticmethod(fail))
    try:
        runner.command(Command("one", "step"))
        after = runner.wait_event(before["sequence_number"] + 1, timeout=10)
        assert after["status"] == "ERROR"
        assert after["checksum"] == before["checksum"] == sim.economic_checksum()
        assert after["week"] == sim.week == 0
        assert runner.metrics() == runner.event_history() == []
        assert "errore preparazione" in after["runner"]["error"]
        sim.validate()
    finally:
        runner.close()


@pytest.mark.parametrize("connected", [True, False])
def test_fast_runner_observes_last_websocket_disconnect(connected):
    app = create_app()
    with TestClient(app) as client:
        snapshot = client.post(
            "/api/runs",
            json={
                "schema_version": 1,
                "config_path": "configs/t08-calibrated.yaml",
                "initial_population": 120,
            },
        ).json()
        run_id = snapshot["run_id"]
        runner = app.state.service.current(run_id)
        if connected:
            runner.connect()
        base = f"/api/runs/{run_id}"
        with client.websocket_connect(base + "/events") as socket:
            assert socket.receive_json()["run_id"] == run_id
            for kind, extra in (("speed", {"max_speed": True}), ("run", {})):
                response = client.post(
                    base + "/commands",
                    json={
                        "schema_version": 1,
                        "command_id": kind,
                        "type": kind,
                        **extra,
                    },
                )
                response.raise_for_status()
        with runner._condition:
            assert runner._condition.wait_for(lambda: runner.clients == int(connected), 10)
        if connected:
            assert runner.snapshot()["status"] == "RUNNING"
            runner.disconnect()
        with runner._condition:
            assert runner._condition.wait_for(lambda: runner._mode == "PAUSED", 10)
