"""Exercise the bundled card in Chromium, using synthetic API results only."""

import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path

# Script is run directly by the frontend CI step, not collected by pytest.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from playwright.sync_api import sync_playwright  # noqa: E402

from custom_components.gas_calorific_value.billing_terms import (
    BillingTermsBook,  # noqa: E402
)
from custom_components.gas_calorific_value.data_quality import (
    analyze_quality,  # noqa: E402
)
from custom_components.gas_calorific_value.energy import convert  # noqa: E402
from custom_components.gas_calorific_value.invoice import (  # noqa: E402
    Invoice,
    compare_invoice,
)
from custom_components.gas_calorific_value.models import Snapshot  # noqa: E402
from custom_components.gas_calorific_value.series import analyze_series  # noqa: E402
from custom_components.gas_calorific_value.tariffs import TariffBook  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
JS = (
    ROOT / "custom_components/gas_calorific_value/frontend/analysis-card.js"
).read_text()
HTML = """<!doctype html><meta charset="utf-8"><style>body{margin:0;padding:16px;background:#f4f6f7;font-family:Arial}ha-card{display:block}</style><gas-calorific-analysis-card></gas-calorific-analysis-card><script type="module">
import '/analysis-card.js';const card=document.querySelector('gas-calorific-analysis-card'); card.setConfig({});window.calls=[];window.hass={language:'de',config:{time_zone:'UTC'},connection:{},user:{id:'demo'},callWS:async msg=>{calls.push(msg);if(window.failure)throw {code:window.failure};return window.fake[msg.type.split('/').pop()]}};card.hass=hass;</script>"""


def fixture():
    first, last = date(2026, 1, 1), date(2026, 3, 31)
    now = datetime(2026, 4, 1, tzinfo=UTC)
    start = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
    end = int(now.timestamp())
    samples = {t: i * 0.11 for i, t in enumerate(range(start - 3600, end, 3600))}
    samples[start + 3600] = 0
    quality = {}
    totals, _ = convert(
        samples,
        [(start - 3600, 1, 10)],
        Snapshot(10, None, "manual", None, {}),
        UTC,
        quality,
    )
    tariffs = TariffBook([{"valid_from": "2025-01-01", "price_per_kwh": "0.12"}])
    terms = BillingTermsBook(
        [
            {
                "valid_from": "2025-01-01",
                "work_price_basis": "gross",
                "base_price": "12",
                "base_period": "month",
                "base_price_basis": "gross",
                "vat_percent": "19",
            }
        ]
    )
    meta = {
        "entry_id": "demo",
        "status": "partial",
        "current_status": "partial",
        "stale": False,
        "calculated_at": now.isoformat(),
        "cutoff_ts": end,
        "available_from_ts": start,
        "available_until_ts": end,
        "timezone": "UTC",
        "cost_currency": "EUR",
    }
    reference = (date(2025, 1, 1), date(2025, 3, 31))
    s = analyze_series(
        samples,
        totals,
        quality,
        first,
        last,
        "month",
        reference,
        now,
        UTC,
        tariffs,
        terms,
        "EUR",
    )
    q = analyze_quality(
        samples, totals, quality, first, last, now, UTC, tariffs, terms, "EUR"
    )
    i = compare_invoice(
        samples,
        totals,
        quality,
        Invoice.parse(
            {
                "from": str(first),
                "to": str(last),
                "kwh": "2400",
                "m3": "250",
                "sections": [
                    {
                        "from": str(first),
                        "to": str(last),
                        "m3": "250",
                        "calorific_value": "10",
                        "correction_factor": "1",
                        "reading_type": "customer",
                    }
                ],
                "amounts": {
                    "currency": "EUR",
                    "gross": {"work": "295", "base": "36", "total": "331"},
                },
            }
        ),
        now,
        UTC,
        tariffs,
        terms,
        "EUR",
    )
    return {
        "entries": {
            "entries": [
                dict(
                    meta, title="Testdienst", provider_name="inetz GmbH", available=True
                ),
                dict(
                    meta,
                    entry_id="other",
                    title="Testdienst",
                    provider_name="MITNETZ GAS",
                    available=True,
                ),
            ]
        },
        "series": dict(meta, series=s),
        "quality": dict(meta, quality=q),
        "invoice": dict(meta, comparison=i),
    }


def run():
    with sync_playwright() as p:
        preview = ROOT / "frontend-preview"
        preview.mkdir(exist_ok=True)
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(
            viewport={"width": 1360, "height": 1000}, accept_downloads=True
        )
        page.clock.set_fixed_time(datetime(2026, 4, 1, 12, tzinfo=UTC))
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("window.fake=" + json.dumps(fixture()))
        page.route(
            "http://gcv.test/**",
            lambda r: r.fulfill(body=JS, content_type="text/javascript")
            if r.request.url.endswith(".js")
            else r.fulfill(body=HTML, content_type="text/html"),
        )
        page.goto("http://gcv.test/")
        card = page.locator("gas-calorific-analysis-card")
        page.get_by_role("button", name="Berechnen", exact=True).wait_for()
        page.get_by_label("Von", exact=True).fill("2026-01-01")
        page.get_by_label("Bis", exact=True).fill("2026-03-31")
        page.get_by_label("Vergleichszeitraum", exact=True).check()
        page.get_by_label("Vergleichszeitraum · Von", exact=True).fill("2025-01-01")
        page.get_by_label("Vergleichszeitraum · Bis", exact=True).fill("2025-03-31")
        page.get_by_role("button", name="Berechnen", exact=True).click()
        page.get_by_role("heading", name="Verbrauchsverlauf").wait_for()
        assert page.evaluate("calls.at(-1).comparison.from") == "2025-01-01"
        axes = card.locator(".chart-axis")
        assert axes.count() == 2
        assert (
            axes.nth(0).locator(".axis-tick").all_text_contents()
            == axes.nth(1).locator(".axis-tick").all_text_contents()
        )
        assert axes.nth(0).locator(".axis-tick").count() == 5
        assert "inetz GmbH" in str(
            page.get_by_role("combobox", name="Gasdienst", exact=True)
            .locator("option")
            .all_text_contents()
        )
        assert "MITNETZ GAS" in str(
            page.get_by_role("combobox", name="Gasdienst", exact=True)
            .locator("option")
            .all_text_contents()
        )
        assert card.locator(".bar").count() == 6
        assert card.locator(".bar.missing").count() == 3
        assert card.get_by_text("†", exact=False).count() > 0
        page.screenshot(path=preview / "overview.png", full_page=True)
        with page.expect_download() as dl:
            page.get_by_role("button", name="CSV exportieren").click()
        assert "known_m3" in Path(dl.value.path()).read_text(encoding="utf-8-sig")
        with page.expect_download() as dl:
            page.get_by_role("button", name="JSON exportieren").click()
        payload = json.loads(Path(dl.value.path()).read_text())
        assert "entry_id" not in payload and payload["schema_version"] == 1
        page.get_by_role("button", name="Rechnungsvergleich", exact=True).click()
        page.get_by_role("button", name="Gewählten Zeitraum übernehmen").click()
        page.get_by_role("textbox", name="Volumen (m³)", exact=True).fill("250")
        page.get_by_role("textbox", name="Energie (kWh)", exact=True).fill("2400")
        page.get_by_role("button", name="Abschnitt hinzufügen").click()
        page.get_by_label("Bis", exact=True).nth(1).fill("2026-01-31")
        page.get_by_role("button", name="Abschnitt hinzufügen").click()
        assert page.get_by_label("Von", exact=True).nth(2).input_value() == "2026-02-01"
        page.get_by_role("button", name="Berechnen", exact=True).click()
        page.get_by_role("heading", name="Berechnete Rechnungsreferenzen").wait_for()
        assert page.evaluate("calls.at(-1).invoice.m3") == "250"
        page.screenshot(path=preview / "invoice.png", full_page=True)
        page.get_by_role("button", name="Datenqualität", exact=True).click()
        page.get_by_role("button", name="Berechnen", exact=True).click()
        page.get_by_role("heading", name="Datenabdeckung").wait_for()
        assert page.get_by_role("heading", name="Negative Zählersprünge").count() == 1
        assert card.get_by_text("Messdatenstatus", exact=True).count() == 1
        page.screenshot(path=preview / "quality.png", full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("button", name="Verbrauch & Kosten", exact=True).click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=preview / "mobile.png", full_page=True)
        page.evaluate("window.failure='analysis_busy'")
        page.get_by_role("button", name="Berechnen", exact=True).click()
        page.get_by_text(
            "Analyse ausgelastet; bitte erneut versuchen.", exact=True
        ).wait_for()
        assert page.get_by_role("button", name="CSV exportieren").count() == 0
        page.evaluate(
            'window.failure=null;document.querySelector("gas-calorific-analysis-card").hass={...window.hass,language:"en"}'
        )
        page.get_by_role("button", name="Consumption & costs").wait_for()
        # Test the actual accessible name rather than a CSS or positional
        # selector; option captions must not leak into the field name.
        service = page.get_by_role("combobox", name="Gas service", exact=True)
        service.select_option("other")
        assert service.input_value() == "other"
        page.get_by_role("button", name="Invoice comparison", exact=True).click()
        assert (
            page.get_by_role("textbox", name="Volume (m³)", exact=True).input_value()
            == ""
        )
        assert not errors, errors
        browser.close()
        print(
            "Browser smoke: views, comparison, exports, invoice, quality, mobile, errors, service switch OK"
        )


if __name__ == "__main__":
    run()
