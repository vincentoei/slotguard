"""Check the installed command against the documented example outcomes."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any


def main() -> None:
    examples: dict[str, tuple[dict[str, int | str] | None, list[str]]] = {
        "payment_uncertain": ({"rupiah": 2_500_000}, ["confirm", "confirm", "accept"]),
        "payment_clear": ({"rupiah": 50_000}, ["accept", "confirm", "accept"]),
        "payment_fractional": (None, ["clarify", "clarify", "unresolved"]),
        "payment_exhausted": (None, ["unresolved", "unresolved", "unresolved"]),
        "payment_date": ({"iso_date": "2026-11-05"}, ["accept", "confirm", "accept"]),
        "delivery_date": ({"iso_date": "2027-03-15"}, ["confirm", "confirm", "accept"]),
        "appointment_date": ({"iso_date": "2027-03-15"}, ["confirm", "confirm", "accept"]),
        "payment_date_conflict": (None, ["clarify", "clarify", "unresolved"]),
        "payment_reference": ({"value": "001234"}, ["accept", "confirm", "accept"]),
        "delivery_phone": ({"value": "+62001234"}, ["confirm", "confirm", "accept"]),
        "appointment_reference": ({"value": "001234"}, ["confirm", "confirm", "accept"]),
        "payment_reference_missing": (None, ["clarify", "clarify", "unresolved"]),
        "appointment_reference_conflict": (None, ["clarify", "clarify", "unresolved"]),
    }
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="slotguard-smoke-") as directory:
        log = Path(directory) / "decisions.jsonl"
        stdout = ""
        for name, (candidate, actions) in examples.items():
            result = subprocess.run(
                [sys.executable, "-m", "slotguard", str(root / "examples" / f"{name}.json"), "--log", str(log)],
                check=True, capture_output=True, text=True,
            )
            records: list[dict[str, Any]] = [json.loads(line) for line in result.stdout.splitlines()]
            if [record["decision"]["policy"] for record in records] != ["threshold", "always-confirm", "never-confirm"]:
                raise AssertionError(f"{name}: expected one decision per policy")
            if [record["decision"]["action"] for record in records] != actions:
                raise AssertionError(f"{name}: decisions differ from the documented outcomes")
            for record in records:
                if record["initial_candidate"] != candidate or record["decision"]["candidate"] != candidate:
                    raise AssertionError(f"{name}: primary captured value changed")
                estimate = record["decision"]["estimate"]
                if estimate is not None and estimate["is_fixture"] is not True:
                    raise AssertionError(f"{name}: score fixture is not labelled")
            stdout += result.stdout
            print(f"{name}: {', '.join(actions)}")
        if log.read_text(encoding="utf-8") != stdout:
            raise AssertionError("Appended JSONL log differs from command stdout")
        print(f"Verified {len(examples) * 3} decisions and exact stdout/log equality.")


if __name__ == "__main__":
    main()
