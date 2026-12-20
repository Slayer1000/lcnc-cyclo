# Maschinendatenerfassung (MDE)

**Deutsch** · [English](MDE.en.md)

Protokolliert, solange LinuxCNC läuft, Zählerstände eines Energiezählers (Siemens SENTRON PAC3100,
Modbus RTU über RS485) und was die Maschine tut. Laufzeiten lassen sich später auf Projekte buchen.

## Teile

| Teil | Aufgabe |
|---|---|
| `pac-tool` | PAC3100 testen: `show`, `watch`, `scan 801 2 --double`; `dump [--json datei]` zeigt alle Messwerte, Zähler, Einstellungen und Geräteinfo; `set <schlüssel> <wert>` ändert eine Einstellung (vorher Sicherung nach `~/pac_sicherung/`, danach zurücklesen), z. B. `set energiezaehlung Bezug` oder `set i_invert 2` |
| `cyclo-mde` | Dienst, `loadusr -W cyclo-mde` in der HAL; schreibt in `mde.sqlite` neben der INI |
| `cyclo/mde/store.py` | Datenbank: Zählerstände, Sitzungen, Laufzeiten, Projekte, Buchungen, Tarife |
| Cyclo: Tabellen → MDE / Projekte | Laufzeiten ansehen und (auch anteilig, mit Arbeitsschritt und Bemerkung) auf Projekte buchen, Projekte anlegen (Projektnr., Bezeichnung, Auftraggeber, Kundennummer, Lieferant, Bestellnummer, Ansprechpartner, Teil-Nr., Stückzahl, Liefertermin, Bemerkung), Projekt als CSV exportieren, Strompreis mit Gültig-ab-Datum ändern; Reiter *Stromversorgung* zeigt alle PAC-Werte (Spannungen, Ströme, Leistungen je Phase, Leistungsfaktor, Frequenz, Max/Min, Messperiode, Zählerstände), die der Dienst alle 5 s nach `mde_live.json` neben der Datenbank schreibt |

## Einrichten

1. PAC3100 an einen eigenen USB-RS485-Adapter (nicht am USS-Bus des Umrichters):
   Klemme 21 +/B → B (D+), 22 -/A → A (D−), 20 Com → GND des Adapters. Am Busende 120 Ω.
2. Am PAC: Einstellungen → Kommunikation → Modbus RTU, Adresse 126, 19200 Baud, 8N2 (Werkseinstellung).
3. `pac-tool --port /dev/ttyUSB1 show` – Spannungen und Zählerstand müssen zur Anzeige am PAC passen.
   Der PAC3100 hat nur einen Wirkenergiezähler (Offset 801, Double). Was er zählt, steht am Gerät unter
   EINSTELLUNGEN > ENERGIEZÄHLER > WIRKENERGIE (Werkseinstellung SALDO). Für die Kosten **BEZUG**
   einstellen; `pac-tool show` zeigt die Einstellung an.
4. In der INI den Abschnitt `[MDE]` ausfüllen und `HALCMD = loadusr -W cyclo-mde` einschalten
   (Vorlage in `maschinen/Mikron/Mikron.ini`).

## Was gespeichert wird

* alle 60 s und bei jedem Wechsel: Zählerstand Wirk- und Blindenergie, Leistung
* Laufzeit-Abschnitte: `program` (mit Datei, SHA-1, Ergebnis fertig/abgebrochen/Fehler, Pausenzeit,
  Werkzeuge, Werkzeugwechsel, Spitzenleistung), `manual` (MDI/Hand, Spindel an), `idle`, `off`
  (Not-Aus/Maschine aus) und `gap` (Energie, während LinuxCNC nicht lief)
* Kosten: kWh × Strompreis (Tarif mit Gültig-ab-Datum) + optional Maschinenstundensatz für
  `program`/`manual` (ohne Pausen)

„Fertig“ oder „abgebrochen“ wird aus der höchsten erreichten Programmzeile geschätzt: Wer bis kurz vor
das Dateiende kam, gilt als fertig. Not-Aus während des Programms zählt immer als abgebrochen.

## Noch offen

* Auswertung je Zeitraum und PDF-Bericht je Projekt
* Server-Synchronisation (UUIDs und `synced` sind schon vorbereitet)

## Neu anfangen (Zähler und Messdaten auf 0)

1. LinuxCNC beenden (der Dienst `cyclo-mde` muss aus sein).
2. `pac-tool --port … reset alles` – setzt am PAC die Energiezähler und Min/Max auf 0.
3. `cyclo-mde --ini Mikron.ini --reset-data` – löscht Zählerstände, Sitzungen, Laufzeiten und
   Buchungen; Projekte und Strompreise bleiben. Vorher wird `mde.sqlite.<Datum>.bak` angelegt.
4. LinuxCNC starten.
