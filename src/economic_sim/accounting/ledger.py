from collections import defaultdict
from dataclasses import dataclass, fields, replace
from decimal import Decimal
from enum import StrEnum
from types import MappingProxyType

from economic_sim.archive import ArchiveStream
from economic_sim.money import ZERO, money, money_context
from economic_sim.serialization import canonical_value


class AccountingError(ValueError):
    pass


class AccountKind(StrEnum):
    ASSET = "asset"
    LIABILITY = "liability"
    EQUITY = "equity"
    INCOME = "income"
    EXPENSE = "expense"

    @property
    def sign(self):
        return 1 if self in (self.ASSET, self.EXPENSE) else -1


@dataclass(frozen=True, slots=True)
class Account:
    id: str
    entity_id: int
    kind: AccountKind
    purpose: str
    nonnegative: bool = False
    counterparty_id: int | None = None
    instrument_id: str | None = None


@dataclass(frozen=True, slots=True)
class Posting:
    account_id: str
    debit: Decimal  # positivo = dare, negativo = avere


@dataclass(frozen=True, slots=True)
class Transaction:
    id: str
    week: int
    phase: str
    reason: str
    postings: tuple[Posting, ...]


def encode_posting(line: Posting):
    if type(line) is not Posting:
        return canonical_value(line)
    return {"account_id": canonical_value(line.account_id), "debit": canonical_value(line.debit)}


def encode_transaction(tx: Transaction):
    """Proiezione in ordine di dichiarazione, senza ispezionare ogni dataclass."""
    if type(tx) is not Transaction:
        return canonical_value(tx)
    return {
        "id": canonical_value(tx.id),
        "week": canonical_value(tx.week),
        "phase": canonical_value(tx.phase),
        "reason": canonical_value(tx.reason),
        "postings": [encode_posting(line) for line in tx.postings],
    }


def decode_transaction(row):
    return Transaction(
        row["id"], row["week"], row["phase"], row["reason"],
        tuple(Posting(p["account_id"], Decimal(p["debit"])) for p in row["postings"]),
    )


def balance_sheet(totals):
    assets = totals.get(AccountKind.ASSET, ZERO)
    liabilities = totals.get(AccountKind.LIABILITY, ZERO)
    equity = (
        totals.get(AccountKind.EQUITY, ZERO)
        + totals.get(AccountKind.INCOME, ZERO)
        - totals.get(AccountKind.EXPENSE, ZERO)
    )
    return {
        "assets": assets,
        "liabilities": liabilities,
        "equity": equity,
        "difference": assets - liabilities - equity,
    }


class Ledger:
    """Saldi signed-debit autorevoli; journal append-only, staging dei soli delta."""

    def __init__(self):
        self._accounts: dict[str, Account] = {}
        self._balances: dict[str, Decimal] = {}
        self._journal: list[Transaction] = []
        self._transaction_ids: set[str] = set()
        self._holds: dict[str, tuple[str, Decimal]] = {}
        self._held_totals: dict[str, Decimal] = {}
        self._kind_totals: dict[int, dict[AccountKind, Decimal]] = {}
        self._accounts_by_purpose: dict[tuple[int, str], list[str]] = {}
        self._sheet_cache: dict[int, dict[str, Decimal]] = {}

    @property
    def accounts(self):
        return MappingProxyType(self._accounts)

    @property
    def journal(self):
        return tuple(self._journal)

    @property
    def holds(self):
        return MappingProxyType(self._holds)

    @money_context
    def balance(self, account_id: str) -> Decimal:
        return self._balances[account_id] * self._accounts[account_id].kind.sign

    @money_context
    def available(self, account_id: str) -> Decimal:
        return self.balance(account_id) - self._held_totals.get(account_id, ZERO)

    def reserve(self, hold_id: str, account_id: str, amount: Decimal):
        amount = money(amount)
        if hold_id in self._holds or amount <= ZERO:
            raise AccountingError("Vincolo duplicato o non positivo")
        if not self._accounts[account_id].nonnegative or self.available(account_id) < amount:
            raise AccountingError("Fondi disponibili insufficienti per il vincolo")
        self._holds[hold_id] = (account_id, amount)
        self._held_totals[account_id] = self._held_totals.get(account_id, ZERO) + amount

    def release(self, hold_id: str):
        account_id, amount = self._holds.pop(hold_id)
        remaining = self._held_totals[account_id] - amount
        if remaining:
            self._held_totals[account_id] = remaining
        else:
            del self._held_totals[account_id]

    def rebuild_held_totals(self):
        """Ricostruisce l'indice derivato dopo un checkpoint, senza cambiare i saldi."""
        totals = defaultdict(lambda: ZERO)
        for account_id, amount in self._holds.values():
            totals[account_id] += amount
        self._held_totals = dict(totals)

    @money_context
    def post(self, transaction: Transaction, *, new_accounts: tuple[Account, ...] = ()):
        """Validazione completa prima del commit; un rifiuto non apre neppure i conti."""
        tx = replace(transaction, postings=tuple(transaction.postings))
        if (
            not tx.id
            or self._has_transaction(tx.id)
            or type(tx.week) is not int
            or tx.week < 0
            or not tx.phase
            or not tx.reason
            or not tx.postings
        ):
            raise AccountingError("Metadati transazione invalidi o ID duplicato")
        additions = {a.id: a for a in new_accounts}
        if len(additions) != len(new_accounts) or additions.keys() & self._accounts.keys():
            raise AccountingError("Conti duplicati")
        for a in new_accounts:
            if not a.id or not isinstance(a.kind, AccountKind) or not a.purpose:
                raise AccountingError("Conto non valido")
        entity_sums = defaultdict(lambda: ZERO)
        deltas = defaultdict(lambda: ZERO)
        for line in tx.postings:
            a = additions.get(line.account_id) or self._accounts.get(line.account_id)
            if a is None:
                raise AccountingError(f"Conto inesistente: {line.account_id}")
            if not isinstance(line.debit, Decimal) or money(line.debit) != line.debit:
                raise AccountingError("Scritture richieste in Decimal quantizzato a 0.000001 UM")
            deltas[a.id] += line.debit
            entity_sums[a.entity_id] += line.debit
        if any(v != ZERO for v in entity_sums.values()):
            raise AccountingError("Scrittura non bilanciata per entità")
        pending = {}
        kind_updates = {}
        for account_id in additions.keys() | deltas.keys():
            a = additions.get(account_id) or self._accounts[account_id]
            previous = self._balances.get(account_id, ZERO)
            candidate = money(previous + deltas[account_id])
            held = self._held_totals.get(account_id, ZERO)
            sign = a.kind.sign
            if a.nonnegative and candidate * sign < held:
                raise AccountingError(f"Saldo disponibile negativo: {account_id}")
            pending[account_id] = candidate
            if candidate != previous or account_id in additions:
                key = (a.entity_id, a.kind)
                total = kind_updates.get(key)
                if total is None:
                    total = self._kind_totals.get(a.entity_id, {}).get(a.kind, ZERO)
                kind_updates[key] = total + (candidate - previous) * sign

        purposes = self._index_purposes(new_accounts) if new_accounts else {}
        self._accounts.update(additions)
        self._balances.update(pending)
        for (entity, kind), total in kind_updates.items():
            self._kind_totals.setdefault(entity, {})[kind] = total
            self._sheet_cache.pop(entity, None)
        for key, account_ids in purposes.items():
            self._accounts_by_purpose.setdefault(key, []).extend(account_ids)
        self._journal.append(tx)
        self._transaction_ids.add(tx.id)

    def _has_transaction(self, tx_id):
        if tx_id in self._transaction_ids:
            return True
        return isinstance(self._journal, ArchiveStream) and self._journal.has_id(tx_id)

    def _reduce_balances(self):
        totals = defaultdict(dict)
        for aid, account in self._accounts.items():
            row = totals[account.entity_id]
            row[account.kind] = (
                row.get(account.kind, ZERO) + self._balances[aid] * account.kind.sign
            )
        return dict(totals)

    @staticmethod
    def _index_purposes(accounts):
        index = defaultdict(list)
        for account in accounts:
            index[account.entity_id, account.purpose].append(account.id)
        return dict(index)

    @money_context
    def rebuild_aggregates(self):
        """Ricostruisce le viste dopo il ripristino dei conti e dei saldi."""
        self._kind_totals = self._reduce_balances()
        self._accounts_by_purpose = self._index_purposes(self._accounts.values())
        self._sheet_cache.clear()

    def _cached_sheet(self, entity_id):
        row = self._sheet_cache.get(entity_id)
        if row is None:
            totals = self._kind_totals[entity_id]
            row = balance_sheet(totals)
            self._sheet_cache[entity_id] = row
        return row

    @money_context
    def balance_sheet(self, entity_id: int) -> dict[str, Decimal]:
        return self._cached_sheet(entity_id).copy()

    @money_context
    def balance_sheets(self) -> dict[int, dict[str, Decimal]]:
        return {entity: self._cached_sheet(entity).copy() for entity in sorted(self._kind_totals)}

    @money_context
    def purpose_balance(self, entity_id: int, purpose: str) -> Decimal:
        return sum(
            (
                self._balances[aid] * self._accounts[aid].kind.sign
                for aid in self._accounts_by_purpose.get((entity_id, purpose), ())
            ),
            ZERO,
        )

    @money_context
    def net_income(self, entity_id: int, *, excluded_purposes=()) -> Decimal:
        totals = self._kind_totals.get(entity_id, {})
        profit = totals.get(AccountKind.INCOME, ZERO) - totals.get(AccountKind.EXPENSE, ZERO)
        for purpose in excluded_purposes:
            for aid in self._accounts_by_purpose.get((entity_id, purpose), ()):
                if self._accounts[aid].kind in (AccountKind.INCOME, AccountKind.EXPENSE):
                    # Dare con segno equivale al contributo opposto a quello al profitto.
                    profit += self._balances[aid]
        return profit

    @money_context
    def validate(self, *, full=True):
        expected_holds = defaultdict(lambda: ZERO)
        for account_id, amount in self._holds.values():
            expected_holds[account_id] += amount
        if dict(expected_holds) != self._held_totals:
            raise AccountingError("Indice dei fondi vincolati incoerente")
        entity_sums = defaultdict(lambda: ZERO)
        for aid, account in self._accounts.items():
            signed = self._balances[aid]
            entity_sums[account.entity_id] += signed
            if money(signed) != signed:
                raise AccountingError("Saldo non quantizzato")
            if account.nonnegative and self.available(aid) < ZERO:
                raise AccountingError(f"Saldo negativo: {aid}")
        if any(entity_sums.values()):
            raise AccountingError("Invariante attività = passività + patrimonio violata")
        if not full:
            return
        if (
            self._kind_totals != self._reduce_balances()
            or self._accounts_by_purpose != self._index_purposes(self._accounts.values())
            or any(
                row != balance_sheet(self._kind_totals[entity])
                for entity, row in self._sheet_cache.items()
            )
        ):
            raise AccountingError("Aggregati contabili incoerenti")
        reconstructed = dict.fromkeys(self._accounts, ZERO)
        journal = self._journal
        sealed = getattr(journal, "sealed", 0)
        seen = set()
        for offset, tx in enumerate(journal):
            if offset < sealed:
                duplicate = journal.archive.id_offset("ledger", tx.id) != offset
            else:
                duplicate = tx.id in seen or (sealed and journal.has_id(tx.id))
                seen.add(tx.id)
            if duplicate:
                raise AccountingError("Journal con ID duplicati")
            entity_sums = defaultdict(lambda: ZERO)
            for line in tx.postings:
                reconstructed[line.account_id] += line.debit
                entity_sums[self._accounts[line.account_id].entity_id] += line.debit
            if any(entity_sums.values()):
                raise AccountingError("Journal non bilanciato")
        if reconstructed != self._balances or seen != self._transaction_ids:
            raise AccountingError("Saldi e journal non riconciliati")

    def to_dict(self, *, include_journal=True):
        state = {
            "accounts": [
                dict(
                    {field.name: getattr(a, field.name) for field in fields(a)},
                    balance=self.balance(a.id),
                )
                for a in sorted(self._accounts.values(), key=lambda a: a.id)
            ],
            "holds": dict(sorted(self._holds.items())),
        }
        if include_journal:
            state["journal"] = tuple(self._journal)
        return state


@money_context
def change(account: Account, natural_delta: Decimal) -> Posting:
    return Posting(account.id, money(natural_delta) * account.kind.sign)
