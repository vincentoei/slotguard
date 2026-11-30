"""Frozen calendar-date grammar; no implicit clock or business defaults."""

from datetime import date, timedelta
from importlib.resources import files
import re

from .models import DateCandidate, InterpretationContext, NormalizedDate, Reason


_IANA_TIMEZONES = frozenset(files("tzdata").joinpath("zones").read_text(encoding="utf-8").splitlines())
_MONTHS = {
    name: month
    for names in (
        ("januari", "februari", "maret", "april", "mei", "juni", "juli", "agustus",
         "september", "oktober", "november", "desember"),
        ("january", "february", "march", "april", "may", "june", "july", "august",
         "september", "october", "november", "december"),
    )
    for month, name in enumerate(names, 1)
}
_ID_SMALL = ("satu", "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan")
_EN_SMALL = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
_ORDINALS = (
    "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth",
    "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth",
    "seventeenth", "eighteenth", "nineteenth", "twentieth",
)
_DAYS = {str(day): day for day in range(1, 32)}
_DAYS.update({f"{day:02}": day for day in range(1, 10)})
_DAYS.update({word: day for day, word in enumerate(_ID_SMALL, 1)})
_DAYS.update({word: day for day, word in enumerate(_EN_SMALL, 1)})
_DAYS.update({word: day for day, word in enumerate(_ORDINALS, 1)})
_DAYS.update({"sepuluh": 10, "sebelas": 11, "dua puluh": 20, "tiga puluh": 30})
_DAYS.update({f"{word} belas": day for day, word in enumerate(_ID_SMALL[1:], 12)})
_DAYS.update({f"dua puluh {word}": day for day, word in enumerate(_ID_SMALL, 21)})
_DAYS["tiga puluh satu"] = 31
_DAYS.update({f"twenty {word}": day for day, word in enumerate(_ORDINALS[:9], 21)})
_DAYS.update({"thirtieth": 30, "thirty first": 31})
_DAYS.update({
    f"{day}{suffix}": day for day in range(1, 32)
    for suffix in ["th" if 10 < day < 14 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")]
})
_RELATIVE = {"today": 0, "hari ini": 0, "tomorrow": 1, "besok": 1, "yesterday": -1, "kemarin": -1}
_CORRECTION = re.compile(r",\s*no,\s*|\s+eh\s+|\s+maksud saya\s+")


def _resolved(value: date, context: InterpretationContext) -> NormalizedDate:
    if (
        context.established_month is not None and context.established_month != value.month
        or context.established_year is not None and context.established_year != value.year
    ):
        return NormalizedDate(None, Reason.CONFLICTING_DATE_CONTEXT)
    return NormalizedDate(DateCandidate(value.isoformat()), Reason.DATE_NORMALIZED)


def normalize_date(transcript: str, context: InterpretationContext) -> NormalizedDate:
    """Return a complete date or an inspectable clarification reason."""
    for component, maximum in ((context.established_month, 12), (context.established_year, 9999)):
        if component is not None and (type(component) is not int or not 1 <= component <= maximum):
            return NormalizedDate(None, Reason.INVALID_DATE_CONTEXT)
    if context.timezone is not None and context.timezone not in _IANA_TIMEZONES:
        return NormalizedDate(None, Reason.INVALID_DATE_CONTEXT)
    try:
        if context.call_date is not None:
            DateCandidate(context.call_date)
    except ValueError:
        return NormalizedDate(None, Reason.INVALID_DATE_CONTEXT)
    if len(transcript) > 256:
        return NormalizedDate(None, Reason.UNSUPPORTED_EXPRESSION)
    text = " ".join(transcript.lower().split()).rstrip(".!?")
    correction = re.fullmatch(r"bukan (.+) tapi (.+)", text)
    parts = list(correction.groups()) if correction else _CORRECTION.split(text)
    if len(parts) > 1:
        if len(parts) != 2 or any(_CORRECTION.search(part) or "bukan" in part for part in parts):
            return NormalizedDate(None, Reason.UNSUPPORTED_EXPRESSION)
        discarded = normalize_date(parts[0], context)
        if discarded.reason not in (
            Reason.DATE_NORMALIZED, Reason.MISSING_DATE_CONTEXT, Reason.CONFLICTING_DATE_CONTEXT,
        ):
            return NormalizedDate(None, Reason.UNSUPPORTED_EXPRESSION)
        return normalize_date(parts[1], context)
    if re.search(r"\b(?:or|atau)\b", text):
        return NormalizedDate(None, Reason.AMBIGUOUS_DATE)
    text = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text)
    text = re.sub(r"^(?:tanggal|the)\s+", "", text)
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        try:
            return _resolved(date.fromisoformat(text), context)
        except ValueError:
            return NormalizedDate(None, Reason.INVALID_CALENDAR_DATE)
    text = re.sub(r"(?<=[0-9]),(?= [0-9]{4}$)", "", text)
    words = text.split()
    if not words:
        return NormalizedDate(None, Reason.MISSING_DATE)
    for expression, offset in _RELATIVE.items():
        if text == expression or text.endswith(" " + expression):
            stated_day = text[:-len(expression)].strip()
            day = _DAYS.get(stated_day) if stated_day else None
            if stated_day and day is None:
                return NormalizedDate(None, Reason.UNSUPPORTED_EXPRESSION)
            if context.call_date is None or context.timezone is None:
                return NormalizedDate(None, Reason.MISSING_DATE_CONTEXT)
            try:
                value = date.fromisoformat(context.call_date) + timedelta(days=offset)
            except OverflowError:
                return NormalizedDate(None, Reason.INVALID_CALENDAR_DATE)
            if day is not None and day != value.day:
                return NormalizedDate(None, Reason.CONFLICTING_DATE_CONTEXT)
            return _resolved(value, context)
    year = context.established_year
    if words and re.fullmatch(r"[0-9]{4}", words[-1]):
        year = int(words.pop())
    month = context.established_month
    if words and words[-1] in _MONTHS:
        month = _MONTHS[words.pop()]
    elif words and words[0] in _MONTHS:
        month = _MONTHS[words.pop(0)]
    day = _DAYS.get(" ".join(words))
    if day is None:
        return NormalizedDate(None, Reason.UNSUPPORTED_EXPRESSION)
    if month is None or year is None:
        return NormalizedDate(None, Reason.MISSING_DATE_CONTEXT)
    try:
        value = date(year, month, day)
    except ValueError:
        return NormalizedDate(None, Reason.INVALID_CALENDAR_DATE)
    return _resolved(value, context)
