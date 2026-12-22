# Simulation machine F5-KK-CB-E – Single-sided head C/B

[Deutsch](README.md) · **English**

Like F5-KK-CB-G, but supported on one side: the B axis lies 60 mm beside the spindle axis (offset in X). When tilting, the spindle moves sideways with it; the kinematics compensates for this.

Kinematics: `cyclokins` (switchable: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` direct axes).
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `f5_kk_cb_e`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F5-KK-CB-E_FASENBLOCK.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40 as on F5-KK-CB-G.

| File | Purpose |
|---|---|
| `cyclo_F5-KK-CB-E.ini` | Start with LCNC-Cyclo (command `cyclo-F5-KK-CB-E`) |
| `cyclo_F5-KK-CB-E.var.vorlage` | Datum G54 X0 Y0 Z-450 (machine coordinates of the spindle nose); created as `cyclo_F5-KK-CB-E.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54.
