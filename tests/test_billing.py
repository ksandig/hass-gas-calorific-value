"""Dated net/gross billing previews independent of legacy sensor costs."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.gas_calorific_value.billing import analyze_billing
from custom_components.gas_calorific_value.billing_terms import (
    MAX_BILLING_TERMS,
    BillingTerms,
    BillingTermsBook,
)
from custom_components.gas_calorific_value.energy import HOUR, convert
from custom_components.gas_calorific_value.invoice import (
    Invoice,
    InvoiceError,
    compare_invoice,
)
from custom_components.gas_calorific_value.models import Snapshot
from custom_components.gas_calorific_value.tariffs import TariffBook, TariffError

DAY = date(2026, 1, 1)


def _terms(start="2026-01-01", end=None, **changes):
    return {
        "valid_from": start,
        "valid_until": end,
        "work_price_basis": "net",
        "base_price": "31",
        "base_period": "month",
        "base_price_basis": "gross",
        "vat_percent": "19",
        **changes,
    }


def _ledger(first, last, timezone=UTC):
    start = int(datetime.combine(first, datetime.min.time(), timezone).timestamp())
    end = int(
        datetime.combine(
            last + timedelta(days=1), datetime.min.time(), timezone
        ).timestamp()
    )
    samples = {
        stamp: (stamp - start) // HOUR + 100 for stamp in range(start - HOUR, end, HOUR)
    }
    quality = {}
    totals, _ = convert(
        samples,
        [(start - HOUR, 1, 10)],
        Snapshot(10, None, "manual", None, {}),
        timezone,
        quality,
    )
    return samples, totals, quality


def _tariffs(*rows):
    return TariffBook(rows or [{"valid_from": "2025-01-01", "price_per_kwh": "0.1"}])


def _bill(first, last, terms=None, tariffs=None, ledger=None, now=None, timezone=UTC):
    return analyze_billing(
        *(_ledger(first, last, timezone) if ledger is None else ledger),
        first,
        last,
        now
        or datetime.combine(last + timedelta(days=2), datetime.min.time(), timezone),
        timezone,
        tariffs if tariffs is not None else _tariffs(),
        terms,
        "EUR",
    )


def test_known_monthly_base_and_explicit_gross_price():
    result = _bill(DAY, DAY, BillingTermsBook([_terms(work_price_basis="gross")]))
    assert result["gross"]["work"] == 24
    assert result["gross"]["base"] == 1
    assert result["gross"]["total"] == 25
    assert result["net"]["total"] == 21.008403
    assert result["vat"]["total"] == 3.991597
    assert not result["partial"]
    assert result["period"]["cost"] == 24  # Stable raw sensor convention.
    assert result["work_tariffs"][0]["price_per_kwh"] == "0.1"


def test_midperiod_tax_basis_and_work_price_changes():
    terms = BillingTermsBook(
        [
            _terms(
                end="2026-01-01",
                base_price=2,
                base_period="day",
                base_price_basis="net",
                vat_percent=10,
            ),
            _terms(
                "2026-01-02",
                work_price_basis="gross",
                base_price=3,
                base_period="day",
                vat_percent=20,
            ),
        ]
    )
    tariffs = _tariffs(
        {
            "valid_from": "2026-01-01",
            "valid_until": "2026-01-01",
            "price_per_kwh": "0.1",
        },
        {"valid_from": "2026-01-02", "price_per_kwh": "0.2"},
    )
    result = _bill(DAY, DAY + timedelta(days=1), terms, tariffs)
    assert result["net"]["work"] == 64
    assert result["gross"]["work"] == 74.4
    assert result["net"]["base"] == 4.5
    assert result["gross"]["base"] == 5.2
    assert result["gross"]["total"] == 79.6
    assert result["vat"]["total"] == 11.1
    assert len(result["segments"]) == len(result["work_tariffs"]) == 2


@pytest.mark.parametrize(
    ("first", "last", "period", "base"),
    [
        (date(2024, 2, 1), date(2024, 2, 29), "month", 29),
        (date(2026, 2, 1), date(2026, 2, 28), "month", 28),
        (date(2024, 1, 1), date(2024, 12, 31), "year", 366),
        (date(2026, 1, 1), date(2026, 12, 31), "year", 365),
    ],
)
def test_calendar_month_and_year(first, last, period, base):
    terms = BillingTermsBook(
        [_terms("2024-01-01", base_period=period, base_price=base, vat_percent=0)]
    )
    result = _bill(first, last, terms, ledger=({}, {}, {}))
    assert result["gross"]["base"] == base
    assert result["gross"]["work"] is result["gross"]["total"] is None
    assert result["gross"]["known_total"] == base
    assert result["partial"]


@pytest.mark.parametrize(
    ("day", "hours"), [(date(2026, 3, 29), 23), (date(2026, 10, 25), 25)]
)
def test_dst_daily_charge(day, hours):
    zone = ZoneInfo("Europe/Berlin")
    terms = BillingTermsBook([_terms(base_period="day", base_price=10, vat_percent=0)])
    result = _bill(day, day, terms, timezone=zone)
    assert result["gross"]["base"] == 10
    assert result["gross"]["work"] == hours
    assert result["gross"]["total"] == 10 + hours


def test_current_day_fraction_and_zero_base():
    terms = BillingTermsBook([_terms(base_period="day", base_price=10, vat_percent=0)])
    result = _bill(DAY, DAY, terms, now=datetime(2026, 1, 1, 12, 30, tzinfo=UTC))
    assert result["period"]["ongoing"]
    assert result["gross"]["base"] == 5
    assert result["gross"]["total"] == 17
    result = _bill(DAY, DAY, BillingTermsBook([_terms(base_price=0, vat_percent=0)]))
    assert result["gross"]["base"] == 0
    assert result["gross"]["total"] == 24


def test_missing_terms_prices_and_estimated_data():
    last = DAY + timedelta(days=1)
    result = _bill(DAY, last)
    assert result["period"]["cost"] == 48
    assert result["gross"]["total"] is None
    assert result["gross"]["known_total"] is None
    assert not result["billing_terms_configured"]
    terms = BillingTermsBook([_terms(end="2026-01-01", vat_percent=0)])
    result = _bill(DAY, last, terms)
    assert result["gross"]["known_total"] == 25
    assert result["gross"]["total"] is None
    assert result["terms_seconds"] == 86400
    ledger = _ledger(DAY, last)
    ledger[2][min(ledger[1]) + HOUR] = {"estimated"}
    tariffs = _tariffs(
        {
            "valid_from": "2026-01-01",
            "valid_until": "2026-01-01",
            "price_per_kwh": "0.1",
        }
    )
    result = _bill(
        DAY, last, BillingTermsBook([_terms(vat_percent=0)]), tariffs, ledger
    )
    assert result["estimated"]
    assert result["gross"]["base"] == 2
    assert result["gross"]["known_work"] == 24
    assert result["gross"]["known_total"] == 26
    assert result["gross"]["total"] is None


def test_terms_validation_and_edit():
    book = BillingTermsBook([_terms()])
    term = BillingTerms.parse(_terms("2027-01-01", base_price="12,5"))
    with pytest.raises(TariffError, match="overlapping_billing_terms"):
        book.with_term(term)
    updated = book.with_term(term, close_previous=True)
    assert updated.terms[0].valid_until == date(2026, 12, 31)
    assert book.terms[0].valid_until is None
    assert updated.at(date(2027, 1, 1)).base_price == 12.5
    assert updated.at(date(2025, 12, 31)) is None
    assert BillingTermsBook([_terms(end="2026-01-01")]).at(date(2026, 1, 2)) is None
    assert updated.with_term(term, index=1).as_list() == updated.as_list()


@pytest.mark.parametrize(
    "raw",
    [
        None,
        [_terms()] * (MAX_BILLING_TERMS + 1),
        [None],
        [_terms(end="2025-01-01")],
        [_terms(base_price=-1)],
        [_terms(base_price=True)],
        [_terms(base_period="week")],
        [_terms(work_price_basis="unknown")],
        [_terms(vat_percent=101)],
        [_terms(base_price="NaN")],
        [_terms(vat_percent=None)],
    ],
)
def test_invalid_terms(raw):
    with pytest.raises(TariffError):
        BillingTermsBook(raw)


def test_invoice_monetary_comparison_and_currency():
    ledger = _ledger(DAY, DAY)
    raw = {
        "from": DAY.isoformat(),
        "to": DAY.isoformat(),
        "amounts": {
            "currency": "EUR",
            "gross": {"work": 24, "base": 1},
            "net": {"total": 21},
        },
    }
    terms = BillingTermsBook([_terms(work_price_basis="gross")])
    result = compare_invoice(
        *ledger,
        Invoice.parse(raw),
        datetime(2026, 1, 3, tzinfo=UTC),
        UTC,
        _tariffs(),
        terms,
        "EUR",
    )
    gross = result["amount_comparison"]["gross"]
    assert gross["total"]["invoice_source"] == "components"
    assert gross["total"]["difference"] == 0
    assert result["amount_comparison"]["net"]["total"]["difference"] == 0.008403
    raw["amounts"]["currency"] = "USD"
    result = compare_invoice(
        *ledger,
        Invoice.parse(raw),
        datetime(2026, 1, 3, tzinfo=UTC),
        UTC,
        _tariffs(),
        terms,
        "EUR",
    )
    assert (
        result["amount_comparison"]["gross"]["total"]["status"] == "currency_mismatch"
    )
    assert result["amount_comparison"]["gross"]["total"]["difference"] is None
    raw["amounts"]["currency"] = "EUR"
    result = compare_invoice(
        *ledger,
        Invoice.parse(raw),
        datetime(2026, 1, 1, 12, tzinfo=UTC),
        UTC,
        _tariffs(),
        terms,
        "EUR",
    )
    assert (
        result["amount_comparison"]["gross"]["total"]["status"]
        == "incomplete_measurement"
    )
    assert result["amount_comparison"]["gross"]["total"]["difference"] is None


@pytest.mark.parametrize(
    "amounts",
    [
        {"currency": "eur"},
        {"currency": "EUR", "gross": {"total": -1}},
        {"currency": "EUR", "gross": {"credit": 1}},
        {"currency": "EUR", "net": []},
    ],
)
def test_invalid_invoice_amounts(amounts):
    with pytest.raises(InvoiceError):
        Invoice.parse({"from": "2026-01-01", "to": "2026-01-01", "amounts": amounts})
