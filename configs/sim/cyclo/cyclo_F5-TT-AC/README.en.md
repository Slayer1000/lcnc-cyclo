# Simulation machine F5-TT-AC – Trunnion A/C

[Deutsch](README.md) · **English**

Like F3, plus a trunnion A (about X, −110…+30°) with rotary table C. The A and C axes intersect at the top centre of the rotary table.

Kinematics: `xyzac-trt-kins` (switchable: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` direct axes).
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `f5_tt_ac`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F5-TT-AC_FASENBLOCK.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40: circular pocket, four 6 × 45° chamfers simultaneously with TCPM (table tilted) and a hole tilted by 30°.

| File | Purpose |
|---|---|
| `cyclo_F5-TT-AC.ini` | Start with LCNC-Cyclo (command `cyclo-F5-TT-AC`) |
| `cyclo_F5-TT-AC.var.vorlage` | Datum G54 X0 Y0 Z-220 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_F5-TT-AC.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
