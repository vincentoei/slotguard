import pytest

from slotguard import (
    ASREvidence, ASRHypothesis, Action, DateFixtureScorer, DigitStringCandidate,
    DigitStringFixtureScorer, FixtureScorer,
    InterpretationContext, Policy, Reason, RecoveryState, SlotDefinition, decide,
)


@pytest.mark.parametrize(("name", "speech", "value", "count"), [
    ("account_reference", "nol nol satu dua tiga empat", "001234", 6),
    ("contact_phone", "plus sixty two zero zero twelve thirty four", "+62001234", 8),
    ("booking_reference", "zero zero twelve thirty four", "001234", 6),
])
def test_fictional_identifiers_flow_through_the_public_core(
    name: str, speech: str, value: str, count: int,
) -> None:
    result = decide(
        ASREvidence(ASRHypothesis(speech, "fictional-typed-primary")),
        SlotDefinition(name, kind="digit_string", digit_count=count),
        InterpretationContext(name), RecoveryState(),
        scorer=DigitStringFixtureScorer(value, 0.99, "hand-set-digit-string"),
    )

    assert result.candidate == DigitStringCandidate(value)
    assert result.action is Action.ACCEPT
    assert result.reasons == (
        Reason.DIGIT_STRING_NORMALIZED, Reason.FIXTURE_SCORE, Reason.BELOW_OR_EQUAL_THRESHOLD,
    )
    assert result.estimate is not None and result.estimate.probability == 0.99
    assert result.estimate.is_fixture
    assert result.state == RecoveryState()


@pytest.mark.parametrize(("policy", "probability", "used", "action", "updated_used"), [
    (Policy.THRESHOLD, 0.99, 0, Action.ACCEPT, 0),
    (Policy.THRESHOLD, 0.8, 0, Action.CONFIRM, 1),
    (Policy.THRESHOLD, None, 1, Action.CONFIRM, 2),
    (Policy.THRESHOLD, 0.8, 2, Action.UNRESOLVED, 2),
    (Policy.THRESHOLD, 0.99, 2, Action.ACCEPT, 2),
    (Policy.ALWAYS_CONFIRM, 0.99, 0, Action.CONFIRM, 1),
    (Policy.ALWAYS_CONFIRM, 0.99, 2, Action.UNRESOLVED, 2),
    (Policy.NEVER_CONFIRM, 0.8, 0, Action.ACCEPT, 0),
])
def test_policies_share_the_exact_primary_identifier_without_prefix_repair(
    policy: Policy, probability: float | None, used: int, action: Action, updated_used: int,
) -> None:
    result = decide(
        ASREvidence(
            ASRHypothesis("0062 001234", "fictional-primary"),
            alternatives=(ASRHypothesis("+62 1234", "fictional-secondary"),),
        ),
        SlotDefinition("contact_phone", kind="digit_string"),
        InterpretationContext("contact_phone", prior_utterances=("+62 1234",)),
        RecoveryState(used), policy=policy,
        scorer=DigitStringFixtureScorer("0062001234", probability, "exact-identity-fixture"),
    )

    assert result.candidate == DigitStringCandidate("0062001234")
    assert result.action is action
    assert result.state == RecoveryState(updated_used)
    if policy is not Policy.THRESHOLD:
        assert result.estimate is None
    elif probability is None:
        assert result.estimate is not None and result.estimate.probability is None
        assert Reason.PROBABILITY_UNAVAILABLE in result.reasons
    if action is Action.UNRESOLVED:
        assert Reason.BUDGET_EXHAUSTED in result.reasons


@pytest.mark.parametrize("policy", list(Policy))
@pytest.mark.parametrize("used", [0, 2])
@pytest.mark.parametrize(("speech", "reason"), [
    ("", Reason.MISSING_DIGIT_STRING),
    ("00123", Reason.DIGIT_COUNT_MISMATCH),
    ("0012345", Reason.DIGIT_COUNT_MISMATCH),
    ("001234 or 001235", Reason.AMBIGUOUS_DIGIT_STRING),
    ("0012 missing two digits", Reason.UNSUPPORTED_EXPRESSION),
    ("BK-001234", Reason.UNSUPPORTED_EXPRESSION),
])
def test_unusable_identifiers_obey_shared_clarification_and_budget_rules(
    policy: Policy, used: int, speech: str, reason: Reason,
) -> None:
    result = decide(
        ASREvidence(
            ASRHypothesis(speech, "fictional-primary"),
            alternatives=(ASRHypothesis("001234", "fictional-secondary"),),
        ),
        SlotDefinition("booking_reference", kind="digit_string", digit_count=6),
        InterpretationContext("booking_reference", prior_utterances=("001234",)),
        RecoveryState(used), policy=policy,
        scorer=DigitStringFixtureScorer("001234", 0.99, "cannot-supply-missing-digits"),
    )

    assert result.candidate is None
    assert result.estimate is None
    assert reason in result.reasons
    clarify = used < 2 and policy is not Policy.NEVER_CONFIRM
    assert result.action is (Action.CLARIFY if clarify else Action.UNRESOLVED)
    assert result.state == RecoveryState(1 if clarify else used)


@pytest.mark.parametrize("scorer", [
    DigitStringFixtureScorer("1234", 0.99, "zeros-removed"),
    DigitStringFixtureScorer("+62001234", 0.99, "prefix-changed"),
    FixtureScorer(1234, 0.99, "numeric-identity"),
    DateFixtureScorer("2027-03-15", 0.99, "wrong-kind"),
])
def test_scores_cannot_rebind_the_exact_identifier(
    scorer: DigitStringFixtureScorer | FixtureScorer | DateFixtureScorer,
) -> None:
    with pytest.raises(ValueError, match="primary candidate"):
        decide(
            ASREvidence(ASRHypothesis("001234", "fictional-primary")),
            SlotDefinition("reference", kind="digit_string"), InterpretationContext("reference"),
            RecoveryState(), scorer=scorer,
        )


@pytest.mark.parametrize("count", [0, -1, True, 1.5])
def test_invalid_digit_counts_are_rejected(count: int) -> None:
    with pytest.raises(ValueError, match="digit_count"):
        SlotDefinition("reference", kind="digit_string", digit_count=count)


def test_digit_slot_constraints_do_not_change_amount_or_date_contracts() -> None:
    with pytest.raises(ValueError, match="without currency"):
        SlotDefinition("reference", kind="digit_string", currency="IDR")
    with pytest.raises(ValueError, match="digit_count"):
        SlotDefinition(digit_count=6)


@pytest.mark.parametrize("policy", list(Policy))
def test_explicit_correction_is_reassessed_without_patching_the_previous_value(policy: Policy) -> None:
    result = decide(
        ASREvidence(ASRHypothesis("001233, no, 001234", "fictional-primary")),
        SlotDefinition("reference", kind="digit_string", digit_count=6),
        InterpretationContext("reference"), RecoveryState(), policy=policy,
        scorer=DigitStringFixtureScorer("001234", 0.8, "corrected-identifier-fixture"),
    )

    assert result.candidate == DigitStringCandidate("001234")
    assert result.action is (Action.ACCEPT if policy is Policy.NEVER_CONFIRM else Action.CONFIRM)
