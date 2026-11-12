"""Riepilogo compatto dei report T10; nessuna simulazione eseguita."""

import argparse
import json
from pathlib import Path

import numpy as np

from scripts.t10_diagnostics import write_json


def distribution(values):
    return (
        {
            "samples": len(values),
            "median": float(np.median(values)),
            "p95": float(np.percentile(values, 95)),
            "max": max(values),
        }
        if values
        else None
    )


def summarize(directory):
    report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
    supervisor = json.loads((directory / "supervisor.json").read_text(encoding="utf-8"))
    rows = report["weeks"]
    pid_verified = report.get("pid") is not None and report["pid"] == supervisor.get("pid")
    result = {
        "source": str(directory),
        "mode": report["mode"],
        "population": report["population"],
        "config_checksum": report["config_checksum"],
        "outcome": report["outcome"],
        "supervisor_outcome": supervisor["outcome"],
        "full_invariants": report.get("full_invariants"),
        "weeks": [row["week"] for row in rows],
        "warmup_weeks": len(report.get("warmup", [])),
        "supervisor_pid_verified": pid_verified,
        "supervisor_peak_bytes": max(
            (s["memory"]["peak"] for s in supervisor["samples"] if s["memory"]), default=None
        )
        if pid_verified
        else None,
        "worker_peak_bytes": max(
            [row["memory_bytes"]["peak"] for row in rows if row.get("memory_bytes")]
            + ([report["memory_final"]["peak"]] if report.get("memory_final") else []),
            default=None,
        ),
        "snapshot_seconds": {
            row["week"]: row["sampled_snapshot_seconds"]
            for row in rows
            if row.get("sampled_snapshot_seconds") is not None
        },
    }
    for key in ("step_seconds", "command_to_publication_seconds", "command_ack_seconds"):
        result[key] = distribution([row[key] for row in rows if key in row])
    result["http_read_seconds"] = distribution(
        [x for row in rows for x in row.get("http_read_seconds", [])]
    )
    result["observations"] = [
        {
            k: row.get(k)
            for k in (
                "week",
                "metrics",
                "ledger_transactions",
                "physical_entries",
                "snapshot_bytes",
            )
        }
        | {"labor_totals": row["labor"]["totals"] if row["labor"] else None}
        for row in rows
    ]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output già esistente")
    results = [summarize(path) for path in args.inputs]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.output, {"schema_version": 1, "runs": results})
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
