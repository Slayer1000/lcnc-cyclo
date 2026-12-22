# Simulation machine F5-KK-CB-G – Fork head C/B

[Deutsch](README.md) · **English**

Like F3, but without rotary axes in the table: a fork head turns with C about Z and tilts the spindle with B (±110°) in the fork. Pivot point 150 mm above the spindle nose. W is only a kinematics axis (tool extension) and stays at 0.

Kinematics: `5axiskins` (switchable: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` direct axes).
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `f5_kk_cb_g`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F5-KK-CB-G_FASENBLOCK.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40 as on F5-TT-AC: circular pocket, four 6 × 45° chamfers simultaneously with TCPM (the head tilts) and a hole tilted by 30°.

| File | Purpose |
|---|---|
| `cyclo_F5-KK-CB-G.ini` | Start with LCNC-Cyclo (command `cyclo-F5-KK-CB-G`) |
| `cyclo_F5-KK-CB-G.var.vorlage` | Datum G54 X0 Y0 Z-450 (machine coordinates of the spindle nose); created as `cyclo_F5-KK-CB-G.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54.
