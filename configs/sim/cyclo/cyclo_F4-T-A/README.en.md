# Simulation machine F4-T-A – Indexing head A (horizontal)

[Deutsch](README.md) · **English**

Like F3, plus a horizontal indexing head A (axis ∥ X) with chuck and tailstock. The A axis positions only (no TCP kinematics).

Kinematics: `trivkins`.
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `f4_t_a`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F4-T-A_WELLE.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Square shaft 50 × 50 × 120: spigot 40 × 40 faced from four sides (A 0/90/180/270), keyway, cross hole.

| File | Purpose |
|---|---|
| `cyclo_F4-T-A.ini` | Start with LCNC-Cyclo (command `cyclo-F4-T-A`) |
| `cyclo_F4-T-A.var.vorlage` | Datum G54 X-150 Y0 Z-290 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_F4-T-A.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
