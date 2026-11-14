# Slayer_1000 – Geometrie

Aus `4achs.step` (Autodesk-Export der eigenen Maschine) je Baugruppe vernetzt (gmsh/OpenCASCADE)
und vereinfacht (fast-simplification): `<teil>.stl` fein für vismach, `<teil>_grob.stl` für die
Maschinenansicht und die Kollisionsprüfung der TNC-Oberfläche. Koordinaten wie im CAD
(Spindelnase bei 0,0,0, Tischmitte darunter); die Lage je Achse setzt `slayer1000()` in
`../__init__.py`.

| Datei | Baugruppe | Glied |
|---|---|---|
| maschinenkoerper | Maschinenkörper (Bett + Ständer) | fest |
| y_achse | Y_Achse | Y |
| x_achse | X_Achse (Tisch) | X |
| haas_vf_3_z_axis_head_v2, grundplatte_z, zwischenstueck, achse_micron | Z-Kopf mit Drehachse | Z |
| flanschplatte, spindelkopf | Schwenkkopf | B |

Neu erzeugen: `cyclo/tools/step2stl.py 4achs.step cyclo/cyclo/machines/slayer1000`
