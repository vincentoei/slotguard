# SlotGuard

An inspectable Python decision core for whole-rupiah amounts and calendar dates captured from stored
ASR evidence. This implements [issue #2](https://github.com/vincentoei/slotguard/issues/2)
and [issue #3](https://github.com/vincentoei/slotguard/issues/3),
not the complete v1 speech system. Included transcripts and scores are explicitly
hand-written fixtures. There is no live ASR, calibrated correctness model, Jev
integration, recovery-response interpretation, or bounded optimizer in this slice.

## Fresh checkout

Use uv **0.11.14**, enforced by `tool.uv.required-version` in `pyproject.toml`.
The default development and CI interpreter is **Python 3.12.13**, pinned in
`.python-version`; uv can download it automatically. The package accepts Python
3.12+, but CI currently checks the pinned interpreter on Ubuntu 24.04.
The runtime dependency `tzdata==2026.6` supplies a versioned IANA timezone
inventory and timezone data for hosts without a system database. `uv.lock` pins
runtime and development dependencies, and `pyproject.toml` pins the build backend.

```bash
git clone https://github.com/vincentoei/slotguard.git
cd slotguard
# Check out the issue branch until it is merged:
git switch feat/issue-3-date-normalization
uv sync --locked
uv run --locked --no-env-file slotguard examples/payment_uncertain.json
uv run --locked --no-env-file pytest
uv run --locked --no-env-file mypy
uv run --locked --no-env-file python scripts/smoke_examples.py
```

These fixture commands require no `.env` file or API credentials. The
`--no-env-file` flag overrides an inherited `UV_ENV_FILE` setting, which otherwise
makes `uv` fail if the specified environment file does not exist.

## Configuration and reproducibility

`.venv/` is uv's managed Python environment. A `.env` file is a separate, optional
file of runtime settings or secrets; uv does not require one for dependency
management. Keep the fixture commands independent of it. If your shell globally
sets `UV_ENV_FILE=.env`, remove that global setting or use the documented
`--no-env-file` flag. Creating an empty `.env` only hides that inherited setting.

When an integration needs configuration, add a committed `.env.example` with
documented names and harmless placeholders, and keep real local values in the
ignored `.env` file. Load it explicitly with `uv run --env-file .env ...` for that
integration. CI should receive required secrets through GitHub Actions secrets
and explicit step environment variables. The current fixture checks need none.
Keep nonsecret experimental settings and model/configuration identities in
versioned configuration files so results do not depend on a developer's `.env`.

Commit `pyproject.toml`, `uv.lock`, and `.python-version` together when dependency
or interpreter requirements change. Use `uv sync --locked` in fresh checkouts and
CI so stale dependency metadata fails rather than silently updating the lock.
Review Python, uv, dependency, and action updates through PRs with passing CI;
pins must receive deliberate maintenance, including security updates.

## Continuous integration

[CI](.github/workflows/ci.yml) runs on pull requests, pushes to `main`, and manual
dispatch. It installs the pinned uv and Python versions, installs locked
development requirements, runs the full behavioral suite and strict typechecking,
and checks all eight command examples against their documented outcomes. The
smoke check also verifies that every policy keeps the initial captured value,
score fixtures are labelled, and the appended JSONL log exactly matches stdout.
Actions are pinned to immutable commits, and the workflow has read-only source
permissions. No dotenv file or paid inference is required.

CI also builds a wheel, installs it with runtime dependencies in a separate
environment, and runs `scripts/check_installed_consumer.py` with system timezone
lookup disabled. This checks a custom scorer against both candidate types,
conversion of a UTC call timestamp to Jakarta's local date, all three date
contexts and policies, clarification cases, and exact core/CLI/log agreement.
Strict mypy includes this consumer's implementation of `ReliabilityScorer`.

To reproduce this installed-package check on Linux:

```bash
uv build --wheel
consumer_dir=$(mktemp -d)
uv venv "$consumer_dir/venv"
uv pip install --python "$consumer_dir/venv/bin/python" dist/*.whl
PYTHONTZPATH="" "$consumer_dir/venv/bin/python" -I scripts/check_installed_consumer.py
```

Expected: 27 installed date decisions and the amount consumer contract pass.
`PYTHONTZPATH=""` exercises packaged timezone data; the library does not change
the host application's timezone search path.

The Python/uv pins and lockfile control the application environment; hosted runner
images and external package availability can still change. A green run covers
the declared fixture behavior on the CI platform, not live speech reliability.

## Command examples

The command prints one JSONL record per policy. To select a policy, change costs,
or append identical records to a file:

```bash
uv run --locked --no-env-file slotguard examples/payment_uncertain.json --policy threshold --miss-cost 3 --log decisions.jsonl
uv run --locked --no-env-file python -m slotguard examples/payment_fractional.json
```

Each policy starts from the same input state. The examples produce:

| Fixture | Primary candidate (IDR) | Threshold | Always-confirm | Never-confirm |
|---|---:|---|---|---|
| `payment_uncertain.json` (`p=0.8`) | 2,500,000 | confirm | confirm | accept |
| `payment_clear.json` (`p=0.99`) | 50,000 | accept | confirm | accept |
| `payment_fractional.json` (no score) | absent | clarify | clarify | unresolved |
| `payment_exhausted.json` (missing amount, budget exhausted) | absent | unresolved | unresolved | unresolved |

Date fixtures use the same command and JSONL decision contract:

```bash
uv run --locked --no-env-file slotguard examples/payment_date.json
uv run --locked --no-env-file slotguard examples/delivery_date.json
uv run --locked --no-env-file slotguard examples/appointment_date.json
uv run --locked --no-env-file slotguard examples/payment_date_conflict.json
```

| Fixture | Calendar candidate | Threshold | Always-confirm | Never-confirm |
|---|---|---|---|---|
| `payment_date.json` (`p=0.99`) | 2026-11-05 | accept | confirm | accept |
| `delivery_date.json` (`p=0.8`) | 2027-03-15 | confirm | confirm | accept |
| `appointment_date.json` (no score) | 2027-03-15 | confirm | confirm | accept |
| `payment_date_conflict.json` (November 14 call) | absent | clarify | clarify | unresolved |

## Public Python interface

```python
from slotguard import (
    ASREvidence, ASRHypothesis, AmountCandidate, FixtureScorer, InterpretationContext,
    Policy, RecoveryState, SlotDefinition, decide,
)

decision = decide(
    ASREvidence(
        primary=ASRHypothesis("dua juta lima ratus ribu", "stored-primary"),
        alternatives=(ASRHypothesis("dua juta lima puluh ribu", "stored-alternative"),),
    ),
    SlotDefinition(name="promised_payment_amount"),
    InterpretationContext(requested_slot="promised_payment_amount"),
    RecoveryState(exchanges_used=0, max_exchanges=2),
    scorer=FixtureScorer(2_500_000, 0.8, "hand-set-example-v1"),
    policy=Policy.THRESHOLD,
)
assert isinstance(decision.candidate, AmountCandidate)
assert decision.candidate.rupiah == 2_500_000
assert decision.action == "confirm"
```

Inputs and outputs are immutable dataclasses. `Decision` contains `candidate`,
`estimate` (possibly absent), `action`, structured `reasons`, updated `state`,
`policy`, and `costs`. `CorrectnessEstimate.probability` may itself be absent;
absence never becomes zero or a made-up probability. `ReliabilityScorer` is the
public protocol for supplying an estimate separately from action selection.
`FixtureScorer` binds a hand-set score to one normalized value and rejects a
mismatch. It labels its source and `is_fixture=True`.

For dates, use `SlotDefinition(name="appointment_date", kind="date")` and
`DateFixtureScorer("2027-03-15", 0.99, "hand-set-date-v1")` when supplying a
fixture score. A date candidate is `DateCandidate(iso_date="2027-03-15")`.
Date slots have no currency. Existing amount slots still default to IDR.
Both fixture scorers implement the shared `ReliabilityScorer` protocol, whose
candidate argument now accepts `AmountCandidate | DateCandidate`.
Custom scorers must accept both types and narrow with `isinstance` before reading
`rupiah` or `iso_date`. The installed consumer script provides a typechecked
example; its hand-set score remains a fixture rather than calibrated evidence.

The primary transcript alone supplies the candidate. Alternative transcripts
remain available to a scorer as evidence; they do not replace the primary value
or impose a numeric-distance rule. Interpretation context identifies the requested
slot and may contain prior utterances needed to interpret it. It must exclude
business-preferred answers and evaluator reference values. Business validation
and execution belong to the host: a faithfully captured 50,000 IDR promise may
be accepted even if a host requires 500,000 IDR. The core has no balance or
preferred-answer input. The command rejects unknown fixture fields, including
business and reference fields.

This function chooses one action for the supplied evidence. A confirmation or
clarification reserves one exchange in the returned state; it does not simulate
a caller reply or claim successful recovery. The host must issue the question
once and manage its response. `max_exchanges` is between zero and two inclusive.
Questions are unavailable once the budget is exhausted. A candidate retained in
an unresolved decision is for inspection; only `accept` authorizes downstream
use. The command logs the input state, initial candidate, and complete decision;
library callers own their logging and conversation history.

## Frozen amount grammar for this slice

`normalize_amount(transcript)` returns an integer-rupiah candidate or an explicit
reason with no candidate. It consumes the whole expression. It supports:

- Indonesian units, `sepuluh`, `sebelas`, `belas`, `puluh`, `ratus`, `seratus`,
  `ribu`, `seribu`, and `juta`, including every approved amount case in PRD Appendix B.
- English units through nineteen, tens, hundreds (optionally `and` before the
  remainder), `thousand`, and `million`. Hyphenated tens are supported.
- Descending million/thousand groups with coefficients below 1,000. Groups can
  switch language, e.g. `dua juta five hundred thousand`. An English `and` may
  precede the final remainder. Repeated or ascending magnitudes are unsupported.
- `setengah juta`, `dua setengah juta`, `half a million`, and
  `two and a half million`; the same coefficient grammar works with thousands.
  Spoken decimals use `point` (English digits) or `koma` (Indonesian digits),
  e.g. `two point five million`. Numeric decimal coefficients such as `2,5 juta`
  and `2.5 million` also work when the result is whole rupiah.
- Bare ASCII integers, or comma/dot thousands groups of exactly three digits,
  e.g. `2,500,000` or `2.500.000`. A single separator followed by exactly three
  digits means thousands grouping in this grammar. Other numeric decimals must
  yield a whole-rupiah result. No rounding is performed.
- Optional `Rp`/`Rp.`/`IDR` prefix and `rupiah`/`IDR` suffix, case-insensitively.
  Bare amounts use the explicit IDR slot definition. Supported payment prefixes
  are `saya bayar`, `saya akan bayar`, `saya bisa bayar`, `bayar`, `I will pay`,
  `I can pay`, and `I'll pay`. Whitespace, case, and terminal sentence punctuation
  are normalized.

Zero is usable. Fractional rupiah (`two point five rupiah`), foreign currencies,
alternatives joined by `or`/`atau`, negative amounts, malformed groupings,
self-corrections, unsupported surrounding speech, and inputs longer than 256
characters have no candidate. This is a declared grammar, not arbitrary language
understanding. Unknown surrounding words are never dropped to salvage a number.
Digit strings remain outside this slice.

## Frozen date grammar

`normalize_date(transcript, context)` returns `NormalizedDate` with a canonical
`YYYY-MM-DD` candidate or a reason with no candidate. It consumes the whole
expression, with a 256-character limit, case/whitespace normalization, optional
`tanggal`/`the`, terminal sentence punctuation, and hyphenated English ordinals.
Supported forms are:

- ISO `YYYY-MM-DD`; day + Indonesian/English full month name + four-digit year;
  and English month + numeric day + year, optionally with a comma after the day.
- Numeric days 1–31, correctly suffixed numeric ordinals (`15th`), Indonesian
  spoken days (`lima belas`, `dua puluh satu`), English units (`five`), and
  English ordinals (`fifteenth`, `twenty-first`). Years are numeric; month
  abbreviations, ambiguous slash dates, and arbitrary surrounding speech are unsupported.
- Incomplete day/month expressions use only `established_month` and
  `established_year` from `InterpretationContext`. `the fifteenth` resolves to
  `2027-03-15` only with month 3 and year 2027. `lima belas Maret` needs an
  established year. Neither call date nor unparsed `prior_utterances` supplies
  missing month/year defaults; the host must set the structured fields.
- `today`/`hari ini`, `tomorrow`/`besok`, `yesterday`/`kemarin`, optionally
  preceded by a day (`tanggal lima besok`). These require both `call_date` and
  `timezone`. `call_date` is the call's **local calendar date** in canonical
  `YYYY-MM-DD` form; `timezone` is an IANA name such as `Asia/Jakarta`. The host
  converts timestamps to that local date before calling the core. The normalizer
  never reads the machine clock or assumes a timezone.
- One explicit self-correction: `A eh B`, `A maksud saya B`, `A, no, B`, or
  `bukan A tapi B`. A must be a supported date expression; B is interpreted
  independently using supplied context. No month/year is inherited from A.
  Repeated corrections and alternatives joined by `or`/`atau` require clarification.

Timezone names are validated against the pinned `tzdata` package's IANA inventory,
independently of host files. Packaged names and aliases such as `UTC`, `Etc/UTC`,
and `US/Eastern` are supported; `localtime`, `posix/…`, and `right/…` are rejected
with `invalid_date_context`. Adding a newly introduced IANA name requires a
deliberate `tzdata` pin/lockfile update. Calendar arithmetic continues to use the
explicit local `call_date`; this core does not convert timestamps.

For `tanggal lima besok`, call date `2026-11-04` in `Asia/Jakarta` yields
`2026-11-05`; call date `2026-11-14` conflicts and yields no candidate.
Established month/year constrains explicit and relative dates too: conflicting
fields produce `conflicting_date_context`. Missing fields produce
`missing_date_context`; malformed supplied context produces `invalid_date_context`.
Impossible dates produce `invalid_calendar_date`, missing speech `missing_date`,
alternatives `ambiguous_date`, and other unsupported forms `unsupported_expression`.
Successful dates use `date_normalized`; existing policy/score/state reason codes
remain shared. The default policy clarifies unusable dates, subject to its recovery
budget; never-confirm returns unresolved for them.

Time-of-day scheduling remains outside the date slot: `15 March 2027 at 10 am`
requires clarification rather than dropping the time. Past dates remain usable
stated values even if the host's booking rules reject them. Established context
must represent conversation meaning rather than a business-preferred date.

Schema version 1 additionally accepts date slots with `kind: "date"` and no
currency, date scores with `candidate_date` in place of `candidate_rupiah`, and
optional context fields `call_date`, `timezone`, `established_month`, and
`established_year`. Output candidates use `{"iso_date": "2027-03-15"}`; the other
decision and logging fields retain their existing meanings.

## Policy semantics

Threshold confirms when `(1 - p) * miss > recovery_turn`; equality accepts.
Without an available probability it conservatively confirms a usable candidate.
Missing, ambiguous, or unsupported values require clarification. Questions become
`unresolved` when no exchange remains; exhaustion never forces acceptance.

Always-confirm confirms usable candidates and clarifies unusable ones within the
same budget. Never-confirm accepts usable unambiguous candidates without recovery
and otherwise returns unresolved. Both controls bypass the scorer and return no
correctness estimate.

`IllustrativeCosts` defaults to `miss=10`, `recovery_turn=1`, `unresolved=5`.
Costs are configurable relative assumptions, not measured financial losses.
The unresolved penalty is carried in decisions/logs for inspection; it does not
affect the threshold rule. This ticket does not compute complete recovery outcome
costs or empirically validate the idealized threshold assumption.

## Verification

The approved seams are the public Python core, focused normalizers, and runnable CLI.
`tests/test_core.py` checks acceptance, uncertainty, absent/invalid scores,
cost boundaries, all controls, missing/ambiguous/unsupported values, leading
numeric differences, shared primary candidates, business-validity separation,
state updates, and exhausted budgets. `tests/test_amounts.py` checks the approved
Indonesian/English examples, near misses, half-million expressions, exact
integers, and unsupported forms. Strict mypy checks both implementation and tests.
Timezone regressions cover packaged names/aliases, rejection of host-specific
keys, and resolution in a subprocess with system timezone lookup disabled. The
installed wheel consumer additionally checks the scorer/core/CLI integration
outside the source checkout with that lookup disabled.

Issue #3 acceptance evidence:

| Criterion | Behavioral evidence |
|---|---|
| Dates in payment, delivery, and appointment core/command workflows | `tests/test_date_core.py::test_date_slots_use_the_shared_public_decision_contract`, `tests/test_date_cli.py::test_command_replays_dates_with_the_shared_output_contract`; all eight fixtures also run in `scripts/smoke_examples.py` |
| Explicit context; no current-date defaults | `tests/test_dates.py::test_partial_dates_use_established_context_without_guessing`, `test_relative_dates_need_both_call_date_and_timezone`, `test_call_date_and_prior_utterances_do_not_supply_an_unstated_month_or_year` |
| Fifth/tomorrow and fifteenth examples | `tests/test_dates.py::test_fifth_tomorrow_requires_consistent_explicit_call_context`, `test_partial_dates_use_established_context_without_guessing` |
| Missing/contradictory context clarifies; time excluded | `tests/test_date_core.py::test_unusable_dates_share_clarification_and_unresolved_rules`, `tests/test_date_cli.py::test_command_clarifies_incomplete_or_invalid_calendar_context` |
| Grammar, self-corrections, and business-validity separation | `tests/test_dates.py`, `tests/test_date_core.py::test_clear_self_correction_keeps_the_final_stated_value_across_policies`, `test_past_stated_date_is_independent_of_business_booking_rules`; existing amount checks remain in place |

The example matrix above is an end-to-end command smoke check. It demonstrates
deterministic fixture replay, not ASR accuracy, calibration, Jev integration,
spoken-recovery success, or population-level reliability. Those remain outside
issues #2 and #3 and are unverified by this slice. This grammar's deterministic
examples do not establish accuracy on held-out human transcripts.
