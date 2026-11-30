import json
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest


def fixture_payload() -> dict[str, Any]:
    root = Path(__file__).resolve().parents[1]
    payload: dict[str, Any] = json.loads((root / "examples/payment_uncertain.json").read_text())
    payload["responses"] = [
        {
            "history": [{"action": "confirm", "candidate_rupiah": 2_500_000}],
            "evidence": {"primary": {"transcript": "no fifty thousand", "source": "hand-written-response"}},
            "score_fixture": None,
        },
        {
            "history": [
                {"action": "confirm", "candidate_rupiah": 2_500_000},
                {"action": "confirm", "candidate_rupiah": 50_000},
            ],
            "evidence": {"primary": {"transcript": "yes", "source": "hand-written-response"}},
            "score_fixture": None,
        },
    ]
    payload["evaluation"] = {"reference_rupiah": 50_000}
    return payload


def test_command_replays_complete_conversations_and_logs_evaluation_only_references(tmp_path: Path) -> None:
    fixture = tmp_path / "conversation.json"
    fixture.write_text(json.dumps(fixture_payload()))
    log = tmp_path / "outcomes.jsonl"
    result = subprocess.run(
        [sys.executable, "-m", "slotguard", str(fixture), "--log", str(log)],
        capture_output=True, text=True, check=True,
    )
    records = [json.loads(line) for line in result.stdout.splitlines()]
    assert log.read_text() == result.stdout
    assert [record["evaluation"]["final_outcome"] for record in records] == [
        "correctly_accepted", "correctly_accepted", "wrongly_accepted",
    ]
    assert [record["evaluation"]["recovery_exchanges"] for record in records] == [2, 2, 0]
    assert [record["evaluation"]["initial_silent_error"] for record in records] == [False, False, True]
    for record in records:
        assert record["initial_candidate"] == {"rupiah": 2_500_000}
        assert record["mode"] == "stored_response_fixture_replay"
        assert "not real spoken recovery" in record["notice"]
        assert "reference" not in json.dumps(record["input"])
    assert [item["state"]["exchanges_used"] for item in records[0]["conversation"]["decisions"]] == [1, 2, 2]


def test_command_labels_idealized_comparison_and_reports_missing_stored_branches(tmp_path: Path) -> None:
    payload = fixture_payload()
    payload["responses"] = []
    fixture = tmp_path / "comparison.json"
    fixture.write_text(json.dumps(payload))
    result = subprocess.run(
        [sys.executable, "-m", "slotguard", str(fixture), "--policy", "threshold", "--recovery-mode", "both"],
        capture_output=True, text=True, check=True,
    )
    stored, idealized = [json.loads(line) for line in result.stdout.splitlines()]
    assert stored["evaluation"]["final_outcome"] == "unsupported_branch"
    assert stored["evaluation"]["final_cost"] is None
    assert idealized["mode"] == "idealized_recovery_comparison"
    assert "perfect" in idealized["notice"] and "not real spoken recovery" in idealized["notice"]
    assert idealized["evaluation"]["final_outcome"] == "correctly_accepted"
    assert idealized["evaluation"]["accepted_value"] == {"rupiah": 50_000}


@pytest.mark.parametrize(("mutation", "error"), [
    ("duplicate", "Duplicate stored response history"),
    ("empty_history", "one or two recovery questions"),
    ("bad_question", "checked whole-rupiah amount"),
    ("response_reference", "unknown"),
    ("context_reference", "unknown"),
    ("wrong_score", "primary candidate"),
    ("bad_reference", "Expected an integer"),
])
def test_command_rejects_invalid_response_contracts_without_partial_logs(
    mutation: str, error: str, tmp_path: Path,
) -> None:
    payload = fixture_payload()
    if mutation == "duplicate":
        payload["responses"].append(payload["responses"][0])
    elif mutation == "empty_history":
        payload["responses"][0]["history"] = []
    elif mutation == "bad_question":
        payload["responses"][0]["history"][0]["candidate_rupiah"] = None
    elif mutation == "response_reference":
        payload["responses"][0]["reference_rupiah"] = 50_000
    elif mutation == "context_reference":
        payload["context"]["reference_rupiah"] = 50_000
    elif mutation == "wrong_score":
        payload["responses"][0]["score_fixture"] = payload["score_fixture"]
    else:
        payload["evaluation"]["reference_rupiah"] = True
    fixture = tmp_path / "invalid.json"
    fixture.write_text(json.dumps(payload))
    log = tmp_path / "invalid.jsonl"
    result = subprocess.run(
        [sys.executable, "-m", "slotguard", str(fixture), "--log", str(log)],
        capture_output=True, text=True,
    )
    assert result.returncode == 2 and error in result.stderr
    assert result.stdout == "" and not log.exists()


def test_command_can_replay_without_reference_labels(tmp_path: Path) -> None:
    payload = fixture_payload()
    del payload["evaluation"]
    fixture = tmp_path / "unlabelled.json"
    fixture.write_text(json.dumps(payload))
    result = subprocess.run(
        [sys.executable, "-m", "slotguard", str(fixture), "--policy", "threshold"],
        capture_output=True, text=True, check=True,
    )
    record = json.loads(result.stdout)
    assert record["evaluation"] is None
    assert record["decision"]["action"] == "accept"
    assert record["decision"]["candidate"] == {"rupiah": 50_000}


def test_command_reference_labels_do_not_change_runtime_recovery(tmp_path: Path) -> None:
    payload = fixture_payload()
    fixture = tmp_path / "reference.json"
    decisions = []
    outcomes = []
    for reference in (50_000, 500_000):
        payload["evaluation"]["reference_rupiah"] = reference
        fixture.write_text(json.dumps(payload))
        result = subprocess.run(
            [sys.executable, "-m", "slotguard", str(fixture), "--policy", "threshold"],
            capture_output=True, text=True, check=True,
        )
        record = json.loads(result.stdout)
        decisions.append(record["conversation"])
        outcomes.append(record["evaluation"]["final_outcome"])
    assert decisions[0] == decisions[1]
    assert outcomes == ["correctly_accepted", "wrongly_accepted"]


def test_idealized_only_comparison_does_not_use_stored_response_scores(tmp_path: Path) -> None:
    payload = fixture_payload()
    payload["responses"][0]["score_fixture"] = payload["score_fixture"]
    fixture = tmp_path / "idealized.json"
    fixture.write_text(json.dumps(payload))
    result = subprocess.run(
        [sys.executable, "-m", "slotguard", str(fixture), "--policy", "threshold", "--recovery-mode", "idealized"],
        capture_output=True, text=True, check=True,
    )
    record = json.loads(result.stdout)
    assert record["mode"] == "idealized_recovery_comparison"
    assert record["evaluation"]["accepted_value"] == {"rupiah": 50_000}
