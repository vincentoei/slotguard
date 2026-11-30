import pytest

from slotguard import Reason, normalize_amount


@pytest.mark.parametrize(("transcript", "rupiah"), [
    ("dua juta lima ratus ribu", 2_500_000),
    ("dua juta lima puluh ribu", 2_050_000),
    ("lima puluh ribu", 50_000),
    ("lima ratus ribu", 500_000),
    ("seratus lima puluh ribu", 150_000),
    ("dua setengah juta", 2_500_000),
    ("setengah juta", 500_000),
    ("sepuluh ribu", 10_000),
    ("tujuh", 7),
    ("tujuh belas", 17),
    ("lima belas", 15),
    ("lima puluh", 50),
    ("seratus", 100),
    ("seribu", 1_000),
    ("nol", 0),
])
def test_indonesian_whole_rupiah_examples(transcript: str, rupiah: int) -> None:
    result = normalize_amount(transcript)

    assert result.candidate is not None
    assert result.candidate.rupiah == rupiah
    assert result.reason is Reason.AMOUNT_NORMALIZED


@pytest.mark.parametrize(("transcript", "rupiah"), [
    ("fifty thousand", 50_000),
    ("five hundred thousand", 500_000),
    ("two million five hundred thousand", 2_500_000),
    ("two million fifty thousand", 2_050_000),
    ("two point five million", 2_500_000),
    ("two and a half million", 2_500_000),
    ("half a million", 500_000),
    ("one hundred and fifty thousand", 150_000),
    ("twenty-one thousand", 21_000),
    ("one thousand and five", 1_005),
    ("dua juta five hundred thousand", 2_500_000),
    ("2,5 juta", 2_500_000),
    ("2.5 million", 2_500_000),
    ("Rp2.500.000", 2_500_000),
    ("IDR 2,500,000", 2_500_000),
    ("2500000 rupiah", 2_500_000),
    ("Saya akan bayar lima ratus ribu rupiah.", 500_000),
    ("I will pay fifty thousand rupiah.", 50_000),
    ("0", 0),
    ("dua koma lima juta", 2_500_000),
    ("setengah ribu", 500),
    ("dua setengah ribu", 2_500),
    ("half a thousand", 500),
    ("two and a half thousand", 2_500),
    ("Rp. 500", 500),
    ("500 IDR", 500),
    ("Saya bisa bayar seribu.", 1_000),
    ("Bayar seribu.", 1_000),
    ("I can pay one thousand.", 1_000),
    ("I'll pay one thousand.", 1_000),
])
def test_english_numeric_and_payment_phrase_examples(transcript: str, rupiah: int) -> None:
    result = normalize_amount(transcript)

    assert result.candidate is not None
    assert result.candidate.rupiah == rupiah


@pytest.mark.parametrize(("transcript", "reason"), [
    ("", Reason.MISSING_AMOUNT),
    ("   ", Reason.MISSING_AMOUNT),
    ("two point five rupiah", Reason.FRACTIONAL_RUPIAH),
    ("2,5 rupiah", Reason.FRACTIONAL_RUPIAH),
    ("setengah rupiah", Reason.FRACTIONAL_RUPIAH),
    ("Rp2500.50", Reason.FRACTIONAL_RUPIAH),
    ("dua koma lima rupiah", Reason.FRACTIONAL_RUPIAH),
    ("two point five five five five thousand", Reason.FRACTIONAL_RUPIAH),
    ("dua koma sepuluh juta", Reason.UNSUPPORTED_EXPRESSION),
    ("two point ten million", Reason.UNSUPPORTED_EXPRESSION),
    ("half a half thousand", Reason.UNSUPPORTED_EXPRESSION),
    ("USD 500", Reason.UNSUPPORTED_CURRENCY),
    ("fifty dollars", Reason.UNSUPPORTED_CURRENCY),
    ("€500", Reason.UNSUPPORTED_CURRENCY),
    ("lima puluh ribu atau lima ratus ribu", Reason.AMBIGUOUS_AMOUNT),
    ("fifty thousand or five hundred thousand", Reason.AMBIGUOUS_AMOUNT),
    ("one million million", Reason.UNSUPPORTED_EXPRESSION),
    ("lima ribu dua juta", Reason.UNSUPPORTED_EXPRESSION),
    ("one and two", Reason.UNSUPPORTED_EXPRESSION),
    ("one hundred and", Reason.UNSUPPORTED_EXPRESSION),
    ("-500", Reason.UNSUPPORTED_EXPRESSION),
    ("2,50,000", Reason.UNSUPPORTED_EXPRESSION),
    ("500000 tomorrow", Reason.UNSUPPORTED_EXPRESSION),
    ("saya tidak bisa bayar lima ratus ribu", Reason.UNSUPPORTED_EXPRESSION),
    ("lima juta bukan lima puluh juta", Reason.UNSUPPORTED_EXPRESSION),
])
def test_unusable_forms_preserve_absence_of_candidate(transcript: str, reason: Reason) -> None:
    result = normalize_amount(transcript)

    assert result.candidate is None
    assert result.reason is reason


def test_long_exact_numeric_amount_is_not_silently_rounded() -> None:
    result = normalize_amount("1234567890123456789012345678901")

    assert result.candidate is not None
    assert result.candidate.rupiah == 1234567890123456789012345678901


def test_maximum_supported_input_length() -> None:
    result = normalize_amount(" " * 251 + "tujuh")

    assert result.candidate is not None
    assert result.candidate.rupiah == 7


def test_overlong_input_is_explicitly_unsupported() -> None:
    result = normalize_amount(" " * 252 + "tujuh")

    assert result.candidate is None
    assert result.reason is Reason.UNSUPPORTED_EXPRESSION
