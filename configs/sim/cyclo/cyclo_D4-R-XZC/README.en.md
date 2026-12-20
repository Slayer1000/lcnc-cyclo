# Simulation machine D4-R-XZC – Lathe with turret and C

[Deutsch](README.md) · **English**

Like D4-R-XYZC, but without a Y axis: the turret moves X and Z, the spindle is positionable as C axis. Programmed in radius (G8). Tool lengths are 0.

Kinematics: `trivkins`.
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `d4_r_xzc`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/D4-R-XZC_WELLE.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Shaft from Ø 50 × 91: facing, Ø 44 and spigot Ø 30 with chamfer, two radial cross holes Ø 6.

| File | Purpose |
|---|---|
| `cyclo_D4-R-XZC.ini` | Start with LCNC-Cyclo (command `cyclo-D4-R-XZC`) |
| `cyclo_D4-R-XZC.var.vorlage` | Datum G54 X0 Y0 Z0 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_D4-R-XZC.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
