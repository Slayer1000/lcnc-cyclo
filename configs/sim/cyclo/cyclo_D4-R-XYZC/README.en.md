# Simulation machine D4-R-XYZC – Lathe with turret, Y and C

[Deutsch](README.md) · **English**

Lathe: spindle axis = Z (horizontal), X = radius (tool comes from above), disc turret with driven tools, Y axis, spindle positionable as C axis. Programmed in radius (G8). Tool lengths are 0 (tip = reference point in the turret).

Kinematics: `trivkins`.
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `d4_r_xyzc`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/D4-R-XYZC_WELLE.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Shaft from Ø 50 × 91 in a four-jaw chuck: facing, Ø 44 and spigot Ø 30 with chamfer, two flats with the driven mill (C 0° and 180°), radial cross hole Ø 6.

| File | Purpose |
|---|---|
| `cyclo_D4-R-XYZC.ini` | Start with LCNC-Cyclo (command `cyclo-D4-R-XYZC`) |
| `cyclo_D4-R-XYZC.var.vorlage` | Datum G54 X0 Y0 Z0 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_D4-R-XYZC.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
