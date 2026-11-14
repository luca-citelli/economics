"""Misura run, salvataggio e import in processi separati dal chiamante."""

import argparse
import json
import os
import platform
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np

from economic_sim import Simulation
from economic_sim.checkpoint import load_checkpoint, save_checkpoint
from scripts.t10_diagnostics import memory_bytes, scenario


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "import"))
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--population", type=int, default=2000)
    parser.add_argument("--steps", type=int, default=6)
    args = parser.parse_args()
    if args.steps < 1 or args.population < 1:
        parser.error("--steps e --population devono essere positivi")
    result = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": platform.platform(),
        "processor": platform.processor(),
    }
    started = perf_counter()
    if args.action == "run":
        config = scenario("configs/t08-calibrated.yaml", args.population, 42, "month")
        sim = Simulation.from_config(config)
        checksums = [sim.economic_checksum()]
        timings = []
        for _ in range(args.steps):
            start = perf_counter()
            sim.step()
            timings.append(perf_counter() - start)
            checksums.append(sim.economic_checksum())
        result.update(
            run_seconds=perf_counter() - started,
            median_step_seconds=median(timings),
            run_memory=memory_bytes(os.getpid()),
            checksums=checksums,
        )
        if hasattr(sim, "_archive"):
            result["archive_bytes"] = sum(
                file.stat().st_size for file in sim._archive.path.parent.iterdir()
            )
        start = perf_counter()
        save_checkpoint(sim, args.checkpoint)
        result.update(save_seconds=perf_counter() - start, save_memory=memory_bytes(os.getpid()))
        sim.validate()
        result["validation_memory"] = memory_bytes(os.getpid())
    else:
        sim, _ = load_checkpoint(args.checkpoint)
        result.update(
            import_seconds=perf_counter() - started, import_memory=memory_bytes(os.getpid())
        )
    result.update(
        population=len(sim.people.ids),
        firms=len(sim.firms.ids),
        banks=len(sim.banks.ids),
        period=sim.week,
        checkpoint_bytes=args.checkpoint.stat().st_size,
        checksum=sim.economic_checksum(),
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
