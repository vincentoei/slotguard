# PRD: SlotGuard — Confirm-Only-When-Needed Layer for Indonesian–English Voice Bots

| Field | Value |
|---|---|
| Document type | Product Requirements Document |
| Project type | Voice-bot reliability demonstrator and internship portfolio project |
| Author | (your name) |
| Status | Design agreed — v1 scope approved |
| Design agreement date | 2026-11-30 |
| Target role it supports | Product Architecture Intern (ASR), AI Rudder |
| Build window | Scope-led, with no fixed deadline; one week or longer is acceptable |

> **Agreed scope:** all three scenarios and slot types, every P0 and P1 requirement, actual Jev implementation and evaluation, and a bounded two-exchange optimizer with an explicit recovery outcome model and held-out comparison against the threshold policy. P2 and explicitly labelled stretch work remain optional. Team/resources and Jev account access still need to be established.

---

## 1. Summary

Voice bots that collect critical information (payment amounts, dates, ID or phone numbers) have to deal with imperfect speech recognition. Two common strategies both fail:

- **Trust everything:** a single misheard digit becomes a wrong payment amount or appointment date.
- **Confirm everything:** every answer is followed by "Did you say...?", which lengthens calls and frustrates customers.

**SlotGuard** is a reliability layer that sits between ASR and the bot's dialogue logic. For each critical slot, it estimates whether the captured value faithfully represents what the caller stated, then applies a cost-based policy to **accept**, **confirm**, or **re-ask**. Correctness concerns faithful capture, not whether the value satisfies business rules. Jev, by TypeSafe AI, is a required judge implementation and is compared against simpler baselines; a negative result is valid and must be documented.

V1 includes both the threshold-policy benchmark and a bounded optimizer that plans across at most two recovery exchanges. The optimizer compares acceptance, confirmation, re-asking, and ending unresolved using an explicit model of recovery outcomes. Its claimed optimality is limited to its declared model, costs, admissible actions, and planning horizon; improvement over the threshold policy must be measured on held-out data.

The first complete demo covers payment reminders, delivery confirmations, and appointment bookings, across amounts, dates, and digit strings. Coverage is a delivery commitment; improved reliability is a hypothesis to evaluate separately for each scenario and slot type.

**Core research question:**
> At comparable recovery-turn budgets, which combination of reliability judge and recovery policy reduces final wrong acceptances and outcome cost while preserving completion?

---

## 2. Goals and Non-Goals

### 2.1 Goals

1. Build a working pipeline: audio → Whisper → slot extraction and normalization → reliability judge → accept/confirm/re-ask decision.
2. Produce a rigorous, reproducible comparison of eight main configurations: always/never controls and each of three probabilistic scorers paired with threshold and bounded-planning policies.
3. Evaluate how WER relates to **entity accuracy** and **severity-weighted outcome cost** under the declared illustrative cost profiles, without presupposing the result.
4. Deliver a demo covering all three scenarios and slot types, with a clear buyer, a visible before/after, and a 90-second highlight walkthrough.
5. Produce portfolio artifacts (repo, README, plots, write-up) that map directly to the internship's responsibilities.

### 2.2 Non-Goals

- Building a full production voice bot, telephony integration, or dialogue manager.
- Training or fine-tuning an ASR model from scratch (light fine-tuning is an optional stretch).
- Real-time end-to-end latency claims (unless measured; see Section 9).
- Using real customer call recordings, payment histories, or personal slot values. Human recording participants provide consent; all scenario amounts, dates, and identifiers are fictional.
- Claiming Jev is superior. The goal is an honest measurement, and a tie or loss is a valid result.

---

## 3. Background and Problem

### 3.1 Why this matters commercially

Voice AI is used in collections, banking reminders, delivery confirmation, and appointment booking. In these settings errors are not equal:

| Error | Consequence |
|---|---|
| Mishearing "lima ratus ribu" (500,000) as "lima puluh ribu" (50,000) | Wrong promised payment amount |
| Mishearing "tujuh" (7) as "tujuh belas" (17) | Wrong date or digit |
| Dropping a filler word | No business impact |

WER counts word-edit errors without weighting their business consequences. A small word-level error can therefore conceal a serious slot-value error. The product value lies in catching those errors with fewer interruptions.

### 3.2 Why Indonesian–English call audio

- Real calls in the region mix Indonesian and English ("fifty thousand ya, besok").
- Phone audio is narrowband, compressed, and noisy, unlike the clean read speech that dominates public ASR benchmarks.
- Indonesian number words have near-miss pairs (puluh/ratus, tujuh/tujuh belas) that make errors both likely and costly.

### 3.3 Why a decision model

Jev provides typed outputs and answer probabilities that SlotGuard can evaluate as correctness evidence ([official primitives](https://docs.typesafe.ai/primitives/choice)). It is a required implementation, with performance, calibration, latency, and cost measured on this task. Whether it outperforms simpler methods on speech-derived evidence is an open question; current account access, model versions, limits, and pricing must be checked during setup.

---

## 4. Users and Stakeholders

| Persona | Need | How SlotGuard helps |
|---|---|---|
| **Voice AI product owner** (collections, banking, delivery) | Fewer wrong captured values without longer calls | Targeted confirmation with a tunable cost ratio |
| **ASR / ML engineer** | Know where ASR fails and which errors matter | Entity-aware evaluation and error analysis |
| **Operations / QA lead** | Predictable cost and call length | Reports on confirmation rate, turns, and cost per call |
| **Hackathon judges / hiring managers** (secondary) | Evidence of rigor and business sense | Baseline comparison, calibration, honest limits |

---

## 5. Hypotheses

- **H1:** Low overall WER can coexist with incorrect slot values, and a significant share of slot errors occur at near-miss patterns (e.g., puluh/ratus). Evaluate their contribution under the declared cost profiles rather than claiming measured commercial losses.
- **H2:** A reliability judge can reach a silent error rate under 1% while confirming substantially fewer than 100% of slots.
- **H3:** Combining multiple signals (model disagreement, confidence, audio quality, interpretation context) beats Whisper confidence alone.
- **H4:** Jev's probabilities are usable for the decision rule only if they are calibrated; this is testable.
- **H5:** Jev's result is sensitive to how the question and options are phrased, and this sensitivity can be measured.
- **H6:** Bounded planning improves held-out outcome cost over the threshold policy using the same scorer; errors, completion, and recovery effort must be reported together.

Any hypothesis may be rejected. Rejections are reported, not hidden.

---

## 6. Scope

### 6.1 In scope

- Slot types: **amount**, **date**, **digit string** (phone or ID number).
- Languages: Indonesian with English code-switching.
- Three scripted scenarios: payment reminder, delivery confirmation, appointment booking.
- Audio conditions: clean, plus telephony-style degradations (see Section 8).
- Eight main scorer/policy configurations, retaining the five original strategies (Section 10).
- A bounded two-exchange optimizer, an explicit recovery outcome model, and a held-out comparison against the threshold policy.
- Recorded multi-turn exchanges that test spoken confirmations and corrections, alongside an idealized recovery benchmark.
- Evaluation scripts, plots, and a Gradio or Streamlit demo.

All P0 and P1 requirements are required for v1. P2 and explicitly labelled stretch work remain optional. There is no fixed delivery deadline.

#### Scenario and slot coverage

The demo and evaluation cover all nine combinations:

| Scenario | Amount | Date | Digit string |
|---|---|---|---|
| Payment reminder | Promised payment | Promised payment date | Account/reference number |
| Delivery confirmation | Cash-on-delivery amount | Delivery date | Contact phone number |
| Appointment booking | Stated fee/deposit | Appointment date | Booking/reference number |

Values are fictional. SlotGuard evaluates the caller's stated value in each field; business acceptability remains separate.

#### Normalized-value contracts

- **Amounts:** whole Indonesian rupiah, with Indonesian and English number expressions. Fractional rupiah or an unsupported currency must not be silently rounded or treated as IDR.
- **Dates:** calendar dates resolved using explicit supplied call context. Insufficient or contradictory context requires clarification. Time-of-day scheduling belongs to the host bot.
- **Digit strings:** preserve leading zeros and meaningful prefixes; never guess missing digits. Support the defined digit-by-digit and grouped forms without silently repairing a number.

Freeze the supported grammar and its acceptance examples before final evaluation. New unsupported forms must be identified rather than guessed into an apparently valid value.

### 6.2 Out of scope

- Live telephony (SIP/PSTN), speaker diarization, overlapping speech handling.
- Slot types beyond the three above.
- Production deployment, authentication, and multi-tenant concerns.

### 6.3 Stretch (only if time remains)

- Live microphone mode in the demo.
- Light fine-tuning or augmentation experiment showing the effect on entity accuracy.
- Stacked judge (Jev probability as a feature in the trained classifier).

---

## 7. System Overview

```
caller audio
    │
    ▼
[1] ASR adapter: two multilingual Whisper sizes
    │  → transcript, word/token confidences, per-model outputs
    ▼
[2] Slot extractor + normalizer
    │  → normalized value(s), e.g. "dua juta lima ratus ribu" → 2,500,000
    ▼
[3] Evidence builder
    │  → features: confidences, model agreement, near-miss flags,
    │    audio quality, interpretation context
    ▼
[4] Reliability scorer  (swappable)
    │  ├─ Whisper-confidence score
    │  ├─ Trained classifier on features
    │  └─ Jev (typed yes/no or Choice)
    │  → p(correct) per slot
    ▼
[5] Recovery policy
    │  ├─ Controls: always-confirm / never-confirm (bypass scorer)
    │  ├─ Threshold-policy benchmark
    │  └─ Two-exchange optimizer + recovery outcome model
    │  → ACCEPT / CONFIRM / RE-ASK / UNRESOLVED
    ▼
[6] Simulated dialogue + logging
       → idealized and recorded spoken recovery, metrics, dashboard, demo
```

Reliability scorers and recovery policies have separate interfaces. A scorer estimates current correctness; a recovery outcome model estimates what can happen after an action; a policy chooses an action. The fixed always/never controls do not produce learned correctness probabilities. Compare the bounded optimizer against the threshold policy while retaining the original five-strategy comparison.

### Reusable core boundary

Deliver a reusable Python core, a reproducible evaluation command, and a demonstration app. The core receives ASR evidence, slot definitions, interpretation context, and recovery state. It returns the captured candidate, a correctness estimate when available, the selected action, structured reason codes, and updated recovery state, including any fallback provenance.

The included audio/Whisper adapter supplies evidence to the core; another ASR can implement the same evidence contract later. The host bot owns business actions and the surrounding conversation. V1 demonstrates this boundary locally and does not require a production telephony or hosting service.

---

## 8. Functional Requirements

Priority: **P0** = foundational v1 requirement, **P1** = additional required v1 coverage, **P2** = optional. Both P0 and P1 must be complete for v1 acceptance.

### 8.1 Data and audio

| ID | Requirement | Priority |
|---|---|---|
| FR-1 | Provide scenario scripts and ground-truth labels verified against the actual recordings and supplied context. Record deviations from the script; ambiguous utterances must not be assigned an invented single value. | P0 |
| FR-2 | Collect **120–150 base utterances** as a pilot, with initial coverage from at least 3 distinct speakers or TTS voices. Use the pilot to set the final human sample, speaker coverage, and analysis plan before freezing test data. Human recordings are primary held-out evidence; TTS is supplementary and reported separately. A small pilot does not establish a sub-1% population error rate. | P0 |
| FR-3 | Apply degradation conditions to each clip: clean, 8 kHz downsampling, codec compression (e.g., G.711 or AMR), and background noise at 2–3 SNR levels. | P0 |
| FR-4 | Record degradation parameters, including injected SNR, as analysis metadata per clip. Runtime correctness evidence must use estimated audio quality rather than clean references, injected ground-truth SNR, or evaluation labels unavailable during a call. | P0 |
| FR-5 | Include code-switched utterances (English numbers or phrases inside Indonesian speech). | P1 |
| FR-6 | Create separate training, development/calibration, and test sets, each covering all three scenarios and slot types. Keep speakers disjoint between sets. Keep each source recording, its recovery dialogue, and all degraded copies in one set. | P0 |

### 8.2 ASR and normalization

| ID | Requirement | Priority |
|---|---|---|
| FR-7 | Run at least two multilingual Whisper sizes on every clip. Select one primary configuration using development-set slot accuracy and measured runtime, then freeze it before test. Store decoded tokens, transcripts, available word/segment scores, and FR-12's token log-probabilities with provenance; instrument matched token scoring when needed rather than relabelling word or segment averages as token scores. | P0 |
| FR-8 | Normalize Indonesian and English amount expressions to integer rupiah under the frozen grammar; do not silently round unsupported fractional amounts. Use Section 6's contracts and Appendix B's acceptance cases. | P0 |
| FR-9 | Normalize calendar dates using supplied call context, including forms such as "tanggal 5 besok", "lima belas Maret", and "the fifteenth" only when they resolve unambiguously. Missing or contradictory context requires clarification; time-of-day scheduling is outside this slot type. | P0 |
| FR-10 | Extract phone and identifier digit strings, supporting defined digit-by-digit and grouped forms. Preserve leading zeros and meaningful prefixes, and do not guess omitted digits or silently repair identifiers. | P1 |
| FR-11 | Unit-test the normalizer on a written test suite; report its own accuracy on **clean transcripts**, so normalizer errors are separated from ASR errors. | P0 |

Confidence-output contracts must distinguish token log-probabilities, segment average log-probability, and word probabilities. Standard transcription outputs do not expose these interchangeably; see the official [Whisper decoding](https://github.com/openai/whisper/blob/main/whisper/decoding.py), [word alignment](https://github.com/openai/whisper/blob/main/whisper/timing.py), and [faster-whisper transcription](https://github.com/SYSTRAN/faster-whisper/blob/master/faster_whisper/transcribe.py) implementations. Raw ASR scores are evidence to evaluate and calibrate, not guaranteed slot-correctness probabilities.

### 8.3 Evidence and judging

| ID | Requirement | Priority |
|---|---|---|
| FR-12 | Build per-slot features: mean and minimum token log-probability, agreement between model sizes on normalized value, edit distance between candidate values, near-miss pattern flag, estimated SNR, clip duration, slot type, and interpretation context. Exclude business-preferred answers, such as the outstanding balance, from correctness evidence. | P0 |
| FR-13 | Implement baseline strategies: **always-confirm**, **never-confirm**, **Whisper-confidence threshold**. | P0 |
| FR-14 | Implement a **trained classifier baseline** (e.g., logistic regression or gradient boosting) on the FR-12 features. Fit on training data; select settings and thresholds using development data, without tuning on test. | P0 |
| FR-15 | Implement a **Jev judge** on serialized evidence. Support yes/no and Choice formulations while assessing the same initial captured value across strategies. For Choice, deduplicate normalized candidate values, add neither, and use the probability of the initial value as the raw correctness score, then calibrate on development data. Do not substitute overall confidence or silently replace the candidate. | P0 |
| FR-16 | Wrap Jev behind a client interface with caching, bounded retry, timeout, and latency logging. After unavailable or invalid responses, use an explicitly logged validated-classifier fallback obeying the same ambiguity and recovery rules; otherwise return unresolved. Report fallback-assisted results separately from pure Jev. Stand-ins and fallbacks cannot satisfy actual Jev evaluation; document real Jev results even if negative. | P0 |
| FR-17 | Support option-label renaming and ordering shuffles in the Jev judge to measure sensitivity. | P1 |

### 8.4 Policy and simulation

| ID | Requirement | Priority |
|---|---|---|
| FR-18 | Implement the initial threshold-policy benchmark: confirm when `(1 − p) × C_miss > C_confirm`. Evaluate complete spoken-recovery outcome costs, charging final wrong acceptances, every recovery exchange, and unresolved slots. Use illustrative cost units and sensitivity sweeps rather than claiming known customer losses. Retain this benchmark alongside the required bounded optimizer. | P0 |
| FR-19 | Implement idealized recovery and recorded spoken recovery as separate evaluations. For spoken recovery, collect branching dialogues with replies to the exact question, candidate value, and history, including second exchanges where needed. Process replies through ASR and the capture pipeline. Apply Section 11's rules and two-exchange default. Mark missing branches as unsupported evaluation coverage, without silently substituting perfect or synthetic replies. | P0 |
| FR-20 | Log initial and subsequent captured values, reference labels, p(correct), actions, response interpretations, recovery count, and final outcome: correctly accepted, wrongly accepted, or unresolved. Preserve initial silent-error and unnecessary-confirmation diagnostics. Log Jev availability, invalid responses, and classifier fallback use, including the effective scorer and unresolved reason. | P0 |
| FR-31 | Implement a bounded optimizer over at most two recovery exchanges, comparing admissible ACCEPT, CONFIRM, RE-ASK, and UNRESOLVED actions under the declared outcome costs. Include a held-out comparison against the threshold policy and retain negative findings. | P1 |
| FR-32 | Fit a simple, inspectable recovery outcome model from training dialogues for action-conditioned reply and capture outcomes, including misunderstood corrections and unusable replies. Specify how subsequent decision evidence is obtained; current p(correct) alone is insufficient. Freeze the model before test and report poorly supported estimates. Manually assigned probabilities are limited to sanity checks and sensitivity experiments. | P1 |
| FR-33 | Expose the reusable Python decision core described in Section 7, with ASR evidence, slot definitions, context, and recovery state as inputs, and candidate, available correctness estimate, action, reason codes, and updated state as outputs. Supply an audio/Whisper adapter, evaluation command, and demonstration app. | P0 |

### 8.5 Evaluation and reporting

| ID | Requirement | Priority |
|---|---|---|
| FR-21 | One command (e.g., `make eval`) reproduces all metrics and plots from stored model outputs. | P0 |
| FR-22 | Report WER and CER per condition, plus **entity accuracy** per slot type. | P0 |
| FR-23 | Report substitution, deletion, and insertion counts overall and on slot tokens specifically. | P1 |
| FR-24 | Compare all eight main configurations on common initial values, recovery recordings, and costs. Produce initial silent-error rate vs. confirmation rate for the threshold comparison. For spoken recovery, plot final wrong-acceptance rate against recovery effort and report completion, unresolved rates, and supported evaluation coverage at every operating point. | P0 |
| FR-25 | Produce a reliability diagram and compute expected calibration error (ECE) and Brier score for each probabilistic judge. Fit calibration separately from policy-threshold selection within development data; freeze choices before test evaluation. | P0 |
| FR-26 | Report **95% confidence intervals** on headline metrics using prespecified group-aware analysis that respects speakers, source dialogues, and their repeated variants. Include bootstrap comparisons where appropriate, and state sparse-data or rare-error limitations rather than treating a degenerate interval as proof of zero risk. | P1 |
| FR-27 | Break results down by SNR condition, slot type, and scenario. Report ambiguous cases separately from ordinary misrecognition; overall improvement must not hide failures in a supported scenario or slot type. | P1 |

### 8.6 Demo

| ID | Requirement | Priority |
|---|---|---|
| FR-28 | Provide a split-screen demo comparing "always-confirm" against SlotGuard on the same noisy call, with per-slot probability bars visible. Cover all three scenarios and slot types, and include recorded spoken recovery. Live microphone input is not required. | P0 |
| FR-29 | Include a pre-recorded fallback of the demo in case live inference fails. | P0 |
| FR-30 | Live microphone input. | P2 |

---

## 9. Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-1 | **Reproducibility:** fixed random seeds, pinned dependencies, versioned data splits, cached model outputs. |
| NFR-2 | **Latency:** measure and report p50 and p95 latency for judges, recovery outcome estimation, and planning separately from ASR latency. Do not claim end-to-end real-time performance unless it is measured. |
| NFR-3 | **Cost:** report cost per 1,000 slots judged for each method, using actual API usage. |
| NFR-4 | **Privacy:** consented human recordings and synthetic audio only; no real customer data or personal slot values. Record speaker consent and the provenance of supplementary synthetic speech. |
| NFR-5 | **Honesty:** every claim in the README is backed by a number in the results with its test-set size. |
| NFR-6 | **Modularity:** the judge interface must allow adding a new method with no changes outside its own module. |

---

## 10. Experimental Design

### 10.1 Strategies compared

| # | Scorer | Policy |
|---|---|---|
| S1 | None | Always-confirm control |
| S2 | None | Never-confirm control |
| S3 | Whisper confidence | Threshold |
| S4 | Trained classifier | Threshold |
| S5 | Jev | Threshold |
| S6 | Whisper confidence | Bounded optimizer |
| S7 | Trained classifier | Bounded optimizer |
| S8 | Jev | Bounded optimizer |

Always-confirm requests confirmation of every usable captured slot and re-asks for a missing or semantically ambiguous value within the recovery budget; perfect recovery is assumed only in the idealized benchmark. Never-confirm accepts a usable, semantically unambiguous initial value without recovery and otherwise returns unresolved. Neither control may invent missing values or treat unresolved interpretation as a valid candidate. Shared response rules apply to all recovery paths. Jev's yes/no and Choice formulations are subexperiments within its configurations, not additional scorer families.

For a given slot, every strategy evaluates the same initial captured value from one primary ASR configuration selected using development-set slot accuracy and measured runtime, then frozen before test. Secondary ASR outputs provide evidence, not automatic replacements. Never switch primary outputs per example to obtain a more favorable value. Automatic value-selection experiments must be reported separately from the confirmation-policy comparison.

The original five strategies remain as S1–S5, with bounded planning added as S6–S8. Keep scorer and policy identities explicit in logs, plots, and claims. Compare policies using the same scorer, and compare scorers within a policy, while holding initial values, recovery recordings, and cost assumptions fixed. Do not attribute a planning improvement to Jev alone.

Keep the main matrix's pure-scorer identity explicit. A pure Jev configuration with no usable judgment records service failure and follows its unresolved handling; retain the case in availability and outcome reporting. Report the classifier-fallback wrapper as a separately tagged operational profile, rather than silently mixing its predictions into S5 or S8 or omitting failed cases from the denominator.

### 10.2 Ground truth

A captured value is **correct** when it faithfully represents the value actually stated in the recording, interpreted using the supplied conversational context. Business acceptability is a separate concern: a correctly heard partial-payment promise remains correct even if it is below the outstanding balance.

Verify the recordings rather than assuming speakers followed their scripts. Review transcriptions and reference slot labels before freezing the evaluation set. A spoken deviation from the script changes the label; the script does not override the recording. Normalizer errors are measured separately (FR-11).

Supply the context required to interpret relative or incomplete dates, including the call date and timezone when relevant. Document supported interpretations and speaker self-corrections. When the utterance and available context still do not establish one value, label the case as requiring clarification and evaluate it separately from misrecognition of an unambiguous value.

Primary claims about callers use consented held-out human recordings. Report human and synthetic cohorts separately, including speaker counts, source-dialogue counts, and derived audio counts. TTS is supplementary evidence, not a substitute for the primary human test set.

### 10.3 Metrics

| Metric | Definition |
|---|---|
| **Initial silent-error rate (diagnostic)** | Incorrect initial captured values accepted without confirmation or clarification ÷ all evaluated slots |
| **Final wrong-acceptance rate (primary for spoken recovery)** | Slots ending with an incorrect accepted value, including errors after recovery ÷ all evaluated slots |
| **Completion rate** | Slots ending with an accepted value, correct or incorrect ÷ all evaluated slots |
| **Unresolved rate** | Slots ending without an accepted value ÷ all evaluated slots |
| **Wrong-value rate among accepted slots** | Incorrect final accepted values ÷ all final accepted values; report as undefined when no values are accepted |
| **Supported evaluation coverage** | Evaluation cases whose selected paths have matching recorded responses ÷ all scheduled cases, reported by configuration; unsupported paths are not caller-unresolved outcomes |
| **Jev availability and fallback usage** | Counts and rates of successful actual Jev judgments, failed/invalid judgments, and classifier fallback; separate pure Jev from fallback-assisted cohorts |
| **Confirmation rate** | Slots where the bot asked to confirm ÷ all slots |
| **Unnecessary confirmation rate** | Confirmed slots whose value was already correct ÷ all correct slots |
| **Initial binary-policy cost (idealized)** | `C_miss × (initial silent errors) + C_confirm × (confirmations)`, averaged over slots with an unambiguous initial candidate; assumes perfect confirmation recovery and is not the complete spoken-recovery cost |
| **Final outcome cost per slot** | `C_miss × I(final wrongly accepted) + C_turn × recovery exchanges + C_unresolved × I(final unresolved)`, averaged over all evaluated slots; `C_turn = 1` illustrative unit |
| **Extra turns per call** | All confirmation and re-ask exchanges added, including unsuccessful recovery |
| **AUROC / precision / recall** | Of the judge's p(correct) at separating correct from incorrect slots |
| **ECE and Brier score** | Calibration quality of p(correct) |
| **Latency p50 / p95** | Per-judgment time, excluding ASR |
| **Cost per 1,000 slots** | Judge cost |
| **WER, CER, entity accuracy** | ASR quality, per condition and slot type |

For supported evaluations, final outcomes are mutually exclusive: correctly accepted, wrongly accepted, or unresolved. Completion and unresolved rates sum to 100% within that denominator. Report counts and denominators, including ambiguous-case and supported-branch coverage, for each evaluation mode and subgroup. Never assign a missing response an imagined successful outcome or drop it without reporting coverage. The initial silent-error metric alone cannot establish safety after spoken recovery.

In the cost formula, `I(...)` is 1 when the condition holds and 0 otherwise. Every recovery exchange incurs cost, including exchanges that fail or precede an unresolved outcome. Configure `C_miss` and `C_unresolved` by scenario and report sensitivity to both. These are illustrative relative penalties, not measured customer financial losses. Report measured inference/API expenditure separately from these outcome-cost units. The threshold benchmark's `C_confirm` equals the cost of one recovery exchange.

Separate cached replay timings from actual uncached inference when reporting latency and expenditure. Stored outputs support reproducible evaluation; a cache hit is not a measurement of model inference speed.

### 10.4 Ablations (priority order)

1. **Jev formulation:** yes/no vs. Choice.
2. **Evidence content:** with and without audio-quality (SNR), without interpretation context, without model-disagreement evidence. Required context for defining the reference value must remain documented; an ablation withholds evidence from the judge, not from reference labeling.
3. **Label sensitivity:** rename option labels and shuffle option order; report variance in decisions. (Published work reports that typed decision models can follow option names rather than the definitions attached to them, so this is a worthwhile test.)
4. **Cost ratio sweep:** vary `C_miss : C_confirm` (e.g., 3, 10, 30, 100) and show how each strategy's cost and confirmation rate move.
5. **Stacked judge (stretch):** Jev probability as an extra feature in S4.

### 10.5 Leakage and tuning rules

- Fit S4 on training data. Use development/calibration data for model selection, probability calibration, prompts, and policy thresholds. Report headline results on untouched test data.
- Partition development data into separate calibration-fitting and policy-selection subsets, grouping source dialogues, recovery branches, and derived audio together. Fit calibration on the former; select policy thresholds on the latter. Record speaker membership explicitly; the final collection plan must document any dependence between these development subsets rather than claim independence from recording-level separation alone.
- Include all three scenarios and slot types in each main split. Keep speakers disjoint; a source recording, its recovery dialogue, and every degraded variant belong to one split.
- Treat generalization to an unseen scenario as a separate experiment, not the main split rule.
- Jev uses no task-specific weight training; select prompt wording using development data and freeze it before test evaluation. Any probability calibration must also exclude test labels.
- Freeze prompts, calibration methods, model versions, thresholds, and cost settings before test reporting. Compare strategies at common requested recovery-turn budgets, reporting both errors and completion. Report actual test-budget attainment and any unmet budget or error target; do not retune on test to force a match or select a flattering operating point.

### 10.6 Headline reporting template

> "Across N held-out human slot evaluations from K speakers, configuration X wrongly accepted E values, completed C% of slots, and used T recovery exchanges per slot. Supported evaluation coverage was V%. Its outcome cost was Z under the declared penalties, compared with B for baseline Y. Results and uncertainty are broken down by scenario and slot type."

The values are placeholders until measured. If Jev ties or loses to the classifier, the headline is reworded accordingly.

The under-1% target is a hypothesis, not a guaranteed v1 outcome. Require held-out evidence across all nine scenario/slot combinations. Report idealized recovery and spoken recovery separately, including failures, rather than claiming that demo coverage proves every pain point is solved. The 120–150 base utterances are a pilot; use the evidence plan below to determine the final collection and scope of claims.

### 10.7 Recovery-model data and recorded branches

Fit the recovery outcome model using training dialogues. Keep its estimates inspectable, document sparse or poorly supported conditions, and freeze it before final test evaluation. Use hand-set response probabilities only for sanity checks and sensitivity experiments, clearly separated from empirical results.

For offline spoken recovery, collect replies to the exact supported confirmation or clarification questions, including candidate values and prior history. A response to confirming one amount cannot be reused as though it answered a different amount. Cover required second-exchange branches under the two-exchange limit.

Select the matching recorded branch based on the action and conversation history. Keep reference labels available only to evaluation and recording preparation, not to the runtime judge or planner. An unavailable branch is unsupported coverage: disclose it and its denominator, and never replace it silently with idealized or synthetic recovery. Report the common supported cases for paired comparisons as well as each configuration's coverage, so differential missing data cannot masquerade as a policy improvement.

### 10.8 Pilot, final collection, and uncertainty

Use the 120–150-utterance pilot to assess recording and branch coverage, human-speaker availability, error prevalence, and attainable precision. Before freezing the test set, declare the final sample, speaker coverage, scenario/slot allocation, inclusion rules, and analysis. Keep speakers and source dialogues grouped as required in Section 10.5. Report inconclusive or poorly supported subgroup results without implying that coverage alone proves reliability.

As a scale reference, zero errors in 299 independent Bernoulli test trials would give an exact one-sided 95% upper error bound below 1%; this follows from `1 - 0.05^(1/n)`. The upper end of an equal-tailed two-sided 95% interval requires 368 such error-free independent trials. These are reference calculations, not sample-size guarantees for this project: repeated noisy variants and replies from the same speakers introduce dependence, and a pooled result does not establish every subgroup. Prespecify group-aware uncertainty analysis and the claims it supports; see [exact binomial intervals](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm).

---

## 11. Decision Policy

### Threshold-policy benchmark

The initial benchmark confirms when the estimated cost of accepting an incorrect candidate exceeds one confirmation turn:

```
CONFIRM  if  (1 − p_correct) × C_miss  >  C_confirm
ACCEPT   otherwise
```

Equivalent threshold: `p* = 1 − C_confirm / C_miss`.

Example: with `C_miss = 10` and `C_confirm = 1`, the bot confirms whenever `p_correct < 0.90`.

Additional rules:
- **RE-ASK** when extraction yields no value or the utterance and supplied context do not identify one unambiguous value. ASR disagreement about a candidate is evidence for the scorer and policy, not an automatic numeric-distance cutoff or permission to replace the primary value.
- Cost ratios are configurable per scenario. Illustrative profiles may assign different penalties to a payment amount and a delivery date.
- Cost ratios are illustrative assumptions. Sweep final-error and unresolved penalties with one recovery exchange fixed at one unit; evaluate complete outcome cost using Section 10.3.
- Its expected-cost interpretation assumes meaningful correctness probabilities and perfect recovery from one confirmation. Calibration alone does not establish that real recovery succeeds; evaluate actual spoken outcomes separately.

### Bounded optimizer

Implement finite-horizon expected-cost planning over the remaining recovery exchanges, with a default maximum of two. Compare the expected terminal loss of accepting or ending unresolved with the cost of a confirmation or re-ask plus its possible continuations. Disable questions when the recovery budget is exhausted; acceptance requires a usable candidate. Retain the agreed response rules and ambiguity constraints.

Planning requires an explicit distribution over action-conditioned recovery outcomes and a method for updating the available decision evidence after responses. Fit an inspectable empirical model from training dialogues using the protocol in Section 10.7; document poorly supported estimates. Jev's current correctness probability does not by itself supply those estimates. Runtime decisions may not use held-out reference labels or future recorded responses.

Describe any optimality claim as minimum expected specified cost under the declared model, allowed actions, and two-exchange horizon. Measure whether it improves actual held-out outcomes against the threshold policy; model-relative optimization is not a guarantee of real-world improvement. See [finite-horizon planning](https://ocw.mit.edu/courses/6-231-dynamic-programming-and-stochastic-control-fall-2015/2beec55b0de261096962e514febe3b5c_MIT6_231F15_Lec2.pdf) and [planning with imperfect observations](https://ocw.mit.edu/courses/6-231-dynamic-programming-and-stochastic-control-fall-2015/16ea666d5fa5965bebb03ec932d9a640_MIT6_231F15_Lec7.pdf).

### Recovery behavior

Use a configurable default maximum of **two recovery exchanges per slot**, shared across confirmations and re-asks. An exchange is one bot question and one caller response opportunity; it does not guarantee a usable answer.

The validated v1 comparison uses a two-exchange limit and a planner horizon of at most two. A configuration allowing more exchanges needs corresponding recording coverage and a separate evaluation; it does not inherit the v1 evidence.

| Interpreted caller response | Behavior |
|---|---|
| Clear affirmation | Accept the exact value being confirmed. |
| Explicit correction | Extract the replacement value and evaluate it again; correction does not imply correct capture. |
| Rejection without replacement | Ask for the value again, if an exchange remains. |
| Unclear response or silence | Keep the slot unresolved and retry only if an exchange remains. |

Apply one shared response-interpretation contract across configurations. A clear affirmation must be unambiguous: conflicting ASR readings of affirmation versus rejection are an unclear response, not permission to accept. An explicit correction supplies a replacement to evaluate; it must not be reduced to a generic affirmation. Resolve supported speaker self-corrections using the frozen grammar; otherwise request clarification.

When no value has been accepted and no recovery exchange remains, return **unresolved** to the dialogue handler. Never convert an exhausted retry budget into acceptance. A valid response to the last allowed question can still resolve the slot; any subsequent question would exceed the limit. Report any wrong value accepted during this process as a final capture error, even if the initial value was correct.

---

## 12. Jev Integration Details

> API shape, parameters, and pricing must be verified against TypeSafe's documentation. The interface below is a design intent, not a transcription of their API.

### 12.1 What Jev receives

SlotGuard supplies Jev with serialized text and structured evidence. Jev does not natively accept audio; its supported state includes text, JSON, and images ([official state documentation](https://docs.typesafe.ai/concepts/state)). Its output probabilities require validation on this task ([confidence guidance](https://docs.typesafe.ai/confidence)).

Supply interpretation context: the requested slot, relevant caller utterances, and call date/timezone when needed. Exclude business desirability and preferred answers, such as an outstanding balance or the appointment date the business hopes the caller will choose. Business rules remain separate from faithful-capture judgment. Example for a yes/no question:

```
Context: The bot asked the caller how much they promise to pay. The requested slot is an amount in IDR.
Small ASR model heard: "dua juta lima ratus ribu" → 2,500,000
Large ASR model heard: "dua juta lima puluh ribu" → 2,050,000
Slot confidence (small / large): 0.41 / 0.58
Estimated SNR: 9 dB
Question: Is 2,500,000 the amount the caller actually stated?
```

### 12.2 Question types used

| Type | Use |
|---|---|
| Yes/no probability | "Is the candidate value correct?" |
| Choice | One option per unique normalized ASR candidate value, plus `neither` |

Choice is an alternative judgment formulation. If both ASR outputs normalize to the same value, include it only once. Use the probability assigned to the option matching the primary initial value as its raw correctness score, then fit calibration using the designated development subset. Do not use the overall confidence field as a substitute and do not replace the initial value with the selected alternative. Without a usable initial candidate, follow missing-value/clarification handling instead of inventing a candidate probability. See [official Choice output semantics](https://docs.typesafe.ai/primitives/choice).

### 12.3 Engineering requirements

- Cache every call (input hash → output) so evaluation runs are repeatable and cheap.
- Log latency per call, token counts, and any API errors.
- Actual Jev integration and evaluation are required. A stand-in can support development, but does not replace the Jev deliverable if access is unavailable.
- State clearly in all results which judge implementation produced which numbers.
- After bounded retries for an unavailable or invalid Jev response, use the validated classifier fallback if available; otherwise return unresolved. Keep the same recovery budget and ambiguity rules. Expose the fallback and its effective scorer in logs and the demo, and report fallback-assisted results separately from pure Jev.

---

## 13. Delivery Plan

### 13.1 Scope-led milestones

There is no fixed deadline. One week or longer is acceptable; this is not an estimate that the complete scope will fit into one week. Build and validate the full v1 in stages:

| Milestone | Deliverable |
|---|---|
| Setup and data | Scenario scripts, reviewed recording labels, recovery exchanges, degradation pipeline, frozen data splits |
| ASR and normalization | Cached Whisper runs, tested number/date/digit normalization, WER and entity accuracy |
| Baselines and evaluation harness | S1–S4, repeatable evaluation, first headline plots |
| Jev integration | Actual Jev client, cache, yes/no and Choice experiments, calibration analysis |
| Policy and recovery | Threshold policy, bounded two-exchange optimizer, explicit recovery outcome model, idealized and spoken-recovery evaluations |
| Full evaluation | Cost sweep, sensitivity tests, ablations, confidence intervals, results by condition, slot type, and scenario |
| Demo and documentation | All three scenarios and slot types, recorded fallback, README, slides, write-up |
| Verification and rehearsal | Fresh-clone reproduction, failure review, demo rehearsal |

### 13.2 Completion rules

- Complete every P0 and P1 requirement before declaring v1 complete.
- Keep P2 and explicitly labelled stretch experiments optional.
- Do not remove required evaluation work to meet the former 24- or 48-hour assumptions.
- Negative experimental findings remain valid deliverables; incomplete implementation and unsupported claims do not.

### 13.3 Optional extensions

- Live microphone mode, light fine-tuning, and a stacked judge remain stretch work.
- Broaden the speaker population and data coverage beyond the initial evaluation when resources allow.

---

## 14. Tech Stack (suggested)

| Layer | Suggestion |
|---|---|
| ASR | Whisper via Hugging Face Transformers or `faster-whisper` |
| Audio processing | `librosa`, `soundfile`, `ffmpeg` (codec and sample-rate degradation) |
| Metrics | `jiwer` (WER/CER), `scikit-learn` (AUROC, calibration, classifier) |
| Data handling | `pandas`, Parquet or CSV outputs |
| Plots | `matplotlib` |
| Demo UI | Gradio or Streamlit |
| Judge | Required Jev client (API), alongside the comparison baselines |
| Reproducibility | `requirements.txt` or `uv`, a `Makefile`, fixed seeds |

---

## 15. Success Criteria

### 15.1 Demo and functional coverage

- [ ] The end-to-end demo runs without manual intervention, with a recorded fallback available.
- [ ] The demo covers all three scenarios and slot types, including recorded spoken recovery and ambiguity requiring clarification.
- [ ] All nine scenario/slot combinations in Section 6 are exercised under the declared normalization contracts.
- [ ] Every P0 and P1 requirement is implemented and evaluated.
- [ ] Actual Jev results are included, whether positive or negative.
- [ ] The bounded optimizer and its recovery outcome model are implemented, with a held-out comparison against the threshold policy and explicit model limitations.
- [ ] A comparison slide shows all eight main configurations and distinguishes scorer improvements from policy improvements.
- [ ] A cost-per-call and latency slide is included.
- [ ] A clear one-sentence buyer and value statement is delivered in the pitch.

### 15.2 Portfolio / internship

- [ ] The repository runs from a fresh clone with documented steps.
- [ ] The reusable Python core, ASR adapter, evaluation command, and demo follow the boundary in Section 7.
- [ ] The README contains: problem, method, headline plot, calibration result, limitations, and honest conclusions.
- [ ] Results are reported on a held-out test split with sample sizes.
- [ ] Results are reported by scenario and slot type; idealized and spoken recovery are distinguished.
- [ ] Primary caller claims use held-out human recordings; synthetic results and unsupported branch coverage are reported separately.
- [ ] The final collection and analysis are declared after the pilot and before freezing test data; insufficient evidence is reported as inconclusive.
- [ ] Jev outages, invalid responses, and classifier fallback are visible, with pure Jev and fallback-assisted results separated.
- [ ] Final wrong acceptances, completion, unresolved outcomes, and recovery effort are reported together; initial silent errors alone are not presented as end-to-end safety.
- [ ] Each internship responsibility maps to an artifact (see Section 16).

### 15.3 Quantitative targets (aspirational; adjust after the first baseline run)

| Metric | Target |
|---|---|
| Silent error rate at chosen operating point | < 1% |
| Confirmation rate at that point | Meaningfully below 100% (set after baselines) |
| ECE of best judge | < 0.10 |
| Normalizer accuracy on clean transcripts | > 95% |

---

## 16. Mapping to the Internship Description

| Responsibility or qualification | Where it appears in this project |
|---|---|
| Prepare, clean, and validate speech datasets | Section 8.1, scenario scripts, degradation pipeline, split rules |
| Evaluate ASR with WER, CER, related metrics | FR-22, entity accuracy, severity-weighted cost |
| Analyze substitution, deletion, insertion errors | FR-23, near-miss analysis |
| Identify problems with accents, noise, technical terms, audio quality | Degradation conditions, results by SNR (FR-27) |
| Support experiments, augmentation, preprocessing | Degradation pipeline; optional augmentation stretch |
| Compare model versions, document results | Small vs. large Whisper, strategy comparison |
| Build scripts and dashboards for repeatable evaluation | FR-21, demo dashboard |
| Collaborate to improve data quality | Ground-truth design and normalizer unit tests |
| Present findings clearly | Demo, README, slides |
| PyTorch or similar framework, Python | Whisper inference, classifier baseline |
| Audio basics (channels, duration, sample rate) | Downsampling, codecs, duration features |
| Precision, recall, confidence scores | FR-25, AUROC, calibration |

---

## 17. Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Jev API access, rate limits, or budget | Blocks a required deliverable | Verify access early; use caching and measured usage. Development stand-ins do not satisfy actual Jev evaluation (FR-16). |
| Number and date normalizer is harder than expected | Slows the whole pipeline | Start it first; restrict to a defined grammar; measure its accuracy separately |
| Small or clustered dataset yields noisy conclusions | Weak claims | Pilot-led collection, prespecified group-aware uncertainty, subgroup counts, and explicit inconclusive findings |
| Idealized recovery hides misunderstood replies | Overstates safety in real conversations | Report idealized and recorded spoken recovery separately; document limits of both |
| Jev cannot directly hear audio | May not beat feature-based classifier on serialized evidence | Treat as a legitimate finding; retain the required Jev experiment and keep stacking optional |
| Whisper latency dominates real-time use | A "real-time" claim would be false | Report judge latency separately; claim only what is measured |
| Scope creep (telephony, UI polish) | Core evaluation unfinished | Complete required P0 and P1 coverage before optional P2 work |
| Human recordings lack diversity | Results favor a few voices | Recruit consenting speakers for primary evidence, keep speakers disjoint, and report TTS supplementation separately |
| Demo failure during judging | Lost impression | Recorded fallback (FR-29), offline simulation mode |

---

## 18. Deliverables

1. **GitHub repository**, structured as below.
2. **Results report** (README section or short PDF) with headline plot, calibration plot, and ablations.
3. **Demo** (live app plus recorded fallback).
4. **Slide deck** (5–7 slides, outline in Section 19).
5. **Short write-up** for the portfolio: what was built, what was learned, what failed.
6. **Reusable Python core and audio/Whisper adapter**, with a documented decision contract and one evaluation command.

Suggested repo layout:

```
slotguard/
├── data/               # scripts, ground truth, metadata (no raw personal data)
├── src/
│   ├── asr/            # Whisper runners, confidence extraction
│   ├── normalize/      # number, date, digit normalizers + tests
│   ├── features/       # evidence builder
│   ├── judges/         # confidence, classifier, jev
│   ├── policy/         # always/never controls, threshold, bounded planner
│   ├── recovery/       # outcome model, recorded branches, response handling
│   └── eval/           # metrics, plots, calibration
├── app/                # Gradio / Streamlit demo
├── results/            # cached outputs, figures
├── tests/
├── Makefile
└── README.md
```

---

## 19. Demo and Pitch Outline (90 seconds + slides)

**Demo flow**
1. Play a noisy payment-reminder call on both sides of the screen.
2. Left: the always-confirm bot asks three confirmation questions in a row.
3. Right: SlotGuard confirms only the amount, with a probability bar on each slot.
4. Highlight the moment it catches a "lima puluh / lima ratus" mix-up that a trusting bot would have accepted.

This payment example is the highlight walkthrough, not the complete demo coverage. The full demo must also include delivery confirmation and appointment booking, exercise all three slot types, and show recorded spoken recovery and a clarification case. Display measured outcomes rather than guaranteeing that every example succeeds.

**Slide outline**
1. Problem: voice bots either trust everything or confirm everything.
2. Idea: confirm only when expected cost justifies it.
3. How it works: pipeline diagram.
4. Results: final errors, completion, and recovery effort across all eight configurations; initial silent-error plot as a diagnostic.
5. Calibration and Jev vs. baselines, including honest findings.
6. Business case: cost per call, latency, cost ratio sweep.
7. Limitations and next steps.

---

## 20. Implementation Prerequisites and Pilot Decisions

Product scope and behavioral decisions are settled in Sections 6, 7, 10, 11, and 12. The following are explicit execution tasks, not assumptions that the resources or measurements already exist:

| Task | Evidence or artifact required before final evaluation |
|---|---|
| Resources and ownership | Record available contributors, compute, storage, and API budget. No specific GPU, team size, or fixed deadline is assumed. |
| Actual Jev access | Verify an account can make a real request; record the pinned model/API configuration, account limits, and measured usage. Keep credentials outside tracked artifacts. |
| ASR feasibility and selection | Measure two multilingual model sizes on available resources. Choose and freeze one primary using development slot accuracy and runtime; document decoding, precision, token-score provenance, and the secondary evidence configuration. |
| Recording protocol | Recruit consenting human participants and record source utterances plus exact action-specific recovery branches with fictional values. Review reference labels against recordings. Record licensing/provenance for any supplementary synthetic audio. |
| Final collection and splits | Use the pilot to declare final speaker and dialogue counts, allocation across all nine combinations, grouped training/development/test membership, and separate calibration-fitting/policy-selection subsets. Prespecify uncertainty methods and the limits of any population or subgroup claims. |
| Grammar and response interpretation | Freeze acceptance cases for Section 6's normalized-value contracts and Section 11's shared affirmation/rejection/correction/ambiguity rules. Document unsupported forms and reasons for clarification. |
| Recovery model | Choose an inspectable estimation method and state/outcome representation using training evidence. Document sparse conditions and how future decision evidence is modeled; freeze estimates before test. |
| Cost and operating profiles | Declare explicit final-error and unresolved penalties, one unit per recovery exchange, sensitivity grids, and requested recovery budgets. Select operating points on development data and freeze them before test. Appendix A is an illustrative worked example, not a commercial loss estimate. |
| Reproduction and coverage | Version model outputs, branches, prompts, calibrators, split/analysis manifests, and configurations. Report unsupported branches and service fallback without substituting them for pure-method results. |

Additional public datasets are optional supplementary sanity checks, subject to license review. They do not replace the required human recordings, branching recovery data, or nine-combination coverage.

---

## Appendix A: Example Cost Model

The following is the idealized threshold-policy example; it does not assume that a real spoken confirmation always succeeds.

| Parameter | Example value |
|---|---|
| C_miss (wrong value accepted) | 10 units |
| C_confirm (one extra turn) | 1 unit |
| Confirmation threshold | confirm if p_correct < 0.90 |

Sweep `C_miss : C_confirm` over {3, 10, 30, 100}; plot expected cost per slot and confirmation rate for each strategy.

For complete spoken recovery, use the final outcome-cost formula in Section 10.3. Set `C_turn = 1`, sweep final-error and unresolved penalties, and report final wrong acceptances, completion, unresolved outcomes, and recovery effort together. Label all relative penalties as illustrative; API expenditure is measured and reported separately.

## Appendix B: Normalizer Test Cases (minimum set)

| Spoken input | Expected value |
|---|---|
| dua juta lima ratus ribu | 2,500,000 |
| dua juta lima puluh ribu | 2,050,000 |
| lima puluh ribu | 50,000 |
| lima ratus ribu | 500,000 |
| seratus lima puluh ribu | 150,000 |
| dua setengah juta | 2,500,000 |
| setengah juta | 500,000 |
| sepuluh ribu | 10,000 |
| tujuh | 7 |
| tujuh belas | 17 |
| lima belas | 15 |
| lima puluh | 50 |
| fifty thousand | 50,000 |
| two point five million | 2,500,000 |
| tanggal lima besok | Call date 2026-11-04 in Asia/Jakarta: 2026-11-05. Call date 2026-11-14: clarification required because the two date expressions conflict. |
| lima belas Maret | 2027-03-15 when the supplied context establishes March 2027; otherwise clarify missing context. |
| the fifteenth | 2027-03-15 when the bot asked for a day in March 2027; otherwise clarify missing context. |
| nol nol satu dua tiga empat | Digit-string slot: `001234` |
| zero zero twelve thirty four | Digit-string slot under the defined grouped grammar: `001234` |
| two point five rupiah | Unsupported fractional rupiah: clarification required; do not round. |

Add acceptance and clarification cases for every supported grammar rule, including meaningful digit-string prefixes and missing digits. Time-of-day scheduling is outside the date-slot contract.

Include near-miss pairs (puluh/ratus, tujuh/tujuh belas, lima belas/lima puluh) in the **evaluation data**, so the analysis shows how often ASR confuses them.

## Appendix C: Glossary

Canonical domain terminology lives in [GLOSSARY.md](../../GLOSSARY.md). Metric definitions live in Section 10.3. Keep these as the sources of truth rather than maintaining duplicate definitions here.
