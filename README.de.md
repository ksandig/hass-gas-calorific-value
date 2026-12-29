# Gas Calorific Value

[English](README.md) · [Technische Dokumentation](docs/technical.de.md)

<img src="custom_components/gas_calorific_value/brand/icon.png" width="100" alt="Gas Calorific Value Icon">

[![Tests](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/ci.yml/badge.svg)](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/ci.yml)
[![HACS-Validierung](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hacs.yml/badge.svg)](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hacs.yml)
[![Hassfest](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hassfest.yml/badge.svg)](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hassfest.yml)
[![Lizenz: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Monatliche Gasbrennwerte automatisch abrufen, Gasverbrauch in kWh umrechnen und Verbrauchskosten in Home Assistant anzeigen.

**Über HACS als benutzerdefiniertes Repository verfügbar.** Noch nicht im HACS-Standardkatalog enthalten.

## Funktionen

- Brennwert, Zustandszahl, Umrechnungsfaktor und Datenqualität.
- Optionale Energieumrechnung mit einem vorhandenen m³-Gaszähler und Historie.
- Historische und zukünftige Tarife bearbeiten, Kosten automatisch neu berechnen.
- Acht Verbrauchszeiträume fürs Dashboard; mehrere Lieferstellen unabhängig.
- Einrichtung auf Deutsch und Englisch, kein zusätzliches Benutzerkonto.
- Optionales Analyse-Dashboard mit freien Zeiträumen, aufgelaufenen Kosten, Rechnungsvergleich, Datenqualität und lokalem CSV-/JSON-Export.

## Dashboard

<img src="docs/assets/dashboard-example.webp" width="360" alt="Gas meter and consumption dashboard">

*Beispiel-Dashboard (Fotomontage aus Produktiv- und Testsystem; optionale Zähler-Bedienelemente sind individuell).*

**Neu in 0.6.0:** [Optionales Analyse-Dashboard — Installation und Bedienung](docs/analysis-dashboard.md). Das bestehende Dashboard bleibt unverändert.

## Unterstützte Netzbetreiber

Automatische Quellen derzeit für Deutschland. Der manuelle Modus ist weltweit nutzbar.

| Netzbetreiber | Einrichtung |
| --- | --- |
| [inetz GmbH](https://www.inetz.de/messwesen/brennwerte/) | Messlokation (MeLo) |
| [MITNETZ GAS](https://www.mitnetz-gas.de/netzanschluss/netznutzung/Gasbeschaffenheit-Brennwertermittlung) | Marktlokation (MaLo), Abgleich ausschließlich lokal |
| [Mainzer Netze](https://www.mainzer-netze.de/erdgas/netzzugang/brennwerte) | Brennwertbezirk (siehe Gebietszuordnung) |
| [Netz Leipzig](https://www.netz-leipzig.de/downloads/netznutzung/) | Brennwertbezirk (siehe Straßenverzeichnis) |
| [wesernetz](https://www.wesernetz.de/fuer-partner/energielieferanten/gasnetz/strukturdaten-bremen-bremerhaven-stuhr-weyhe-tedinghausen) | Brennwertbezirk |
| [SWM Magdeburg](https://www.sw-magdeburg.de/gasnetz/gasbeschaffenheit) | Brennwertbezirk |
| [Stadtwerke Stade](https://www.stadtwerke-stade.de/netzinformationen/netzdaten) | Keine Kennung |
| [Stadtwerke Eichstätt](https://www.stadtwerke-eichstaett.de/netze/gasnetz/gasabrechnung/) | Keine Kennung |
| [Stadtwerke Bad Salzuflen](https://www.stwbs.de/netze-und-netzanschluss/gasnetz/abrechnungsbrennwerte) | Keine Kennung |
| [Bonn-Netz](https://www.bonn-netz.de/unser-netz/netzengelte-gas) | Brennwertbezirk |
| [Stadtwerke Neuss](https://www.stadtwerke-neuss.de/netz/gas) | Brennwertbezirk |
| [SWE Erfurt Netz](https://www.swe-netz.de/pb/netz/startseite/netzzugang/gasbeschaffenheit) | Brennwertbezirk |
| [Energienetze Mittelrhein](https://www.energienetze-mittelrhein.de/erdgasnetz/brennwertberechnung/) | Brennwertbezirksnummer (siehe Zuordnungstabelle des Betreibers) |
| [Netze BW](https://www.netze-bw.de/unternehmen/veroeffentlichungen/gasbrennwert-auskunft) | Verbrauchsstellenadresse (PLZ, Ort, Straße, Hausnummer) |
| Manuell | Eigener Brennwert |

[Weiteren Netzbetreiber vorschlagen](https://github.com/ksandig/hass-gas-calorific-value/issues/new?template=provider.yml). Netzbetreiber und Gaslieferant sind nicht dasselbe.

## Installation

Voraussetzung: Home Assistant **2025.8.0 oder neuer** und HACS.

1. Das Repository über die Schaltfläche unten zu HACS hinzufügen (Kategorie: Integration).
2. Gas Calorific Value herunterladen; sofern verfügbar, das neueste stabile Release auswählen.
3. Home Assistant neu starten.
4. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** **Gas Calorific Value** auswählen.

[![Add to Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ksandig&repository=hass-gas-calorific-value&category=integration)

[Einrichtung und Details](docs/technical.de.md) · [Dashboard mit Gasuhr und Kosten](examples/dashboard-full-de.yaml) · [Dashboard-Anleitung](docs/dashboard.md) · [Änderungen](CHANGELOG.md)

[Fehlersuche und Deinstallation](docs/technical.de.md#fehlersuche-und-deinstallation) · [Netzbetreiber beitragen](CONTRIBUTING.md).

Die Werte dienen der Verbrauchsübersicht, nicht der Gasabrechnung. Bestehende Zähler und ihre Statistiken bleiben unverändert. Unabhängiges Projekt.
