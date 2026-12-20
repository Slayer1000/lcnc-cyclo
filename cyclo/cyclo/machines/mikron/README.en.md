# Mikron VCE 1000 – geometry

[Deutsch](README.md) · **English**

Meshed per assembly (gmsh/OpenCASCADE) from `4achs.step` (Autodesk export of the author's own machine)
and simplified (fast-simplification): `<part>.stl` fine for vismach and the machine view of
LCNC-Cyclo (OpenGL, smooth shading with edges), `<part>_grob.stl` for the collision check and as a
fallback without OpenGL. Coordinates as in the CAD
(spindle nose at 0,0,0, table centre below it); the position per axis is set by `mikron()` in
`../__init__.py`.

| File | Assembly | Link |
|---|---|---|
| maschinenkoerper | machine body (bed + column) | fixed |
| y_achse | Y_Achse | Y |
| x_achse | X_Achse (table) | X |
| grundplatte_z, zwischenstueck, achse_micron | Z head with rotary axis | Z |
| flanschplatte, spindelkopf | swivel head | B |

The component `haas_vf_3_z_axis_head_v2` from the STEP does not belong to the machine (left over in the CAD) and is
not taken over.

Regenerate: `cyclo/tools/step2stl.py 4achs.step cyclo/cyclo/machines/mikron`
