# 4-axis simulation machine XYZ + B swivel head

[Deutsch](README.md) · **English**

Model of the author's own mill: travelling column design, **table X 1000 mm**, **saddle Y 500 mm**,
**spindle Z 700 mm**, **swivel head B ±180°** (rotary axis parallel to Y).

| File | Purpose |
|---|---|
| `cyclo_4achs.ini` | Start with LCNC-Cyclo |
| `cyclo_4achs_axis.ini` | same machine with Axis |
| `machine_gui.py` | 3D model (vismach) – only for `cyclo_4achs_axis.ini`; LCNC-Cyclo shows the machine itself |
| `tool.tbl.vorlage` | Template of the tool table, created as `tool.tbl` at the first start, incl. dialog columns in the comment (`ANGLE=`, `TANGLE=`, `LCUTS=`) |

**Kinematics `xyzbh-kins`** (new in `src/emc/kinematics/xyzbh-kins.c`), switchable:

* `M129` / `FUNCTION RESET TCPM` → `M429`: axes move directly (identity)
* `M128` / `FUNCTION TCPM` → `M428`: TCP, the tool tip stays put while tilting

Tool tip = joint point + L·(sin B, 0, 1 − cos B), L = pivot length (150 mm,
HAL `xyzbh-kins.pivot-length`) + active tool length (`motion.tooloffset.z`).
Checked on the control: B = 45° with TCP → joint X −106.066 / Z −143.934.

The dimensions (pivot length, table height, components) are in `cyclo/cyclo/machines/__init__.py`
and are shared by vismach and the machine view of LCNC-Cyclo.
