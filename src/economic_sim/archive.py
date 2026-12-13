"""Blocchi append-only, indici su disco e coda annullabile dello step."""

import json
import re
import sqlite3
from collections import OrderedDict
from collections.abc import Mapping
from contextlib import contextmanager
from decimal import Decimal
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from weakref import finalize

from economic_sim.contracts import CreditDecision
from economic_sim.history import advance_fingerprint, extend_fingerprint
from economic_sim.serialization import canonical_value

BLOCK_RECORDS = 512
BLOCK_BYTES = 512 * 1024
CACHE_BYTES = 4 * 1024 * 1024
CACHE_BLOCKS = 32
# Esempi: w6:, deposit-interest:6:, bond:interest:6:. Conta anche il separatore finale.
_PERIOD_PREFIX = re.compile(r"(?:w|(?:[a-z-]+:){1,2})[0-9]+:")


def pack_blocks(rows):
    """Mantiene l'ordine delle chiavi delle metriche per il CSV."""
    block, encoded_rows, size = [], [], 1
    for row in rows:
        encoded = json.dumps(row, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        length = len(encoded.encode("utf-8")) + 1
        if block and (len(block) >= BLOCK_RECORDS or size + length > BLOCK_BYTES):
            yield block, "[" + ",".join(encoded_rows) + "]"
            block, encoded_rows, size = [], [], 1
        block.append(row)
        encoded_rows.append(encoded)
        size += length
    if block:
        yield block, "[" + ",".join(encoded_rows) + "]"


def decode_metrics(row):
    return {
        key: Decimal(value) if isinstance(value, str) and key != "step_unit" else value
        for key, value in row.items()
    }


def decode_events(row):
    return {**row, "events": tuple(row["events"])}


def decode_credit(row):
    return CreditDecision.model_validate(
        {**row, "requested": Decimal(row["requested"]), "granted": Decimal(row["granted"])}
    )


def _close_archive(writer, reader, directory):
    writer.close()
    reader.close()
    directory.cleanup()


class HistoryArchive:
    def __init__(self):
        directory = TemporaryDirectory(prefix="economic-sim-")
        path = Path(directory.name) / "history.sqlite"
        self.path = path
        self.writer = sqlite3.connect(path, check_same_thread=False)
        try:
            self.reader = sqlite3.connect(path, check_same_thread=False)
        except Exception:
            self.writer.close()
            directory.cleanup()
            raise
        self.close = finalize(self, _close_archive, self.writer, self.reader, directory)
        self.writer.executescript("""
            PRAGMA journal_mode=WAL;
            PRAGMA cache_size=-2048;
            CREATE TABLE blocks (
                stream TEXT, start INTEGER, stop INTEGER, records TEXT,
                PRIMARY KEY (stream, start)
            ) WITHOUT ROWID;
            CREATE TABLE ids (
                stream TEXT, id TEXT, offset INTEGER,
                PRIMARY KEY (stream, id)
            ) WITHOUT ROWID;
            CREATE TABLE periods (
                stream TEXT, period INTEGER, offset INTEGER,
                PRIMARY KEY (stream, period)
            ) WITHOUT ROWID;
            CREATE TABLE agents (
                entity INTEGER, offset INTEGER,
                PRIMARY KEY (entity, offset)
            ) WITHOUT ROWID;
        """)
        self.reader.execute("PRAGMA cache_size=-2048")
        self.reader.execute("PRAGMA query_only=ON")
        self._lock = Lock()
        self._cache = OrderedDict()
        self._cache_size = 0

    def add_block(self, name, start, payload, count):
        """Inserisce un blocco nella transazione SQLite aperta dal proprietario."""
        self.writer.execute(
            "INSERT INTO blocks VALUES (?, ?, ?, ?)", (name, start, start + count, payload)
        )

    def index_rows(self, name, start, rows, accounts):
        writer = self.writer
        offsets = enumerate(rows, start)
        if name == "ledger":
            def agent_offsets():
                for offset, row in enumerate(rows, start):
                    entities = {accounts[p["account_id"]].entity_id for p in row["postings"]}
                    yield from ((entity, offset) for entity in entities)

            writer.executemany(
                "INSERT INTO ids VALUES (?, ?, ?)",
                ((name, row["id"], offset) for offset, row in offsets),
            )
            writer.executemany("INSERT INTO agents VALUES (?, ?)", agent_offsets())
        elif name == "physical":
            writer.executemany(
                "INSERT OR IGNORE INTO ids VALUES (?, ?, ?)",
                ((name, row["transaction_id"], offset) for offset, row in offsets),
            )
        elif name == "credit_requests":
            writer.executemany(
                "INSERT INTO ids VALUES (?, ?, ?)",
                ((name, row["request_id"], offset) for offset, row in offsets),
            )
        elif name in {"metrics", "events"}:
            writer.executemany(
                "INSERT INTO periods VALUES (?, ?, ?)",
                ((name, row["week"], offset) for offset, row in offsets),
            )

    @contextmanager
    def stage(self, streams, accounts, prefixes):
        """Scrive e calcola le impronte per blocchi, poi attende la preparazione della vista."""
        marks = {}
        with self.writer:
            for name, stream in streams.items():
                mark = prefixes.get(name) or extend_fingerprint(name, ())
                if mark.count != stream.sealed:
                    raise ValueError(f"Prefisso non allineato al registro {name}")
                for rows, payload in stream.pending_blocks():
                    self.add_block(name, mark.count, payload, len(rows))
                    self.index_rows(name, mark.count, rows, accounts)
                    mark = advance_fingerprint(mark, rows)
                    # Rilascia il blocco prima che pack_blocks costruisca il successivo.
                    del rows, payload
                marks[name] = mark
            yield marks
        # Il commit ha confermato tutti i prefissi prima di liberare le code.
        for name, stream in streams.items():
            stream.sealed = marks[name].count
            stream.pending.clear()

    def index_import(self, counts, accounts):
        with self.writer:
            for name, count in counts.items():
                start = 0
                for rows, _ in self.stored_blocks(name, count):
                    self.index_rows(name, start, rows, accounts)
                    start += len(rows)

    def _one(self, sql, params):
        with self._lock:
            return self.reader.execute(sql, params).fetchone()

    def id_offset(self, stream, id_):
        row = self._one("SELECT offset FROM ids WHERE stream=? AND id=?", (stream, id_))
        return row[0] if row is not None else None

    def has_period_ids(self, stream, prefix):
        # Con la collazione BINARY, ';' segue ':' e delimita il prefisso sull'indice (stream, id).
        return self._one(
            "SELECT 1 FROM ids WHERE stream=? AND id>=? AND id<? LIMIT 1",
            (stream, prefix, prefix[:-1] + ";"),
        ) is not None

    def _block(self, name, offset):
        with self._lock:
            boundary = self.reader.execute(
                """SELECT start, stop FROM blocks WHERE stream=? AND start<=?
                   ORDER BY start DESC LIMIT 1""",
                (name, offset),
            ).fetchone()
            if boundary is None or offset >= boundary[1]:
                raise ValueError(f"Lacuna nell'archivio {name} all'offset {offset}")
            start, stop = boundary
            key = (name, start)
            item = self._cache.get(key)
            if item is None:
                payload = self.reader.execute(
                    "SELECT records FROM blocks WHERE stream=? AND start=?", key
                ).fetchone()[0]
                rows = json.loads(payload)
                size = len(payload.encode("utf-8"))
                if len(rows) != stop - start:
                    raise ValueError(f"Conteggio del blocco non valido in {name}")
                if size <= CACHE_BYTES:
                    while self._cache and (
                        len(self._cache) >= CACHE_BLOCKS or self._cache_size + size > CACHE_BYTES
                    ):
                        _, (_, evicted_size) = self._cache.popitem(last=False)
                        self._cache_size -= evicted_size
                    self._cache[key] = (rows, size)
                    self._cache_size += size
            else:
                rows = item[0]
                self._cache.move_to_end(key)
            return start, rows

    def rows(self, name, start, stop):
        while start < stop:
            block_start, block = self._block(name, start)
            end = min(stop, block_start + len(block))
            for offset in range(start - block_start, end - block_start):
                yield block[offset]
            start = end

    def stored_blocks(self, name, stop):
        """Legge il contenuto su disco per la verifica di integrità del salvataggio."""
        start = 0
        while start < stop:
            result = self._one(
                "SELECT stop, records FROM blocks WHERE stream=? AND start=?", (name, start)
            )
            if result is None or not start < result[0] <= stop:
                raise ValueError(f"Lacuna nei registri storici: {name} all'offset {start}")
            end, payload = result
            rows = json.loads(payload)
            if len(rows) != end - start:
                raise ValueError(f"Conteggio dei registri storici incoerente: {name}")
            yield rows, payload
            start = end

    def period_range(self, name, first, last, stop):
        with self._lock:
            bounds = (name, first, last, stop)
            start = self.reader.execute(
                """SELECT offset FROM periods
                   WHERE stream=? AND period BETWEEN ? AND ? AND offset<?
                   ORDER BY period LIMIT 1""",
                bounds,
            ).fetchone()
            if start is None:
                return 0, 0
            end = self.reader.execute(
                """SELECT offset FROM periods
                   WHERE stream=? AND period BETWEEN ? AND ? AND offset<?
                   ORDER BY period DESC LIMIT 1""",
                bounds,
            ).fetchone()
        return start[0], end[0] + 1

    def agent_page(self, entity, stop, offset, limit):
        with self._lock:
            count = self.reader.execute(
                "SELECT count(*) FROM agents WHERE entity=? AND offset<?", (entity, stop)
            ).fetchone()[0]
            if offset >= count:
                return [], count
            positions = self.reader.execute(
                """SELECT offset FROM agents WHERE entity=? AND offset<?
                   ORDER BY offset DESC LIMIT ? OFFSET ?""",
                (entity, stop, limit, offset),
            ).fetchall()
        rows = []
        block_start, block = 0, []
        for (position,) in positions:
            if not block_start <= position < block_start + len(block):
                block_start, block = self._block("ledger", position)
            rows.append(block[position - block_start])
        return rows, count


class ArchiveStream:
    """Vista sequenziale. Solo la coda in memoria è modificabile o annullabile."""

    def __init__(self, archive, name, decode, *, encode=canonical_value, sealed=0, pending=()):
        self.archive = archive
        self.name = name
        self.decode = decode
        self.encode = encode
        self.sealed = sealed
        self.pending = list(pending)
        self._empty_prefix: tuple[int, str] | None = None

    def __len__(self):
        return self.sealed + len(self.pending)

    def iter_range(self, start, stop):
        yield from map(self.decode, self.archive.rows(self.name, start, min(stop, self.sealed)))
        yield from islice(self.pending, max(0, start - self.sealed), max(0, stop - self.sealed))

    def pending_blocks(self):
        return pack_blocks(map(self.encode, self.pending))

    def blocks(self):
        yield from self.archive.stored_blocks(self.name, self.sealed)
        yield from self.pending_blocks()

    def has_id(self, key):
        """Cerca nello storico confermato. I chiamanti controllano gli ID pendenti in memoria."""
        if not self.sealed:
            return False
        if type(key) is str:
            # Lo storico è append-only. Solo un commit che incrementa sealed può
            # invalidare l'assenza del prefisso, mentre un rollback la conserva.
            empty = self._empty_prefix
            if empty and empty[0] == self.sealed and key.startswith(empty[1]):
                return False
            match = _PERIOD_PREFIX.match(key)
            if match and not self.archive.has_period_ids(self.name, match[0]):
                self._empty_prefix = self.sealed, match[0]
                return False
        return self.archive.id_offset(self.name, key) is not None

    def __iter__(self):
        return self.iter_range(0, len(self))

    def __getitem__(self, index):
        if isinstance(index, slice):
            start, stop, step = index.indices(len(self))
            if step != 1:
                return [self[i] for i in range(start, stop, step)]
            return list(self.iter_range(start, stop))
        if index < 0:
            index += len(self)
        if index < 0 or index >= len(self):
            raise IndexError(index)
        return next(self.iter_range(index, index + 1))

    def __delitem__(self, index):
        start, stop, step = index.indices(len(self))
        if start < self.sealed or stop != len(self) or step != 1:
            raise ValueError("Si può troncare solo la coda non confermata")
        del self.pending[start - self.sealed :]

    def append(self, row):
        self.pending.append(row)

    def extend(self, rows):
        self.pending.extend(rows)

    def pop(self):
        return self.pending.pop()


class DecisionHistory(Mapping):
    def __init__(self, stream, pending):
        self.stream = stream
        self.pending = pending

    def __getitem__(self, key):
        if key in self.pending:
            return self.pending[key]
        stream = self.stream
        offset = None
        if isinstance(stream, ArchiveStream) and stream.sealed:
            offset = stream.archive.id_offset(stream.name, key)
        if offset is None:
            raise KeyError(key)
        return stream[offset]

    def __contains__(self, key):
        return key in self.pending or (
            isinstance(self.stream, ArchiveStream) and self.stream.has_id(key)
        )

    def __iter__(self):
        return (row.request_id for row in self.stream)

    def __len__(self):
        return len(self.stream)
