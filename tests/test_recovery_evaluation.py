import pytest

from slotguard import (
    ASREvidence, ASRHypothesis, Action, AmountCandidate, FixtureScorer,
    InterpretationContext, Policy, RecoveryQuestion, SlotDefinition, StoredResponse,
    evaluate_conversation, idealized_comparison, run_conversation,
)


def evidence(text: str) -> ASREvidence:
    return ASREvidence(ASRHypothesis(text, "hand-written-fixture"))


@pytest.mark.parametrize(("reply", "score", "outcome", "value", "turns", "cost"), [
    ("no fifty thousand", 0.99, "correctly_accepted", 50_000, 1, 1.0),
    ("no five hundred thousand", 0.99, "wrongly_accepted", 500_000, 1, 11.0),
    ("maybe", None, "unresolved", None, 2, 7.0),
])
def test_final_outcomes_include_misunderstood_corrections_and_turn_costs(
    reply: str, score: float | None, outcome: str, value: int | None, turns: int, cost: float,
) -> None:
    question = RecoveryQuestion(Action.CONFIRM, 50_000)
    result = run_conversation(
        evidence("fifty thousand"), SlotDefinition(), InterpretationContext("promised_payment_amount"),
        responses=(
            StoredResponse((question,), evidence(reply), FixtureScorer(
                value or 50_000, score, "hand-set-response-score",
            ) if score is not None else None),
            StoredResponse((question, question), evidence("")),
        ),
    )
    evaluation = evaluate_conversation(result, AmountCandidate(50_000))
    assert evaluation.final_outcome == outcome
    assert evaluation.accepted_value == (AmountCandidate(value) if value is not None else None)
    assert evaluation.recovery_exchanges == turns
    assert evaluation.final_cost == cost
    assert evaluation.initial_silent_error is False


def test_references_change_evaluation_without_changing_runtime_decisions() -> None:
    result = run_conversation(
        evidence("500000"), SlotDefinition(), InterpretationContext("promised_payment_amount"),
        policy=Policy.NEVER_CONFIRM,
    )
    correct = evaluate_conversation(result, AmountCandidate(500_000))
    wrong = evaluate_conversation(result, AmountCandidate(50_000))
    assert correct.final_outcome == "correctly_accepted" and not correct.initial_silent_error
    assert wrong.final_outcome == "wrongly_accepted" and wrong.initial_silent_error
    assert wrong.recovery_exchanges == 0 and wrong.final_cost == 10.0
    assert result.final.candidate == AmountCandidate(500_000)


def test_missing_branch_is_not_counted_as_an_unresolved_caller_outcome() -> None:
    result = run_conversation(
        evidence("500000"), SlotDefinition(), InterpretationContext("promised_payment_amount"),
    )
    evaluation = evaluate_conversation(result, AmountCandidate(50_000))
    assert evaluation.final_outcome == "unsupported_branch"
    assert evaluation.final_cost is None
    assert evaluation.accepted_value is None


def test_idealized_comparison_explicitly_assumes_perfect_capture_after_one_question() -> None:
    result = run_conversation(
        evidence("500000"), SlotDefinition(), InterpretationContext("promised_payment_amount"),
    )
    comparison = idealized_comparison(result.decisions[0], AmountCandidate(50_000))
    assert comparison.final_outcome == "correctly_accepted"
    assert comparison.accepted_value == AmountCandidate(50_000)
    assert comparison.recovery_exchanges == 1 and comparison.final_cost == 1.0
    assert not result.supported


def test_correction_misrecognized_as_yes_can_accept_the_wrong_checked_value() -> None:
    result = run_conversation(
        evidence("500000"), SlotDefinition(), InterpretationContext("promised_payment_amount"),
        responses=(StoredResponse((RecoveryQuestion(Action.CONFIRM, 500_000),), evidence("yes")),),
    )
    evaluation = evaluate_conversation(result, AmountCandidate(50_000))
    assert result.final.candidate == AmountCandidate(500_000)
    assert evaluation.final_outcome == "wrongly_accepted"
    assert not evaluation.initial_silent_error
    assert idealized_comparison(result.decisions[0], AmountCandidate(50_000)).final_outcome == "correctly_accepted"
