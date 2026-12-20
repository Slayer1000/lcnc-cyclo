# Simulation machine F5-KT-B45C – Nutating head, rotary table C

[Deutsch](README.md) · **English**

Nutating head: the B axis is inclined by 45° (between Y and Z), B 180° puts the spindle horizontal. Plus a rotary table C in the middle of the table.

Kinematics: `cyclokins` (switchable: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` direct axes).
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `f5_kt_b45c`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F5-KT-B45C_FASENBLOCK.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40: circular pocket, four 6 × 45° chamfers (nutating head and rotary table together) and a hole tilted by 30°.

| File | Purpose |
|---|---|
| `cyclo_F5-KT-B45C.ini` | Start with LCNC-Cyclo (command `cyclo-F5-KT-B45C`) |
| `cyclo_F5-KT-B45C.var.vorlage` | Datum G54 X0 Y0 Z-360 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_F5-KT-B45C.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
