# B-Achse (Schwenkkopf) von Mesa auf EtherCAT

Antrieb: Harmonic Drive FHA-40 am Verstärker HA-220. Der Verstärker liefert den
Encoder schon aufbereitet als RS422 und erwartet einen Sollwert ±10 V.
Beides läuft über den 25-poligen Sub-D **ZA2 („Achse 3")**, bisher zur Mesa 7i77.

Neu:

| Klemme | Name in HAL | Aufgabe |
|---|---|---|
| EL5101 | `lcec.0.EL5101_B` | Encoder A/B/C (RS422), zählt vierfach wie die Mesa |
| EL4132 | `lcec.0.EL4132_B` | Sollwert ±10 V, Kanal 1 (Kanal 2 frei) |

Die Reglerfreigabe bleibt wie bisher über KA3 an `EL2008_S1.dout-0`.

## Wo die Klemmen hinkommen

Eigener neuer Block **ganz vorne am Strang** (Dez. 2026), so wie `ethercat slaves` ihn zeigt:

```
 0 EK1100_B | 1 EL1018_B1 | 2 EL1018_B2 | 3 EL2008_B1 | 4 EL2008_B2 | 5 EL4132_B | 6 EL5101_B | 7 EL6751 (neu)
 8 EK1100_Schaltschrank ... 15 EL6751_XYZ (alt, X/Y/Z)
16 EK1100_Maschine ... 22 EP2318bZA
```

Die neue EL6751 (Platz 7) ist für die B-Achse am ecoVARIO gedacht und noch nicht
konfiguriert, sie bleibt in PREOP.

Die alte EL6751 für X/Y/Z hat jetzt einen festen Namen: `lcec.0.EL6751_XYZ.…`
statt `lcec.0.7.…`. Damit ist es egal, auf welchem Busplatz sie steckt.
Wer eigene Halshow- oder HAL-Dateien hat, muss `lcec.0.7.` dort genauso ersetzen.

Steckt die EL5101 nicht direkt hinter einer Klemme mit Powerkontakten, an der
EL5101 unten **2' = +24 V** und **3' = 0 V** direkt anklemmen.

## Klemmenplan ZA2 → EtherCAT

Gegenstück zum Original-Stecker ZA2: 25-pol. Sub-D-Klemmadapter (Hutschiene),
gleiche Bauform wie die Buchse jetzt am Mesa-Gehäuse.

| ZA2 Pin | Signal | Klemme | Klemmstelle |
|---|---|---|---|
| 6 | A | EL5101 | 1 (A) |
| 5 | A' (/A) | EL5101 | 5 (/A) |
| 10 | B | EL5101 | 2 (B) |
| 9 | B' (/B) | EL5101 | 6 (/B) |
| 19 | Z | EL5101 | 3 (C) |
| 18 | Z' (/Z) | EL5101 | 7 (/C) |
| 21 | 0 V Geber | EL5101 | 5' (0 V Geberversorgung) |
| 11 | Schirm | EL5101 | 8' (Shield) |
| 16 | Sollwert ±10 V | EL4132 | 1 (Output 1) |
| 15 | 0 V Sollwert | EL4132 | 3 (GND) |
| – | Schirm Sollwertleitung | EL4132 | 4 (Shield) |

**Nicht anklemmen:**

- EL5101 1' (+5 V): der HA-220 versorgt den Geber selbst.
- EL5101 4 (Latch) und 8 (Gate).
- EL4132 2 und 6 (ohne Funktion, laut Beckhoff frei lassen).
- ZA2 12, 13, 23, 24, 25: Achskennung, im Stecker gebrückt, wird nicht gebraucht.

Die Pins sind aus dem Schaltplan MAKA 320160 Blatt 9 gelesen. Vor dem Anklemmen
mit dem Durchgangsprüfer bestätigen.

## Umklemmen direkt von der Mesa 7i77

Wer die Drähte vom vorhandenen Sub-D-Adapter einfach von der 7i77 auf die Klemmen
umsetzt (Pinbelegung aus dem 7I77-Handbuch):

Farben: grünes Kabel laut MAKA-Plan (Paare ws/br, gr/rs, gn/ge, bl/rt) und am Foto
der 7i77 gegengeprüft. Violettes Kabel steckt an DRV 0 (TB5 Pin 1–4, Pin 1 an der Platinenkante):
rot auf Pin 4 (AOUT0), grün auf Pin 3 (GND), Pin 1/2 (ENA0) sind frei.

| 7i77 | Signal | Farbe | → | Klemme |
|---|---|---|---|---|
| TB3-1 | QA0 (A) | weiß | → | EL5101 1 |
| TB3-2 | /QA0 | braun | → | EL5101 5 |
| TB3-4 | QB0 (B) | grau | → | EL5101 2 |
| TB3-5 | /QB0 | rosa | → | EL5101 6 |
| TB3-7 | IDX0 (Z) | grün | → | EL5101 3 |
| TB3-8 | /IDX0 | gelb | → | EL5101 7 |
| TB3-3 | GND | blau (+ rot, falls vorhanden) | → | EL5101 5' |
| TB3-6 | +5V | – | → | **nicht anklemmen**, isolieren |
| Schirm grünes Kabel | | | → | EL5101 8' |
| TB5-4 | AOUT0 (±10 V) | rot | → | EL4132 1 |
| TB5-3 | GND | grün | → | EL4132 3 |
| Schirm violettes Kabel | | | → | EL4132 4 |

ENA0 (`analogena`) war in der HAL gesetzt, an TB5 Pin 1/2 ist aber nichts
angeschlossen. Die Reglerfreigabe läuft nur über KA3 (`EL2008_S1.dout-0`).

Einzelne blaue Ader von 7i77 OUT 8–15 auf ZA2 Pin 12 (Achskennung): nie in der HAL
verwendet, abklemmen und isolieren.

## HAL / ethercat-conf.xml

- `ethercat-conf.xml`: neuer Block vorne (idx 0–7), alle anderen Teilnehmer +8,
  alte EL6751 heißt `EL6751_XYZ`.
- `Mikron.hal` Abschnitt `AXIS B JOINT 3`: Sollwert auf
  `lcec.0.EL4132_B.aout-0-value`, Encoder auf `lcec.0.EL5101_B.enc-pos`,
  Index auf `enc-index-c-enable`. `aout-0-scale` = `OUTPUT_SCALE`,
  `enc-pos-scale` = `ENCODER_SCALE` (beide unverändert aus der INI).
- `analogena` der 7i77 fällt weg.

Seit 22.12.2026 ist die Mesa ganz ausgebaut (`#MESA` in Mikron.hal):

| vorher Mesa | jetzt |
|---|---|
| 7i77 input-22 (Not-Aus, `-not`) | noch offen, Software-Schleife `iocontrol.0.user-enable-out`; geplant `EL1018_B1` Eingang 1 |
| 7i76E output-11 Relais Zentralschmierung | `EL2008_B1` Ausgang 1 (Klemme 1) |
| 7i76E output-12 Relais Schütz Spindelumrichter | `EL2008_B1` Ausgang 2 (Klemme 2) |
| 7i76E output-00 alte Z-Bremse | entfällt (war nicht in Betrieb) |
| Spindel analog / analogin0 | entfällt (USS) |

## Erste Inbetriebnahme

1. Für den ersten Start in `Mikron.ini [JOINT_3]` vorsichtig einstellen:
   `FERROR = 1.0`, `MIN_FERROR = 0.5`, `MAX_OUTPUT = 2.0`.
   Läuft die Achse falsch herum los (Encoder verdreht), stoppt der Schleppfehler sofort.
2. Starten, Maschine **nicht** einschalten. In Halshow prüfen:
   `lcec.0.EL5101_B.enc-count` und `lcec.0.EL4132_B.aout-0-value` sind vorhanden.
3. Maschine ein, B **nicht** referenzieren, mit kleinem Vorschub tippen.
   B fährt ruhig in die richtige Richtung: gut. Schleppfehler sofort: in
   `Mikron.ini` nur bei `ENCODER_SCALE` das Vorzeichen umdrehen
   (-1666.667 → 1666.667), `OUTPUT_SCALE` bleibt.
4. Referenzfahrt B. Steht die Position nach der Referenz anders als vorher,
   `HOME_OFFSET` nachstellen.
5. Driftet B im Stillstand: `lcec.0.EL4132_B.aout-0-offset` in kleinen Schritten
   (0.0005 = 5 mV) setzen.
6. Danach `FERROR`, `MIN_FERROR` und `MAX_OUTPUT` zurück auf die alten Werte
   (10 / 10 / 7.5).
