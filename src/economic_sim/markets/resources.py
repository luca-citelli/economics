"""Input acquistati dopo l'estrazione; le estrattive li useranno in t+1."""

import numpy as np

from economic_sim.agents.firms import resource_requirements
from economic_sim.agents.households import allocate_budgets
from economic_sim.contracts import Order
from economic_sim.markets.goods import clear_market
from economic_sim.money import money


def buy_resources(sim):
    orders = {p: [] for p in (8, 9, 10)}
    firms = sim.firms
    active = firms.column("active")
    extractive = firms.column("extractive")
    productivity = firms.column("productivity")
    product_ids = firms.column("product_id")
    prices = firms.column("offered_price")
    max_prices = {p: money(str(max(prices[product_ids == p]))) for p in orders}
    for row, firm_id in enumerate(firms.ids):
        firm = int(firm_id)
        if not active[row]:
            continue
        output = min(sim.production_targets[row], sim.paid_workers[row] * productivity[row])
        # Senza scorte le estrattive devono poter riavviare il ciclo successivo con cassa reale.
        if extractive[row]:
            product = sim.products[int(product_ids[row]) - 1]
            output = min(
                sim.physical.quantity(firm, 11, "installed_capital") * product.capacity_per_capital,
                sim.production_targets[row],
            )
        requirements = resource_requirements(sim, row, output, replenish=True)
        quantities = np.array([requirements.get(p, 0.0) for p in (8, 9, 10)])
        costs = quantities * sim.reference_prices[7:10]
        free = sim.ledger.available(sim.deposits[firm].asset)
        total_cost = costs.sum()
        if total_cost > float(free):
            costs *= float(free) / total_cost
        budgets = allocate_budgets(costs, free)
        for col, p in enumerate(orders):
            orders[p].append(
                Order(
                    buyer_id=firm,
                    product_id=p,
                    quantity=float(quantities[col]),
                    budget=budgets[col],
                    max_price=max_prices[p],
                    week=sim.week,
                )
            )
    for p in (8, 9, 10):
        sim.market_results.append(clear_market(sim, p, orders[p], stream="resources"))
