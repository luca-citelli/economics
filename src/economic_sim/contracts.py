"""Contratti dati T01/T02. Aste finanziarie, runner e HTTP restano alle prossime milestone."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, model_serializer, model_validator

from economic_sim.config import (
    Amount,
    Fraction,
    Nonnegative,
    Positive,
    Price,
    Rate,
    StepUnit,
    StrictModel,
)
from economic_sim.money import money
from economic_sim.time_units import MONTHS_PER_YEAR, WEEKS_PER_YEAR

Identifier = Annotated[str, Field(min_length=1)]
Week = Annotated[int, Field(ge=0)]
Metric = Annotated[
    Decimal | float | int | None,
    BeforeValidator(lambda value: money(value) if isinstance(value, str) else value),
]


class Amortization(StrictModel):
    maturity_week: Week
    principal_per_period: Price


class Loan(StrictModel):
    id: Identifier
    borrower_id: int
    bank_id: int
    asset_account: Identifier
    debt_account: Identifier
    annual_rate: Rate
    originated_week: Week
    next_review_week: Week
    interest_from_week: Week
    arrears: Amount
    purpose: str
    collateral_ids: tuple[str, ...]
    status: Literal["performing", "arrears", "closed", "written_down"]
    recall_notice_week: Week | None = None
    arrears_weeks: Annotated[int, Field(ge=0)] = 0
    collateral_value: Amount = Decimal("0")
    amortization: Amortization | None = None
    # Capitale residuo sempre letto dagli account, non duplicato nel contratto.

    @model_validator(mode="after")
    def dates(self):
        if (
            self.interest_from_week != self.originated_week + 1
            or self.next_review_week < self.interest_from_week
        ):
            raise ValueError("Interessi/revisione soltanto dallo step successivo")
        if (self.purpose == "capacity_expansion") != (self.amortization is not None):
            raise ValueError("Il prestito per espansione richiede un piano rateale")
        if self.amortization and self.amortization.maturity_week < self.interest_from_week:
            raise ValueError("Scadenza anteriore alla prima rata")
        return self

    @model_serializer(mode="wrap")
    def serialize(self, handler):
        data = handler(self)
        if self.amortization is None:
            data.pop("amortization", None)
        return data

    def principal_due(self, outstanding, week):
        if self.amortization is None or week < self.interest_from_week:
            return Decimal(0)
        periods_left = max(0, self.amortization.maturity_week - week)
        return max(Decimal(0), outstanding - self.amortization.principal_per_period * periods_left)


class CentralBankLoan(StrictModel):
    id: Identifier
    bank_id: int
    principal: Price
    annual_rate: Rate
    originated_week: Week
    due_week: Week
    facility: Literal["ordinary", "emergency"]
    collateral_account: Identifier
    collateral_amount: Price
    haircut: Fraction
    status: Literal["performing", "arrears", "closed"]


class CreditDecision(StrictModel):
    request_id: Identifier
    borrower_id: int
    bank_id: int | None
    requested: Price
    granted: Amount
    annual_rate: Rate | None
    status: Literal["approved", "partial", "rejected", "duplicate"]
    reason: Identifier


class Bond(StrictModel):
    id: Identifier
    issuer_id: int
    holder_id: int
    face_value: Price
    issue_price: Price
    issued_week: Week
    maturity_week: Week
    asset_account: Identifier
    liability_account: Identifier

    @model_validator(mode="after")
    def maturity(self):
        if self.maturity_week - self.issued_week not in (MONTHS_PER_YEAR, WEEKS_PER_YEAR):
            raise ValueError("I bond D1 durano un anno del modello")
        return self


class ShareIssue(StrictModel):
    id: Identifier
    issuer_id: int
    total_shares: Amount
    capital_account: Identifier
    last_issue_price: Price | None = None


class ShareHolding(StrictModel):
    issue_id: Identifier
    owner_id: int
    quantity: Amount
    asset_account: Identifier


class Offer(StrictModel):
    seller_id: int
    product_id: int
    quantity: Nonnegative
    price: Price
    quality: Positive
    week: Week


class Order(StrictModel):
    buyer_id: int
    product_id: int
    quantity: Nonnegative
    budget: Amount
    max_price: Price
    week: Week


class Trade(StrictModel):
    id: Identifier
    buyer_id: int
    seller_id: int
    product_id: int
    quantity: Positive
    price: Price
    total_cost: Price
    payment_id: Identifier
    instrument_id: str | None


class MarketResult(StrictModel):
    market_id: Identifier
    week: Week
    offers: tuple[Offer, ...]
    financeable_demand: Nonnegative
    unfinanceable_demand: Nonnegative
    trades: tuple[Trade, ...]
    unfilled_demand: Nonnegative
    residual_supply: Nonnegative
    offered_price: Price | None
    transacted_price: Price | None
    failure_reasons: dict[str, Annotated[int, Field(ge=0)]]


class PolicyPatch(StrictModel):
    reserve_rate: Rate | None = None
    policy_rate: Rate | None = None
    emergency_rate: Rate | None = None
    emergency_lending_enabled: bool | None = None
    facility_cap_share: Fraction | None = None
    ordinary_haircut: Fraction | None = None
    emergency_haircut: Fraction | None = None
    weekly_bond_purchase_budget: Amount | None = None

    @model_validator(mode="after")
    def not_empty(self):
        if not any(value is not None for value in self.model_dump().values()):
            raise ValueError("Patch monetaria vuota")
        return self


class PolicyCommand(StrictModel):
    schema_version: Literal[1]
    command_id: Identifier
    submitted_at: Identifier  # solo metadato; non entra nel checksum economico
    effective_week: Annotated[int, Field(ge=1)]
    server_sequence: Annotated[int, Field(ge=1)]
    type: Literal["policy"]
    patch: PolicyPatch


class Snapshot(StrictModel):
    schema_version: Literal[1]
    engine_version: str
    run_id: Identifier
    step_unit: StepUnit
    week: Week
    state_version: Annotated[int, Field(ge=0)]
    status: Literal["PAUSED", "ERROR", "TERMINATED"]
    checksum: Identifier
    checksum_version: Literal[1, 2] = 1
    metrics: dict[str, Metric]
    markets: tuple[MarketResult, ...]
    events: tuple[str, ...]
    pending_commands: tuple[PolicyCommand, ...]
