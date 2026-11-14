"""Misura il prodotto locale e verifica la ripresa mensile T17."""

import argparse
import csv
import io
import math
import os
import platform
import sys
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter, sleep

import httpx
import numpy as np

from economic_sim import __version__
from economic_sim.config import DEFAULT_SCENARIO
from scripts.t10_diagnostics import memory_bytes, start_http, supervise, write_json


class EconomicTermination(RuntimeError):
    """Il motore ha pubblicato un arresto economico."""


def distribution(samples):
    ordered = sorted(samples)
    return {
        "count": len(ordered),
        "median": median(ordered),
        "p95": ordered[math.ceil(0.95 * len(ordered)) - 1],
    }


class Probe:
    def __init__(self, client, output, report):
        self.client = client
        self.output = output
        self.report = report
        self.prefix = ""

    def record(self, **fields):
        self.report.update(fields)
        write_json(self.output / "report.json", self.report)

    def request(self, method, path, **kwargs):
        try:
            response = self.client.request(method, path, **kwargs)
        except httpx.RemoteProtocolError:
            if method != "GET" and not path.endswith("/commands"):
                raise
            # Una connessione persistente può chiudersi fra due richieste.
            # I comandi mantengono lo stesso ID anche al secondo invio.
            self.report["http_retries"] = self.report.get("http_retries", 0) + 1
            response = self.client.request(method, path, **kwargs)
        response.raise_for_status()
        return response

    def command(self, name, kind, **fields):
        return self.request(
            "POST",
            self.prefix + "/commands",
            json={"schema_version": 1, "command_id": name, "type": kind, **fields},
        ).json()

    def advance(self, first, last, label):
        rows = self.report.setdefault(label, [])
        for period in range(first, last + 1):
            started = perf_counter()
            self.command(f"{label}-{period}", "step")
            ack_seconds = perf_counter() - started
            reads = []
            while True:
                before = perf_counter()
                snapshot = self.request("GET", self.prefix + "/snapshot").json()
                reads.append(perf_counter() - before)
                if snapshot["status"] in {"PAUSED", "ERROR", "TERMINATED"}:
                    break
                sleep(0.15)
            speed = snapshot["runner"]["effective_steps_per_second"]
            rows.append(
                {
                    "period": snapshot["week"],
                    "status": snapshot["status"],
                    "checksum": snapshot["checksum"],
                    "cycle_seconds": 1 / speed if speed else None,
                    "command_to_observed_seconds": perf_counter() - started,
                    "ack_seconds": ack_seconds,
                    "read_seconds": reads,
                    "memory": memory_bytes(os.getpid()),
                }
            )
            if snapshot["status"] == "TERMINATED":
                rows[-1]["events"] = snapshot["events"]
                self.record()
                return snapshot
            self.record()
            if snapshot["status"] != "PAUSED" or snapshot["week"] != period:
                actual = snapshot["week"]
                status = snapshot["status"]
                error = snapshot["runner"]["error"]
                raise RuntimeError(f"Atteso mese {period}, ricevuto {actual} ({status}): {error}")
        return snapshot

    def checkpoint(self, name, snapshot):
        path = self.output / f"{name}.json"
        before = perf_counter()
        result = self.request(
            "POST",
            self.prefix + "/checkpoints",
            json={"schema_version": 1, "path": str(path)},
        ).json()
        assert result["economic_checksum"] == snapshot["checksum"]
        self.record(
            **{
                name: {
                    "seconds": perf_counter() - before,
                    "bytes": path.stat().st_size,
                    "memory": memory_bytes(os.getpid()),
                }
            }
        )
        return path

    def export(self, name, period):
        content = self.request("GET", self.prefix + "/export/metrics.csv").content
        rows = list(csv.DictReader(io.StringIO(content.decode("utf-8"))))
        assert [int(row["week"]) for row in rows] == list(range(1, period + 1))
        assert all(row["step_unit"] == "month" for row in rows)
        (self.output / f"{name}.csv").write_bytes(content)
        return sha256(content).hexdigest()


def verify(args, probe, service):
    started = perf_counter()
    initial = probe.request(
        "POST",
        "/api/runs",
        json={
            "schema_version": 1,
            "config_path": args.config,
            "seed": args.seed,
            "initial_population": args.population,
        },
    ).json()
    assert initial["step_unit"] == "month" and initial["week"] == 0
    run_id = initial["run_id"]
    sim = service.current(run_id).sim
    probe.prefix = f"/api/runs/{run_id}"
    probe.record(
        initialization_seconds=perf_counter() - started,
        opening_checksum=initial["checksum"],
        firms=len(sim.firms.ids),
        banks=len(sim.banks.ids),
        memory_at_open=memory_bytes(os.getpid()),
    )
    write_json(probe.output / "config.json", sim.config.model_dump())
    if args.months == 0:
        sim.validate()
        probe.record(invariants="verified", checksum=initial["checksum"])
        return
    if args.replay:
        result = probe.command(
            "policy",
            "policy",
            effective_week=13,
            submitted_at="2026-11-14T00:00:00Z",
            patch={"policy_rate": 0.03},
        )
        assert result["effective_week"] == 13
        split = probe.advance(1, 10, "continuous")
        assert split["status"] == "PAUSED"
        path = probe.checkpoint("month10", split)
        expected = probe.advance(11, 24, "continuous")
        assert expected["status"] == "PAUSED"
        sim.validate()
        expected_rng = sim.rng.states()
        expected_csv = probe.export("continuous", 24)
        imported = probe.request(
            "POST", "/api/runs/import", json={"schema_version": 1, "path": str(path)}
        ).json()
        assert imported["run_id"] != run_id and imported["status"] == "PAUSED"
        assert imported["week"] == 10 and imported["pending_commands"] == split["pending_commands"]
        assert imported["checksum"] == split["checksum"]
        probe.prefix = f"/api/runs/{imported['run_id']}"
        resumed = probe.advance(11, 24, "resumed")
        assert resumed["status"] == "PAUSED"
        restored = service.current(imported["run_id"]).sim
        restored.validate()
        assert expected["checksum"] == resumed["checksum"]
        assert [row["checksum"] for row in probe.report["continuous"][10:]] == [
            row["checksum"] for row in probe.report["resumed"]
        ]
        assert expected_rng == restored.rng.states()
        assert expected_csv == probe.export("resumed", 24)
        assert float(resumed["central_bank_controls"]["policy_rate"]) == 0.03
        probe.record(replay_verified=True, checksum=resumed["checksum"], csv=expected_csv)
        return

    final = probe.advance(1, args.months, "months")
    last_period = final["week"]
    probe.record(
        metrics_csv_sha256=probe.export("metrics", last_period),
        checksum=final["checksum"],
        archive_bytes=sum(
            file.stat().st_size for file in sim._archive.path.parent.iterdir() if file.is_file()
        ),
    )
    if not args.skip_checkpoint and final["status"] == "PAUSED":
        probe.checkpoint("checkpoint", final)
    sim.validate()
    rows = probe.report["months"]
    probe.record(
        invariants="verified",
        cycle_seconds=distribution([row["cycle_seconds"] for row in rows]),
        ack_seconds=distribution([row["ack_seconds"] for row in rows]),
        read_seconds=distribution([sample for row in rows for sample in row["read_seconds"]]),
    )
    if final["status"] == "TERMINATED":
        raise EconomicTermination(f"Arresto economico al mese {last_period}")


def run_worker(args):
    archive_dir = str(args.output.resolve())
    os.environ.update(TMP=archive_dir, TEMP=archive_dir, TMPDIR=archive_dir)
    report = {
        "engine": __version__,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "population": args.population,
        "seed": args.seed,
        "requested_months": args.months,
        "outcome": "RUNNING",
    }
    write_json(args.output / "report.json", report)
    try:
        _, server, thread, sock, base = start_http()
        try:
            with httpx.Client(
                base_url=base,
                trust_env=False,
                timeout=args.max_seconds,
                limits=httpx.Limits(keepalive_expiry=2),
            ) as client:
                probe = Probe(client, args.output, report)
                verify(args, probe, server.config.app.state.service)
                probe.record(outcome="COMPLETED", final_memory=memory_bytes(os.getpid()))
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            sock.close()
    except Exception as exc:
        terminated = isinstance(exc, EconomicTermination)
        report.update(
            outcome="TERMINATED" if terminated else "FAILED",
            error=f"{type(exc).__name__}: {exc}",
        )
        write_json(args.output / "report.json", report)
        if terminated:
            return 2
        raise
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Nuova directory sotto runs/")
    parser.add_argument("--config", default=DEFAULT_SCENARIO)
    parser.add_argument("--population", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--months", type=int, default=60, help="0 verifica solo l'apertura")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--skip-checkpoint", action="store_true")
    parser.add_argument("--max-seconds", type=float, default=1800)
    parser.add_argument("--max-memory-gib", type=float, default=2)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(Path("runs").resolve()):
        parser.error("output deve essere sotto runs/")
    if args.months < 0:
        parser.error("i mesi devono essere almeno zero")
    if not all(math.isfinite(n) and n > 0 for n in (args.max_seconds, args.max_memory_gib)):
        parser.error("i limiti devono essere positivi e finiti")
    if args.replay:
        args.months = 24
    if args.worker:
        return run_worker(args)
    return supervise(args, sys.argv[1:], module=__spec__.name)


if __name__ == "__main__":
    raise SystemExit(main())
