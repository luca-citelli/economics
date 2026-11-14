"""Misura il core mensile T12/T13 ed emette checksum per il confronto."""

import argparse
import json
import platform
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from statistics import median
from time import perf_counter
from unittest.mock import patch

import numpy as np

from economic_sim import Simulation
from economic_sim.accounting import ledger as ledger_module
from economic_sim.config import Config, load_config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--population", type=int, default=2000)
    parser.add_argument("--steps", type=int, default=5)
    args = parser.parse_args()
    config = load_config("configs/t08-calibrated.yaml", step_unit="month").model_dump()
    config["simulation"].update(initial_population=args.population, seed=42)
    sim = Simulation.from_config(Config.model_validate(config))
    timings = []
    checksums = [sim.economic_checksum()]
    for _ in range(args.steps):
        start = perf_counter()
        sim.step()
        timings.append(perf_counter() - start)
        checksums.append(sim.economic_checksum())

    # Contatori in uno step separato, fuori dai campioni di tempo.
    counts = Counter()
    ledger = sim.ledger

    def observe(name, method):
        def counted(*args, **kwargs):
            counts[name] += 1
            return method(*args, **kwargs)

        return counted

    with ExitStack() as stack:
        for name in ("balance_sheets", "balance_sheet", "_reduce_balances"):
            if hasattr(ledger, name):
                counts[name] = 0
                stack.enter_context(
                    patch.object(ledger, name, observe(name, getattr(ledger, name)))
                )
        counts["entity_sheet_rebuild"] = 0
        stack.enter_context(
            patch.object(
                ledger_module,
                "balance_sheet",
                observe("entity_sheet_rebuild", ledger_module.balance_sheet),
            )
        )
        sim.step()
    checksums.append(sim.economic_checksum())
    sim.validate()

    print(
        json.dumps(
            {
                "python": platform.python_version(),
                "numpy": np.__version__,
                "platform": platform.platform(),
                "processor": platform.processor(),
                "population": len(sim.people.ids),
                "firms": len(sim.firms.ids),
                "banks": len(sim.banks.ids),
                "nominal_cb_budget": str(config["central_bank"]["weekly_bond_purchase_budget"]),
                "seed": 42,
                "source": str(Path(ledger_module.__file__).resolve()),
                "timed_steps_seconds": timings,
                "median_step_seconds": median(timings),
                "counted_step": sim.week,
                "aggregate_calls": dict(counts),
                "accounts": len(ledger.accounts),
                "journal_transactions": len(ledger.journal),
                "checksums": checksums,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
