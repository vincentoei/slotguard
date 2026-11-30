"""Build the app and verify its visible comparisons against the public command."""

from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any


class DemoPage(HTMLParser):
    """Read the app's inspectable output, policy tables, and selector targets."""

    def __init__(self) -> None:
        super().__init__()
        self.records: dict[str, list[dict[str, Any]]] = {}
        self.options: set[str] = set()
        self.sections: set[str] = set()
        self.policy_rows: list[dict[str, str]] = []
        self._fixture: str | None = None
        self._raw = ""
        self._cell: str | None = None
        self._text = ""
        self._label = ""
        self._summary = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        fields = dict(attrs)
        if tag == "option":
            self.options.add(str(fields["value"]))
        if tag == "section":
            self.sections.add(str(fields["id"]))
        if tag == "article" and fields.get("class") == "policy":
            self.policy_rows.append({})
        if tag == "table":
            self._summary = fields.get("class") == "decision-summary"
        if tag in ("th", "td") and self._summary:
            self._cell, self._text = tag, ""
        if tag == "pre" and "data-core-output" in fields:
            self._fixture, self._raw = fields["data-core-output"], ""

    def handle_data(self, data: str) -> None:
        if self._fixture:
            self._raw += data
        if self._cell:
            self._text += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "pre" and self._fixture:
            self.records[self._fixture] = json.loads(self._raw)
            self._fixture = None
        if tag == "th" and self._summary:
            self._label, self._cell = self._text, None
        if tag == "td" and self._summary:
            self.policy_rows[-1][self._label] = self._text
            self._cell = None
        if tag == "table":
            self._summary = False


def check_page(page: str) -> None:
    parsed = DemoPage()
    parsed.feed(page)
    expected = {
        "payment_clear": ({"rupiah": 50_000}, "accept", "confirm"),
        "payment_date": ({"iso_date": "2026-11-05"}, "accept", "confirm"),
        "payment_reference": ({"value": "001234"}, "accept", "confirm"),
        "delivery_amount": ({"rupiah": 200_000}, "confirm", "confirm"),
        "delivery_date": ({"iso_date": "2027-03-15"}, "confirm", "confirm"),
        "delivery_phone": ({"value": "+62001234"}, "confirm", "confirm"),
        "appointment_amount": ({"rupiah": 50_000}, "accept", "confirm"),
        "appointment_date": ({"iso_date": "2027-03-15"}, "confirm", "confirm"),
        "appointment_reference": ({"value": "001234"}, "confirm", "confirm"),
    }
    combinations = {f"{scenario}-{slot}" for scenario in ("payment", "delivery", "appointment")
                    for slot in ("amount", "date", "digit_string")}
    assert combinations <= parsed.sections
    assert parsed.options == parsed.sections
    assert len(parsed.options) == 13
    assert len(parsed.policy_rows) == 26
    for rows in parsed.policy_rows:
        assert {"Captured candidate", "Correctness estimate", "Action", "Structured reasons",
                "Recovery count", "Final outcome", "Scorer / fallback status"} <= rows.keys()
    root = Path(__file__).resolve().parents[1]
    panel_pairs = iter(zip(parsed.policy_rows[::2], parsed.policy_rows[1::2], strict=True))
    for fixture, records in parsed.records.items():
        command = [sys.executable, "-m", "slotguard", str(root / "examples" / f"{fixture}.json")]
        recovery = fixture.startswith("payment_recovery_")
        if recovery:
            command += ["--recovery-mode", "both"]
        direct = subprocess.run(command, capture_output=True, text=True, check=True)
        assert records == [json.loads(line) for line in direct.stdout.splitlines()], fixture
        pair = next(panel_pairs)
        for policy, rows in zip(("always-confirm", "threshold"), pair, strict=True):
            record = next(r for r in records if r.get("decision", {}).get("policy") == policy)
            conversation = record.get("conversation")
            initial = conversation["decisions"][0] if conversation else record["decision"]
            final = record["decision"]
            assert rows["Action"] == initial["action"], fixture
            assert rows["Structured reasons"] == ", ".join(initial["reasons"]), fixture
            assert rows["Recovery count"] == f"{final['state']['exchanges_used']} / 2 reserved questions", fixture
            if record.get("evaluation"):
                assert rows["Final outcome"] == record["evaluation"]["final_outcome"], fixture
            elif final["action"] in ("confirm", "clarify"):
                assert rows["Final outcome"].startswith("not observed"), fixture
            else:
                assert rows["Final outcome"] == "accepted; correctness not evaluated", fixture
            if policy == "always-confirm":
                assert rows["Correctness estimate"].startswith("unavailable"), fixture
        if fixture in expected:
            candidate, threshold, always = expected[fixture]
            assert [r["decision"]["action"] for r in records] == [threshold, always, "accept"]
            assert all(r["initial_candidate"] == candidate for r in records), fixture
        if recovery:
            assert {r["mode"] for r in records} == {
                "stored_response_fixture_replay", "idealized_recovery_comparison",
            }
        print(f"{fixture}: displayed output matches public command")
    ambiguous = parsed.records["payment_date_ambiguous"]
    assert [r["decision"]["action"] for r in ambiguous] == ["clarify", "clarify", "unresolved"]
    assert all(r["initial_candidate"] is None for r in ambiguous)
    print("Verified all 9 combinations, 4 recovery/ambiguity examples, 26 policy panels and exact public-command output.")


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="slotguard-demo-smoke-") as directory:
        output = Path(directory) / "demo.html"
        subprocess.run([sys.executable, str(root / "scripts/demo.py"), "--output", str(output)], check=True)
        check_page(output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
