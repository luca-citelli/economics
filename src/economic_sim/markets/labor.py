"""Candidature a turni, contratti persistenti e lavoro soltanto dopo la paga."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass, replace
from decimal import Decimal

import numpy as np

from economic_sim.accounting.settlement import SettlementError
from economic_sim.agents.firms import affordable_jobs
from economic_sim.agents.state import NO_ID
from economic_sim.money import ZERO, money, money_context


@dataclass(frozen=True)
class Employment:
    person_id: int
    employer_id: int
    wage: Decimal
    start_week: int
    review_week: int
    last_paid_week: int = 0


@money_context
def match_and_pay(sim):
    people, firms, cfg = sim.people, sim.firms, sim.config.real_economy
    needs = people.column("needs")
    unemployment = people.column("unemployment_weeks")
    active = people.column("active")
    reservation = np.maximum(
        float(cfg.wage_floor),
        (needs[:, :3] * sim.reference_prices[:3]).sum(axis=1)
        * cfg.reservation_primary_multiple
        * np.maximum(cfg.reservation_min_fraction, (1 - cfg.reservation_decay) ** unemployment),
    )
    people.replace_column("reservation_wage", reservation)
    offered = [money(str(x)) for x in firms.column("offered_wage")]
    distinct_reservations, reservation_rank = np.unique(reservation, return_inverse=True)
    reservation_money = [money(str(x)) for x in distinct_reservations]
    planned = firms.column("planned_workers").copy()
    contracts = sim.employment
    by_firm = defaultdict(list)
    for person, contract in sorted(contracts.items()):
        by_firm[contract.employer_id].append(person)
    # Prima riduzioni/revisioni; nessuno lascia spontaneamente un contratto non in revisione.
    for row, firm_id in enumerate(firms.ids):
        firm = int(firm_id)
        retained = []
        for person in by_firm[firm]:
            contract = contracts[person]
            if sim.week >= contract.review_week:
                if offered[row] < reservation_money[reservation_rank[people.id_to_row[person]]]:
                    del contracts[person]
                    continue
                contracts[person] = replace(
                    contract, wage=offered[row], review_week=sim.week + cfg.contract_review_weeks
                )
            retained.append(person)
        retained_wages = [contracts[p].wage for p in retained[: planned[row]]]
        desired_wages = retained_wages + [offered[row]] * max(0, planned[row] - len(retained_wages))
        count = affordable_jobs(sim, row, desired_wages)
        planned[row] = count
        for person in retained[count:]:
            del contracts[person]
    firms.replace_column("planned_workers", planned)
    vacancies = planned.copy()
    for contract in contracts.values():
        vacancies[firms.id_to_row[contract.employer_id]] -= 1
    unmatched = active.copy()
    for person in contracts:
        unmatched[people.id_to_row[person]] = False
    applications = np.zeros(len(firms.ids), dtype=np.int64)
    new_wages = []
    ranked_firms = sorted(np.flatnonzero(vacancies > 0), key=lambda r: (-offered[r], firms.ids[r]))
    # In ogni turno tutti gli ammissibili scelgono la stessa impresa. Se questa
    # lascia posti liberi, ha già accolto tutti i suoi candidati.
    for row in ranked_firms:
        threshold = bisect_right(reservation_money, offered[row])
        applicants = people.ids[unmatched & (reservation_rank < threshold)]
        if not len(applicants):
            break
        applications[row] = len(applicants)
        for person in sim.rng["labor"].permutation(applicants)[: vacancies[row]]:
            person = int(person)
            contracts[person] = Employment(
                person,
                int(firms.ids[row]),
                offered[row],
                sim.week,
                sim.week + cfg.contract_review_weeks,
            )
            new_wages.append(offered[row])
            unmatched[people.id_to_row[person]] = False
    income = np.zeros(len(people.ids))
    employers = np.full(len(people.ids), NO_ID, dtype=np.int64)
    paid = np.zeros(len(firms.ids), dtype=np.int64)
    wage_bill = ZERO
    net_wage_bill = ZERO
    for person, contract in sorted(list(contracts.items())):
        if contract.last_paid_week >= sim.week:
            raise ValueError("Salario già pagato nella settimana")
        try:
            if sim.config.execution.profile in {"fiscal_economy", "complete_economy"}:
                net = sim.treasury.pay_wage(
                    f"w{sim.week}:wage:{person}", contract.employer_id, person, contract.wage
                )
            else:
                sim.settlement.pay_wage(
                    f"w{sim.week}:wage:{person}",
                    contract.employer_id,
                    person,
                    contract.wage,
                    week=sim.week,
                )
                net = contract.wage
        except SettlementError as exc:
            if exc.code not in {"bank_settlement_failure", "insufficient_customer_funds"}:
                raise
            del contracts[person]
            sim.events.append(f"labor_suspended:{person}:{exc.code}")
            continue
        contracts[person] = replace(contract, last_paid_week=sim.week)
        row = people.id_to_row[person]
        income[row] = float(net)
        employers[row] = contract.employer_id
        paid[firms.id_to_row[contract.employer_id]] += 1
        wage_bill += contract.wage
        net_wage_bill += net
    people.replace_column("employer_id", employers)
    people.replace_column("expected_income", 0.5 * people.column("expected_income") + 0.5 * income)
    people.replace_column("unemployment_weeks", np.where(employers == NO_ID, unemployment + 1, 0))
    firms.replace_column("previous_vacancies", planned - paid)
    firms.replace_column("previous_applications", applications)
    sim.paid_workers, sim.weekly_income = paid, income
    return {
        "wages_gross": wage_bill,
        "wages_net": net_wage_bill,
        "offered_wage_mean": float(sum(offered, ZERO) / len(offered)),
        "new_contract_wage_mean": float(sum(new_wages, ZERO) / len(new_wages))
        if new_wages
        else None,
        "employed_wage_mean": float(wage_bill / len(contracts)) if contracts else None,
        "labor_applications": int(applications.sum()),
        "vacancies": int((planned - paid).sum()),
    }
