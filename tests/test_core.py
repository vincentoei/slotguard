import pytest

from slotguard import (
    ASREvidence,
    ASRHypothesis,
    Action,
    AmountCandidate,
    FixtureScorer,
    IllustrativeCosts,
    InterpretationContext,
    Policy,
    Reason,
    RecoveryState,
    SlotDefinition,
    decide,
)


def test_correct_payment_amount_is_accepted_with_inspectable_fixture_score() -> None:
    result = decide(
        ASREvidence(primary=ASRHypothesis("dua juta lima ratus ribu", "stored-primary")),
        SlotDefinition(),
        InterpretationContext(requested_slot="promised_payment_amount"),
        RecoveryState(),
        scorer=FixtureScorer(2_500_000, 0.99, "correct-amount-example"),
        policy=Policy.THRESHOLD,
    )

    assert isinstance(result.candidate, AmountCandidate)
    assert result.candidate.rupiah == 2_500_000
    assert result.estimate is not None
    assert result.estimate.probability == 0.99
    assert result.estimate.is_fixture
    assert result.estimate.source == "correct-amount-example"
    assert result.action is Action.ACCEPT
    assert Reason.BELOW_OR_EQUAL_THRESHOLD in result.reasons
    assert result.state.exchanges_used == 0


@pytest.mark.parametrize(("probability", "costs", "action"), [
    (0.89, IllustrativeCosts(), Action.CONFIRM),
    (0.90, IllustrativeCosts(), Action.ACCEPT),
    (0.70, IllustrativeCosts(miss=10, recovery_turn=3), Action.ACCEPT),
    (0.75, IllustrativeCosts(miss=3), Action.ACCEPT),
    (0.75, IllustrativeCosts(miss=10), Action.CONFIRM),
    (None, IllustrativeCosts(), Action.CONFIRM),
])
def test_threshold_uses_available_probability_and_configured_illustrative_costs(
    probability: float | None, costs: IllustrativeCosts, action: Action,
) -> None:
    state = RecoveryState()
    result = decide(
        ASREvidence(ASRHypothesis("lima ratus ribu", "stored-primary")),
        SlotDefinition(), InterpretationContext("promised_payment_amount"), state,
        scorer=FixtureScorer(500_000, probability, "threshold-fixture"), costs=costs,
    )

    assert result.action is action
    assert result.state.exchanges_used == (1 if action is Action.CONFIRM else 0)
    assert result.costs == costs
    assert state.exchanges_used == 0
    if probability is None:
        assert result.estimate is not None
        assert result.estimate.probability is None
        assert Reason.PROBABILITY_UNAVAILABLE in result.reasons


@pytest.mark.parametrize(("policy", "transcript", "action"), [
    (Policy.ALWAYS_CONFIRM, "lima ratus ribu", Action.CONFIRM),
    (Policy.NEVER_CONFIRM, "lima ratus ribu", Action.ACCEPT),
    (Policy.THRESHOLD, "", Action.CLARIFY),
    (Policy.ALWAYS_CONFIRM, "", Action.CLARIFY),
    (Policy.NEVER_CONFIRM, "", Action.UNRESOLVED),
    (Policy.THRESHOLD, "fifty thousand or five hundred thousand", Action.CLARIFY),
    (Policy.ALWAYS_CONFIRM, "two point five rupiah", Action.CLARIFY),
    (Policy.NEVER_CONFIRM, "USD 500", Action.UNRESOLVED),
    (Policy.NEVER_CONFIRM, "fifty thousand or five hundred thousand", Action.UNRESOLVED),
])
def test_controls_share_usable_candidate_and_ambiguity_constraints(
    policy: Policy, transcript: str, action: Action,
) -> None:
    result = decide(
        ASREvidence(ASRHypothesis(transcript, "stored-primary")),
        SlotDefinition(), InterpretationContext("promised_payment_amount"), RecoveryState(),
        policy=policy,
    )

    assert result.action is action
    assert result.policy is policy
    assert result.estimate is None
    if action in (Action.CLARIFY, Action.UNRESOLVED):
        assert result.candidate is None
    assert result.state.exchanges_used == (1 if action in (Action.CLARIFY, Action.CONFIRM) else 0)


@pytest.mark.parametrize("policy", [Policy.THRESHOLD, Policy.ALWAYS_CONFIRM])
@pytest.mark.parametrize("transcript", ["lima ratus ribu", ""])
def test_recovery_exhaustion_never_forces_uncertain_acceptance(policy: Policy, transcript: str) -> None:
    result = decide(
        ASREvidence(ASRHypothesis(transcript, "stored-primary")),
        SlotDefinition(), InterpretationContext("promised_payment_amount"),
        RecoveryState(exchanges_used=2), policy=policy,
    )

    assert result.action is Action.UNRESOLVED
    assert result.state.exchanges_used == 2
    assert Reason.BUDGET_EXHAUSTED in result.reasons


@pytest.mark.parametrize("policy", list(Policy))
@pytest.mark.parametrize(("primary", "alternative", "initial_rupiah"), [
    ("dua juta lima ratus ribu", "dua juta lima puluh ribu", 2_500_000),
    ("lima puluh ribu", "lima ratus ribu", 50_000),
    ("satu juta", "sembilan juta", 1_000_000),
])
def test_disagreement_including_leading_magnitude_never_replaces_primary_candidate(
    policy: Policy, primary: str, alternative: str, initial_rupiah: int,
) -> None:
    result = decide(
        ASREvidence(ASRHypothesis(primary, "primary"), (ASRHypothesis(alternative, "alternative"),)),
        SlotDefinition(), InterpretationContext("promised_payment_amount"), RecoveryState(),
        scorer=FixtureScorer(initial_rupiah, 0.99, "shared-primary-fixture"), policy=policy,
    )

    assert isinstance(result.candidate, AmountCandidate)
    assert result.candidate.rupiah == initial_rupiah
    expected_action = Action.CONFIRM if policy is Policy.ALWAYS_CONFIRM else Action.ACCEPT
    assert result.action is expected_action


def test_missing_primary_is_not_filled_from_an_alternative() -> None:
    result = decide(
        ASREvidence(ASRHypothesis("", "primary"), (ASRHypothesis("lima ratus ribu", "alternative"),)),
        SlotDefinition(), InterpretationContext("promised_payment_amount"), RecoveryState(),
        scorer=FixtureScorer(500_000, 0.99, "alternative-score-must-not-be-used"),
    )

    assert result.candidate is None
    assert result.estimate is None
    assert result.action is Action.CLARIFY


def test_faithful_partial_payment_is_independent_of_host_business_validity() -> None:
    outstanding_balance_in_host = 500_000
    result = decide(
        ASREvidence(ASRHypothesis("saya bayar lima puluh ribu", "primary")),
        SlotDefinition(), InterpretationContext("promised_payment_amount"), RecoveryState(),
        scorer=FixtureScorer(50_000, 0.99, "faithful-partial-payment"),
    )

    assert isinstance(result.candidate, AmountCandidate)
    assert result.candidate.rupiah == 50_000 < outstanding_balance_in_host
    assert result.action is Action.ACCEPT


def test_last_question_uses_only_remaining_exchange() -> None:
    result = decide(
        ASREvidence(ASRHypothesis("lima ratus ribu", "primary")),
        SlotDefinition(), InterpretationContext("promised_payment_amount"),
        RecoveryState(exchanges_used=1),
    )

    assert result.action is Action.CONFIRM
    assert result.state == RecoveryState(exchanges_used=2)
    assert result.estimate is None
    assert Reason.PROBABILITY_UNAVAILABLE in result.reasons


def test_exhausted_budget_does_not_block_otherwise_confident_acceptance() -> None:
    result = decide(
        ASREvidence(ASRHypothesis("nol", "primary")),
        SlotDefinition(), InterpretationContext("promised_payment_amount"),
        RecoveryState(exchanges_used=2), scorer=FixtureScorer(0, 1.0, "zero-is-usable"),
    )

    assert isinstance(result.candidate, AmountCandidate)
    assert result.candidate.rupiah == 0
    assert result.action is Action.ACCEPT
    assert result.state.exchanges_used == 2


@pytest.mark.parametrize("probability", [-0.01, 1.01, float("nan"), float("inf"), True])
def test_invalid_fixture_probability_is_rejected(probability: float) -> None:
    with pytest.raises(ValueError, match="probability"):
        FixtureScorer(500_000, probability, "invalid-score")


def test_score_for_another_candidate_cannot_be_reused() -> None:
    with pytest.raises(ValueError, match="primary candidate"):
        decide(
            ASREvidence(ASRHypothesis("lima puluh ribu", "primary")),
            SlotDefinition(), InterpretationContext("promised_payment_amount"), RecoveryState(),
            scorer=FixtureScorer(500_000, 0.99, "wrong-candidate"),
        )


def test_context_for_another_slot_is_rejected() -> None:
    with pytest.raises(ValueError, match="requested slot"):
        decide(
            ASREvidence(ASRHypothesis("lima puluh ribu", "primary")),
            SlotDefinition(), InterpretationContext("payment_date"), RecoveryState(),
        )


@pytest.mark.parametrize(("used", "maximum"), [(-1, 2), (3, 2), (0, 3), (True, 2)])
def test_invalid_recovery_budgets_are_rejected(used: int, maximum: int) -> None:
    with pytest.raises(ValueError, match="Recovery state"):
        RecoveryState(used, maximum)


@pytest.mark.parametrize("costs", [
    {"miss": 0}, {"miss": -1}, {"recovery_turn": -1}, {"unresolved": -1},
    {"miss": float("inf")}, {"miss": float("nan")},
])
def test_invalid_cost_profiles_are_rejected(costs: dict[str, float]) -> None:
    with pytest.raises(ValueError):
        IllustrativeCosts(**costs)


@pytest.mark.parametrize(("policy", "action"), [
    (Policy.ALWAYS_CONFIRM, Action.CONFIRM),
    (Policy.NEVER_CONFIRM, Action.ACCEPT),
])
def test_fixed_controls_work_independently_of_an_unusable_scorer(policy: Policy, action: Action) -> None:
    result = decide(
        ASREvidence(ASRHypothesis("lima puluh ribu", "primary")),
        SlotDefinition(), InterpretationContext("promised_payment_amount"), RecoveryState(),
        scorer=FixtureScorer(500_000, 0.99, "score-for-another-candidate"), policy=policy,
    )

    assert result.action is action
    assert result.estimate is None
