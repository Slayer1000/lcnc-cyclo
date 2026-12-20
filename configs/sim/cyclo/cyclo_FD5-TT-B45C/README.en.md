# Simulation machine FD5-TT-B45C – Nutating table B45, turning table C

[Deutsch](README.md) · **English**

Like F5-TT-B45C (nutating table 45° with rotary table C). Turning: the rotary table C can run as a turning spindle; turning is done with turning tools (tool type "turning tool outside/inside") in the stationary milling spindle. In the LinuxCNC simulation C does not rotate along – the material removal simulation of LCNC-Cyclo treats the workpiece as rotating for turning tools.

Kinematics: `cyclokins` (switchable: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` direct axes).
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `fd5_tt_b45c`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/FD5-TT-B45C_DREHTEIL.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Turned part from Ø 80 × 40 on the rotary table: facing, outside diameter Ø 76, step Ø 60 with chamfer, centre hole Ø 12 and boring Ø 19 (rotary table running), then two flats and four holes (rotary table stopped).

| File | Purpose |
|---|---|
| `cyclo_FD5-TT-B45C.ini` | Start with LCNC-Cyclo (command `cyclo-FD5-TT-B45C`) |
| `cyclo_FD5-TT-B45C.var.vorlage` | Datum G54 X0 Y0 Z-220 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_FD5-TT-B45C.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
