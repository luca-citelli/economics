from dataclasses import dataclass
from decimal import Decimal

import numpy as np
import pytest

from economic_sim import serialization
from economic_sim.accounting.ledger import (
    AccountKind,
    Posting,
    Transaction,
    encode_posting,
    encode_transaction,
)
from economic_sim.accounting.physical import PhysicalEntry, encode_physical_entry
from economic_sim.archive import pack_blocks
from economic_sim.checkpoint import load_checkpoint, save_checkpoint
from economic_sim.money import money
from economic_sim.serialization import canonical_json, canonical_value, encode_json


def test_record_encoders_preserve_order_types_and_precision():
    lines = (
        Posting("caffè", Decimal("999999999999999999999999.999999")),
        Posting("µ", Decimal("-0.000000")),
        Posting("B", Decimal("1E-6")),
    )
    tx = Transaction('w1:"1"', np.int64(1), "trade", "riga\n€", lines)
    entry = PhysicalEntry(tx.id, tx.week, tx.phase, tx.reason, np.int32(5), 2, np.float32(-0.1))
    for record, encode in (
        (lines[0], encode_posting),
        (tx, encode_transaction),
        (entry, encode_physical_entry),
    ):
        projected = encode(record)
        assert encode_json(projected) == canonical_json(record)
        assert list(pack_blocks([projected])) == list(pack_blocks([canonical_value(record)]))
    assert encode_transaction(tx)["postings"][1]["debit"] == "-0.000000"
    assert type(encode_physical_entry(entry)["delta"]) is float
    assert type(canonical_value(AccountKind.ASSET)) is str


def test_extended_posting_keeps_its_extra_fields():
    @dataclass(frozen=True, slots=True)
    class ExtendedPosting(Posting):
        reference: str

    tx = Transaction("id", 1, "trade", "sale", (ExtendedPosting("a", money(2), "extra"),))
    assert encode_transaction(tx) == canonical_value(tx)


def test_non_finite_amounts_and_quantities_are_rejected():
    tx = Transaction("id", 1, "trade", "sale", (Posting("a", Decimal("NaN")),))
    with pytest.raises(ValueError, match="Decimal non finito"):
        encode_transaction(tx)
    for delta in (float("inf"), np.float32("nan")):
        entry = PhysicalEntry("id", 1, "trade", "sale", 1, 2, delta)
        with pytest.raises(ValueError, match="JSON"):
            list(pack_blocks([encode_physical_entry(entry)]))


def test_commit_skips_record_introspection_and_matches_generic_blocks(real_sim, monkeypatch):
    fields = serialization.fields
    pending = {}

    def checked_fields(record):
        assert type(record) not in (Transaction, Posting, PhysicalEntry)
        return fields(record)

    def capture():
        for journal in (real_sim.ledger._journal, real_sim.physical._journal):
            pending[journal.name] = journal.sealed, tuple(journal.pending)

    with monkeypatch.context() as patch:
        patch.setattr(serialization, "fields", checked_fields)
        real_sim.step(prepare_commit=capture)

    assert set(pending) == {"ledger", "physical"}
    for name, (start, records) in pending.items():
        expected = [payload for _, payload in pack_blocks(map(canonical_value, records))]
        assert len(expected) > 1
        blocks = real_sim._archive.reader.execute(
            "SELECT records FROM blocks WHERE stream=? AND start>=? ORDER BY start", (name, start)
        )
        assert [payload for (payload,) in blocks] == expected
    real_sim.validate()


def test_checkpoint_with_pending_records_matches_generic_and_restores_encoders(sim, tmp_path):
    seller, buyer = int(sim.firms.ids[0]), int(sim.people.ids[1])
    sim.settlement.purchase("food", buyer, seller, 1, 3.0, money(2), sim.physical)
    target, reference = tmp_path / "fast.json", tmp_path / "generic.json"
    save_checkpoint(sim, target)
    for journal in (sim.ledger._journal, sim.physical._journal):
        assert journal.pending
        journal.encode = canonical_value
    save_checkpoint(sim, reference)
    assert target.read_bytes() == reference.read_bytes()
    restored, _ = load_checkpoint(target)
    assert restored.economic_checksum() == sim.economic_checksum()
    assert restored.ledger._journal.encode is encode_transaction
    assert restored.physical._journal.encode is encode_physical_entry


def test_failed_physical_encoder_rolls_back_ledger_and_economy(real_sim, monkeypatch):
    before = real_sim.economic_state()
    marks = real_sim._history_fingerprints.copy()
    reader = real_sim._archive.reader
    count = reader.execute("SELECT COUNT(*) FROM blocks").fetchone()

    def fail(entry):
        raise RuntimeError("errore di conversione")

    monkeypatch.setattr(real_sim.physical._journal, "encode", fail)
    with pytest.raises(RuntimeError, match="errore di conversione"):
        real_sim.step()
    assert real_sim.status == "ERROR"
    assert real_sim.economic_state() == before
    assert real_sim._history_fingerprints == marks
    assert all(not stream.pending for stream in real_sim._history_streams().values())
    assert reader.execute("SELECT COUNT(*) FROM blocks").fetchone() == count
    real_sim.validate()
