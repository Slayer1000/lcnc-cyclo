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

Im Schaltschrank-Strang (EK1100_Schaltschrank) **rechts hinter die EL6751**
(CANopen-Master für X/Y/Z), also als letzte Klemmen vor der Endklemme:

```
EK1100 | EL2008 | EL2008 | EL1008 | EL1008 | EL1008 | EL2622 | EL6751 | EL5101 | EL4132 | EL9011
```

Warum genau dort: die EL6751 muss Busplatz 7 behalten, sonst stimmen die
HAL-Namen `lcec.0.7.X-…` nicht mehr. Alle Teilnehmer dahinter rutschen um zwei
Plätze nach hinten, das ist in `ethercat-conf.xml` schon eingetragen.

Ob die EL6751 die 24-V-Powerkontakte durchreicht, ist nicht sicher. Darum an der
EL5101 unten **2' = +24 V** und **3' = 0 V** direkt anklemmen (gleiche 24 V wie
der Schaltschrank-Strang). Die EL4132 braucht keine 24 V.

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

## HAL / ethercat-conf.xml

- `ethercat-conf.xml`: `EL5101_B` (idx 8) und `EL4132_B` (idx 9) hinter der EL6751,
  alle Teilnehmer dahinter +2.
- `Mikron.hal` Abschnitt `AXIS B JOINT 3`: Sollwert auf
  `lcec.0.EL4132_B.aout-0-value`, Encoder auf `lcec.0.EL5101_B.enc-pos`,
  Index auf `enc-index-c-enable`. `aout-0-scale` = `OUTPUT_SCALE`,
  `enc-pos-scale` = `ENCODER_SCALE` (beide unverändert aus der INI).
- `analogena` der 7i77 fällt weg.

Die Mesa bleibt vorerst geladen (Not-Aus input-22, Relais, analogin0, Spindel).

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
