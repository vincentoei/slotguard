"""Exercise the public scorer/core/CLI from a wheel installed outside the checkout."""

from dataclasses import asdict, dataclass
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

import slotguard
from slotguard import (
    ASREvidence, ASRHypothesis, Action, AmountCandidate, CorrectnessEstimate,
    DateCandidate, InterpretationContext, Policy, RecoveryState, ReliabilityScorer,
    SlotDefinition, decide,
)


class HostFixtureScorer:
    """Example consumer extension; its hand-set score is not calibrated ASR evidence."""

    def estimate(
        self, evidence: ASREvidence, slot: SlotDefinition,
        context: InterpretationContext, candidate: AmountCandidate | DateCandidate,
    ) -> CorrectnessEstimate:
        return CorrectnessEstimate(0.99, "consumer-hand-set-fixture", is_fixture=True)


@dataclass(frozen=True)
class DateCase:
    name: str
    transcript: str
    context: InterpretationContext
    expected_date: str | None
    reason: str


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
        DateCase("payment", "tanggal lima besok", InterpretationContext(
            "payment_date", call_date=local_day, timezone="Asia/Jakarta",
        ), "2026-11-05", "date_normalized"),
        DateCase("delivery-correction", "tanggal lima eh tanggal enam Maret 2027",
                 InterpretationContext("delivery_date"), "2027-03-06", "date_normalized"),
        DateCase("appointment", "the fifteenth", InterpretationContext(
            "appointment_date", established_month=3, established_year=2027,
        ), "2027-03-15", "date_normalized"),
        DateCase("missing-year", "lima belas Maret", InterpretationContext("delivery_date"),
                 None, "missing_date_context"),
        DateCase("missing-month", "the fifteenth", InterpretationContext(
            "appointment_date", established_year=2027,
        ), None, "missing_date_context"),
        DateCase("conflict", "tanggal lima besok", InterpretationContext(
            "payment_date", call_date="2026-11-14", timezone="Asia/Jakarta",
        ), None, "conflicting_date_context"),
        DateCase("host-alias", "tomorrow", InterpretationContext(
            "payment_date", call_date=local_day, timezone="localtime",
        ), None, "invalid_date_context"),
        DateCase("utc", "tomorrow", InterpretationContext(
            "delivery_date", call_date="2026-11-04", timezone="UTC",
        ), "2026-11-05", "date_normalized"),
        DateCase("time-excluded", "15 March 2027 at 10 am", InterpretationContext("appointment_date"),
                 None, "unsupported_expression"),
    ]
    with tempfile.TemporaryDirectory(prefix="slotguard-consumer-") as directory:
        root = Path(directory)
        for case in cases:
            evidence = ASREvidence(
                ASRHypothesis(case.transcript, "consumer-typed-fixture"),
                alternatives=(ASRHypothesis("17 March 2027", "consumer-secondary-fixture"),),
            )
            slot = SlotDefinition(case.context.requested_slot, kind="date")
            state = RecoveryState()
            candidate = DateCandidate(case.expected_date) if case.expected_date is not None else None
            fixture = root / f"{case.name}.json"
            log = root / f"{case.name}.jsonl"
            fixture.write_text(json.dumps({
                "schema_version": 1, "evidence": asdict(evidence), "slot": asdict(slot),
                "context": asdict(case.context), "state": asdict(state),
                "score_fixture": {
                    "kind": "hand_set_fixture", "candidate_date": case.expected_date,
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
    print(f"Verified {len(cases) * 3} installed date decisions and the amount consumer contract.")


if __name__ == "__main__":
    main()
