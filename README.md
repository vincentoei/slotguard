# SlotGuard

An inspectable Python decision core for payment amounts captured from stored
ASR evidence. This is the runnable slice for [issue #2](https://github.com/vincentoei/slotguard/issues/2),
not the complete v1 speech system. Included transcripts and scores are explicitly
hand-written fixtures. There is no live ASR, calibrated correctness model, Jev
integration, recovery-response interpretation, or bounded optimizer in this slice.

## Fresh checkout

Requires Python 3.12+ and `uv` (verified with Python 3.12.3 and uv 0.11.14).
There are no third-party runtime dependencies. `uv.lock` pins every development
dependency, and `pyproject.toml` pins the build backend.

```bash
git clone https://github.com/vincentoei/slotguard.git
cd slotguard
# Check out the issue branch until it is merged:
git switch feat/issue-2-payment-amount-core
uv sync --locked
uv run --locked --no-env-file slotguard examples/payment_uncertain.json
uv run --locked --no-env-file pytest
uv run --locked --no-env-file mypy
```

These fixture commands require no `.env` file or API credentials. The
`--no-env-file` flag overrides an inherited `UV_ENV_FILE` setting, which otherwise
makes `uv` fail if the specified environment file does not exist.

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

## Public Python interface

```python
from slotguard import (
    ASREvidence, ASRHypothesis, FixtureScorer, InterpretationContext,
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
assert decision.candidate is not None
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
Dates and digit strings are outside this ticket.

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

The approved seams are the public Python core and focused amount normalizer.
`tests/test_core.py` checks acceptance, uncertainty, absent/invalid scores,
cost boundaries, all controls, missing/ambiguous/unsupported values, leading
numeric differences, shared primary candidates, business-validity separation,
state updates, and exhausted budgets. `tests/test_amounts.py` checks the approved
Indonesian/English examples, near misses, half-million expressions, exact
integers, and unsupported forms. Strict mypy checks both implementation and tests.

The example matrix above is an end-to-end command smoke check. It demonstrates
deterministic fixture replay, not ASR accuracy, calibration, Jev integration,
spoken-recovery success, or population-level reliability. Those remain outside
issue #2 and are unverified by this slice.
