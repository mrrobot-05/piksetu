"""Pure, deterministic date parsing for Marathi, Hindi and English text."""

import re
from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.units import normalize_digits

_WEEKDAYS: dict[str, dict[str, int]] = {
    "mr": {
        "सोमवार": 0,
        "मंगळवार": 1,
        "बुधवार": 2,
        "गुरुवार": 3,
        "शुक्रवार": 4,
        "शनिवार": 5,
        "रविवार": 6,
    },
    "hi": {
        "सोमवार": 0,
        "मंगलवार": 1,
        "मंगळवार": 1,
        "बुधवार": 2,
        "गुरुवार": 3,
        "शुक्रवार": 4,
        "शनिवार": 5,
        "रविवार": 6,
    },
    "en": {
        "monday": 0,
        "tuesday": 1,
        "wednesday": 2,
        "thursday": 3,
        "friday": 4,
        "saturday": 5,
        "sunday": 6,
    },
}

# term -> (offset in days or None for ambiguous, special marker)
_RELATIVE: dict[str, list[tuple[str, int | None, str]]] = {
    "mr": [
        ("आज", 0, ""),
        ("उद्या", 1, ""),
        ("परवा", 2, ""),
        ("काल", -1, "explicit_past"),
    ],
    "hi": [
        ("आज", 0, ""),
        ("कल", None, "kal_ambiguous"),
        ("परसों", None, "parso_ambiguous"),
    ],
    "en": [
        ("day after tomorrow", 2, ""),
        ("tomorrow", 1, ""),
        ("today", 0, ""),
        ("yesterday", -1, "explicit_past"),
    ],
}

_KAL_REASON = "Hindi 'कल' can mean tomorrow or yesterday; ask which one is meant"
_PARSO_REASON = "Hindi 'परसों' can mean +2 or -2 days; ask for direction (आगे/पहले)"


@dataclass(frozen=True)
class ParsedDate:
    value: date | None
    raw: str
    ambiguous: bool
    reason: str


def _contains(term: str, lowered_text: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", lowered_text) is not None


def _finish(value: date, raw: str, today: date, explicit_past: bool) -> ParsedDate:
    if value < today and not explicit_past:
        return ParsedDate(
            value=value,
            raw=raw,
            ambiguous=True,
            reason="date is in the past; confirm the intended date",
        )
    return ParsedDate(value=value, raw=raw, ambiguous=False, reason="")


def _relative_entries(language: str) -> list[tuple[str, int | None, str]]:
    ordered = list(_RELATIVE.get(language, []))
    for lang, entries in _RELATIVE.items():
        if lang != language:
            ordered.extend(entries)
    return sorted(ordered, key=lambda item: len(item[0]), reverse=True)


def _weekday_entries(language: str) -> list[tuple[str, int]]:
    ordered = list(_WEEKDAYS.get(language, {}).items())
    for lang, entries in _WEEKDAYS.items():
        if lang != language:
            ordered.extend(entries.items())
    return sorted(ordered, key=lambda item: len(item[0]), reverse=True)


def parse_date(text: str, today: date, language: str = "en") -> ParsedDate | None:
    """Parse a date expression relative to ``today``.

    Returns ``None`` when no date expression is present. Ambiguous expressions
    keep ``value=None`` and explain the ambiguity in ``reason``.
    """
    raw = text.strip()
    if not raw:
        return None

    normalized = normalize_digits(raw)
    lower = normalized.lower()

    # Hindi "परसों" is ambiguous unless an explicit direction is present.
    if _contains("परसों", lower):
        if _contains("आगे", lower) or _contains("बाद", lower):
            return _finish(today + timedelta(days=2), raw, today, False)
        if _contains("पहले", lower) or _contains("पीछे", lower):
            return _finish(today - timedelta(days=2), raw, today, False)

    for term, offset, marker in _relative_entries(language):
        if not _contains(term, lower):
            continue
        if marker == "kal_ambiguous":
            return ParsedDate(None, raw, True, _KAL_REASON)
        if marker == "parso_ambiguous":
            return ParsedDate(None, raw, True, _PARSO_REASON)
        assert offset is not None
        return _finish(
            today + timedelta(days=offset),
            raw,
            today,
            explicit_past=(marker == "explicit_past"),
        )

    for term, weekday in _weekday_entries(language):
        if _contains(term, lower):
            days_ahead = (weekday - today.weekday()) % 7 or 7
            return _finish(today + timedelta(days=days_ahead), raw, today, False)

    iso_match = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", normalized)
    if iso_match:
        try:
            value = date(int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)))
        except ValueError:
            return None
        return _finish(value, raw, today, False)

    dmy_match = re.search(r"\b(\d{1,2})([/.\-])(\d{1,2})\2(\d{4})\b", normalized)
    if dmy_match:
        try:
            value = date(int(dmy_match.group(4)), int(dmy_match.group(3)), int(dmy_match.group(1)))
        except ValueError:
            return None
        return _finish(value, raw, today, False)

    return None
