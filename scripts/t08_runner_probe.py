"""Misura letture snapshot del runner durante un singolo step reale."""

import argparse
import json
import statistics
import time
from pathlib import Path

from economic_sim.config import load_config
from economic_sim.runner import Command, Runner
from economic_sim.simulation import Simulation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/t08-base.yaml")
    parser.add_argument("--output", default="runs/t08-runner-probe.json")
    args = parser.parse_args()
    runner = Runner(Simulation.from_config(load_config(args.config, step_unit="week")))
    latencies = []
    runner.command(Command(command_id="t08-probe", type="step"))
    started = time.perf_counter()
    try:
        while True:
            before = time.perf_counter()
            snapshot = runner.snapshot()
            latencies.append(time.perf_counter() - before)
            if snapshot["week"] >= 1 or snapshot["status"] == "ERROR":
                break
            time.sleep(0.02)
        result = {
            "config": args.config,
            "week": snapshot["week"],
            "status": snapshot["status"],
            "elapsed_seconds": time.perf_counter() - started,
            "reads": len(latencies),
            "median_snapshot_read_seconds": statistics.median(latencies),
            "max_snapshot_read_seconds": max(latencies),
            "published_snapshot_bytes": len(json.dumps(snapshot).encode("utf-8")),
        }
        path = Path(args.output)
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, indent=2))
    finally:
        runner.close()


if __name__ == "__main__":
    main()
