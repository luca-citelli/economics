"""Tempi del ciclo di produzione e pubblicazione su una partita T16 reale."""

import argparse
import json
import os
import platform
from pathlib import Path
from time import perf_counter

import numpy as np

from economic_sim import Simulation, __version__
from economic_sim.config import load_config
from economic_sim.publication import Publication
from economic_sim.serialization import canonical_value
from scripts.t10_diagnostics import memory_bytes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--population", type=int, default=2000)
    parser.add_argument("--months", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.months < 1:
        parser.error("Servono uno o più mesi")
    args.path.parent.mkdir(parents=True, exist_ok=True)
    sim = Simulation.from_config(
        load_config(
            "configs/t16-calibrated.yaml", initial_population=args.population, seed=args.seed
        )
    )
    previous = Publication.prepare(sim)
    with args.path.open("x", encoding="utf-8") as stream:

        def record(**fields):
            stream.write(json.dumps(canonical_value(fields), allow_nan=False) + "\n")
            stream.flush()

        record(
            version=__version__,
            platform=platform.platform(),
            processor=platform.processor(),
            python=platform.python_version(),
            numpy=np.__version__,
            population=args.population,
            seed=args.seed,
            firms=len(sim.firms.ids),
            months=args.months,
        )
        for _ in range(args.months):
            tick = perf_counter()
            metrics = sim.step()
            core = perf_counter() - tick
            previous = Publication.prepare(sim, previous)
            record(
                month=sim.week,
                core_seconds=core,
                total_seconds=perf_counter() - tick,
                events=sim.events,
                status=sim.status,
                investment=metrics.get("investment"),
                expansion=metrics.get("expansion_capital_purchased"),
                memory=memory_bytes(os.getpid()),
            )
            if sim.status == "TERMINATED":
                break
        sim.validate()
        record(invariants="verified", period=sim.week, checksum=sim.economic_checksum())


if __name__ == "__main__":
    main()
