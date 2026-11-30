# SlotGuard

An inspectable Python decision core for whole-rupiah amounts, calendar dates, and digit strings captured from stored
ASR evidence. This implements [issue #2](https://github.com/vincentoei/slotguard/issues/2)
and [issue #3](https://github.com/vincentoei/slotguard/issues/3), plus
[issue #4](https://github.com/vincentoei/slotguard/issues/4),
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
git switch feat/issue-4-digit-strings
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
and checks all thirteen command examples against their documented outcomes. The
smoke check also verifies that every policy keeps the initial captured value,
score fixtures are labelled, and the appended JSONL log exactly matches stdout.
Actions are pinned to immutable commits, and the workflow has read-only source
permissions. No dotenv file or paid inference is required.

CI also builds a wheel, installs it with runtime dependencies in a separate
environment, and runs `scripts/check_installed_consumer.py` with system timezone
lookup disabled. This checks a custom scorer against all three candidate types,
conversion of a UTC call timestamp to Jakarta's local date, all three date
contexts and policies, fictional identifiers in all three scenarios, clarification
cases, and exact core/CLI/log agreement.
Strict mypy includes this consumer's implementation of `ReliabilityScorer`.

To reproduce this installed-package check on Linux:

```bash
uv build --wheel
consumer_dir=$(mktemp -d)
uv venv "$consumer_dir/venv"
uv pip install --python "$consumer_dir/venv/bin/python" dist/*.whl
PYTHONTZPATH="" "$consumer_dir/venv/bin/python" -I scripts/check_installed_consumer.py
```

Expected: 42 installed date/digit-string decisions and the amount consumer contract pass.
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

Fictional digit-string fixtures use the same command. These short sequences are
demonstration identifiers, not claims of valid or reachable phone/account numbers:

```bash
uv run --locked --no-env-file slotguard examples/payment_reference.json
uv run --locked --no-env-file slotguard examples/delivery_phone.json
uv run --locked --no-env-file slotguard examples/appointment_reference.json
uv run --locked --no-env-file slotguard examples/payment_reference_missing.json
uv run --locked --no-env-file slotguard examples/appointment_reference_conflict.json
```

| Fixture | Exact candidate | Threshold | Always-confirm | Never-confirm |
|---|---|---|---|---|
| `payment_reference.json` (`p=0.99`) | `001234` | accept | confirm | accept |
| `delivery_phone.json` (`p=0.8`) | `+62001234` | confirm | confirm | accept |
| `appointment_reference.json` (no score) | `001234` | confirm | confirm | accept |
| `payment_reference_missing.json` (five of six digits) | absent | clarify | clarify | unresolved |
| `appointment_reference_conflict.json` (two alternatives) | absent | clarify | clarify | unresolved |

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
For identifiers, use `SlotDefinition(name="account_reference", kind="digit_string",
digit_count=6)`. The optional `digit_count` specifies the number of stated digits,
excluding a leading `+`. It must be a positive integer and is allowed only for
digit-string slots, which have no currency. Set it only when the conversation's
slot definition establishes a count; it is not a business-preferred identifier.
`DigitStringCandidate(value="001234")` stores the exact sequence as text.
`DigitStringFixtureScorer("001234", 0.99, "hand-set-reference-v1")` binds a fixture
score to that exact identity, including every zero and prefix.

All three fixture scorers implement the shared `ReliabilityScorer` protocol, whose
candidate argument accepts `AmountCandidate | DateCandidate | DigitStringCandidate`.
Custom scorers must accept all three types and narrow with `isinstance` before reading
`rupiah`, `iso_date`, or `value`. This extends the protocol's candidate union;
existing custom scorers need the additional type in their method signature.
The installed consumer script provides a typechecked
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

## Frozen digit-string grammar

`normalize_digit_string(transcript, slot)` requires a `digit_string` slot and
returns `NormalizedDigitString`: a text candidate or an explicit reason with no
candidate. It consumes the entire expression and limits input to 256 characters.
Supported forms are:

- Indonesian `nol`/`kosong`, `satu` through `sembilan`; English `zero`, `one`
  through `nine`. Languages may switch between complete digits or groups.
- Spoken two-digit groups 10–99: Indonesian `sepuluh`, `sebelas`, `dua belas`
  through `sembilan belas`, and `dua puluh` through `sembilan puluh sembilan`;
  English `ten` through `nineteen`, and `twenty` through `ninety nine`.
  Groups use the longest matching phrase: `twenty one` means `21`;
  `twenty, one` means `201`. A comma explicitly ends a group. Each spoken group
  uses one language; code-switching is supported between groups.
- ASCII digit runs, retained verbatim and concatenated: `00 12 34` and
  `00-12-34` both yield `001234`. Spaces and single hyphens separate tokens;
  English `thirty-four` also works. Commas separate groups. Case, whitespace,
  and one terminal period are normalized; ellipses and question marks are unsupported.
- One leading literal `+` or spoken `plus`, preserved as `+`. For example,
  `plus sixty two zero zero twelve thirty four` yields `+62001234`.
  `0062 001234` yields `0062001234`; `+62 0812` yields `+620812`.
  No country-code conversion, trunk-zero removal, padding, or digit repair occurs.
- One explicit full-value self-correction: `A eh B`, `A maksud saya B`,
  `A, no, B`, or `bukan A tapi B`. A must parse as a digit sequence; B supplies
  the complete replacement and must satisfy the slot's digit count. No suffix
  replacement or inheritance from A occurs. Repeated corrections are unsupported.

Both `nol nol satu dua tiga empat` and `zero zero twelve thirty four` yield
`001234`. Zero alone is usable. `digit_count` mismatches return
`digit_count_mismatch`, without truncating, padding, or choosing another group
interpretation to fit. Without a declared count, a shorter supported sequence is
kept as stated; completeness cannot be inferred from phone/reference conventions.

Empty speech returns `missing_digit_string`; alternatives joined by `or`/`atau`
return `ambiguous_digit_string`. Missing-digit wording, unknown surrounding speech,
alphabetic prefixes (`BK-001234`), optional trunk notation (`+62 (0)812`), `oh`,
`double`/`triple`, hundreds/thousands, decimals, slash separators, malformed or
embedded prefixes, and other forms return `unsupported_expression`. No partial
sequence is salvaged. Supported success returns `digit_string_normalized`.
The shared policies clarify unusable forms within budget; never-confirm leaves
them unresolved. An ASR alternative or prior utterance never fills in missing digits.

Fixture schema version 1 accepts `kind: "digit_string"`, no currency, optional
`digit_count`, and score key `candidate_digit_string` containing a JSON **string**.
Numeric identifier fixture values are rejected, rather than converted to strings. Output
candidates use `{"value": "001234"}`. The decision, reasons, state, scoring
provenance, and JSONL logging contract retain their existing meanings.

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

Issue #4 acceptance evidence:

| Criterion | Behavioral evidence |
|---|---|
| Fictional contact-phone, account/reference, and booking/reference through core and command | `tests/test_digit_string_core.py::test_fictional_identifiers_flow_through_the_public_core`, `tests/test_digit_string_cli.py::test_command_replays_fictional_digit_strings_and_exact_jsonl_logs`; installed consumer checks all three scenarios |
| Declared Indonesian/English digit and grouped grammar; preserve `001234` and prefixes | `tests/test_digit_strings.py::test_digit_by_digit_capture_preserves_every_leading_zero`, `test_declared_groups_and_prefixes_preserve_stated_identity`, `test_digit_count_excludes_plus_but_counts_every_stated_zero` |
| No numeric coercion, prefix conversion, omitted-digit guessing, or business repair | `tests/test_digit_string_core.py::test_policies_share_the_exact_primary_identifier_without_prefix_repair`, `test_scores_cannot_rebind_the_exact_identifier`, `tests/test_digit_string_cli.py::test_command_rejects_coercion_and_business_or_reference_inputs`, `tests/test_digit_strings.py::test_unusable_speech_is_never_salvaged_or_padded` |
| Explicit clarification/unsupported reasons for unusable speech or slot mismatch | `tests/test_digit_string_core.py::test_unusable_identifiers_obey_shared_clarification_and_budget_rules`, `tests/test_digit_string_cli.py::test_command_surfaces_unsupported_and_exhausted_captures` |
| Focused normalizer and public-core coverage of groups, zeros/prefixes, missing/conflicting digits, and policies | `tests/test_digit_strings.py`, `tests/test_digit_string_core.py`; all thirteen fixtures run through all policies in `scripts/smoke_examples.py` with exact stdout/log equality |

The example matrices above are end-to-end command smoke checks. They demonstrate
deterministic fixture replay, not ASR accuracy, calibration, Jev integration,
spoken-recovery success, or population-level reliability. Those remain outside
issues #2, #3, and #4 and are unverified by this slice. This grammar's deterministic
examples do not establish accuracy on held-out human transcripts.
