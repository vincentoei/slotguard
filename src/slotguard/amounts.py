"""Conservative whole-rupiah grammar; the full expression must be consumed."""

import re
from fractions import Fraction

from .models import AmountCandidate, NormalizedAmount, Reason


_ID_UNITS = dict(zip(
    ("nol", "satu", "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan"),
    range(10),
    strict=True,
))
_EN_SMALL = dict(zip(
    ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
     "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
     "seventeen", "eighteen", "nineteen"), range(20), strict=True,
))
_EN_TENS = dict(zip(
    ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"),
    range(20, 100, 10), strict=True,
))
_SCALES = {"juta": 1_000_000, "million": 1_000_000, "ribu": 1_000, "thousand": 1_000}
_PAYMENT_PREFIX = re.compile(r"^(?:saya (?:akan |bisa )?bayar|bayar|i will pay|i can pay|i'll pay)\s+")


def _id_small(words: list[str]) -> int | None:
    if not words:
        return None
    if len(words) == 1:
        return {**_ID_UNITS, "sepuluh": 10, "sebelas": 11, "seratus": 100}.get(words[0])
    first = _ID_UNITS.get(words[0], -1)
    if words[0] == "seratus":
        rest = _id_small(words[1:])
        return 100 + rest if rest is not None and 0 < rest < 100 else None
    if 1 <= first <= 9 and words[1] == "ratus":
        rest = _id_small(words[2:]) if len(words) > 2 else 0
        return first * 100 + rest if rest is not None and 0 <= rest < 100 else None
    if len(words) == 2 and 2 <= first <= 9 and words[1] == "belas":
        return 10 + first
    if 2 <= first <= 9 and words[1] == "puluh":
        rest = _ID_UNITS.get(words[2], -1) if len(words) == 3 else 0
        if len(words) <= 3 and 0 <= rest <= 9:
            return first * 10 + rest
    return None


def _en_small(words: list[str]) -> int | None:
    if not words:
        return None
    if len(words) == 1:
        return {**_EN_SMALL, **_EN_TENS}.get(words[0])
    first = _EN_SMALL.get(words[0], -1)
    if 1 <= first <= 9 and words[1] == "hundred":
        rest_words = words[2:]
        if rest_words[:1] == ["and"]:
            rest_words = rest_words[1:]
            if not rest_words:
                return None
        rest = _en_small(rest_words) if rest_words else 0
        return first * 100 + rest if rest is not None and 0 <= rest < 100 else None
    if len(words) == 2 and words[0] in _EN_TENS and 1 <= _EN_SMALL.get(words[1], -1) <= 9:
        return _EN_TENS[words[0]] + _EN_SMALL[words[1]]
    return None


def _numeric(text: str) -> Fraction | None:
    if re.fullmatch(r"[0-9]+", text):
        return Fraction(int(text))
    for separator in (",", "."):
        if re.fullmatch(r"[1-9][0-9]{0,2}(?:" + re.escape(separator) + r"[0-9]{3})+", text):
            return Fraction(int(text.replace(separator, "")))
    if re.fullmatch(r"[0-9]+[.,][0-9]+", text):
        return Fraction(text.replace(",", "."))
    return None


def _coefficient(words: list[str]) -> Fraction | None:
    if not words:
        return None
    if len(words) == 1:
        numeric = _numeric(words[0])
        if numeric is not None:
            return numeric
    if words in (["setengah"], ["half", "a"]):
        return Fraction(1, 2)
    if words[-1] == "setengah":
        whole = _id_small(words[:-1])
        return Fraction(whole) + Fraction(1, 2) if whole is not None else None
    if words[-3:] == ["and", "a", "half"]:
        whole = _en_small(words[:-3])
        return Fraction(whole) + Fraction(1, 2) if whole is not None else None
    for marker in ("point", "koma"):
        if marker in words:
            index = words.index(marker)
            whole = _en_small(words[:index]) if marker == "point" else _id_small(words[:index])
            units = _EN_SMALL if marker == "point" else _ID_UNITS
            digits = [units.get(word, -1) for word in words[index + 1:]]
            if whole is not None and digits and all(0 <= digit <= 9 for digit in digits):
                return Fraction(f"{whole}." + "".join(str(digit) for digit in digits))
            return None
    value = _id_small(words)
    if value is None:
        value = _en_small(words)
    return Fraction(value) if value is not None else None


def normalize_amount(transcript: str) -> NormalizedAmount:
    """Normalize one supported expression, never a numeric fragment of one."""
    if len(transcript) > 256:
        return NormalizedAmount(None, Reason.UNSUPPORTED_EXPRESSION)
    text = " ".join(transcript.lower().split()).rstrip(".!?")
    if re.search(r"[$€£¥]|\b(?:usd|eur|gbp|jpy|sgd|myr|dollars?|cents?|euros?|dolar)\b", text):
        return NormalizedAmount(None, Reason.UNSUPPORTED_CURRENCY)
    if re.search(r"\b(?:or|atau)\b", text):
        return NormalizedAmount(None, Reason.AMBIGUOUS_AMOUNT)
    text = _PAYMENT_PREFIX.sub("", text)
    text = re.sub(r"^(?:rp\.?\s*|idr\s+)", "", text)
    text = re.sub(r"\s+(?:rupiah|idr)$", "", text)
    text = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text)
    words = re.sub(r"\bseribu\b", "satu ribu", text).split()
    total = Fraction(0)
    start = 0
    previous_scale = 1_000_000_000
    for index, word in enumerate(words):
        if word in _SCALES:
            scale = _SCALES[word]
            coefficient = _coefficient(words[start:index])
            if scale >= previous_scale or coefficient is None or not 0 < coefficient < 1_000:
                return NormalizedAmount(None, Reason.UNSUPPORTED_EXPRESSION)
            total += coefficient * scale
            previous_scale = scale
            start = index + 1
    if start < len(words):
        remaining = words[start:]
        if start > 0 and remaining[:1] == ["and"]:
            remaining = remaining[1:]
        rest = _coefficient(remaining)
        if rest is None:
            return NormalizedAmount(None, Reason.UNSUPPORTED_EXPRESSION)
        if start > 0 and rest >= 1_000:
            return NormalizedAmount(None, Reason.UNSUPPORTED_EXPRESSION)
        total += rest
    if not words:
        return NormalizedAmount(None, Reason.MISSING_AMOUNT)
    if total.denominator != 1:
        return NormalizedAmount(None, Reason.FRACTIONAL_RUPIAH)
    return NormalizedAmount(AmountCandidate(int(total)), Reason.AMOUNT_NORMALIZED)
