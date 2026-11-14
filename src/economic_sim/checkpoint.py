"""Checkpoint JSON portabile dello stato economico, senza oggetti runtime."""

import json
import os
from pathlib import Path
from types import MappingProxyType
from uuid import uuid4

import numpy as np

from economic_sim import __version__
from economic_sim.accounting.ledger import Account, AccountKind, Posting, Transaction
from economic_sim.accounting.physical import PhysicalEntry
from economic_sim.accounting.settlement import DepositAccount, ReserveAccount
from economic_sim.agents.state import LAYOUT_VERSION, BankState, FirmState, HouseholdState
from economic_sim.config import Config
from economic_sim.contracts import (
    Bond,
    CentralBankLoan,
    CreditDecision,
    Loan,
    MarketResult,
    ShareHolding,
    ShareIssue,
)
from economic_sim.finance import PolicyState
from economic_sim.history import (
    ARCHIVE_VERSION,
    CHECKSUM_VERSION,
    STREAMS,
    records_manifest,
    state_checksum,
)
from economic_sim.markets.labor import Employment
from economic_sim.money import money, money_context
from economic_sim.serialization import canonical_value, json_checksum
from economic_sim.validation import validate_state

CHECKPOINT_VERSION = 2
LEGACY_ENGINE_VERSION = "0.7.0"
PREVIOUS_ENGINE_VERSION = "0.8.0"


def _decode(model, value):
    return model.model_validate_json(json.dumps(value, ensure_ascii=False, allow_nan=False))


def save_checkpoint(sim, path, *, commands=(), server_sequence=0, policies=(), orders=()):
    runtime = {
        "commands": list(commands),
        "server_sequence": server_sequence,
        "policies": list(policies),
        "orders": list(orders),
    }
    return _save(sim, path, runtime, replace=True)


def _save(sim, path, runtime, *, replace):
    if sim.status != "PAUSED":
        raise ValueError("Il checkpoint richiede una pausa a confine di step")
    state = sim._current_state()
    manifest = sim._archive_manifest()
    records = canonical_value(sim._history_streams())
    if records_manifest(records) != manifest:
        raise ValueError("Impronte o conteggi dei registri storici incoerenti")
    payload = {
        "checkpoint_version": CHECKPOINT_VERSION,
        "checksum_version": CHECKSUM_VERSION,
        "engine_version": __version__,
        "layout_version": LAYOUT_VERSION,
        "economic_checksum": state_checksum(state, manifest),
        "state": state,
        "archive": {
            **manifest,
            "records": records,
        },
        # Il log conserva l'idempotenza dopo la ripresa; resta fuori dal checksum economico.
        "runtime": canonical_value({**runtime, "config": sim.config.runtime}),
    }
    payload["checksum"] = json_checksum(payload)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(temporary, target)
        elif os.name == "nt":
            # Su Windows rename rifiuta una destinazione esistente.
            os.rename(temporary, target)
        else:
            # Su POSIX il link pubblica il file senza rimpiazzare un nome esistente.
            os.link(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return payload["economic_checksum"]


def _unique_members(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"Chiave JSON duplicata: {key}")
        data[key] = value
    return data


def _read(path, *, version, engines):
    data = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique_members)
    if not isinstance(data, dict):
        raise ValueError("Checkpoint JSON non valido")
    checkpoint_version = data.get("checkpoint_version")
    if (
        version == CHECKPOINT_VERSION
        and type(checkpoint_version) is int
        and checkpoint_version == 1
    ):
        raise ValueError(
            "Checkpoint v1: usare economic-sim migrate-checkpoint ORIGINE DESTINAZIONE"
        )
    if type(checkpoint_version) is not int or checkpoint_version != version:
        raise ValueError("Versione checkpoint incompatibile")
    if (
        data.get("engine_version") not in engines
        or type(data.get("layout_version")) is not int
        or data["layout_version"] != LAYOUT_VERSION
    ):
        raise ValueError(
            "Versione motore/layout incompatibile; usare la versione che ha salvato il file"
        )
    if json_checksum({k: v for k, v in data.items() if k != "checksum"}) != data.get("checksum"):
        raise ValueError("Checksum checkpoint non valido")
    return data


def _config_from_state(state, runtime):
    config = state["config"]
    products = [
        {
            **product,
            "recipe": _ordered(product["recipe"], recipe),
            "initial_inputs": _ordered(product["initial_inputs"], inputs),
        }
        for product, (recipe, inputs) in zip(
            config["catalog"]["products"], state["product_input_order"], strict=True
        )
    ]
    return {
        **config,
        "catalog": {**config["catalog"], "products": products},
        "runtime": runtime["config"],
    }


def load_checkpoint(path):
    try:
        return _load(path)
    except (AttributeError, IndexError, KeyError, TypeError) as exc:
        raise ValueError(f"Struttura del checkpoint non valida: {exc}") from exc


def _load(path):
    data = _read(path, version=CHECKPOINT_VERSION, engines=(__version__, PREVIOUS_ENGINE_VERSION))
    checksum_version = data.get("checksum_version")
    if type(checksum_version) is not int or checksum_version != CHECKSUM_VERSION:
        raise ValueError("Versione checksum incompatibile")
    state = data["state"]
    if (
        data["engine_version"] == PREVIOUS_ENGINE_VERSION
        and state["config"]["simulation"]["step_unit"] != "week"
    ):
        raise ValueError("Il motore 0.8.0 salva soltanto checkpoint settimanali")
    archive = data["archive"]
    if type(archive["version"]) is not int or archive["version"] != ARCHIVE_VERSION:
        raise ValueError("Versione archivio incompatibile")
    manifest = {"version": archive["version"], "streams": archive["streams"]}
    if state_checksum(state, manifest) != data["economic_checksum"]:
        raise ValueError("Checksum economico del checkpoint non valido")
    records = archive["records"]
    if set(records) != set(STREAMS) or not all(isinstance(rows, list) for rows in records.values()):
        raise ValueError("Registri storici del checkpoint non validi")
    if records_manifest(records) != manifest:
        raise ValueError("Impronte o conteggi dei registri storici non validi")
    for name in ("metrics", "events"):
        rows = records[name]
        if len(rows) != state["week"] or any(
            row["week"] != period for period, row in enumerate(rows, start=1)
        ):
            raise ValueError(f"Sequenza dei periodi non valida nel registro {name}")
    runtime = data["runtime"]
    sim = _restore_state(state, records, _config_from_state(state, runtime), state["orders"])
    restored = sim._current_state()
    restored["engine_version"] = data["engine_version"]
    if state_checksum(restored, sim._archive_manifest()) != data["economic_checksum"]:
        raise ValueError("Ripristino economico non identico al checkpoint")
    return sim, {k: v for k, v in runtime.items() if k != "config"}


def _ordered(mapping, order):
    keys = [str(item) for item in order]
    if len(keys) != len(mapping) or set(keys) != set(mapping):
        raise ValueError("Ordine delle chiavi del checkpoint non valido")
    return {item: mapping[item] for item in keys}


@money_context
def _restore_state(state, records, config, order):
    from economic_sim.simulation import Simulation

    sim = Simulation.from_config(Config.model_validate(config))
    sim.week = state["week"]
    sim.state_version = sim.week
    for name, cls in (("people", HouseholdState), ("firms", FirmState), ("banks", BankState)):
        table = state[name]
        setattr(sim, name, cls(table["ids"], **{k: table[k] for k in cls.schema}))
    ledger = sim.ledger
    ledger._accounts = {
        row["id"]: Account(
            row["id"],
            row["entity_id"],
            AccountKind(row["kind"]),
            row["purpose"],
            row["nonnegative"],
            row["counterparty_id"],
            row["instrument_id"],
        )
        for row in state["ledger"]["accounts"]
    }
    ledger._balances = {
        row["id"]: money(row["balance"]) * ledger._accounts[row["id"]].kind.sign
        for row in state["ledger"]["accounts"]
    }
    ledger._journal = [
        Transaction(
            row["id"],
            row["week"],
            row["phase"],
            row["reason"],
            tuple(Posting(p["account_id"], money(p["debit"])) for p in row["postings"]),
        )
        for row in records["ledger"]
    ]
    ledger._transaction_ids = {tx.id for tx in ledger._journal}
    ledger._holds = {k: (v[0], money(v[1])) for k, v in state["ledger"]["holds"].items()}
    ledger.rebuild_held_totals()
    ledger.rebuild_aggregates()
    physical = sim.physical
    if (
        physical.entity_ids.tolist() != state["physical"]["entity_ids"]
        or physical.product_ids.tolist() != state["physical"]["product_ids"]
    ):
        raise ValueError("Mapping degli ID fisici incompatibile")
    physical._stocks = {
        k: np.array(v, dtype=np.float64) for k, v in state["physical"]["stocks"].items()
    }
    physical._journal = [PhysicalEntry(**entry) for entry in records["physical"]]
    physical._transaction_ids = {entry.transaction_id for entry in physical._journal}
    physical._holds = {k: tuple(v) for k, v in state["physical"]["holds"].items()}
    sim.rng.restore(state["rng"])
    sim.deposits = MappingProxyType(
        {
            int(k): DepositAccount(**v)
            for k, v in _ordered(state["deposits"], order["deposits"]).items()
        }
    )
    sim.reserves = MappingProxyType(
        {
            int(k): ReserveAccount(**v)
            for k, v in _ordered(state["reserves"], order["reserves"]).items()
        }
    )
    sim.settlement.deposits = sim.deposits
    sim.settlement.reserves = sim.reserves
    sim._loans = {k: _decode(Loan, v) for k, v in _ordered(state["loans"], order["loans"]).items()}
    sim.loans = MappingProxyType(sim._loans)
    sim._bonds = {k: _decode(Bond, v) for k, v in _ordered(state["bonds"], order["bonds"]).items()}
    sim.bonds = MappingProxyType(sim._bonds)
    sim._share_issues = {
        k: _decode(ShareIssue, v)
        for k, v in _ordered(state["share_issues"], order["share_issues"]).items()
    }
    sim.share_issues = MappingProxyType(sim._share_issues)
    sim.share_holdings = tuple(_decode(ShareHolding, v) for v in state["share_holdings"])
    sim.settlement.loans = sim._loans
    sim.finance.cb_loans = {
        k: _decode(CentralBankLoan, v)
        for k, v in _ordered(state["central_bank_loans"], order["central_bank_loans"]).items()
    }
    sim.finance.policy = PolicyState(**state["active_policy"])
    sim.finance.pending_policy = {
        int(k): PolicyState(**v) for k, v in state["pending_policy"].items()
    }
    for row in records["credit_requests"]:
        sim.finance._record_decision(_decode(CreditDecision, row))
    sim.finance.rejections = {k: int(v) for k, v in state["credit_rejections"].items()}
    sim.finance.flows = {k: money(v) for k, v in state["finance_flows"].items()}
    treasury = state["treasury_state"]
    sim.treasury.last_price = money(treasury["last_price"]) if treasury["last_price"] else None
    sim.treasury.expected_policy_rate = treasury["expected_policy_rate"]
    sim.treasury.pending_cb_orders = {
        int(k): [(money(budget), money(price)) for budget, price in values]
        for k, values in treasury["pending_cb_orders"].items()
    }
    sim.treasury.pending_budgets = {
        int(k): money(v) for k, v in treasury["pending_budgets"].items()
    }
    sim.treasury.active_bond_purchase_budget = money(treasury["active_bond_purchase_budget"])
    sim.treasury.tax_due = {int(k): (v[0], money(v[1])) for k, v in treasury["tax_due"].items()}
    sim.treasury.tax_arrears = {int(k): money(v) for k, v in treasury["tax_arrears"].items()}
    sim.treasury.default_arrears = money(treasury["default_arrears"])
    sim.treasury.flows = {k: money(v) for k, v in treasury["flows"].items()}
    sim.treasury.opening_balance = money(treasury["opening_balance"])
    equity = state["equity_state"]
    sim.equity.last_results = equity["last_results"]
    sim.equity.flows = {k: money(v) for k, v in equity["flows"].items()}
    sim.equity.profit_history = {
        int(k): [money(v) for v in values] for k, values in equity["profit_history"].items()
    }
    crisis = state["crisis_state"]
    sim.crisis.liquidations = {int(k): v for k, v in crisis["liquidations"].items()}
    for name in (
        "closed_liquidations",
        "resolved_banks",
        "resolved_this_week",
        "defaulted_people",
        "loss_exposed_firms",
    ):
        setattr(sim.crisis, name, set(crisis[name]))
    sim.crisis.tax_arrears_weeks = {int(k): v for k, v in crisis["tax_arrears_weeks"].items()}
    sim.crisis.asset_proceeds = {int(k): money(v) for k, v in crisis["asset_proceeds"].items()}
    sim.crisis.flows = {k: money(v) for k, v in crisis["flows"].items()}
    sim.employment = {
        int(k): Employment(**{**v, "wage": money(v["wage"])})
        for k, v in _ordered(state["employment"], order["employment"]).items()
    }
    sim.cpi_prices = np.array(state["cpi_prices"], dtype=np.float64)
    sim.cpi_ages = np.array(state["cpi_ages"], dtype=np.int64)
    sim.cpi_history = records["cpi"]
    sim.history = records["metrics"]
    sim.weekly_metrics = sim.history[-1].copy() if sim.history else {}
    sim.event_history = records["events"]
    sim.events = list(sim.event_history[-1]["events"]) if sim.event_history else []
    sim.market_results = [_decode(MarketResult, row) for row in state["market_results"]]
    sim.phase_trace = list(state["phase_trace"])
    sim.status = "PAUSED"
    validate_state(sim)
    sim._history_fingerprints = sim._fingerprint_history()
    return sim


def migrate_checkpoint(source, destination):
    """Valida un v1 di 0.7.0 e pubblica un v2 in un nuovo file."""
    if os.path.lexists(destination):
        raise FileExistsError(f"La destinazione esiste già: {destination}")
    try:
        return _migrate(source, destination)
    except (AttributeError, IndexError, KeyError, TypeError) as exc:
        raise ValueError(f"Struttura del checkpoint v1 non valida: {exc}") from exc


def _migrate(source, destination):
    data = _read(source, version=1, engines=(LEGACY_ENGINE_VERSION,))
    state = data["state"]
    if json_checksum(state) != data["economic_checksum"]:
        raise ValueError("Checksum economico del checkpoint v1 non valido")
    order = data["orders"]
    decisions = _ordered(state["processed_credit_requests"], order["processed_credit_requests"])
    records = {
        "ledger": state["ledger"]["journal"],
        "physical": state["physical"]["journal"],
        "credit_requests": list(decisions.values()),
        "metrics": state["history"],
        "events": state["event_history"],
        "cpi": state["cpi_history"],
    }
    sim = _restore_state(state, records, data["config_ordered"], order)
    restored = sim.economic_state()
    restored["engine_version"] = LEGACY_ENGINE_VERSION
    if json_checksum(restored) != data["economic_checksum"]:
        raise ValueError("Ripristino economico non identico al checkpoint v1")
    return _save(sim, destination, data["runtime"], replace=False)
