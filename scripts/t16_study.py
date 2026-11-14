"""Esegue un caso di calibrazione T16, con evidenza persistita mese per mese."""

import argparse
import json
import os
from pathlib import Path
from time import perf_counter

from economic_sim import Simulation
from economic_sim.config import load_config
from economic_sim.serialization import canonical_value
from scripts.t10_diagnostics import memory_bytes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--population", required=True, type=int)
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--months", choices=(12, 60), required=True, type=int)
    parser.add_argument("--max-seconds", type=float, default=1200)
    parser.add_argument("--max-memory-gib", type=float, default=2)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    sim = Simulation.from_config(
        load_config(
            args.scenario, step_unit="month", initial_population=args.population, seed=args.seed
        )
    )

    def write(stream, kind, **fields):
        stream.write(json.dumps(canonical_value({"kind": kind, **fields}), allow_nan=False) + "\n")
        stream.flush()

    with args.output.open("x", encoding="utf-8") as stream:
        write(
            stream,
            "scenario",
            path=str(args.scenario),
            seed=args.seed,
            population=args.population,
            firms=len(sim.firms.ids),
            banks=len(sim.banks.ids),
        )
        limit = None
        for _ in range(args.months):
            metrics = sim.step()
            memory = memory_bytes(os.getpid())
            elapsed = perf_counter() - start
            write(
                stream,
                "month",
                metrics=metrics,
                inventories={
                    p.name: float(sim.physical.quantities("inventory")[:, p.id - 1].sum())
                    for p in sim.products
                },
                events=sim.events,
                elapsed=elapsed,
                memory=memory,
            )
            if sim.status == "TERMINATED":
                break
            if elapsed > args.max_seconds or (
                memory and memory["peak"] > args.max_memory_gib * 1024**3
            ):
                limit = "tempo" if elapsed > args.max_seconds else "memoria"
                break
        sim.validate()
        write(
            stream,
            "end",
            period=sim.week,
            status=sim.status,
            limit=limit,
            checksum=sim.economic_checksum(),
            memory=memory_bytes(os.getpid()),
        )
    return int(limit is not None)


if __name__ == "__main__":
    raise SystemExit(main())
