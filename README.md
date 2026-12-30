# Gas Calorific Value

[Deutsch](README.de.md) · [Technical documentation](docs/technical.md)

<img src="custom_components/gas_calorific_value/brand/icon.png" width="100" alt="Gas Calorific Value icon">

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/default/pull/17460)
[![Tests](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/ci.yml/badge.svg)](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/ci.yml)
[![HACS validation](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hacs.yml/badge.svg)](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hacs.yml)
[![Hassfest](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hassfest.yml/badge.svg)](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hassfest.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Automatically retrieve monthly gas calorific values, convert your existing gas meter's volume into energy and track consumption costs in Home Assistant.

**Available in the HACS default catalog.** Search for **Gas Calorific Value** in HACS — no custom repository required.

## 🔥 NEW in v0.6.0 — Gas analysis dashboard

**See your accrued gas costs before the supplier bill arrives.**

The bundled analysis dashboard offers three views:

- **Consumption & costs:** flexible dates, comparisons, charts and accrued costs including base charges and VAT.
- **Invoice comparison:** reported bill values, meter sections and deviations from your measurements.
- **Data quality:** measurement and pricing coverage, estimates and negative meter transitions.

![Gas analysis – consumption and accrued costs](docs/assets/analysis-costs.webp)

| Consumption chart | Invoice comparison | Data quality |
| --- | --- | --- |
| [![Consumption chart](docs/assets/analysis-chart.png)](docs/assets/analysis-chart.png) | [![Invoice comparison](docs/assets/analysis-invoice-result.webp)](docs/assets/analysis-invoice-result.webp) | [![Data quality](docs/assets/analysis-quality.webp)](docs/assets/analysis-quality.webp) |

[**Set up the analysis dashboard and see all screenshots**](docs/analysis-dashboard.md) · [Dashboard YAML](examples/analysis-dashboard.yaml)

No additional HACS frontend extension required. Local CSV/JSON exports. Accrued costs are not a forecast or a binding supplier bill.

## Features

- Monthly calorific values, volume correction factor and data-quality sensors.
- Optional energy conversion from an existing m³ meter, with historical updates.
- Editable historical and future tariffs with automatic cost recalculation.
- Eight consumption periods for dashboards; multiple independent installations.
- German and English configuration. No additional service account.
- Optional analysis dashboard with flexible date ranges, accrued costs, invoice comparison, data quality and local CSV/JSON exports.

## Gas meter card for your everyday dashboard

<img src="docs/assets/dashboard-compact.webp" width="360" alt="Gas meter with period selector, consumption, costs and conversion factors">

Retro meter register, day/week/month/year selection, current and previous periods, and conversion details. Optional battery and meter controls shown are hardware-specific.

[**Compact gas meter card (German YAML)**](examples/dashboard-compact-de.yaml) · [Setup, helper and optional controls](docs/dashboard.md) · [Alternative with eight period cards](examples/dashboard-full-de.yaml)

This example card uses Mushroom and card-mod; the analysis dashboard does not.

## Supported network operators

Automatic sources currently cover Germany. Manual mode is available worldwide.

| Operator | Configuration |
| --- | --- |
| [inetz GmbH](https://www.inetz.de/messwesen/brennwerte/) | Metering location (MeLo) |
| [MITNETZ GAS](https://www.mitnetz-gas.de/netzanschluss/netznutzung/Gasbeschaffenheit-Brennwertermittlung) | Market location (MaLo), matched locally |
| [Mainzer Netze](https://www.mainzer-netze.de/erdgas/netzzugang/brennwerte) | Calorific value district (see area mapping) |
| [Netz Leipzig](https://www.netz-leipzig.de/downloads/netznutzung/) | Calorific value district (see street directory) |
| [wesernetz](https://www.wesernetz.de/fuer-partner/energielieferanten/gasnetz/strukturdaten-bremen-bremerhaven-stuhr-weyhe-tedinghausen) | Calorific value district |
| [SWM Magdeburg](https://www.sw-magdeburg.de/gasnetz/gasbeschaffenheit) | Calorific value district |
| [Stadtwerke Stade](https://www.stadtwerke-stade.de/netzinformationen/netzdaten) | No identifier |
| [Stadtwerke Eichstätt](https://www.stadtwerke-eichstaett.de/netze/gasnetz/gasabrechnung/) | No identifier |
| [Stadtwerke Bad Salzuflen](https://www.stwbs.de/netze-und-netzanschluss/gasnetz/abrechnungsbrennwerte) | No identifier |
| [Bonn-Netz](https://www.bonn-netz.de/unser-netz/netzengelte-gas) | Calorific value district |
| [Stadtwerke Neuss](https://www.stadtwerke-neuss.de/netz/gas) | Calorific value district |
| [SWE Erfurt Netz](https://www.swe-netz.de/pb/netz/startseite/netzzugang/gasbeschaffenheit) | Calorific value district |
| [Energienetze Mittelrhein](https://www.energienetze-mittelrhein.de/erdgasnetz/brennwertberechnung/) | Calorific value district number (see operator mapping table) |
| [Netze BW](https://www.netze-bw.de/unternehmen/veroeffentlichungen/gasbrennwert-auskunft) | Supply address (postal code, city, street, house number) |
| Manual | User-entered calorific value |

**Missing your network operator?** [Request a new provider (English)](https://github.com/ksandig/hass-gas-calorific-value/issues/new?template=provider.yml) · [Deutsch](https://github.com/ksandig/hass-gas-calorific-value/issues/new?template=provider-de.yml). Network operators are not the same as gas suppliers. Please share only public sources, not customer data.

## Installation

Requires Home Assistant **2025.8.0 or newer** and HACS.

1. Open HACS and search for **Gas Calorific Value** (category: Integration), or open the listing using the button below.
2. Download the latest stable release.
3. Restart Home Assistant.
4. Open **Settings → Devices & services → Add integration** and select **Gas Calorific Value**.

[![Open Gas Calorific Value in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ksandig&repository=hass-gas-calorific-value&category=integration)

[Setup and configuration](docs/technical.md) · [Compact gas meter card](examples/dashboard-compact-de.yaml) · [Dashboard instructions](docs/dashboard.md) · [Changelog](CHANGELOG.md)

[Troubleshooting and removal](docs/technical.md#troubleshooting-and-removal) · [Contribute a provider](CONTRIBUTING.md).

Values and costs are estimates, not a supplier bill. The existing meter and its statistics are never modified. Independent project, not affiliated with any network operator or Home Assistant.
