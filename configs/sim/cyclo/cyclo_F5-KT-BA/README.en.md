# Simulation machine F5-KT-BA – Swivel head B, indexing head A

[Deutsch](README.md) · **English**

Like F4-T-A (horizontal indexing head A with tailstock), plus a swivel head B (±95°).

Kinematics: `cyclokins` (switchable: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` direct axes).
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `f5_kt_ba`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F5-KT-BA_FASENBLOCK.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40 in the indexing head: circular pocket, three chamfers (the fourth edge is in the chuck) and a hole tilted by 30°.

| File | Purpose |
|---|---|
| `cyclo_F5-KT-BA.ini` | Start with LCNC-Cyclo (command `cyclo-F5-KT-BA`) |
| `cyclo_F5-KT-BA.var.vorlage` | Datum G54 X-150 Y0 Z-290 (machine coordinates of the spindle nose) = pivot point of the table kinematics; created as `cyclo_F5-KT-BA.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54 at the pivot point – only then do material removal and machine view match without TCP (direct axes).
