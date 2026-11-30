import json
import os
import subprocess
import sys

import pytest

from slotguard import InterpretationContext, Reason, normalize_date


def test_date_normalizer_works_without_system_timezone_data() -> None:
    result = subprocess.run(
        [sys.executable, "-I", "-c", """
from dataclasses import asdict
import json
from slotguard import InterpretationContext, normalize_date
result = normalize_date("tanggal lima besok", InterpretationContext(
    "date", call_date="2026-11-04", timezone="Asia/Jakarta",
))
print(json.dumps(asdict(result)))
"""],
        env={**os.environ, "PYTHONTZPATH": ""},
        check=True, capture_output=True, text=True,
    )

    assert json.loads(result.stdout) == {
        "candidate": {"iso_date": "2026-11-05"}, "reason": "date_normalized",
    }


@pytest.mark.parametrize("timezone", ["localtime", "posix/Asia/Jakarta", "right/Asia/Jakarta"])
def test_host_specific_timezone_keys_require_clarification(timezone: str) -> None:
    result = normalize_date("tomorrow", InterpretationContext(
        "date", call_date="2026-11-04", timezone=timezone,
    ))

    assert result.candidate is None
    assert result.reason is Reason.INVALID_DATE_CONTEXT


@pytest.mark.parametrize("timezone", ["Asia/Jakarta", "UTC", "Etc/UTC", "US/Eastern"])
def test_packaged_iana_names_and_aliases_are_supported(timezone: str) -> None:
    result = normalize_date("tomorrow", InterpretationContext(
        "date", call_date="2026-11-04", timezone=timezone,
    ))

    assert result.candidate is not None
    assert result.candidate.iso_date == "2026-11-05"


def test_full_indonesian_calendar_date() -> None:
    result = normalize_date(
        "lima belas Maret 2027", InterpretationContext("payment_date"),
    )

    assert result.candidate is not None
    assert result.candidate.iso_date == "2027-03-15"
    assert result.reason is Reason.DATE_NORMALIZED


@pytest.mark.parametrize(("call_date", "expected", "reason"), [
    ("2026-11-04", "2026-11-05", Reason.DATE_NORMALIZED),
    ("2026-11-14", None, Reason.CONFLICTING_DATE_CONTEXT),
])
def test_fifth_tomorrow_requires_consistent_explicit_call_context(
    call_date: str, expected: str | None, reason: Reason,
) -> None:
    result = normalize_date("tanggal lima besok", InterpretationContext(
        "payment_date", call_date=call_date, timezone="Asia/Jakarta",
    ))

    assert (result.candidate.iso_date if result.candidate else None) == expected
    assert result.reason is reason


@pytest.mark.parametrize(("transcript", "expected"), [
    ("2028-02-29", "2028-02-29"),
    ("March 15, 2027", "2027-03-15"),
    ("the twenty-first March 2027", "2027-03-21"),
    ("31st December 2026", "2026-12-31"),
    ("tanggal dua puluh sembilan Februari 2028", "2028-02-29"),
    ("15 March 2027, no, 16 March 2027", "2027-03-16"),
    ("tanggal lima eh tanggal enam Maret 2027", "2027-03-06"),
    ("bukan lima Maret 2027 tapi enam Maret 2027", "2027-03-06"),
    ("lima Maret 2027 maksud saya enam Maret 2027", "2027-03-06"),
])
def test_supported_calendar_forms_and_explicit_self_corrections(transcript: str, expected: str) -> None:
    result = normalize_date(transcript, InterpretationContext("delivery_date"))

    assert result.candidate is not None
    assert result.candidate.iso_date == expected
    assert result.reason is Reason.DATE_NORMALIZED


@pytest.mark.parametrize("transcript", [
    "15 March 2027, no, 16",
    "lima belas Maret 2027 eh enam belas",
    "lima belas Maret 2027 maksud saya enam belas",
    "bukan lima belas Maret 2027 tapi enam belas",
])
def test_self_correction_never_inherits_month_and_year_from_the_discarded_value(transcript: str) -> None:
    missing_context = normalize_date(transcript, InterpretationContext("date"))
    explicit_context = normalize_date(transcript, InterpretationContext(
        "date", established_month=3, established_year=2027,
    ))

    assert missing_context.candidate is None
    assert missing_context.reason is Reason.MISSING_DATE_CONTEXT
    assert explicit_context.candidate is not None
    assert explicit_context.candidate.iso_date == "2027-03-16"


@pytest.mark.parametrize(("transcript", "month", "year", "expected", "reason"), [
    ("the fifteenth", 3, 2027, "2027-03-15", Reason.DATE_NORMALIZED),
    ("the fifteenth", None, 2027, None, Reason.MISSING_DATE_CONTEXT),
    ("the fifteenth", 3, None, None, Reason.MISSING_DATE_CONTEXT),
    ("lima belas Maret", None, 2027, "2027-03-15", Reason.DATE_NORMALIZED),
    ("lima belas Maret", None, None, None, Reason.MISSING_DATE_CONTEXT),
    ("15 March 2027", 4, 2027, None, Reason.CONFLICTING_DATE_CONTEXT),
    ("15 March 2027", 3, 2026, None, Reason.CONFLICTING_DATE_CONTEXT),
    ("31 April 2027", None, None, None, Reason.INVALID_CALENDAR_DATE),
])
def test_partial_dates_use_established_context_without_guessing(
    transcript: str, month: int | None, year: int | None, expected: str | None, reason: Reason,
) -> None:
    result = normalize_date(transcript, InterpretationContext(
        "appointment_date", established_month=month, established_year=year,
    ))

    assert (result.candidate.iso_date if result.candidate else None) == expected
    assert result.reason is reason


@pytest.mark.parametrize("context", [
    InterpretationContext("date"),
    InterpretationContext("date", call_date="2026-11-04"),
    InterpretationContext("date", timezone="Asia/Jakarta"),
])
def test_relative_dates_need_both_call_date_and_timezone(context: InterpretationContext) -> None:
    result = normalize_date("tomorrow", context)

    assert result.candidate is None
    assert result.reason is Reason.MISSING_DATE_CONTEXT


@pytest.mark.parametrize("context", [
    InterpretationContext("date", call_date="2026-11-04", timezone="Mars/Unknown"),
    InterpretationContext("date", call_date="2026-02-30", timezone="Asia/Jakarta"),
    InterpretationContext("date", call_date="20261104", timezone="Asia/Jakarta"),
    InterpretationContext("date", established_month=13, established_year=2027),
    InterpretationContext("date", established_month=True, established_year=2027),
    InterpretationContext("date", established_year=0),
])
def test_invalid_supplied_context_never_produces_a_date(context: InterpretationContext) -> None:
    result = normalize_date("15 March 2027", context)

    assert result.candidate is None
    assert result.reason is Reason.INVALID_DATE_CONTEXT


@pytest.mark.parametrize(("transcript", "call_date", "expected"), [
    ("besok", "2026-12-31", "2027-01-01"),
    ("tomorrow", "2028-02-28", "2028-02-29"),
    ("hari ini", "2026-11-04", "2026-11-04"),
    ("kemarin", "2027-01-01", "2026-12-31"),
])
def test_relative_dates_use_the_supplied_local_calendar_day(
    transcript: str, call_date: str, expected: str,
) -> None:
    result = normalize_date(transcript, InterpretationContext(
        "date", call_date=call_date, timezone="Asia/Jakarta",
    ))

    assert result.candidate is not None
    assert result.candidate.iso_date == expected


@pytest.mark.parametrize("transcript", [
    "", "2027-02-29", "31 April 2027", "00 March 2027", "32 March 2027",
    "15/03/2027", "03/04/2027", "15 March 2027 at 10 am", "besok jam tiga",
    "15 or 16 March 2027", "lima atau enam Maret 2027", "next Friday",
    "5 eh 6 eh 7 March 2027", "nonsense eh 15 March 2027",
    "nonsense tomorrow eh 15 March 2027",
    "15 March 2027, no,", "x" * 257,
])
def test_unsupported_ambiguous_or_invalid_dates_do_not_yield_fragments(transcript: str) -> None:
    result = normalize_date(transcript, InterpretationContext("date"))

    assert result.candidate is None


def test_call_date_and_prior_utterances_do_not_supply_an_unstated_month_or_year() -> None:
    result = normalize_date("the fifteenth", InterpretationContext(
        "date", prior_utterances=("Choose a day in March 2027",),
        call_date="2026-11-04", timezone="Asia/Jakarta",
    ))

    assert result.candidate is None
    assert result.reason is Reason.MISSING_DATE_CONTEXT
