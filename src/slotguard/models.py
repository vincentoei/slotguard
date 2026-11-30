"""Value contracts for stored evidence and observable decisions."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from math import isfinite
import re
from typing import Literal


class Action(StrEnum):
    ACCEPT = "accept"
    CONFIRM = "confirm"
    CLARIFY = "clarify"
    UNRESOLVED = "unresolved"


class Policy(StrEnum):
    THRESHOLD = "threshold"
    ALWAYS_CONFIRM = "always-confirm"
    NEVER_CONFIRM = "never-confirm"


class ResponseKind(StrEnum):
    AFFIRMATION = "affirmation"
    REJECTION = "rejection"
    CORRECTION = "correction"
    SILENCE = "silence"
    UNCLEAR = "unclear"


class Reason(StrEnum):
    DIGIT_STRING_NORMALIZED = "digit_string_normalized"
    MISSING_DIGIT_STRING = "missing_digit_string"
    AMBIGUOUS_DIGIT_STRING = "ambiguous_digit_string"
    DIGIT_COUNT_MISMATCH = "digit_count_mismatch"
    DATE_NORMALIZED = "date_normalized"
    MISSING_DATE = "missing_date"
    MISSING_DATE_CONTEXT = "missing_date_context"
    INVALID_DATE_CONTEXT = "invalid_date_context"
    CONFLICTING_DATE_CONTEXT = "conflicting_date_context"
    INVALID_CALENDAR_DATE = "invalid_calendar_date"
    AMBIGUOUS_DATE = "ambiguous_date"
    AMOUNT_NORMALIZED = "amount_normalized"
    MISSING_AMOUNT = "missing_amount"
    UNSUPPORTED_EXPRESSION = "unsupported_expression"
    UNSUPPORTED_CURRENCY = "unsupported_currency"
    FRACTIONAL_RUPIAH = "fractional_rupiah"
    AMBIGUOUS_AMOUNT = "ambiguous_amount"
    FIXTURE_SCORE = "fixture_score"
    PROBABILITY_UNAVAILABLE = "probability_unavailable"
    BELOW_OR_EQUAL_THRESHOLD = "acceptance_cost_at_or_below_turn_cost"
    ABOVE_THRESHOLD = "acceptance_cost_above_turn_cost"
    ALWAYS_CONFIRM = "always_confirm_control"
    NEVER_CONFIRM = "never_confirm_control"
    BUDGET_EXHAUSTED = "recovery_budget_exhausted"
    RESPONSE_AFFIRMED = "response_affirmed_checked_value"
    RESPONSE_REJECTED = "response_rejected_without_replacement"
    RESPONSE_SILENT = "response_silent"
    RESPONSE_UNCLEAR = "response_unclear"
    RESPONSE_CORRECTION = "response_replacement_reassessed"


@dataclass(frozen=True)
class ASRHypothesis:
    transcript: str
    source: str


@dataclass(frozen=True)
class ASREvidence:
    primary: ASRHypothesis
    alternatives: tuple[ASRHypothesis, ...] = ()


@dataclass(frozen=True)
class SlotDefinition:
    name: str = "promised_payment_amount"
    kind: Literal["amount", "date", "digit_string"] = "amount"
    currency: Literal["IDR"] | None = None
    digit_count: int | None = None

    def __post_init__(self) -> None:
        if self.kind == "amount" and self.currency is None:
            object.__setattr__(self, "currency", "IDR")
        if self.kind not in ("amount", "date", "digit_string") or (
            self.kind == "amount" and self.currency != "IDR"
            or self.kind != "amount" and self.currency is not None
        ):
            raise ValueError("Supported slots are IDR amounts, calendar dates or digit strings without currency")
        if self.digit_count is not None and (
            self.kind != "digit_string" or type(self.digit_count) is not int or self.digit_count < 1
        ):
            raise ValueError("digit_count must be a positive integer on a digit_string slot")


@dataclass(frozen=True)
class InterpretationContext:
    requested_slot: str
    prior_utterances: tuple[str, ...] = ()
    call_date: str | None = None
    timezone: str | None = None
    established_month: int | None = None
    established_year: int | None = None


@dataclass(frozen=True)
class AmountCandidate:
    rupiah: int


@dataclass(frozen=True)
class NormalizedAmount:
    candidate: AmountCandidate | None
    reason: Reason


@dataclass(frozen=True)
class DateCandidate:
    iso_date: str

    def __post_init__(self) -> None:
        if date.fromisoformat(self.iso_date).isoformat() != self.iso_date:
            raise ValueError("A date candidate must use YYYY-MM-DD")


@dataclass(frozen=True)
class NormalizedDate:
    candidate: DateCandidate | None
    reason: Reason


@dataclass(frozen=True)
class DigitStringCandidate:
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str) or not re.fullmatch(r"\+?[0-9]+", self.value):
            raise ValueError("A digit-string candidate must contain ASCII digits and an optional leading +")


@dataclass(frozen=True)
class NormalizedDigitString:
    candidate: DigitStringCandidate | None
    reason: Reason


@dataclass(frozen=True)
class CorrectnessEstimate:
    probability: float | None
    source: str
    is_fixture: bool

    def __post_init__(self) -> None:
        p = self.probability
        if p is not None and (isinstance(p, bool) or not isfinite(p) or not 0 <= p <= 1):
            raise ValueError("Correctness probability must be absent or finite in [0, 1]")
        if not self.source.strip():
            raise ValueError("A correctness estimate must identify its source")


@dataclass(frozen=True)
class RecoveryState:
    exchanges_used: int = 0
    max_exchanges: int = 2

    def __post_init__(self) -> None:
        if (
            type(self.exchanges_used) is not int
            or type(self.max_exchanges) is not int
            or not 0 <= self.exchanges_used <= self.max_exchanges <= 2
        ):
            raise ValueError("Recovery state must satisfy 0 <= used <= maximum <= 2")


@dataclass(frozen=True)
class IllustrativeCosts:
    miss: float = 10.0
    recovery_turn: float = 1.0
    unresolved: float = 5.0

    def __post_init__(self) -> None:
        for value in (self.miss, self.recovery_turn, self.unresolved):
            if isinstance(value, bool) or not isfinite(value) or value < 0:
                raise ValueError("Illustrative costs must be finite and nonnegative")
        if self.miss == 0:
            raise ValueError("The wrong-acceptance penalty must be positive")


@dataclass(frozen=True)
class Decision:
    candidate: AmountCandidate | DateCandidate | DigitStringCandidate | None
    estimate: CorrectnessEstimate | None
    action: Action
    reasons: tuple[Reason, ...]
    state: RecoveryState
    policy: Policy
    costs: IllustrativeCosts
    response_kind: ResponseKind | None = None
