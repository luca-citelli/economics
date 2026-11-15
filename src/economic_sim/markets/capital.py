"""Investimenti con cassa disponibile: pianificazione anticipata, installazione differita."""

from collections import defaultdict
from decimal import Decimal

import numpy as np

from economic_sim.accounting.settlement import SettlementError
from economic_sim.agents.state import NO_ID
from economic_sim.contracts import Order
from economic_sim.markets.goods import clear_market
from economic_sim.money import ZERO, money, money_context


def capital_price(sim):
    firms = sim.firms
    return money(str(max(firms.column("offered_price")[firms.column("product_id") == 11])))


def investment_cash(sim, row):
    wages = sim.firms.column("planned_workers")[row] * sim.firms.column("offered_wage")[row]
    buffer = money(
        str((wages + float(sim.input_costs[row])) * sim.config.real_economy.investment_buffer_weeks)
    )
    firm = int(sim.firms.ids[row])
    return max(ZERO, sim.ledger.available(sim.deposits[firm].asset) - buffer)


def record_capacity_pressure(sim):
    firms = sim.firms
    capacity = sim.opening_capacity
    pressure = (
        firms.column("active")
        & (capacity > 0)
        & (sim.output >= 0.9 * capacity)
        & (firms.column("previous_orders") > capacity)
        & (firms.column("previous_unfilled") > 0)
    )
    threshold = sim.config.real_economy.expansion_demand_periods
    sim.expansion_streak = np.where(pressure, np.minimum(sim.expansion_streak + 1, threshold), 0)


@money_context
def plan_investment(sim, previous_markets=()):
    firms, cfg = sim.firms, sim.config.real_economy
    active = firms.column("active")
    products = firms.column("product_id") - 1
    physical = sim.physical
    capital = physical.quantities_at(
        sim._firm_physical_rows, physical.product_rows[11], "installed_capital"
    )
    capacity_per_capital = np.array([p.capacity_per_capital for p in sim.products])[products]
    desired_capital = firms.column("previous_orders") / capacity_per_capital
    expansion = np.minimum(
        capital * cfg.investment_max_growth, np.maximum(0, desired_capital - capital)
    )
    depreciation = sim.products[10].depreciation
    replacement = np.where(active, capital * depreciation, 0.0)
    targets = replacement.copy()
    sim.expansion_projects = {}
    sim.investment_targets = targets
    sim.replacement_targets = replacement
    threshold = cfg.expansion_demand_periods
    if not threshold:
        targets[active] += expansion[active]
        return

    rows = np.flatnonzero(active & (sim.expansion_streak >= threshold) & (expansion > 0))
    if not rows.size:
        return
    prior = {market.market_id: market for market in previous_markets}
    market_prices = {
        name: float(market.transacted_price)
        for name, market in prior.items()
        if market.transacted_price is not None
    }
    last_prices = np.array([market_prices.get(p.name, np.nan) for p in sim.products])
    rows = rows[~np.isnan(last_prices[products[rows]])]
    if not rows.size:
        return
    product_indices = products[rows]
    spare_workers = np.count_nonzero(
        sim.people.column("active") & (sim.people.column("employer_id") == NO_ID)
    )
    productivity = firms.column("productivity")[rows]
    capacity = capacity_per_capital[rows]
    extra_output = np.minimum(expansion[rows] * capacity, spare_workers * productivity)
    unit_cost = firms.column("offered_wage")[rows] / productivity
    for index in np.unique(product_indices):
        product = sim.products[index]
        group = np.flatnonzero(product_indices == index)
        if product.kind == "resource":
            group_rows = rows[group]
            reserve = physical.quantities_at(
                sim._firm_physical_rows[group_rows],
                physical.product_rows[product.id],
                "natural_reserve",
            )
            extra_output[group] = np.minimum(
                extra_output[group], np.maximum(0, reserve - capital[group_rows] * capacity[group])
            )
        # Somme nello stesso ordine della ricetta prima della quantizzazione.
        for name, coefficient in product.recipe.items():
            if coefficient <= 0:
                continue
            available = prior[name].residual_supply if name in prior else 0.0
            extra_output[group] = np.minimum(extra_output[group], available / coefficient)
            unit_cost[group] += coefficient * sim.reference_prices[sim.product_by_name[name].id - 1]

    quantity = extra_output / capacity
    expected_price = np.minimum(last_prices[product_indices], firms.column("offered_price")[rows])
    margin = extra_output * (expected_price - unit_cost)
    extra_cash = extra_output * unit_cost
    price = capital_price(sim)
    horizon = 2 * sim.config.simulation.steps_per_year
    depreciation = Decimal(str(depreciation))
    for pos in np.flatnonzero(quantity > 0):
        capex = money(Decimal(str(quantity[pos])) * price)
        increment = money(str(margin[pos])) - money(capex * depreciation)
        if capex > ZERO and increment * horizon > capex + money(str(extra_cash[pos])):
            row = rows[pos]
            targets[row] += quantity[pos]
            sim.expansion_projects[int(firms.ids[row])] = increment


@money_context
def buy_capital(sim):
    orders = []
    max_price = capital_price(sim)
    advances = {}
    projects = sim.expansion_projects
    supplies = {}
    if (
        projects
        and sim.config.execution.phases["planning_credit"]
        and sim.config.execution.profile != "real_economy"
    ):
        supplies = {
            int(firm): sim.physical.available(int(firm), 11)
            for firm in sim.firms.ids[
                sim.firms.column("active") & (sim.firms.column("product_id") == 11)
            ]
        }
    total_supply = sum(supplies.values())
    for row, firm_id in enumerate(sim.firms.ids):
        firm = int(firm_id)
        if sim.investment_targets[row] <= 0:
            continue
        available = investment_cash(sim, row)
        planned = money(Decimal(str(sim.investment_targets[row])) * max_price)
        if firm in projects and total_supply > supplies.get(firm, 0):
            replacement_cost = money(Decimal(str(sim.replacement_targets[row])) * max_price)
            sellable = money(Decimal(str(total_supply - supplies.get(firm, 0))) * max_price)
            gap = min(planned, sellable) - available
            if available >= replacement_cost and gap > ZERO:
                cash_flow = projects[firm]
                loan = sim.finance.request_credit(
                    f"expansion:{sim.week}:{firm}",
                    firm,
                    gap,
                    annual_income=cash_flow * sim.config.simulation.steps_per_year,
                    purpose="capacity_expansion",
                    project_cash_flow=cash_flow,
                )
                if loan.granted:
                    advances[firm] = loan, available
                    available += loan.granted
        budget = min(available, planned)
        orders.append(
            Order(
                buyer_id=firm,
                product_id=11,
                quantity=float(sim.investment_targets[row]),
                budget=budget,
                max_price=max_price,
                week=sim.week,
            )
        )
    result = clear_market(sim, 11, orders, stream="resources", destination="pending_capital")
    sim.market_results.append(result)
    if sim.config.real_economy.expansion_demand_periods:
        purchased = defaultdict(float)
        spent = defaultdict(lambda: ZERO)
        for trade in result.trades:
            purchased[trade.buyer_id] += trade.quantity
            spent[trade.buyer_id] += trade.total_cost
        for firm, (loan, cash) in advances.items():
            unused = loan.granted - max(ZERO, spent[firm] - cash)
            if unused <= ZERO:
                continue
            try:
                sim.settlement.repay_loan(
                    f"unused:{loan.request_id}", loan.request_id, unused, week=sim.week
                )
            except SettlementError as exc:
                if exc.code not in {"bank_settlement_failure", "insufficient_customer_funds"}:
                    raise
                sim.events.append(f"unused_expansion_credit:{firm}:{unused}")
        replaced = sum(
            min(q, sim.replacement_targets[sim.firms.id_to_row[firm]])
            for firm, q in purchased.items()
        )
        sim.investment_activity = {
            "expansion_projects": len(projects),
            "replacement_capital_purchased": replaced,
            "expansion_capital_purchased": max(0.0, sum(purchased.values()) - replaced),
        }
    return sum((t.total_cost for t in result.trades), ZERO)
