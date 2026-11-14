"""Sonde T10 isolate: core, HTTP reale e imbuto lavoro, senza cambiare il modello.

Uso dalla radice: python -m scripts.t10_diagnostics --help
I wrapper sono locali al processo di misura e si rimuovono all'uscita dal contesto.
"""

import argparse
import cProfile
import ctypes
import faulthandler
import functools
import json
import math
import os
import platform
import pstats
import socket
import subprocess
import sys
import sysconfig
import threading
import time
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import httpx
import numpy as np
import uvicorn

import economic_sim.simulation as engine
from economic_sim import __version__
from economic_sim.api import create_app
from economic_sim.config import Config, load_config
from economic_sim.markets import labor
from economic_sim.money import money
from economic_sim.runner import Runner
from economic_sim.serialization import canonical_value, checksum
from economic_sim.simulation import Simulation


def write_json(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(canonical_value(data), ensure_ascii=False, allow_nan=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def memory_bytes(pid):
    """RSS corrente e picco processo, non memoria totale della macchina."""
    if sys.platform == "win32":

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("faults", ctypes.c_ulong),
                ("peak", ctypes.c_size_t),
                ("rss", ctypes.c_size_t),
                ("pool_peak", ctypes.c_size_t),
                ("pool", ctypes.c_size_t),
                ("nonpaged_peak", ctypes.c_size_t),
                ("nonpaged", ctypes.c_size_t),
                ("pagefile", ctypes.c_size_t),
                ("pagefile_peak", ctypes.c_size_t),
            ]

        kernel = ctypes.windll.kernel32
        kernel.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        query = ctypes.windll.psapi.GetProcessMemoryInfo
        query.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
        handle = kernel.OpenProcess(0x0410, False, pid)
        if not handle:
            return None
        try:
            info = Counters()
            info.cb = ctypes.sizeof(info)
            return (
                {"rss": int(info.rss), "peak": int(info.peak)}
                if query(handle, ctypes.byref(info), info.cb)
                else None
            )
        finally:
            kernel.CloseHandle(handle)
    status = Path(f"/proc/{pid}/status")
    if status.exists():
        values = dict(line.split(":", 1) for line in status.read_text().splitlines())
        return {
            "rss": int(values["VmRSS"].split()[0]) * 1024,
            "peak": int(values["VmHWM"].split()[0]) * 1024,
        }
    return None


def scenario(path, population, seed, step_unit="week"):
    # Identico all'override UI: nessun ridimensionamento nascosto del budget BC.
    data = load_config(path, step_unit=step_unit).model_dump()
    data["simulation"].update(initial_population=population, seed=seed)
    return Config.model_validate(data)


class Observer:
    """Tempi inclusivi e contatori letti ai confini delle funzioni reali."""

    def __init__(self, sim):
        self.sim = sim
        self.stack = ExitStack()
        self.times = defaultdict(lambda: defaultdict(lambda: {"calls": 0, "seconds": 0.0}))
        self.labor = {}
        self.configured = [
            math.ceil(sim.products[int(pid) - 1].initial_workers * sim.config.firm_scale)
            for pid in sim.firms.column("product_id")
        ]

    def wrap(self, owner, name, label, before=None, after=None):
        original = getattr(owner, name)

        @functools.wraps(original)
        def observed(*args, **kwargs):
            if before:
                before(*args, **kwargs)
            started = time.perf_counter()
            try:
                result = original(*args, **kwargs)
            finally:
                timing = self.times[self.sim.week][label]
                timing["calls"] += 1
                timing["seconds"] += time.perf_counter() - started
            if after:
                after(result, *args, **kwargs)
            return result

        self.stack.enter_context(patch.object(owner, name, observed))

    def __enter__(self):
        for name in (
            "plan",
            "plan_investment",
            "produce",
            "buy_resources",
            "consume_households",
            "buy_capital",
            "operating_close",
            "collect",
            "validate_state",
        ):
            self.wrap(engine, name, name)
        for owner, names in (
            (self.sim.finance, ("service", "finance_plans")),
            (self.sim.treasury, ("run", "service_taxes", "accrue_bonds")),
            (self.sim.equity, ("run",)),
            (self.sim.crisis, ("run",)),
        ):
            for name in names:
                self.wrap(owner, name, f"{type(owner).__name__}.{name}")
        for name in ("snapshot", "economic_checksum", "economic_state"):
            self.wrap(self.sim, name, name)
        self.wrap(self.sim.ledger, "balance_sheets", "balance_sheets")
        for name in ("_prepare_step", "_runtime_view"):
            self.wrap(Runner, name, f"Runner.{name}")
        self.wrap(engine, "match_and_pay", "match_and_pay", self.before_labor, self.after_labor)
        self.wrap(labor, "affordable_jobs", "affordable_jobs", after=self.after_affordable)
        payer = (
            self.sim.settlement
            if self.sim.config.execution.profile == "real_economy"
            else self.sim.treasury
        )
        self.wrap(payer, "pay_wage", "pay_wage", before=self.before_wage)
        return self

    def __exit__(self, *exc):
        return self.stack.__exit__(*exc)

    def before_labor(self, sim):
        self.labor[sim.week] = {
            "planned": sim.firms.column("planned_workers").tolist(),
            "affordable": [0] * len(sim.firms.ids),
            "matched": [0] * len(sim.firms.ids),
        }

    def after_affordable(self, result, sim, row, wages):
        self.labor[sim.week]["affordable"][row] = result

    def before_wage(self, tx_id, employer, worker, amount, **kwargs):
        self.labor[self.sim.week]["matched"][self.sim.firms.id_to_row[employer]] += 1

    def after_labor(self, result, sim):
        record = self.labor[sim.week]
        firms = sim.firms
        record["paid"] = sim.paid_workers.tolist()
        record["applications"] = firms.column("previous_applications").tolist()
        reservation = [money(str(x)) for x in sim.people.column("reservation_wage")]
        active = sim.people.column("active")
        offered = [money(str(w)) for w in firms.column("offered_wage")]
        record["eligible_active_pool"] = [
            sum(bool(a) and r <= wage for a, r in zip(active, reservation, strict=True))
            for wage in offered
        ]

    def labor_report(self):
        sim = self.sim
        if sim.week not in self.labor:
            return None
        record = self.labor[sim.week]
        rows = []
        employers = Counter(int(x) for x in sim.people.column("employer_id") if x != -1)
        for row, firm in enumerate(sim.firms.ids):
            product = sim.products[int(sim.firms.column("product_id")[row]) - 1]
            rows.append(
                {
                    "firm_id": int(firm),
                    "product": product.name,
                    "configured": int(self.configured[row]),
                    **{k: int(v[row]) for k, v in record.items()},
                    "employed_end_week": employers[int(firm)],
                }
            )
        count_keys = (
            "configured",
            "planned",
            "affordable",
            "matched",
            "paid",
            "applications",
            "employed_end_week",
        )
        sectors = {}
        for product in sim.products:
            selected = [row for row in rows if row["product"] == product.name]
            sectors[product.name] = {k: sum(row[k] for row in selected) for k in count_keys}
        totals = {k: sum(row[k] for row in rows) for k in count_keys}
        assert totals["employed_end_week"] == sim.metrics()["employed"]
        assert all(
            row["planned"] >= row["affordable"] >= row["matched"] >= row["paid"] for row in rows
        )
        return {
            "firms": rows,
            "sectors": sectors,
            "totals": totals,
            "eligible_pool_note": "Pool attivi per salario, sovrapposti e non sommabili; "
            "includono occupati non disponibili a nuova assunzione.",
        }


def observations(sim, observer):
    metric_names = (
        "employed",
        "unemployment_rate",
        "primary_satisfaction",
        "vacancies",
        "wages_gross",
        "income_mean",
        "household_deposits",
        "business_credit",
    )
    return {
        "week": sim.week,
        "status": sim.status,
        "metrics": {k: sim.metrics().get(k) for k in metric_names},
        "ledger_transactions": len(sim.ledger._journal),
        "physical_entries": len(sim.physical._journal),
        "accounts": len(sim.ledger.accounts),
        "memory_bytes": memory_bytes(os.getpid()),
        "labor": observer.labor_report(),
        "inclusive_function_timings": dict(observer.times[sim.week]),
    }


def profile_step(sim):
    profiler = cProfile.Profile()
    profiler.enable()
    sim.step()
    profiler.disable()
    rows = []
    for (file, line, name), (_, calls, own, cumulative, _) in pstats.Stats(profiler).stats.items():
        rows.append(
            {
                "file": Path(file).name,
                "line": line,
                "function": name,
                "calls": calls,
                "own_seconds": own,
                "inclusive_seconds": cumulative,
            }
        )
    return sorted(rows, key=lambda row: row["inclusive_seconds"], reverse=True)[:40]


def start_http(sim=None):
    app = create_app(Path.cwd())
    # Runner reale e rotte UI; inserisce il sim già inizializzato, senza un secondo bootstrap.
    runner = None if sim is None else Runner(sim)
    if runner is not None:
        app.state.service._runner = runner
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started:
        if not thread.is_alive() or time.monotonic() > deadline:
            faulthandler.dump_traceback()
            server.should_exit = True
            sock.close()
            if runner is not None:
                runner.close()
            raise RuntimeError("Avvio server diagnostico fallito")
        time.sleep(0.01)
    return runner, server, thread, sock, f"http://127.0.0.1:{sock.getsockname()[1]}"


def run_worker(args):
    config = scenario(args.config, args.population, args.seed, args.step_unit)
    output = Path(args.output)
    write_json(output / "config.json", config.model_dump())
    started = time.perf_counter()
    sim = Simulation.from_config(config)
    report = {
        "pid": os.getpid(),
        "engine_version": __version__,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "source": str(Path(engine.__file__).resolve()),
        "mode": args.mode,
        "step_unit": config.simulation.step_unit,
        "config_checksum": checksum(config.model_dump()),
        "population": args.population,
        "seed": args.seed,
        "companies_per_product": config.simulation.companies_per_product,
        "cb_weekly_budget": str(config.central_bank.weekly_bond_purchase_budget),
        "scaling": "UI override; nominal CB budget unchanged",
        "initialization_seconds": time.perf_counter() - started,
        "requested_weeks": args.weeks,
        "weeks": [],
        "outcome": "RUNNING",
        "timing_note": "Instrumented wall time; inclusive timings overlap. cProfile "
        "is separate. HTTP polls and observer reporting add overhead.",
    }
    runner = server = thread = sock = client = None
    try:
        report["warmup"] = []
        for _ in range(args.warmup):
            tick = time.perf_counter()
            sim.step()
            report["warmup"].append({"week": sim.week, "step_seconds": time.perf_counter() - tick})
            write_json(output / "report.json", report)
            if sim.status != "PAUSED":
                raise RuntimeError(f"Warmup fermato in {sim.status}")
        with Observer(sim) as observer:
            if args.mode == "http":
                before = time.perf_counter()
                runner, server, thread, sock, base = start_http(sim)
                report["runner_server_initialization_seconds"] = time.perf_counter() - before
                client = httpx.Client(base_url=base, timeout=args.max_seconds)
                response = client.get("/")
                response.raise_for_status()
                report["served_ui_bytes"] = len(response.content)
                prefix = f"/api/runs/{sim.run_id}"
                response = client.post(
                    prefix + "/commands",
                    json={
                        "schema_version": 1,
                        "command_id": "probe-speed",
                        "type": "speed",
                        "max_speed": True,
                    },
                )
                response.raise_for_status()
            write_json(output / "report.json", report)
            for _ in range(args.weeks):
                before = time.perf_counter()
                if args.mode == "core":
                    sim.step()
                    elapsed = time.perf_counter() - before
                    snapshot_seconds = None
                    if sim.week in args.snapshot_weeks:
                        at_snapshot = time.perf_counter()
                        sim.snapshot()
                        snapshot_seconds = time.perf_counter() - at_snapshot
                    measurements = {
                        "step_seconds": elapsed,
                        "sampled_snapshot_seconds": snapshot_seconds,
                    }
                else:
                    target = sim.week + 1
                    response = client.post(
                        prefix + "/commands",
                        json={
                            "schema_version": 1,
                            "command_id": f"probe-step-{target}",
                            "type": "step",
                        },
                    )
                    response.raise_for_status()
                    command_seconds = time.perf_counter() - before
                    latencies = []
                    while True:
                        tick = time.perf_counter()
                        response = client.get(prefix + "/snapshot")
                        response.raise_for_status()
                        snapshot = response.json()
                        latencies.append(time.perf_counter() - tick)
                        if snapshot["status"] in {"ERROR", "TERMINATED"} or (
                            snapshot["week"] >= target and snapshot["status"] == "PAUSED"
                        ):
                            break
                        time.sleep(args.poll_seconds)
                    measurements = {
                        "command_to_publication_seconds": time.perf_counter() - before,
                        "command_ack_seconds": command_seconds,
                        "http_read_seconds": latencies,
                        "snapshot_bytes": len(response.content),
                    }
                    for endpoint in ("metrics", "event-history"):
                        tick = time.perf_counter()
                        response = client.get(prefix + "/" + endpoint)
                        response.raise_for_status()
                        measurements[endpoint + "_seconds"] = time.perf_counter() - tick
                        measurements[endpoint + "_bytes"] = len(response.content)
                record = {**observations(sim, observer), **measurements}
                report["weeks"].append(record)
                write_json(output / "report.json", report)
                print(
                    f"{args.mode} N={args.population} week={sim.week} "
                    f"transactions={record['ledger_transactions']}",
                    flush=True,
                )
                if sim.status in {"ERROR", "TERMINATED"}:
                    break
        if args.profile_next and sim.status == "PAUSED":
            if args.mode != "core":
                raise ValueError("cProfile richiede mode core")
            report["profile"] = {"week": sim.week + 1, "functions": profile_step(sim)}
        sim.validate()
        report["full_invariants"] = "verified"
        report["outcome"] = "COMPLETED" if sim.status == "PAUSED" else sim.status
        report["week_reached"] = sim.week
        report["memory_final"] = memory_bytes(os.getpid())
        sim.export_csv(output / "metrics.csv")
        write_json(output / "report.json", report)
        return 0 if report["outcome"] == "COMPLETED" else 2
    except Exception as exc:
        report["outcome"] = "ERROR"
        report["error"] = f"{type(exc).__name__}: {exc}"
        write_json(output / "report.json", report)
        raise
    finally:
        if client:
            client.close()
        if server:
            server.should_exit = True
            thread.join(timeout=10)
        if runner:
            runner.close()
        if sock:
            sock.close()


def supervise(args, argv, *, module="scripts.t10_diagnostics"):
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    # Su Windows l'exe della venv è un redirector: il suo PID ha ~4 MiB e non
    # esegue il lavoro. Avviamo direttamente CPython con i package della venv.
    # -I evita dipendenze accidentali da PYTHONPATH e dal sito utente.
    bootstrap = (
        "import runpy, site, sys; "
        "site.addsitedir(sys.argv.pop(1)); sys.path.insert(0, sys.argv.pop(1)); "
        "module = sys.argv.pop(1); sys.argv[0] = module; "
        "runpy.run_module(module, run_name='__main__')"
    )
    command = [
        sys._base_executable,
        "-I",
        "-c",
        bootstrap,
        sysconfig.get_path("purelib"),
        str(Path.cwd()),
        module,
        *argv,
        "--worker",
    ]
    started = time.monotonic()
    outcome = "EXITED"
    samples = []
    with (output / "process.log").open("w", encoding="utf-8") as log:
        child = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        try:
            while child.poll() is None:
                elapsed = time.monotonic() - started
                memory = memory_bytes(child.pid)
                samples.append({"elapsed": elapsed, "memory": memory})
                if elapsed >= args.max_seconds:
                    outcome = "TIME_LIMIT"
                    break
                if memory and memory["peak"] > args.max_memory_gib * 1024**3:
                    outcome = "MEMORY_LIMIT"
                    break
                time.sleep(0.25)
        finally:
            if child.poll() is None:
                child.kill()  # Soltanto il processo isolato creato da questa sonda.
            child.wait()
    write_json(
        output / "supervisor.json",
        {
            "outcome": outcome,
            "pid": child.pid,
            "exit_code": child.returncode,
            "elapsed_seconds": time.monotonic() - started,
            "command": command[:-1],
            "limits": {"seconds": args.max_seconds, "memory_gib": args.max_memory_gib},
            "samples": samples,
        },
    )
    print(json.dumps({"output": str(output), "outcome": outcome, "exit_code": child.returncode}))
    return child.returncode if outcome == "EXITED" else 3


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/t08-calibrated.yaml")
    parser.add_argument("--population", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--step-unit", choices=("week", "month"), default="week")
    parser.add_argument("--steps", "--weeks", dest="weeks", type=int, default=13)
    parser.add_argument("--warmup", type=int, default=0)
    parser.add_argument("--mode", choices=("core", "http"), default="core")
    parser.add_argument("--snapshot-weeks", type=int, nargs="*", default=[1, 13])
    parser.add_argument("--profile-next", action="store_true")
    parser.add_argument("--poll-seconds", type=float, default=0.1)
    parser.add_argument("--max-seconds", type=float, default=300)
    parser.add_argument("--max-memory-gib", type=float, default=4)
    parser.add_argument("--output", required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if (
        min(args.population, args.weeks, args.poll_seconds, args.max_seconds, args.max_memory_gib)
        <= 0
        or args.seed < 0
    ):
        parser.error("Dimensioni, tempi e memoria positivi; seed non negativo")
    if args.warmup < 0:
        parser.error("--warmup non negativo")
    if args.profile_next and args.mode != "core":
        parser.error("--profile-next richiede --mode core")
    if args.worker:
        return run_worker(args)
    return supervise(args, argv)


if __name__ == "__main__":
    raise SystemExit(main())
