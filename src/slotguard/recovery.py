"""Bounded payment-amount recovery from stored response evidence."""

from dataclasses import dataclass, replace
import re

from .amounts import normalize_amount
from .core import ReliabilityScorer, _decide_normalized, decide
from .models import (
    ASREvidence, Action, AmountCandidate, Decision, IllustrativeCosts, InterpretationContext,
    Policy, Reason, RecoveryState, ResponseKind, SlotDefinition,
)


_AFFIRMATIONS = {"yes", "yeah", "yes correct", "yes that's right", "correct", "that's right",
                 "ya", "iya", "benar", "betul", "ya benar", "iya benar", "ya betul"}
_REJECTIONS = {"no", "no that's wrong", "that's wrong", "incorrect", "tidak", "bukan", "salah"}


def _interpret(text: str) -> tuple[ResponseKind, str]:
    text = " ".join(text.lower().split()).rstrip(".!?")
    if len(text) > 256:
        return ResponseKind.UNCLEAR, text
    if not text:
        return ResponseKind.SILENCE, text
    if text in _AFFIRMATIONS:
        return ResponseKind.AFFIRMATION, text
    if text in _REJECTIONS:
        return ResponseKind.REJECTION, text
    correction = re.fullmatch(r"(?:bukan|not) (.+?) (?:tapi|but) (.+)", text)
    if correction and normalize_amount(correction[1]).candidate is not None:
        return ResponseKind.CORRECTION, correction[2]
    parts = re.split(r"\s*(?:,?\s+)(?:i mean|maksud saya|eh)\s+", text)
    if len(parts) == 2 and normalize_amount(parts[0]).candidate is not None:
        return ResponseKind.CORRECTION, parts[1]
    if normalize_amount(text).candidate is not None:
        return ResponseKind.CORRECTION, text
    prefix = re.match(r"^(?:no|tidak|bukan|yes|ya|iya|actually|sebenarnya|maksud saya|i mean)[, ]+(.+)$", text)
    if prefix and prefix[1] not in _AFFIRMATIONS | _REJECTIONS:
        return ResponseKind.CORRECTION, prefix[1]
    return ResponseKind.UNCLEAR, text


def _retry(question: Decision, action: Action, reason: Reason, kind: ResponseKind) -> Decision:
    state = question.state
    reasons: tuple[Reason, ...] = (reason,)
    if state.exchanges_used == state.max_exchanges:
        action = Action.UNRESOLVED
        reasons += (Reason.BUDGET_EXHAUSTED,)
    else:
        state = RecoveryState(state.exchanges_used + 1, state.max_exchanges)
    rejected = kind is ResponseKind.REJECTION
    return replace(
        question, action=action, reasons=reasons, state=state, response_kind=kind,
        candidate=None if rejected else question.candidate,
        estimate=None if rejected else question.estimate,
    )


def respond(
    question: Decision, evidence: ASREvidence, slot: SlotDefinition,
    context: InterpretationContext, *, scorer: ReliabilityScorer | None = None,
) -> Decision:
    """Apply a reply to the outstanding question; its exchange is already reserved."""
    if slot.kind != "amount":
        raise ValueError("Response recovery currently supports payment-amount slots only")
    if context.requested_slot != slot.name:
        raise ValueError("Interpretation context must identify the requested slot")
    if question.action not in (Action.CONFIRM, Action.CLARIFY) or question.state.exchanges_used == 0:
        raise ValueError("A response requires an outstanding recovery question")
    kind, replacement = _interpret(evidence.primary.transcript)
    alternatives = [_interpret(item.transcript)[0] for item in evidence.alternatives]
    if kind in (ResponseKind.AFFIRMATION, ResponseKind.REJECTION) and any(
        alternative is not kind for alternative in alternatives
    ):
        kind = ResponseKind.UNCLEAR
    if kind is ResponseKind.CORRECTION:
        result = _decide_normalized(
            normalize_amount(replacement), evidence, slot, context, question.state,
            scorer=scorer, policy=question.policy, costs=question.costs,
        )
        return replace(
            result, reasons=(Reason.RESPONSE_CORRECTION, *result.reasons), response_kind=kind,
        )
    if kind is ResponseKind.AFFIRMATION and question.action is Action.CONFIRM:
        return replace(question, action=Action.ACCEPT, reasons=(Reason.RESPONSE_AFFIRMED,), response_kind=kind)
    if kind is ResponseKind.REJECTION:
        return _retry(question, Action.CLARIFY, Reason.RESPONSE_REJECTED, kind)
    if kind is ResponseKind.SILENCE:
        return _retry(question, question.action, Reason.RESPONSE_SILENT, kind)
    return _retry(question, question.action, Reason.RESPONSE_UNCLEAR, ResponseKind.UNCLEAR)


@dataclass(frozen=True)
class RecoveryQuestion:
    """A deterministic question key; the complete path identifies its dialogue branch."""

    action: Action
    candidate_rupiah: int | None = None

    def __post_init__(self) -> None:
        if self.action is Action.CONFIRM:
            if type(self.candidate_rupiah) is not int or self.candidate_rupiah < 0:
                raise ValueError("A confirmation must identify the checked whole-rupiah amount")
        elif self.action is not Action.CLARIFY or self.candidate_rupiah is not None:
            raise ValueError("A recovery question must confirm an amount or clarify without one")


@dataclass(frozen=True)
class StoredResponse:
    history: tuple[RecoveryQuestion, ...]
    evidence: ASREvidence
    scorer: ReliabilityScorer | None = None

    def __post_init__(self) -> None:
        if not 1 <= len(self.history) <= 2:
            raise ValueError("A stored response must identify one or two recovery questions")


@dataclass(frozen=True)
class Conversation:
    decisions: tuple[Decision, ...]
    responses: tuple[ASREvidence, ...]
    supported: bool

    @property
    def final(self) -> Decision:
        return self.decisions[-1]


def run_conversation(
    evidence: ASREvidence, slot: SlotDefinition, context: InterpretationContext,
    state: RecoveryState = RecoveryState(), *, responses: tuple[StoredResponse, ...] = (),
    scorer: ReliabilityScorer | None = None, policy: Policy = Policy.THRESHOLD,
    costs: IllustrativeCosts = IllustrativeCosts(),
) -> Conversation:
    """Replay only matching stored branches. Missing evidence is unsupported coverage."""
    if slot.kind != "amount":
        raise ValueError("Conversation recovery currently supports payment-amount slots only")
    branches = {response.history: response for response in responses}
    if len(branches) != len(responses):
        raise ValueError("Duplicate stored response history")
    decisions = [decide(evidence, slot, context, state, scorer=scorer, policy=policy, costs=costs)]
    used_responses: list[ASREvidence] = []
    history: tuple[RecoveryQuestion, ...] = ()
    while decisions[-1].action in (Action.CONFIRM, Action.CLARIFY):
        question = decisions[-1]
        amount = question.candidate
        history += (RecoveryQuestion(
            question.action, amount.rupiah if isinstance(amount, AmountCandidate) else None,
        ),)
        response = branches.get(history)
        if response is None:
            return Conversation(tuple(decisions), tuple(used_responses), supported=False)
        decisions.append(respond(question, response.evidence, slot, context, scorer=response.scorer))
        used_responses.append(response.evidence)
    return Conversation(tuple(decisions), tuple(used_responses), supported=True)
