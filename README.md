# Gas Calorific Value

[Deutsch](README.de.md) · [Technical documentation](docs/technical.md)

<img src="custom_components/gas_calorific_value/brand/icon.png" width="100" alt="Gas Calorific Value icon">

[![Tests](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/ci.yml/badge.svg)](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/ci.yml)
[![HACS validation](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hacs.yml/badge.svg)](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hacs.yml)
[![Hassfest](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hassfest.yml/badge.svg)](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hassfest.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Automatically retrieve monthly gas calorific values, convert your existing gas meter's volume into energy and track consumption costs in Home Assistant.

**Available through HACS as a custom repository.** Not yet listed in the HACS default catalog.

## Features

- Monthly calorific values, volume correction factor and data-quality sensors.
- Optional energy conversion from an existing m³ meter, with historical updates.
- Editable historical and future tariffs with automatic cost recalculation.
- Eight consumption periods for dashboards; multiple independent installations.
- German and English configuration. No additional service account.
- Optional analysis dashboard with flexible date ranges, accrued costs, invoice comparison, data quality and local CSV/JSON exports.

## Dashboard

<img src="docs/assets/dashboard-example.webp" width="360" alt="Gas meter and consumption dashboard">

*Example dashboard (montage from production and test systems; optional meter controls are user-specific).*

**New in 0.6.0:** [Optional analysis dashboard — installation and usage](docs/analysis-dashboard.md). The existing dashboard remains unchanged.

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

[Request another network operator](https://github.com/ksandig/hass-gas-calorific-value/issues/new?template=provider.yml). Network operators are not the same as gas suppliers.

## Installation

Requires Home Assistant **2025.8.0 or newer** and HACS.

1. Add this repository to HACS using the button below (category: Integration).
2. Download Gas Calorific Value; choose the latest stable release when available.
3. Restart Home Assistant.
4. Open **Settings → Devices & services → Add integration** and select **Gas Calorific Value**.

[![Add to Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ksandig&repository=hass-gas-calorific-value&category=integration)

[Setup and configuration](docs/technical.md) · [Dashboard with gas meter and costs](examples/dashboard-full-de.yaml) · [Dashboard instructions](docs/dashboard.md) · [Changelog](CHANGELOG.md)

[Troubleshooting and removal](docs/technical.md#troubleshooting-and-removal) · [Contribute a provider](CONTRIBUTING.md).

Values and costs are estimates, not a supplier bill. The existing meter and its statistics are never modified. Independent project, not affiliated with any network operator or Home Assistant.
