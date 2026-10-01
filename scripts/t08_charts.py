"""Genera i grafici T08 dai CSV dei cinque seed, senza dati simulati a mano."""

import csv
import statistics
from pathlib import Path
from xml.sax.saxutils import escape

SEEDS = (11, 23, 37, 42, 59)
ROOT = Path("runs/t08-scenarios")
DEST = Path("docs/reports/figures")


def weekly_medians(scenario, key):
    runs = []
    for seed in SEEDS:
        path = ROOT / f"{scenario}-seed{seed}-n100.csv"
        with path.open(encoding="utf-8", newline="") as stream:
            runs.append(list(csv.DictReader(stream)))
    assert all(len(run) == 78 for run in runs)
    return [statistics.median(float(run[week][key]) for run in runs) for week in range(78)]


def chart(name, title, key, series, ymin, ymax, ylabel):
    width, height = 820, 400
    left, top, right, bottom = 80, 45, 30, 55
    plot_width = width - left - right
    plot_height = height - top - bottom
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">',
        f"<title>{escape(title)}</title>",
        '<rect width="100%" height="100%" fill="#fff"/>',
        f'<text x="{left}" y="25" font-size="17" font-family="sans-serif">{escape(title)}</text>',
    ]
    for value in (ymin, (ymin + ymax) / 2, ymax):
        y = top + plot_height * (ymax - value) / (ymax - ymin)
        parts.append(
            f'<path d="M{left} {y:.1f}H{width - right}" stroke="#dde3e8"/>'
            f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" '
            f'font-size="12" font-family="sans-serif">{value:.2f}</text>'
        )
    for week in (1, 26, 52, 65, 78):
        x = left + plot_width * (week - 1) / 77
        parts.append(
            f'<text x="{x:.1f}" y="{height - 25}" text-anchor="middle" '
            f'font-size="12" font-family="sans-serif">{week}</text>'
        )
    shock_x = left + plot_width * 52 / 77
    parts.append(
        f'<path d="M{shock_x:.1f} {top}V{height - bottom}" stroke="#999" stroke-dasharray="4 4"/>'
    )
    for index, (scenario, label, color) in enumerate(series):
        values = weekly_medians(scenario, key)
        points = " ".join(
            f"{left + plot_width * week / 77:.1f},"
            f"{top + plot_height * (ymax - min(ymax, max(ymin, value))) / (ymax - ymin):.1f}"
            for week, value in enumerate(values)
        )
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.4"/>'
        )
        parts.append(
            f'<path d="M{width - 210} {top + 18 * index}h20" stroke="{color}" stroke-width="3"/>'
            f'<text x="{width - 184}" y="{top + 4 + 18 * index}" '
            f'font-size="12" font-family="sans-serif">{escape(label)}</text>'
        )
    parts.append(
        f'<text x="{width / 2}" y="{height - 5}" text-anchor="middle" '
        'font-size="12" font-family="sans-serif">Settimana</text>'
        f'<text transform="translate(18,{height / 2}) rotate(-90)" text-anchor="middle" '
        f'font-size="12" font-family="sans-serif">{escape(ylabel)}</text>'
        "</svg>"
    )
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / name).write_text("\n".join(parts) + "\n", encoding="utf-8")


def main():
    chart(
        "T08_energy_satisfaction.svg",
        "Shock energia: soddisfazione primaria (mediana di 5 seed)",
        "primary_satisfaction",
        (("base", "Base", "#2064a4"), ("energy", "Energia −30%", "#d05b35")),
        0,
        1,
        "Quota soddisfatta",
    )
    chart(
        "T08_energy_output.svg",
        "Shock energia: produzione fisica (mediana di 5 seed)",
        "wholesale_energy.output",
        (("base", "Base", "#2064a4"), ("energy", "Energia −30%", "#d05b35")),
        0,
        1500,
        "Unità energia ingrosso",
    )


if __name__ == "__main__":
    main()
