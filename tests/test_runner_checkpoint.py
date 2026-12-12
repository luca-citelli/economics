import threading

import pytest

from economic_sim.checkpoint import load_checkpoint, save_checkpoint
from economic_sim.config import load_config
from economic_sim.contracts import PolicyPatch, RunnerCommand
from economic_sim.runner import CommandConflict, SimulationRunner
from economic_sim.simulation import Simulation


def command(command_id, type_, **values):
    return RunnerCommand(schema_version=1, command_id=command_id, type=type_, **values)


def small_simulation():
    return Simulation.from_config(load_config("configs/t05-investment.yaml"))


def test_batch_is_idempotent_and_serialized():
    runner = SimulationRunner(small_simulation(), autonomous=True)
    try:
        request = command("batch-2", "batch", steps=2)
        first = runner.command(request)
        assert runner.command(request) == first
        with pytest.raises(CommandConflict):
            runner.command(command("concurrent", "step"))
        assert runner.wait_paused(15)
        assert runner.snapshot().week == 2
        assert [row["week"] for row in runner.simulation.history] == [1, 2]
    finally:
        runner.close()


def test_pause_interrupts_batch_at_a_week_boundary():
    runner = SimulationRunner(small_simulation(), autonomous=True)
    started = threading.Event()
    original = runner.simulation.step

    def observed_step():
        started.set()
        return original()

    runner.simulation.step = observed_step
    try:
        runner.command(command("many", "batch", steps=20))
        assert started.wait(2)
        runner.command(command("pause", "pause"))
        assert runner.wait_paused(15)
        assert 1 <= runner.simulation.week < 20
        runner.simulation.validate()
    finally:
        runner.close()


def test_policy_is_assigned_to_first_available_boundary():
    runner = SimulationRunner(small_simulation(), autonomous=True)
    try:
        receipt = runner.command(
            command(
                "rate-1",
                "policy",
                submitted_at="test metadata",
                effective_week=1,
                patch=PolicyPatch(policy_rate=0.03),
            )
        )
        assert receipt.assigned_week == 1
        duplicate = runner.command(
            command(
                "rate-1",
                "policy",
                effective_week=50,
                patch=PolicyPatch(policy_rate=0.04),
            )
        )
        assert duplicate == receipt
        runner.command(command("one", "step"))
        assert runner.wait_paused(15)
        assert runner.simulation.finance.policy.policy_rate == 0.03
    finally:
        runner.close()


def test_checkpoint_continuation_has_same_economic_checksum(tmp_path):
    uninterrupted = small_simulation()
    uninterrupted.step()
    path = tmp_path / "checkpoint.json"
    save_checkpoint(uninterrupted, path)
    resumed = load_checkpoint(path)
    assert resumed.run_id != uninterrupted.run_id
    uninterrupted.step()
    resumed.step()
    assert resumed.economic_checksum() == uninterrupted.economic_checksum()


def test_worker_error_rolls_back_and_publishes_error():
    runner = SimulationRunner(small_simulation(), autonomous=True)
    original = runner.simulation.validate

    def broken_validate(*, full=True):
        if not full and runner.simulation.week == 1:
            raise RuntimeError("injected")
        return original(full=full)

    runner.simulation.validate = broken_validate
    before = runner.simulation.economic_checksum()
    try:
        runner.command(command("broken", "step"))
        assert runner.wait_paused(15)
        assert runner.simulation.status == "ERROR"
        assert runner.simulation.week == 0
        # Lo stato ERROR è runtime; lo stato economico/RNG è tornato esattamente al confine.
        assert runner.simulation.economic_checksum() == before
        assert runner.events_after()[0]["type"] == "error"
    finally:
        runner.close()
