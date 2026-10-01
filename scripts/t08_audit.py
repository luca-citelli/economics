"""Audit dei CSV reali T08: numeri finiti, bridge PIL e righe complete."""

import argparse
import csv
import math
from decimal import Decimal
from pathlib import Path


def audit(path):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for week, row in enumerate(rows, 1):
        if int(row["week"]) != week:
            raise ValueError(f"{path}: settimana {week} mancante o duplicata")
        for key, value in row.items():
            if not value:
                continue
            try:
                number = float(value)
            except ValueError as exc:
                raise ValueError(f"{path} settimana {week}: {key} non numerico") from exc
            if not math.isfinite(number):
                raise ValueError(f"{path} settimana {week}: {key} non finito")
        if row.get("gdp_discrepancy") and Decimal(row["gdp_discrepancy"]) != 0:
            raise ValueError(f"{path} settimana {week}: bridge PIL non riconciliato")
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    args = parser.parse_args()
    files = [file for path in args.paths for file in sorted(path.glob("*.csv"))]
    if not files:
        parser.error("Nessun CSV trovato")
    count = sum(audit(file) for file in files)
    print(f"{len(files)} CSV, {count} settimane: finiti e bridge PIL riconciliato")


if __name__ == "__main__":
    main()
