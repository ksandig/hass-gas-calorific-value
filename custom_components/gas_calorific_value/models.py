"""Provider-independent validation and monthly data model."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Mapping


def month_key(day: date, offset: int = 0) -> str:
    """Return YYYYMM for the calendar month plus offset."""
    year, month = divmod(day.year * 12 + day.month - 1 + offset, 12)
    return f"{year:04d}{month + 1:02d}"


def valid_month(month: object) -> bool:
    return isinstance(month, str) and bool(
        re.fullmatch(r"[1-9][0-9]{3}(0[1-9]|1[0-2])", month)
    )


def positive_number(
    value: object, *, minimum: float = 0.01, maximum: float = 100.0
) -> float:
    """Validate finite values; comma decimal is accepted for user input."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError("Invalid numeric value")
    try:
        number = float(
            value.strip().replace(",", ".") if isinstance(value, str) else value
        )
    except (ValueError, OverflowError):
        raise ValueError("Invalid numeric value") from None
    if not math.isfinite(number) or not minimum <= number <= maximum:
        raise ValueError("Invalid numeric value")
    return number


def calorific_value(value: object) -> float:
    """Broad sanity range for natural gas (not a regulatory limit)."""
    return positive_number(value, minimum=1, maximum=30)


def correction_factor(value: object) -> float:
    return positive_number(value, minimum=0.01, maximum=10)


def normalize_melo(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Invalid metering location")
    value = value.strip().upper()
    if not re.fullmatch(r"DE[A-Z0-9]{31}", value):
        raise ValueError("Invalid metering location")
    return value


def normalize_malo(value: str) -> str:
    """Preserve leading zeroes; check format, not a guessed checksum."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{11}", value.strip()):
        raise ValueError("Invalid market location")
    return value.strip()


@dataclass(frozen=True)
class Snapshot:
    """Current estimate basis; monthly values are orientation values."""

    value: float
    month: str | None
    status: str
    last_success: datetime | None
    history: Mapping[str, float]


def select_snapshot(
    history: Mapping[str, float],
    now: date,
    last_success: datetime | None,
    *,
    failed: bool = False,
    fallback: float | None = None,
) -> Snapshot | None:
    """Select latest completed month, keeping last known value on failure."""
    valid = {m: v for m, v in history.items() if m < month_key(now)}
    if valid:
        latest = max(valid)
        status = (
            "cached"
            if failed
            else ("provisional" if latest == month_key(now, -1) else "outdated")
        )
        return Snapshot(valid[latest], latest, status, last_success, dict(valid))
    if fallback is not None:
        return Snapshot(fallback, None, "manual_fallback", last_success, {})
    return None
