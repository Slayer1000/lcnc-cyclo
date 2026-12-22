# Mikron VCE 1000 – Simulation der eigenen Maschine

**Deutsch** · [English](README.en.md)

Achsen, Verfahrwege und Pivotlänge wie in der alten Mikron-Konfiguration (Axis). Kinematik:
`xyzbh-kins sparm=identityfirst` (4 Achsen XYZB, Start ohne TCP, M428 = TCP ein, M429 = Achsen
direkt; Pivotlänge `xyzbh-kins.pivot-length` 103,757 mm). Die Geometrie ist dieselbe wie
`5axiskins` bei C = 0, das an der Maschine noch läuft (dort mit den Hilfsachsen C und W und
`pivotsum.in0`); die Umstellung der Maschine folgt. Das 3D-Modell (Maschinenansicht von LCNC-Cyclo) stammt aus
`4achs.step` und liegt als STL je Baugruppe in `cyclo/cyclo/machines/mikron/`.

    linuxcnc configs/sim/cyclo/cyclo_MikronSIM/cyclo_MikronSIM.ini

## Lage des CAD-Modells (an der Maschine gemessen)

Das CAD-Modell steht mit der Spindelnase auf der Tischmitte. Die Achsstellung dazu ist an der
Maschine gemessen (Skizze vom 13.11.2026) und in `cyclo/cyclo/machines/__init__.py`
(`mikron()`) eingetragen:

| Wert | Messung | Bedeutung |
|---|---|---|
| `CAD_X`, `CAD_Y` | 510 / 281 | Spindel über den Tischecken bei X −1 / 1021, Y +1 / 561 → Tischmitte |
| `NOSE_TABLE_Z0` | 699 mm | Spindelnase – Tischoberfläche 700 mm bei Z+1 (bei Z −580 also 119 mm) |

Hinweis: Die Eckpunkte liegen teils außerhalb der Software-Endschalter aus der alten Mikron-Konfiguration
(X 0…1025, Y 0…524, Z −580…0). Die Simulation verwendet die Endschalter der INI.

## Werkstück-Nullpunkt und Spannmittel

Die Spindelnase kommt bei Z −580 nur bis 119 mm über den Tisch. Ein flach aufgelegtes Teil
erreichen kurze Werkzeuge deshalb nicht. In der Spannmitteltabelle (*Tabellen → Spannmittel*,
`spannmittel.json`, beim ersten Start aus `spannmittel.json.vorlage` angelegt) ist deshalb ein
**NC-Schraubstock 165** (Grundkörper 115 mm hoch, Öffnung bis 390 mm, Backensatz „Standard (glatt)“)
eingetragen und mittig auf dem Tisch aufgespannt. Das Modell stammt aus
`cyclo/examples/spannmittel/NC_Schraubstock.step`.

Passend dazu setzt `cyclo_MikronSIM.var` (beim ersten Start aus `cyclo_MikronSIM.var.vorlage`
angelegt) den Nullpunkt **G54 X460 Y91 Z−564** – Werkstück-Nullpunkt links vorne oben für die
Beispiele mit Rohteil 100 × 100 × 20 (`BLK FORM` X0…100, Y0…100, Z−20…0), Rohteil am festen
Backen, auf dem Grundkörper. Wer schon eine ältere `cyclo_MikronSIM.var` hat, trägt den G54 von
Hand ein (oder löscht die Datei, dann wird sie neu angelegt). An der echten Maschine setzt du den
Bezugspunkt wie gewohnt per Antasten.

Werkzeugwechsel ist wie in der alten Mikron-Konfiguration manuell; vor `TOOL CALL` mit
`L Z-10 R0 FMAX M91` in Maschinenkoordinaten hochfahren (`G53 G0 Z-10`).

Im CAD liegt die B-Achse 101 mm über der Spindelnase, die HAL rechnet mit 103,757 mm; für die
Kinematik gilt der HAL-Wert.
