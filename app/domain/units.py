"""Pure quantity parsing helpers. Canonical unit is kilograms (kg).

No network access, no model calls, no side effects. All results are deterministic.
"""

import re
from dataclasses import dataclass
from typing import Final

KG: Final[float] = 1.0
QUINTAL: Final[float] = 100.0
TONNE: Final[float] = 1000.0
CRATE_KG: Final[float] = 20.0
MAUND_KG: Final[float] = 40.0  # Ambiguous: the maund varies by region/commodity.
MAUND_AMBIGUOUS: Final[bool] = True

DEVANAGARI_DIGITS: Final[dict[str, str]] = {
    "०": "0",
    "१": "1",
    "२": "2",
    "३": "3",
    "४": "4",
    "५": "5",
    "६": "6",
    "७": "7",
    "८": "8",
    "९": "9",
}
_DIGIT_TRANSLATION: Final = str.maketrans(DEVANAGARI_DIGITS)

NUMBER_WORDS: Final[dict[str, int]] = {
    # Marathi
    "एक": 1,
    "दोन": 2,
    "तीन": 3,
    "चार": 4,
    "पाच": 5,
    "सहा": 6,
    "सात": 7,
    "आठ": 8,
    "नऊ": 9,
    "दहा": 10,
    # Hindi
    "दो": 2,
    "पांच": 5,
    "छह": 6,
    "नौ": 9,
    "दस": 10,
}

UNIT_ALIASES: Final[dict[str, str]] = {
    "kg": "kg",
    "kgs": "kg",
    "किलो": "kg",
    "किलोग्राम": "kg",
    "kilo": "kg",
    "quintal": "quintal",
    "quintals": "quintal",
    "क्विंटल": "quintal",
    "tonne": "tonne",
    "tonnes": "tonne",
    "ton": "tonne",
    "tons": "tonne",
    "टन": "tonne",
    "crate": "crate",
    "crates": "crate",
    "क्रेट": "crate",
    "peti": "crate",
    "petis": "crate",
    "पेटी": "crate",
    "maund": "maund",
    "maunds": "maund",
    "मण": "maund",
}

_UNIT_TO_KG: Final[dict[str, float]] = {
    "kg": KG,
    "quintal": QUINTAL,
    "tonne": TONNE,
    "crate": CRATE_KG,
    "maund": MAUND_KG,
}

_NUMBER_RE: Final = re.compile(r"(?<![\d.])\d+(?:\.\d+)?(?![\d.])")
# Devanagari combining marks (U+0900-U+097F) are not \w, so include them explicitly
# to keep words like "क्विंटल" as a single token.
_WORD_PATTERN: Final = r"(?:[^\W\d_]|[\u0900-\u097f])+"
_TOKEN_RE: Final = re.compile(_WORD_PATTERN, re.UNICODE)
# Keep numbers too, so a quantity can be anchored to a nearby unit:
# "2026-12-01: 500 kg" must yield 500 kg, not the date's year.
_QUANTITY_TOKEN_RE: Final = re.compile(
    r"(?<![\d.])\d+(?:\.\d+)?(?![\d.])|" + _TOKEN_RE.pattern + r"|[^\s]",
    re.UNICODE,
)
# ASCII thousands separators only: "1,000" -> "1000" and "12,500.50" -> "12500.50".
# A comma outside the \d{1,3}(,\d{3})+ pattern (e.g. a decimal comma) is left alone.
_THOUSANDS_RE: Final = re.compile(r"\d{1,3}(?:,\d{3})+(?![\d,])")


@dataclass(frozen=True)
class Quantity:
    """A parsed quantity.

    ``kg`` is ``None`` unless a recognised unit was found. Callers must treat
    ``None`` as unusable and ask the user a clarification question instead of
    silently assuming kilograms.
    """

    value: float
    unit: str
    kg: float | None
    raw: str
    ambiguous: bool = False
    note: str = ""


def normalize_digits(text: str) -> str:
    """Convert Devanagari digits (०-९) to ASCII digits (0-9)."""
    return text.translate(_DIGIT_TRANSLATION)


def _normalize_thousands(text: str) -> str:
    """Remove ASCII thousands separators while leaving decimal commas intact."""
    return _THOUSANDS_RE.sub(lambda match: match.group().replace(",", ""), text)


def to_kg(value: float, unit: str) -> float:
    """Convert a value in a known unit to kg; raise ValueError for unknown units."""
    canonical = UNIT_ALIASES.get(unit.strip().lower())
    if canonical is None or canonical not in _UNIT_TO_KG:
        raise ValueError(f"Unknown unit: {unit!r}")
    return round(value * _UNIT_TO_KG[canonical], 3)


def _candidate_value(token: str) -> float | None:
    """Read a numeric token or a Marathi/Hindi number word as a float."""
    if _NUMBER_RE.fullmatch(token):
        return float(token)
    word_value = NUMBER_WORDS.get(token)
    return None if word_value is None else float(word_value)


def _make_quantity(value: float, canonical: str, raw: str) -> Quantity:
    if canonical == "maund":
        return Quantity(
            value=value,
            unit=canonical,
            kg=to_kg(value, canonical),
            raw=raw,
            ambiguous=MAUND_AMBIGUOUS,
            note="maund varies by region; assumed 40 kg",
        )
    return Quantity(value=value, unit=canonical, kg=to_kg(value, canonical), raw=raw)


def parse_quantity(text: str) -> Quantity | None:
    """Parse a quantity like "500 kg", "५०० किलो" or "3 crates".

    ``kg`` is ``None`` unless a recognised unit was found; that result is
    ambiguous and callers must ask the user a clarification question instead of
    guessing kilograms. The number is anchored to a recognised unit within two
    tokens on either side, so "2026-12-01: 500 kg" yields 500 kg, not 2026 kg.
    Digits with ASCII thousands separators are normalised first ("1,000 kg").
    """
    raw = text.strip()
    if not raw:
        return None

    normalized = _normalize_thousands(normalize_digits(raw))
    tokens = _QUANTITY_TOKEN_RE.findall(normalized)
    candidates = [
        (index, number)
        for index, token in enumerate(tokens)
        if (number := _candidate_value(token)) is not None
    ]
    if not candidates:
        return None

    for index, value in candidates:
        for neighbour in range(max(0, index - 2), min(len(tokens), index + 3)):
            if neighbour == index:
                continue
            canonical = UNIT_ALIASES.get(tokens[neighbour].lower())
            if canonical is not None:
                return _make_quantity(value, canonical, raw)

    first_value = candidates[0][1]
    return Quantity(
        value=first_value,
        unit="unknown",
        kg=None,
        raw=raw,
        ambiguous=True,
        note="unit missing",
    )
