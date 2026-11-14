import argparse
import json
import sys
from pathlib import Path

import yaml

from economic_sim import Simulation
from economic_sim.checkpoint import migrate_checkpoint
from economic_sim.config import DEFAULT_SCENARIO, load_config
from economic_sim.serialization import canonical_value


def main(argv=None):
    parser = argparse.ArgumentParser(description="Simulatore economico locale")
    subparsers = parser.add_subparsers(dest="command", required=True)
    serve = subparsers.add_parser("serve", help="Avvia API locale con un solo worker")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument(
        "--project-dir", type=Path, default=Path.cwd(), help="Directory con configs/ e runs/"
    )
    validate = subparsers.add_parser("validate", help="Valida scenario e catalogo")
    validate.add_argument("config", type=Path)
    init = subparsers.add_parser("init", help="Costruisce e verifica lo stato iniziale")
    init.add_argument("config", type=Path)
    init.add_argument("--output", type=Path, help="Riepilogo JSON con bilanci e registro fisico")
    run = subparsers.add_parser("run", help="Esegue N mesi del profilo incrementale")
    run.add_argument("config", type=Path)
    run.add_argument("--steps", type=int, required=True)
    run.add_argument("--csv", type=Path, required=True)
    run.add_argument("--output", type=Path, help="Metriche finali, checksum e fasi JSON")
    for action in (validate, init, run):
        action.add_argument("--population", type=int, help="Numero di persone")
        action.add_argument("--banks", type=int, help="Numero di banche")
        action.add_argument("--seed", type=int, help="Seed della simulazione")
        action.add_argument(
            "--step-unit",
            choices=("month", "week"),
            default="month",
            help="Cadenza del run (default: month; week per gli scenari storici)",
        )
    migrate = subparsers.add_parser(
        "migrate-checkpoint", help="Converte un checkpoint v1 del motore 0.7.0 in un nuovo file v2"
    )
    migrate.add_argument("source", type=Path, metavar="ORIGINE")
    migrate.add_argument("destination", type=Path, metavar="DESTINAZIONE")
    args = parser.parse_args(argv)
    try:
        if args.command == "serve":
            if not 1 <= args.port <= 65535:
                raise ValueError("Porta fuori intervallo")
            import uvicorn

            from economic_sim.api import WEB, create_app

            project_dir = args.project_dir.resolve()
            if not (project_dir / DEFAULT_SCENARIO).is_file():
                raise ValueError("Scenario T16 mancante: indicare --project-dir con configs/")
            if not (WEB / "index.html").is_file():
                raise ValueError("Frontend mancante: compilare la UI e reinstallare il package")
            uvicorn.run(create_app(project_dir), host="127.0.0.1", port=args.port, workers=1)
            return 0
        if args.command == "migrate-checkpoint":
            fingerprint = migrate_checkpoint(args.source, args.destination)
            print(f"Checkpoint v2 scritto in {args.destination}. Checksum: {fingerprint}")
            return 0
        config = load_config(
            args.config,
            step_unit=args.step_unit,
            initial_population=args.population,
            initial_banks=args.banks,
            seed=args.seed,
        )
        if args.command == "validate":
            print(f"Configurazione valida: 11 prodotti, profilo {config.execution.profile}.")
            return 0
        sim = Simulation.from_config(config)
        if args.command == "run":
            if args.steps <= 0:
                raise ValueError("--steps deve essere positivo")
            for _ in range(args.steps):
                sim.step()
                if sim.status == "TERMINATED":
                    break
            sim.validate()
            sim.export_csv(args.csv)
            summary = {
                "snapshot": json.loads(sim.snapshot().model_dump_json()),
                "phase_trace": sim.phase_trace,
                "profile": config.execution.profile,
                "invariants": "verified",
                "firms": sim.firm_diagnostics(),
                "equity_auctions": canonical_value(sim.equity.last_results),
                "liquidations": sim.crisis.liquidations,
                "resolved_banks": sorted(sim.crisis.resolved_banks),
                "market_ids": [market.market_id for market in sim.market_results],
                "event_history": [canonical_value(row) for row in sim.event_history],
            }
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(
                    json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8",
                )
            period = "mesi verificati" if args.step_unit == "month" else "settimane verificate"
            print(f"{sim.week} {period}. CSV: {args.csv}")
            return 0
        summary = sim.diagnostic_summary()
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                encoding="utf-8",
            )
        else:
            print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))
        period = "Mese" if args.step_unit == "month" else "Settimana"
        print(f"{period} 0. Checksum: {sim.economic_checksum()}", file=sys.stderr)
        return 0
    except (ValueError, OSError, yaml.YAMLError) as exc:
        print(f"Errore: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
