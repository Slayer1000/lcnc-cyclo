# Simulation machine FD5-TT-AB-H – Horizontal, trunnion A, turning table B

[Deutsch](README.md) · **English**

Like F5-TT-AB-H, the rotary axis B is vertical. The turning tool sits horizontally in the spindle, the radius is programmed in Z. Turning: the rotary table B can run as a turning spindle; turning is done with turning tools (tool type "turning tool outside/inside") in the stationary milling spindle. In the LinuxCNC simulation B does not rotate along – the material removal simulation of LCNC-Cyclo treats the workpiece as rotating for turning tools.

Kinematics: `cyclokins` (switchable: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` direct axes).
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `fd5_tt_ab_h`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/FD5-TT-AB-H_DREHTEIL.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Turned part Ø 80 × 60 on the tombstone: facing, Ø 76, step Ø 60 with chamfer, flats at the front and back (B 180°) and a radial hole.

| File | Purpose |
|---|---|
| `cyclo_FD5-TT-AB-H.ini` | Start with LCNC-Cyclo (command `cyclo-FD5-TT-AB-H`) |
| `cyclo_FD5-TT-AB-H.var.vorlage` | Datum G54 X0 Y-300 Z-500 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_FD5-TT-AB-H.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
