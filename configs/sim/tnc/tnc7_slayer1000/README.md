# Slayer_1000 – Simulation der eigenen Maschine

Achsen, Verfahrwege, Kinematik und Pivotlänge wie in `Slayer_1000.ini` / `Slayer_1000.hal`
(5axiskins `coordinates=xyzbcw`, C und W nur für die Kinematik, M428 = TCP, M429 = Achsen
direkt). Das 3D-Modell (vismach und Maschinenansicht der TNC-Oberfläche) stammt aus
`4achs.step` und liegt als STL je Baugruppe in `tnc/tnc7/machines/slayer1000/`.

    linuxcnc configs/sim/tnc/tnc7_slayer1000/tnc7_slayer1000.ini

## Zwei Maße bitte an der Maschine prüfen

Das CAD-Modell steht mit der Spindelnase auf der Tischmitte. Welche Achsstellung das ist, steht
nicht im CAD; angenommen ist in `tnc/tnc7/machines/__init__.py` (`slayer1000()`):

| Wert | Annahme | Bedeutung |
|---|---|---|
| `CAD_X`, `CAD_Y` | 512,5 / 262 | Achsstellung X/Y, bei der die Tischmitte unter der Spindel steht |
| `NOSE_TABLE_Z0` | 680 mm | Abstand Spindelnase – Tischoberfläche bei Z 0 (bei Z −580 also 100 mm) |

Mit den echten Werten stimmen Endschalter- und Kollisionsprüfung der Simulation.
Im CAD liegt die B-Achse 101 mm über der Spindelnase, die HAL rechnet mit 103,757 mm; für die
Kinematik gilt der HAL-Wert.
