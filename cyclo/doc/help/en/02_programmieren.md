# Programming

[← Contents](README.md)

![Programming with form and simulation](bilder/programmieren.png)

The **Programming** operating mode shows one tab per open program. Default layout: the
**program** on the left, **form** and **simulation** in the centre, the on-screen **keyboard**
can be shown and hidden.

Function bar: *Add* (new program), *Open…*, *Save*, *Close*, *Insert NC function*, *Program test*
([play the simulation](03_simulation.md#program-test-playing-the-simulation)), *Keyboard*, *Form*,
*CAD model* (only with SolidCraft, see [below](#cad-model-step)), *Renumber blocks*, *Select in program run*.

Programs are translated continuously while you type (shortly after the last input). Errors are
marked red in the editor and in the list below the program – a click jumps to the line. A program
with errors cannot be started.

## Dialog editor (input with dialog prompts)

The **Dialog editor** switch in the header of the program toggles between

* **On** – input via function keys with dialog, as on the control. The text is read-only, the arrow
  keys move the cursor block by block.
* **Off** – free text editor (copy, paste, type anything). While you type, only the blank
  (BLK FORM) is updated in the simulation; translation, path and simulation are recalculated only
  when the dialog editor is switched on again. Until then the header shows the yellow
  **Recalculate** button, which triggers this at any time. Before NC start the program is always
  recalculated. If you prefer immediate recalculation: *Settings → Operation*.

![Dialog for an L block](bilder/dialog_l.png)

With the dialog editor switched on:

1. A **function key** (e.g. `L`) starts a new block **below** the cursor line; the block numbers
   after it are updated.
2. The **dialog line** above the program asks for the values one after the other (for `L`:
   coordinates → radius compensation → feed rate → miscellaneous function M). Below the question
   the possible answers are shown as buttons (e.g. *RL · RR · R0*).
3. **ENT** (Enter) accepts the value and goes to the next question. Left empty, the default of the
   question applies (e.g. `R0`, `FMAX`).
4. **NO ENT** (Shift+Enter) omits the value.
5. **END** (End key) completes the block and adds missing defaults. Within a contour with RL/RR,
   radius compensation and feed rate remain modal and are not written again.
6. **Esc** cancels the dialog (a newly started block is removed again).

**Enter on an existing block** opens it for editing – again value by value. **Del** (DEL) deletes
the block under the cursor. **Ctrl+Z** undoes changes.

### Key assignment (PC keyboard)

| Function | Key | Function | Key |
|---|---|---|---|
| L straight line | `L` | TOOL CALL | `Shift+T` |
| C circle | `C` | TOOL DEF | `Shift+D` |
| CC circle centre | `K` | CYCL DEF | `Shift+Z` |
| CR circle with radius | `R` | CYCL CALL | `Shift+C` |
| CT tangential circle | `T` | LBL SET / LBL CALL | `Shift+L` / `Shift+K` |
| RND rounding | `N` | STOP | `Shift+S` |
| CHF chamfer | `F` | SPEC FCT / PGM CALL | `Shift+X` / `Shift+P` |
| APPR/DEP | `A` | TOUCH PROBE | `Shift+B` |
| FK | `Shift+F` | GOTO | `G` |
| ENT / NO ENT | `Enter` / `Shift+Enter` | END / DEL | `End` / `Del` |

The assignment can be changed in the INI (`[CYCLO_KEYS]`, see [Setup](09_einrichten.md)).
The on-screen keyboard and the matrix keyboard trigger the same functions.

### On-screen keyboard

![On-screen keyboard](bilder/tastatur.png)

*Keyboard* in the function bar shows the key field laid out like the operating panel: path
functions, program functions, dialog keys and more. Next to every key the corresponding PC key is
shown.

## Structure

To the left of the program the **Structure** shows the tool calls (`TOOL CALL`), cycles
(`CYCL DEF`), labels (`LBL`), structure blocks (`* - Text`) as well as program start and end – each
with its block number. A click jumps to that block in the program. The entry in whose section the
cursor is (in program run: the running block) is highlighted. **Structure** in the header of the
program window hides and shows it; its width can be dragged at the dividing line. For G-code files,
subroutines (`o<…> sub`), tool changes (`T… M6`), comments of the form `(* Text)` and `M30` appear.

**Changing the order.** Drag an entry in the structure to another place with the mouse, move it
with **Ctrl+↑/↓** (or Alt+↑/↓) or use the context menu *Move up/down*. The whole section up to the
next entry is always moved: the cycle with its Q parameters, `PATTERN DEF`, `CYCL CALL` or `M99`
and the positioning blocks after it, plus the `;` comments directly in front of it (e.g. the marking
from the CAD model). Contour cycles 14 and 20 stay together with the following cycle (e.g. 22).
Program header (`BEGIN PGM`, `BLK FORM`), `END PGM` and blocks with `M2`/`M30` stay in place; labels
after `M30` can only be swapped among each other. The block numbers are reassigned, **Undo**
restores the old order in one step. Applies to dialog programs, not to G-code files.

## Insert NC function

![Insert NC function](bilder/nc_einfuegen.png)

*Insert NC function* (or the keys CYCL DEF, SPEC FCT …) opens the selection of all functions:

* on the left **Search result, Favorites, Recent functions, All functions**, next to it the groups
  (cycles by chapter, path functions, special functions …),
* at the top the **search** – number or word, e.g. `251` or `pocket`,
* on the right the preview with help graphic,
* *Favorite* remembers the function, *Insert* places the block below the cursor.

An inserted cycle opens the form immediately.

## Tool selection

![Tool selection](bilder/werkzeugauswahl.png)

If the cursor is on a `TOOL CALL` or `TOOL DEF` (also during the dialog question for the tool
number / name), the right-hand side shows the tools from tool management instead of the cycle form:
search (number, name, comment), filter by type, *in magazine only* shows only tools with a pocket.
The tool in the block is preselected; its data is shown below.

Double-click or *Use tool* enters the number in the block – in a running dialog as input, after
which the next question follows. Grey = not in any pocket (the program cannot run like this),
red = locked.

If the program contains a `WMAT "material"` before it, the selection suggests spindle speed and feed
rate for it (see [Cutting data](06_tabellen.md#cutting-data)); they are entered together with the
tool.

## Cycle form

If the cursor is on a `CYCL DEF`, the **Form** workspace shows all parameters of the cycle, grouped
(*Geometry, Standard, Advanced, Safety*). For the selected parameter the dialog question, input
range, selectable values and a **help graphic** are shown at the top, in which the corresponding
dimension is highlighted in orange.

| Key | Effect |
|---|---|
| ↑ / ↓ | select parameter |
| Enter | edit value; after the input go on to the next parameter |
| Ctrl+Enter | **Confirm** – check the values and close the block |
| Page↑ / Page↓ | same parameter in the previous / next cycle of the program |

Values go into the NC block immediately. Invalid or missing values (range violated, required value
empty) are marked red; *Confirm* names the first error. *Discard* restores the block as it was
before editing (a cycle that has just been inserted is removed), *Delete line* removes it.
Selection parameters (e.g. milling type) have a list.

If the program only contains the header line `CYCL DEF 200 BOHREN`, the form adds all parameters.

The form writes the short comments after the Q parameters in the language of the user interface
(`Q200=+2 ;Set-up clearance`); when a program is read they do not matter.

Description of all cycles: [Cycles](07_zyklen.md).

## CAD model (STEP)

![CAD model: Position expanded, holes and rectangular pocket used, outer contour selected](../../hilfe/bilder/cad_modell.png)

Optional: if **SolidCraft** is installed and the path to `solidcraft-cli` is entered in the settings
(tab **CAD**), the function bar shows *CAD model*. The workspace loads STEP or IGES files (*Open…*),
shows the part in program coordinates and inserts clicked geometry into the program as a cycle with
position, dimensions and depth. Without SolidCraft everything stays as before.

SolidCraft is only called as a program: it reads the file and returns the mesh with the face
numbers and the type of every face (plane, cylinder with axis and radius). Cyclo does the
recognition and programming itself. A file that has been loaded once is cached and opens
immediately the next time.

**Procedure in brief.**

1. Show *CAD model* in the function bar, *Open…* and select the STEP file.
2. Expand *Position* (line at the top right “Position: …”) and set the workpiece coordinate system:
   orientation (which side is on top) and origin (where the datum is).
3. *Stock from model…* – place a box, cylinder or tube around the part (writes `BLK FORM`).
4. Optional: set the origin to *Point on stock box*.
5. Click geometry in the model or in the list, select the cycle, *Insert*. If no program is open
   yet, one is created (see below).
6. If necessary, move the order of the machining steps in the [Structure](#structure), adjust the
   values in the form, save.

**Workpiece coordinate system (Position).** For holes, pockets and flat faces to be recognised
correctly, the tool axis of the program (+Z) must match the part – even if the model lies
differently in the CAD file. The settings are in the *Position* area, which expands and collapses
with a click on the line “Position: …”; the line itself shows the current position in short form.
If space is short, the area scrolls and the geometry list below it stays visible. Every change
takes effect immediately: model, datum symbol and recognised geometry are recalculated.

* *Orientation*
  * *Model orientation* – *Tool axis* selects which model axis points up.
  * *Z axis/plane and X axis* – for *Z axis* press *Select* and click a face in the model: for a
    plane its normal becomes the Z axis (so the clicked face points up towards the spindle), for a
    hole or cylinder its axis. In the same way optionally the *X axis* (plane: normal, cylinder:
    axis); without a selection the X axis of the model is used (made perpendicular to Z).
    *Reverse* turns the respective axis round.
  * *Z axis/plane and Y axis* and *X and Y axes* accordingly.
* *Rotation about Z* then turns the part on the table in 90° steps.
* *Origin*
  * *Point on model box* – one of the 27 points of the bounding box: per axis left/centre/right,
    front/centre/back, bottom/centre/top (default: left front top).
  * *Point on stock box* – the same point on the blank (BLK FORM). Model and BLK FORM are moved
    together so that this point becomes the datum. Order therefore: orientation, then
    *Stock from model…*, then origin on the blank.
  * *Selected point* – *Select* and click in the model: on a hole the centre at its upper end is
    used, otherwise the nearest corner point of the face (up to 12 pixels) or the clicked point.
  * *Model origin* – the datum of the CAD file.
* *is at* shifts the origin additionally.

The position is stored in the program header in the line `; CAD-MODELL …` and restored when the
program is opened. At the top of the header *ISO*, *Top*, *Front* and *Side* select the standard
views as in the simulation.

**Rotating the view.** Dragging with the left button pressed rotates the model freely in every
direction, even upside down, about the point of the model under the cursor (next to the model about
the model centre). The mouse wheel zooms towards the cursor, the right or middle button pans. Under
*Settings → CAD* you can change *Orbit around* (Under the cursor / Model centre) and
*Rotation style* (Free / Turntable, Z stays up).

**Stock from model.** *Stock from model…* (at the bottom of the *Position* area) opens a dialog with
a preview in the model:

* *Relative box size* – bounding box of the part plus allowance: no allowance, lateral (X/Y) and
  top/bottom separately, or each of the six sides individually.
* *Fixed-size box* – width, depth and height of the raw material at hand; per axis the blank lies
  flush left/front/bottom, centred, flush right/back/top or at the datum (in Z: top edge), each
  with an offset. If the part sticks out, the dialog warns.
* *Round up to* – round the blank size up to 0.5/1/5/10 mm; in X/Y half on each side, in Z
  downwards so that the top edge stays.
* *Relative cylinder size* / *Fixed size cylinder* – round blank with axis Z (upright) or X/Y
  (lying). Relative: smallest cylinder around the part plus radial allowance and allowance at both
  ends; fixed: diameter and length, along the axis flush top/back, centred or bottom/front with an
  offset.
* *Tube with relative / fixed size* – like cylinder, additionally with an inside diameter. The
  result is a `BLK FORM CYLINDER …` block. The simulation shows the tube upright with its bore; for a
  lying tube the bore cannot be shown in the height field (only the curved top side).

*Set BLK FORM* replaces existing `BLK FORM` blocks in the program (otherwise they are inserted after
`BEGIN PGM`). The settings are kept for the next time.

**Clicking.** A click on a face selects the matching geometry (selection *Automatic*, *Bore*,
*Pocket*, *Reference face* or *Contour*); with Shift further holes are added. The list on the right
shows everything recognised (*Holes* by diameter, *Pockets*, *Flat faces / shoulders*,
*Outer contour*, *Used in the program*); a click there selects as well. The cycle is chosen with
the button to the left of *Insert*: it opens a menu (pockets, drilling and threads separately) that
always fits completely on the screen.

| Geometry | becomes |
|---|---|
| Hole (click the wall) | drilling or tapping cycle (200, 201, 203, 205, 208, 240, 207, 209, 262) with `PATTERN DEF` and `CYCL CALL PAT`. Depth Q201 to the deepest point of the hole (with drill point), surface Q203, for 208/262 the diameter. Tapping cycles for diameters of a standard thread (nominal or tap drill Ø) with pitch. *All same Ø* also selects all holes of this diameter (can be deselected); different heights or depths each get their own cycle. Holes evenly distributed on a circle become `CIRC`, otherwise `POS` (at most 9 per `PATTERN DEF`). Holes above Ø12 are additionally (and first) offered as *252 Circular pocket*: Q223 = diameter, depth to the end of the cylindrical part (for through holes without overrun, increase Q201 if necessary). |
| Pocket (click floor or wall) | rectangle with corner radius, also rotated → **251**; circle → **252**; slot → **253**; any other shape (and with islands) → SL contour **14/20/22** with `LBL` contours. Position, length, width, rotation, depth and surface from the model. |
| Flat face / shoulder | **232** face milling: starting point and size from the outline, end Z = height of the face, start Z = top of the blank (`BLK FORM`). |
| Contour (horizontal face or wall) | `LBL` with L/CC/C; inside as SL pocket, outside (e.g. stud) as contour train **25**. |
| Outer contour (click the outer wall or in the list) | outline of the underside of the part as contour train **25** (RR, counter-clockwise), Q5 = top edge, Q1 = full height of the part. |

If no program is open yet, *Insert* (or *Stock from model…*) automatically creates a dialog program
in the program folder, named after the CAD file (`Halter.step` → `Halter.h`; if the name is taken:
`Halter_2.h` …; spaces become `_`), with the bounding box of the model as `BLK FORM`. It can then
be saved normally.

Insertion takes place after the block under the cursor; contours (`LBL`) go to the end of the
program before `END PGM` (if `M30` is missing, it is added in front of it). Feed rates, infeeds and
set-up clearances are at their defaults – adjust them in the form.

**Marking.** Every machining step taken over is preceded by a comment line `; CAD … #id`, the
program header contains `; CAD-MODELL "file.step" …` with file, position and checksum. If the cursor
is on such a cycle, the form shows *◆ From CAD model* and the faces are green in the model. When
the program is opened again, *CAD model* loads the file with the same position. If the model has
been changed in the meantime, Cyclo reports this; in the list *Used in the program*, machining steps
whose geometry no longer exists in this form are marked with ⚠.

To try it out: `examples/cad/TESTTEIL.step` (pockets, slot, shoulder, holes).

Current limitations: machining from the top only (tool axis Z, without `PLANE`) – for another side
align the coordinate system again and create a separate program; axes and points are selected via
faces, not via edges; pockets with a rounded floor are taken over as a contour at the floor; threads
in the model (cosmetic only) are recognised by their diameter; the outer contour is the outline of
the underside.

## G-code view

![G-code view](bilder/gcode_ansicht.png)

The **G-code** switch in the header of the program shows the generated LinuxCNC G-code (read only).
The G-code lines of the dialog block under the cursor are highlighted; a click on a G-code line puts
the dialog cursor on the corresponding block. In program test and program run a green bar shows the
line currently being executed here as well. Cycles appear there as embedded subroutines.
*Programming* opens `.ngc` files directly as a G-code editor with the same simulation.

## Examples

In the `examples` folder:

| Program | Content |
|---|---|
| `BOHREN_200.h` | drilling, contour with RND/CHF, LBL repetition |
| `ZYKLEN_BOHREN.h`, `ZYKLEN_GEWINDE.h` | drilling and tapping cycles, patterns |
| `ZYKLEN_TASCHEN.h`, `ZYKLEN_NUT_VIELECK.h` | pockets, studs, slots, face milling |
| `SL_KONTUR.h`, `ZYKLEN_KONTURNUT.h` | SL contours, contour train, trochoidal milling |
| `KONTURTASCHEN.h` | contour pockets with figures and boundary |
| `ZYKLEN_SPIEGELN.h` | mirroring and scaling factor |
| `GRAVIEREN.h` | engraving straight and on an arc |
| `4ACHS_PLANE.h`, `4ACHS_SCHWENKEN.h` | tilted working plane with B head |
