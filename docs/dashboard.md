# Dashboard example / Beispiel-Dashboard

[Complete YAML: nostalgic gas meter + eight consumption and cost cards](../examples/dashboard-full-de.yaml)

1. Install card-mod from HACS.
2. In a Home Assistant **Sections** view, add a section or edit the raw dashboard YAML.
   The example is one section (paste the mapping under the view's `sections:` list).
3. Replace every `sensor.gas_zahlerstand` with your actual m³ meter entity and every
   `sensor.gas_calorific_value_gasenergie_kwh` with your GCV energy display entity.
4. Save and check the display. Enable energy conversion and add prices for costs.
   Tap a period to open the meter, hold for the GCV energy sensor.

The register shows the physical meter reading (at least five whole digits,
two or three red decimal digits). It is independent of calculated consumption.
Optional: set `contact_entity` in the meter template to your reed contact entity.
Only use the contact mode if your meter reports the first two decimal digits
and the contact represents the third digit: on = 5, off = 0. Unknown contact
shows a grey question mark. Without the contact, the decimal digits come from
the meter state. Extra precision is truncated, never rounded into a new reading.
The eight cards use completed hours only: ≈ estimated, * partial, — unknown.

## Deutsch

Card-mod installieren und in einer Ansicht vom Typ **Abschnitte** einen Abschnitt
aus dem YAML ergänzen. Beide Beispiel-Entity-IDs durch die eigenen ersetzen.
Gasenergie und Kosten setzen aktivierte Umrechnung bzw. gültige Tarife voraus.
Die Gasuhr zeigt den echten Zählerstand; die Zeitraumkarten nutzen abgeschlossene
Stunden. Ein Strich bedeutet unbekannt, nicht null Verbrauch.

Optional `contact_entity` auf die eigene Reedkontakt-Entität setzen: Nur wenn
der Zähler die ersten beiden Nachkommastellen liefert und der Kontakt die dritte
Stelle abbildet (an = 5, aus = 0). Ein unbekannter Kontakt zeigt ein graues
Fragezeichen. Ohne Kontakt stammen die Nachkommastellen vom Zähler.

![Example dashboard montage](assets/dashboard-example.webp)

Montage from production and test systems; the optional battery and control
buttons are user-specific and not part of this example YAML.
Fotomontage aus Produktiv- und Testsystem; Batterieanzeige und Bedienelemente
gehören nicht zur YAML-Vorlage.
