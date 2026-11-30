import json
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize(("fixture", "value", "actions", "reason"), [
    ("payment_reference", "001234", ["accept", "confirm", "accept"], "digit_string_normalized"),
    ("delivery_phone", "+62001234", ["confirm", "confirm", "accept"], "digit_string_normalized"),
    ("appointment_reference", "001234", ["confirm", "confirm", "accept"], "digit_string_normalized"),
    ("payment_reference_missing", None, ["clarify", "clarify", "unresolved"], "digit_count_mismatch"),
    ("appointment_reference_conflict", None, ["clarify", "clarify", "unresolved"], "ambiguous_digit_string"),
])
def test_command_replays_fictional_digit_strings_and_exact_jsonl_logs(
    fixture: str, value: str | None, actions: list[str], reason: str, tmp_path: Path,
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
    candidate = {"value": value} if value is not None else None
    for record in records:
        assert record["initial_candidate"] == record["decision"]["candidate"] == candidate
        assert reason in record["decision"]["reasons"]
        assert record["schema_version"] == 1
        assert record["input"]["slot"]["currency"] is None
        action = record["decision"]["action"]
        assert record["decision"]["state"]["exchanges_used"] == (1 if action in ("confirm", "clarify") else 0)
        estimate = record["decision"]["estimate"]
        if estimate is not None:
            assert estimate["is_fixture"] is True


@pytest.mark.parametrize(("field", "value", "error"), [
    ("score_fixture.candidate_digit_string", 1234, "Expected a string"),
    ("score_fixture.candidate_digit_string", "1234", "primary candidate"),
    ("slot.digit_count", True, "Expected an integer"),
    ("slot.digit_count", 0, "positive integer"),
    ("slot.currency", "IDR", "without currency"),
    ("slot.preferred_value", "1234", "unknown"),
    ("context.reference_value", "1234", "unknown"),
])
def test_command_rejects_coercion_and_business_or_reference_inputs(
    field: str, value: str | int | bool, error: str, tmp_path: Path,
) -> None:
    root = Path(__file__).resolve().parents[1]
    payload = json.loads((root / "examples" / "payment_reference.json").read_text())
    section, key = field.split(".")
    payload[section][key] = value
    fixture = tmp_path / "invalid.json"
    fixture.write_text(json.dumps(payload))
    log = tmp_path / "invalid.jsonl"
    result = subprocess.run(
        [sys.executable, "-m", "slotguard", str(fixture), "--log", str(log)],
        capture_output=True, text=True,
    )

    assert result.returncode == 2
    assert error in result.stderr
    assert result.stdout == ""
    assert not log.exists()


@pytest.mark.parametrize(("speech", "used", "reason", "actions"), [
    ("0012 missing two digits", 0, "unsupported_expression", ["clarify", "clarify", "unresolved"]),
    ("00123", 2, "digit_count_mismatch", ["unresolved", "unresolved", "unresolved"]),
])
def test_command_surfaces_unsupported_and_exhausted_captures(
    speech: str, used: int, reason: str, actions: list[str], tmp_path: Path,
) -> None:
    root = Path(__file__).resolve().parents[1]
    payload = json.loads((root / "examples" / "payment_reference.json").read_text())
    payload["evidence"]["primary"]["transcript"] = speech
    payload["state"]["exchanges_used"] = used
    fixture = tmp_path / "unusable.json"
    fixture.write_text(json.dumps(payload))
    result = subprocess.run(
        [sys.executable, "-m", "slotguard", str(fixture)],
        capture_output=True, text=True, check=True,
    )

    records = [json.loads(line) for line in result.stdout.splitlines()]
    assert [record["decision"]["action"] for record in records] == actions
    for record in records:
        assert record["decision"]["candidate"] is None
        assert record["decision"]["estimate"] is None
        assert reason in record["decision"]["reasons"]
