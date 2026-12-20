# Simulation machine F6-KKT-BC-C-H – Plate head B + C90, horizontal spindle, rotary table C

[Deutsch](README.md) · **English**

6-axis mill: plate swivel head B (about −Y) on the Z slide, below it a right-angle head C90 (LinuxCNC A, vertical axis) with a horizontal spindle (tool at B 0°/A 0° towards −X, B 90° = vertical), rotary table C. Tool lengths are 0: the reference point is 60 mm in front of the spindle nose (without TCP the tool length compensation G43 of LinuxCNC only acts in Z, but the spindle is horizontal). The example programs therefore switch TCPM on before the first machining. Six axes for five degrees of freedom: when orienting the tool (PLANE, TCPM) the rotary table C stays put and the head sets the tool angle; only if the head cannot reach the orientation on its own does the rotary table turn as little as possible. In the catalogue head and table are both called C – LinuxCNC knows each letter only once, so here the head axes are called B (outer) and A (inner), the rotary table stays C.

Kinematics: `cyclokins` (switchable: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` direct axes).
The 3D model is in `cyclo/cyclo/machines/sim6.py` (key `f6_kkt_bc_c_h`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F6-KKT-BC-C-H_FASENBLOCK.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40 on the rotary table: circular pocket Ø 30, four 6 × 45° chamfers with TCPM (two with the head only, two with the rotary table turned to C ±90°) and a Ø 6 hole tilted by 30°.

| File | Purpose |
|---|---|
| `cyclo_F6-KKT-BC-C-H.ini` | Start with LCNC-Cyclo (command `cyclo-F6-KKT-BC-C-H`) |
| `cyclo_F6-KKT-BC-C-H.var.vorlage` | Datum G54 X0 Y0 Z-360 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_F6-KKT-BC-C-H.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
