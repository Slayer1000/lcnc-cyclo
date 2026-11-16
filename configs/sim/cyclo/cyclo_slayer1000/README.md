# Slayer_1000 – Simulation der eigenen Maschine

Achsen, Verfahrwege und Pivotlänge wie in `Slayer_1000.ini` / `Slayer_1000.hal`. Kinematik:
`xyzbh-kins sparm=identityfirst` (4 Achsen XYZB, Start ohne TCP, M428 = TCP ein, M429 = Achsen
direkt; Pivotlänge `xyzbh-kins.pivot-length` 103,757 mm). Die Geometrie ist dieselbe wie
`5axiskins` bei C = 0, das an der Maschine noch läuft (dort mit den Hilfsachsen C und W und
`pivotsum.in0`); die Umstellung der Maschine folgt. Das 3D-Modell (Maschinenansicht von LCNC-Cyclo) stammt aus
`4achs.step` und liegt als STL je Baugruppe in `cyclo/cyclo/machines/slayer1000/`.

    linuxcnc configs/sim/cyclo/cyclo_slayer1000/cyclo_slayer1000.ini

## Lage des CAD-Modells (an der Maschine gemessen)

Das CAD-Modell steht mit der Spindelnase auf der Tischmitte. Die Achsstellung dazu ist an der
Maschine gemessen (Skizze vom 13.11.2026) und in `cyclo/cyclo/machines/__init__.py`
(`slayer1000()`) eingetragen:

| Wert | Messung | Bedeutung |
|---|---|---|
| `CAD_X`, `CAD_Y` | 510 / 281 | Spindel über den Tischecken bei X −1 / 1021, Y +1 / 561 → Tischmitte |
| `NOSE_TABLE_Z0` | 699 mm | Spindelnase – Tischoberfläche 700 mm bei Z+1 (bei Z −580 also 119 mm) |

Hinweis: Die Eckpunkte liegen teils außerhalb der Software-Endschalter aus `Slayer_1000.ini`
(X 0…1025, Y 0…524, Z −580…0). Die Simulation verwendet die Endschalter der INI.

## Werkstück-Nullpunkt und Spannmittel

Die Spindelnase kommt bei Z −580 nur bis 119 mm über den Tisch. Ein flach aufgelegtes Teil
erreichen kurze Werkzeuge deshalb nicht. Die Simulation nimmt ein **Spannmittel von 100 mm** an
(Schraubstock, `fixture_height` in `slayer1000()`): Rohteil-Unterkante 100 mm über dem Tisch,
mittig auf der Tischmitte. Passend dazu setzt `cyclo_slayer1000.var` den Nullpunkt **G54
X460 Y231 Z−579** – Werkstück-Nullpunkt links vorne oben für die Beispiele mit Rohteil
100 × 100 × 20 (`BLK FORM` X0…100, Y0…100, Z−20…0). An der echten Maschine setzt du den
Bezugspunkt wie gewohnt per Antasten.

Werkzeugwechsel ist wie in `Slayer_1000.hal` manuell; vor `TOOL CALL` mit
`L Z-10 R0 FMAX M91` in Maschinenkoordinaten hochfahren (`G53 G0 Z-10`).

Im CAD liegt die B-Achse 101 mm über der Spindelnase, die HAL rechnet mit 103,757 mm; für die
Kinematik gilt der HAL-Wert.
