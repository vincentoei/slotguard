import pytest

from slotguard import DigitStringCandidate, Reason, SlotDefinition, normalize_digit_string


def test_digit_by_digit_capture_preserves_every_leading_zero() -> None:
    result = normalize_digit_string(
        "nol nol satu dua tiga empat", SlotDefinition("reference", kind="digit_string"),
    )

    assert result.candidate == DigitStringCandidate("001234")
    assert result.reason is Reason.DIGIT_STRING_NORMALIZED


@pytest.mark.parametrize(("transcript", "value"), [
    ("zero zero twelve thirty four", "001234"),
    ("nol nol dua belas tiga puluh empat", "001234"),
    ("00 12 34", "001234"),
    ("00-12-34", "001234"),
    ("zero zero, twelve, thirty-four", "001234"),
    ("NOL zero twelve tiga puluh empat.", "001234"),
    ("sepuluh sebelas dua puluh, sembilan puluh sembilan", "10112099"),
    ("ten eleven twenty ninety nine", "10112099"),
    ("+62 00 12 34", "+62001234"),
    ("plus enam dua nol nol satu dua tiga empat", "+62001234"),
    ("plus sixty two zero zero twelve thirty four", "+62001234"),
    ("0062 001234", "0062001234"),
    ("+62 0812", "+620812"),
    ("0", "0"),
    ("twenty one", "21"),
    ("twenty, one", "201"),
    ("dua puluh satu", "21"),
    ("dua puluh, satu", "201"),
])
def test_declared_groups_and_prefixes_preserve_stated_identity(transcript: str, value: str) -> None:
    result = normalize_digit_string(transcript, SlotDefinition("reference", kind="digit_string"))

    assert result.candidate == DigitStringCandidate(value)
    assert result.reason is Reason.DIGIT_STRING_NORMALIZED


@pytest.mark.parametrize(("transcript", "count", "reason"), [
    ("", None, Reason.MISSING_DIGIT_STRING),
    ("00123", 6, Reason.DIGIT_COUNT_MISMATCH),
    ("0012345", 6, Reason.DIGIT_COUNT_MISMATCH),
    ("+62 001234", 6, Reason.DIGIT_COUNT_MISMATCH),
    ("001234 atau 001235", None, Reason.AMBIGUOUS_DIGIT_STRING),
    ("001234 or 001235", None, Reason.AMBIGUOUS_DIGIT_STRING),
    ("0012...", None, Reason.UNSUPPORTED_EXPRESSION),
    ("0012?", None, Reason.UNSUPPORTED_EXPRESSION),
    ("0012 missing two digits", 6, Reason.UNSUPPORTED_EXPRESSION),
    ("nol nol lupa tiga empat", 6, Reason.UNSUPPORTED_EXPRESSION),
    ("+62 (0)812", None, Reason.UNSUPPORTED_EXPRESSION),
    ("BK-001234", None, Reason.UNSUPPORTED_EXPRESSION),
    ("one hundred twenty three", None, Reason.UNSUPPORTED_EXPRESSION),
    ("one point two", None, Reason.UNSUPPORTED_EXPRESSION),
    ("double zero twelve", None, Reason.UNSUPPORTED_EXPRESSION),
    ("oh one two", None, Reason.UNSUPPORTED_EXPRESSION),
    ("-001234", None, Reason.UNSUPPORTED_EXPRESSION),
    ("00--12", None, Reason.UNSUPPORTED_EXPRESSION),
    ("00,,12", None, Reason.UNSUPPORTED_EXPRESSION),
    ("00/12", None, Reason.UNSUPPORTED_EXPRESSION),
    ("00,", None, Reason.UNSUPPORTED_EXPRESSION),
    ("++62", None, Reason.UNSUPPORTED_EXPRESSION),
    ("0012 plus 34", None, Reason.UNSUPPORTED_EXPRESSION),
    ("０１２３", None, Reason.UNSUPPORTED_EXPRESSION),
    ("1" * 257, None, Reason.UNSUPPORTED_EXPRESSION),
])
def test_unusable_speech_is_never_salvaged_or_padded(
    transcript: str, count: int | None, reason: Reason,
) -> None:
    result = normalize_digit_string(
        transcript, SlotDefinition("reference", kind="digit_string", digit_count=count),
    )

    assert result.candidate is None
    assert result.reason is reason


def test_digit_count_excludes_plus_but_counts_every_stated_zero() -> None:
    result = normalize_digit_string(
        "plus enam dua kosong nol satu dua tiga empat",
        SlotDefinition("contact_phone", kind="digit_string", digit_count=8),
    )

    assert result.candidate == DigitStringCandidate("+62001234")


@pytest.mark.parametrize("speech", [
    "001233 eh 001234",
    "00123 maksud saya 001234",
    "001233, no, 001234",
    "bukan 001233 tapi 001234",
])
def test_one_explicit_correction_supplies_the_complete_final_identifier(speech: str) -> None:
    result = normalize_digit_string(
        speech, SlotDefinition("reference", kind="digit_string", digit_count=6),
    )

    assert result.candidate == DigitStringCandidate("001234")


@pytest.mark.parametrize("speech", [
    "001234 eh 00123",
    "001233 eh 4",
    "001233 eh 001234 eh 001235",
    "001233, no, 001234, no, 001235",
    "unknown eh 001234",
    "001233 or 001235 eh 001234",
])
def test_corrections_never_patch_a_suffix_or_salvage_conflicting_speech(speech: str) -> None:
    result = normalize_digit_string(
        speech, SlotDefinition("reference", kind="digit_string", digit_count=6),
    )

    assert result.candidate is None


@pytest.mark.parametrize("value", ["", "00 12", "-12", "++62", "１２", "BK0012", 1234])
def test_candidate_values_reject_noncanonical_identity(value: str) -> None:
    with pytest.raises(ValueError, match="ASCII digits"):
        DigitStringCandidate(value)


def test_normalizer_requires_the_digit_string_slot_contract() -> None:
    with pytest.raises(ValueError, match="digit_string slot"):
        normalize_digit_string("001234", SlotDefinition())
