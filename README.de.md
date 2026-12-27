# Gas Calorific Value (GCV)

Home-Assistant-Integration zum automatischen Abruf monatlicher Gasbrennwerte der Netzbetreiber. Erster Anbieter: inetz GmbH. Unabhängiges Projekt.

**Entwicklungsstand P1 – noch kein Release, nicht produktiv installieren.**

Über Geräte & Dienste wird eine Lieferstelle hinzugefügt: inetz oder manuell. Bei inetz die 33-stellige Messlokations-ID der Gasrechnung angeben. Zustandszahl und Ersatzbrennwert sind optional. Zahlenparameter können später geändert werden; für einen anderen Anbieter oder eine andere Messlokation bitte einen neuen Eintrag anlegen. Mehrere Lieferstellen möglich.

Die Integration fragt täglich die letzten zwölf abgeschlossenen Monate ab und hält veröffentlichte Werte lokal im Cache. Sie stellt Brennwert, Bezugsmonat, Datenstatus, letzte erfolgreiche Abfrage, Zustandszahl und Umrechnungsfaktor zur Verfügung. Ohne Zustandszahl bleiben die beiden zugehörigen Sensoren unbekannt. Die Bestandsentitäten bleiben unverändert. **Die Verbrauchsumrechnung m³ → kWh folgt erst in P2.**

Der inetz-Monatsbrennwert ist laut Anbieter ein Orientierungswert. Für den laufenden Monat wird der Vormonatswert nicht als endgültig ausgegeben: Der jeweils letzte veröffentlichte Wert ist vorläufige Grundlage. Der Datenstatus unterscheidet Vormonat, ältere Daten, Cache, manuelle Werte und Ersatzwerte. Mehrmonatige Abrechnungen können durch Mengengewichtung abweichen. Keine verbindliche Abrechnungsrechnung.

Die Messlokation wird in der HA-Konfiguration gespeichert und nur zur Abfrage über HTTPS an inetz übertragen. Keine echten Kennungen in Git, Diagnosen oder Testdaten; keine Rohdaten von HTTP-Anfragen öffentlich teilen. Die Webschnittstelle hat keine öffentlich dokumentierte Stabilitätsgarantie.

Für Installation und Tests siehe [README.md](README.md) und [Projektauftrag](PROJECT.md).
