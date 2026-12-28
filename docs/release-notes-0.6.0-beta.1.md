# Gas Calorific Value 0.6.0-beta.1 — Optional analysis dashboard

**Pre-release for testing.** The stable release remains v0.5.0.

- Analyze arbitrary historical date ranges, with calendar charts and a
  separate comparison period.
- Compare measured consumption and supplier invoice sections, including
  different meter readings, factors and billed energy.
- Configure dated billing terms for base charges, net/gross price basis and
  VAT; existing work-price history and standard sensors retain their meaning.
- Inspect data and pricing coverage, negative transitions and estimated values.
- Export CSV/JSON locally. Invoice entries are transient in the browser.
- Bundled English/German analysis card, with no external frontend dependency.
  Dashboard visibility is managed by HA; analysis respects HA entity read
  permissions. No new administrator-only role.

## Installation and rollback

Home Assistant 2025.8.0 or newer. Back up before installing. Explicitly
select this pre-release in HACS and restart HA. Follow the
[optional dashboard installation guide](analysis-dashboard.md) to register
the bundled resource and create a separate dashboard.

For rollback, back up the new billing terms, remove the optional dashboard
and resource, install v0.5.0 explicitly and restart HA. Do not overwrite
beta-only options in the older version without a backup. See the
[practical acceptance checklist](../P9-ACCEPTANCE.md).

Analysis uses available recorder history, not reconstructed consumption
before the meter started. Estimated and incomplete data remain identified.
Totals are not a legally binding invoice and exclude advance payments,
credits, discounts and other fees. No consumption or price forecasts.
HACS default catalog admission is separate from this pre-release.

---

# Gas Calorific Value 0.6.0-beta.1 — Optionales Analyse-Dashboard

**Vorabversion zum Testen.** Die stabile Version bleibt v0.5.0.

- Frei wählbare historische Zeiträume, Kalenderdiagramme und Vergleichszeitraum.
- Rechnungsvergleich mit getrennten Zählerabschnitten, Ablesearten und
  abgerechneten Faktoren.
- Datierte Abrechnungsbedingungen mit Grundpreis, Nettopreis-/Bruttopreisbasis
  und MwSt.; bestehende Arbeitspreishistorie und Standardsensoren bleiben
  unverändert in ihrer Bedeutung.
- Datenqualität, Preisabdeckung, negative Zählerdifferenzen und Schätzwerte.
- Lokaler CSV-/JSON-Export; Rechnungseingaben bleiben temporär im Browser.
- Mitgelieferte Analyse-Karte auf Deutsch und Englisch ohne zusätzliche
  Frontend-Abhängigkeit. Dashboard-Sichtbarkeit und Entitätsleserechte
  werden über HA verwaltet, ohne zusätzliche Admin-Rolle.

## Installation und Rückbau

Home Assistant ab 2025.8.0. Vorher sichern. In HACS die Vorabversion
ausdrücklich auswählen und HA neu starten. Anschließend die
[Installationsanleitung](analysis-dashboard.md) befolgen.

Für den Rückbau neue Abrechnungsbedingungen sichern, optionales Dashboard
und Ressource entfernen, v0.5.0 ausdrücklich installieren und HA neu starten.
Beta-spezifische Optionen nicht ohne Sicherung in der alten Version bearbeiten.
Siehe [Abnahmeplan](../P9-ACCEPTANCE.md).

Fehlende historische Messdaten werden nicht erfunden. Schätzungen und
Teilbeträge sind gekennzeichnet. Die Berechnung ist keine rechtsverbindliche
Abrechnung; Abschläge, Gutschriften, Rabatte und weitere Gebühren sind nicht
enthalten. Keine Verbrauchs- oder Preisprognosen. Die Aufnahme in den
HACS-Standardkatalog ist ein separater Vorgang.
