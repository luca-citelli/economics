"""Tempi inclusivi del mese T16 e profilo separato del mese successivo."""

import argparse
import cProfile
import json
from pathlib import Path
from time import perf_counter

import economic_sim.simulation as engine
from economic_sim import Simulation
from economic_sim.agents import households
from economic_sim.config import load_config
from economic_sim.publication import Publication
from scripts.t10_diagnostics import Observer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--months", type=int, default=5)
    args = parser.parse_args()
    if args.months < 1:
        parser.error("--months deve essere positivo")
    args.output.mkdir(parents=True, exist_ok=False)
    sim = Simulation.from_config(
        load_config("configs/t16-calibrated.yaml", initial_population=2000, seed=42)
    )
    view = Publication.prepare(sim)

    def publish():
        nonlocal view
        view = Publication.prepare(sim, view)

    observer = Observer(sim)
    with (args.output / "phases.jsonl").open("x", encoding="utf-8") as stream:
        # Solo i timer necessari, senza la raccolta delle candidature di T10.
        with observer.stack:
            for name in (
                "consume_households",
                "match_and_pay",
                "plan_investment",
                "validate_state",
                "collect",
                "plan",
                "produce",
                "buy_resources",
                "buy_capital",
            ):
                observer.wrap(engine, name, name)
            observer.wrap(households, "clear_market", "final_markets")
            observer.wrap(sim.inventory, "consume", "consume_all_phases")
            observer.wrap(sim.settlement, "purchase", "private_purchases_all_markets")
            observer.wrap(sim, "_commit_history", "commit_including_publication")
            observer.wrap(Publication, "prepare", "publication")
            observer.wrap(sim, "economic_checksum", "checksum")
            for _ in range(args.months):
                start = perf_counter()
                sim.step(prepare_commit=publish)
                row = {
                    "seconds": perf_counter() - start,
                    "month": sim.week,
                    "checksum": view.snapshot["checksum"],
                    "inclusive": observer.times[sim.week],
                }
                print(json.dumps(row), file=stream, flush=True)

        profile = cProfile.Profile()
        profile.runcall(sim.step, prepare_commit=publish)
        profile.dump_stats(str(args.output / "next.prof"))
        sim.validate()
        print(
            json.dumps(
                {
                    "profiled_month": sim.week,
                    "checksum": view.snapshot["checksum"],
                    "invariants": "verified",
                }
            ),
            file=stream,
        )


if __name__ == "__main__":
    main()
