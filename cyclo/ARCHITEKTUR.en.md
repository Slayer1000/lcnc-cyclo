# LCNC-Cyclo – architecture and roadmap

[Deutsch](ARCHITEKTUR.md) · **English**

Goal: anyone used to a dialog (conversational) control should be able to carry on working the same way
on their LinuxCNC mill at home – same areas, same workflows, dialog with cycles.
Underneath the user interface **unmodified LinuxCNC remains the control**: path planning,
kinematics, tool compensation and real time run in the original, and what is executed is always
real LinuxCNC G-code.

> Origin and trademarks: [doc/help/en/11_hinweise.md](doc/help/en/11_hinweise.md)

## 1. Layers

```
┌───────────────────────────── cyclo (Python/PyQt5, DISPLAY = lcnc-cyclo) ─────────────────────────────┐
│ Mode bar   │ Information bar · Application bar · Workspaces · Function bar             │  OEM bar  │
│            │ Positions | Program | Simulation | Status | Keyboard | Tables | Files     │           │
└──────┬───────────────────────────┬───────────────────────────────┬────────────────────────────┘
       │ Dialog (.h)               │ Path/preview                  │ Status, commands
┌──────▼────────────┐   G-code   ┌─▼──────────────────┐     ┌──────▼───────────────────────┐
│ dialog/           │──(.ngc)──▶ │ sim/               │     │ backend/                     │
│ Parser            │  + block   │ Tracer (preview)   │     │ lcnc.py: linuxcnc.stat/      │
│ Translator        │  mapping   │ Removal (dexel) *  │     │          command/error       │
│ Cycle registry    │            │ Collision (DCM) *  │     │ mock.py: without LinuxCNC    │
└──────┬────────────┘            └─────────┬──────────┘     └──────┬───────────────────────┘
       │ CALL o<cyclo_cyclNNN>             │ Meshes, distances     │ NML
┌──────▼────────────┐            ┌─────────▼──────────┐     ┌──────▼───────────────────────┐
│ cyclo/ngc/*.ngc   │            │ SolidCraft (opt.) *│     │ LinuxCNC (unmodified):       │
│ Cycles as         │            │ separate install   │     │ rs274ngc interpreter, task,  │
│ O-word subprogr.  │            │ STEP, booleans     │     │ motion, kinematics, HAL      │
└───────────────────┘            └────────────────────┘     └──────────────────────────────┘
                                                                        * = in progress / planned
```

## 2. User interface (`cyclo/cyclo/gui`)

Layout of the user interface:

| Area | Implementation |
|---|---|
| 1 Mode bar | `frame.ModeBar`: back, operating modes, status, calculator, keyboard, settings (light/dark, font size), clock |
| 2 Information bar | `frame.InfoBar`: active operating mode/application, status chips (machine, program, T, S, F, overrides, TCPM), notifications, help |
| 3 Application bar | `frame.AppBar`: tabs of the applications or open programs, menu *Workspaces* |
| 4 Workspaces | `frame.Workspace` (header with maximise/close), freely arranged in column splitters |
| 5 OEM bar | `frame.OemBar`: E-STOP, machine ON, spindle, coolant, overrides F/FMAX/S, NC start, NC stop |
| 6 Function bar | `frame.FunctionBar`: buttons per application |

Operating modes → applications → workspaces:

| Operating mode | Applications | Workspaces |
|---|---|---|
| Start | Start menu | Tiles, machine info |
| Files | File manager | Open file (Open → Programming, Select → Program run) |
| Tables | Tool management, datums | Tool table in dialog columns (T, NAME, L, R, P) ↔ LinuxCNC `.tbl`; datum table (PRESET) 0…8 = G54…G59.3 |
| Programming | one tab per program | Program (dialog ⇄ G-code), simulation, keyboard |
| Manual | Manual operation, MDI, homing | Positions, set datum, status, simulation; MDI in dialog (`$mdi.h`) or LinuxCNC G-code (`$mdi.ngc` + MDI line with history) |
| Program run | Program run | Positions, program with execution cursor, simulation, status |

**Guided dialog input** (`dialog/guided.py`, `gui/keys.py`, `gui/program.py`): switch
*Dialog editor* in the program. Function keys start a new block below the cursor line
(block numbers are renumbered), the dialog line asks for the parameters (L: coordinates →
radius comp. → feed → M). ENT accepts (empty = default of the question, e.g. R0 / FMAX), NO ENT
omits, END finishes the block and adds defaults – inside a contour with RL/RR, R and F stay modal.
Enter on an existing block changes it parameter by parameter, DEL deletes it. All keys are
**actions** (`keys.ACTIONS`): the PC keyboard (assignment changeable in `[CYCLO_KEYS]`), the on-screen
keyboard in the layout of a control keypad and later the matrix keyboard trigger the same actions.

| Key | PC | Key | PC |
|---|---|---|---|
| L | L | TOOL CALL | Shift+T |
| C | C | TOOL DEF | Shift+D |
| CC | K | CYCL DEF | Shift+Z |
| CR | R | CYCL CALL | Shift+C |
| CT | T | LBL SET / LBL CALL | Shift+L / Shift+K |
| RND | N | STOP | Shift+S |
| CHF | F | SPEC FCT / PGM CALL | Shift+X / Shift+P |
| ENT / NO ENT | Enter / Shift+Enter | END / DEL | End / Del |

**Datums** (`presets.py`, `gui/presetws.py`): the datum table shows the nine
LinuxCNC work offsets as rows 0…8 (G54…G59.3) with X/Y/Z/rotary axes and ROT (basic rotation,
`G10 L2 R`); `CYCL DEF 247 Q339=n` activates row n. At start the values come from the
LinuxCNC parameter file (#5221…), afterwards from the status (active row); they are only changed via
G-code: edit a cell → `G10 L2 Pn`, *Activate datum* → `G5x`, *Set datum*
in manual mode (per axis a value for the current position, in Z the tool tip) → `G10 L20`.
The comment DOC is stored in `preset_doc.json` in the working directory.

**Machine keyboard** (`firmware/te420_giga`, `gui/matrixkbd.py`): TE 420 on an Arduino Giga R1 as a
USB composite device – typewriter/numeric keys, ENT/END/DEL and arrows as a USB keyboard (in the whole
operating system), function and operating mode keys as well as the override potentiometers as event lines via
USB serial, read by the user interface via QSocketNotifier and mapped to the same actions as the PC and
on-screen keyboards (assignment in `[CYCLO_KEYBOARD]`). E-stop and NC start stay on the
machine panel.

**Own pages, start and shutdown** (`gui/pages.py`, `gui/system.py`, `bin/lcnc_cyclo_start.py`):
pages are Python files from `[CYCLO_PAGES] PAGE`, built from building blocks (LED, number, bar, push button,
switch, MDI button, own widgets); the user interface creates their HAL pins `cyclo.<page>.<pin>`, then
it runs `[HAL] POSTGUI_HALFILE` (like Axis). The pages exist once and move into the visible
status workspace. *Off* restarts the user interface via `exec` (same PID, pins are connected to
their signals again) or ends LinuxCNC; a helper process waits for the end and restarts
LinuxCNC/the computer or shuts it down. `lcnc-cyclo-start` optionally shows the
step from `[CYCLO_START]` (hint, check command) before `linuxcnc`.

**Data backup** (`backup.py`, `bin/cyclo_backup.py` → `cyclo-backup`): *Off* asks before shutdown,
restart and exit; the backup only runs after LinuxCNC has ended (helper process or line `backup` in
the job file of `cyclo-session`), because LinuxCNC writes the `.var` file on exit. A ZIP with
manifest (source, SHA-256), locally and via `netshare` (SFTP) to the server; `restore` redirects home and
machine folder, system files only with `--system` via sudo.

Why stand-alone PyQt5 instead of a qtvcp screen: the control layout (operating mode → applications →
freely combinable workspaces) fits badly into a fixed `.ui` file. The user interface
only talks to `backend.Backend`; this way it also runs without LinuxCNC (`--mock`) and is
testable. qtvcp widgets (e.g. camera, HAL displays) can later be embedded as a workspace.

## 3. Dialog → LinuxCNC G-code (`cyclo/cyclo/dialog`)

**Flow:** parser (blocks with source line, `~` continuation, comments) → translator →
G-code + `blockmap` (G-code line → dialog program line). The `blockmap` drives the execution cursor,
single block, error marks and later the block scan (mid-program start).

| Dialog | LinuxCNC | Note |
|---|---|---|
| `Q1`, `QL1`, `QR1` | `#<_q1>`, `#<ql1>`, `#<_qr1>` | evaluated at run time, formulas with SIN/SQ/… |
| `L X+10 IY+5 RL F200` | `G1 G41 X10 Y[#5421+5] F200` | incremental calculated statically, otherwise via #5420.. |
| `FMAX` / `FAUTO` | `G0` / `F#<_cyclo_fauto>` | FMAX per block |
| `CC` + `C … DR±` | `G3`/`G2` with I/J | |
| `CR … R± DR±` | `G2`/`G3 R±` | |
| `RND`, `CHF` | tangent points calculated | between lines; arcs follow with the contour module |
| `TOOL CALL n Z S F DL DR` | `T n M6`, `G43 H n`, `G43.2`, `G41.1 D[#5410+2·DR]` | tool names via the table |
| `LBL n … LBL 0` (after M30) | `o<lbl_n> sub` … `endsub` | subprograms are placed at the start of the file |
| `LBL n … CALL LBL n REP k` | `oNNN repeat [k+1]` | program section repeat |
| `CYCL DEF 200 …` | `#<_q200> = …` | cycle parameters = Q parameters |
| `CYCL CALL` / `M99` | `o<cyclo_cycl200> call` | the cycle subprogram is embedded in the generated file: unique line numbers → the cursor stays on the calling block during the cycle |
| `M128` / `FUNCTION TCPM` | `M428` (configurable `[CYCLO] M128`) | |
| `PLANE SPATIAL SPA SPB SPC` | `G68.2 P1 Q123 I J K` | spatial angles about fixed axes (native in LinuxCNC) |
| `PLANE EULER EULPR EULNU EULROT` | `G68.2 P0 Q313 I J K` | Euler angles |
| `PLANE VECTOR` / `POINTS` / `PROJECTED` | `G68.2 P3 Q1 …` + `G68.2 P3 Q2 …` | base and normal vector; the base is projected into the plane, the origin stays the active work offset |
| `PLANE RELATIV SPx` | `G68.4 P1 …` (without an active plane `G68.2`) | incremental on the active plane |
| `PLANE AXIAL B` | `G68.2 P1 … J[−B]` | axis angle as spatial angle, sign per machine `axial_signs` |
| `… MOVE` / `TURN` / `STAY` | `G53.6` / `G53.1` / `G53.2` + `#<_q120..122>` | solution of the kinematics (`kins_ops.tool`), Q120–Q122 |
| `SEQ+`/`SEQ−` (`SYM±`), `TABLE ROT`, `MB MAX`/`MBn` | `P1`/`P2`, `Q1`, `G53 G0 Z0`/`G91 G0 Z` | retract before tilting |
| `PLANE RESET [MOVE/TURN]` | `G69` (+ rotary axes to 0) | `M428` is switched on before the plane and off again with `RESET` |
| `M13` / `M14` | `M3 M8` / `M4 M8` | M functions acting at block end come after the motion |
| `/` block | `o if [#<_cyclo_skip> EQ 0]` | block skip |

Translation errors are collected (never a crash), marked red in the editor and block NC start.

**Cycles** – our own catalogue `dialog/catalog.py` with the implemented cycles: short name, question,
default, input range, unit, form group and selection values per Q parameter are our own
wording; only the cycle and Q numbers and their order are the same as in the dialog format.
Kinds of implementation (`cycles.py`):
1. **`ngc`** – LinuxCNC subprogram `cyclo/ngc/cyclo_cyclNNN.ngc`, reads the Q parameters at
   run time: **200**.
2. **`python`** – the path is calculated during translation (`cyclegen.py`, `slcycles.py`) and output as an
   embedded O subprogram **relative to the calling position** (`#5420/#5421`):
   **201–209, 240, 241, 262–265, 267** (drilling, back boring, single-lip deep drilling, thread milling inside/outside),
   **251, 252, 253, 254, 256, 257, 258, 232, 233** (pockets, slots, bosses, polygon, facing),
   **14, 20, 21, 22, 23, 24, 25** (SL: pockets/islands with pyclipper, contour module `contour.py`
   for L/CC/C/CR/CT/RND/CHF),
   **272, 273, 274, 277** (contour pocket roughing, floor/side finishing, chamfer, `pocket.py`): area from
   a contour pocket figure **1271/1272/1273/1278** (pocket, island or face, Q650) with optional
   boundary **1281/1282**, or from cycle 14 + **271** (Q569=1: first contour = boundary).
   Approximation: the trochoidal path is replaced by a constant engagement width k = Q370·R via
   offset paths (pyclipper), plunging helically with the plunge angle of the
   tool (ANGLE), from outside with an open boundary. 277 offsets by |Q353|·tan(T_ANGLE/2) − Q359.
   **275** contour slot trochoidal milling (`slot275.py`): contour R0 = slot centre, RL/RR (contour or 270
   Q391) = slot wall; roughing as advancing full circles (Q436), finishing of the slot walls with
   round ends (Q338), Q351 climb/conventional. **25** with **270**: approach/departure on an arc
   (Q392/Q393), tangential line or perpendicular (Q394); Q15 sets the direction.
   **225** engraving (`engrave.py`, own single-stroke font 4×6): text `QS500="…"` in the
   cycle, line with reference point Q367 or on/inside an arc Q516/Q517, Q574 limits
   the length. CYCL DEF may also contain the Q values on a single line.
3. **`def`** – in the translator: **8 mirroring, 11 scaling, 26 axis-specific scaling** (LinuxCNC has
   nothing for this: coordinates, arcs, RL/RR, cycle paths and Z are converted during
   translation, order: mirroring at the datum, then scaling about CC; for this,
   subprograms are inserted at the calling point), **9, 10** (G10 L2 R), **12, 13** (M19), **32** (G64 P), **247**
   (G54…), **270** (contour train data), **271, 1271–1278, 1281/1282** (contour pocket data), **220, 221** (patterns), `PATTERN DEF` POS/ROW/PAT/FRAME/CIRC/PITCHCIRC +
   `CYCL CALL PAT`, `TRANS DATUM` (G52).
Open: 18 thread cutting (G33.1), 276 contour train 3D, 224 DataMatrix,
cylinder surface 27–29/39, probing cycles.

**Dialog guidance with help graphics** (`gui/cycleform.py`, `gui/helpimages.py`): when the
cursor is on a `CYCL DEF`, the workspace *Form* shows all parameters. The active
parameter shows the dialog question, input range, selection values and a help graphic of our own in which
the matching dimension is highlighted in orange (families: drilling/thread, rectangular/circular
pocket, boss, slot, circular slot, polygon, facing, thread milling inside/outside, back boring,
circle/line patterns, SL contour, contour pocket boundary, engraving, coordinate transformation). Enter = next parameter, values go straight into the NC block,
range violations are marked red.

**Open dialog items and approach**
- *Jumps* `FN 9–12 … GOTO LBL`: LinuxCNC knows no GOTO. Solution: a program with jumps
  is translated as a state machine (`o1 while [#<_cyclo_pc> NE -1]` + an `if` chain per label) –
  that way every jump can be mapped, structured cases become `if`/`while` directly.
- `M144`, `PLANE … DIST`: open (`PLANE` itself is implemented via the native tilted working plane
  `G68.2`/`G53.x` of the LinuxCNC master, checked against `rs274` and the running 4-axis sim).
- `CT`, polar coordinates `LP/CP/PA/PR`, FK programming: contour module with static geometry.
- `TRANS DATUM`, `ROT`, `SCALE`, `MIRROR`: G52, G68, scaling via remap.
- Running DIN/ISO programs (`.i`): our own small translator, close to G-code.

**Direct G-code**: *Programming* opens `.ngc` files as a LinuxCNC editor with the same
simulation. Later: cycles insertable there as a form as well (`o<cyclo_cycl200> call` +
Q assignments).

## 4. Simulation (`cyclo/cyclo/sim`)

| Stage | Content | Technique |
|---|---|---|
| 1 ✔ | Line model, blank (BLK FORM), path travelled, tool live | `tracer.py` (RS274 tracer incl. G41/G42 as in LinuxCNC, G43 length change, G33.1, G52, tilted plane G68.2/G68.4/G69 with G53.x via `Machine.orient`) |
| 1b ✔ | Comparison with the original interpreter | test suite: every example through `rs274` (LinuxCNC interpreter) – end points identical. `lcnc_preview.py` (gcode module, RendererCanon) prepared, but M6 still crashes in master |
| 2 ✔ | **Material removal simulation** (workpiece, tool, residual material) | `dexel.py`: Z-dexel height field (numpy), flat/ball/drill tool, tilted tool as a chain of spheres; software renderer without OpenGL. Tri-dexel (undercuts) and a Rust core follow |
| 3 ✔ | **Machine model**, work envelope, limit switches | `machines/` (shared description for vismach + view), `machinecheck.py` checks limit switches per path point |
| 4 ✔ (simple) | **Collision** | rapid in material, shank/holder via LCUTS, tool below the blank; machine components head/slides/tool against table/saddle/blank (bounding boxes). Exact meshes (parry3d/SolidCraft) and fixtures follow |
| 5 ✔ (STL) | Target/actual comparison | rasterise the STL finished part, difference in colour (yellow/red residual material, blue too deep). STEP via SolidCraft follows |

**Simulation service (optional):** instead of in the user interface process, the removal can run in the separate service
[cyclo-simd](https://github.com/Slayer1000/cyclo-simd) (Settings → Simulation).
`sim/remote.py` builds the job (G-code, tools, blank, datum, machine with
model checksum) and talks to the service in a background thread over a Unix socket or via WebSocket in the
home LAN (with access key); the
service sends the changes to the workpiece section by section (`RemoteTimeline`); from these come the
result, program test and live display (enter changes, rest of the motions locally – bit-identical).
Quality (cells) according to the setting or the recommendation from the service's benchmark; very fine
rasters are drawn scaled down by `SimView` (`display_zmap`). The service calculates with exactly this `cyclo/sim`, the
result is bit-identical (`tests/test_remote_sim.py`). If it cannot be reached, the
user interface calculates itself. The interface package is a copy in `cyclo/vendor/cyclo_sim_protocol`
(do not change it here, see `cyclo/vendor/README.md`).

## 5. SolidCraft as an optional CAD kernel

SolidCraft is **not** part of this repo (until 17.11.2026 it was here as `solidcraft/` via subtree,
but was never used). It is planned as an option: whoever needs the CAD functions
installs SolidCraft in parallel (its own repo or our own fork for necessary changes) and enters
the path in the settings. Only then does LCNC-Cyclo show the related functions
(STEP import, target/actual with STEP, exact collision); without SolidCraft everything stays as before.
Licence: geometry/IO code MIT/Apache.
The **look** (UI kit, theme, icons, name) is under the *SolidCraft Brand Licence* – we
only use the kernel and import/export, not the look.

Tasks in the project:
- CAD import like *CAD viewer/CAD import*: open STEP/IGES, select contours and hole positions
  → dialog (`LBL` contours, `PATTERN DEF`).
- Blank/finished part as a file (`BLK FORM FILE`), fixtures for the collision check.
- Booleans/distances for post-processing the removal, STL export of the simulated workpiece.

Connection in two stages: (1) `solidcraft-cli` as a process (scripts/JSON, no build requirement
for the GUI); (2) our own crate `cyclo-bridge` in our own SolidCraft fork with **pyo3** bindings for
direct calls from Python (get mesh, extract contour, distance).

**Stage 1 implemented (`cyclo/cyclo/cad`, workspace *CAD model* in Programming):**

```
part.step ──solidcraft-cli run──▶ model.3mf (3mf-tagged: face number per triangle)
          ──solidcraft-cli run --results──▶ model.faces per body (plane, cylinder: axis, radius)
                     │  ~/.cache/lcnc-cyclo/cad/<sha1>/ (cache)
                     ▼
cad/model.py     mesh + topology (half-edges, boundary loops, inner/outer edge), position → program coordinates
cad/features.py  holes, pockets (251/252/253/free), faces/steps, contours (L, CC/C)
cad/todialog.py  CYCL DEF + PATTERN DEF / M99 / LBL; marking `; CAD … #kennung`, header `; CAD-MODELL`
gui/cadws.py     view (software drawing, clicking), position, list, insert, check after a model change
```

Without an entry in the settings (tab *CAD*, `solidcraft_cli`) the workspace is
hidden. The SolidCraft fork needs no change for this. Open: machining from other
directions (`PLANE`), target/actual and collision with STEP, MCP server (TODO 6a).

## 6. Test machines

**`configs/sim/cyclo/cyclo_4achs_xyzb`** – model of the author's own mill: travelling column, table X 1000,
saddle Y 500, Z 700, swivel head B ±180° (axis ∥ Y), pivot length 150 mm. New kinematics
`src/emc/kinematics/xyzbh-kins.c` (switchkins: identity ↔ TCP via M429/M428, recalculated on the
control). Geometry in `cyclo/cyclo/machines`.

**`configs/sim/cyclo/cyclo_MikronSIM`** – the real machine as a simulation (command
`cyclo-MikronSIM`): axes, travels, pivot 103.757 mm as in the old Mikron configuration
(Axis), kinematics `xyzbh-kins` (XYZ + B head without auxiliary axes), M428/M429 as TCP on/off; 3D model from `4achs.step` as STL per assembly
(`cyclo/cyclo/machines/mikron`, tool `cyclo/tools/step2stl.py`), shared by vismach
(`cyclo/bin/cyclo_vismach.py <model>`), the machine view and the collision check (mesh points).
Run in the sim with the PLANE example (SPB+30 → B−30, C stays 0).

**Simulation machines according to the kinematics catalogue** (`configs/sim/cyclo/cyclo_<short name>`)

| Short name | Design | Kinematics |
|---|---|---|
| F3 | XYZ cross table | trivkins |
| F4-T-C | + rotary table C | trivkins (positioning) |
| F4-T-A | + indexing head A ∥ X | trivkins (positioning) |
| F5-TT-AC | + trunnion A, rotary table C | `xyzac-trt-kins`, M428/M429 |
| F5-TT-BC | + tilting cradle B, rotary table C | `xyzbc-trt-kins`, M428/M429 |
| F5-KK-CB-G | fork head C/B (head turns about Z, spindle tilts in the fork) | `5axiskins` (XYZBCW), M428/M429 |
| F5-KT-BC | swivel head B + rotary table C | `maxkins` (always TCP) |
| F4-K-A | swivel head A | `cyclokins`, M428/M429 |
| F5-KK-CA-G | fork head C/A | `cyclokins` |
| F5-KK-CB-E / F5-KK-CA-E | single-sided head C/B or C/A (tilt axis offset by 60 mm) | `cyclokins` |
| F5-KT-AC | swivel head A + rotary table C | `cyclokins` |
| F5-KT-BA | swivel head B + indexing head A | `cyclokins` |
| F5-KT-B45C | nutating head 45° + rotary table C | `cyclokins` |
| F5-TT-B45C | nutating table 45° with rotary table C | `cyclokins` |
| FD5-KT-AC / -BC / -B45C | like F5-KT-…, rotary table C also as a turning spindle | `cyclokins` / `maxkins` |
| FD5-TT-AC / -BC / -B45C | like F5-TT-…, rotary table C also as a turning spindle | trt-kins / `cyclokins` |
| D4-R-XYZC / D4-R-XZC | lathe, turret (X Y Z or X Z), spindle as C | trivkins |
| FD5-KT-BC-L | mill-turn centre: milling head B above a horizontal turning spindle C | `cyclokins` (`tool-d` = +X) |
| F5-TT-AB-H / FD5-TT-AB-H | horizontal machining centre (spindle ∥ Z horizontal, Y up): trunnion A + rotary table B (FD5: B turns) | `cyclokins` |
| F6-KKT-BC45-C / -B45C45-C / -B45C45-C-ZH / -BC-C-ZH / -BC-C-H / -CA-C | 6-axis: two head axes (LinuxCNC B outer, A inner) + rotary table or faceplate C | `cyclokins` |

Software only (`basic_sim.tcl`). Models in `machines/__init__.py` (`sim_f3` …): table rotary axes
as `TableAxis` (links `ta`/`tb`/`tc`, workpiece `work`), pivot point = G54 = `x/y/z-rot-point`.
Same direction of rotation as trt-kins with `conventional-directions = 0` (test against the formulas from
`trtfuncs.c`). The tracer remembers TCP (M428/M429) per motion; `sim/workframe.py` converts the path
and tool axis into the unrotated workpiece (without TCP: joints rotated back about the pivot point,
with TCP: program = workpiece). Removal with any tool axis; machining from below is not shown
by the Z height field. Collision with rotated components via surface points instead of bounding boxes.
Example parts in `cyclo/examples/sim/`, opened at start via `[DISPLAY] OPEN_FILE`.

Head rotary axes as `HeadAxis` (order Z slide → spindle, links `ha`/`hb`/`hc`, tool
`tool`), point relative to the spindle nose. With TCP, `joints_for` compensates the head tilt via X/Y/Z
(the tip stays at the program point); without TCP the tip swings out – `work_frame` needs the
tool length for this. `always_tcp` for kinematics that cannot be switched (maxkins, `[CYCLO] M128/M129` only
a comment). Tested against the forward kinematics from `5axiskins.c` and `maxkins.c`. With head axes, `orient` (G53.x)
searches numerically (grid + fine search, smallest angles within the limit switches).

**`cyclokins`** (`src/emc/kinematics/cyclokins.c`): one switchable kinematics (switchkins, like
`xyzbh-kins`) for up to two head and two table rotary axes in any position. Each axis is a
line (direction + point) and turns A, B or C – HAL parameters `cyclokins.head1-*`, `head2-*`,
`table1-*`, `table2-*`, tool length `cyclokins.tool-length`. The configurations take the values
from the machine model (`Machine.cyclokins_params`); `tests/test_sim_machines.py` compiles the
C code with `tests/cyclokins/cyclokins_math.c` and compares forward, inverse and the frames with
the model (also for the 5axiskins/maxkins/trt machines). The module itself provides the workpiece/tool frame for G68.2 and
G53.x. A copy in the LinuxCNC fork is meant for the way upstream.
Tool direction `cyclokins.tool-dx/dy/dz` (default 0, 0, 1): tip → holder with head axes at 0, e.g.
+X for the milling head above a horizontal turning spindle; tool length and tool frame follow it.

**Turning** (`sim/dexel.py`, `machines/simturn.py`): tool types `turn` (turning tool outside) and
`turn_in` (boring bar). `Machine.turn_axis` names the table axis that can run as a turning spindle; with a
turning tool the removal treats the workpiece as rotating (`ZMap.turn`): in the longitudinal section the tool occupies
the quarter plane outside (inside) from the tip and towards the free side; per motion this gives a
profile of revolution (vertical axis: height over radius; horizontal axis: radius over length). The
C angle plays no role in turning. Lathes: `tool_slide` (turret/head moves X Y Z, chuck
stands still), `tool_dir` (tool points towards −X), `view_rot` rotates the view and the removal raster (spindle axis Z
horizontal, X up); `zmap_for` sets up the raster to suit the machine. In the horizontal raster
only the upper half of the part is visible (machining from below is not shown), boring is not shown there.
Tool lengths of the lathes are 0 (in LinuxCNC G43 only acts in Z).
`view_rot` (view) and `raster_rot` (removal raster, heights along raster Z) are separate: on the
horizontal machining centre the raster stays in the workpiece (spindle = Z), only the view puts Y up; with the
rotary table B (FD5-TT-AB-H) `raster_rot` puts the rotary axis Y onto raster X.
6-axis (`machines/sim6.py`): in the catalogue head and table are both called C, LinuxCNC knows each letter
only once – the rotary table stays C, the head axes are called B (outer) and A (inner). The redundancy is resolved by
`Machine.orient` (`_orient_redundant`): rotary table at 0, the head sets the angle; if the head cannot reach the orientation,
the rotary table turns as little as possible in 15° steps. `orient(n, lock={"C": 90})` fixes axes.
`cyclokins` itself is not redundant (it calculates with the programmed angles). The fine search in
`_orient_numeric` runs with Levenberg-Marquardt (oblique valleys with nutating heads) and snaps to
smooth angles at fold points. `-ZH` = Z horizontal (horizontal machining centre with faceplate C, only layout and
view differ), `-H` = angle head with horizontal spindle (`tool_dir` +X, tool lengths 0).

## 7. Verification

- `tests/test_dialog.py` – translator (path, Q parameters, RND/CHF, LBL/REP, cycles, errors)
- `tests/test_against_linuxcnc.py` – the generated G-code runs through the **original interpreter**
  (`rs274`); end points of all motions = tracer. Start: `CYCLO_RS274=<build>/bin/rs274 pytest tests`
- `tests/test_gui_smoke.py` – user interface offscreen: machine on, homing, select program,
  NC start, the execution cursor follows
- Machine test (manual/CI): `CYCLO_AUTORUN=<program.h> CYCLO_SCREENSHOT=<picture.png>` when starting
  `linuxcnc …/cyclo_F5-TT-AC.ini` → switches on, homes, starts, takes a screenshot

## 8. Roadmap

1. ✔ Framework: repos, user interface with all areas, dialog core, cycle 200, tracer simulation, sim machine
2. Refine the user interface: dialog input guidance (form editor, switch *Dialog editor*),
   position display variants, datum table, handwheel/jogging via HAL, block scan
3. Cycles: SL 14/20/21/22/23/24 (contour module), pockets/bosses 251–257, drilling 201–209,
   patterns `PATTERN DEF`, coordinate transformations
4. Material removal simulation (dexel) in Programming and Program run
5. 5-axis: ✔ `PLANE` (all kinds, MOVE/TURN/STAY), ✔ machine model; open: `FUNCTION TCPM` options, `M140`, `M144`
6. Collision, ✔ CAD import via SolidCraft (STEP → cycles, from above), probing cycles (4xx) with a simulated touch probe
