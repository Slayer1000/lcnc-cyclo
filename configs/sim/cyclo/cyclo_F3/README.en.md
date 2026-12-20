# Simulation machine F3 – 3-axis mill (cross table)

[Deutsch](README.md) · **English**

Cross-table mill, column at the back. Table X 600, saddle Y 400, spindle Z 500.

Kinematics: `trivkins`.
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `f3`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F3_DECKEL.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Cover 100 × 80 × 30: face milling, rectangular pocket, circular pocket, 4 holes.

| File | Purpose |
|---|---|
| `cyclo_F3.ini` | Start with LCNC-Cyclo (command `cyclo-F3`) |
| `cyclo_F3.var.vorlage` | Datum G54 X0 Y0 Z-420 (machine coordinates of the spindle nose); created as `cyclo_F3.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54.
