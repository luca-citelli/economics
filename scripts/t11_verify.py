"""Confronto riproducibile con 0.7.0 e replay su checkpoint v2."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from economic_sim import Simulation, __version__
from economic_sim.checkpoint import load_checkpoint, save_checkpoint
from economic_sim.config import load_config
from economic_sim.serialization import checksum

BASELINE_COMMIT = "548b899"


def economic_fields(sim):
    state = sim.economic_state()
    return {name: checksum(value) for name, value in state.items() if name != "engine_version"}


def record_baseline(directory):
    assert __version__ == "0.7.0"
    sim = Simulation.from_config(load_config("configs/t05-crisis.yaml"))
    for _ in range(100):
        sim.step()
        if sim.week == 40:
            save_checkpoint(sim, directory / "baseline-0.7.0-v1.json")
        if sim.week in (40, 100):
            (directory / f"baseline-week-{sim.week}.json").write_text(
                json.dumps(economic_fields(sim), indent=2), encoding="utf-8"
            )
    sim.validate()
    sim.export_csv(directory / "baseline-0.7.0.csv")
    print(f"Baseline 0.7.0: {sim.week} settimane, invarianti complete")


def run_baseline(directory):
    # Git estrae i sorgenti del riferimento senza cambiare il checkout corrente.
    with TemporaryDirectory(prefix="baseline-", dir=directory) as temporary:
        archive = Path(temporary) / "source.tar"
        subprocess.run(
            ["git", "archive", "--format=tar", "-o", str(archive), BASELINE_COMMIT],
            check=True,
        )
        subprocess.run([sys.executable, "-m", "tarfile", "-e", str(archive), temporary], check=True)
        subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--baseline", str(directory)],
            cwd=temporary,
            env={**os.environ, "PYTHONPATH": str(Path(temporary) / "src")},
            check=True,
        )


def measure_snapshot(sim):
    samples = []
    for _ in range(5):
        started = perf_counter()
        sim.snapshot()
        samples.append(perf_counter() - started)
    with patch.object(sim, "economic_checksum", lambda: checksum(sim.economic_state())):
        started = perf_counter()
        sim.snapshot()
        legacy = perf_counter() - started
    print(
        f"settimana={sim.week}, "
        f"ledger={len(sim.ledger._journal)}, fisico={len(sim.physical._journal)}, "
        f"snapshot_mediana={median(samples):.6f}s, snapshot_checksum_v1={legacy:.6f}s",
        flush=True,
    )


def check_migrated(sim, path):
    imported, _ = load_checkpoint(path)
    assert imported.economic_checksum() == sim.economic_checksum()
    assert imported.economic_state() == sim.economic_state()


def verify_replay(sim, directory):
    for _ in range(100):
        sim.step()
        if sim.week in (1, 40):
            measure_snapshot(sim)
        if sim.week in (40, 100):
            hashes = json.loads(
                (directory / f"baseline-week-{sim.week}.json").read_text(encoding="utf-8")
            )
            assert economic_fields(sim) == hashes, f"Economia divergente a t={sim.week}"
            print(f"Contenuto economico uguale a 0.7.0 a t={sim.week}", flush=True)
        if sim.week == 40:
            path = directory / "replay-v2.json"
            assert save_checkpoint(sim, path, version=2) == sim.economic_checksum()
            resumed, _ = load_checkpoint(path)
            assert resumed.economic_checksum() == sim.economic_checksum()
            check_migrated(resumed, directory / "replay-v1-convertito.json")
    sim.validate()
    for _ in range(60):
        resumed.step()
    resumed.validate()
    assert sim.economic_state() == resumed.economic_state()
    assert sim.economic_checksum() == resumed.economic_checksum()
    assert sim.rng.states() == resumed.rng.states()
    assert len(resumed.history) == resumed.week == 100
    resumed.export_csv(directory / "replay-v2.csv")
    assert (directory / "replay-v2.csv").read_bytes() == (
        directory / "baseline-0.7.0.csv"
    ).read_bytes()
    print(f"Replay 100=40+60, stato e CSV identici. Checksum {sim.economic_checksum()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Directory nuova per le prove")
    parser.add_argument("--baseline", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    directory = args.directory.resolve()
    if args.baseline:
        record_baseline(directory)
        return
    from economic_sim.checkpoint import migrate_checkpoint

    directory.mkdir(parents=True)
    run_baseline(directory)
    migrate_checkpoint(
        directory / "baseline-0.7.0-v1.json", directory / "replay-v1-convertito.json"
    )
    sim = Simulation.from_config(load_config("configs/t05-crisis.yaml"))
    verify_replay(sim, directory)


if __name__ == "__main__":
    main()
