"""Identity-preserving digit-string grammar; never numeric identifier repair."""

import re

from .models import DigitStringCandidate, NormalizedDigitString, Reason, SlotDefinition


_DIGITS = {
    word: str(digit)
    for words in (
        ("nol", "satu", "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan"),
        ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"),
    )
    for digit, word in enumerate(words)
}
_DIGITS["kosong"] = "0"
_GROUPS: dict[tuple[str, ...], str] = {(word,): digit for word, digit in _DIGITS.items()}
_EN_TEENS = ("ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
             "seventeen", "eighteen", "nineteen")
_EN_TENS = ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_ID_UNITS = ("satu", "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan")
_EN_UNITS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
_GROUPS.update({(word,): str(value) for value, word in enumerate(_EN_TEENS, 10)})
_GROUPS.update({("sepuluh",): "10", ("sebelas",): "11"})
_GROUPS.update({(word, "belas"): str(value) for value, word in enumerate(_ID_UNITS[1:], 12)})
for tens, en_word in enumerate(_EN_TENS, 2):
    id_word = _ID_UNITS[tens - 1]
    _GROUPS[(en_word,)] = f"{tens}0"
    _GROUPS[(id_word, "puluh")] = f"{tens}0"
    for unit, (id_unit, en_unit) in enumerate(zip(_ID_UNITS, _EN_UNITS, strict=True), 1):
        _GROUPS[(en_word, en_unit)] = f"{tens}{unit}"
        _GROUPS[(id_word, "puluh", id_unit)] = f"{tens}{unit}"
_CORRECTION = re.compile(r",\s*no,\s*|\s+eh\s+|\s+maksud saya\s+")


def normalize_digit_string(transcript: str, slot: SlotDefinition) -> NormalizedDigitString:
    """Return the stated sequence as text, or an explicit clarification reason."""
    if slot.kind != "digit_string":
        raise ValueError("Digit-string normalization requires a digit_string slot")
    if len(transcript) > 256:
        return NormalizedDigitString(None, Reason.UNSUPPORTED_EXPRESSION)
    text = " ".join(transcript.lower().split())
    if text.endswith(".") and not text.endswith(".."):
        text = text[:-1].rstrip()
    if not text:
        return NormalizedDigitString(None, Reason.MISSING_DIGIT_STRING)
    if re.search(r"\b(?:or|atau)\b", text):
        return NormalizedDigitString(None, Reason.AMBIGUOUS_DIGIT_STRING)
    correction = re.fullmatch(r"bukan (.+) tapi (.+)", text)
    parts = list(correction.groups()) if correction else _CORRECTION.split(text)
    if len(parts) > 1:
        if len(parts) != 2 or any(_CORRECTION.search(part) or "bukan" in part for part in parts):
            return NormalizedDigitString(None, Reason.UNSUPPORTED_EXPRESSION)
        if _sequence(parts[0]) is None:
            return NormalizedDigitString(None, Reason.UNSUPPORTED_EXPRESSION)
        text = parts[1]
    value = _sequence(text)
    if value is None:
        return NormalizedDigitString(None, Reason.UNSUPPORTED_EXPRESSION)
    if slot.digit_count is not None and len(value.removeprefix("+")) != slot.digit_count:
        return NormalizedDigitString(None, Reason.DIGIT_COUNT_MISMATCH)
    return NormalizedDigitString(DigitStringCandidate(value), Reason.DIGIT_STRING_NORMALIZED)


def _sequence(text: str) -> str | None:
    prefix = ""
    if text.startswith("+"):
        prefix, text = "+", text[1:].lstrip()
    elif text.startswith("plus "):
        prefix, text = "+", text[5:]
    # Only separators between tokens are accepted; no punctuation is discarded
    # to salvage a partial identifier. Commas explicitly end a spoken group.
    if not re.fullmatch(r"[a-z0-9]+(?:(?:\s+|\s*[,-]\s*)[a-z0-9]+)*", text):
        return None
    digits = ""
    for segment in text.split(","):
        words = re.split(r"[\s-]+", segment.strip())
        index = 0
        while index < len(words):
            if re.fullmatch(r"[0-9]+", words[index]):
                digits += words[index]
                index += 1
                continue
            for width in (3, 2, 1):
                group = tuple(words[index:index + width])
                if len(group) == width and group in _GROUPS:
                    digits += _GROUPS[group]
                    index += width
                    break
            else:
                return None
    return prefix + digits
