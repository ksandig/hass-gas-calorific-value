"""Local-date tariff model and derived hourly consumption costs."""

from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Mapping

HOUR = 3600


class TariffError(ValueError):
    """Validation error with a translation key and affected field."""

    def __init__(self, field: str, reason: str) -> None:
        super().__init__(reason)
        self.field = field
        self.reason = reason


def _date(value, field):
    try:
        if not isinstance(value, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value
        ):
            raise ValueError
        return date.fromisoformat(value)
    except ValueError:
        raise TariffError(field, "invalid_date") from None


@dataclass(frozen=True)
class Tariff:
    valid_from: date
    valid_until: date | None
    price_per_kwh: Decimal
    description: str = ""

    @classmethod
    def parse(cls, raw: Mapping) -> Tariff:
        if not isinstance(raw, Mapping):
            raise TariffError("base", "invalid_tariff")
        start = _date(raw.get("valid_from"), "valid_from")
        end = (
            _date(raw["valid_until"], "valid_until") if raw.get("valid_until") else None
        )
        if end is not None and end < start:
            raise TariffError("valid_until", "invalid_date_range")
        price = str(raw.get("price_per_kwh", "")).strip().replace(",", ".")
        if not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6})?", price):
            raise TariffError("price_per_kwh", "invalid_price")
        desc = raw.get("description", "")
        if not isinstance(desc, str) or len(desc.strip()) > 100:
            raise TariffError("description", "invalid_description")
        return cls(start, end, Decimal(price), desc.strip())

    def as_dict(self):
        return {
            "valid_from": self.valid_from.isoformat(),
            "valid_until": self.valid_until.isoformat() if self.valid_until else None,
            "price_per_kwh": format(self.price_per_kwh, "f"),
            "description": self.description,
        }


class TariffBook:
    def __init__(self, tariffs=()):
        self.tariffs = sorted(
            (Tariff.parse(raw) for raw in tariffs), key=lambda t: t.valid_from
        )
        for first, second in zip(self.tariffs, self.tariffs[1:], strict=False):
            if first.valid_until is None or first.valid_until >= second.valid_from:
                raise TariffError("base", "overlapping_tariffs")
        self.starts = [t.valid_from for t in self.tariffs]

    def price(self, day: date) -> Decimal | None:
        index = bisect_right(self.starts, day) - 1
        if index < 0:
            return None
        tariff = self.tariffs[index]
        if (
            tariff.valid_until is not None and day > tariff.valid_until
        ) or not tariff.price_per_kwh:
            return None
        return tariff.price_per_kwh

    def next_change(self, day: date) -> tuple[date | None, Decimal | None]:
        boundaries = set(self.starts)
        boundaries.update(
            t.valid_until + timedelta(days=1)
            for t in self.tariffs
            if t.valid_until is not None and t.valid_until < date.max
        )
        current = self.price(day)
        for boundary in sorted(b for b in boundaries if b > day):
            next_price = self.price(boundary)
            if next_price != current:
                return boundary, next_price
        return None, None

    def as_list(self):
        return [t.as_dict() for t in self.tariffs]

    def with_tariff(
        self, tariff: Tariff, index: int | None = None, close_previous=False
    ):
        items = self.as_list()
        if index is not None:
            items.pop(index)
        elif close_previous:
            for i, existing in enumerate(self.tariffs):
                if (
                    existing.valid_until is None
                    and existing.valid_from < tariff.valid_from
                ):
                    items[i]["valid_until"] = (
                        tariff.valid_from - timedelta(days=1)
                    ).isoformat()
        items.append(tariff.as_dict())
        return TariffBook(items)


def hourly_costs(totals, quality, book: TariffBook, timezone):
    """Cost per UTC interval start, using local calendar dates.

    A rate of zero is explicitly unpriced. Missing/negative energy is never
    counted as zero cost. For non-hour-aligned local midnights, split the
    hourly energy proportionally and mark a changed-price interval estimated.
    """
    costs = {}
    estimated = set()
    previous = None
    for stamp, total in sorted(totals.items()):
        current = Decimal(str(total))
        if previous is None:
            previous = current
            continue
        energy = current - previous
        previous = current
        flags = quality.get(stamp, set())
        if flags & {"missing", "negative"} or energy < 0:
            costs[stamp] = None
            continue
        start = datetime.fromtimestamp(stamp, UTC).astimezone(timezone)
        finish = datetime.fromtimestamp(stamp + HOUR - 1, UTC).astimezone(timezone)
        first = book.price(start.date())
        last = book.price(finish.date())
        if first is None or last is None:
            costs[stamp] = None
            continue
        if first != last:
            midnight = datetime.combine(finish.date(), time.min, timezone).timestamp()
            fraction = Decimal(str(max(0, min(HOUR, midnight - stamp)))) / HOUR
            costs[stamp] = energy * (fraction * first + (1 - fraction) * last)
            estimated.add(stamp)
        else:
            costs[stamp] = energy * first
        if flags & {"estimated", "gap"}:
            estimated.add(stamp)
    return costs, estimated


def cost_summary(stamps, costs, estimated):
    """Strict total and known subtotal; no missing tariff silently costs zero."""
    values = [costs.get(stamp) for stamp in stamps]
    missing = sum(value is None for value in values)
    known = sum((value for value in values if value is not None), Decimal(0))
    return {
        "cost": float(round(known, 6)) if values and not missing else None,
        "known_cost": float(round(known, 6)) if len(values) > missing else None,
        "cost_estimated": any(stamp in estimated for stamp in stamps),
        "cost_partial": not values or bool(missing),
        "unknown_cost_hours": missing,
    }
