# Optional Gas Analysis dashboard / Optionales Analyse-Dashboard

The analysis card is shipped **inside the integration**. No separate HACS
repository, CDN, custom-card dependency, or automatic dashboard change.
The existing standard dashboard examples continue to work unchanged.

[Dashboard YAML](../examples/analysis-dashboard.yaml) · [Everyday gas meter card / Gaszähler-Karte](dashboard.md)

## Installation (English)

1. Install the integration version containing the analysis card and restart
   Home Assistant. Set up a GCV service with gas-meter energy conversion.
2. In your profile enable Advanced mode if necessary. Open **Settings →
   Dashboards → ⋮ → Resources**. Add the URL
   `/gas_calorific_value/analysis-card.js` as a **JavaScript module**.
   Add this resource only once. If using YAML-managed Lovelace resources,
   declare the same URL with `type: module` instead.
3. Create a separate dashboard via Settings → Dashboards, and use the
   dashboard's raw configuration editor to paste the contents of
   [analysis-dashboard.yaml](../examples/analysis-dashboard.yaml). Or add
   a manual card to an existing dashboard:

   ```yaml
   type: custom:gas-calorific-analysis-card
   ```

4. Select the GCV service, inclusive dates and chart resolution, then
   **Calculate**. Use **Refresh services** after configuration/reload.
   For totals including base charges and VAT, configure dated billing terms
   in the integration options; the existing work-price history remains as
   entered. Neither a default tax rate nor price basis is assumed.

Dashboards and resource setup are managed by the HA administrator. Card
visibility is not an API access restriction: all analysis commands enforce
HA's existing entity read permissions; GCV does not impose an admin-only
role. The card does not store bills, send credentials or fetch third-party
resources. Invoice entries and results are transient in the browser; explicit
local exports can contain entered readings. Changing the selected service or
leaving the card clears the applicable temporary data.

## Installation (Deutsch)

1. Die Integrationsversion mit Analyse-Karte installieren, HA neu starten
   und einen GCV-Dienst mit Gaszähler-Umrechnung einrichten.
2. Im HA-Profil bei Bedarf den erweiterten Modus aktivieren. Unter
   **Einstellungen → Dashboards → ⋮ → Ressourcen** die URL
   `/gas_calorific_value/analysis-card.js` als **JavaScript-Modul** ergänzen.
   Die Ressource nur einmal hinzufügen. Bei YAML-verwalteten Ressourcen
   dieselbe URL mit `type: module` deklarieren.
3. Ein separates Dashboard anlegen und im Rohkonfigurationseditor den
   Inhalt von [analysis-dashboard.yaml](../examples/analysis-dashboard.yaml)
   einfügen. Alternativ eine manuelle Karte hinzufügen:

   ```yaml
   type: custom:gas-calorific-analysis-card
   ```

4. Dienst, Zeitraum und Auflösung auswählen und **Berechnen**. Nach
   Konfigurationsänderungen bzw. Reload **Dienste aktualisieren** verwenden.
   Für Gesamtpreise einschließlich Grundpreis und MwSt. in den Optionen die
   Abrechnungsbedingungen hinterlegen. Die bestehende Arbeitspreishistorie
   bleibt unverändert; Preisbasis und Steuersatz werden nicht geraten.

Der HA-Admin verwaltet Dashboard-Sichtbarkeit und Ressourcen. Es gibt keine
zusätzliche GCV-Adminberechtigung. Die WebSocket-API berücksichtigt die
bestehenden HA-Entitätsleserechte; Dashboard-Sichtbarkeit ist kein API-Zugriffsschutz.
Rechnungseingaben und Ergebnisse bleiben temporär im Browser, nicht in der
HA-Konfiguration oder im Browser-Speicher. Ein Dienstwechsel bzw. Verlassen
der Karte leert diese Daten. Explizit exportierte Dateien können eingegebene
Zählerstände enthalten.

## Views and interpretation / Ansichten und Interpretation

- **Consumption & costs / Verbrauch & Kosten:** flexible dates, calendar
  day/week/month/year series, independently dated comparison, net/gross/VAT
  and work/base/total, optional known subtotals. Comparison charts use the
  same vertical scale and preserve each series' dates. No extrapolation;
  today's data only through the completed-hour cutoff. No percentage
  difference for incomplete or unequal-length calendar periods.
- **Invoice comparison / Rechnungsvergleich:** reported volume, energy and
  optional net/gross amounts before payments or credits; separate meter
  sections with reading types and billed factors. Enter decimal comma or
  point without thousands separators. Reported and calculated references
  remain separate; no inferred missing data or automatic corrections.
- **Data quality / Datenqualität:** coverage for measurement and pricing,
  issue intervals and individual negative source transitions. Intervals can
  overlap; detail lists are capped, counts remain complete. No repair action.
- Approximation `≈`, known subtotal `†`, unavailable `—`. Zero is a value,
  not missing. Data quality and stale status are independent from legal
  billing accuracy. Costs accrue to date, not projected future usage; payments,
  discounts, credits and other fees are not included.
- **CSV** exports the displayed analysis for further evaluation (UTF-8 BOM,
  semicolon delimiter, decimal point, empty cells for unknowns; English
  machine-readable headers). **JSON** includes the complete API result for
  the active view, except entry ID. CSV includes returned chart summary and
  buckets, or invoice comparisons, or quality details. Downloads are local.
  They can contain private consumption figures and entered bill details;
  protect them accordingly. Export is not a HA backup or import format.

## Screenshots / Einblicke

Screenshots from a Home Assistant installation (German UI, example data;
the screenshots show different evaluation periods). / Screenshots aus Home Assistant
(deutsche Oberfläche, Beispielwerte; verschiedene Auswertungszeiträume).

### Consumption & costs / Verbrauch & Kosten

![Date selection and service selection](assets/analysis-overview.webp)
![Consumption and accrued costs](assets/analysis-costs.webp)
![Daily energy chart with metric selector and Y axis](assets/analysis-chart.png)

### Invoice comparison / Rechnungsvergleich

![Invoice input form](assets/analysis-invoice-input.webp)
![Invoice comparison result and deviations](assets/analysis-invoice-result.webp)

### Data quality / Datenqualität

![Measurement status and coverage](assets/analysis-quality.webp)

## Removal / Rückbau

Remove the optional card/dashboard and its resource before installing a
version without the analysis card. A downgrade does not require recorder
migration. Back up any new billing terms before editing options in v0.5.0;
that version does not know the new option. No default dashboard is edited by
GCV. If a browser cached the old resource, hard refresh after upgrade.
