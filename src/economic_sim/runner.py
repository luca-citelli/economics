"""Un worker seriale per il motore; letture da uno snapshot pubblicato."""

import copy
import csv
import io
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass

from economic_sim.checkpoint import load_checkpoint, save_checkpoint
from economic_sim.contracts import PolicyPatch
from economic_sim.finance import PolicyState
from economic_sim.money import money
from economic_sim.publication import Publication
from economic_sim.serialization import canonical_value


class Conflict(ValueError):
    pass


@dataclass(frozen=True)
class Command:
    command_id: str
    type: str
    steps: int | None = None
    speed: float | None = None
    max_speed: bool = False
    effective_week: int | None = None
    submitted_at: str | None = None
    patch: PolicyPatch | None = None
    budget: str | None = None
    max_price: str | None = None


class Runner:
    def __init__(self, sim, *, browser_owned=False, runtime=None):
        self.sim = sim
        self.browser_owned = browser_owned
        self.clients = 0
        self._condition = threading.Condition()
        self._closed = False
        self._in_step = False
        self._remaining = 0
        self._saving = False
        self._mode = sim.status
        self._speed = sim.config.runtime.default_steps_per_second
        self._max_speed = False
        self._effective_speed = 0.0
        self._last_publication_time = None
        self._last_runtime_error = sim.last_error
        self._sequence = 0
        runtime = runtime or {}
        self._command_sequence = runtime.get("server_sequence", 0)
        self._commands = {row["command_id"]: row for row in runtime.get("commands", [])}
        self._decisions = deque(self._commands.values(), maxlen=100)
        self._policies = list(runtime.get("policies", []))
        self._orders = list(runtime.get("orders", []))
        self._published_pending = sim.finance.pending_policy.copy()
        self._publication = Publication.prepare(sim)
        self._history = canonical_value(sim.history)
        self._event_history = canonical_value(sim.event_history)
        self._runtime = self._runtime_view()
        self._worker = threading.Thread(target=self._loop, name="economic-sim-worker", daemon=True)
        self._worker.start()

    def _runtime_view(self):
        return {
            "status": self._mode,
            "runner": {
                "requested_steps_per_second": self._speed,
                "effective_steps_per_second": self._effective_speed,
                "max_speed": self._max_speed,
                "remaining_steps": self._remaining,
                "clients": self.clients,
                "error": self._last_runtime_error,
            },
            "sequence_number": self._sequence,
        }

    @staticmethod
    def _render_snapshot(publication, runtime, policies, orders, decisions):
        period = publication.snapshot["week"]
        pending = [
            {
                "command_id": row["command_id"],
                "type": row["type"],
                "effective_week": row["effective_week"],
                "parameters": row["patch"]
                if "patch" in row
                else {key: row[key] for key in ("budget", "max_price")},
            }
            for row in (*policies, *orders)
            if row["effective_week"] > period
        ]
        snapshot = copy.deepcopy(
            {
                **publication.snapshot,
                **runtime,
                "pending_commands": pending,
                "decision_history": list(decisions),
            }
        )
        error = runtime["runner"]["error"]
        if error and f"error:{error}" not in snapshot["events"]:
            snapshot["events"].append(f"error:{error}")
        return snapshot

    def _snapshot_parts_locked(self):
        return (
            self._publication,
            self._runtime,
            tuple(self._policies),
            tuple(self._orders),
            tuple(self._decisions),
        )

    def snapshot(self):
        with self._condition:
            parts = self._snapshot_parts_locked()
        return self._render_snapshot(*parts)

    def _history_range(self, rows, from_week, to_week):
        with self._condition:
            stop = len(rows)
            publication = self._publication
        start = 0
        if stop:
            first_period = rows[0]["week"]
            start = max(0, from_week - first_period)
            if to_week is not None:
                stop = min(stop, max(0, to_week - first_period + 1))
        # Il prefisso confermato e le righe sono di sola lettura e crescono solo in coda.
        return copy.deepcopy(rows[start:stop]), publication

    def history_page(self, from_week, to_week, *, events=False):
        if to_week is not None and to_week < from_week:
            raise ValueError("to_week precede from_week")
        rows, publication = self._history_range(
            self._event_history if events else self._history, from_week, to_week
        )
        return {**self._version(publication), "rows": rows}

    def metrics(self, from_week=1, to_week=None):
        return self._history_range(self._history, from_week, to_week)[0]

    def event_history(self, from_week=1, to_week=None):
        return self._history_range(self._event_history, from_week, to_week)[0]

    def csv(self):
        rows = self.metrics()
        stream = io.StringIO()
        if rows:
            writer = csv.DictWriter(
                stream, fieldnames=list(dict.fromkeys(k for row in rows for k in row))
            )
            writer.writeheader()
            writer.writerows(rows)
        return stream.getvalue()

    def _detail_publication(self, state_version):
        with self._condition:
            publication = self._publication
        if state_version is not None and state_version != publication.snapshot["state_version"]:
            raise Conflict("Lo stato pubblicato è avanzato")
        return publication

    @staticmethod
    def _version(publication):
        return {
            key: publication.snapshot[key]
            for key in ("schema_version", "run_id", "week", "state_version", "step_unit")
        }

    def market(self, market_id, *, state_version=None, trade_limit=None, include_offers=True):
        publication = self._detail_publication(state_version)
        return {
            **self._version(publication),
            **publication.market(market_id, trade_limit, include_offers),
        }

    def agent(self, agent_id, offset=0, limit=50, *, state_version=None):
        publication = self._detail_publication(state_version)
        return {**self._version(publication), **publication.agent(agent_id, offset, limit)}

    def _notify(self):
        self._sequence += 1
        self._runtime = self._runtime_view()
        self._condition.notify_all()

    def wait_event(self, after, timeout=1.0):
        self.wait_change(after, timeout)
        return self.snapshot()

    def wait_change(self, after, timeout=1.0):
        with self._condition:
            return self._condition.wait_for(lambda: self._sequence > after or self._closed, timeout)

    @property
    def closed(self):
        with self._condition:
            return self._closed

    def connect(self):
        with self._condition:
            self.clients += 1
            self._notify()

    def disconnect(self):
        with self._condition:
            self.clients = max(0, self.clients - 1)
            if (
                self.browser_owned
                and self.clients == 0
                and self.sim.config.runtime.pause_on_all_clients_disconnected
            ):
                if self._mode in {"RUNNING", "STEPPING"}:
                    self._mode = "PAUSING" if self._in_step else "PAUSED"
                    self._remaining = 0
            self._notify()

    def command(self, command: Command):
        with self._condition:
            published_week = self._publication.snapshot["week"]
            if command.command_id in self._commands:
                return copy.deepcopy(self._commands[command.command_id])
            if self._closed:
                raise Conflict("Run sostituito da una nuova simulazione")
            if self._saving:
                raise Conflict("Salvataggio in corso")
            if not command.command_id:
                raise ValueError("command_id richiesto")
            if self._mode in {"ERROR", "TERMINATED"}:
                raise Conflict(f"Run in stato {self._mode}")
            kind = command.type
            if kind in {"step", "batch", "run"}:
                if self._mode != "PAUSED":
                    raise Conflict(f"Comando {kind} incompatibile con {self._mode}")
                if kind == "batch" and (type(command.steps) is not int or command.steps < 1):
                    raise ValueError("steps deve essere un intero positivo")
                self._remaining = 1 if kind == "step" else command.steps if kind == "batch" else 0
                self._mode = "RUNNING" if kind == "run" else "STEPPING"
                self._last_publication_time = None
            elif kind == "pause":
                self._mode = "PAUSING" if self._in_step else "PAUSED"
                self._remaining = 0
            elif kind == "speed":
                if command.max_speed:
                    self._max_speed = True
                else:
                    if command.speed is None or not 0 < command.speed <= 1000:
                        raise ValueError("speed deve essere >0 e <=1000 step/s")
                    self._speed = command.speed
                    self._max_speed = False
            elif kind == "policy":
                if not self.sim.config.execution.phases["financial_service"]:
                    raise Conflict("Politica monetaria disattivata nel profilo")
                if command.patch is None or command.submitted_at is None:
                    raise ValueError("patch e submitted_at richiesti")
                if (
                    command.patch.weekly_bond_purchase_budget is not None
                    and not self.sim.config.execution.phases["treasury"]
                ):
                    raise Conflict("Asta pubblica disattivata nel profilo")
                if (
                    command.patch.weekly_bond_purchase_budget is not None
                    and not self.sim.config.central_bank.primary_bond_purchases_enabled
                ):
                    raise Conflict("Acquisti BC periodici disattivati nello scenario")
                earliest = published_week + (2 if self._in_step else 1)
                week = earliest if command.effective_week is None else command.effective_week
                if week < earliest:
                    raise ValueError(f"Primo step disponibile: {earliest}")
                self._validate_policy(week, command.patch)
                self._policies.append(
                    {
                        "command_id": command.command_id,
                        "type": kind,
                        "effective_week": week,
                        "patch": command.patch.model_dump(exclude_none=True),
                        "server_sequence": self._command_sequence + 1,
                        "submitted_at": command.submitted_at,
                    }
                )
            elif kind == "bond_purchase":
                if not self.sim.config.execution.phases["treasury"]:
                    raise Conflict("Asta pubblica disattivata nel profilo")
                if command.budget is None or command.max_price is None:
                    raise ValueError("budget e max_price richiesti")
                if money(command.budget) <= 0 or money(command.max_price) <= 0:
                    raise ValueError("budget e max_price devono essere positivi")
                earliest = published_week + (2 if self._in_step else 1)
                week = earliest if command.effective_week is None else command.effective_week
                if week < earliest:
                    raise ValueError(f"Primo step disponibile: {earliest}")
                self._orders.append(
                    {
                        "command_id": command.command_id,
                        "type": kind,
                        "effective_week": week,
                        "budget": command.budget,
                        "max_price": command.max_price,
                    }
                )
            else:
                raise ValueError(f"Tipo di comando sconosciuto: {kind}")
            self._command_sequence += 1
            result = {
                "schema_version": 1,
                "command_id": command.command_id,
                "server_sequence": self._command_sequence,
                "type": kind,
                "status": self._mode,
                "effective_week": week if kind in {"policy", "bond_purchase"} else None,
                "week": published_week,
                "parameters": (
                    command.patch.model_dump(exclude_none=True)
                    if kind == "policy"
                    else {"budget": command.budget, "max_price": command.max_price}
                    if kind == "bond_purchase"
                    else {}
                ),
                "submitted_at": command.submitted_at,
            }
            result = canonical_value(result)
            self._commands[command.command_id] = result
            self._decisions.append(result)
            self._notify()
            return copy.deepcopy(result)

    def _validate_policy(self, week, patch):
        data = asdict(self._publication.policy)
        candidate = {
            "effective_week": week,
            "server_sequence": self._command_sequence + 1,
            "patch": patch.model_dump(exclude_none=True),
        }
        # Durante lo step la policy già assegnata può essere applicata o ancora in preparazione.
        # La validazione parte dallo stesso stato pubblicato in entrambi i casi.
        patches = [*self._policies, candidate]
        managed = {row["effective_week"] for row in patches}
        patches.extend(
            {"effective_week": period, "server_sequence": 0, "patch": asdict(state)}
            for period, state in self._published_pending.items()
            if period not in managed
        )
        for row in sorted(patches, key=lambda x: (x["effective_week"], x["server_sequence"])):
            data.update({k: v for k, v in row["patch"].items() if k in data})
            PolicyState(**data)

    def _apply_pending(self, policies, orders):
        sim = self.sim
        period = sim.week + 1
        due = sorted(
            (row for row in policies if row["effective_week"] == period),
            key=lambda row: row["server_sequence"],
        )
        data = asdict(sim.finance.policy)
        for row in due:
            for key, value in row["patch"].items():
                if key == "weekly_bond_purchase_budget":
                    sim.treasury.pending_budgets[period] = money(value)
                else:
                    data[key] = value
        if due:
            sim.finance.schedule_policy(period, **data)
        purchases = [
            (money(row["budget"]), money(row["max_price"]))
            for row in orders
            if row["effective_week"] == period
        ]
        if purchases:
            sim.treasury.pending_cb_orders[period] = purchases

    def _prepare_step(self, policies, orders, previous):
        def prepare_opening():
            self._apply_pending(policies, orders)

        def prepare_commit():
            nonlocal prepared
            prepared = (
                Publication.prepare(self.sim, previous),
                canonical_value(self.sim.history[-1]),
                canonical_value(self.sim.event_history[-1]),
                self.sim.finance.pending_policy.copy(),
            )

        prepared = None
        self.sim.step(prepare_opening=prepare_opening, prepare_commit=prepare_commit)
        return prepared

    def _loop(self):
        while True:
            with self._condition:
                self._condition.wait_for(
                    lambda: self._closed or self._mode in {"RUNNING", "STEPPING"}
                )
                if self._closed:
                    return
                self._in_step = True
                previous = self._publication
                policies, orders = tuple(self._policies), tuple(self._orders)
                started = time.perf_counter()

            try:
                publication, metrics, events, pending = self._prepare_step(
                    policies, orders, previous
                )
                period = publication.snapshot["week"]
                error = None
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"

            with self._condition:
                if self._closed:
                    return
                self._in_step = False
                if error:
                    self._mode = "ERROR"
                    self._remaining = 0
                    self._last_runtime_error = error
                else:
                    self._publication = publication
                    self._published_pending = pending
                    self._history.append(metrics)
                    self._event_history.append(events)
                    self._policies = [
                        row for row in self._policies if row["effective_week"] > period
                    ]
                    self._orders = [row for row in self._orders if row["effective_week"] > period]
                    if self.sim.status == "TERMINATED":
                        self._mode = "TERMINATED"
                        self._remaining = 0
                    elif self._mode == "PAUSING":
                        self._mode = "PAUSED"
                    elif self._mode == "STEPPING":
                        self._remaining -= 1
                        if self._remaining == 0:
                            self._mode = "PAUSED"
                published_at = time.perf_counter()
                if not error:
                    previous_time = self._last_publication_time
                    interval = published_at - (
                        previous_time if previous_time is not None else started
                    )
                    self._effective_speed = 1.0 / interval if interval > 0 else 0.0
                    self._last_publication_time = published_at
                self._notify()

                if self._mode in {"RUNNING", "STEPPING"} and not self._max_speed:
                    pacing = 1.0 / self._speed
                    self._condition.wait_for(
                        lambda pacing=pacing: self._closed
                        or self._mode not in {"RUNNING", "STEPPING"}
                        or self._max_speed
                        or 1.0 / self._speed != pacing,
                        timeout=max(0.0, started + pacing - time.perf_counter()),
                    )

    def checkpoint(self, path):
        with self._condition:
            if self._closed:
                raise Conflict("Run sostituito da una nuova simulazione")
            if self._mode != "PAUSED" or self._in_step or self._saving:
                raise Conflict("Salvataggio disponibile solo in pausa")
            self._saving = True
            commands = tuple(self._commands.values())
            server_sequence = self._command_sequence
            policies, orders = tuple(self._policies), tuple(self._orders)
        try:
            return save_checkpoint(
                self.sim,
                path,
                commands=commands,
                server_sequence=server_sequence,
                policies=policies,
                orders=orders,
            )
        finally:
            with self._condition:
                self._saving = False
                self._condition.notify_all()

    def close(self):
        with self._condition:
            self._closed = True
            self._condition.notify_all()
            self._condition.wait_for(lambda: not self._saving)
        self._worker.join()


class RunService:
    def __init__(self):
        self._lock = threading.Lock()
        self._replace_lock = threading.Lock()
        self._runner = None

    def current(self, run_id):
        with self._lock:
            if self._runner is None or self._runner.sim.run_id != run_id:
                raise KeyError(run_id)
            return self._runner

    def create(self, config):
        from economic_sim.simulation import Simulation

        sim = Simulation.from_config(config)
        return self._replace(Runner(sim, browser_owned=True))

    def import_checkpoint(self, path):
        sim, runtime = load_checkpoint(path)
        return self._replace(Runner(sim, browser_owned=True, runtime=runtime))

    def _replace(self, runner: Runner | None):
        with self._replace_lock:
            if self._runner:
                self._runner.close()
            with self._lock:
                self._runner = runner
        return runner

    def close(self):
        self._replace(None)
