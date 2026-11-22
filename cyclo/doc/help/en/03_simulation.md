# Simulation

[← Contents](README.md)

The **Simulation** workspace is available in Programming, Manual and Program run. In Programming
it shows the program being edited, in Manual and Program run additionally the current tool
position.

## Display modes

Selection at the top left of the workspace:

| Display mode | Shows |
|---|---|
| **Lines** | blank (`BLK FORM`) as a frame, rapid traverse dashed orange, feed blue, path already travelled green, tool |
| **Workpiece** | material removal: the blank is machined with the tools from the tool table (radius, cutting length, point angle); a round blank (`BLK FORM CYLINDER`) upright as a disc or ring, lying with a curved top side (the bore of a lying tube cannot be shown) |
| **Machine** | machine model with table, axes, head and the blank in its clamping, moved along the path |

![Material removal](bilder/simulation_werkstueck.png)

![Machine view](bilder/simulation_maschine.png)

### View ▾

In the header of the simulation **View ▾** switches (the setting is saved):

- **Tool paths** – paths above the workpiece on/off
- **Blank frame** – outline of the blank (`BLK FORM`) dashed over the machined workpiece
- **Color workpiece by tool** – every machined face in the colour of the tool that machined it
  last; unmachined blank grey
- **Section view** across X or Y – the front part is cut away, the slider next to it moves the
  section (switches to the workpiece view automatically)
- **Reset blank** – like ⏮

The machine is shown and hidden via the selection *Lines / Workpiece / Machine*.

## Showing the travel range

![Travel range](bilder/simulation_verfahrweg.png)

The **Travel range** key shows – as in Axis – the maximum travel range of the machine as a dotted
red box, together with the extent of the program with dimensions. The box is in program
coordinates: software limits from the INI (`[AXIS_X] MIN_LIMIT/MAX_LIMIT`, otherwise from the
machine model) minus the active datum, in Z additionally minus the tool length. So you can see
immediately whether the program fits into the working space with the selected datum; if a move lies
outside, **Outside the travel range!** appears in red at the top (in Z checked with the length of
the tool used at that point).

* Programming: datum from LinuxCNC or assumed workpiece position, tool length of the tool at the
  cursor.
* Manual and Program run: active datum (G54 …) and loaded tool – follows changes.

The setting is saved.

Views: **ISO, Top, Front, Side**. Mouse: drag with the left button = rotate, right button = pan,
wheel = zoom.

### G-code from CAM (e.g. Fusion 360)

G-code programs from a post processor are simulated directly, also with numbers such as `Z0.` or
`Y.5` and with arcs in G18/G19 (lead-in and lead-out arcs).

**G28/G30** move as in LinuxCNC: first to the intermediate point given by the axis words (G90 or G91
taken into account), then the named axes – without axis words all of them – to the stored position
in machine coordinates (#5161 ff. or #5181 ff.). This position is set by `G28.1` or `G30.1` at the
current location. LinuxCNC only writes it to the `.var` file on exit, though; so that the
simulation knows the new point immediately, Cyclo records it itself (MDI `G28.1`/`G30.1` or a
program that sets them and runs to the end) and stores it as `rueckzugspunkte.json` next to the
INI. As soon as LinuxCNC has rewritten the `.var` file, its values apply again.

Caution with `G28 X0 Y0 Z0` in G90: the intermediate point is then the workpiece datum – the
simulation shows this move just as the machine would make it.

## Program test (playing the simulation)

![Program test](bilder/programmtest.png)

Below the simulation in Programming are the controls for the program test – also reachable via
*Program test* in the function bar or the **Program test** key of the machine keyboard:

| Element | Effect |
|---|---|
| ⏮ | reset: new blank, simulation to the start of the program |
| ▶ / ⏸ | start or hold (before the start, a check that all tools are in the table) |
| ⏭ | single block: up to the end of the next block |
| ⇥ | to cursor: up to the block under the cursor in the program and stop there |
| 1× … 50× · Max | speed (Max = as fast as possible) |
| M1 | also stop at the optional program stop M1 |
| Slider | jump within the program |
| Time | so far / total; the tooltip shows feed, rapid and change times and the time per tool |

During the test a green bar in the program marks the block being simulated; lines, material removal
and machine show the state up to there. The simulation stops at `STOP`/`M0`, if desired at `M1`, and
at every block with a check message (collision, limit switch, rapid in material …). As soon as the
program is changed, the test ends and the simulation shows the finished result again.

The **machining time** is calculated with the programmed feed rate, the rapid traverse from the INI
(`[TRAJ] MAX_LINEAR_VELOCITY`), dwell times and 10 s per tool change; accelerations are not taken
into account, so the real time is somewhat longer.

### Computing load

The material removal display is calculated without a graphics card. So that the control never has
to wait:

* While playing and during program run the removal picture is redrawn at most four times per
  second; on a slow computer less often, so that the simulation uses at most about a third of one
  processor core. Rotating and zooming redraw immediately.
* With *Max* the simulation computes only a fixed slice of time per cycle and releases the rest.
* The user interface runs at a lower priority than the LinuxCNC processes (`[CYCLO] NICE`). The
  real-time servo thread of LinuxCNC does not depend on the user interface anyway.
* Off the control computer entirely: the [simulation service](09_einrichten.md#simulation-service-optional-additional-computer)
  computes material removal on an additional computer (ideally with a graphics card), also for the program test and program run.

## Checks

Checks are made during translation and material removal; findings appear as a message with block
number:

* **Limit switch** – every axis against the travel ranges from the INI (in the programming
  simulation with an assumed workpiece position, in operation with the active datum),
* **Rapid in material**,
* **Tool below stock bottom** (table, fixture),
* **Shank and holder in material** – material above the cutting length `LCUTS` and at the holder
  contour from [Tables → Holders](06_tabellen.md#holders), also with a tilted B axis,
* **Collision** of head, spindle, tool and holder with table, slides and blank (machine model).

Which checks run is set in Settings → **Checks** – individually or with the quick choice
(everything, without machine model, basic checks, none). Switched-off checks cost no computing time.

**Click on a message** in the list below the program: the editor jumps to the block, the simulation
runs the program test up to that point and the tool stands where the collision or the rapid in
material happens (material removal in the *Workpiece* view). ▶ continues from there.

Depending on the setting (Settings → Simulation) the simulation shows the tool as an **Arrow**, as a
**Milling tool** in its real shape (cutting part yellow, shank grey; ball, drill point, corner radius,
also tilted) or as **Holder with milling tool**.

In the Programming operating mode there is no real datum. The simulation therefore places the blank
in the middle of the table, on the Mikron VCE 1000 on an assumed 100 mm clamping device – or, if a
fixture is mounted under [Tables → Fixtures](06_tabellen.md#fixtures), against its fixed jaw; the
movable jaw moves to the blank, and base body and jaws are included in the collision check.

## Target/actual comparison

*Target/actual…* loads an STL of the finished part. After material removal the difference is shown
in colour: yellow/red = remaining material, blue = too deep.
