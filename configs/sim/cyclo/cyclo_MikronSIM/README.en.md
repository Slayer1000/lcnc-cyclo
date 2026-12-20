# Mikron VCE 1000 – simulation of the author's own machine

[Deutsch](README.md) · **English**

Axes, travels and pivot length as in the old Mikron configuration (Axis). Kinematics:
`xyzbh-kins sparm=identityfirst` (4 axes XYZB, starts without TCP, M428 = TCP on, M429 = direct
axes; pivot length `xyzbh-kins.pivot-length` 103.757 mm). The geometry is the same as
`5axiskins` at C = 0, which still runs on the machine (there with the auxiliary axes C and W and
`pivotsum.in0`); the switch-over of the machine follows. The 3D model (machine view of LCNC-Cyclo) comes from
`4achs.step` and is stored as STL per assembly in `cyclo/cyclo/machines/mikron/`.

    linuxcnc configs/sim/cyclo/cyclo_MikronSIM/cyclo_MikronSIM.ini

## Position of the CAD model (measured on the machine)

The CAD model stands with the spindle nose on the table centre. The matching axis position was
measured on the machine (sketch of 13.11.2026) and entered in `cyclo/cyclo/machines/__init__.py`
(`mikron()`):

| Value | Measurement | Meaning |
|---|---|---|
| `CAD_X`, `CAD_Y` | 510 / 281 | spindle above the table corners at X −1 / 1021, Y +1 / 561 → table centre |
| `NOSE_TABLE_Z0` | 699 mm | spindle nose – table surface 700 mm at Z+1 (so 119 mm at Z −580) |

Note: some of the corner points lie outside the software limits from the old Mikron configuration
(X 0…1025, Y 0…524, Z −580…0). The simulation uses the limits of the INI.

## Workpiece datum and fixture

At Z −580 the spindle nose only comes down to 119 mm above the table. Short tools therefore cannot
reach a part lying flat on the table. That is why the fixture table (*Tables → Fixtures*,
`spannmittel.json`, created from `spannmittel.json.vorlage` at the first start) contains an
**NC vise 165** (base body 115 mm high, opening up to 390 mm, jaw set "Standard (glatt)"),
clamped in the middle of the table. The model comes from
`cyclo/examples/spannmittel/NC_Schraubstock.step`.

To match this, `cyclo_MikronSIM.var` (created from `cyclo_MikronSIM.var.vorlage` at the first start)
sets the datum **G54 X460 Y91 Z−564** – workpiece datum front left on top for the
examples with blank 100 × 100 × 20 (`BLK FORM` X0…100, Y0…100, Z−20…0), blank against the fixed
jaw, on the base body. If you already have an older `cyclo_MikronSIM.var`, enter G54 by
hand (or delete the file, then it is created again). On the real machine you set the
datum by probing as usual.

As in the old Mikron configuration, tool change is manual; before `TOOL CALL` move up in machine
coordinates with `L Z-10 R0 FMAX M91` (`G53 G0 Z-10`).

In the CAD the B axis lies 101 mm above the spindle nose, the HAL calculates with 103.757 mm; for the
kinematics the HAL value applies.
