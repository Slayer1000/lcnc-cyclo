# Simulation machine F5-KK-CA-G – Fork head C/A

[Deutsch](README.md) · **English**

Like F3, without rotary axes in the table: a fork head turns with C about Z and tilts the spindle with A (about X, ±110°) in the fork. Pivot point 150 mm above the spindle nose.

Kinematics: `cyclokins` (switchable: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` direct axes).
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `f5_kk_ca_g`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F5-KK-CA-G_FASENBLOCK.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40: circular pocket, four 6 × 45° chamfers (the head tilts, TCPM) and a hole tilted by 30°.

| File | Purpose |
|---|---|
| `cyclo_F5-KK-CA-G.ini` | Start with LCNC-Cyclo (command `cyclo-F5-KK-CA-G`) |
| `cyclo_F5-KK-CA-G.var.vorlage` | Datum G54 X0 Y0 Z-450 (machine coordinates of the spindle nose); created as `cyclo_F5-KK-CA-G.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54.
