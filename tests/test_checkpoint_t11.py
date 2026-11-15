import json
from hashlib import sha256

import pytest

from economic_sim import Simulation
from economic_sim.checkpoint import load_checkpoint, migrate_checkpoint, save_checkpoint
from economic_sim.cli import main
from economic_sim.config import load_config
from economic_sim.contracts import PolicyPatch
from economic_sim.runner import Command, Runner
from economic_sim.serialization import canonical_value


def reference_checksum(value):
    return sha256(
        json.dumps(
            value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    ).hexdigest()


def reference_manifest(sim):
    state = sim.economic_state()
    credit = state["processed_credit_requests"]
    streams = {
        "ledger": state["ledger"]["journal"],
        "physical": state["physical"]["journal"],
        "credit_requests": [credit[key] for key in sim.finance.processed_requests],
        "metrics": state["history"],
        "events": state["event_history"],
        "cpi": state["cpi_history"],
    }
    result = {}
    for name, rows in streams.items():
        digest = sha256(("economic-sim/archive/v1/" + name).encode()).digest()
        for row in rows:
            encoded = json.dumps(
                row, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
            block = sha256()
            block.update(digest)
            block.update(len(encoded).to_bytes(8, byteorder="big"))
            block.update(encoded)
            digest = block.digest()
        result[name] = {"count": len(rows), "digest": digest.hex()}
    return {"version": 1, "streams": result}


def test_incremental_history_matches_independent_reconstruction(real_sim):
    sim = real_sim
    assert sim._archive_manifest() == reference_manifest(sim)
    for _ in range(3):
        sim.step()
        assert sim._archive_manifest() == reference_manifest(sim)


def test_snapshot_does_not_read_confirmed_history(real_sim, monkeypatch):
    real_sim.step()
    expected = real_sim.economic_checksum()

    class LengthOnly(list):
        def __iter__(self):
            pytest.fail("Lo snapshot itera un registro storico confermato")

        def __getitem__(self, key):
            pytest.fail("Lo snapshot legge un record storico confermato")

    for owner, name in (
        (real_sim.ledger, "_journal"),
        (real_sim.physical, "_journal"),
        (real_sim.finance, "_credit_history"),
        (real_sim, "history"),
        (real_sim, "event_history"),
        (real_sim, "cpi_history"),
    ):
        monkeypatch.setattr(owner, name, LengthOnly(getattr(owner, name)))
    snapshot = real_sim.snapshot()
    assert snapshot.checksum_version == 2
    assert snapshot.checksum == expected


@pytest.mark.parametrize("point", ["after_trade", "after_fingerprints"])
def test_rollback_restores_records_and_fingerprints(monkeypatch, point):
    sim = Simulation.from_config(load_config("configs/t05-crisis.yaml"))
    borrower = int(sim.people.ids[0])
    sim.finance.request_credit("richiesta-iniziale", borrower, "10", annual_income="0")
    sim.step()
    before = sim.economic_state()
    archive = sim._archive_manifest()
    checksum = sim.economic_checksum()
    assert archive["streams"]["credit_requests"]["count"] > 0
    equity_run = sim.equity.run

    def request_after_trade():
        assert len(sim.ledger._journal) > archive["streams"]["ledger"]["count"]
        assert len(sim.physical._journal) > archive["streams"]["physical"]["count"]
        sim.finance.request_credit("richiesta-da-annullare", borrower, "10", annual_income="0")
        assert "richiesta-da-annullare" in sim.finance.processed_requests
        if point == "after_trade":
            raise RuntimeError("errore T11 iniettato")
        equity_run()

    def fail_after_fingerprints():
        assert sim._history_fingerprints["metrics"].count == 2
        sql = "SELECT max(stop) FROM blocks WHERE stream='metrics'"
        assert sim._archive.writer.execute(sql).fetchone()[0] == 2
        assert sim._archive.reader.execute(sql).fetchone()[0] == 1
        raise RuntimeError("errore T11 iniettato")

    with monkeypatch.context() as changes:
        changes.setattr(sim.equity, "run", request_after_trade)
        with pytest.raises(RuntimeError, match="errore T11 iniettato"):
            sim.step(
                prepare_commit=fail_after_fingerprints if point == "after_fingerprints" else None
            )

    assert sim.status == "ERROR" and sim.week == 1
    assert sim.economic_state() == before
    assert sim._archive_manifest() == archive
    assert sim._archive_manifest() == reference_manifest(sim)
    assert sim.economic_checksum() == checksum
    sim.validate()


@pytest.fixture(scope="module")
def checkpoint_data(tmp_path_factory):
    sim = Simulation.from_config(load_config("configs/t05-crisis.yaml"))
    sim.step()
    sim.step()
    path = tmp_path_factory.mktemp("t11") / "v2.json"
    save_checkpoint(sim, path, version=2)
    return path.read_text(encoding="utf-8")


def write_checkpoint(path, data, *, rehash=True):
    if rehash:
        data["checksum"] = reference_checksum({k: v for k, v in data.items() if k != "checksum"})
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


@pytest.mark.parametrize(
    "edit", ["metadata", "state", "movement", "order", "omission", "version", "duplicate"]
)
def test_checkpoint_checks_integrity_at_each_level(tmp_path, checkpoint_data, edit):
    path = tmp_path / "altered.json"
    data = json.loads(checkpoint_data)
    records = data["archive"]["records"]
    if edit == "metadata":
        data["runtime"]["server_sequence"] = 50
    elif edit == "state":
        data["state"]["week"] += 1
    elif edit == "movement":
        records["ledger"][1]["reason"] = "causale alterata"
    elif edit == "order":
        records["physical"][0], records["physical"][1] = (
            records["physical"][1],
            records["physical"][0],
        )
    elif edit == "omission":
        records["events"].pop()
    elif edit == "version":
        data["checksum_version"] = 999
    write_checkpoint(path, data, rehash=edit != "metadata")
    if edit == "duplicate":
        contents = path.read_text(encoding="utf-8")
        path.write_text('{"checkpoint_version": 2, ' + contents[1:], encoding="utf-8")
    message = {
        "metadata": "Checksum checkpoint",
        "state": "Checksum economico",
        "version": "Versione checksum",
        "duplicate": "Chiave JSON duplicata",
    }.get(edit, "registri storici")
    with pytest.raises(ValueError, match=message):
        load_checkpoint(path)


def test_save_rejects_changed_confirmed_records_without_replacing_file(real_sim, tmp_path):
    real_sim.step()
    path = tmp_path / "saved.json"
    save_checkpoint(real_sim, path)
    original = path.read_bytes()
    archive = real_sim._archive
    with archive.writer:
        archive.writer.execute(
            "UPDATE blocks SET records=? WHERE stream='events' AND start=0",
            (json.dumps([{"week": 1, "events": []}]),),
        )
    with pytest.raises(ValueError, match="registri storici"):
        save_checkpoint(real_sim, path)
    assert path.read_bytes() == original


def test_config_order_survives_sorted_json(real_sim, tmp_path):
    sim = real_sim
    capital = sim.products[-1]
    recipes = {p.id: list(p.recipe) for p in sim.products}
    assert list(capital.recipe) != sorted(capital.recipe)
    path = tmp_path / "sorted.json"
    save_checkpoint(sim, path, version=2)
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
    restored, _ = load_checkpoint(path)
    assert recipes == {p.id: list(p.recipe) for p in restored.products}
    sim.step()
    restored.step()
    assert sim.economic_state() == restored.economic_state()


def legacy_payload(runner):
    sim = runner.sim
    state = sim.economic_state()
    state["engine_version"] = "0.7.0"
    return canonical_value(
        {
            "checkpoint_version": 1,
            "engine_version": "0.7.0",
            "layout_version": 2,
            "economic_checksum": reference_checksum(state),
            "state": state,
            "config_ordered": sim.config.model_dump(mode="json"),
            "orders": {
                **sim._iteration_order(),
                "processed_credit_requests": list(sim.finance.processed_requests),
            },
            "runtime": {
                "commands": list(runner._commands.values()),
                "server_sequence": runner._command_sequence,
                "policies": runner._policies,
                "orders": runner._orders,
            },
        }
    )


def test_v1_migration_is_explicit_and_preserves_commands(tmp_path):
    sim = Simulation.from_config(load_config("configs/t05-crisis.yaml"))
    sim.step()
    runner = Runner(sim)
    policy = Command(
        "rate",
        "policy",
        submitted_at="t11",
        effective_week=2,
        patch=PolicyPatch(policy_rate=0.04),
    )
    try:
        receipt = runner.command(policy)
        runner.command(Command("bonds", "bond_purchase", budget="100", max_price="0.9"))
        legacy = legacy_payload(runner)
    finally:
        runner.close()

    source = tmp_path / "v1.json"
    destination = tmp_path / "v2.json"
    write_checkpoint(source, legacy)
    original = source.read_bytes()
    with pytest.raises(ValueError, match="migrate-checkpoint"):
        load_checkpoint(source)
    assert main(["migrate-checkpoint", str(source), str(destination)]) == 0
    upgraded, runtime = load_checkpoint(destination)
    assert upgraded.economic_state() == sim.economic_state()
    assert runtime == legacy["runtime"]
    resumed_runner = Runner(upgraded, runtime=runtime)
    try:
        assert resumed_runner.command(policy) == receipt
        assert len(resumed_runner.snapshot()["pending_commands"]) == 2
    finally:
        resumed_runner.close()

    converted = destination.read_bytes()
    for existing in (source, destination):
        assert main(["migrate-checkpoint", str(source), str(existing)]) == 2
    assert source.read_bytes() == original
    assert destination.read_bytes() == converted


def test_migration_checks_original_economic_checksum(tmp_path, real_sim):
    runner = Runner(real_sim)
    try:
        legacy = legacy_payload(runner)
    finally:
        runner.close()
    source = tmp_path / "v1-altered.json"
    destination = tmp_path / "v2.json"
    legacy["state"]["week"] = 1
    write_checkpoint(source, legacy)
    with pytest.raises(ValueError, match="Checksum economico"):
        migrate_checkpoint(source, destination)
    assert not destination.exists()


def test_migration_does_not_overwrite_destination_created_during_conversion(
    tmp_path, real_sim, monkeypatch
):
    from economic_sim import checkpoint

    runner = Runner(real_sim)
    try:
        legacy = legacy_payload(runner)
    finally:
        runner.close()
    source = tmp_path / "v1.json"
    destination = tmp_path / "v2.json"
    write_checkpoint(source, legacy)
    restore = checkpoint._restore_state

    def competing_writer(*args, **kwargs):
        destination.write_bytes(b"competing save")
        return restore(*args, **kwargs)

    monkeypatch.setattr(checkpoint, "_restore_state", competing_writer)
    with pytest.raises(FileExistsError):
        migrate_checkpoint(source, destination)
    assert destination.read_bytes() == b"competing save"
    assert set(tmp_path.iterdir()) == {source, destination}
