# Dashboard example / Beispiel-Dashboard

[Complete YAML: nostalgic gas meter + eight consumption and cost cards](../examples/dashboard-full-de.yaml)

1. Install card-mod from HACS.
2. In a Home Assistant **Sections** view, add a section or edit the raw dashboard YAML.
   The example is one section (paste the mapping under the view's `sections:` list).
3. Replace every `sensor.gas_zahlerstand` with your actual m³ meter entity and every
   `sensor.gas_calorific_value_gasenergie_kwh` with your GCV energy display entity.
4. Save and check the display. Enable energy conversion and add prices for costs.
   Tap a period to open the meter, hold for the GCV energy sensor.

The register shows the physical meter reading (five black digits by default,
two red decimal digits). It is independent of the calculated consumption.
The eight cards use completed hours only: ≈ estimated, * partial, — unknown.

## Deutsch

Card-mod installieren und in einer Ansicht vom Typ **Abschnitte** einen Abschnitt
aus dem YAML ergänzen. Beide Beispiel-Entity-IDs durch die eigenen ersetzen.
Gasenergie und Kosten setzen aktivierte Umrechnung bzw. gültige Tarife voraus.
Die Gasuhr zeigt den echten Zählerstand; die Zeitraumkarten nutzen abgeschlossene
Stunden. Ein Strich bedeutet unbekannt, nicht null Verbrauch.

A real HA-Test screenshot will be added after visual acceptance; no customer
identifiers or private dashboard information should be included.
