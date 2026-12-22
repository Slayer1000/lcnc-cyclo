# Simulation machine F4-T-C – Rotary table C

[Deutsch](README.md) · **English**

Like F3, plus a rotary table C (Ø 260) in the middle of the table. The C axis positions only (no TCP kinematics).

Kinematics: `trivkins`.
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `f4_t_c`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F4-T-C_FLANSCH.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Flange from 80 × 80 × 30: round spigot, centre hole, 4 radial slots and 4 corner holes – the rotary table indexes the part between them.

| File | Purpose |
|---|---|
| `cyclo_F4-T-C.ini` | Start with LCNC-Cyclo (command `cyclo-F4-T-C`) |
| `cyclo_F4-T-C.var.vorlage` | Datum G54 X0 Y0 Z-360 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_F4-T-C.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
