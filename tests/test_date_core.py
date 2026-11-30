import pytest

from slotguard import (
    ASREvidence, ASRHypothesis, Action, DateCandidate, DateFixtureScorer, FixtureScorer,
    InterpretationContext, Policy, Reason, RecoveryState, SlotDefinition, decide,
)


@pytest.mark.parametrize("slot_name", ["payment_date", "delivery_date", "appointment_date"])
def test_date_slots_use_the_shared_public_decision_contract(slot_name: str) -> None:
    result = decide(
        ASREvidence(ASRHypothesis("tanggal lima besok", "stored-primary")),
        SlotDefinition(slot_name, kind="date"),
        InterpretationContext(slot_name, call_date="2026-11-04", timezone="Asia/Jakarta"),
        RecoveryState(), scorer=DateFixtureScorer("2026-11-05", 0.99, "clear-date"),
    )

    assert result.candidate == DateCandidate("2026-11-05")
    assert result.action is Action.ACCEPT
    assert result.reasons == (
        Reason.DATE_NORMALIZED, Reason.FIXTURE_SCORE, Reason.BELOW_OR_EQUAL_THRESHOLD,
    )
    assert result.estimate is not None
    assert result.estimate.probability == 0.99
    assert result.estimate.is_fixture
    assert result.state == RecoveryState()


@pytest.mark.parametrize("policy", list(Policy))
@pytest.mark.parametrize(("transcript", "context", "reason"), [
    ("", InterpretationContext("date"), Reason.MISSING_DATE),
    ("the fifteenth", InterpretationContext("date"), Reason.MISSING_DATE_CONTEXT),
    ("lima belas Maret", InterpretationContext("date"), Reason.MISSING_DATE_CONTEXT),
    ("tanggal lima besok", InterpretationContext(
        "date", call_date="2026-11-14", timezone="Asia/Jakarta",
    ), Reason.CONFLICTING_DATE_CONTEXT),
    ("15 March 2027", InterpretationContext("date", established_year=2026), Reason.CONFLICTING_DATE_CONTEXT),
    ("tomorrow", InterpretationContext("date", call_date="2026-11-04"), Reason.MISSING_DATE_CONTEXT),
    ("15 March 2027 at 10 am", InterpretationContext("date"), Reason.UNSUPPORTED_EXPRESSION),
    ("31 April 2027", InterpretationContext("date"), Reason.INVALID_CALENDAR_DATE),
])
def test_unusable_dates_share_clarification_and_unresolved_rules(
    policy: Policy, transcript: str, context: InterpretationContext, reason: Reason,
) -> None:
    result = decide(
        ASREvidence(ASRHypothesis(transcript, "stored-primary")), SlotDefinition("date", kind="date"),
        context, RecoveryState(), policy=policy,
        scorer=DateFixtureScorer("2027-03-15", 0.99, "cannot-invent-a-candidate"),
    )

    assert result.candidate is None
    assert result.estimate is None
    assert reason in result.reasons
    assert result.action is (Action.UNRESOLVED if policy is Policy.NEVER_CONFIRM else Action.CLARIFY)
    assert result.state == RecoveryState(0 if policy is Policy.NEVER_CONFIRM else 1)


@pytest.mark.parametrize(("policy", "used", "action", "updated_used"), [
    (Policy.THRESHOLD, 0, Action.CONFIRM, 1),
    (Policy.ALWAYS_CONFIRM, 1, Action.CONFIRM, 2),
    (Policy.NEVER_CONFIRM, 0, Action.ACCEPT, 0),
    (Policy.THRESHOLD, 2, Action.UNRESOLVED, 2),
    (Policy.ALWAYS_CONFIRM, 2, Action.UNRESOLVED, 2),
])
def test_clear_self_correction_keeps_the_final_stated_value_across_policies(
    policy: Policy, used: int, action: Action, updated_used: int,
) -> None:
    result = decide(
        ASREvidence(
            ASRHypothesis("15 March 2027, no, 16 March 2027", "stored-primary"),
            alternatives=(ASRHypothesis("17 March 2027", "stored-secondary"),),
        ),
        SlotDefinition("date", kind="date"), InterpretationContext("date"),
        RecoveryState(used), policy=policy,
    )

    assert result.candidate == DateCandidate("2027-03-16")
    assert result.estimate is None
    assert Reason.PROBABILITY_UNAVAILABLE in result.reasons
    assert result.action is action
    assert result.state == RecoveryState(updated_used)
    if used == 2:
        assert Reason.BUDGET_EXHAUSTED in result.reasons


def test_past_stated_date_is_independent_of_business_booking_rules() -> None:
    host_earliest_booking = "2027-01-01"
    result = decide(
        ASREvidence(ASRHypothesis("15 March 2020", "stored-primary")),
        SlotDefinition("appointment_date", kind="date"),
        InterpretationContext("appointment_date", call_date="2026-11-04", timezone="Asia/Jakarta"),
        RecoveryState(2), scorer=DateFixtureScorer("2020-03-15", 0.99, "faithful-past-date"),
    )

    assert result.candidate == DateCandidate("2020-03-15")
    assert isinstance(result.candidate, DateCandidate)
    assert result.candidate.iso_date < host_earliest_booking
    assert result.action is Action.ACCEPT
    assert result.state == RecoveryState(2)


@pytest.mark.parametrize("scorer", [
    DateFixtureScorer("2027-03-16", 0.99, "wrong-date"),
    FixtureScorer(20270315, 0.99, "wrong-slot-type"),
])
def test_date_scores_must_describe_the_primary_date(scorer: DateFixtureScorer | FixtureScorer) -> None:
    with pytest.raises(ValueError, match="primary candidate"):
        decide(
            ASREvidence(ASRHypothesis("15 March 2027", "stored-primary")),
            SlotDefinition("date", kind="date"), InterpretationContext("date"),
            RecoveryState(), scorer=scorer,
        )


def test_date_clarification_cannot_exceed_the_recovery_budget() -> None:
    result = decide(
        ASREvidence(ASRHypothesis("the fifteenth", "stored-primary")),
        SlotDefinition("date", kind="date"), InterpretationContext("date"), RecoveryState(2),
    )

    assert result.candidate is None
    assert result.action is Action.UNRESOLVED
    assert result.state == RecoveryState(2)
    assert Reason.BUDGET_EXHAUSTED in result.reasons
