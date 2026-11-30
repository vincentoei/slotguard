import json
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize(("fixture", "candidate", "actions", "reason"), [
    ("payment_date", {"iso_date": "2026-11-05"}, ["accept", "confirm", "accept"], "date_normalized"),
    ("delivery_date", {"iso_date": "2027-03-15"}, ["confirm", "confirm", "accept"], "date_normalized"),
    ("appointment_date", {"iso_date": "2027-03-15"}, ["confirm", "confirm", "accept"], "date_normalized"),
    ("payment_date_conflict", None, ["clarify", "clarify", "unresolved"], "conflicting_date_context"),
])
def test_command_replays_dates_with_the_shared_output_contract(
    fixture: str, candidate: dict[str, str] | None, actions: list[str], reason: str, tmp_path: Path,
) -> None:
    root = Path(__file__).resolve().parents[1]
    log = tmp_path / "decisions.jsonl"
    result = subprocess.run(
        [sys.executable, "-m", "slotguard", str(root / "examples" / f"{fixture}.json"), "--log", str(log)],
        capture_output=True, text=True, check=True,
    )

    records = [json.loads(line) for line in result.stdout.splitlines()]
    assert log.read_text(encoding="utf-8") == result.stdout
    assert [record["decision"]["action"] for record in records] == actions
    assert [record["decision"]["policy"] for record in records] == ["threshold", "always-confirm", "never-confirm"]
    for record in records:
        assert record["initial_candidate"] == record["decision"]["candidate"] == candidate
        assert reason in record["decision"]["reasons"]
        assert record["decision"]["state"]["exchanges_used"] in (0, 1)
        assert record["schema_version"] == 1


@pytest.mark.parametrize(("context", "reason"), [
    ({"requested_slot": "appointment_date"}, "missing_date_context"),
    ({"requested_slot": "appointment_date", "established_month": 3}, "missing_date_context"),
    ({"requested_slot": "appointment_date", "established_month": 13, "established_year": 2027}, "invalid_date_context"),
])
def test_command_clarifies_incomplete_or_invalid_calendar_context(
    context: dict[str, str | int], reason: str, tmp_path: Path,
) -> None:
    root = Path(__file__).resolve().parents[1]
    payload = json.loads((root / "examples" / "appointment_date.json").read_text())
    payload["context"] = context
    fixture = tmp_path / "date.json"
    fixture.write_text(json.dumps(payload))
    result = subprocess.run(
        [sys.executable, "-m", "slotguard", str(fixture), "--policy", "threshold"],
        capture_output=True, text=True, check=True,
    )

    record = json.loads(result.stdout)
    assert record["initial_candidate"] is None
    assert record["decision"]["candidate"] is None
    assert record["decision"]["action"] == "clarify"
    assert reason in record["decision"]["reasons"]
    assert record["decision"]["state"] == {"exchanges_used": 1, "max_exchanges": 2}
