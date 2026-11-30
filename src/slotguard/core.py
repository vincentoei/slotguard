"""Reliability estimation and policy selection share the primary candidate."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from .amounts import normalize_amount
from .dates import normalize_date
from .digit_strings import normalize_digit_string
from .models import (
    ASREvidence, Action, AmountCandidate, CorrectnessEstimate, DateCandidate, Decision,
    DigitStringCandidate,
    IllustrativeCosts, InterpretationContext, Policy, Reason, RecoveryState,
    SlotDefinition, NormalizedAmount, NormalizedDate, NormalizedDigitString,
)


class ReliabilityScorer(Protocol):
    def estimate(
        self, evidence: ASREvidence, slot: SlotDefinition,
        context: InterpretationContext, candidate: AmountCandidate | DateCandidate | DigitStringCandidate,
    ) -> CorrectnessEstimate: ...


@dataclass(frozen=True)
class FixtureScorer:
    """A hand-set score bound to one value, never an ASR or calibrated score."""

    candidate_rupiah: int
    probability: float | None
    fixture_id: str

    def __post_init__(self) -> None:
        CorrectnessEstimate(self.probability, self.fixture_id, is_fixture=True)

    def estimate(
        self, evidence: ASREvidence, slot: SlotDefinition,
        context: InterpretationContext, candidate: AmountCandidate | DateCandidate | DigitStringCandidate,
    ) -> CorrectnessEstimate:
        if not isinstance(candidate, AmountCandidate) or candidate.rupiah != self.candidate_rupiah:
            raise ValueError("Score fixture does not describe the primary candidate")
        return CorrectnessEstimate(self.probability, self.fixture_id, is_fixture=True)


@dataclass(frozen=True)
class DateFixtureScorer:
    """A hand-set score bound to one calendar date; never a calibrated score."""

    candidate_date: str
    probability: float | None
    fixture_id: str

    def __post_init__(self) -> None:
        DateCandidate(self.candidate_date)
        CorrectnessEstimate(self.probability, self.fixture_id, is_fixture=True)

    def estimate(
        self, evidence: ASREvidence, slot: SlotDefinition,
        context: InterpretationContext, candidate: AmountCandidate | DateCandidate | DigitStringCandidate,
    ) -> CorrectnessEstimate:
        if not isinstance(candidate, DateCandidate) or candidate.iso_date != self.candidate_date:
            raise ValueError("Score fixture does not describe the primary candidate")
        return CorrectnessEstimate(self.probability, self.fixture_id, is_fixture=True)


@dataclass(frozen=True)
class DigitStringFixtureScorer:
    """A hand-set score bound to the exact identifier, including zeros and prefix."""

    candidate_digit_string: str
    probability: float | None
    fixture_id: str

    def __post_init__(self) -> None:
        DigitStringCandidate(self.candidate_digit_string)
        CorrectnessEstimate(self.probability, self.fixture_id, is_fixture=True)

    def estimate(
        self, evidence: ASREvidence, slot: SlotDefinition,
        context: InterpretationContext, candidate: AmountCandidate | DateCandidate | DigitStringCandidate,
    ) -> CorrectnessEstimate:
        if not isinstance(candidate, DigitStringCandidate) or candidate.value != self.candidate_digit_string:
            raise ValueError("Score fixture does not describe the primary candidate")
        return CorrectnessEstimate(self.probability, self.fixture_id, is_fixture=True)


def decide(
    evidence: ASREvidence,
    slot: SlotDefinition,
    context: InterpretationContext,
    state: RecoveryState,
    *,
    scorer: ReliabilityScorer | None = None,
    policy: Policy = Policy.THRESHOLD,
    costs: IllustrativeCosts = IllustrativeCosts(),
) -> Decision:
    if context.requested_slot != slot.name:
        raise ValueError("Interpretation context must identify the requested slot")
    normalized: NormalizedAmount | NormalizedDate | NormalizedDigitString
    if slot.kind == "digit_string":
        normalized = normalize_digit_string(evidence.primary.transcript, slot)
    elif slot.kind == "date":
        normalized = normalize_date(evidence.primary.transcript, context)
    else:
        normalized = normalize_amount(evidence.primary.transcript)
    return _decide_normalized(
        normalized, evidence, slot, context, state, scorer=scorer, policy=policy, costs=costs,
    )


def _decide_normalized(
    normalized: NormalizedAmount | NormalizedDate | NormalizedDigitString,
    evidence: ASREvidence, slot: SlotDefinition, context: InterpretationContext, state: RecoveryState,
    *, scorer: ReliabilityScorer | None, policy: Policy, costs: IllustrativeCosts,
) -> Decision:
    candidate = normalized.candidate
    estimate = (
        scorer.estimate(evidence, slot, context, candidate)
        if policy is Policy.THRESHOLD and scorer is not None and candidate is not None
        else None
    )
    reasons = [normalized.reason]
    if estimate and estimate.is_fixture:
        reasons.append(Reason.FIXTURE_SCORE)
    probability = estimate.probability if estimate else None
    if probability is None:
        reasons.append(Reason.PROBABILITY_UNAVAILABLE)
    if policy is Policy.NEVER_CONFIRM:
        action = Action.ACCEPT if candidate is not None else Action.UNRESOLVED
        reasons.append(Reason.NEVER_CONFIRM)
    elif candidate is None:
        action = Action.CLARIFY
    elif policy is Policy.ALWAYS_CONFIRM:
        action = Action.CONFIRM
        reasons.append(Reason.ALWAYS_CONFIRM)
    elif probability is None:
        action = Action.CONFIRM
    elif (1 - Decimal(str(probability))) * Decimal(str(costs.miss)) > Decimal(str(costs.recovery_turn)):
        action = Action.CONFIRM
        reasons.append(Reason.ABOVE_THRESHOLD)
    else:
        action = Action.ACCEPT
        reasons.append(Reason.BELOW_OR_EQUAL_THRESHOLD)
    if action in (Action.CLARIFY, Action.CONFIRM):
        if state.exchanges_used == state.max_exchanges:
            action = Action.UNRESOLVED
            reasons.append(Reason.BUDGET_EXHAUSTED)
        else:
            state = RecoveryState(state.exchanges_used + 1, state.max_exchanges)
    return Decision(candidate, estimate, action, tuple(reasons), state, policy, costs)
