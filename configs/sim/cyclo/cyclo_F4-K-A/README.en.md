# Simulation machine F4-K-A – Swivel head A

[Deutsch](README.md) · **English**

Like F3, but the spindle head swivels with A about an axis parallel to X (±100°), pivot point 150 mm above the spindle nose.

Kinematics: `cyclokins` (switchable: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` direct axes).
The 3D model is in `cyclo/cyclo/machines/__init__.py` (key `f4_k_a`) and is shared by the
machine view, the limit switch check and the collision check of LCNC-Cyclo.

**Example part** (`cyclo/examples/sim/F4-K-A_FASENBLOCK.h`, opens at start via `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40: circular pocket, two 6 × 45° chamfers on the Y edges (the A head cannot reach more) and a hole tilted by 30°.

| File | Purpose |
|---|---|
| `cyclo_F4-K-A.ini` | Start with LCNC-Cyclo (command `cyclo-F4-K-A`) |
| `cyclo_F4-K-A.var.vorlage` | Datum G54 X0 Y0 Z-450 (machine coordinates of the spindle nose); created as `cyclo_F4-K-A.var` at the first start |
| `tool.tbl.vorlage` | Tools for the example parts, created as `tool.tbl` at the first start |

The workpiece datum of the example parts is on G54.
