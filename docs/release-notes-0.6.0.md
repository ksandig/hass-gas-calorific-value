# Gas Calorific Value 0.6.0 — Gas analysis dashboard

The optional analysis dashboard extends Gas Calorific Value with historical
consumption, accrued costs, invoice comparison and data-quality diagnostics.

![Consumption and accrued costs](assets/analysis-costs.webp)

[**Screenshots of all three analysis views**](analysis-dashboard.md#screenshots--einblicke) ·
[Analysis dashboard YAML](../examples/analysis-dashboard.yaml) ·
[Compact everyday gas meter card and YAML](dashboard.md)

## Highlights

- Arbitrary inclusive date ranges, independent comparison periods and
  calendar charts (day/week/month/year) with a shared labeled Y axis.
- Energy calculation using the applicable calorific value and correction
  factor for the measured volume; historical work prices remain date-based.
- Dated billing conditions for base charges, explicit net/gross price basis
  and VAT, independently of the existing work-price sensors.
- Invoice comparison with separate meter sections, reading types, reported
  and calculated references and deviations from measured consumption.
  Further sections can start on the day after the preceding end date.
- Measurement and pricing coverage, estimates, gaps and negative transitions.
- Local CSV/JSON export; no persisted invoice inputs or external frontend assets.
- English and German; network operator names in the service selector.
  Dashboard visibility is managed by Home Assistant and the analysis API
  respects existing HA entity read permissions without a new admin role.

The 14 automatic German network operators and worldwide manual mode remain
available. Existing sensors, standard dashboards and source meter statistics
retain their meaning. The optional card ships with the integration.

## Installation and upgrade

Home Assistant 2025.8.0 or newer. Back up HA, install v0.6.0 in HACS and
restart. Existing installations do not need to be recreated. The new
dashboard is opt-in; follow the [installation and usage guide](analysis-dashboard.md).
For complete billing totals, configure dated billing conditions in the
integration options; neither VAT nor price basis is assumed.

When upgrading from a beta, keep the existing dashboard resource and hard
refresh the browser if necessary. For rollback, back up billing conditions,
remove the optional dashboard and resource, explicitly install v0.5.0 and
restart. Do not edit beta/new-version-only options in v0.5.0 without a backup.

## Limitations

Analysis uses available recorder history, not reconstructed consumption
before the meter started. Estimates and incomplete values remain marked.
Accrued costs are not a binding supplier bill and exclude advance payments,
credits, discounts and other fees. No consumption or price forecasts.
HACS default catalog admission is separate from this release.

---

# Gas Calorific Value 0.6.0 — Gasanalyse-Dashboard

Das optionale Analyse-Dashboard ergänzt Gas Calorific Value um historischen
Verbrauch, aufgelaufene Kosten, Rechnungsvergleich und Datenqualitätsdiagnosen.

[**Screenshots aller drei Analyseansichten**](analysis-dashboard.md#screenshots--einblicke) ·
[Analyse-Dashboard-YAML](../examples/analysis-dashboard.yaml) ·
[Kompakte Gaszähler-Karte mit YAML](dashboard.md)

## Highlights

- Frei wählbare Zeiträume einschließlich Start- und Enddatum, unabhängiger
  Vergleichszeitraum und Kalenderdiagramme (Tag/Woche/Monat/Jahr) mit
  beschrifteter gemeinsamer Y-Achse.
- Energieumrechnung mit dem zum Verbrauch passenden Brennwert und
  der Zustandszahl; historische Arbeitspreise bleiben datumsbezogen.
- Datierte Abrechnungsbedingungen mit Grundpreis, expliziter Netto-/Bruttopreisbasis
  und MwSt., unabhängig von den bestehenden Arbeitspreissensoren.
- Rechnungsvergleich mit getrennten Zählerabschnitten, Ablesearten,
  Beleg- und Formelwerten sowie Abweichungen zum gemessenen Verbrauch.
  Weitere Abschnitte können am Folgetag des vorherigen Enddatums beginnen.
- Mess- und Preisabdeckung, Schätzwerte, Lücken und negative Zählerdifferenzen.
- Lokaler CSV-/JSON-Export; keine dauerhafte Speicherung von Rechnungseingaben
  oder externen Frontend-Ressourcen.
- Deutsch und Englisch; Netzbetreibernamen in der Dienstauswahl.
  Dashboard-Sichtbarkeit und bestehende Entitätsleserechte werden über HA
  verwaltet, ohne zusätzliche Admin-Rolle.

Die 14 automatischen deutschen Netzbetreiber und der weltweit nutzbare
manuelle Modus bleiben verfügbar. Standardsensoren, vorhandene Dashboards
und Quellstatistiken bleiben unverändert in ihrer Bedeutung. Die optionale
Karte wird direkt mit der Integration ausgeliefert.

## Installation und Update

Home Assistant ab 2025.8.0. Vorher sichern, v0.6.0 über HACS installieren und
HA neu starten. Bestehende Dienste müssen nicht neu angelegt werden.
Das Dashboard ist optional; siehe [Installation und Bedienung](analysis-dashboard.md).
Für vollständige Abrechnungssummen datierte Abrechnungsbedingungen in den
Integrationsoptionen hinterlegen. MwSt. und Preisbasis werden nicht geraten.

Beim Update von einer Beta die vorhandene Dashboard-Ressource beibehalten;
bei Bedarf den Browser-Cache durch Neuladen umgehen. Für den Rückbau
Abrechnungsbedingungen sichern, optionales Dashboard und Ressource entfernen,
v0.5.0 ausdrücklich installieren und HA neu starten. Optionen der neuen
Version nicht ohne Sicherung in v0.5.0 bearbeiten.

## Grenzen

Die Auswertung erfindet keine fehlenden historischen Messdaten. Schätzungen
und Teilbeträge sind gekennzeichnet. Die aufgelaufenen Kosten sind keine
verbindliche Rechnung; Abschläge, Gutschriften, Rabatte und weitere Gebühren
sind nicht enthalten. Keine Verbrauchs- oder Preisprognosen.
Die Aufnahme in den HACS-Standardkatalog ist ein separater Vorgang.
