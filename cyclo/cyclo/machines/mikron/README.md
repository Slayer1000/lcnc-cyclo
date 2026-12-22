# Mikron VCE 1000 – Geometrie

**Deutsch** · [English](README.en.md)

Aus `4achs.step` (Autodesk-Export der eigenen Maschine) je Baugruppe vernetzt (gmsh/OpenCASCADE)
und vereinfacht (fast-simplification): `<teil>.stl` fein für vismach und die Maschinenansicht von
LCNC-Cyclo (OpenGL, weich schattiert mit Kanten), `<teil>_grob.stl` für die Kollisionsprüfung und als
Rückfall ohne OpenGL. Koordinaten wie im CAD
(Spindelnase bei 0,0,0, Tischmitte darunter); die Lage je Achse setzt `mikron()` in
`../__init__.py`.

| Datei | Baugruppe | Glied |
|---|---|---|
| maschinenkoerper | Maschinenkörper (Bett + Ständer) | fest |
| y_achse | Y_Achse | Y |
| x_achse | X_Achse (Tisch) | X |
| grundplatte_z, zwischenstueck, achse_micron | Z-Kopf mit Drehachse | Z |
| flanschplatte, spindelkopf | Schwenkkopf | B |

Das Bauteil `haas_vf_3_z_axis_head_v2` aus dem STEP gehört nicht zur Maschine (Rest im CAD) und wird
nicht übernommen.

Neu erzeugen: `cyclo/tools/step2stl.py 4achs.step cyclo/cyclo/machines/mikron`
