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
    targets = np.zeros(len(sim.firms.ids))
    replacement = np.zeros_like(targets)
    sim.expansion_projects = {}
    demand = firms.column("previous_orders")
    depreciation = sim.products[10].depreciation
    threshold = cfg.expansion_demand_periods
    prior = {market.market_id: market for market in previous_markets} if threshold else {}
    spare_workers = (
        np.count_nonzero(sim.people.column("active") & (sim.people.column("employer_id") == NO_ID))
        if threshold
        else 0
    )
    price = capital_price(sim) if threshold else ZERO
    for row in np.flatnonzero(firms.column("active")):
        firm = int(firms.ids[row])
        capital = sim.physical.quantity(firm, 11, "installed_capital")
        product = sim.products[int(firms.column("product_id")[row]) - 1]
        desired_capital = demand[row] / product.capacity_per_capital
        expansion = min(capital * cfg.investment_max_growth, max(0, desired_capital - capital))
        replacement[row] = capital * depreciation
        targets[row] = replacement[row]
        if not threshold:
            targets[row] += expansion
        elif sim.expansion_streak[row] >= threshold and expansion > 0:
            market = prior.get(product.name)
            if market is None or market.transacted_price is None:
                continue
            productivity = firms.column("productivity")[row]
            extra_output = min(
                expansion * product.capacity_per_capital, spare_workers * productivity
            )
            if product.kind == "resource":
                reserve = sim.physical.quantity(firm, product.id, "natural_reserve")
                extra_output = min(
                    extra_output, max(0, reserve - capital * product.capacity_per_capital)
                )
            unit_cost = firms.column("offered_wage")[row] / productivity
            for name, coefficient in product.recipe.items():
                if coefficient <= 0:
                    continue
                available = prior[name].residual_supply if name in prior else 0.0
                extra_output = min(extra_output, available / coefficient)
                unit_cost += coefficient * sim.reference_prices[sim.product_by_name[name].id - 1]
            expansion = extra_output / product.capacity_per_capital
            expected_price = min(float(market.transacted_price), firms.column("offered_price")[row])
            capex = money(Decimal(str(expansion)) * price)
            increment = money(str(extra_output * (expected_price - unit_cost))) - money(
                capex * Decimal(str(depreciation))
            )
            extra_cash = money(str(extra_output * unit_cost))
            if (
                capex > ZERO
                and increment * (2 * sim.config.simulation.steps_per_year) > capex + extra_cash
            ):
                targets[row] += expansion
                sim.expansion_projects[firm] = increment
    sim.investment_targets = targets
    sim.replacement_targets = replacement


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
