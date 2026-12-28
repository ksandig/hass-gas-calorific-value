# Gas Calorific Value 0.5.0 — First public release

Automatically retrieve monthly gas calorific values in Home Assistant and
optionally convert existing gas meter readings to energy and consumption costs.

## Highlights

- 14 automatic German network operators; worldwide manual mode.
- Monthly calorific values, correction and conversion factors, data quality,
  a persistent local cache and configurable fallback.
- Optional conversion of existing m³ recorder statistics into separate kWh
  statistics, historical backfill and corrections without modifying the source.
- Editable historical and future tariffs; eight dashboard consumption periods.
- Searchable operator selector and official Netze BW postal-code, city and
  street selection.
- German and English UI, diagnostics without customer identifiers, dashboard
  examples and documented contribution interface for further providers.

## Installation

Home Assistant 2025.8.0 or newer. Add the repository to HACS as a custom
integration, install version 0.5.0, restart HA and add Gas Calorific Value in
Settings → Devices & services. Not yet in the HACS default catalog.

See [installation and supported operators](../README.md) and
[technical documentation](technical.md). To use the energy dashboard, select
the GCV external kWh statistic **instead of** the source m³ statistic.

## Limitations

Monthly values and costs are estimates, not a supplier bill. Data depends on
network operator publication and source meter statistics; unavailable months
and provisional values are identified. Netze BW address lookup is supported;
its MaLo mode is not included. No new provider is added during the feature
freeze. HACS default catalog inclusion is a separate step, not implied by a
GitHub release.

---

# Gas Calorific Value 0.5.0 — Erstes öffentliches Release

Monatliche Gasbrennwerte automatisch abrufen und Gasverbrauch sowie Kosten
in Home Assistant nachvollziehbar darstellen.

## Highlights

- 14 automatische deutsche Netzbetreiber plus weltweit nutzbarer manueller Modus.
- Brennwert, Zustandszahl, Umrechnungsfaktor, Datenstatus und lokaler Cache.
- Optionale Umrechnung vorhandener m³-Summenstatistiken in eine separate
  kWh-Statistik mit historischer Nachberechnung; vorhandene Zähler und deren
  Statistiken bleiben unverändert.
- Historische und zukünftige Tarife, Verbrauch und Kosten für acht Zeiträume.
- Durchsuchbare Netzbetreiberauswahl; Netze BW mit offizieller PLZ-, Orts- und
  Straßenauswahl.
- Deutsche und englische Oberfläche, datensparsame Diagnosen, Dashboard-Beispiele
  und dokumentierte Schnittstelle für neue Provider.

## Installation

Home Assistant ab 2025.8.0. Das Repository als benutzerdefinierte Integration
zu HACS hinzufügen, Version 0.5.0 installieren, HA neu starten und Gas
Calorific Value unter Einstellungen → Geräte & Dienste hinzufügen.
Noch nicht im HACS-Standardkatalog enthalten.

Siehe [Installation und Netzbetreiber](../README.de.md) sowie
[technische Dokumentation](technical.de.md). Im Energie-Dashboard die externe
kWh-Statistik von GCV **anstelle** der m³-Statistik des Gaszählers verwenden.

## Einschränkungen

Monatswerte und Kosten sind Schätzungen, keine verbindliche Gasabrechnung.
Die Verfügbarkeit hängt von der Veröffentlichung des Netzbetreibers und
den vorhandenen Zählerstatistiken ab. Fehlende und vorläufige Werte werden
gekennzeichnet. Bei Netze BW ist die Adressabfrage unterstützt, nicht die
MaLo-Abfrage. Die HACS-Katalogaufnahme ist ein separater Schritt.
