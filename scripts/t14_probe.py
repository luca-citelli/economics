"""Misura il core mensile e confronta le operazioni dei mercati fra T13 e T14."""

import argparse
import cProfile
import json
import platform
import pstats
from pathlib import Path
from statistics import median
from sys import modules
from time import perf_counter

import numpy as np

from economic_sim import Simulation
from economic_sim.config import Config, load_config
from economic_sim.serialization import encode_json

FUNCTIONS = {
    "money": ("money.py", "money"),
    "supplier_score": ("goods.py", "score"),
    "match_goods": ("goods.py", "clear_market"),
    "match_labor": ("labor.py", "match_and_pay"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--population", type=int, default=2000)
    parser.add_argument("--steps", type=int, default=5)
    parser.add_argument("--state-output", type=Path)
    args = parser.parse_args()
    if args.steps < 1:
        parser.error("--steps deve essere positivo")
    config = load_config("configs/t08-calibrated.yaml", step_unit="month").model_dump()
    config["simulation"].update(initial_population=args.population, seed=42)
    sim = Simulation.from_config(Config.model_validate(config))
    checksums = [sim.economic_checksum()]
    timings = []
    for _ in range(args.steps):
        start = perf_counter()
        sim.step()
        timings.append(perf_counter() - start)
        checksums.append(sim.economic_checksum())

    profile = cProfile.Profile()
    profile.runcall(sim.step)
    stats = pstats.Stats(profile).stats
    counts = {}
    for label, (filename, function) in FUNCTIONS.items():
        counts[label] = sum(
            calls
            for (file, _, name), (_, calls, _, _, _) in stats.items()
            if Path(file).name == filename and name == function
        )
    checksums.append(sim.economic_checksum())
    sim.validate()
    if args.state_output:
        args.state_output.write_text(encode_json(sim.economic_state()), encoding="utf-8")
    print(
        json.dumps(
            {
                "python": platform.python_version(),
                "numpy": np.__version__,
                "platform": platform.platform(),
                "processor": platform.processor(),
                "source": modules[Simulation.__module__].__file__,
                "population": len(sim.people.ids),
                "firms": len(sim.firms.ids),
                "banks": len(sim.banks.ids),
                "nominal_cb_budget": str(config["central_bank"]["weekly_bond_purchase_budget"]),
                "seed": 42,
                "timed_steps_seconds": timings,
                "median_step_seconds": median(timings),
                "profiled_step": sim.week,
                "calls": counts,
                "journal_transactions": len(sim.ledger.journal),
                "checksums": checksums,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
