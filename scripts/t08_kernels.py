"""Equivalenza e tempi di kernel scalari/NumPy con dati già preparati."""

import json
import statistics
import time
from functools import partial
from pathlib import Path

import numpy as np

from economic_sim.agents.decisions import consumption_budgets, potential_output


def scalar_budget(needs, prices, free, income, saving):
    result = np.zeros((len(free), 7))
    for row in range(len(free)):
        costs = [needs[row, col] * prices[col] for col in range(6)]
        primary_cost = sum(costs[:3])
        primary = min(free[row], primary_cost)
        target_saving = income[row] * saving[row]
        buffer = 2 * primary_cost * (1 + saving[row])
        from_income = max(0, income[row] - target_saving - primary)
        from_wealth = 0.05 * max(0, free[row] - income[row] - buffer - target_saving)
        discretionary = min(free[row] - primary, from_income + from_wealth)
        secondary_cost = sum(costs[3:])
        secondary = min(discretionary, secondary_cost)
        for col in range(3):
            result[row, col] = primary * costs[col] / primary_cost if primary_cost else 0
            result[row, col + 3] = (
                secondary * costs[col + 3] / secondary_cost if secondary_cost else 0
            )
        result[row, 6] = discretionary - secondary
    return result


def scalar_output(capital, capacity, productivity, workers, inputs, recipes, reserve, extractive):
    result = []
    for row in range(len(capital)):
        limits = [capital[row] * capacity[row], productivity[row] * workers[row]]
        limits.extend(
            inputs[row, col] / recipes[row, col] for col in range(3) if recipes[row, col] > 0
        )
        if extractive[row]:
            limits.append(reserve[row])
        result.append(max(0, min(limits)))
    return np.array(result)


def median_time(call, repeats):
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        call()
        samples.append(time.perf_counter() - start)
    return statistics.median(samples)


def main():
    report = []
    for size, repeats in ((1000, 30), (10000, 10)):
        rng = np.random.default_rng(73)
        needs = rng.uniform(0, 10, (size, 11))
        prices = rng.uniform(1, 10, 11)
        free, income = rng.uniform(0, 200, (2, size))
        saving = rng.uniform(0, 1, size)
        nbudget = partial(consumption_budgets, needs, prices, free, income, saving, 2, 0.05)
        sbudget = partial(scalar_budget, needs, prices, free, income, saving)

        np.testing.assert_allclose(nbudget(), sbudget(), rtol=1e-12, atol=1e-9)
        capital, capacity, productivity, workers, reserve = rng.uniform(0, 100, (5, size))
        recipes = rng.uniform(0, 2, (size, 3))
        recipes[rng.random((size, 3)) < 0.5] = 0
        inputs = rng.uniform(0, 100, (size, 3))
        extractive = rng.random(size) > 0.5
        args = (capital, capacity, productivity, workers, inputs, recipes, reserve, extractive)
        noutput = partial(potential_output, *args)
        soutput = partial(scalar_output, *args)

        np.testing.assert_allclose(noutput(), soutput(), rtol=1e-12, atol=1e-9)
        for name, scalar, numpy in (("budget", sbudget, nbudget), ("output", soutput, noutput)):
            scalar_seconds = median_time(scalar, repeats)
            numpy_seconds = median_time(numpy, repeats)
            report.append(
                {
                    "kernel": name,
                    "rows": size,
                    "repeats": repeats,
                    "scalar_median_seconds": scalar_seconds,
                    "numpy_median_seconds": numpy_seconds,
                    "scalar_over_numpy": scalar_seconds / numpy_seconds,
                    "input_preparation_included": False,
                    "equivalent": True,
                }
            )
    path = Path("runs/t08-kernels.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
