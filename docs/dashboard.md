# Gas meter dashboard / Gaszähler-Dashboard

## Compact dashboard / Kompakte Gaszähler-Karte

<img src="assets/dashboard-compact.webp" width="380" alt="Gas meter register, period selector, consumption and conversion details">

*Screenshot from an existing Home Assistant installation. Battery, reed contact
and manual counter controls are optional and hardware-specific.*

[Compact German YAML](../examples/dashboard-compact-de.yaml) ·
[Optional hardware controls card](../examples/gas-meter-controls-de.yaml) ·
[Period helper YAML](../examples/gas-period-helper-de.yaml) ·
[Analysis dashboard (no additional frontend extension)](analysis-dashboard.md)

### Setup (English)

1. Install Mushroom and card-mod via HACS. Set up GCV with gas meter energy
   conversion and a work price if you want to display consumption costs.
2. In **Settings → Devices & services → Helpers**, create a dropdown with
   entity ID `input_select.gas_auswertungszeitraum` and the four options
   `Tag`, `Woche`, `Monat`, `Jahr` (exact spelling). Alternatively merge the
   [helper YAML](../examples/gas-period-helper-de.yaml) into your HA
   configuration, without duplicating an existing `input_select:` key.
3. Add the [compact YAML](../examples/dashboard-compact-de.yaml) as one section
   under `sections:` in a **Sections** view.
4. Replace `sensor.gas_zahlerstand` with your volume meter entity. Replace every
   `sensor.gas_calorific_value_*` placeholder with the matching GCV entity from
   your installation: energy display, calorific value, work price, correction
   factor, conversion factor, data status, reference month and last successful
   fetch. Keep all occurrences of each ID consistent.
5. Choose a period using the chips. The comparison cards use the stored
   GCV periods up to the last completed hour. Costs show work-price costs only;
   the analysis dashboard can additionally include base charges and VAT.

The read-only meter register works without an additional contact sensor.
If your volume meter reports the first two decimal digits and a reed contact
represents the third (on = 5, off = 0), set `contact_entity` in the meter
template. Without the contact, two or three decimals come from the meter state.
Unknown contact shows a grey question mark. Extra precision is truncated,
never rounded into a new reading.

To reproduce the optional top-row controls in the screenshot, change the
Gaszähler heading to 3 columns and insert the
[hardware controls card](../examples/gas-meter-controls-de.yaml) immediately
after it in the section's `cards:` list. Set the correct battery (%), voltage
(mV), contact and counter IDs. The +/− actions change the raw counter (long
press + adds 10); only add these buttons intentionally when the counter
drives your own gas meter setup. The general-purpose compact template does
not include counter-writing actions.

### Einrichtung (Deutsch)

1. Mushroom und card-mod über HACS installieren. GCV mit Gaszähler-Umrechnung
   und für die Kostenanzeige mit Arbeitspreis einrichten.
2. Unter **Einstellungen → Geräte & Dienste → Helfer** einen Dropdown-Helfer
   mit Entitäts-ID `input_select.gas_auswertungszeitraum` und den Optionen
   `Tag`, `Woche`, `Monat`, `Jahr` anlegen (Schreibweise beachten).
   Alternativ die [Helfer-YAML](../examples/gas-period-helper-de.yaml) in die
   HA-Konfiguration übernehmen; vorhandenen `input_select:`-Block ergänzen,
   nicht doppelt anlegen.
3. Die [kompakte YAML-Vorlage](../examples/dashboard-compact-de.yaml) als einen
   Abschnitt unter `sections:` in einer Ansicht vom Typ **Abschnitte** einfügen.
4. `sensor.gas_zahlerstand` durch den eigenen m³-Zähler ersetzen. Alle
   `sensor.gas_calorific_value_*`-Platzhalter durch die passenden GCV-Entitäten
   ersetzen: Gasenergie-Anzeige, Brennwert, Arbeitspreis, Zustandszahl,
   Umrechnungsfaktor, Datenstatus, Bezugsmonat und letzte erfolgreiche Abfrage.
   Mehrfach vorkommende Entitäts-IDs jeweils einheitlich ersetzen.
5. Über die Chips den Zeitraum auswählen. Die beiden Verbrauchskarten verwenden
   die bereits berechneten GCV-Zeiträume bis zur letzten abgeschlossenen Stunde.
   Die Kosten enthalten nur die Arbeitspreiskosten; das Analyse-Dashboard
   kann zusätzlich Grundpreis und MwSt. berücksichtigen.

Die reine Zähleranzeige funktioniert auch ohne Reedkontakt. Optional
`contact_entity` auf die eigene Reedkontakt-Entität setzen, aber nur wenn
der Zähler die ersten zwei Nachkommastellen liefert und der Kontakt die dritte
abbildet (an = 5, aus = 0). Ein unbekannter Kontakt zeigt ein graues
Fragezeichen. Ohne Kontakt stammen zwei oder drei Nachkommastellen aus dem
Zählerstand. Zusätzliche Stellen werden abgeschnitten, nicht aufgerundet.

Für die optionalen Bedienelemente aus dem Screenshot die Überschrift Gaszähler
auf 3 Spalten setzen und die [Bedienelemente-YAML](../examples/gas-meter-controls-de.yaml)
direkt danach in die `cards:`-Liste des Abschnitts einfügen. Batterie (%),
Spannung (mV), Kontakt und Counter auf die eigenen Entitäten umstellen.
Die +/−-Tasten verändern den Rohzähler (+ halten erhöht um 10).
Nur bei einer bewusst dafür eingerichteten Zählerlogik einsetzen.
Die allgemeine Vorlage enthält bewusst keine Counter-Schreibaktionen.

≈ geschätzt / estimated · † Teilbetrag / known subtotal · — nicht verfügbar / unavailable.

## Alternative: eight period cards / Acht Verbrauchskacheln

[Complete YAML: nostalgic gas meter + eight consumption and cost cards](../examples/dashboard-full-de.yaml)

<img src="assets/dashboard-example.webp" width="360" alt="Earlier gas meter dashboard with eight period cards">

This earlier example uses card-mod, no period selector. Add it as a section
and replace `sensor.gas_zahlerstand` and
`sensor.gas_calorific_value_gasenergie_kwh`. Tap a period to open the meter,
hold for the GCV energy sensor. Optional meter contact works as described above.
The screenshot is a montage; optional battery/control buttons are not included.

Die ältere Variante benötigt card-mod, aber keinen Zeitraum-Helfer.
Als Abschnitt einsetzen, beide Entitäts-IDs ersetzen. Tippen öffnet den
Gaszähler, Halten die GCV-Energieentität. Der optionale Reedkontakt funktioniert
wie oben beschrieben. Fotomontage; Batterie-/Bedienelemente sind nicht enthalten.
