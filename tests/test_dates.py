"""Pure date parsing tests."""

from datetime import date, timedelta

from app.domain.dates import parse_date

TODAY = date(2026, 12, 1)  # Tuesday


def test_iso_and_dmy():
    assert parse_date("2026-12-05", TODAY).value == date(2026, 12, 5)
    assert parse_date("05/12/2026", TODAY).value == date(2026, 12, 5)
    assert parse_date("05-12-2026", TODAY).value == date(2026, 12, 5)
    assert parse_date("०५.१२.२०२६", TODAY).value == date(2026, 12, 5)


def test_marathi_relative():
    assert parse_date("उद्या", TODAY, "mr").value == date(2026, 12, 2)
    assert parse_date("परवा", TODAY, "mr").value == date(2026, 12, 3)
    assert parse_date("आज", TODAY, "mr").value == TODAY


def test_hindi_kal_is_ambiguous():
    result = parse_date("कल", TODAY, "hi")
    assert result is not None
    assert result.value is None
    assert result.ambiguous is True
    assert result.reason


def test_hindi_parso_direction():
    assert parse_date("परसों आगे", TODAY, "hi").value == date(2026, 12, 3)
    assert parse_date("परसों", TODAY, "hi").ambiguous is True


def test_english_relative():
    assert parse_date("tomorrow", TODAY).value == date(2026, 12, 2)
    assert parse_date("yesterday", TODAY).ambiguous is False
    assert parse_date("day after tomorrow", TODAY).value == date(2026, 12, 3)


def test_weekday_resolution():
    assert parse_date("सोमवार", TODAY, "mr").value == date(2026, 12, 7)
    assert parse_date("Monday", TODAY).value == date(2026, 12, 7)


def test_same_weekday_rolls_forward_one_week():
    # TODAY (2026-12-01) is itself a Tuesday, so "Tuesday" means next Tuesday.
    assert parse_date("Tuesday", TODAY).value == TODAY + timedelta(days=7)


def test_past_date_is_flagged():
    result = parse_date("2026-11-01", TODAY)
    assert result is not None
    assert result.ambiguous is True
    assert result.value == date(2026, 11, 1)


def test_no_date_returns_none():
    assert parse_date("काही नाही", TODAY, "mr") is None
