"""Evaluation-only references and an explicitly idealized comparison assumption."""

from dataclasses import dataclass
from enum import StrEnum

from .models import Action, AmountCandidate, Decision
from .recovery import Conversation


class FinalOutcome(StrEnum):
    CORRECTLY_ACCEPTED = "correctly_accepted"
    WRONGLY_ACCEPTED = "wrongly_accepted"
    UNRESOLVED = "unresolved"
    UNSUPPORTED_BRANCH = "unsupported_branch"


@dataclass(frozen=True)
class Evaluation:
    reference: AmountCandidate
    final_outcome: FinalOutcome
    accepted_value: AmountCandidate | None
    initial_silent_error: bool
    recovery_exchanges: int
    final_cost: float | None


def _evaluate(
    initial: Decision, reference: AmountCandidate, accepted: AmountCandidate | None,
    exchanges: int, *, supported: bool,
) -> Evaluation:
    if type(reference.rupiah) is not int or reference.rupiah < 0:
        raise ValueError("Evaluation references must be nonnegative whole-rupiah amounts")
    silent_error = initial.action is Action.ACCEPT and initial.candidate != reference
    if not supported:
        return Evaluation(reference, FinalOutcome.UNSUPPORTED_BRANCH, None, silent_error, exchanges, None)
    costs = initial.costs
    cost = exchanges * costs.recovery_turn
    if accepted is None:
        outcome = FinalOutcome.UNRESOLVED
        cost += costs.unresolved
    elif accepted == reference:
        outcome = FinalOutcome.CORRECTLY_ACCEPTED
    else:
        outcome = FinalOutcome.WRONGLY_ACCEPTED
        cost += costs.miss
    return Evaluation(reference, outcome, accepted, silent_error, exchanges, cost)


def evaluate_conversation(conversation: Conversation, reference: AmountCandidate) -> Evaluation:
    """References label results only; they are never inputs to runtime recovery."""
    final = conversation.final
    accepted = final.candidate if final.action is Action.ACCEPT else None
    if accepted is not None and not isinstance(accepted, AmountCandidate):
        raise ValueError("Recovery evaluation currently supports amount slots only")
    return _evaluate(
        conversation.decisions[0], reference, accepted, final.state.exchanges_used,
        supported=conversation.supported,
    )


def idealized_comparison(initial: Decision, reference: AmountCandidate) -> Evaluation:
    """Assume the first recovery reply is understood and captures the reference perfectly.

    This is an oracle comparison, never evidence of real spoken recovery. It does
    not change direct acceptance or manufacture a question when the budget is zero.
    """
    accepted = initial.candidate if initial.action is Action.ACCEPT else None
    if initial.action in (Action.CONFIRM, Action.CLARIFY):
        accepted = reference
    if accepted is not None and not isinstance(accepted, AmountCandidate):
        raise ValueError("Idealized recovery currently supports amount slots only")
    return _evaluate(initial, reference, accepted, initial.state.exchanges_used, supported=True)
