# Tables

[← Contents](README.md)

The **Tables** operating mode has the applications **Tool management**, **Pocket table**,
**Holders**, **Fixtures**, **Cutting data**, **MDC / Projects** and **Datums**.

## Tool management

![Tool management](bilder/werkzeugtabelle.png)

Tool management is a database of its own with **any number of tools and any tool numbers**
(e.g. 9952). LinuxCNC itself only sees the tools that are in a **pocket**.

* **Left**: the tool types with symbol (end mill, torus cutter, ball-nose cutter, face mill, disc
  cutter, chamfer cutter/countersink, drill, centre drill, reamer, tap, thread mill, boring head,
  engraving tool, probe …) – a click filters the list.
* **Centre**: the list with search field (number or name). Locked tools are red.
* **Right**: all data of the selected tool in groups: *Tool*, *Geometry*, *Compensation*,
  *Technology*, *Tool life*. Groups marked with ★ can be shown on their own via *Favorites only*.

| Field | Meaning |
|---|---|
| T, NAME, TYPE, DOC | number, name (for `TOOL CALL "NAME"`), type, comment |
| L, R, R2 | length, radius, corner radius |
| LCUTS, LU | cutting length, usable length |
| HOLDER | holder from [Tables → Holders](#holders) (checking and display); below it the stick-out length |
| L_EST | L only calculated (holder + stick-out), not measured yet |
| T-ANGLE, ANGLE, PITCH | point angle, plunge angle, pitch (thread) |
| DL, DR, DR2 | wear compensation (added to L, R, R2) |
| NMAX, CUT | maximum speed, number of teeth |
| TIME1, CUR_TIME, TL, RT | tool life, current time, locked, sister tool |
| TMAT | cutting material (HM = carbide, HSS …) for the general cutting data table |
| MFR, ORDER | manufacturer, order number (e.g. from the import) |

**Cutting values on the tool:** in the *Technology* group any number of **cutting data presets** can
be stored per tool – name, material (name, group such as N1 or empty = all), operation, vc, fz or
f/rev, n, F, plunge F, coolant; *+ Preset* / *− Preset* adds or deletes. At `TOOL CALL` the tool
selection suggests S and F from them for the material of the program (see
[Cutting data](#cutting-data)). When a Fusion tool library is imported, the presets from Fusion are
taken over.

Functions: *New tool*, *Copy*, *Delete*, *Assign pocket…*, *Import tools…* (DIN 4000, Fusion),
*Discard*, *Save*.

### Importing manufacturer data (DIN 4000)

Tool manufacturers offer data sets for their articles in **DIN 4000 XML format** for download (often
next to STEP and DXF files). *Import (DIN 4000)…* reads one or more of these files and creates the
tools from the given number on. The following is taken over:

| DIN 4000 property | Meaning | Tool management |
|---|---|---|
| BLD (basic shape), F72, G1 | shoulder mill, angle cutter, thread mill …; corner design, corner radius | type, R2 |
| A1 | cutting diameter | R = A1/2 |
| B2 / B3 | cutting length / projection length | LCUTS / LU |
| F21 | teeth on the circumference | CUT |
| E1 / E4 | lead angle / plunge angle | T-ANGLE / ANGLE |
| D32, D6 | thread pitch, max. speed | PITCH, NMAX |
| J21, J23, manufacturer | order number, description | NAME, ORDER, DOC, MFR |

The basic shape is evaluated exactly for cutters with shank (property list DIN 4000-82): a shoulder
mill with a corner radius becomes a torus cutter, with corner radius = radius a ball-nose cutter.
For other lists (e.g. drills) the type is derived from the product description – please check. All
properties of the file are also kept with the tool.

**The length L** is not contained in the manufacturer data (it depends on the holder) – measure it
after the import and enter it. If a file with the same order number is imported again, only the
manufacturer data is updated; number, name, length, compensations, tool life and pocket stay.

To try it out, `examples/werkzeuge_din4000_beispiel.xml` is included: five tools of an invented
manufacturer (end mill, torus cutter, ball-nose cutter, chamfer cutter, thread mill).

**Sister tool:** if a tool is locked (TL) or has exceeded its tool life TIME1, `TOOL CALL` takes the
tool from RT (also over several levels). The translation reports this as a note.

### Tool presetting (presetter)

The tool presetter (e.g. Zoller, Haimer etc.) places a file in the folder **Werkzeugvermessung**
after every measurement (`[CYCLO] PRESETTER_DIR`, default: folder `Werkzeugvermessung` next to the
INI; the folder is created at start-up). Measurements are taken over **at the push of a button**: soft
key **Read measurements** in tool management or **M100**. With *Settings → Operation → Read tool
measurements automatically* LCNC-Cyclo additionally looks into it every 2 seconds and takes over new
files by itself.

Currently the XML format of **Zoller** is supported (the details below refer to it). Other
manufacturers can be added as long as their device outputs the measured values in a readable format
(e.g. XML, CSV or similar).

Zoller XML:

* `TNo` is the tool number in tool management (any size, e.g. 9952).
* Length (Z, `CalculatedActualRD`) → **L**, diameter (X, `CalculatedActualDA`) → **R** = D/2.
* The wear compensations DL and DR are set to 0 (`PRESETTER_RESET_CORR = 0` leaves them as they
  are).
* **New tools** (number not yet in tool management) are asked for: per tool the **tool type** (group:
  end mill, drill, torus cutter …), name (default: ident `ToolId` from the presetter, otherwise the
  description) and, if wanted, a free **pocket** (preselected if the pocket with the tool number is
  free). The type is guessed from ident and description; "3 Schneider" in the description gives
  CUT = 3. Tick off = do not create the tool. **Later** leaves the files where they are; Cyclo only asks
  again after **M100**, **Read measurements** or a new measurement.
* The touch probe (`PROBE_TOOL`, 99) and the numbers in `PRESETTER_EXCLUDE` are never overwritten.

After that the database is saved, the LinuxCNC tool table is regenerated and the file is moved to
`Werkzeugvermessung/importiert/` (unreadable files to `fehler/`). If the folder is read-only (network
drive), the files stay where they are; changed files are read again.

Data is only taken over when no program is running and tool management has no unsaved changes –
otherwise a message appears and the import follows afterwards. If the loaded tool has been measured
again, reactivate the compensation with `G43` (or another `TOOL CALL`).

**M100** (from a program, via MDI or with the button on the status page) or the soft key
**Read measurements** in tool management reads in immediately and
reports what was taken over. An example is in `examples/zoller_beispiel.xml`.

### Fetching measurement files from the server

If the presetter puts its files on a server, Cyclo fetches them via the
[exchange drive](09_einrichten.md#exchange-drive-server-via-ssh) – without a mounted network drive:

```bash
cyclo-tauschlaufwerk --zoller /Datenpool/LinuxCNC/Tooltable
```

The server is queried **at the push of a button**: soft key **Read measurements** in tool management
or **M100**. Cyclo then fetches new XML files into the local folder **Werkzeugvermessung** and takes
them over as described above. On the server, fetched files are moved to `importiert/`; without write
access they stay there and are only fetched again after a change. With *Read tool measurements
automatically* (see above) Cyclo additionally queries the server every 30 seconds while idle
(adjustable under *Settings → Exchange drive*); if the server cannot be reached, a message appears once. Further
settings there (folder, moving) or INI `[CYCLO] SHARE_PRESETTER`.

| Entry (`[CYCLO]`) | Default | Meaning |
|---|---|---|
| `PRESETTER_DIR` | `Werkzeugvermessung` | folder (relative to the INI or absolute); `0` = off |
| `PRESETTER_EXCLUDE` | – | further protected tool numbers |
| `PRESETTER_RESET_CORR` | 1 | set DL/DR to 0 when measuring |

## Pocket table

![Pocket table](bilder/platztabelle.png)

The pocket table has the pockets 1 … `POCKETS` (default 99). A tool from the database can be
assigned to every pocket (double-click or *Assign tool…*, *Clear pocket*). A tool is in one pocket
at most.

**Load tool** loads the tool of the selected pocket and switches on length compensation
(`T7 M6 G43` for pocket 7) – without going through MDI. A confirmation comes first; if the tool is
already in the spindle, only `G43` is set. Only with the machine switched on, nothing running and the
tool data saved.

**The pocket number is the tool number for LinuxCNC.** During translation
`TOOL CALL 9952 Z` becomes `T7 M6` and `G43 H7` if tool 9952 is in pocket 7. Tools without a pocket
cause an error message. This applies to tool changers and manual changes alike – with a manual
change the pocket number is simply the number that LinuxCNC shows at the change.

Changes in tool management and pocket table apply to the translation **immediately**, even before
saving. Starting a program (or block scan) is only possible after *Save*, though – before that
LinuxCNC does not know the new pockets.

*Save* writes the database and regenerates the LinuxCNC tool table from it (`[EMCIO] TOOL_TABLE`,
comment with name and `DB=` number); LinuxCNC then reloads it. Do not edit the LinuxCNC table by hand
any more.

**Storage** (INI, section `[CYCLO]`):

| Entry | Default | Meaning |
|---|---|---|
| `TOOL_DB` | `werkzeuge.json` next to the INI | database file (backup `.bak` on saving) |
| `POCKETS` | 99 | number of pockets |

At the first start without a database the tools of the LinuxCNC table are taken over (tool n in
pocket n).

## Holders

Tool holders for preview and collision checking (Settings → Checks). A holder is described as a body of
revolution, from the **reference line** (where tool length L is measured – spindle nose or face)
downwards:

1. **Interface** – the part that is always the same (SK30, SK40, SK50, BT40, HSK-A50/63/100). The
   template already contains flange/collar (shown in grey as “fixed”). The taper sits inside the
   spindle and is not described.
2. **Segments** below it, top to bottom: `D1 H1`, `D2 H2` … – diameter and height of a cylinder per
   row. With *D bottom* the row becomes a cone (e.g. collet nut, shrink chuck). `D = 0` is a gap.
   **Row +** takes over the last diameter, ↑/↓ move rows.

The preview on the right shows the holder in section with dimensions, length and largest diameter –
and the first tool assigned to this holder. Hints (e.g. holder longer than the tool) appear below
the table.

**Interfaces…** opens the templates. The supplied values are **guide values** – check and adjust them
once against your own holder or the manufacturer data; changed templates are stored in the holder
database (*Guide values* resets). Own interfaces via *New interface…*.

**Import (STEP/DXF)…** reads a manufacturer's holder file:

- **DXF**: half or full section of the holder (lines, arcs, polylines, splines). The centre line is
  searched for; choose the *holder axis* manually if needed.
- **Manufacturer data according to ISO 13399** (the usual downloads “2D drawing according to ISO/DTS
  13399-70 (DXF)” and “3D model according to DIN 4003 / ISO 13399 (STP)”): position and direction come
  from the file – the reference plane (where the tool length is measured) is the origin, the taper is
  left out. In the DXF only the layer *NOCUT* (contour) counts, not frame and dimensions. Cyclo reads
  STEP files itself (without SolidCraft).
- **STEP/IGES** (STEP without ISO data itself, otherwise via SolidCraft, Settings → CAD), **STL**, **3MF**: the model is unrolled around the
  axis (largest radius per height); cylinder faces from STEP give exact diameters.

In the dialog: *Interface* – *None* takes the whole contour from the file (exactly as the
manufacturer gives it); with e.g. *SK40* collar and flange come from your own template and only the part
below from the file. *Fill grooves up to* fills grooves (gripper groove in the flange, thread
undercuts) – only the envelope matters for collisions. *Flip* if the interface is at the bottom of the file (otherwise detected
automatically at the flange side); *Omit taper/shank above the flange* cuts off the spindle taper;
*Distance reference line → holder* for holders without interface template. The detected segments can
then be edited like manual ones – e.g. switch to interface SK40 and delete the top rows.

Linking tool and holder: in **Tool management**, group *Geometry*, field **Holder**. Below it is the
**stick-out length** = L − holder length (tip to holder bottom). If L is measured it is only displayed –
with a hint if it is smaller than the cutting length `LCUTS`. If the tool is not measured yet, enter the
stick-out and Cyclo sets L = holder length + stick-out. This L is marked as *calculated* (tick box
*L calculated*); the program test reports at the `TOOL CALL` that it must be measured before milling.
The mark disappears with the first measured or manually entered L.

The database is stored next to the tool database in `halter.json` (other name: `[CYCLO] HOLDER_DB`
in the INI).

## Fixtures

Vises and fixtures for the machine view of the simulation and for collision checking.

**Structure:** A vise consists of the **base body** and one or more **jaw sets** (fixed + movable
jaw, e.g. plain, step jaws, soft jaws). Every fixture has its own coordinate system: origin = clamping
face of the fixed jaw, centre across the width, support (bottom of the jaws); +Y = direction in which
the movable jaw opens; +Z = up. The movable jaw is stored closed – the simulation moves it to the stock
width in the opening direction. *Fixture / clamps* are fixed fixtures without a movable jaw (origin at
the top centre).

**Import (STEP/STL)…** reads a model. In a STEP file with several solids every body gets a **role** –
*base body*, *fixed jaw*, *movable jaw* or *leave out* (preset from the name in the model, e.g.
“fester Backen”). From this Cyclo determines the coordinate system: *Up in the model* (usually +Z)
and the *opening direction* (automatically from the fixed to the movable jaw); the preview shows the
axes. *Largest opening* limits the travel of the movable jaw, *clamping step of the jaws* is the support
height of step jaws. Cyclo reads STEP itself (planar faces exactly, curved faces approximated by their
boundary); an STL file is one body. To try it out:
`examples/spannmittel/NC_Schraubstock.step` (base body, fixed and movable jaw).

**Import jaw set…** adds further jaws to a vise – the file contains only the fixed and the movable jaw;
they are aligned at their clamping face and bottom.

**Setup:** *This fixture is mounted* puts the selected fixture with the selected jaw set on the table
(only one at a time). *Position* = origin of the fixture in machine coordinates like a datum (empty:
centred on the table), *rotation about Z* (default from the fixture, entry `ROT_DEFAULT` in
`spannmittel.json`; the Mikron vise stands rotated by 180° by default), *support* = workpiece bottom above the support (parallels;
empty = clamping step of the jaw set). You enter position and rotation by hand or probe them in manual
operation: [Probing → Fixture position](04_manuell.md#locating-a-fixture-by-probing).

With a setup the programming simulation places the stock (`BLK FORM`) against the fixed jaw, centred
across the width and on the support; the movable jaw moves to the stock. Collision checking computes
head, tool and holder against the base body and both jaws. If the stock is wider than the largest
opening there is a hint. Stored in `spannmittel.json` next to the tool database (other name:
`[CYCLO] FIXTURE_DB`).

## Cutting data

![Cutting data](bilder/schnittdaten.png)

Spindle speed S and feed rate F are calculated **while programming** and are visible in the
`TOOL CALL`. There are two sources that work together:

1. **Presets on the tool** (tool management, group *Technology*): any number of entries with name,
   material, operation, vc, fz (cutters) or f/rev (drills), n, F, plunge F, coolant – like the
   cutting data of a Fusion tool library. Material empty = applies to all.
2. **Cutting data table** (Tables → *Cutting data*): per material × cutting material vc and feed for
   roughing (VC1/F1) and finishing (VC2/F2). It applies to tools without a preset of their own; the
   cutting material comes from the **TMAT** field of the tool (HM, HSS, …).

In the program `WMAT "AlMg3"` sets the material (Insert NC function → Tool). If the cursor is then on
a `TOOL CALL`, the tool selection shows the matching entries with ready-made S and F under
*Cutting data* – the best one is preselected. *Use tool* writes number, S and F into the block (or as
defaults into the dialog questions). *Keep S/F* leaves S and F as they are.

The search order is: material name or alternative name (e.g. “V2A”) → material group (e.g. N1) →
main group (N). General names such as *Alu*, *Stahl* (steel), *Edelstahl* (stainless steel),
*Guss* (cast iron), *Messing* (brass) – presets in Fusion are often called like this – are assigned
to the groups. The calculation is n = vc · 1000 / (π · D), F = n · fz · teeth (cutters), F = n · f
(drilling tools) and F = S · pitch (taps); the speed is limited to NMAX of the tool and to the
maximum speed of the machine (the smaller value applies, the feed rate is reduced proportionally).
The machine limit is in the INI under `[SPINDLE_0] MAX_FORWARD_VELOCITY` (in the machine parameters:
Spindle → maximum speed) or, if different, under `[CYCLO] SPINDLE_MAX`.

**Materials:** list with name, group and alternative names; extend as needed. The
*Material groups* tab shows the classification P1…P6 (steel), M1…M3 (stainless), K1…K3 (cast iron),
N1…N7 (non-ferrous metals, plastics, composites), S1…S4 (heat-resistant, titanium), H1…H4 (hardened)
with strength and hardness.

**Exchange:** *Import (.TAB/.CDT)* reads cutting data tables of conversational controls (columns
WMAT, TMAT, VC1, F1, VC2, F2) and material tables (WMAT.TAB); *Export* writes them in this format.
Fusion tool libraries (.json, exported from the Fusion tool library) are read by *Import tools…* in
tool management – with geometry, cutting material, holder length as L and all presets. Importing the
same tool again (same Fusion ID) updates the data; name, length, compensations and tool life stay.

Storage: `schnittdaten.json` next to the tool database (`[CYCLO] CUT_DATA`).

<a id="bezugspunkte"></a>

## MDC / Projects

Machine data collection (MDC) records, while LinuxCNC is running, what the machine is doing and how
much electricity it draws. Runs can be booked to projects right away or later. The data is written by
the `cyclo-mde` service (see [Setup](09_einrichten.md#machine-data-collection-mdc)); this page shows
it and books it.

### Runs

![Runs](bilder/mde_laufzeiten.png)

Each row is a section with start, kind, program, result, duration, kWh, cost and booked share:

| Kind | Meaning |
|---|---|
| Program | program running (pauses are counted and shown separately) |
| Manual/MDI | machine on, MDI or spindle by hand |
| Idle | machine on, nothing happening (setting up, measuring) |
| Off/E-stop | LinuxCNC running, machine off |
| LinuxCNC off | energy between two starts, from the meter readings |

For programs the file path, checksum (SHA-1), tools, tool changes and peak power are stored too.
*finished* or *aborted* is estimated from the highest program line reached; an E-stop during a
program always counts as aborted.

* **Book to project:** select rows (Ctrl/Shift for several), choose a project, share in %
  (e.g. 50 % to two projects), **work step** and remark. If the same file ran before, the project it
  was last booked to is suggested.
* **Remove booking:** delete the bookings of the selected rows.
* Filters: *unbooked only*, *programs and manual/MDI only*, period in days.

### Projects

![Projects](bilder/mde_projekte.png)

Fields: project number, description, client, customer number, supplier, order number, contact,
part/drawing number, quantity, delivery date, status (open/closed) and remark. The table shows the
booked hours, kWh and cost per project. **Export project** writes all booked runs as CSV
(semicolon, decimal comma) for a spreadsheet.

### Energy price

Energy price in €/kWh and optionally a machine hourly rate in €/h, each with a **valid-from date**.
Older runs keep the price that applied at the time. The hourly rate is only charged for program and
manual/MDI (without pauses).

### Power supply

![Power supply](bilder/mde_stromversorgung.png)

Read-only view of all energy meter values: voltages, currents, apparent, active and reactive power per
phase and in total, power factor, frequency, maximum and minimum values, the current demand period
and the meter readings. The service reads the values every 5 s, the view refreshes every 2 s. If the
values are older than 20 s, *stale* is shown in red at the top.

Storage: `mde.sqlite` next to the INI (`[MDE] DB`), current meter values in `mde_live.json` beside it.

## Datums

![Datum table](bilder/bezugspunkte.png)

The datum table shows the nine workpiece datums of LinuxCNC:

| NR | LinuxCNC | activate in the program |
|---|---|---|
| 0 | G54 | `CYCL DEF 247 … Q339=+0` |
| 1 | G55 | `Q339=+1` |
| … | … | … |
| 8 | G59.3 | `Q339=+8` |

Columns: **DOC** (comment), **X, Y, Z** and the rotary axes of the machine, **ROT** (basic rotation
about Z). The values are the **position of the workpiece datum in machine coordinates**. The active
row is marked with ▶.

* **Change a value:** click the cell and enter a number – it is written to LinuxCNC immediately
  (`G10 L2 Pn`).
* **Activate datum:** select a row and *Activate datum*, or double-click the number
  (`G54` … `G59.3`).
* **Reset row:** all values of the row to 0.
* **Set datum:** jumps to manual operation for [probing/setting](04_manuell.md#set-datum).

Changes are only possible with the machine switched on and no program running. LinuxCNC stores the
values in its parameter file (`[RS274NGC] PARAMETER_FILE`); the user interface reads them at
start-up and keeps the comment DOC in `preset_doc.json` in the working directory.
