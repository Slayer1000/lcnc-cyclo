# Simulation machine FD5-KT-BC-L – Milling head B, horizontal turning spindle C

[Deutsch](README.md) · **English**

Mill-turn centre: horizontal turning spindle C (∥ Z), above it a milling head that swivels with B about Y (B 0° = tool radial towards −X, B −90° = tool axial onto the face). Turning is done with turning tools in the clamped milling head. Tool lengths are 0: the reference point is 60 mm in front of the spindle nose (the tool length compensation G43 of LinuxCNC only acts in Z).

Kinematics: `cyclokins` (switchable: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` direct axes).
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `fd5_kt_bc_l`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/FD5-KT-BC-L_WELLE.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Shaft from Ø 50 × 91: turning as on D4-R-XYZC, two flats, a Ø 6 hole tilted by 30° with TCPM.

| File | Purpose |
|---|---|
| `cyclo_FD5-KT-BC-L.ini` | Start with LCNC-Cyclo (command `cyclo-FD5-KT-BC-L`) |
| `cyclo_FD5-KT-BC-L.var.vorlage` | Datum G54 X0 Y0 Z0 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_FD5-KT-BC-L.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
