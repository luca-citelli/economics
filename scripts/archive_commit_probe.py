"""Misura il ciclo mensile pubblicato e il picco di memoria del processo."""

import argparse
import json
import os
import platform
from pathlib import Path

import numpy as np

import economic_sim
from economic_sim import Simulation
from economic_sim.checkpoint import load_checkpoint
from economic_sim.config import load_config
from economic_sim.runner import Command, Runner
from scripts.t10_diagnostics import memory_bytes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--months", type=int, default=8)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--save-month", type=int)
    args = parser.parse_args()
    if args.months < 1:
        parser.error("--months deve essere positivo")
    if args.resume:
        sim, runtime = load_checkpoint(args.resume)
    else:
        sim = Simulation.from_config(
            load_config("configs/t16-calibrated.yaml", initial_population=2000, seed=42)
        )
        runtime = None
    periods = range(sim.week + 1, sim.week + args.months + 1)
    if args.save_month is not None and args.save_month not in periods:
        parser.error("--save-month deve essere uno dei mesi avanzati dalla sonda")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    runner = Runner(sim, runtime=runtime)
    try:
        with args.output.open("x", encoding="utf-8") as stream:

            def record(**fields):
                stream.write(json.dumps(fields, allow_nan=False) + "\n")
                stream.flush()

            initial = runner.snapshot()
            record(
                engine=economic_sim.__version__,
                source=economic_sim.__file__,
                platform=platform.platform(),
                processor=platform.processor(),
                python=platform.python_version(),
                numpy=np.__version__,
                population=len(sim.people.ids),
                firms=len(sim.firms.ids),
                banks=len(sim.banks.ids),
                opening_month=initial["week"],
                checksum=initial["checksum"],
                memory=memory_bytes(os.getpid()),
            )
            for month in periods:
                runner.command(Command(f"step-{month}", "step"))
                snapshot = runner.snapshot()
                while snapshot["status"] == "STEPPING":
                    sequence = snapshot["sequence_number"]
                    snapshot = runner.wait_event(sequence, timeout=90)
                    if snapshot["sequence_number"] == sequence:
                        raise TimeoutError(f"Timeout durante il mese {month}")
                if (snapshot["week"], snapshot["status"]) != (month, "PAUSED"):
                    raise RuntimeError(f"Mese {month}: {snapshot['status']} {snapshot['runner']}")
                record(
                    month=month,
                    seconds=1 / snapshot["runner"]["effective_steps_per_second"],
                    checksum=snapshot["checksum"],
                    memory=memory_bytes(os.getpid()),
                )
                if month == args.save_month:
                    target = args.output.with_suffix(".checkpoint.json")
                    assert runner.checkpoint(target) == snapshot["checksum"]
                    record(checkpoint=str(target), memory=memory_bytes(os.getpid()))
            sim.validate()
            sim.export_csv(args.output.with_suffix(".csv"))
            record(invariants="verified", period=sim.week)
    finally:
        runner.close()


if __name__ == "__main__":
    main()
