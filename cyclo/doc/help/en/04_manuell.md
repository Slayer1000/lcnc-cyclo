# Manual operation

[← Contents](README.md)

The **Manual** operating mode has three applications: **Manual operation**, **MDI** and
**Reference axes**.

## Reference axes

After switching on the machine: *All axes* or *Axis X / Y / …* individually. Axes that have not
been referenced show the sign ⊘ in the positions.

### Park position

Before switching off, move the machine to the **park position**: soft key *Park position* under
*Reference axes* or in *Manual operation*. Cyclo shows the target and, after *Yes*, moves in machine
coordinates (G53). With the park position close to the reference switches, homing is short the next
time the machine is switched on.

- Z moves **first** if it goes up (retract), otherwise **last**.
- Only with the machine on and homed, and when nothing is running.
- Set it under *Settings → Operation*: *Park position* (e.g. `X990 Y500 Z-10`) and *Feed rate*
  (0 = rapid). If left empty, the machine configuration applies:

| INI `[CYCLO]` | Meaning |
|---|---|
| `PARK_POSITION` | e.g. `X990 Y500 Z-10` – only the axes named move |
| `PARK_FEED` | feed rate in mm/min; empty or 0 = rapid (G0) |

## Manual operation

![Manual operation with Set datum](bilder/bezugspunkt_setzen.png)

* **Positions** – axis values in large digits; choice of display: *ACTL* (workpiece coordinates),
  *NOML*, *RFACTL* (machine coordinates), *DIST* (distance to go). The active datum is shown at the
  top, e.g. `⌖ 0 (G54)`. Below it tool, length, spindle speed, feed rate.
* **Status** – program, state, operating mode, datum, overrides, TCPM; tabs POS, TOOL, CYC/GM.
* **Simulation** – follows the machine and shows the **toolpaths of the program from Program run**
  (the program that NC start would run), at the active datum. So while jogging you can see whether the
  path hits clamping screws, clamps or the vise. Show/hide: *View ▾ → Tool paths*.

Function bar:

| Button | Effect |
|---|---|
| Step | *continuous* or increment 1 / 0.1 / 0.01 / 0.001 mm |
| X− X+ Y− … | jogging: keep pressed (continuous) or one step |
| T… | load a tool (`T n M6 G43`) |
| S… | switch on the spindle with a speed |
| Set datum | shows/hides the *Set datum* area |
| Datum management | jumps to the [datum table](06_tabellen.md#datums) |
| Park position | moves to the [park position](#park-position) |

### Arrow keys (as in Axis)

In the *Manual* operating mode the keys move the axes as long as they are held:

| Key | Axis |
|---|---|
| ← / → | X− / X+ |
| ↑ / ↓ | Y+ / Y− |
| Page Up / Page Down | Z+ / Z− |
| [ / ] | 4th axis − / + (e.g. B) |

With **Shift** (as in Axis) or **Ctrl** at rapid. If a step size is selected in Manual operation, each
key press moves exactly one step. Releasing the key, focus moving to another window, a dialog or a
change of operating mode stops. If an input field has the focus, the keys belong to the field. Can be
switched off under *Settings → Operation*.

### Gamepad (Xbox controller)

A gamepad moves the machine in the *Manual* operating mode – convenient as long as there is no
machine keyboard with a handwheel. Xbox controllers work via USB, wireless adapter and Bluetooth
(drivers `xpad` or `xpadneo`); other controllers work too, you then teach the assignment.

**Safety:** the machine only moves while the **enabling button (LB)** is held. The **swivel
axis** has its own enabling button (**RB**): with LB alone B does not turn even if you pull Z on the
right stick slightly off-straight, and with RB alone Z does not move. Both held: all axes. Can be
switched off under *Settings → Gamepad* (then LB enables all axes). Releasing it,
changing the operating mode, unplugging the controller or a running program/MDI stops at once.
The machine never moves while the settings window is open. In addition:

- Cyclo queries the controller's **current state** every 50 ms (evdev) – a lost event can no longer
  leave a movement "hanging". Every stop is repeated in the following cycles.
- **Watchdog:** if there is no current controller data for more than 0.4 s (interface busy, radio link
  lost), Cyclo stops all axes and locks until the enabling button and sticks have been released once.
- If *Gamepad assignment* shows "js interface only", read access to `/dev/input/event*` is missing:
  `sudo usermod -aG input $USER`, then log in again.

**Stick zero point:** under *Settings → Gamepad assignment* the line next to **Set zero point** shows
the deflection of LX, LY, RX, RY in percent. If a released stick does not show about 0 %, release the
sticks, press **Set zero point** and save with OK (per controller). If a stick stays jittery, increase
the *dead zone* under *Settings → Gamepad* (default 20 %).

| Control | Default assignment |
|---|---|
| **LB** (hold) | enabling button for X, Y, Z |
| **RB** (hold) | enabling button for the rotary/swivel axis (4th axis, e.g. B) |
| Left stick | X and Y, stepless (stick up = Y+) |
| Right stick | up/down = Z+/Z− (with LB), left/right = 4th axis (with RB) |
| **RT** | faster, fully pressed up to rapid |
| D-pad | X / Y one step each |
| Y / A | Z+ / Z− one step |
| X / B | step size smaller / larger (0.001 … 10, starts at 0.1) |
| View | stop (all movements) |
| Menu | open Manual operation |

The stick deflection acts quadratically: a small deflection = very slow for touching off, full =
jog feed rate (`[DISPLAY] DEFAULT_LINEAR_VELOCITY`), with RT up to rapid.

*Settings → Gamepad* shows the controller live (pressed buttons light up, sticks show their
deflection) and the assignment (tab *Gamepad assignment*): press *Teach* in the row, then press the button on the controller
or move the stick or trigger in the direction. Also there: gamepad on/off, enabling button
required, stick dead zone, device (`auto` = first `/dev/input/js*`).

No controller found? `ls /dev/input/js*` – if it is missing, `sudo modprobe joydev` (permanently:
`echo joydev | sudo tee /etc/modules-load.d/joydev.conf`).

### Set datum

1. Move the tool to the reference edge or face (touch off, edge finder, gauge).
2. In the **Set datum** area enter, in the field of the axis, the value that the **current
   position** is to have – e.g. `X = −5` with a 10 mm edge finder at the left edge, or `Z = 0` on
   the surface.
3. **Set X** (or Enter in the field). The **0** key sets the axis to 0 immediately, *X Y Z = 0* all
   three, *Apply all entries* all fields that have been filled in.

In Z the **tool tip** applies: the length of the loaded tool is taken into account.

The value is written into the **active datum** or – selection *In datum* at the top – into another
row of the datum table without activating it. Technically this is `G10 L20`; afterwards the values
are in the table and in LinuxCNC.

Prerequisite: machine switched on, no program active (LinuxCNC also requires referenced axes).

## Probing

![Probing](bilder/antasten.png)

Measuring with a switching touch probe (3D probe) and setting the datum. Prerequisites: machine
switched on and referenced, touch probe loaded (*Load touch probe*, tool `[CYCLO] PROBE_TOOL`,
default **99**, type *Touch probe* in [tool management](06_tabellen.md#tool-management)), probe input
connected to `motion.probe-input` in HAL.

**Procedure:** move the probe by hand in front of / above the measuring point → select the
measuring method → parameters → *Start probing*. The result appears on the right. Enter nominal
values, tick the axes, select the datum → *Set datum*.

| Method | Start position | Result |
|---|---|---|
| Position / edge | in front of the face, direction X±, Y±, Z− | position of the face |
| Corner, outside | diagonally outside the corner, below the top edge | X and Y of the corner (offset = how far the probe moves along the face before each measurement) |
| Corner, inside | in the pocket near the corner | X and Y of the corner |
| Center of bore | roughly in the centre, at measuring depth | centre X/Y and diameter (3 or 4 points) |
| Center of boss | above the centre, above the boss | as above; give the approximate diameter, lowering and set-up clearance |
| Center of slot / web | in the slot or above the web | centre in X or Y and width |
| Center of rectangular pocket / boss | in the pocket or above the boss | centre X/Y, width X and Y |
| Rotation from edge | in front of the edge; second point at *Distance* along the edge | angle of the edge, can be applied as basic rotation (ROT) |
| Fixture position (vise) | between the jaws in front of the clamping face of the fixed jaw | origin and rotation of the vise for the setup, see below |
| Calibrate touch probe | in the ring gauge (ring Ø) or above a face of known height | effective ball radius or length error; *Save calibration* writes R or L into tool management |

Measuring uses `G38.2`, positioning `G38.3`: if the probe makes unexpected contact while
positioning, the machine stops and probing is aborted. After every contact the probe moves back by
the *Retract*. In X/Y the ball radius is taken into account (tool management R+DR), in Z the
underside of the ball measures (length L to the underside of the ball). *Cancel* or NC stop end
probing immediately.

Measure and apply the **rotation** first, then the corner or centre – a changed basic rotation
rotates the coordinate system about the datum.

Settings (INI, section `[CYCLO]`):

| Entry | Default | Meaning |
|---|---|---|
| `PROBE_TOOL` | 99 | tool number of the touch probe |
| `PROBE_FEED` | 100 | probing feed rate mm/min |
| `PROBE_FAST` | 1000 | positioning feed rate mm/min |
| `PROBE_SEARCH` | 20 | maximum probing distance mm |
| `PROBE_RETRACT` | 2 | retract mm |

### Checking and switching on a wireless probe

Before every probing run Cyclo checks the probe:

- **Already triggered?** If the probe input (`motion.probe-input`) already reports contact, probing
  does not start. This applies to wired probes too (e.g. plug pulled).
- **Wireless probe on?** If a ready input is set and the probe is off, Cyclo switches it on and waits
  until it reports ready (at most `PROBE_ON_TIMEOUT` seconds). It then gives it `PROBE_ON_SETTLE`
  seconds to settle and waits until the probe input is clear – some receivers briefly report "contact"
  right after switching on. Then **probing starts by itself**, no restart needed. Otherwise a message
  appears (check the battery and the line of sight to the receiver) and probing does not start.
- **Probe loaded:** as soon as the probe is in the spindle (after the tool change), Cyclo switches the
  wireless probe on right away.
- **Error / battery:** an error input blocks probing, the battery input only gives a notice.

After the last probing the probe stays on for `PROBE_OFF_DELAY` seconds and is then switched off –
at once when the probe leaves the spindle. Only what Cyclo switched on is switched off. The *Probing*
page shows the state (● ready / ○ off).

Automatic switching on can be turned off under *Settings → Operation* ("Check the wireless probe
before probing and switch it on automatically", default **on**); Cyclo then only checks and reports
a probe that is off. With a wired probe simply enter nothing.

INI entries, section `[CYCLO]` (all optional; `!` before a name inverts the input):

| Entry | Meaning |
|---|---|
| `PROBE_READY_PIN` | HAL pin or signal "probe on/ready" from the receiver |
| `PROBE_ON_PIN` | to switch on: a toggle output of a status page (e.g. `cyclo.maschine.taster-ein`) or a HAL signal with no other writer; Cyclo sets it to 1 or 0 |
| `PROBE_ON_MDI` / `PROBE_OFF_MDI` | instead or as well: MDI commands to switch on/off, e.g. `M64 P2` / `M65 P2` (several separated by `;`) |
| `PROBE_BATTERY_PIN` | battery low (notice only) |
| `PROBE_ERROR_PIN` | probe/receiver error (blocks probing) |
| `PROBE_INPUT_PIN` | probe input for the "already triggered" check, default `motion.probe-input` |
| `PROBE_ON_TIMEOUT` | seconds until "ready" and a clear probe input, default 8 |
| `PROBE_ON_SETTLE` | after "ready", wait this long before probing, default 1 |
| `PROBE_ON_WAIT` | without a ready input: wait this long after switching on, default 1 |
| `PROBE_OFF_DELAY` | seconds until switching off after the last probing, default 60; 0 = at once, −1 = never |

### Locating a fixture by probing

Measures where the vise sits on the table and enters it as the setup under
[Tables → Fixtures](06_tabellen.md#fixtures). Simulation and collision checking then use the real
position. The datum stays unchanged. The fixture measured is the one that is mounted there; if there
is only one in the table, that one.

1. Open the vise a little. Move the probe between the jaws: a few millimetres in front of the clamping
   face of the fixed jaw, below its top edge and above the base body. Across, as close to the middle
   of the jaw as possible.
2. Select the method *Fixture position*, *Probing direction* towards the clamping face (X±, Y±).
3. *Distance between points*: how far the probe moves along the clamping face for the second point
   (sign = direction). The rotation comes from this. The distance must fit on the jaw.
4. *Centre across*: **Start position** takes the start position as the centre. **Probe jaw sides**
   moves up over the fixed jaw (height from the jaw set + *Set-up clearance*) and probes both end faces.
   This is more accurate and also compares the jaw width with the jaw set.
5. *Start probing*. Sequence: 1st point on the clamping face, 2nd point offset by the distance, top of
   the base body (Z−) at the start position, optionally both sides. Afterwards the probe is back at the
   start position.
6. *Set fixture position* enters the origin (clamping face, centre, top of the base body = support)
   and the rotation and saves `spannmittel.json`.

The position is converted to machine coordinates via the active datum; a basic rotation is taken into
account, a G92 offset is not.

## AMC – Automated Machine Calibration (calibration set-up and kinematics)

![AMC](bilder/kalibrieren.png)

Tab **AMC** (last tab in manual operation).

Measuring the machine kinematics on a calibration sphere – for a B swivel head the pivot length
(spindle nose to B axis of rotation) and the B zero point. The calibration set-up consists of an
aluminium block with a reference face and a calibration sphere on a stem; it appears in the machine
view of the simulation (before it has been measured, in the middle of the table). The steps on the
left are worked through in order, completed steps get a ✓. Everything is stored in
`kalibrieraufbau.json` next to the tool database.

1. **Describe the set-up:** block X/Y/Z, reference face (position and size on the block), mill off
   by, sphere diameter (from the calibration certificate), sphere centre above the block corner
   X−/Y−/top edge, stem. The page warns if the sphere or stem is inside the reference face.
2. **Measure the set-up:** probe corner X−/Y− and top edge, then *Set datum on block corner*.
3. **Mill the reference face:** select the calibration cutter (measured, from tool management),
   S/F come from the cutting data for aluminium. The program `KALIBRIERUNG_PLANEN.h` (cycle 233) is
   generated and selected in program run. After milling, *Face is milled* – its height is now
   known exactly.
4. **Probe length:** probe above the milled face, *Measure length*, *Save calibration* – L of the
   probe in tool management is corrected.
5. **Probe on the sphere:** probe centrally above the sphere, *Probe sphere* (top, four points on
   the equator, top again). Result: sphere centre and effective probe radius; *Save probe radius*
   and repeat once.
6. **Kinematics:** the sphere is measured at several B angles with TCP.
   *Automatic measurement:* enter the B angles (B=0 is always measured as well), the set-up
   clearance for swivelling and the approach height above the sphere. For each angle the control
   moves up to the set-up clearance with TCP (M128), swivels B, positions above the sphere centre
   from step 5, lowers to the approach height with collision monitoring (G38.3) and probes the
   sphere; at the end back to B0 and TCP off (M129). Angles outside the travel range are rejected.
   *Cancel* or NC stop end the procedure immediately.
   *By hand:* TCP on, swivel B, probe above the sphere, *Measure sphere at current B*.
   *Evaluate* (immediately with the automatic procedure) shows the correct pivot length, the error
   of the B zero point, the residual error and the drift in Y.

The values are currently displayed and stored in the log; enter them by hand in HAL (pivot length)
or the INI (`HOME_OFFSET` of the B axis). With large B angles make sure that the probe shank does not
touch the sphere.

## MDI

MDI executes single blocks, either in **Dialog** or directly in **LinuxCNC G-code** – switch
*Dialog | G-code* in the function bar.

![MDI dialog](bilder/mdi_dialog.png)

**Dialog:** the MDI program `$mdi.h` is edited as in Programming (function keys, dialog).
**NC start** or *Execute block* executes the block under the cursor.

![MDI G-code](bilder/mdi_gcode.png)

**G-code:**

* The MDI program `$mdi.ngc` contains any LinuxCNC blocks. **NC start** executes the cursor line,
  with selected lines all selected lines one after the other. Comment lines are skipped.
* The **MDI line** at the bottom executes an input immediately with **Enter** – e.g. `G54`,
  `G28.1`, `G0 G53 Z0`, `G10 L20 P0 Z0`, `M19 R0`. Separate several blocks with `;`. ↑/↓ scrolls
  through the history, a double-click on a history entry puts it into the line.

Examples of direct G-code:

| Input | Effect |
|---|---|
| `G54` … `G59.3` | activate datum 0 … 8 |
| `G10 L20 P0 X0 Y0` | the current position becomes X0 Y0 in the active datum |
| `G10 L2 P2 X100 Y50 Z-300` | set datum 1 (G55) directly |
| `G28.1` / `G28` | store the current position as reference point / move to it |
| `G0 G53 Z0` | to Z0 in machine coordinates |
| `T3 M6 G43` | load tool 3 with length compensation |
