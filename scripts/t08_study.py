"""Run riproducibili T08 sul motore reale. Uso: python scripts/t08_study.py --help."""

import argparse
import ctypes
import json
import platform
import statistics
import time
from decimal import Decimal
from pathlib import Path

import numpy as np

from economic_sim import __version__
from economic_sim.config import Config, load_config
from economic_sim.money import ZERO, money
from economic_sim.simulation import Simulation


def working_set_bytes():
    if platform.system() != "Windows":
        return None

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    info = Counters()
    info.cb = ctypes.sizeof(info)
    current_process = ctypes.windll.kernel32.GetCurrentProcess
    current_process.restype = ctypes.c_void_p
    memory_info = ctypes.windll.psapi.GetProcessMemoryInfo
    memory_info.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
    handle = current_process()
    if not memory_info(handle, ctypes.byref(info), info.cb):
        return None
    return int(info.PeakWorkingSetSize)


def config_for_seed(path, seed, population=None, companies=None):
    data = load_config(path, step_unit="week").model_dump()
    reference_population = data["simulation"]["initial_population"]
    data["simulation"]["seed"] = seed
    if population is not None:
        data["simulation"]["initial_population"] = population
        data["central_bank"]["weekly_bond_purchase_budget"] = money(
            Decimal(str(data["central_bank"]["weekly_bond_purchase_budget"]))
            * Decimal(population)
            / Decimal(reference_population)
        )
    if companies is not None:
        data["simulation"]["companies_per_product"] = companies
    return Config.model_validate(data)


def replace_config(sim, section, **patch):
    data = sim.config.model_dump()
    data[section].update(patch)
    sim.config = Config.model_validate(data)
    sim.products = sorted(sim.config.catalog.products, key=lambda product: product.id)
    sim.product_by_name = {product.name: product for product in sim.products}


def energy_capacity(sim, capacity):
    data = sim.config.model_dump()
    product = next(p for p in data["catalog"]["products"] if p["name"] == "wholesale_energy")
    product["capacity_per_capital"] = capacity
    sim.config = Config.model_validate(data)
    sim.products = sorted(sim.config.catalog.products, key=lambda p: p.id)
    sim.product_by_name = {p.name: p for p in sim.products}


def intervention(sim, scenario, next_week):
    if scenario in {"rate", "rate_credit"} and next_week == (53 if scenario == "rate" else 20):
        policy = sim.finance.policy
        sim.finance.schedule_policy(
            next_week,
            reserve_rate=policy.reserve_rate + 0.02,
            policy_rate=policy.policy_rate + 0.02,
            emergency_rate=policy.emergency_rate + 0.02,
        )
    elif scenario == "energy":
        if next_week == 53:
            sim._t08_energy_capacity = sim.product_by_name["wholesale_energy"].capacity_per_capital
            energy_capacity(sim, sim._t08_energy_capacity * 0.7)
        elif next_week == 66:
            energy_capacity(sim, sim._t08_energy_capacity)
    elif scenario == "credit" and next_week == 1:
        replace_config(sim, "banks", max_debt_to_income=1.0)
    elif scenario == "cb_purchase" and next_week == 52:
        budget = money(Decimal("30000") * sim.config.simulation.initial_population)
        sim.treasury.schedule_cb_order(52, budget, "0.95")
    elif scenario == "auction_failure" and next_week == 52:
        replace_config(
            sim,
            "government",
            household_bond_budget_share=0.0,
            bank_bond_budget_share=0.0,
        )
        replace_config(sim, "central_bank", weekly_bond_purchase_budget=ZERO)
        sim.treasury.active_bond_purchase_budget = ZERO


def run_one(args, seed):
    config = config_for_seed(args.config, seed, args.population, args.companies)
    sim = Simulation.from_config(config)
    if args.scenario == "labor_permute":
        # Condizioni iniziali identiche; si cambia solo la permutazione di matching.
        sim.rng._streams["labor"] = np.random.Generator(
            np.random.PCG64(np.random.SeedSequence([seed, 999]))
        )
    elapsed = []
    started = time.perf_counter()
    error = None
    for _ in range(args.weeks):
        try:
            intervention(sim, args.scenario, sim.week + 1)
            before = time.perf_counter()
            sim.step()
            elapsed.append(time.perf_counter() - before)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            break
        if args.progress_every and sim.week % args.progress_every == 0:
            print(
                f"{args.scenario} seed={seed} week={sim.week} "
                f"elapsed={time.perf_counter() - started:.1f}s "
                f"peak_bytes={working_set_bytes()}",
                flush=True,
            )
        if args.max_memory_gb and (peak := working_set_bytes()) is not None:
            if peak > args.max_memory_gb * 1024**3:
                error = f"resource_limit: peak {peak} bytes > {args.max_memory_gb} GiB"
                break
        if sim.status == "TERMINATED":
            break
    runtime_seconds = time.perf_counter() - started
    try:
        sim.validate()
        invariants = "verified"
    except Exception as exc:
        invariants = f"FAILED: {type(exc).__name__}: {exc}"
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    basename = f"{args.scenario}-seed{seed}-n{config.simulation.initial_population}"
    if sim.history:
        sim.export_csv(out / f"{basename}.csv")
    result = {
        "config": str(args.config),
        "scenario": args.scenario,
        "seed": seed,
        "effective_cb_weekly_bond_budget": str(config.central_bank.weekly_bond_purchase_budget),
        "effective_population": config.simulation.initial_population,
        "effective_companies_per_product": config.simulation.companies_per_product,
        "weeks_requested": args.weeks,
        "week_reached": sim.week,
        "status": sim.status,
        "error": error,
        "invariants": invariants,
        "engine_version": __version__,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "machine": platform.platform(),
        "processor": platform.processor(),
        "runtime_seconds": runtime_seconds,
        "median_step_seconds": statistics.median(elapsed) if elapsed else None,
        "p95_step_seconds": float(np.percentile(elapsed, 95)) if elapsed else None,
        "peak_working_set_bytes": working_set_bytes(),
        "journal_transactions": len(sim.ledger._journal),
        "ledger_accounts": len(sim.ledger.accounts),
        "physical_entries": len(sim.physical._journal),
        "events": [entry for entry in sim.event_history if entry["events"]],
    }
    (out / f"{basename}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"{args.scenario} seed={seed} week={sim.week} {sim.status} "
        f"invariants={invariants} seconds={runtime_seconds:.2f}",
        flush=True,
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/t08-base.yaml"))
    parser.add_argument(
        "--scenario",
        choices=[
            "base",
            "rate",
            "rate_credit",
            "energy",
            "credit",
            "cb_purchase",
            "auction_failure",
            "labor_permute",
            "bank_crisis",
            "investment",
        ],
        default="base",
    )
    parser.add_argument("--seeds", type=int, nargs="+", default=[42])
    parser.add_argument("--weeks", type=int, default=78)
    parser.add_argument("--population", type=int)
    parser.add_argument("--companies", type=int)
    parser.add_argument("--output", default="runs/t08-study")
    parser.add_argument("--progress-every", type=int, default=0)
    parser.add_argument("--max-memory-gb", type=float)
    args = parser.parse_args()
    if args.weeks < 1:
        parser.error("--weeks deve essere positivo")
    for seed in args.seeds:
        run_one(args, seed)


if __name__ == "__main__":
    main()
