"""Replay stored evidence with explicitly hand-set correctness scores."""

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path

from . import (
    ASREvidence, ASRHypothesis, DateFixtureScorer, DigitStringFixtureScorer, FixtureScorer, IllustrativeCosts,
    InterpretationContext, Policy, RecoveryState, SlotDefinition, decide,
)


@dataclass(frozen=True)
class _Example:
    evidence: ASREvidence
    slot: SlotDefinition
    context: InterpretationContext
    state: RecoveryState
    score_fixture: FixtureScorer | DateFixtureScorer | DigitStringFixtureScorer | None


def _object(
    value: object, required: tuple[str, ...], optional: tuple[str, ...] = (),
) -> dict[str, object]:
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise ValueError("Expected a JSON object with string keys")
    result: dict[str, object] = dict(value)
    missing = set(required) - result.keys()
    unknown = result.keys() - set(required + optional)
    if missing or unknown:
        raise ValueError(f"Invalid fixture fields: missing={sorted(missing)}, unknown={sorted(unknown)}")
    return result


def _string(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Expected a string")
    return value


def _integer(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("Expected an integer")
    return value


def _number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        raise ValueError("Expected a numeric probability")
    return float(value)


def _list(value: object) -> list[object]:
    if not isinstance(value, list):
        raise ValueError("Expected a JSON array")
    return list(value)


def _hypothesis(value: object) -> ASRHypothesis:
    fields = _object(value, ("transcript", "source"))
    return ASRHypothesis(_string(fields["transcript"]), _string(fields["source"]))


def _load_example(path: Path) -> _Example:
    payload: object = json.loads(path.read_text(encoding="utf-8"))
    fields = _object(payload, ("schema_version", "evidence", "slot", "context", "state", "score_fixture"))
    if _integer(fields["schema_version"]) != 1:
        raise ValueError("Only fixture schema_version 1 is supported")
    evidence = _object(fields["evidence"], ("primary",), ("alternatives",))
    slot = _object(fields["slot"], ("name", "kind"), ("currency", "digit_count"))
    digit_count = _integer(slot["digit_count"]) if slot.get("digit_count") is not None else None
    if slot["kind"] == "amount" and slot.get("currency") == "IDR":
        definition = SlotDefinition(name=_string(slot["name"]), digit_count=digit_count)
    elif slot["kind"] == "date" and slot.get("currency") is None:
        definition = SlotDefinition(name=_string(slot["name"]), kind="date", digit_count=digit_count)
    elif slot["kind"] == "digit_string" and slot.get("currency") is None:
        definition = SlotDefinition(name=_string(slot["name"]), kind="digit_string", digit_count=digit_count)
    else:
        raise ValueError("Supported slots are IDR amounts, calendar dates or digit strings without currency")
    context = _object(fields["context"], ("requested_slot",), (
        "prior_utterances", "call_date", "timezone", "established_month", "established_year",
    ))
    state = _object(fields["state"], ("exchanges_used", "max_exchanges"))
    scorer: FixtureScorer | DateFixtureScorer | DigitStringFixtureScorer | None = None
    if fields["score_fixture"] is not None:
        value_key = {
            "amount": "candidate_rupiah", "date": "candidate_date", "digit_string": "candidate_digit_string",
        }[definition.kind]
        score = _object(fields["score_fixture"], ("kind", value_key, "probability", "fixture_id"))
        if score["kind"] != "hand_set_fixture":
            raise ValueError("Score kind must explicitly be hand_set_fixture")
        probability = _number(score["probability"]) if score["probability"] is not None else None
        fixture_id = _string(score["fixture_id"])
        if definition.kind == "digit_string":
            scorer = DigitStringFixtureScorer(_string(score[value_key]), probability, fixture_id)
        elif definition.kind == "date":
            scorer = DateFixtureScorer(_string(score[value_key]), probability, fixture_id)
        else:
            scorer = FixtureScorer(_integer(score[value_key]), probability, fixture_id)
    return _Example(
        ASREvidence(
            _hypothesis(evidence["primary"]),
            tuple(_hypothesis(item) for item in _list(evidence.get("alternatives", []))),
        ),
        definition,
        InterpretationContext(
            _string(context["requested_slot"]),
            tuple(_string(item) for item in _list(context.get("prior_utterances", []))),
            call_date=_string(context["call_date"]) if context.get("call_date") is not None else None,
            timezone=_string(context["timezone"]) if context.get("timezone") is not None else None,
            established_month=_integer(context["established_month"]) if context.get("established_month") is not None else None,
            established_year=_integer(context["established_year"]) if context.get("established_year") is not None else None,
        ),
        RecoveryState(_integer(state["exchanges_used"]), _integer(state["max_exchanges"])),
        scorer,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path, help="versioned stored-evidence JSON fixture")
    parser.add_argument("--policy", choices=["all", *Policy], default="all")
    parser.add_argument("--miss-cost", type=float, default=10.0, help="illustrative wrong-acceptance penalty")
    parser.add_argument("--turn-cost", type=float, default=1.0, help="illustrative cost of one question")
    parser.add_argument("--unresolved-cost", type=float, default=5.0, help="illustrative unresolved penalty; logged only")
    parser.add_argument("--log", type=Path, help="also append identical JSONL records to this file")
    args = parser.parse_args()
    try:
        example = _load_example(args.fixture)
        costs = IllustrativeCosts(args.miss_cost, args.turn_cost, args.unresolved_cost)
        policies: list[Policy] = list(Policy) if args.policy == "all" else [Policy(args.policy)]
        records = []
        for policy in policies:
            result = decide(
                example.evidence, example.slot, example.context, example.state,
                scorer=example.score_fixture, policy=policy, costs=costs,
            )
            record = {
                "schema_version": 1,
                "mode": "stored_evidence_fixture_replay",
                "notice": "Hand-set score fixtures; no real ASR, calibration or Jev integration.",
                "input": asdict(example),
                "initial_candidate": asdict(result.candidate) if result.candidate is not None else None,
                "decision": asdict(result),
            }
            records.append(json.dumps(record, ensure_ascii=False, allow_nan=False))
        output = "\n".join(records) + "\n"
        if args.log is not None:
            with args.log.open("a", encoding="utf-8") as log:
                log.write(output)
        print(output, end="")
    except (OSError, ValueError) as error:
        parser.error(str(error))
