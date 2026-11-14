"""Impronte dei registri ordinati, indipendenti dal loro raggruppamento su disco."""

from dataclasses import dataclass
from hashlib import sha256

from economic_sim.serialization import canonical_json, encode_json, json_checksum

ARCHIVE_VERSION = 1
CHECKSUM_VERSION = 2
STREAMS = ("ledger", "physical", "credit_requests", "metrics", "events", "cpi")


@dataclass(frozen=True, slots=True)
class Fingerprint:
    count: int
    digest: bytes


def extend_fingerprint(name, records, prefix=None, *, encode=canonical_json):
    if prefix is None:
        prefix = Fingerprint(0, sha256(f"economic-sim/archive/v1/{name}".encode("ascii")).digest())
    count = len(records)
    if prefix.count > count:
        raise ValueError(f"Registro {name} più corto del prefisso confermato")
    if prefix.count == count:
        return prefix
    rows = (
        records.iter_range(prefix.count, count)
        if hasattr(records, "iter_range")
        else (records[offset] for offset in range(prefix.count, count))
    )
    return advance_fingerprint(prefix, rows, encode=encode)


def advance_fingerprint(prefix, rows, *, encode=encode_json):
    count, digest = prefix.count, prefix.digest
    for row in rows:
        encoded = encode(row).encode("utf-8")
        digest = sha256(digest + len(encoded).to_bytes(8, "big") + encoded).digest()
        count += 1
    return Fingerprint(count, digest)


def fingerprint_records(records, prefixes=None, *, encode=canonical_json):
    prefixes = {} if prefixes is None else prefixes
    return {
        name: extend_fingerprint(name, records[name], prefixes.get(name), encode=encode)
        for name in STREAMS
    }


def archive_manifest(fingerprints):
    return {
        "version": ARCHIVE_VERSION,
        "streams": {
            name: {"count": mark.count, "digest": mark.digest.hex()}
            for name, mark in fingerprints.items()
        },
    }


def records_manifest(records):
    return archive_manifest(fingerprint_records(records, encode=encode_json))


def state_checksum(state, manifest):
    return json_checksum(
        {"checksum_version": CHECKSUM_VERSION, "state": state, "archive": manifest}
    )
