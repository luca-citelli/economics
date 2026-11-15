"""Metriche di periodo derivate da scambi, stato fisico e ledger autorevole."""

import csv
import io
from collections import defaultdict
from pathlib import Path

import numpy as np

from economic_sim.accounting.ledger import AccountKind
from economic_sim.money import ZERO, money, money_context


def _gini_nonnegative(values):
    """Gini solo per redditi >= 0; massa nulla rende il rapporto indefinito."""
    values = np.asarray(values, dtype=np.float64)
    if not len(values) or np.any(values < 0):
        return None
    total = float(values.sum())
    if total == 0:
        return None
    ranked = np.sort(values)
    return float(
        2 * np.dot(np.arange(1, len(values) + 1), ranked) / (len(values) * total)
        - (len(values) + 1) / len(values)
    )


@money_context
def household_income_from_ledger(sim, journal_start):
    """Flussi maturati nella settimana, non variazione dei depositi."""
    income = defaultdict(lambda: ZERO)
    by_source = defaultdict(lambda: ZERO)
    taxes = defaultdict(lambda: ZERO)
    purposes = {"wage_income", "deposit_interest", "dividends"}
    for tx in sim.ledger._journal.iter_range(journal_start, len(sim.ledger._journal)):
        for posting in tx.postings:
            account = sim.ledger.accounts[posting.account_id]
            if account.entity_id not in sim.people.id_to_row:
                continue
            if account.kind == AccountKind.INCOME and account.purpose in purposes:
                amount = -posting.debit
                income[account.entity_id] += amount
                by_source[account.purpose] += amount
            elif account.kind == AccountKind.EXPENSE and account.purpose == "labor_tax":
                income[account.entity_id] -= posting.debit
                taxes[account.entity_id] += posting.debit
    return income, by_source, taxes


@money_context
def credit_flows_from_ledger(sim, journal_start):
    granted = repaid = ZERO
    for tx in sim.ledger._journal.iter_range(journal_start, len(sim.ledger._journal)):
        if tx.phase != "credit" or tx.reason not in {"Erogazione", "Rimborso capitale"}:
            continue
        amount = sum(
            (
                posting.debit
                for posting in tx.postings
                if sim.ledger.accounts[posting.account_id].purpose == "loan"
                and sim.ledger.accounts[posting.account_id].kind == AccountKind.ASSET
            ),
            ZERO,
        )
        if tx.reason == "Erogazione":
            granted += amount
        else:
            repaid -= amount
    return granted, repaid


@money_context
def firm_accounts(sim):
    inventory = revenue = cogs = profit = ZERO
    for firm in sim.firms.id_to_row:
        inventory += sim.ledger.purpose_balance(firm, "inventory")
        revenue += sim.ledger.purpose_balance(firm, "sales")
        cogs += sim.ledger.purpose_balance(firm, "cost_of_sales")
        profit += sim.ledger.net_income(firm)
    return inventory, revenue, cogs, profit


def initialize_metrics(sim):
    sim.base_prices = np.array([float(p.opening_price) for p in sim.products])
    sim.cpi_prices = sim.base_prices[:7].copy()
    sim.cpi_ages = np.zeros(7, dtype=np.int64)
    sim.cpi_history = [100.0]
    sim.history = []
    sim.weekly_metrics = {}


@money_context
def collect(
    sim,
    start_accounts,
    consumption,
    investment,
    depreciation,
    spoilage,
    labor,
    journal_start,
    start_rejections,
):
    result = {**sim.period_index(), **sim.monetary_metrics(), **labor}
    periods = sim.config.simulation.steps_per_year
    monthly = sim.config.simulation.step_unit == "month"
    frequency = "monthly" if monthly else "weekly"
    duration = "months" if monthly else "weeks"
    employed = int((sim.people.column("employer_id") != -1).sum())
    n = len(sim.people.ids)
    ratios = sim.people.column("satisfaction")
    income_by_person, income_by_source, tax_by_person = household_income_from_ledger(
        sim, journal_start
    )
    disposable_income = sum(income_by_person.values(), ZERO)
    # La trattenuta salariale è già sottratta nei flussi individuali.
    income_values = np.array([float(income_by_person[int(i)]) for i in sim.people.ids])
    gross_income_values = np.array(
        [float(income_by_person[int(i)] + tax_by_person[int(i)]) for i in sim.people.ids]
    )
    sheets = sim.ledger.balance_sheets()
    wealth_values = np.array([float(sheets[int(i)]["equity"]) for i in sim.people.ids])
    wealth_total = float(wealth_values.sum())
    wealth_top_count = max(1, int(np.ceil(0.1 * n)))
    deposits = np.array(
        [float(sim.ledger.balance(sim.deposits[int(i)].asset)) for i in sim.people.ids]
    )
    credit_granted, principal_repaid = credit_flows_from_ledger(sim, journal_start)
    outstanding = [
        (loan, sim.ledger.balance(loan.asset_account))
        for loan in sim.loans.values()
        if sim.ledger.balance(loan.asset_account) > ZERO
    ]
    outstanding_total = sum((amount for _, amount in outstanding), ZERO)
    new_loans = [(loan, amount) for loan, amount in outstanding if loan.originated_week == sim.week]
    new_total = sum((amount for _, amount in new_loans), ZERO)
    bank_assets = sum((sheets[int(i)]["assets"] for i in sim.banks.ids), ZERO)
    bank_equity = sum((sheets[int(i)]["equity"] for i in sim.banks.ids), ZERO)
    result.update(
        population=n,
        employed=employed,
        labor_force=n,
        unemployment_rate=1 - employed / n,
        primary_satisfaction=float(ratios[:, :3].min(axis=1).mean()),
        primary_coverage=float(
            np.mean(ratios[:, :3].min(axis=1) >= sim.config.real_economy.deprivation_threshold)
        ),
        deprived_count=int(
            np.count_nonzero(
                ratios[:, :3].min(axis=1) < sim.config.real_economy.deprivation_threshold
            )
        ),
        **{f"deprivation_{duration}_mean": float(sim.people.column("deprivation_weeks").mean())},
        income_mean=float(income_values.mean()),
        income_median=float(np.median(income_values)),
        income_gross_mean=float(gross_income_values.mean()),
        income_gross_median=float(np.median(gross_income_values)),
        income_p10=float(np.quantile(income_values, 0.1)),
        income_p90=float(np.quantile(income_values, 0.9)),
        income_gini=_gini_nonnegative(income_values),
        wage_income=income_by_source["wage_income"],
        deposit_interest_income=income_by_source["deposit_interest"],
        dividend_income=income_by_source["dividends"],
        household_disposable_income=disposable_income,
        household_deposits=money(
            sum((sim.ledger.balance(sim.deposits[int(i)].asset) for i in sim.people.ids), ZERO)
        ),
        household_wealth_p10=float(np.quantile(wealth_values, 0.1)),
        household_wealth_median=float(np.median(wealth_values)),
        household_wealth_p90=float(np.quantile(wealth_values, 0.9)),
        household_wealth_top10_share=(
            float(np.sort(wealth_values)[-wealth_top_count:].sum() / wealth_total)
            if wealth_total > 0
            else None
        ),
        household_deposit_median=float(np.median(deposits)),
        credit_granted=credit_granted,
        principal_repaid=principal_repaid,
        **{
            f"credit_rejections_{frequency}": sum(sim.finance.rejections.values())
            - sum(start_rejections.values())
        },
        loan_arrears=sum((loan.arrears for loan in sim.loans.values()), ZERO),
        new_loan_rate=(
            float(
                sum(float(amount) * loan.annual_rate for loan, amount in new_loans)
                / float(new_total)
            )
            if new_total > ZERO
            else None
        ),
        outstanding_loan_rate=(
            float(
                sum(float(amount) * loan.annual_rate for loan, amount in outstanding)
                / float(outstanding_total)
            )
            if outstanding_total > ZERO
            else None
        ),
        bank_equity=bank_equity,
        bank_leverage=float(bank_assets / bank_equity) if bank_equity > ZERO else None,
        bank_reserves_available=sum(
            (sim.ledger.available(sim.reserves[int(i)].asset) for i in sim.banks.ids), ZERO
        ),
        bank_resolutions=sum(event.startswith("bank_resolved:") for event in sim.events),
        firm_defaults=sum(event.startswith("liquidation_started:") for event in sim.events),
        loan_writeoff_count=sum(event.startswith("loan_writeoff:") for event in sim.events),
        consumption=consumption,
        investment=investment,
        flow_saving=disposable_income - consumption,
        government_consumption=sim.treasury.flows["spending"],
        depreciation=depreciation,
        spoilage=spoilage,
    )
    for reason in (
        "borrower_in_default",
        "zero_income",
        "debt_to_income",
        "capital",
        "concentration",
        "liquidity",
        "interest_coverage",
        "no_active_lender",
    ):
        result[f"credit_rejections_{reason}_{frequency}"] = sim.finance.rejections.get(
            reason, 0
        ) - start_rejections.get(reason, 0)
    if sim.config.real_economy.expansion_demand_periods:
        reason = "installment_coverage"
        result[f"credit_rejections_{reason}_{frequency}"] = sim.finance.rejections.get(
            reason, 0
        ) - start_rejections.get(reason, 0)
    previous_cpi = sim.cpi_history[-1]
    imputed = np.ones(7, dtype=bool)
    sim.cpi_ages += 1
    for market in sim.market_results:
        p = sim.product_by_name[market.market_id]
        prefix = p.name
        quantity = sum(t.quantity for t in market.trades)
        revenues = defaultdict(lambda: ZERO)
        for trade in market.trades:
            revenues[trade.seller_id] += trade.total_cost
        total_revenue = sum(revenues.values(), ZERO)
        result.update(
            {
                f"{prefix}.transacted_price": market.transacted_price,
                f"{prefix}.offered_price": market.offered_price,
                f"{prefix}.quantity": quantity,
                f"{prefix}.trades": len(market.trades),
                f"{prefix}.desired_demand": market.financeable_demand + market.unfinanceable_demand,
                f"{prefix}.financeable_demand": market.financeable_demand,
                f"{prefix}.unfinanceable_demand": market.unfinanceable_demand,
                f"{prefix}.unfilled_demand": market.unfilled_demand,
                f"{prefix}.residual_supply": market.residual_supply,
                f"{prefix}.coverage": quantity / market.financeable_demand
                if market.financeable_demand
                else None,
                f"{prefix}.hhi_revenue": (
                    float(sum((value / total_revenue) ** 2 for value in revenues.values()))
                    if total_revenue > ZERO
                    else None
                ),
                f"{prefix}.quality_sold_mean": (
                    sum(
                        trade.quantity
                        * sim.firms.column("quality")[sim.firms.id_to_row[trade.seller_id]]
                        for trade in market.trades
                    )
                    / quantity
                    if quantity > 0
                    else None
                ),
            }
        )
        mask = sim.firms.column("product_id") == p.id
        result[f"{prefix}.output"] = float(sim.output[mask].sum())
        result[f"{prefix}.production_cost"] = sum(
            (sim.output_costs[r] for r in np.flatnonzero(mask)), ZERO
        )
        # Capacità misurata prima dell'ammortamento di chiusura.
        capacity = float(sim.opening_capacity[mask].sum())
        result[f"{prefix}.capacity_utilization"] = (
            float(sim.output[mask].sum()) / capacity if capacity else 0.0
        )
        if p.id <= 7:
            col = p.id - 1
            if market.transacted_price is not None:
                sim.cpi_prices[col] = float(market.transacted_price)
                sim.cpi_ages[col] = 0
                imputed[col] = False
            result[f"{prefix}.cpi_price_age"] = int(sim.cpi_ages[col])
            result[f"{prefix}.satisfaction"] = float(ratios[:, col].mean()) if col < 6 else None
            result[f"{prefix}.consumed"] = float(sim.consumed[:, col].sum())
    weights = np.array([sim.config.real_economy.cpi_basket[p.name] for p in sim.products[:7]])
    base_cost = weights * sim.base_prices[:7]
    cpi = 100 * float(np.dot(weights, sim.cpi_prices) / base_cost.sum())
    period_ratio = cpi / previous_cpi
    result.update(
        cpi=cpi,
        **{
            f"inflation_{frequency}": period_ratio - 1,
            f"inflation_{frequency}_annualized": period_ratio**periods - 1,
        },
        inflation_annual=(
            cpi / sim.cpi_history[sim.week - periods] - 1 if sim.week >= periods else None
        ),
        cpi_imputed_share=float(base_cost[imputed].sum() / base_cost.sum()),
        cpi_max_price_age=int(sim.cpi_ages.max()),
    )
    for category, part in (
        ("primary", slice(0, 3)),
        ("secondary", slice(3, 6)),
        ("luxury", slice(6, 7)),
    ):
        result[f"cpi_{category}"] = 100 * float(
            np.dot(weights[part], sim.cpi_prices[part]) / base_cost[part].sum()
        )
    inventory, revenue, cogs, profit = firm_accounts(sim)
    initial_inventory, initial_revenue, initial_cogs, initial_profit = start_accounts
    output_cost = sum(sim.output_costs, ZERO)
    inputs = sum(sim.input_costs, ZERO)
    result["inventory_change_at_cost"] = inventory - initial_inventory
    result["inventory_change_excluding_losses"] = (
        inventory - initial_inventory + spoilage + sim.crisis.flows["liquidation_inventory_loss"]
    )
    result["gdp_production"] = (
        revenue - initial_revenue + output_cost - (cogs - initial_cogs) - inputs
    )
    result["gdp_expenditure"] = (
        consumption
        + sim.treasury.flows["spending"]
        + investment
        + result["inventory_change_excluding_losses"]
    )
    result["gdp_discrepancy"] = result["gdp_production"] - result["gdp_expenditure"]
    trailing_gdp = (
        sum(
            (
                money(row["gdp_production"])
                for row in sim.history[-(periods - 1) :]
                if "gdp_production" in row
            ),
            ZERO,
        )
        + result["gdp_production"]
    )
    result[f"public_debt_to_gdp_{'12m' if monthly else '52w'}"] = (
        float(result["public_debt_face"] / trailing_gdp)
        if sim.week >= periods and trailing_gdp > ZERO
        else None
    )
    result["gdp_real_base_prices"] = float(
        sum(
            sim.output[r] * sim.base_prices[p - 1]
            for r, p in enumerate(sim.firms.column("product_id"))
        )
        - np.sum(sim.inputs_used * sim.base_prices[7:10])
    )
    result["firm_profit"] = profit - initial_profit
    result["firm_revenue"] = revenue - initial_revenue
    result["firm_gross_margin"] = (revenue - initial_revenue) - (cogs - initial_cogs)
    result["production_cost"] = money(output_cost)
    result["intermediate_consumption_cost"] = money(inputs)
    sim.cpi_history.append(cpi)
    return result


def export_csv(sim, path):
    if not sim.history:
        raise ValueError("Nessuno step concluso da esportare")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as target:
        target.writelines(metrics_csv_chunks(lambda: iter(sim.history)))


def metrics_csv_chunks(rows):
    fields = list(dict.fromkeys(key for row in rows() for key in row))
    if not fields:
        return
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    for row in rows():
        writer.writerow(row)
        if stream.tell() >= 64 * 1024:
            yield stream.getvalue()
            stream.seek(0)
            stream.truncate()
    if stream.tell():
        yield stream.getvalue()
