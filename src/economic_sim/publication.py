"""Viste a confine di step, possedute dal runner e isolate dal motore."""

from dataclasses import dataclass

from economic_sim.agents.state import readonly_copy
from economic_sim.archive import HistoryArchive
from economic_sim.serialization import canonical_value


@dataclass(frozen=True, slots=True)
class Publication:
    # Le mappe sono private e vengono soltanto lette dopo la costruzione.
    snapshot: dict
    markets: dict
    tables: tuple
    balance_sheets: dict
    deposits: dict
    reserves: dict
    archive: HistoryArchive
    journal_offset: int
    history_offsets: dict[str, int]
    policy: object

    @classmethod
    def prepare(cls, sim, _previous=None):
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
        return cls(
            snapshot,
            markets,
            tables,
            ledger.balance_sheets(),
            {entity: ledger.balance(dep.asset) for entity, dep in sim.deposits.items()},
            {entity: ledger.balance(res.asset) for entity, res in sim.reserves.items()},
            sim._archive,
            len(ledger._journal),
            {"metrics": len(sim.history), "events": len(sim.event_history)},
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

    def agent(self, agent_id, offset, limit):
        for table in self.tables:
            rows = table[1]
            if agent_id in rows:
                row = rows[agent_id]
                break
        else:
            raise KeyError(agent_id)
        kind, _, columns = table
        transactions, count = self.archive.agent_page(agent_id, self.journal_offset, offset, limit)
        return canonical_value(
            {
                "agent_id": agent_id,
                "kind": kind,
                "columns": {name: column[row] for name, column in columns.items()},
                "deposit": self.deposits.get(agent_id),
                "reserves": self.reserves.get(agent_id),
                "balance_sheet": self.balance_sheets[agent_id],
                "transactions": transactions,
                "total_transactions": count,
                "offset": offset,
                "limit": limit,
            }
        )
