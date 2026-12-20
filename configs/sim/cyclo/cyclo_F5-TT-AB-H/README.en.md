# Simulation machine F5-TT-AB-H – Horizontal, trunnion A, rotary table B

[Deutsch](README.md) · **English**

Horizontal machining centre: horizontal spindle (machine Z horizontal, Y vertical), the travelling column moves X/Y/Z. On the bed a trunnion A (about X, −30…+100°) with rotary table B (about Y); both axes intersect at the top centre of the rotary table. An 80 mm high tombstone raises the workpiece.

Kinematics: `cyclokins` (switchable: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` direct axes).
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `f5_tt_ab_h`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F5-TT-AB-H_FASENWUERFEL.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Cube 60 × 60 × 40 on the tombstone: circular pocket in the front face, three 6 × 45° chamfers (table tilts, TCPM) and a hole tilted by 30°.

| File | Purpose |
|---|---|
| `cyclo_F5-TT-AB-H.ini` | Start with LCNC-Cyclo (command `cyclo-F5-TT-AB-H`) |
| `cyclo_F5-TT-AB-H.var.vorlage` | Datum G54 X0 Y-300 Z-500 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_F5-TT-AB-H.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
