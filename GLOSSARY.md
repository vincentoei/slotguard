# SlotGuard

SlotGuard concerns faithful capture of critical values stated by callers in voice conversations.

## Language

**Slot**:
A piece of information the bot needs to collect, such as an amount, date, or digit string.

**Amount slot**:
A monetary amount stated in whole Indonesian rupiah, including Indonesian or English spoken-number expressions.

**Date slot**:
A calendar date stated by the caller and interpreted using explicit call context. It does not include time-of-day scheduling.

**Digit-string slot**:
A stated identifier or contact number whose digit sequence, leading zeros, and meaningful prefixes are significant.

**Stated value**:
The value conveyed by the caller's utterance, independent of whether that value satisfies the business's rules.
_Avoid_: Expected value, approved value

**Captured value**:
The value the system interprets the caller as having stated.

**Slot correctness**:
Agreement in meaning between a captured value and the stated value. A correctly captured value may still be unacceptable under the business's rules.
_Avoid_: Business validity

**Interpretation context**:
Information needed to understand what the caller stated, such as the requested slot, prior utterances, or the date and timezone of the call. It excludes a business's preferred or expected answer.

**Reliability judgment**:
An estimate of whether a captured value faithfully represents what the caller stated. It is distinct from choosing what the bot should do next.

**Recovery policy**:
A rule for accepting a captured value, requesting confirmation or clarification, or ending with an unresolved slot.

**Recovery outcome model**:
An estimate of possible caller responses and capture outcomes after a particular recovery action, given the available evidence. It describes what may happen after acting, rather than only whether the current value is correct.

**Initial captured value**:
The captured value evaluated before any confirmation or clarification. Every compared strategy assesses the same value from the primary ASR configuration selected before testing.

**Confirmation**:
A question asking the caller whether a particular captured value matches what they stated. The caller may affirm it, reject it, or provide a correction.

**Clarification**:
A request for the caller to supply or disambiguate a value when the available utterance and context do not identify one unambiguous value.
_Avoid_: Confirmation when no particular value is being checked

**Recovery turn**:
One additional bot question and caller response opportunity used to confirm, correct, or clarify a captured value. A recovery turn does not guarantee a correct result.

**Accepted value**:
A captured value the bot treats as ready for downstream use, either directly or after recovery.

**Unresolved slot**:
A slot for which recovery ends without an accepted value. It is an explicit incomplete outcome, not permission to use an uncertain value.

**Initial silent error**:
An incorrect initial captured value accepted without confirmation or clarification.

**Final capture error**:
An accepted value that does not faithfully represent the caller's stated value, including an error that survives or arises during recovery.
_Avoid_: Silent error when referring to all final errors

**Idealized recovery**:
An evaluation assumption that a confirmation response is always understood and any correction is captured correctly.

**Spoken recovery**:
Recovery in which the caller's spoken response must itself be interpreted, and may be misunderstood.

**Dialogue branch**:
A particular bot question and caller response following a particular conversation history. A response belongs to the question and value the caller was actually asked about.

**Unsupported branch**:
A dialogue branch required by an evaluation path for which no matching recorded response is available. It is a gap in evaluation coverage, distinct from a caller leaving a slot unresolved.
