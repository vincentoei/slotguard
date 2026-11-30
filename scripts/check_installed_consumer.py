"""Exercise the public scorer/core/CLI from a wheel installed outside the checkout."""

from dataclasses import asdict, dataclass
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Literal
from zoneinfo import ZoneInfo

import slotguard
from slotguard import (
    ASREvidence, ASRHypothesis, Action, AmountCandidate, CorrectnessEstimate,
    DateCandidate, DigitStringCandidate, InterpretationContext, Policy, RecoveryState, ReliabilityScorer,
    SlotDefinition, decide,
)


class HostFixtureScorer:
    """Example consumer extension; its hand-set score is not calibrated ASR evidence."""

    def estimate(
        self, evidence: ASREvidence, slot: SlotDefinition,
        context: InterpretationContext, candidate: AmountCandidate | DateCandidate | DigitStringCandidate,
    ) -> CorrectnessEstimate:
        return CorrectnessEstimate(0.99, "consumer-hand-set-fixture", is_fixture=True)


@dataclass(frozen=True)
class CaptureCase:
    name: str
    transcript: str
    context: InterpretationContext
    expected_value: str | None
    reason: str
    kind: Literal["date", "digit_string"] = "date"
    digit_count: int | None = None


def main() -> None:
    checkout = Path(__file__).resolve().parents[1]
    if Path(slotguard.__file__).resolve().is_relative_to(checkout):
        raise AssertionError("Run this check with the wheel installed in a separate environment")
    # Typechecking this assignment verifies a consumer's implementation of the protocol.
    scorer: ReliabilityScorer = HostFixtureScorer()
    policies: list[Policy] = list(Policy)
    local_day = datetime.fromisoformat("2026-11-03T18:30:00+00:00").astimezone(
        ZoneInfo("Asia/Jakarta"),
    ).date().isoformat()
    assert local_day == "2026-11-04"
    cases = [
        CaptureCase("payment", "tanggal lima besok", InterpretationContext(
            "payment_date", call_date=local_day, timezone="Asia/Jakarta",
        ), "2026-11-05", "date_normalized"),
        CaptureCase("delivery-correction", "tanggal lima eh tanggal enam Maret 2027",
                 InterpretationContext("delivery_date"), "2027-03-06", "date_normalized"),
        CaptureCase("appointment", "the fifteenth", InterpretationContext(
            "appointment_date", established_month=3, established_year=2027,
        ), "2027-03-15", "date_normalized"),
        CaptureCase("missing-year", "lima belas Maret", InterpretationContext("delivery_date"),
                 None, "missing_date_context"),
        CaptureCase("missing-month", "the fifteenth", InterpretationContext(
            "appointment_date", established_year=2027,
        ), None, "missing_date_context"),
        CaptureCase("conflict", "tanggal lima besok", InterpretationContext(
            "payment_date", call_date="2026-11-14", timezone="Asia/Jakarta",
        ), None, "conflicting_date_context"),
        CaptureCase("host-alias", "tomorrow", InterpretationContext(
            "payment_date", call_date=local_day, timezone="localtime",
        ), None, "invalid_date_context"),
        CaptureCase("utc", "tomorrow", InterpretationContext(
            "delivery_date", call_date="2026-11-04", timezone="UTC",
        ), "2026-11-05", "date_normalized"),
        CaptureCase("time-excluded", "15 March 2027 at 10 am", InterpretationContext("appointment_date"),
                 None, "unsupported_expression"),
        CaptureCase("account-reference", "nol nol satu dua tiga empat", InterpretationContext("account_reference"),
                    "001234", "digit_string_normalized", "digit_string", 6),
        CaptureCase("contact-phone", "plus sixty two zero zero twelve thirty four",
                    InterpretationContext("contact_phone"), "+62001234", "digit_string_normalized", "digit_string", 8),
        CaptureCase("booking-reference", "zero zero twelve thirty four", InterpretationContext("booking_reference"),
                    "001234", "digit_string_normalized", "digit_string", 6),
        CaptureCase("missing-digits", "00123", InterpretationContext("account_reference"),
                    None, "digit_count_mismatch", "digit_string", 6),
        CaptureCase("conflicting-digits", "001234 atau 001235", InterpretationContext("booking_reference"),
                    None, "ambiguous_digit_string", "digit_string", 6),
    ]
    with tempfile.TemporaryDirectory(prefix="slotguard-consumer-") as directory:
        root = Path(directory)
        for case in cases:
            evidence = ASREvidence(
                ASRHypothesis(case.transcript, "consumer-typed-fixture"),
                alternatives=(ASRHypothesis("17 March 2027", "consumer-secondary-fixture"),),
            )
            slot = SlotDefinition(case.context.requested_slot, kind=case.kind, digit_count=case.digit_count)
            state = RecoveryState()
            candidate: DateCandidate | DigitStringCandidate | None = None
            if case.expected_value is not None:
                candidate = (
                    DateCandidate(case.expected_value) if case.kind == "date"
                    else DigitStringCandidate(case.expected_value)
                )
            score_key = "candidate_date" if case.kind == "date" else "candidate_digit_string"
            fixture = root / f"{case.name}.json"
            log = root / f"{case.name}.jsonl"
            fixture.write_text(json.dumps({
                "schema_version": 1, "evidence": asdict(evidence), "slot": asdict(slot),
                "context": asdict(case.context), "state": asdict(state),
                "score_fixture": {
                    "kind": "hand_set_fixture", score_key: case.expected_value,
                    "probability": 0.99, "fixture_id": "consumer-hand-set-fixture",
                } if candidate is not None else None,
            }), encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, "-I", "-m", "slotguard", str(fixture), "--log", str(log)],
                cwd=root, check=True, capture_output=True, text=True,
            )
            assert log.read_text(encoding="utf-8") == completed.stdout, case.name
            records = [json.loads(line) for line in completed.stdout.splitlines()]
            expected_actions = (
                (Action.ACCEPT, Action.CONFIRM, Action.ACCEPT) if candidate is not None
                else (Action.CLARIFY, Action.CLARIFY, Action.UNRESOLVED)
            )
            for policy, action, record in zip(policies, expected_actions, records, strict=True):
                result = decide(evidence, slot, case.context, state, policy=policy, scorer=scorer)
                assert result.candidate == candidate and result.action is action, case.name
                assert case.reason in result.reasons, case.name
                expected_state = RecoveryState(1) if action in (Action.CONFIRM, Action.CLARIFY) else state
                assert result.state == expected_state, case.name
                assert record["schema_version"] == 1, case.name
                assert record["decision"] == json.loads(json.dumps(asdict(result))), case.name
                assert record["initial_candidate"] == record["decision"]["candidate"], case.name
            print(f"{case.name}: core/CLI candidates, actions, reasons, state and log match")
    amount = decide(
        ASREvidence(ASRHypothesis("lima puluh ribu", "consumer-typed-fixture")),
        SlotDefinition(), InterpretationContext("promised_payment_amount"), RecoveryState(), scorer=scorer,
    )
    assert amount.candidate == AmountCandidate(50_000) and amount.action is Action.ACCEPT
    print(f"Verified {len(cases) * 3} installed date/digit-string decisions and the amount consumer contract.")


if __name__ == "__main__":
    main()
