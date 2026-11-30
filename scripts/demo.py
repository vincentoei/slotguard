"""Build an offline comparison app from the public SlotGuard command's outputs."""

import argparse
from html import escape
import json
from pathlib import Path
import subprocess
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
# Each entry names a versioned input to the public command; no UI policy logic.
CASES = (
    ("payment-amount", "Payment · Promised amount", "payment_clear"),
    ("payment-date", "Payment · Promised date", "payment_date"),
    ("payment-digit_string", "Payment · Account/reference", "payment_reference"),
    ("delivery-amount", "Delivery · Cash-on-delivery amount", "delivery_amount"),
    ("delivery-date", "Delivery · Delivery date", "delivery_date"),
    ("delivery-digit_string", "Delivery · Contact phone", "delivery_phone"),
    ("appointment-amount", "Appointment · Fee/deposit", "appointment_amount"),
    ("appointment-date", "Appointment · Calendar date", "appointment_date"),
    ("appointment-digit_string", "Appointment · Booking/reference", "appointment_reference"),
)
ILLUSTRATIONS = (
    ("corrected-amount", "Recovery · Corrected payment amount", "payment_recovery_corrected", True),
    ("ambiguous-date", "Clarification · Ambiguous payment date", "payment_date_ambiguous", False),
    ("misunderstood-amount", "Recovery · Misunderstood correction / unsupported branch", "payment_recovery_misunderstood", True),
    ("unresolved-amount", "Recovery · Unresolved payment amount", "payment_recovery_unresolved", True),
)


def command_records(fixture: str, *, recovery: bool = False) -> list[dict[str, Any]]:
    """Consume the runnable public boundary, including its provenance and outcomes."""
    command = [sys.executable, "-m", "slotguard", str(ROOT / "examples" / f"{fixture}.json")]
    if recovery:
        command += ["--recovery-mode", "both"]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return [json.loads(line) for line in result.stdout.splitlines()]


def value_text(candidate: dict[str, Any] | None) -> str:
    if candidate is None:
        return "absent"
    if "rupiah" in candidate:
        return f"IDR {candidate['rupiah']:,}"
    return str(next(iter(candidate.values())))


def estimate_text(estimate: dict[str, Any] | None) -> str:
    if estimate is None:
        return "unavailable (control bypasses scoring or no estimate supplied)"
    probability = estimate["probability"]
    label = "unavailable" if probability is None else f"p={probability:g}"
    return f"{label}; source={estimate['source']}; is_fixture={str(estimate['is_fixture']).lower()}"


def table(rows: list[tuple[str, str]], *, summary: bool = False) -> str:
    opening = '<table class="decision-summary">' if summary else '<table>'
    return opening + '<tbody>' + ''.join(
        f"<tr><th>{escape(label)}</th><td>{escape(value)}</td></tr>" for label, value in rows
    ) + '</tbody></table>'


def policy_panel(record: dict[str, Any]) -> str:
    decision = record["decision"]
    conversation = record.get("conversation")
    initial = conversation["decisions"][0] if conversation else decision
    evaluation = record.get("evaluation")
    outcome = (
        evaluation["final_outcome"] if evaluation else {
            "accept": "accepted; correctness not evaluated",
            "unresolved": "unresolved",
        }.get(decision["action"], "not observed; awaiting a reply, no stored branch supplied")
    )
    heading = "Always-confirm" if decision["policy"] == "always-confirm" else "SlotGuard · threshold"
    rows = [
        ("Captured candidate", value_text(initial["candidate"])),
        ("Correctness estimate", estimate_text(initial["estimate"])),
        ("Action", initial["action"]),
        ("Structured reasons", ", ".join(initial["reasons"])),
        ("Recovery count", f"{decision['state']['exchanges_used']} / {decision['state']['max_exchanges']} reserved questions"),
        ("Final outcome", outcome),
        ("Final candidate", value_text(decision["candidate"])),
        ("Final action", decision["action"]),
        ("Scorer / fallback status", "hand-set fixture or unavailable; no model service or fallback executed"),
    ]
    trace = ""
    if conversation:
        for index, step in enumerate(conversation["decisions"]):
            reply = "Initial evidence" if index == 0 else conversation["responses"][index - 1]["primary"]["transcript"]
            trace += f'<li><p>{escape(reply)}</p>' + table([
                ("Candidate", value_text(step["candidate"])),
                ("Estimate", estimate_text(step["estimate"])),
                ("Action", step["action"]),
                ("Reasons", ", ".join(step["reasons"])),
                ("Response interpretation", step["response_kind"] or "not a response"),
                ("Reserved exchanges", str(step["state"]["exchanges_used"])),
            ]) + '</li>'
        trace = f'<details open><summary>Stored response trace</summary><ol>{trace}</ol></details>'
    return f'<article class="policy"><h3>{heading}</h3>{table(rows, summary=True)}{trace}</article>'


def comparison(case_id: str, title: str, fixture: str, *, recovery: bool = False) -> str:
    records = command_records(fixture, recovery=recovery)
    stored = [r for r in records if r.get("mode") != "idealized_recovery_comparison"
              and r["decision"]["policy"] in ("always-confirm", "threshold")]
    stored.sort(key=lambda r: r["decision"]["policy"] != "always-confirm")
    source = stored[0]["input"]
    panels = ''.join(policy_panel(record) for record in stored)
    raw = escape(json.dumps(records, ensure_ascii=False, indent=2))
    idealized = [r for r in records if r.get("mode") == "idealized_recovery_comparison"
                 and r["policy"] in ("always-confirm", "threshold")]
    oracle = ""
    if idealized:
        oracle = '<details><summary>Separate idealized comparison (oracle assumption)</summary><p>Perfect reply understanding and correction capture using an evaluation-only reference; not a stored response or model execution.</p>'
        for record in idealized:
            evaluation = record["evaluation"]
            oracle += f'<p>{escape(record["policy"])}: {escape(evaluation["final_outcome"])}; {evaluation["recovery_exchanges"]} reserved exchange(s).</p>'
        oracle += '</details>'
    kind = "illustration" if recovery or case_id == "ambiguous-date" else "comparison"
    context = escape(json.dumps(source["context"], ensure_ascii=False))
    return f'''<section class="{kind}" id="{case_id}" aria-label="{escape(title)}">
<h2>{escape(title)}</h2>
<p class="transcript">“{escape(source['evidence']['primary']['transcript'])}”</p>
<p>Fictional slot: <code>{escape(source['slot']['name'])}</code> · Fixture: <code>{fixture}.json</code></p>
<details><summary>Evidence and interpretation context</summary><pre>{escape(json.dumps(source['evidence'], ensure_ascii=False, indent=2))}</pre><pre>{context}</pre></details>
<div class="split">{panels}</div>{oracle}
<details><summary>Inspect public command output (all policies)</summary><pre data-core-output="{fixture}">{raw}</pre></details>
</section>'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/demo.html")
    args = parser.parse_args()
    try:
        options = '<optgroup label="Nine scenario/slot combinations">' + ''.join(
            f'<option value="{case_id}">{escape(title)}</option>' for case_id, title, _ in CASES
        ) + '</optgroup><optgroup label="Recovery and ambiguity examples">' + ''.join(
            f'<option value="{case_id}">{escape(title)}</option>' for case_id, title, _, _ in ILLUSTRATIONS
        ) + '</optgroup>'
        panels = ''.join(comparison(*case) for case in CASES)
        panels += ''.join(comparison(case_id, title, fixture, recovery=recovery)
                          for case_id, title, fixture, recovery in ILLUSTRATIONS)
        template = (ROOT / "scripts/demo.html").read_text(encoding="utf-8")
        page = template.replace("<!-- OPTIONS -->", options).replace("<!-- PANELS -->", panels)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(page, encoding="utf-8")
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        parser.error(str(error))
    print(f"Built 9 scenario/slot comparisons and 4 recovery/ambiguity examples: {args.output.resolve()}")


if __name__ == "__main__":
    main()
