"""Profilo del percorso reale per fase; i tempi cProfile includono overhead del profiler."""

import argparse
import cProfile
import json
import pstats
import time
from pathlib import Path

from economic_sim.config import load_config
from economic_sim.simulation import Simulation

PHASE_FUNCTIONS = {
    "financial_service": ("finance.py", "service"),
    "treasury": ("treasury.py", "run"),
    "planning": ("firms.py", "plan"),
    "labor": ("labor.py", "match_and_pay"),
    "extraction_and_production": ("production.py", "produce"),
    "resources": ("resources.py", "buy_resources"),
    "final_goods": ("households.py", "consume_households"),
    "equity": ("equity.py", "run"),
    "investment": ("capital.py", "buy_capital"),
    "operating_close": ("production.py", "operating_close"),
    "crisis": ("crisis.py", "run"),
    "statistics": ("weekly.py", "collect"),
    "ledger_post": ("ledger.py", "post"),
    "ledger_balance_sheets": ("ledger.py", "balance_sheets"),
    "money_conversion": ("money.py", "money"),
    "rollback_copy": ("step_transaction.py", "__init__"),
}


def measured(callback):
    start = time.perf_counter()
    callback()
    return time.perf_counter() - start


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/t08-candidate5.yaml")
    parser.add_argument("--warmup", type=int, default=2)
    parser.add_argument("--output", default="runs/t08-profile.json")
    args = parser.parse_args()
    if args.warmup < 0:
        parser.error("--warmup non negativo")
    start = time.perf_counter()
    sim = Simulation.from_config(load_config(args.config, step_unit="week"))
    initialize_seconds = time.perf_counter() - start
    warmup_seconds = [measured(sim.step) for _ in range(args.warmup)]
    profiler = cProfile.Profile()
    profiler.enable()
    sim.step()
    profiler.disable()
    stats = pstats.Stats(profiler).stats
    phases = {}
    for phase, (filename, function) in PHASE_FUNCTIONS.items():
        matches = [
            (nc, tt, ct)
            for (file, _, name), (_, nc, tt, ct, _) in stats.items()
            if file.endswith(filename) and name == function
        ]
        phases[phase] = {
            "calls": sum(item[0] for item in matches),
            "own_seconds": sum(item[1] for item in matches),
            "cumulative_seconds": sum(item[2] for item in matches),
        }
    export = Path(args.output).with_suffix(".csv")
    report = {
        "config": args.config,
        "week_profiled": sim.week,
        "initialization_seconds": initialize_seconds,
        "warmup_step_seconds": warmup_seconds,
        "profiled_functions": phases,
        "economic_state_seconds": measured(sim.economic_state),
        "snapshot_seconds": measured(sim.snapshot),
        "csv_export_seconds": measured(lambda: sim.export_csv(export)),
        "ledger_transactions": len(sim.ledger._journal),
        "ledger_accounts": len(sim.ledger.accounts),
    }
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
