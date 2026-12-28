# Gas Calorific Value (GCV)

Home-Assistant-Integration zum automatischen Abruf monatlicher Gasbrennwerte der Netzbetreiber. Unterstützte Anbieter: siehe [README](../README.de.md). Unabhängiges Projekt.

[Zur Übersicht](../README.de.md) — Entwicklungsdokumentation, noch kein Release.

Über Geräte & Dienste wird eine Lieferstelle hinzugefügt: einen unterstützten Netzbetreiber oder den manuellen Modus auswählen. Bei inetz die 33-stellige Messlokations-ID der Gasrechnung angeben. Die Zustandszahl ist Pflichtfeld, der Ersatzbrennwert bleibt optional. Bei vorübergehender Nichterreichbarkeit ist eine Einrichtung mit Ersatzbrennwert nach ausdrücklicher Bestätigung möglich; die Kennung ist dann noch nicht verifiziert. Ungültige Antworten oder ausdrücklich unbekannte Kennungen werden bei der Einrichtung nicht übergangen. Zahlenparameter können später geändert werden; für einen anderen Anbieter oder eine andere Messlokation bitte einen neuen Eintrag anlegen. Mehrere Lieferstellen möglich.

Die Integration fragt täglich die letzten zwölf abgeschlossenen Monate ab und hält veröffentlichte Werte lokal im Cache. Sie stellt Brennwert, Bezugsmonat, Datenstatus, letzte erfolgreiche Abfrage, Zustandszahl und Umrechnungsfaktor zur Verfügung. Ohne Zustandszahl bleiben die beiden zugehörigen Sensoren unbekannt. Die Bestandsentitäten bleiben unverändert. Bei aktiviertem Schalter „Gasverbrauch in kWh umrechnen“ ist ein vorhandener Gaszähler mit m³-Summenstatistik erforderlich. Ohne Umrechnung werden ausschließlich Brennwerte und Faktoren bereitgestellt.

Der inetz-Monatsbrennwert ist laut Anbieter ein Orientierungswert. Für den laufenden Monat wird der Vormonatswert nicht als endgültig ausgegeben: Der jeweils letzte veröffentlichte Wert ist vorläufige Grundlage. Der Datenstatus unterscheidet Vormonat, ältere Daten, Cache, manuelle Werte und Ersatzwerte. Mehrmonatige Abrechnungen können durch Mengengewichtung abweichen. Keine verbindliche Abrechnungsrechnung.

Die Messlokation wird in der HA-Konfiguration gespeichert und nur zur Abfrage über HTTPS an inetz übertragen. Keine echten Kennungen in Git, Diagnosen oder Testdaten; keine Rohdaten von HTTP-Anfragen öffentlich teilen. Die Webschnittstelle hat keine öffentlich dokumentierte Stabilitätsgarantie.

Für Installation und Tests siehe [README.md](../README.md) und [Projektauftrag](../PROJECT.md).

## P2 – Energieumrechnung (Testversion)

Unter Konfigurieren den Schalter für Energieumrechnung auswählen (bei neuen Einträgen standardmäßig aktiviert) und bei aktiver Umrechnung den Gaszähler angeben. Bestehende Einträge übernehmen ihren bisherigen Modus. GCV liest die stündlichen Summen der letzten bis zu 24 abgeschlossenen Kalendermonate und des laufenden Monats. Die erste Zustandszahl gilt für den Erstimport; spätere Änderungen (auch des manuellen Brennwerts) ab der nächsten vollen Stunde. Aus den Verbrauchsdifferenzen und dem jeweiligen lokalen Monatsbrennwert entsteht eine eigene kWh-Langzeitstatistik. Der erste Zählerwert dient nur als Basis. Spätere Brennwertkorrekturen werden in der GCV-Statistik nachgeführt. Fehlende ältere Faktoren, negative Summendifferenzen sowie Lücken werden gekennzeichnet; Lücken werden gleichmäßig auf Stunden verteilt. Fehlende Faktoren werden nicht als gültige Verbrauchswerte behandelt. Die vorhandene m³-Historie bleibt unverändert.

Der neue Anzeigesensor Gasenergie hat das Attribut `statistic_id`. Im Energie-Dashboard bitte die externe kWh-Statistik (Name endet mit „gas energy“) **anstelle** der m³-Quelle verwenden. Beide gleichzeitig würden doppelt zählen. Der Sensor aktualisiert sich stündlich, nicht minutenweise. Das Attribut `periods` bietet die acht Verbrauchszeiträume mit identischem Stundenabschluss für beide Einheiten. Beispiel: [Mushroom-Karten](../examples/dashboard-de.yaml). Historische GCV-Statistiken bleiben bei Deaktivierung und Quellenwechsel erhalten. Sie können bei Bedarf in HA manuell gelöscht werden; solange die Umrechnung aktiviert ist, werden sie erneut erzeugt.

[Prüfplan P2](../P2-ACCEPTANCE.md). Keine produktive Installation vor praktischer Abnahme.

### Nachgetragene Impulse und Zählerwechsel

Positive Nachträge werden bei der nächsten Stundenstatistik als Verbrauch erfasst. Sie werden dem Zeitpunkt der Korrektur zugeordnet; wenn ein Impuls aus einem anderen Brennwertmonat stammt, kann der verwendete Faktor deshalb abweichen. Negative Summendifferenzen werden als Ausnahmefall gekennzeichnet und nicht als Verbrauch addiert. Ein bloßer Abgleich des absoluten Zählerstandes ist nicht dasselbe wie ein Verbrauchsnachtrag. Bei Zählerwechsel oder größerer Standskorrektur zuerst sicherstellen, dass Home Assistant bzw. die Quelle eine korrekte fortlaufende Summenstatistik liefert. GCV verwendet diese Summe und nicht den absoluten Zählerstand. Keine automatische Schätzung ungewöhnlicher Zählerstandssprünge oder nachträgliche Änderung der m³-Quelldaten.


## P3 – MITNETZ GAS (Prototyp)

MITNETZ GAS veröffentlicht [monatliche XLSX-Dateien und eine Zuordnungstabelle](https://www.mitnetz-gas.de/netzanschluss/netznutzung/Gasbeschaffenheit-Brennwertermittlung).
Auswahl im Konfigurationsdialog: **MITNETZ GAS**, 11-stellige Marktlokations-ID (MaLo, nicht MeLo), Zustandszahl und optional Ersatzwert/Gaszähler. Die MaLo bleibt lokal; nur öffentliche Dokumente werden heruntergeladen. Fehlende Zuordnungen oder Brennwerte werden nicht geraten. Die aktuelle Zuordnung wird erst ab ihrem ersten vollständigen Monat verwendet. Die monatsbezogene Umrechnung ist keine verbindliche Abrechnung.

Der Live-Abruf aller 24 Monate war in HA-Test erfolgreich; der unabhängige Vergleich sämtlicher Originaldateien steht noch aus. Siehe [P3-Abnahme](../P3-ACCEPTANCE.md) und [Entwicklerleitfaden](../CONTRIBUTING.md) für weitere Anbieter.

Alternative Karten mit Markdown und card-mod: [examples/dashboard-markdown-de.yaml](../examples/dashboard-markdown-de.yaml).


Jede MITNETZ-Monatsdatei wird unabhängig geprüft. Ein fehlerhafter Download
oder eine ungültige Arbeitsmappe verwirft weder andere Monate noch bereits
gespeicherte Werte. Die Diagnosedaten zeigen `failed_months`,
`month_failure_reasons` (feste Fehlercodes), `failed_ranges` (Fehler kompletter
Abfragezeiträume) und `missing_months` (angefragte, im Cache fehlende Monate).
Beim regulären täglichen Abruf werden Fehler erneut versucht und auch
veröffentlichte Korrekturen geprüft. Fehlende historische Werte werden
nicht erfunden. Vollständig leere Zusatzspalten am Ende der Arbeitsmappe
werden akzeptiert, unerwartete befüllte Spalten abgelehnt.

## P4 – Historische Tarifverwaltung und Verbrauchskosten

Unter **Konfigurieren → Tarifverwaltung** lassen sich Arbeitspreise hinzufügen, bearbeiten und nach Bestätigung löschen. Beginn und optionales Enddatum gelten einschließlich in der lokalen HA-Zeitzone, ab 00:00 Uhr. Ein unbefristeter Vorgängertarif kann beim Hinzufügen eines Folgetarifs auf Wunsch am Vortag beendet werden. Überschneidungen sind nicht erlaubt. 0 bedeutet kein Preis, negative Preise sind ungültig; bis zu sechs Nachkommastellen (Punkt oder Komma). Die bei der ersten Tarifeingabe konfigurierte HA-Währung bleibt je Eintrag gespeichert.

Die Preisentitäten zeigen den aktuellen und nächsten Arbeitspreis sowie den nächsten Wechsel (auch Tarifende ohne Folgetarif). Die Kostenentität existiert bei aktivierter Energieumrechnung; sie wird aus den vorhandenen stündlichen kWh-Differenzen berechnet. Ein zeitweise fehlender Tarif oder unvollständige Energiedaten ergeben unbekannte Kosten für den betroffenen Zeitraum, niemals einen Gratisverbrauch. Bekannte Teilbeträge und Schätzstatus sind in den Attributen verfügbar. Die Kosten umfassen nur den Arbeitspreis (keinen Grundpreis), keine verbindliche Abrechnung. Historische Tarifkorrekturen rechnen die Kosten seit der Ledger-Basis neu, ohne die Quellstatistik oder kWh-Statistik tarifbedingt zu ändern.

Die Energieentität erhält in `periods` zusätzlich `cost`, `known_cost`, `cost_partial`, `cost_estimated` und `unknown_cost_hours`, sowie das Attribut `cost_currency`. Die Kostenentität ist eine Anzeige ohne eigene Langzeit-Summenstatistik (gerade weil rückwirkende Änderungen möglich sind). Das Beispiel [Markdown-Karten mit Kosten](../examples/dashboard-markdown-costs-de.yaml) zeigt die Beträge mit vorhandenen Stundenperioden; * kennzeichnet Teilzeiträume. Bei nicht stündlich ausgerichteten lokalen Tagesgrenzen werden Kosten eines betroffenen UTC-Stundenintervalls proportional geschätzt; die Periodenkarten behalten die bestehende stündliche P2-Abgrenzung.

Siehe [P4-Abnahme](../P4-ACCEPTANCE.md).

## P6.1 – Öffentliche HTML-Quellen

wesernetz und SWM Magdeburg benötigen nur die Auswahl des passenden Brennwertbezirks. Stadtwerke Stade, Eichstätt und Bad Salzuflen benötigen keine Kennung. Zustandszahl und optionaler Ersatzwert/Gaszähler bleiben unverändert. Mehrere unabhängige Gaszähler können denselben Bezirk nutzen; öffentliche Bezirke sind keine eindeutigen Lieferstellen.

Die Integration lädt HTML per HTTPS, wertet Tabellenköpfe, Einheiten und Monate aus und speichert nur validierte Monatswerte. Leere Monate werden nicht geschätzt. Widersprüchliche oder fehlerhafte Monatswerte werden als fehlgeschlagene Veröffentlichung gemeldet, ohne andere Monate zu verwerfen oder bereits vorhandene Cachewerte zu überschreiben. Siehe [P6-Abnahme](../P6-ACCEPTANCE.md).

## P6.2 – Öffentliche Excel- und Hybridquellen

**Mainzer Netze:** Auswahl der fünf Brennwertgebiete anhand der [offiziellen Gebietszuordnung](https://www.mainzer-netze.de/erdgas/netzzugang/brennwerte). Aktuelle Monatswerte aus HTML, ältere Jahre aus dem dynamisch verlinkten XLSX-Archiv. Gebiet 5 ist erst ab 2016 ausgewiesen. Bei fehlerhaftem Archiv bleiben gültige HTML-Werte nutzbar.

**Netz Leipzig:** Bezirk anhand des aktuellen Straßenverzeichnisses auf der [Downloadseite](https://www.netz-leipzig.de/downloads/netznutzung/) bestimmen; keine Adresse in GCV eingeben. 20 veröffentlichte Bezirke, Nummern 1–8 und 10–21. GCV verwendet die Tabelle für die seit Januar 2024 gültige Bezirkseinteilung; ältere Tabellen werden bewusst nicht auf den aktuellen Bezirk übertragen. Nur die eindeutig beschrifteten Brennwertspalten werden importiert, nicht die Dichte, CO₂-Werte oder veröffentlichte Zustandszahlen. Die individuelle Zustandszahl bleibt konfigurabel.

## P6.3 – Öffentliche PDF-Quellen

- **Bonn-Netz:** aktuelle HTML-Tabelle und verlinktes PDF-Jahresarchiv für vier H-Gas-Bezirke. Import ab Januar 2024; ältere Gasart-Zuordnungen werden nicht auf die aktuellen Bezirke übertragen.
- **Stadtwerke Neuss:** fortgeschriebenes PDF für den H-Gas-Bezirk Weckhofen/Hoisten/Hammer Brücke und das übrige Netz. Mai bis Juli 2025 bleiben für das übrige Netz wegen unbekannter individueller L-/H-Gas-Umstellungsdaten offen. Für die anderen Monate wird die jeweils gültige veröffentlichte Spalte verwendet.
- **SWE Erfurt Netz:** monatlich verlinkte PDFs für neun Haushaltsbezirke (ohne GuD-Kraftwerk). Bis Juli 2026 gilt der ausdrücklich gemeinsame Bezirk 01; nur die Diagonale der zwölfmonatigen Abrechnungsmatrix enthält einzelne Monatswerte. Ab August 2026 wird die individuelle Bezirkstabelle verwendet. Einspeise- und Bilanzierungsbrennwerte werden nicht ersatzweise verwendet.
- PDF-Verarbeitung mit fest versioniertem pypdf, ohne OCR oder externe Programme. Offizielle Links, Dateigrößen, Layouts, Monate und Bezirke werden geprüft; fehlerhafte Veröffentlichungen überschreiben keine vorhandenen Cachewerte. Keine Kundenkennungen nötig.

## P6.4 – Energienetze Mittelrhein

Die Brennwertbezirksnummer in der öffentlichen Zuordnungstabelle auf der
[Veröffentlichungsseite](https://www.energienetze-mittelrhein.de/erdgasnetz/brennwertberechnung/)
ermitteln. Adresse oder MaLo nur lokal nachschlagen; GCV benötigt lediglich
die öffentliche Bezirksnummer. Die Arbeitsmappe enthält Monatsblätter; das
neueste Blatt kann einen generischen Namen haben. Der Parser prüft die
Datumszellen, die Brennwertspalte und die exakte Bezirksnummer; widersprüchliche
oder fehlerhafte Veröffentlichungen werden verworfen. Fehlende historische
Bezirke werden nicht ergänzt. Bei einem Wechsel des Brennwertbezirks muss
die historische Zuordnung vor der Interpretation nachimportierter Werte
geprüft werden.

## P6.4b – Netze BW

Die Postleitzahl eingeben und bestätigen. Der offizielle Adressdienst des
[öffentlichen Rechners](https://www.netze-bw.de/unternehmen/veroeffentlichungen/gasbrennwert-auskunft)
ermittelt den Ort; bei mehreren Orten erscheint eine Auswahl. Anschließend
die Straße aus der durchsuchbaren offiziellen Liste auswählen und die
Hausnummer ergänzen. Unbekannte Orte und Straßen werden nicht akzeptiert.
Bei einem Ausfall des Adressdienstes kann die Abfrage wiederholt werden;
eine nicht bestätigte Adresse wird nicht angelegt. Die Adresse wird im HA-Konfigurationseintrag
gespeichert und an die offizielle JSON-Schnittstelle des Netzbetreibers übertragen.
Sie wird weder in GCV-Diagnosedaten noch in automatisch erzeugten Entitäts-
oder Gerätenamen ausgegeben. Die öffentliche Browserkonfiguration wird ohne
Ausführung von Skripten ausgelesen; der Subscription-Key steht nicht im Quellcode.
Die Source prüft die zurückgegebene Adresse und Netzbetreiberzuständigkeit
und fragt jeden vollständigen Kalendermonat einzeln ab. Ein mengengewichteter
Mehrmonatswert wird niemals als Monatswert importiert. Die Rechnerauskunft
ist rechtlich nicht bindend. Der MaLo-Abruf ist noch nicht praktisch validiert
und deshalb nicht aktiviert; die Zustandszahl wird der Gasabrechnung entnommen.


## Fehlersuche und Deinstallation

- **Brennwert veraltet oder zwischengespeichert:** Veröffentlichungen erfolgen
  nicht immer direkt zum Monatswechsel. Der letzte gültige Wert bleibt mit
  entsprechendem Datenstatus verfügbar. Die nächste tägliche Abfrage oder ein
  manuelles Neuladen versucht den Abruf erneut.
- **Gasenergie/Kosten nicht verfügbar:** Prüfe, ob die Umrechnung aktiviert
  ist, die Zustandszahl vorliegt und die gewählte Entität eine stündliche
  Summenstatistik in m³ besitzt. Der Recorder muss aktiv sein und die Entität
  aufzeichnen. Die erste Stunde dient als Basis.
- **Fehler melden:** Unter Geräte & Dienste die GCV-Diagnosedaten herunterladen.
  Keine echten MeLo/MaLo, Adressen, Rechnungen oder HTTP-Rohdaten veröffentlichen.
  Provider können ihre öffentlichen Datenformate ohne Vorankündigung ändern.
- **Deinstallation:** Zuerst unter Geräte & Dienste die GCV-Konfigurationen
  entfernen, danach das Repository in HACS deinstallieren und HA neu starten.
  Entferne GCV-Statistiken zuvor aus dem Energie-Dashboard bzw. ersetze sie
  durch die gewünschte Quelle. Die vorhandenen Zähler und ihre Statistiken
  bleiben unverändert. GCV-eigene Langzeitstatistiken bleiben absichtlich
  erhalten und können bei Bedarf unter Entwicklerwerkzeuge → Statistik
  gelöscht werden; die lokalen historischen Ledger bleiben ebenfalls in
  HA-Speicherdateien erhalten. Die Eintrags-Brennwertcachedatei wird entfernt.
  Ein neuer Eintrag hat eine neue Statistik-ID; vorhandene Statistiken werden
  nicht automatisch zugeordnet. Vor manueller Speicherbereinigung ein Backup
  anlegen; keine aktive HA-Speicherdatei bearbeiten.
