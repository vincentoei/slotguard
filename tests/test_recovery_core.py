import pytest

from slotguard import (
    ASREvidence, ASRHypothesis, Action, AmountCandidate, FixtureScorer, InterpretationContext,
    Policy, RecoveryState, SlotDefinition, decide, respond,
    RecoveryQuestion, StoredResponse, run_conversation,
)


def evidence(text: str, *alternatives: str) -> ASREvidence:
    return ASREvidence(
        ASRHypothesis(text, "hand-written-primary-fixture"),
        tuple(ASRHypothesis(item, "hand-written-secondary-fixture") for item in alternatives),
    )


@pytest.mark.parametrize("policy", [Policy.THRESHOLD, Policy.ALWAYS_CONFIRM])
def test_clear_affirmation_accepts_the_exact_checked_amount(policy: Policy) -> None:
    slot = SlotDefinition()
    context = InterpretationContext(slot.name)
    question = decide(evidence("lima ratus ribu"), slot, context, RecoveryState(), policy=policy)
    result = respond(question, evidence("ya benar"), slot, context)

    assert result.action is Action.ACCEPT
    assert result.candidate == AmountCandidate(500_000)
    assert result.state == RecoveryState(1)


@pytest.mark.parametrize(("reply", "alternatives", "kind", "action"), [
    ("yes", (), "affirmation", Action.ACCEPT),
    ("correct", (), "affirmation", Action.ACCEPT),
    ("tidak", (), "rejection", Action.CLARIFY),
    ("no that's wrong", (), "rejection", Action.CLARIFY),
    ("", (), "silence", Action.CONFIRM),
    ("maybe", (), "unclear", Action.CONFIRM),
    ("yes no", (), "unclear", Action.CONFIRM),
    ("yes", ("no",), "unclear", Action.CONFIRM),
    ("no", ("yes",), "unclear", Action.CONFIRM),
    ("yes", ("no fifty thousand",), "unclear", Action.CONFIRM),
    ("yes", ("",), "unclear", Action.CONFIRM),
])
@pytest.mark.parametrize("policy", [Policy.THRESHOLD, Policy.ALWAYS_CONFIRM])
def test_response_classes_do_not_turn_unusable_replies_into_acceptance(
    reply: str, alternatives: tuple[str, ...], kind: str, action: Action, policy: Policy,
) -> None:
    slot = SlotDefinition()
    context = InterpretationContext(slot.name)
    question = decide(evidence("500000"), slot, context, RecoveryState(), policy=policy)
    result = respond(question, evidence(reply, *alternatives), slot, context)

    assert result.response_kind == kind
    assert result.action is action
    assert result.state == RecoveryState(1 if action is Action.ACCEPT else 2)
    assert result.candidate == (None if action is Action.CLARIFY else AmountCandidate(500_000))


@pytest.mark.parametrize("reply", [
    "no fifty thousand", "ya, lima puluh ribu", "actually fifty thousand",
    "fifty thousand", "five hundred thousand, I mean fifty thousand",
    "lima ratus ribu eh lima puluh ribu", "bukan lima ratus ribu tapi lima puluh ribu",
])
def test_corrections_and_self_corrections_are_reassessed_as_new_candidates(reply: str) -> None:
    slot = SlotDefinition()
    context = InterpretationContext(slot.name)
    question = decide(evidence("500000"), slot, context, RecoveryState())
    result = respond(
        question, evidence(reply), slot, context,
        scorer=FixtureScorer(50_000, 0.99, "replacement-hand-set-score"),
    )

    assert result.response_kind == "correction"
    assert result.action is Action.ACCEPT
    assert result.candidate == AmountCandidate(50_000)
    assert result.estimate is not None and result.estimate.source == "replacement-hand-set-score"
    assert result.state == RecoveryState(1)


def test_changed_candidate_needs_a_fresh_score_and_can_be_confirmed_on_the_last_exchange() -> None:
    slot = SlotDefinition()
    context = InterpretationContext(slot.name)
    question = decide(evidence("500000"), slot, context, RecoveryState())
    correction = respond(question, evidence("no 50000"), slot, context)
    final = respond(correction, evidence("yes"), slot, context)

    assert correction.action is Action.CONFIRM
    assert correction.candidate == AmountCandidate(50_000)
    assert correction.estimate is None
    assert correction.state == RecoveryState(2)
    assert final.action is Action.ACCEPT and final.candidate == AmountCandidate(50_000)
    assert final.state == RecoveryState(2)


@pytest.mark.parametrize(("reply", "action", "value"), [
    ("yes", Action.ACCEPT, 500_000),
    ("no 50000", Action.UNRESOLVED, 50_000),
    ("no", Action.UNRESOLVED, None),
    ("", Action.UNRESOLVED, 500_000),
    ("maybe", Action.UNRESOLVED, 500_000),
])
def test_last_reply_can_resolve_but_never_emits_a_third_question(
    reply: str, action: Action, value: int | None,
) -> None:
    slot = SlotDefinition()
    context = InterpretationContext(slot.name)
    question = decide(evidence("500000"), slot, context, RecoveryState(1))
    result = respond(question, evidence(reply), slot, context)
    assert result.action is action
    assert result.candidate == (AmountCandidate(value) if value is not None else None)
    assert result.state == RecoveryState(2)


def test_complete_replay_matches_response_to_the_exact_question_history() -> None:
    first = RecoveryQuestion(Action.CONFIRM, 500_000)
    second = RecoveryQuestion(Action.CONFIRM, 50_000)
    result = run_conversation(
        evidence("500000"), SlotDefinition(), InterpretationContext("promised_payment_amount"),
        responses=(
            StoredResponse((first,), evidence("no 50000")),
            StoredResponse((first, second), evidence("yes")),
        ),
    )

    assert result.supported
    assert [item.action for item in result.decisions] == [Action.CONFIRM, Action.CONFIRM, Action.ACCEPT]
    assert [item.state.exchanges_used for item in result.decisions] == [1, 2, 2]
    assert result.final.candidate == AmountCandidate(50_000)
    assert [item.primary.transcript for item in result.responses] == ["no 50000", "yes"]


def test_response_to_another_value_is_unsupported_coverage_instead_of_an_invented_reply() -> None:
    result = run_conversation(
        evidence("500000"), SlotDefinition(), InterpretationContext("promised_payment_amount"),
        responses=(StoredResponse((RecoveryQuestion(Action.CONFIRM, 50_000),), evidence("yes")),),
    )
    assert not result.supported
    assert result.final.action is Action.CONFIRM
    assert result.responses == ()


def test_rejection_discards_the_old_value_and_a_final_reask_can_resolve() -> None:
    slot = SlotDefinition()
    context = InterpretationContext(slot.name)
    question = decide(evidence("500000"), slot, context, RecoveryState())
    reask = respond(question, evidence("no"), slot, context)
    final = respond(reask, evidence("50000"), slot, context, scorer=FixtureScorer(50_000, 1.0, "new-value"))
    assert reask.action is Action.CLARIFY and reask.candidate is None
    assert final.action is Action.ACCEPT and final.candidate == AmountCandidate(50_000)
    assert final.state == RecoveryState(2)


@pytest.mark.parametrize("reply", ["no USD 500", "no two point five rupiah", "no fifty or five hundred thousand"])
def test_unusable_explicit_corrections_do_not_leave_the_old_value_ready_for_acceptance(reply: str) -> None:
    slot = SlotDefinition()
    context = InterpretationContext(slot.name)
    question = decide(evidence("500000"), slot, context, RecoveryState())
    result = respond(question, evidence(reply), slot, context)
    assert result.response_kind == "correction"
    assert result.action is Action.CLARIFY and result.candidate is None
    assert result.state == RecoveryState(2)


def test_explicit_primary_correction_is_preserved_despite_a_generic_yes_alternative() -> None:
    slot = SlotDefinition()
    context = InterpretationContext(slot.name)
    question = decide(evidence("500000"), slot, context, RecoveryState())
    result = respond(question, evidence("yes fifty thousand", "yes"), slot, context)
    assert result.response_kind == "correction"
    assert result.candidate == AmountCandidate(50_000) and result.action is Action.CONFIRM


def test_score_bound_to_the_old_candidate_cannot_be_reused_for_a_correction() -> None:
    slot = SlotDefinition()
    context = InterpretationContext(slot.name)
    old_score = FixtureScorer(500_000, 0.8, "old-value")
    question = decide(evidence("500000"), slot, context, RecoveryState(), scorer=old_score)
    with pytest.raises(ValueError, match="primary candidate"):
        respond(question, evidence("no 50000"), slot, context, scorer=old_score)


@pytest.mark.parametrize("policy", [Policy.THRESHOLD, Policy.ALWAYS_CONFIRM])
def test_always_confirm_reassesses_final_corrections_without_assuming_capture_is_correct(policy: Policy) -> None:
    slot = SlotDefinition()
    context = InterpretationContext(slot.name)
    question = decide(evidence("500000"), slot, context, RecoveryState(1), policy=policy)
    result = respond(question, evidence("no 50000"), slot, context, scorer=FixtureScorer(50_000, 1.0, "final"))
    assert result.action is (Action.ACCEPT if policy is Policy.THRESHOLD else Action.UNRESOLVED)
    assert result.state == RecoveryState(2)


def test_terminal_decisions_do_not_allow_more_responses() -> None:
    slot = SlotDefinition()
    context = InterpretationContext(slot.name)
    accepted = decide(evidence("500000"), slot, context, RecoveryState(), policy=Policy.NEVER_CONFIRM)
    with pytest.raises(ValueError, match="outstanding"):
        respond(accepted, evidence("yes"), slot, context)


def test_clarification_and_confirmation_share_the_budget_and_a_final_correction_can_resolve() -> None:
    slot = SlotDefinition()
    context = InterpretationContext(slot.name)
    question = decide(evidence(""), slot, context, RecoveryState())
    still_missing = respond(question, evidence("yes"), slot, context)
    result = respond(
        still_missing, evidence("no fifty thousand"), slot, context,
        scorer=FixtureScorer(50_000, 1.0, "final-hand-set-score"),
    )
    assert still_missing.action is Action.CLARIFY and still_missing.state == RecoveryState(2)
    assert result.action is Action.ACCEPT and result.candidate == AmountCandidate(50_000)
    assert result.state == RecoveryState(2)
