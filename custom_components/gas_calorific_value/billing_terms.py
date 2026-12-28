"""Independent, dated billing terms; legacy work-price tariffs stay intact."""

from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Mapping

from .tariffs import TariffError, _date

MAX_BILLING_TERMS = 60
PRICE_BASES = ("gross", "net")
BASE_PERIODS = ("day", "month", "year")


def _amount(raw, field, maximum):
    value = raw.get(field)
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise TariffError(field, "invalid_billing_amount")
    value = str(value).strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6})?", value):
        raise TariffError(field, "invalid_billing_amount")
    amount = Decimal(value)
    if amount > maximum:
        raise TariffError(field, "invalid_billing_amount")
    return amount


@dataclass(frozen=True)
class BillingTerms:
    valid_from: date
    valid_until: date | None
    work_price_basis: str
    base_price: Decimal
    base_period: str
    base_price_basis: str
    vat_percent: Decimal

    @classmethod
    def parse(cls, raw: Mapping) -> BillingTerms:
        if not isinstance(raw, Mapping):
            raise TariffError("base", "invalid_billing_terms")
        first = _date(raw.get("valid_from"), "valid_from")
        last = (
            _date(raw["valid_until"], "valid_until") if raw.get("valid_until") else None
        )
        if last is not None and last < first:
            raise TariffError("valid_until", "invalid_date_range")
        for field in ("work_price_basis", "base_price_basis"):
            if raw.get(field) not in PRICE_BASES:
                raise TariffError(field, "invalid_price_basis")
        if raw.get("base_period") not in BASE_PERIODS:
            raise TariffError("base_period", "invalid_base_period")
        return cls(
            first,
            last,
            raw["work_price_basis"],
            _amount(raw, "base_price", Decimal("999999.999999")),
            raw["base_period"],
            raw["base_price_basis"],
            _amount(raw, "vat_percent", Decimal(100)),
        )

    def as_dict(self):
        return {
            "valid_from": self.valid_from.isoformat(),
            "valid_until": self.valid_until.isoformat() if self.valid_until else None,
            "work_price_basis": self.work_price_basis,
            "base_price": format(self.base_price, "f"),
            "base_period": self.base_period,
            "base_price_basis": self.base_price_basis,
            "vat_percent": format(self.vat_percent, "f"),
        }


class BillingTermsBook:
    """Immutable schedule; no default price basis, tax, or base charge."""

    def __init__(self, rows=()):
        if not isinstance(rows, (list, tuple)) or len(rows) > MAX_BILLING_TERMS:
            raise TariffError("base", "invalid_billing_terms")
        self.terms = tuple(
            sorted(
                (BillingTerms.parse(row) for row in rows), key=lambda t: t.valid_from
            )
        )
        for first, second in zip(self.terms, self.terms[1:], strict=False):
            if first.valid_until is None or first.valid_until >= second.valid_from:
                raise TariffError("base", "overlapping_billing_terms")
        self.starts = tuple(t.valid_from for t in self.terms)

    def at(self, day: date) -> BillingTerms | None:
        index = bisect_right(self.starts, day) - 1
        if index < 0:
            return None
        term = self.terms[index]
        return term if term.valid_until is None or day <= term.valid_until else None

    def as_list(self):
        return [term.as_dict() for term in self.terms]

    def with_term(self, term, index=None, close_previous=False):
        rows = self.as_list()
        if index is not None:
            rows.pop(index)
        elif close_previous:
            for i, existing in enumerate(self.terms):
                if (
                    existing.valid_until is None
                    and existing.valid_from < term.valid_from
                ):
                    rows[i]["valid_until"] = (
                        term.valid_from - timedelta(days=1)
                    ).isoformat()
        rows.append(term.as_dict())
        return BillingTermsBook(rows)
