"""Pure quantity parsing tests."""

import pytest

from app.domain.units import normalize_digits, parse_quantity, to_kg


def test_parse_quantities():
    assert parse_quantity("500 kg").kg == 500
    assert parse_quantity("2.5 tonne").kg == 2500
    assert parse_quantity("3 crates").kg == 60
    assert parse_quantity("५०० किलो").kg == 500
    assert parse_quantity("1.5 क्विंटल").kg == 150
    assert parse_quantity("५ पेटी").kg == 100


def test_number_is_anchored_to_nearby_unit():
    assert parse_quantity("1,000 kg").kg == 1000
    assert parse_quantity("12,500.50 kg").kg == 12500.5
    assert parse_quantity("2026-12-01: 500 kg").kg == 500


def test_missing_unit_is_ambiguous():
    result = parse_quantity("500")
    assert result is not None
    assert result.unit == "unknown"
    assert result.kg is None
    assert result.ambiguous is True
    assert result.note == "unit missing"


def test_normalize_digits():
    assert normalize_digits("५००") == "500"


def test_to_kg_rejects_unknown_unit():
    with pytest.raises(ValueError):
        to_kg(1, "furlong")


def test_maund_is_flagged_ambiguous():
    result = parse_quantity("2 मण")
    assert result is not None
    assert result.kg == 80
    assert result.ambiguous is True
