import csv
import io
import json
import shutil
import sqlite3
from contextlib import closing
from hashlib import sha256

import pytest

from economic_sim import Simulation
from economic_sim.accounting.ledger import AccountingError
from economic_sim.archive import ArchiveStream, HistoryArchive
from economic_sim.checkpoint import load_checkpoint, save_checkpoint
from economic_sim.config import Config, load_config
from economic_sim.runner import Command, Runner
from economic_sim.serialization import canonical_value


@pytest.fixture
def config():
    raw = load_config("configs/t08-calibrated.yaml").model_dump()
    raw["simulation"]["initial_population"] = 120
    return Config.model_validate(raw)


def test_missing_period_uses_one_read_per_prefix_and_stream():
    with closing(HistoryArchive()) as archive:
        physical = ArchiveStream(archive, "physical", dict)
        ledger = ArchiveStream(archive, "ledger", dict)
        physical.extend({"transaction_id": key} for key in ("w10:old", "w1", "w1;", "custom"))
        ledger.append({"id": "w1:0", "postings": []})
        with archive.stage({"physical": physical, "ledger": ledger}, {}, {}):
            pass

        reads = []
        archive.reader.set_trace_callback(reads.append)
        for prefix in ("deposit-interest:1:", "bond:interest:1:", "w1:"):
            for i in range(100):
                assert not physical.has_id(f"{prefix}{i}")
        assert len(reads) == 3
        assert ledger.has_id("w1:0")
        assert not ledger.has_id("w1:1")
        assert physical.has_id("w10:old")
        assert physical.has_id("w1")
        assert physical.has_id("custom")
        assert not physical.has_id("other")


def test_missing_prefix_survives_rollback_and_expires_on_commit():
    with closing(HistoryArchive()) as archive:
        rows = ArchiveStream(archive, "physical", dict)
        streams = {"physical": rows}
        rows.append({"transaction_id": "w1:a"})
        with archive.stage(streams, {}, {}) as marks:
            pass
        assert not rows.has_id("w2:a")
        rows.append({"transaction_id": "w2:a"})
        with pytest.raises(RuntimeError, match="abort"), archive.stage(streams, {}, marks):
            raise RuntimeError("abort")
        assert archive.id_offset("physical", "w2:a") is None
        assert not rows.has_id("w2:a")
        with archive.stage(streams, {}, marks):
            pass
        assert rows.has_id("w2:a")
        assert not rows.has_id("w2:b")


def test_reject_period_duplicates_pending_committed_and_restored(real_sim, tmp_path):
    def reject_duplicates(sim):
        tx = next(t for t in sim.ledger._journal if t.id.startswith("w1:"))
        entry = next(e for e in sim.physical._journal if e.transaction_id.startswith("w1:"))
        with pytest.raises(AccountingError, match="duplicato"):
            sim.ledger.post(tx)
        with pytest.raises(ValueError, match="duplicata"):
            sim.physical.prepare((entry,))

    real_sim.step(prepare_commit=lambda: reject_duplicates(real_sim))
    reject_duplicates(real_sim)
    target = tmp_path / "ids.json"
    save_checkpoint(real_sim, target)
    restored, _ = load_checkpoint(target)
    reject_duplicates(restored)
    assert restored.economic_checksum() == real_sim.economic_checksum()


def test_portable_replay_agent_index_and_complete_csv(config, tmp_path):
    sim = Simulation.from_config(config)
    for _ in range(2):
        sim.step()
    agent = int(sim.people.ids[0])
    file = tmp_path / "source.json"
    runner = Runner(sim)
    try:
        rows = [
            tx for tx in sim.ledger._journal
            if any(sim.ledger.accounts[p.account_id].entity_id == agent for p in tx.postings)
        ]
        page = runner.agent(agent, offset=2, limit=3)
        assert page["total_transactions"] == len(rows)
        assert page["transactions"] == canonical_value(rows[::-1][2:5])
        assert runner.agent(agent, offset=100_000)["transactions"] == []
        assert [row["week"] for row in runner.metrics(2, 8)] == [2]
        assert [row["week"] for row in runner.event_history(1, 1)] == [1]
        initial_csv = runner.csv()
        iterator = runner.csv_chunks()
        pending = runner.command(Command("orders", "bond_purchase", budget="100", max_price="0.9"))
        assert runner.checkpoint(file) == sim.economic_checksum()
        assert runner.checkpoint(file) == sim.economic_checksum()
        with file.open(encoding="utf-8") as saved:
            assert sum('"stream":"ledger"' in line for line in saved) > 1
        with (tmp_path / "direct.csv").open("w", encoding="utf-8", newline="") as target:
            target.write(initial_csv)
        sim.export_csv(tmp_path / "cli.csv")
        assert (tmp_path / "direct.csv").read_bytes() == (tmp_path / "cli.csv").read_bytes()
        moved = tmp_path / "moved"
        moved.mkdir()
        portable = moved / "checkpoint.json"
        shutil.move(file, portable)
        restored, runtime = load_checkpoint(portable)
        assert restored._archive is not sim._archive
        assert restored.economic_state() == sim.economic_state()
        resumed = Runner(restored, runtime=runtime)
        try:
            assert resumed.command(
                Command("orders", "bond_purchase", budget="100", max_price="0.9")
            ) == pending
            for run in (runner, resumed):
                run.command(Command("step", "step"))
                snapshot = run.snapshot()
                if snapshot["week"] < 3:
                    snapshot = run.wait_event(snapshot["sequence_number"], 15)
                assert snapshot["week"] == 3 and snapshot["status"] == "PAUSED"
            assert restored.economic_state() == sim.economic_state()
            assert restored.economic_checksum() == sim.economic_checksum()
            assert resumed.csv() == runner.csv()
            assert "".join(iterator) == initial_csv
            assert [row["week"] for row in csv.DictReader(io.StringIO(resumed.csv()))] == [
                "1", "2", "3"
            ]
        finally:
            resumed.close()
    finally:
        runner.close()


@pytest.mark.parametrize("damage", ["truncation", "row", "offset", "missing", "order", "extra"])
def test_checkpoint_rejects_damaged_blocks_even_with_new_file_checksum(config, tmp_path, damage):
    sim = Simulation.from_config(config)
    sim.step()
    target = tmp_path / "checkpoint.json"
    save_checkpoint(sim, target)
    lines = target.read_bytes().splitlines(keepends=True)
    if damage == "truncation":
        target.write_bytes(b"".join(lines[:-1]))
    elif damage == "extra":
        target.write_bytes(b"".join(lines) + b"{}\n")
    else:
        block = json.loads(lines[1])
        if damage == "missing":
            del lines[1]
        elif damage == "order":
            lines[1], lines[2] = lines[2], lines[1]
        elif damage == "row":
            block["records"][0]["reason"] = "causale alterata"
        else:
            block["start"] += 1
        if damage not in {"missing", "order"}:
            lines[1] = (json.dumps(block) + "\n").encode()
        checksum = sha256(b"".join(lines[:-1])).hexdigest()
        lines[-1] = (json.dumps({"checksum": checksum}) + "\n").encode()
        target.write_bytes(b"".join(lines))
    with pytest.raises(ValueError, match="[Cc]hecksum|intervallo|registri storici"):
        load_checkpoint(target)


def test_failed_disk_write_rolls_back_archive_and_economy(config, tmp_path, monkeypatch):
    sim = Simulation.from_config(config)
    sim.step()
    archive = sim._archive
    before = sim.economic_state()
    checksum = sim.economic_checksum()
    target = tmp_path / "checkpoint.json"
    save_checkpoint(sim, target)
    original = target.read_bytes()

    def interrupted_commit(name, *args):
        if name == "physical":
            raise sqlite3.OperationalError("scrittura interrotta")
        add_block(name, *args)

    add_block = archive.add_block
    runner = Runner(sim)
    try:
        monkeypatch.setattr(archive, "add_block", interrupted_commit)
        runner.command(Command("step", "step"))
        snap = runner.snapshot()
        if snap["status"] != "ERROR":
            snap = runner.wait_event(snap["sequence_number"], timeout=15)
        assert (snap["status"], snap["week"], snap["checksum"]) == ("ERROR", 1, checksum)
        assert [row["week"] for row in runner.metrics()] == [1]
        assert sim.economic_state() == before
        for name, rows in sim._history_streams().items():
            assert not rows.pending
            count = archive.reader.execute(
                "SELECT max(stop) FROM blocks WHERE stream=?", (name,)
            ).fetchone()[0]
            assert (count or 0) == len(rows)
        assert target.read_bytes() == original
        sim.validate()
    finally:
        runner.close()


def test_interrupted_checkpoint_save_preserves_destination(config, tmp_path, monkeypatch):
    sim = Simulation.from_config(config)
    sim.step()
    target = tmp_path / "checkpoint.json"
    save_checkpoint(sim, target)
    original = target.read_bytes()

    def interrupted(*args):
        raise OSError("disco pieno")

    monkeypatch.setattr("economic_sim.checkpoint.os.fsync", interrupted)
    with pytest.raises(OSError, match="disco pieno"):
        save_checkpoint(sim, target)
    assert target.read_bytes() == original
    assert list(tmp_path.iterdir()) == [target]
