"""Acceptance checks at the runnable demo and public decision command boundaries."""

from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def test_demo_builds_all_nine_comparisons_from_public_command(tmp_path: Path) -> None:
    output = tmp_path / "demo.html"
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/demo.py"), "--output", str(output)],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    page = output.read_text(encoding="utf-8")
    for scenario in ("payment", "delivery", "appointment"):
        for slot in ("amount", "date", "digit_string"):
            assert f'id="{scenario}-{slot}"' in page
    assert page.count('class="comparison"') == 9
    assert page.count('class="policy"') == 26
    for field in ("Captured candidate", "Correctness estimate", "Action", "Structured reasons",
                  "Recovery count", "Final outcome"):
        assert page.count(f"<th>{field}</th>") >= 18
    assert "001234" in page
    assert "+62001234" in page
    assert "Hand-written transcripts" in page
    assert "No recordings" in page
    assert "not observed" in page


def test_demo_keeps_stored_recovery_idealized_results_and_missing_branches_distinct(tmp_path: Path) -> None:
    output = tmp_path / "demo.html"
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/demo.py"), "--output", str(output)], check=True,
    )
    page = output.read_text(encoding="utf-8")
    assert 'id="corrected-amount"' in page
    assert 'id="ambiguous-date"' in page
    assert 'id="misunderstood-amount"' in page
    assert 'id="unresolved-amount"' in page
    assert "Tidak, lima puluh ribu." in page
    assert "response_replacement_reassessed" in page
    assert "ambiguous_date" in page
    assert "wrongly_accepted" in page
    assert "unsupported_branch" in page
    assert "Separate idealized comparison (oracle assumption)" in page
    assert "not a stored response or model execution" in page
    assert "No recordings" in page


def test_new_scenario_examples_match_public_core_decisions() -> None:
    """The two newly filled amount combinations use the existing core contract."""
    from dataclasses import asdict
    import json

    from slotguard import (
        ASREvidence, ASRHypothesis, AmountCandidate, FixtureScorer,
        InterpretationContext, Policy, RecoveryState, SlotDefinition, decide,
    )

    for fixture, name, transcript, value, probability, fixture_id, action in (
        ("delivery_amount", "cash_on_delivery_amount", "dua ratus ribu", 200_000, 0.8,
         "illustrative-delivery-amount-v1", "confirm"),
        ("appointment_amount", "appointment_deposit", "fifty thousand rupiah", 50_000, 0.99,
         "illustrative-appointment-deposit-v1", "accept"),
    ):
        output = subprocess.run(
            [sys.executable, "-m", "slotguard", str(ROOT / "examples" / f"{fixture}.json")],
            check=True, capture_output=True, text=True,
        )
        command_records = [json.loads(line) for line in output.stdout.splitlines()]
        policies: list[Policy] = list(Policy)
        for policy, record in zip(policies, command_records, strict=True):
            decision = decide(
                ASREvidence(ASRHypothesis(transcript, "typed-transcript-fixture-not-actual-ASR")),
                SlotDefinition(name), InterpretationContext(name), RecoveryState(),
                scorer=FixtureScorer(value, probability, fixture_id), policy=policy,
            )
            assert decision.candidate == AmountCandidate(value)
            assert record["decision"] == json.loads(json.dumps(asdict(decision)))
            if policy is Policy.THRESHOLD:
                assert decision.action == action
