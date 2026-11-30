# SlotGuard

An inspectable Python decision core for whole-rupiah amounts, calendar dates, and digit strings captured from stored
ASR evidence. This implements [issue #2](https://github.com/vincentoei/slotguard/issues/2)
and [issue #3](https://github.com/vincentoei/slotguard/issues/3), plus
[issue #4](https://github.com/vincentoei/slotguard/issues/4) and
[issue #5](https://github.com/vincentoei/slotguard/issues/5), with the local comparison demo from
[issue #6](https://github.com/vincentoei/slotguard/issues/6),
not the complete v1 speech system. Included transcripts and scores are explicitly
hand-written fixtures. There is no live ASR, calibrated correctness model, Jev
integration or bounded optimizer in this slice. Payment-amount recovery replays
stored response fixtures within two exchanges; these are not real spoken recovery.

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
git switch feat/issue-6-demo
uv sync --locked
uv run --locked --no-env-file slotguard examples/payment_uncertain.json
uv run --locked --no-env-file pytest
uv run --locked --no-env-file mypy
uv run --locked --no-env-file python scripts/smoke_examples.py
uv run --locked --no-env-file python scripts/smoke_demo.py
uv run --locked --no-env-file python scripts/demo.py
```

These fixture commands require no `.env` file or API credentials. The
`--no-env-file` flag overrides an inherited `UV_ENV_FILE` setting, which otherwise
makes `uv` fail if the specified environment file does not exist.

## Local comparison demo

Open the generated `dist/demo.html` in a browser. It is a self-contained offline
app; it needs no server, network, browser dependencies, or model credentials.
For a different destination, use `python scripts/demo.py --output /tmp/demo.html`
inside the same `uv run --locked --no-env-file` environment.
The scenario selector exposes all nine combinations below, plus four recovery
and ambiguity examples. With JavaScript disabled, all comparisons remain visible.

| Scenario | Slot / fictional fixture | Initial candidate | SlotGuard threshold | Always-confirm |
|---|---|---|---|---|
| Payment | `payment_clear.json` / promised amount | IDR 50,000 | accept (`p=0.99`) | confirm |
| Payment | `payment_date.json` / promised date | 2026-11-05 | accept (`p=0.99`) | confirm |
| Payment | `payment_reference.json` / account/reference | `001234` | accept (`p=0.99`) | confirm |
| Delivery | `delivery_amount.json` / cash on delivery | IDR 200,000 | confirm (`p=0.8`) | confirm |
| Delivery | `delivery_date.json` / delivery date | 2027-03-15 | confirm (`p=0.8`) | confirm |
| Delivery | `delivery_phone.json` / contact phone | `+62001234` | confirm (`p=0.8`) | confirm |
| Appointment | `appointment_amount.json` / fee/deposit | IDR 50,000 | accept (`p=0.99`) | confirm |
| Appointment | `appointment_date.json` / calendar date | 2027-03-15 | confirm (estimate absent) | confirm |
| Appointment | `appointment_reference.json` / booking/reference | `001234` | confirm (estimate absent) | confirm |

Every comparison shows the initial captured candidate, available estimate and its
provenance, action, structured reasons, reserved recovery count, final candidate,
final action, final outcome, and scorer/fallback status on both sides. Always-confirm
bypasses scoring, so its estimate is unavailable. Inspect the evidence/context and
expand the public command output for the complete JSON records, including the
never-confirm control. Both sides use the same evidence, context, and two-question
budget. Business validation and execution remain the host's responsibility.

The app is a renderer around `python -m slotguard examples/<fixture>.json`.
All candidates, decisions, scores, reasons, state, and recovery evaluations come
from that public command and the existing core. The browser only selects an
already-generated comparison; it contains no extraction, scoring, or policy logic.

The four additional examples expose important limits:

- **Corrected amount:** replay the stored correction from 2,500,000 to 50,000,
  followed by affirmation. Both sides correctly accept after two reserved exchanges.
- **Ambiguous date:** “tanggal lima atau enam November 2026” has no candidate.
  Both sides clarify with `ambiguous_date`; no reply is supplied, so the final
  outcome is **not observed**, not caller-unresolved or accepted.
- **Misunderstood correction:** SlotGuard wrongly accepts 500,000 when the
  evaluation reference is 50,000. Always-confirm needs an absent second branch,
  reported as **unsupported_branch**, not caller nonresponse.
- **Unresolved amount:** stored replies exhaust the shared two-exchange budget.
  Both sides finish explicitly unresolved.

Recovery traces retain each reply, replacement, fresh estimate, action, reason,
response interpretation, and count. Amount recovery examples have a separate,
collapsed **idealized comparison**, using the public oracle baseline that assumes
perfect reply understanding and correction capture. Evaluation references are
used only by that baseline and outcome evaluation, never runtime decisions.

**Evidence limits:** these are typed, hand-written transcripts and hand-set score
fixtures. There are no audio recordings, prerecorded video, actual ASR/Jev/classifier
execution, empirical recovery model, or optimizer in this app. Its static offline
output is a fixture fallback, not a recorded human demonstration. This early demo
does not satisfy later actual-model, recorded-speech, or held-out human-evidence
deliverables. Direct acceptance without an evaluation reference is labelled
“accepted; correctness not evaluated”. An initial confirmation or clarification
without matching response evidence is labelled “not observed”. It never implies
successful recovery. Date and digit-string response recovery are outside the
current core boundary; only initial decisions are demonstrated for those slots.

Issue #6 acceptance evidence:

| Acceptance criterion | Evidence / limit |
|---|---|
| All nine agreed fictional combinations through the approved boundary | Table above; `scripts/smoke_demo.py` checks all nine initial candidates/actions; two new amount examples also match direct `decide` outputs in `tests/test_demo.py` |
| Candidate, estimate, action, structured reason, recovery count, final outcome on both sides | 26 policy panels; `tests/test_demo.py` checks the required fields; smoke checks visible actions, reasons, counts and outcomes against the command |
| Correction and ambiguous clarification; idealized/stored/actual distinctions | Four extra examples; `test_demo_keeps_stored_recovery_idealized_results_and_missing_branches_distinct`; stored recovery and separate oracle results are inspected by the smoke run |
| Honest score and recording labels; no later-deliverable claims | Persistent notice, per-score fixture provenance, explicit service/fallback status, and evidence limits above; no recordings or model execution claimed |
| App smoke and public-boundary examples reuse the core | `python scripts/smoke_demo.py` builds the app, parses all 13 outputs, verifies selector targets and policy panels, and checks exact public-command equality; CI runs it alongside `scripts/smoke_examples.py` |

The smoke run verifies generated HTML and core/command behavior. A separate
Chromium review exercised all 13 selections at 320px, 390px, and 1280px widths,
with no horizontal overflow after allowing inline filenames to wrap. Keyboard
selection, expandable evidence, offline loading, and the JavaScript-disabled
fallback also passed. This browser review is additional evidence, not a CI check.
Other browser engines, assistive-technology behavior, pending final outcomes, and
actual speech/model performance remain unverified.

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
and checks sixteen initial-decision examples plus three recovery examples against their documented outcomes. The
smoke check also verifies that every policy keeps the initial captured value,
score fixtures are labelled, and the appended JSONL log exactly matches stdout.
Actions are pinned to immutable commits, and the workflow has read-only source
permissions. No dotenv file or paid inference is required.
The demo smoke additionally builds and inspects all nine combinations and four
recovery/ambiguity illustrations using the same public command outputs.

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

## Payment-amount recovery fixtures

```bash
uv run --locked --no-env-file slotguard examples/payment_recovery_corrected.json --recovery-mode both --log recovery.jsonl
uv run --locked --no-env-file slotguard examples/payment_recovery_misunderstood.json --policy threshold
uv run --locked --no-env-file slotguard examples/payment_recovery_unresolved.json
```

| Fixture | Threshold final outcome | Always-confirm final outcome | Never-confirm final outcome |
|---|---|---|---|
| `payment_recovery_corrected.json` | correctly accepted 50,000, 2 exchanges | correctly accepted 50,000, 2 exchanges | wrongly accepted initial 2,500,000, 0 exchanges |
| `payment_recovery_misunderstood.json` | wrongly accepted 500,000, 1 exchange | unsupported second branch | correctly accepted initial 50,000, 0 exchanges |
| `payment_recovery_unresolved.json` | unresolved, 2 exchanges | unresolved, 2 exchanges | correctly accepted initial 50,000, 0 exchanges |

These transcripts and scores are hand-written software fixtures. In the misunderstood
case, the reference is 50,000 but the recognized correction says 500,000, with an
illustrative high score. Correct capture is not guaranteed by recognizing a correction.

Schema version 1 optionally adds `responses` to drive a complete conversation.
Each response contains `history`, `evidence` (the same primary/alternatives contract
as the initial evidence), and a fresh `score_fixture` or `null`. For example:

```json
{
  "history": [{"action": "confirm", "candidate_rupiah": 2500000}],
  "evidence": {
    "primary": {"transcript": "no fifty thousand", "source": "hand-written-response-fixture"}
  },
  "score_fixture": null
}
```

`history` lists every question from the beginning of this replay through the question
being answered. Confirmation keys include the exact checked amount; clarification
keys use `{"action": "clarify", "candidate_rupiah": null}`. The first matching reply
determines the subsequent path; second replies require the complete matching path.
Duplicate paths fail. Keys assume fixed question wording per action, within this
fixture's initial evidence/context. They do not establish empirical coverage of
arbitrary prompts, speakers, or recordings. Missing branches remain explicitly
unsupported; they are never filled by a generic yes or treated as caller nonresponse.
An explicit empty transcript is silence and consumes its reserved exchange.

An optional top-level `"evaluation": {"reference_rupiah": 50000}` supplies a label
only to evaluation. Runtime scorers, response handling, and policies never receive
it. Without a reference, the conversation still runs and `evaluation` is `null`.
With one, records include `correctly_accepted`, `wrongly_accepted`, or `unresolved`,
the accepted value, initial silent-error diagnostic, total reserved exchanges,
and illustrative final cost (wrong acceptance + exchanges + unresolved penalties).
Missing branches instead report `unsupported_branch` with no final cost. Their
reserved-question count includes the unanswered question and is not measured speech.
The conversation log retains every candidate, estimate, action, response evidence,
response interpretation, and state. `decision` is the final runtime decision;
an unsupported replay may leave a pending question there, never an accepted value.

`--recovery-mode stored` is the default. `idealized` produces only the explicitly
labelled oracle comparison; `both` emits separate stored and idealized records per
policy. The comparison assumes a perfect reply to the first recovery question and
perfect capture of any correction, using the evaluation reference. It preserves
direct acceptance errors and zero-budget unresolved outcomes. These assumptions
are not evidence of real spoken recovery, ASR performance, or calibration.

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
`policy`, `costs`, and optional `response_kind`. `CorrectnessEstimate.probability` may itself be absent;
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
business fields and reference fields outside the evaluation-only section.

This function chooses one action for the supplied evidence. A confirmation or
clarification reserves one exchange in the returned state; it does not simulate
a caller reply or claim successful recovery. The host must issue the question
once and manage its response. `max_exchanges` is between zero and two inclusive.
Questions are unavailable once the budget is exhausted. A candidate retained in
an unresolved decision is for inspection; only `accept` authorizes downstream
use. The command logs the input state, initial candidate, and complete decision;
library callers own their logging and conversation history.

For payment amounts, pass the outstanding `Decision`, response `ASREvidence`, slot,
and context to `respond(question, response, slot, context, scorer=...)`. A clear
affirmation accepts the exact checked value, including on the last allowed reply.
A correction extracts a replacement and evaluates it using the response's scorer;
an initial value's score is never reused automatically. Scorers receive the original
response evidence, including correction wording and alternatives. Rejection discards
the old value and re-asks if an exchange remains. Silence or unclear replies retry
the outstanding question if possible. Exhaustion ends unresolved, without a third
question. Responses to terminal decisions are rejected. Always-confirm applies the
same rules and needs affirmation of replacement values; never-confirm ends at the
initial usable value or unresolved slot without recovery.

`run_conversation(...)` composes `decide` and `respond` using `StoredResponse` paths
made of `RecoveryQuestion` keys. It returns a `Conversation` with `decisions`, used
response evidence, `supported`, and a `final` decision property. All paths share
the same `RecoveryState`; questions reserve exchanges, replies do not charge them
again. `evaluate_conversation(conversation, reference)` labels observed outcomes;
`idealized_comparison(initial_decision, reference)` is the separate oracle baseline.
These recovery APIs currently support amount slots only.

### Frozen recovery-response grammar

The conservative response grammar normalizes case, whitespace, and final sentence
punctuation. Exact affirmations are `yes`, `yeah`, `yes correct`, `yes that's right`,
`correct`, `that's right`, `ya`, `iya`, `benar`, `betul`, `ya benar`, `iya benar`,
and `ya betul`. Exact rejections are `no`, `no that's wrong`, `that's wrong`,
`incorrect`, `tidak`, `bukan`, and `salah`. Affirmation is meaningful only for a
confirmation with a checked value; a yes to clarification does not supply an amount.

Bare supported amounts are replacement values. Supported correction prefixes are
`no`, `tidak`, `bukan`, `yes`, `ya`, `iya`, `actually`, `sebenarnya`, `maksud saya`,
and `I mean`, followed by spaces or commas and a replacement expression. Explicit
corrections take precedence over affirmative wording. One self-correction is supported:
`A I mean B`, `A maksud saya B`, `A eh B`, `not A but B`, or `bukan A tapi B`;
A must itself be a supported amount and B is normalized independently. Unsupported
replacement expressions require clarification rather than reviving the old value.
Other speech remains unclear. The response grammar has a 256-character limit.

Primary yes/no responses require agreement from every supplied alternative
recognition; contradictory or unclassified alternatives make the reply unclear.
Explicit primary corrections remain corrections even when an alternative says yes.
Alternatives never silently replace the primary amount. This declared grammar and
hand-set scores cannot detect a correction whose ASR evidence falsely says only yes;
tests report that resulting wrong acceptance as a final capture error.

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
The unresolved penalty does not affect the threshold rule. Recovery evaluation
uses it to compute final outcome costs alongside wrong acceptance and every
reserved exchange. These fixture costs do not empirically validate the idealized
threshold assumption.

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

Issue #5 evidence:

| Acceptance criterion | Evidence |
|---|---|
| Complete conversations through public core and command with shared state | `tests/test_recovery_core.py::test_complete_replay_matches_response_to_the_exact_question_history`; `tests/test_recovery_cli.py::test_command_replays_complete_conversations_and_logs_evaluation_only_references` verifies state sequence 1, 2, 2 and identical stdout/logs |
| Affirmation, replacement reassessment, bounded rejection/re-ask | Public-core tests cover exact checked values, seven correction/self-correction forms, fresh replacement scores, and rejection followed by a resolving final re-ask |
| Silence, unclear and contradictory recognitions; preserve corrections | Parameterized response-class tests under threshold and always-confirm; explicit primary correction with generic yes alternative; unusable replacements clear the old candidate |
| Two-exchange limit and valid final replies | Public-core tests cover final affirmation, final scored correction, exhausted uncertain corrections, silence/rejection/unclear final replies, and shared clarification/confirmation budget |
| Final outcomes, evaluation-only labels, initial silent errors and turns | `tests/test_recovery_evaluation.py` checks correct/wrong/unresolved/unsupported outcomes and independent literal costs; CLI tests show changing references changes evaluation without changing runtime conversation |
| Idealized comparison and misunderstood-correction evidence | Separate labelled `--recovery-mode idealized`/`both`; tests show a correction captured as another amount or only yes can yield wrong acceptance; three recovery fixtures produce 9 stored outcomes and 9 idealized comparisons in the smoke script |

The example matrices above are end-to-end command smoke checks. They demonstrate
deterministic fixture replay, not ASR accuracy, calibration, Jev integration,
spoken-recovery success, or population-level reliability. Those remain outside
issues #2 through #5 and are unverified by this slice. This grammar's deterministic
examples do not establish accuracy on held-out human transcripts.
