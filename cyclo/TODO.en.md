# LCNC-Cyclo – open items

[Deutsch](TODO.md) · **English**

Status: 22.11.2026. Completed items are struck out or moved to the changelog.

## On the machine (Mikron VCE 1000)

### 1. Test the xyzbh-kins kinematics
The configuration has been switched over (`maschinen/Mikron`, see `CYCLO.md`); testing happens on
the machine. Backups of the old 5axiskins configuration are next to it as `*.5axiskins`.

- [ ] LinuxCNC starts without HAL errors (before: joint 4/5 = C/W, now 4 joints)
- [ ] Homing X/Y/Z/B as before
- [ ] Page *Machine*: after start the kinematics shows "TCP off", joints X Y Z B
- [ ] `M428` → TCP on, `M429` → TCP off (display and `kinstype.is-1`)
- [ ] **B direction of rotation:** tool loaded, tip on a point (dial gauge/paper), TCP on,
      tilt B slowly – the tip must stay put. If it moves away, set
      `setp xyzbh-kins.b-direction -1` in `Mikron.hal` and repeat.
- [ ] Tool change with a different length: TCP stays correct (tool length comes from `motion.tooloffset.z`)
- [ ] Run the example `4ACHS_PLANE.h` in the air
- [ ] If something does not fit: copy the `*.5axiskins` files back (see `CYCLO.md`)

### 2. Enter the AMC results automatically (after 1.)
So far the calibration only measures and shows pivot length, B zero point error and residual error.
Planned: an "Apply" button writes the pivot length (`setp xyzbh-kins.pivot-length` in
`Mikron.hal`) and the B zero point (`[JOINT_3] HOME_OFFSET` in the INI), each with a backup of
the old file and a preview of the change.

### 3. Test on real hardware
- [ ] Probing: edge, corner, hole/boss, slot/web, rectangle, rotation, calibrate probe
- [ ] Tool measurement: Zoller measurement in the folder `Werkzeugvermessung`, triggered via `M100`
- [ ] AMC measuring cycle on the reference sphere (all B angles)
- [ ] Set datum Z without active length compensation (Cyclo sends `G43` first)
- [ ] Setting "Include tool length automatically in manual mode (G43)"
- [ ] System load display: RT cores are detected (`isolcpus`)
- [ ] Spindle buttons M3/M4/M5 light up correctly, also with M3 from the program

### 4. Measure run time
`python3 tools/make_perf_program.py` creates `examples/PERF_GEHAEUSE.h` (19,000 lines). Open,
open again, small change – note the times. In the container: 1.4 s / 0.2 s / 1.5 s.
If a change is too slow on the machine, split the program at the TOOL CALLs and only recalculate
from the changed section (keep the state per section: modal values, Q parameters,
datum shift/mirroring, tracer state).

## Functions

### 5. SolidCraft as an option
STEP import via SolidCraft is implemented (workspace *CAD model* in Programming, see
Done). Open:
- [ ] Test with real parts (own STEP files, also from Fusion 360) and with the SolidCraft package instead of a self-build
- [ ] Machining from other directions: tool axis onto a clicked face → `PLANE` + cycle
- [ ] Pockets with floor radius/chamfer: wall contour instead of floor contour, detect corner radius
- [ ] Target/actual comparison with the STEP model (instead of STL) and exact collision check with meshes
- [x] Fixtures as STEP for the collision check (belongs to 11 – measuring in fixtures)
- [ ] Threads from the model (read cosmetic threads from STEP if SolidCraft provides them)

### 6. Further items from the TNC7 comparison
Only take over operating ideas, no graphics or texts of the manufacturer.

**Q info (program run).** Window with the current values of the Q parameters (Q, QL, QR, QS) and
named parameters during the program run, filterable by number range; values changeable in
single block/stop. Source: interpreter parameters of LinuxCNC (`#<…>`, `#1…#5399`), the
mapping Q → `#` comes from the translator.

**Compensation tables (program run).** View and change tool compensations during the run (DL/DR) and
datum corrections without aborting the program – belongs to "stop at M1 /
skip / GOTO", which are already done.

**Measuring in the simulation.** Click two points or an edge in the view and show distance,
coordinates or angle (tool path and blank). Belongs to the view menu of the
simulation, which is otherwise done.

**Workpiece setup with a 3D model (Manual, "Probing").** Load a 3D model (STL, later STEP via
SolidCraft) and place it roughly on the table. Then jog with the axis keys to faces of the
real workpiece; NC start records the point. After each point Cyclo adjusts the position
of the model and shows a traffic light per X/Y/Z/rotation (red = undetermined, orange = inaccurate,
green = determined) and the estimated deviation per probing point. Finally "Correct active
datum" (G54 and basic rotation).

**11 – Measuring in fixtures.** Fixture database, import (STEP with roles, jaw sets),
setup with position/rotation/support, loose jaw on the blank and collision are done
(Tables → Fixtures, 22.11.2026). Open:
- [x] Probe the position: Probing → *Fixture position* (clamping face of the fixed jaw with 2 points for the rotation,
      top edge of the base body, optionally both jaw sides for the centre) → *Set fixture position*
      (22.11.2026)
- [ ] Show fixtures in the *Workpiece* view as well and check tool/holder exactly against the meshes
      (so far bounding boxes of the bodies)
- [ ] Several fixtures at the same time (clamps, two vises)
- [ ] Curved faces and holes in STEP exactly (via SolidCraft)

**12 – Graphical programming.** Draw contours in a sketch (lines, arcs, dimensions,
constraints such as tangential/parallel) and take them into the program as a dialog contour (L, CC, C, CR, RND, CHF)
or as a contour subprogram for SL cycles; the other way round, open existing contours in the
sketch.

**13 – Start menu groups and context-sensitive help.** Start page with grouped tiles
(Programming, Manual, Tables, Setup …) instead of single buttons. The help should jump directly
from every view and every dialog step to the matching section (partly available:
the help button opens the page for the current application).

**Cycle 2225 BESCHRIFTEN / part marking (LCNC-Cyclo's own).** Done 22.12.2026. Cycle 225 stays as in the dialog format; an
own cycle takes over its parameters and adds what saves mistakes when marking parts (suggestion from
the LinuxCNC forum, 22.12.2026):
- [x] Show text width and height in the form before the cycle runs (preview below the question)
- [x] Counter for serial numbers: placeholder in the text (e.g. `{N:4}`), start value and increment; only
      advances after the cycle has finished, not on abort or program test; the value survives a restart
- [x] Date/time as a placeholder (e.g. `{JJMMTT}`, calendar week)
- [x] Error instead of silently shrinking when the text does not fit the available length (Q574) (Q602 = 1: shrink with a warning)
- [x] Test text "8888" at the chosen character height (Q603 = 1), for spacing and legibility

**Replacement for `hal_manualtoolchange`.** Manual tool change in the Cyclo user interface instead of the
separate LinuxCNC window: message with tool number, name, pocket, symbol and length/radius,
acknowledge with a button or NC start (`iocontrol.0.tool-change` / `tool-changed`,
`tool-prep-number`). Optional: a hint if the tool has not been measured.

### 6a. Later: MCP server – dialog program from a STEP model (after 5.)
An MCP server (Python, package `mcp`) gives an AI such as Claude access to LCNC-Cyclo. The AI plans
and writes the dialog program, the simulation checks it. Builds on the STEP import (5.).

Tools of the server:
- `step_laden` – read the model via SolidCraft
- `features_erkennen` – holes, pockets, steps, faces, contours as a list (from 5.)
- `werkzeuge_lesen` – tool table and cutting data presets
- `programm_schreiben` – dialog program with our own cycles
- `pruefen` – `dialog2ngc` + simulation: collision, limit switches, rapid in material, target/actual

Procedure: define blank/setup → write program → check → correct until the
simulation is clean. The result is a normal dialog program that the operator reviews and
releases – never directly to the machine. Start with prismatic parts from one side
(facing, hole patterns, rectangular/circular pockets), then contours and several sides with PLANE.
Effort: server and connection a few days; feature recognition and reliability are the
real effort.

### 6b. Tool measurement in the machine (laser/probe) and "L calculated"
If L is only calculated from holder length + projection (`L_EST`, tool management under *Holder*),
so far only the tool presetter (Zoller) or a manually entered L removes the marking. The
measurement with the touch probe in the machine enters the length as a correction to the old L; the
marking stays. With laser measurement on the machine:

- [ ] Measurement in the machine (laser or tool probe) sets L absolutely and clears `L_EST`
- [ ] Write the result back to the tool database and the LinuxCNC tool table, with the message
      "L measured: old → new" (highlight a large deviation from the calculated length)
- [ ] optional: breakage/wear check via DL with laser measurement

## Documentation

### 7. Remaining pictures of the English help
`cad_modell.png` (needs SolidCraft), `maschinenparameter.png` and `vorstart.png` are not created by
`make_help.py`; the English help still shows the German pictures for them. Capture them on your own
computer or on the machine with the English user interface and put them into `doc/help/en/bilder/`
(then change the references in `02_`/`09_` to `bilder/…`). `vorstart.png` also still shows the
old name "Slayer 1000" – capture the German picture again as well.

## Optional

### 8. Hand xyzbh-kins over to LinuxCNC
Pull request to LinuxCNC with man page, sim configuration (vismach), test and English
comments. Submitted as [LinuxCNC PR #4995](https://github.com/LinuxCNC/linuxcnc/pull/4995)
from the fork `Slayer1000/linuxcnc` (branch `xyzbh-kins`); there the direction pin is now called
`conventional-directions` as in maxkins.

## Done
- Wireless probe (06.12.2026): before every probing check it (ready, error, battery input, probe input already
  triggered), switch it on if needed (switch pin of a status page, HAL signal or MDI) and wait for "ready";
  switch it off again after PROBE_OFF_DELAY or when it is swapped out. Option in Settings → Operation
  (default on), state on the Probing page. Mikron: PROBE_ON_PIN/PROBE_READY_PIN entered –
  check on the machine whether "Messung" (din-2) really reports "ready"; error/battery polarity still open.
- Help in English (20.11.2026): `doc/help/en` with the same file names and fixed anchors as
  `doc/hilfe`; the help window chooses by the language of the user interface (missing page → German).
  `make_help.py --lang en` creates the cycle reference (`tools/zyklen_texte_en.py`), help graphics and
  screenshots in English. A test checks pages, pictures, links and anchors in all languages.
  Along the way: newer cycle texts (251/252/253/272) from the help back into `zyklen_texte.py`,
  missing translations in the catalogue and help graphics added, dead link `#ini-einträge` fixed.
- STEP import via SolidCraft (19.11.2026): path to `solidcraft-cli` under Settings → CAD, then
  workspace *CAD model*: show the model, position relative to the datum adjustable, blank from the model;
  click holes → drilling/tapping cycle with `PATTERN DEF` (all equal Ø, deselectable; circle as CIRC);
  pockets → 251/252/253 or SL contour with islands; face/step → 232; contours → `LBL` (SL or 25);
  marking `; CAD … #kennung`, the form shows *From CAD model* and the faces in green;
  check after a model or position change (⚠ in the list, message). SolidCraft fork unchanged.
- Maximum speed Mikron 12,000 rpm in `Mikron.ini` and `cyclo_MikronSIM.ini` (`[SPINDLE_0] MAX_FORWARD_VELOCITY`)

## Dropped
- Tester script for Debian 12: the target system is Debian 13.
