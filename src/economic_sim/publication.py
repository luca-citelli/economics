"""Viste a confine di step, possedute dal runner e isolate dal motore."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from economic_sim.accounting.ledger import Transaction, balance_sheet
from economic_sim.agents.state import readonly_copy
from economic_sim.money import ZERO, money_context
from economic_sim.serialization import canonical_value


@dataclass(frozen=True, slots=True)
class TransactionBlock:
    previous: TransactionBlock | None
    records: tuple[Transaction, ...]
    count: int

    def page(self, offset, limit):
        block = self
        page = []
        while block is not None and len(page) < limit:
            size = len(block.records)
            if offset < size:
                stop = size - offset
                start = max(0, stop - (limit - len(page)))
                page.extend(reversed(block.records[start:stop]))
            offset = max(0, offset - size)
            block = block.previous
        return page


@dataclass(frozen=True, slots=True)
class Publication:
    # Le mappe sono private e vengono soltanto lette dopo la costruzione.
    snapshot: dict
    markets: dict
    tables: tuple
    accounts: dict
    deposits: object
    reserves: object
    transactions: dict[int, TransactionBlock]
    journal_offset: int
    policy: object

    @classmethod
    def prepare(cls, sim, previous=None):
        snapshot = canonical_value(sim.snapshot(include_market_details=False))
        totals = sim.physical.quantities("inventory").sum(axis=0)
        snapshot["inventories"] = {
            product.name: float(totals[sim.physical.product_rows[product.id]])
            for product in sim.products
        }
        markets = {
            row.market_id: row.model_copy(update={"failure_reasons": row.failure_reasons.copy()})
            for row in sim.market_results
        }
        snapshot["markets"] = [
            {
                "market_id": row.market_id,
                "week": row.week,
                "offer_count": len(row.offers),
                "trade_count": len(row.trades),
            }
            for row in markets.values()
        ]
        snapshot["central_bank_controls"] = {
            **canonical_value(sim.finance.policy),
            "weekly_bond_purchase_budget": str(sim.treasury.active_bond_purchase_budget),
        }
        tables = tuple(
            (
                kind,
                table.id_to_row,
                {name: readonly_copy(column) for name, column in table._columns.items()},
            )
            for kind, table in (("person", sim.people), ("firm", sim.firms), ("bank", sim.banks))
        )
        ledger = sim.ledger
        accounts = defaultdict(list)
        account_map = ledger.accounts
        for account_id, account in account_map.items():
            accounts[account.entity_id].append((account, ledger._balances[account_id]))
        transactions = previous.transactions.copy() if previous else {}
        start = previous.journal_offset if previous else 0
        journal = ledger._journal
        additions = defaultdict(list)
        for tx in journal[start:]:
            for entity in {account_map[p.account_id].entity_id for p in tx.postings}:
                additions[entity].append(tx)
        for entity, rows in additions.items():
            head = transactions.get(entity)
            count = len(rows) + (head.count if head else 0)
            transactions[entity] = TransactionBlock(head, tuple(rows), count)
        return cls(
            snapshot,
            markets,
            tables,
            {entity: tuple(rows) for entity, rows in accounts.items()},
            sim.deposits,
            sim.reserves,
            transactions,
            len(journal),
            sim.finance.policy,
        )

    def market(self, market_id, trade_limit, include_offers):
        row = self.markets[market_id]
        return {
            "offer_count": len(row.offers),
            "trade_count": len(row.trades),
            "market": canonical_value(
                row.model_copy(
                    update={
                        "offers": row.offers if include_offers else (),
                        "trades": row.trades[-trade_limit:] if trade_limit else row.trades,
                    }
                )
            ),
        }

    @money_context
    def agent(self, agent_id, offset, limit):
        for table in self.tables:
            rows = table[1]
            if agent_id in rows:
                row = rows[agent_id]
                break
        else:
            raise KeyError(agent_id)
        kind, _, columns = table
        deposit, reserve = self.deposits.get(agent_id), self.reserves.get(agent_id)
        asset = deposit or reserve
        amount = None
        totals = defaultdict(lambda: ZERO)
        for account, signed in self.accounts[agent_id]:
            balance = signed * account.kind.sign
            totals[account.kind.value] += balance
            if asset and account.id == asset.asset:
                amount = balance
        block = self.transactions.get(agent_id)
        return canonical_value(
            {
                "agent_id": agent_id,
                "kind": kind,
                "columns": {name: column[row] for name, column in columns.items()},
                "deposit": amount if deposit else None,
                "reserves": amount if reserve else None,
                "balance_sheet": balance_sheet(totals),
                "transactions": block.page(offset, limit) if block else (),
                "total_transactions": block.count if block else 0,
                "offset": offset,
                "limit": limit,
            }
        )
