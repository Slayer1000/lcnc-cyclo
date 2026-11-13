# Slayer_1000 – Simulation der eigenen Maschine

Achsen, Verfahrwege, Kinematik und Pivotlänge wie in `Slayer_1000.ini` / `Slayer_1000.hal`
(5axiskins `coordinates=xyzbcw`, C und W nur für die Kinematik, M428 = TCP, M429 = Achsen
direkt). Das 3D-Modell (vismach und Maschinenansicht der TNC-Oberfläche) stammt aus
`4achs.step` und liegt als STL je Baugruppe in `tnc/tnc7/machines/slayer1000/`.

    linuxcnc configs/sim/tnc/tnc7_slayer1000/tnc7_slayer1000.ini

## Lage des CAD-Modells (an der Maschine gemessen)

Das CAD-Modell steht mit der Spindelnase auf der Tischmitte. Die Achsstellung dazu ist an der
Maschine gemessen (Skizze vom 13.11.2026) und in `tnc/tnc7/machines/__init__.py`
(`slayer1000()`) eingetragen:

| Wert | Messung | Bedeutung |
|---|---|---|
| `CAD_X`, `CAD_Y` | 510 / 281 | Spindel über den Tischecken bei X −1 / 1021, Y +1 / 561 → Tischmitte |
| `NOSE_TABLE_Z0` | 699 mm | Spindelnase – Tischoberfläche 700 mm bei Z+1 (bei Z −580 also 119 mm) |

Hinweis: Die Eckpunkte liegen teils außerhalb der Software-Endschalter aus `Slayer_1000.ini`
(X 0…1025, Y 0…524, Z −580…0). Die Simulation verwendet die Endschalter der INI.

Im CAD liegt die B-Achse 101 mm über der Spindelnase, die HAL rechnet mit 103,757 mm; für die
Kinematik gilt der HAL-Wert.
