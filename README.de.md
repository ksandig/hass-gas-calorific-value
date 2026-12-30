# Gas Calorific Value

[English](README.md) · [Technische Dokumentation](docs/technical.de.md)

<img src="custom_components/gas_calorific_value/brand/icon.png" width="100" alt="Gas Calorific Value Icon">

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/default/pull/17460)
[![Tests](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/ci.yml/badge.svg)](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/ci.yml)
[![HACS-Validierung](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hacs.yml/badge.svg)](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hacs.yml)
[![Hassfest](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hassfest.yml/badge.svg)](https://github.com/ksandig/hass-gas-calorific-value/actions/workflows/hassfest.yml)
[![Lizenz: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Monatliche Gasbrennwerte automatisch abrufen, Gasverbrauch in kWh umrechnen und Verbrauchskosten in Home Assistant anzeigen.

**Im HACS-Standardkatalog verfügbar.** Einfach in HACS nach **Gas Calorific Value** suchen — kein benutzerdefiniertes Repository erforderlich.

## 🔥 NEU in v0.6.0 — Gasanalyse-Dashboard

**Die aufgelaufenen Gaskosten kennen, noch bevor die Abrechnung im Briefkasten liegt.**

Das direkt mitgelieferte Analyse-Dashboard bietet drei Ansichten:

- **Verbrauch & Kosten:** freie Zeiträume, Vergleiche, Diagramme und aufgelaufene Kosten inklusive Grundpreis und MwSt.
- **Rechnungsvergleich:** Belegwerte, Zählerabschnitte und Abweichungen zur eigenen Messung.
- **Datenqualität:** Mess- und Preisabdeckung, Schätzwerte und negative Zählersprünge.

![Gasanalyse – Verbrauch und aufgelaufene Kosten](docs/assets/analysis-costs.webp)

| Verbrauchsverlauf | Rechnungsvergleich | Datenqualität |
| --- | --- | --- |
| [![Verbrauchsverlauf](docs/assets/analysis-chart.png)](docs/assets/analysis-chart.png) | [![Rechnungsvergleich](docs/assets/analysis-invoice-result.webp)](docs/assets/analysis-invoice-result.webp) | [![Datenqualität](docs/assets/analysis-quality.webp)](docs/assets/analysis-quality.webp) |

[**Analyse-Dashboard einrichten und alle Screenshots ansehen**](docs/analysis-dashboard.md) · [Dashboard-YAML](examples/analysis-dashboard.yaml)

Keine zusätzliche HACS-Frontend-Erweiterung erforderlich. CSV-/JSON-Export lokal. Die Kosten sind aufgelaufene Werte, keine Prognose oder verbindliche Rechnung.

## Funktionen

- Brennwert, Zustandszahl, Umrechnungsfaktor und Datenqualität.
- Optionale Energieumrechnung mit einem vorhandenen m³-Gaszähler und Historie.
- Historische und zukünftige Tarife bearbeiten, Kosten automatisch neu berechnen.
- Acht Verbrauchszeiträume fürs Dashboard; mehrere Lieferstellen unabhängig.
- Einrichtung auf Deutsch und Englisch, kein zusätzliches Benutzerkonto.
- Optionales Analyse-Dashboard mit freien Zeiträumen, aufgelaufenen Kosten, Rechnungsvergleich, Datenqualität und lokalem CSV-/JSON-Export.

## Gaszähler-Karte fürs Alltagsdashboard

<img src="docs/assets/dashboard-compact.webp" width="360" alt="Gaszähler mit Zeitraumwahl, Verbrauch, Kosten und Berechnungsgrundlagen">

Nostalgisches Zählwerk, Tag-/Woche-/Monat-/Jahr-Auswahl, aktueller und vorheriger Zeitraum sowie Berechnungsgrundlagen. Optionale Batterie- und Zählerbedienelemente im Screenshot sind hardwareabhängig.

[**Kompakte Gaszähler-Karte (YAML)**](examples/dashboard-compact-de.yaml) · [Einrichtung, Helfer und optionale Bedienelemente](docs/dashboard.md) · [Alternative mit acht Verbrauchskacheln](examples/dashboard-full-de.yaml)

Diese Beispielkarte benötigt Mushroom und card-mod; das Analyse-Dashboard hingegen nicht.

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

**Dein Netzbetreiber fehlt?** [Neuen Netzbetreiber vorschlagen (Deutsch)](https://github.com/ksandig/hass-gas-calorific-value/issues/new?template=provider-de.yml) · [English](https://github.com/ksandig/hass-gas-calorific-value/issues/new?template=provider.yml). Netzbetreiber und Gaslieferant sind nicht dasselbe. Bitte nur öffentliche Quellen angeben, keine Kundendaten.

## Installation

Voraussetzung: Home Assistant **2025.8.0 oder neuer** und HACS.

1. HACS öffnen und nach **Gas Calorific Value** suchen (Kategorie: Integration) oder den Eintrag über die Schaltfläche unten öffnen.
2. Das neueste stabile Release herunterladen.
3. Home Assistant neu starten.
4. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** **Gas Calorific Value** auswählen.

[![Gas Calorific Value in HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ksandig&repository=hass-gas-calorific-value&category=integration)

[Einrichtung und Details](docs/technical.de.md) · [Kompakte Gaszähler-Karte](examples/dashboard-compact-de.yaml) · [Dashboard-Anleitung](docs/dashboard.md) · [Änderungen](CHANGELOG.md)

[Fehlersuche und Deinstallation](docs/technical.de.md#fehlersuche-und-deinstallation) · [Netzbetreiber beitragen](CONTRIBUTING.md).

Die Werte dienen der Verbrauchsübersicht, nicht der Gasabrechnung. Bestehende Zähler und ihre Statistiken bleiben unverändert. Unabhängiges Projekt.
