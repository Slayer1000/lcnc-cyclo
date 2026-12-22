# Simulation machine F5-KT-BC – Swivel head B, rotary table C

[Deutsch](README.md) · **English**

Like F4-T-C, plus a swivel head B (about Y, ±95°) – kinematics maxkins like the LinuxCNC example machine max5. The rotary table C turns about machine X0 Y0. The kinematics always calculates with TCP. Joint 3 (A) is only a placeholder, because maxkins assigns the joints fixed as X Y Z A B C ….

Kinematics: `maxkins` (always TCP, `FUNCTION TCPM` and `M128`/`M129` change nothing).
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `f5_kt_bc`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F5-KT-BC_FASENBLOCK.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40 as on F5-TT-AC: circular pocket, four 6 × 45° chamfers (head tilts, rotary table turns) and a hole tilted by 30°.

| File | Purpose |
|---|---|
| `cyclo_F5-KT-BC.ini` | Start with LCNC-Cyclo (command `cyclo-F5-KT-BC`) |
| `cyclo_F5-KT-BC.var.vorlage` | Datum G54 X0 Y0 Z-360 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_F5-KT-BC.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
