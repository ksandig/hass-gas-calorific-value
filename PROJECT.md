# Gas Calorific Value (GCV) – Projektauftrag (Entwurf)

Stand: 27.12.2026 · Phase P0 – Machbarkeit / Projektstart

Historischer Projektauftrag (P0); der aktuelle Entwicklungsstand ist im README dokumentiert.

## Ziel
Eine eigenständige Home-Assistant-Integration (HACS/Marketplace), die netzbetreiberspezifische monatliche Gasbrennwerte automatisiert abruft, als Entitäten bereitstellt und optional gemessene Volumenverbräuche in Energie umrechnet. Anlagen-, Zähler- und Lieferanten-unabhängig; keine Änderungen an Bestandsentitäten. Öffentliche Datenquellen, kein zusätzliches Cloud-Konto. Keine abrechnungsrechtliche Genauigkeit versprechen.

Vorgeschlagener Name: Gas Calorific Value; Domain `gas_calorific_value`; Repository `ksandig/hass-gas-calorific-value`. Repository, Lizenz, Mindest-HA-Version und Veröffentlichung sind noch nicht festgelegt.

## P0 – Marktanalyse und PoC
- HACS-Standardkatalog: 6690 Einträge geprüft (27.12.2026); keine unmittelbar passende Integration gefunden. Quelle: https://github.com/hacs/default/blob/master/integration
- Core-Komponentenliste (dev, vollständiger Git-Tree), GitHub-Repositories und Community-Beiträge durchsucht; kein funktionsgleiches, netzbetreiberübergreifendes Angebot für Deutschland gefunden. Keine Vollständigkeitsgarantie.
- Ähnliche Projekte: https://github.com/snbk40/GasCounter, https://github.com/doctorspreter/homeassistant_pulse_meter (manuelle Faktoren); https://github.com/FabianMeul/home-assistant-energie-be, https://github.com/renaudallard/homeassistant_be_gas_prices (automatische belgische Werte); https://github.com/PsychoOW/ha-salzburgnetz-gas-meter (Faktor aus Abrechnung).
- Nachfrage: https://community.home-assistant.io/t/keeping-history-of-power-gas-prices-calorific-value-and-conversion-factor-in-time-slices/818243 und https://community.home-assistant.io/t/gas-consumption-costs-seem-to-be-buggy-calculated/476309

### inetz: nachgewiesene Schnittstelle
Formular https://www.inetz.de/messwesen/brennwerte/ nutzt `GET https://www.inetz.de/api/brennwert` mit Parametern `startDate` (YYYYMM), `endDate` (YYYYMM) und `id` (33-stellige Messlokations-ID). Antwort JSON: `success`, `data.meteringLocationId`, `data.calorificValues` (Liste von `month` und `value`). Livetest: HTTP 200, 15/15 Monate September 2025 bis November 2026; Einzelmonatsabfrage November 2026 erfolgreich; laufender Monat Dezember lieferte HTTP 500 mit Meldung, dass keine Brennwerte im Zeitraum vorhanden sind. Keine Cookies oder Authentifizierung benötigt. Keine dokumentierte API-Stabilitätszusage festgestellt. Die Website nennt die Werte Orientierungswerte; Abrechnungszeiträume werden anders gewichtet.

Keine echte MeLo/MaLo, Rechnungsdaten, Zählernummern oder Adressen in Git, Fixtures, Logdateien, Diagnosen oder Releases aufnehmen. Formulardaten nur an den zuständigen Anbieter übertragen. API-Fehlermeldungen vor Logging bereinigen (können MeLo enthalten).

## P1 – Fundament und erster Anbieter
- Anbieterinterface, einheitliches Monatsdatenmodell (Brennwert, Bezugsmonat, Quellenstatus), inetz-Adapter und manuelle Fallback-Konfiguration.
- Config Flow (Anbieter, erforderliche Kennung, optional Zustandszahl), Options Flow, eindeutige IDs, mehrere Lieferstellen. Deutsch/Englisch.
- HA DataUpdateCoordinator, asynchroner HTTP-Abruf, sparsam (Vorschlag: täglich), Timeout, kontrollierte Wiederholungen, persistenter Cache und rückwirkende Aktualisierung der Monatswerte. Keine Live-API in CI.
- Sensoren: Monatsbrennwert, Bezugsmonat, Zustandszahl (falls konfiguriert), Umrechnungsfaktor, Datenstatus und letzte erfolgreiche Aktualisierung. Laufender Monat ohne veröffentlichten Wert ist explizit vorläufig. Cache beim Neustart erhalten.
- Tests: Happy Path, Teilantwort/fehlende Monate, JSON-Validierung, unerwartete ID, Duplikate, Fehler, Timeout, leere Daten, Neustart, keine Leaks, Mehrfachkonfiguration, Übersetzungen. Synthetische Fixtures.
- Abnahme auf HA-Test; keine produktive Installation ohne Freigabe.

## P2 – Optionale Energieumrechnung
- Bestehenden kumulativen m³-Sensor auswählen; nie dessen Wert oder Historie verändern. Volumen-Differenzen erfassen, mit periodengültigem Brennwert und Zustandszahl umrechnen. Kein rückwirkendes Multiplizieren des kumulierten Zählerstands.
- Definieren und testen: Zählerwechsel/Reset, unknown/unavailable, HA Neustart, Monatsschnitt, nachgelieferte/korrigierte Monatswerte, Zeit ohne Messdaten und Änderungen der Zustandszahl.
- Getrenntes Modell für vorläufige Energiedaten und nachträglich berechnete Monatswerte; Korrekturstrategie für langfristige HA-Statistiken gezielt testen, keine künstlichen Sprünge oder ungefragte Historienänderung. Monatswerte sind nicht identisch mit verbindlichen mehrmonatigen Abrechnungswerten.
- Energie-Dashboard-Kompatibilität praktisch nachweisen; doppelte Zählung durch parallel gewählten m³- und kWh-Sensor vermeiden.

## P3 – Erweiterbarkeit und Marketplace
- Zweiten Anbieter (vorgeschlagen MITNETZ GAS) erst nach separatem PoC integrieren: dynamische XLSX-Link-Erkennung und Brennwertbezirk-Zuordnung.
- Anbieter-Dokumentation und Beitragsschablone; keine fest verdrahteten Namen/ID-Schemata im gemeinsamen Kern.
- README DE/EN, Lizenz nach Entscheidung, HACS-Metadaten, HA-Mindestversion nach Tests, CI (Unit-/Integrationstests, HACS- und Manifest-Prüfung), Releases und Katalog-PR erst nach ausdrücklicher Freigabe.

## Nächster Entscheidungspunkt
Repository-Name und Sichtbarkeit, Lizenz und initialen Entwicklungsumfang abstimmen. P1 bewusst schlank halten; P2 separat abnehmen. Keine Veröffentlichung und kein CI-Workflow wurde in P0 angelegt.
