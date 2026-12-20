# Setup

[← Contents](README.md)

## Starting

**With LinuxCNC:** in the INI of the machine

```ini
[DISPLAY]
DISPLAY = lcnc-cyclo
```

and start with `cyclo-start my_machine.ini` (or as usual with `linuxcnc my_machine.ini`;
`cyclo-start` can additionally show a [step before start](#step-before-start)). Ready-made
configurations are in `configs/sim/cyclo/`:

| Configuration | Machine |
|---|---|
| `cyclo_MikronSIM/cyclo_MikronSIM.ini` | Mikron VCE 1000: X 1025, Y 524, Z 580, B swivel head ±120°, xyzbh-kins, pivot 103.757 mm, manual tool change |
| `cyclo_4achs_xyzb/cyclo_4achs.ini` | model travelling column XYZ + B head (kinematics `xyzbh-kins`) |
| `cyclo_F3/cyclo_F3.ini` | F3: 3-axis mill (compound table), example part cover |
| `cyclo_F4-T-C/cyclo_F4-T-C.ini` | F4-T-C: XYZ + rotary table C, example part flange |
| `cyclo_F4-T-A/cyclo_F4-T-A.ini` | F4-T-A: XYZ + horizontal indexer A, example part square shaft |
| `cyclo_F5-TT-AC/cyclo_F5-TT-AC.ini` | F5-TT-AC: XYZ + tilting bridge A + rotary table C (`xyzac-trt-kins`), example part chamfer block |
| `cyclo_F5-TT-BC/cyclo_F5-TT-BC.ini` | F5-TT-BC: XYZ + tilting cradle B + rotary table C (`xyzbc-trt-kins`), example part chamfer block |
| `cyclo_F5-KK-CB-G/cyclo_F5-KK-CB-G.ini` | F5-KK-CB-G: XYZ + fork head C/B (`5axiskins`), example part chamfer block |
| `cyclo_F5-KT-BC/cyclo_F5-KT-BC.ini` | F5-KT-BC: XYZ + swivel head B + rotary table C (`maxkins`, always TCP), example part chamfer block |
| `cyclo_F4-K-A/cyclo_F4-K-A.ini` | F4-K-A: XYZ + swivel head A (`cyclokins`), example part chamfer block |
| `cyclo_F5-KK-CA-G/cyclo_F5-KK-CA-G.ini` | F5-KK-CA-G: XYZ + fork head C/A (`cyclokins`), example part chamfer block |
| `cyclo_F5-KK-CB-E/cyclo_F5-KK-CB-E.ini` | F5-KK-CB-E: XYZ + one-sided head C/B (`cyclokins`), example part chamfer block |
| `cyclo_F5-KK-CA-E/cyclo_F5-KK-CA-E.ini` | F5-KK-CA-E: XYZ + one-sided head C/A (`cyclokins`), example part chamfer block |
| `cyclo_F5-KT-AC/cyclo_F5-KT-AC.ini` | F5-KT-AC: XYZ + swivel head A + rotary table C (`cyclokins`), example part chamfer block |
| `cyclo_F5-KT-BA/cyclo_F5-KT-BA.ini` | F5-KT-BA: XYZ + swivel head B + indexer A (`cyclokins`), example part chamfer block |
| `cyclo_F5-KT-B45C/cyclo_F5-KT-B45C.ini` | F5-KT-B45C: XYZ + 45° nutating head + rotary table C (`cyclokins`), example part chamfer block |
| `cyclo_F5-TT-B45C/cyclo_F5-TT-B45C.ini` | F5-TT-B45C: XYZ + 45° nutating table with rotary table C (`cyclokins`), example part chamfer block |
| `cyclo_FD5-KT-AC/cyclo_FD5-KT-AC.ini` | FD5-KT-AC: like F5-KT-AC, rotary table C can also turn, example part turned part |
| `cyclo_FD5-KT-BC/cyclo_FD5-KT-BC.ini` | FD5-KT-BC: like F5-KT-BC (`maxkins`), rotary table C can also turn, example part turned part |
| `cyclo_FD5-KT-B45C/cyclo_FD5-KT-B45C.ini` | FD5-KT-B45C: like F5-KT-B45C, rotary table C can also turn, example part turned part |
| `cyclo_FD5-TT-AC/cyclo_FD5-TT-AC.ini` | FD5-TT-AC: like F5-TT-AC, rotary table C can also turn, example part turned part |
| `cyclo_FD5-TT-BC/cyclo_FD5-TT-BC.ini` | FD5-TT-BC: like F5-TT-BC, rotary table C can also turn, example part turned part |
| `cyclo_FD5-TT-B45C/cyclo_FD5-TT-B45C.ini` | FD5-TT-B45C: like F5-TT-B45C, rotary table C can also turn, example part turned part |
| `cyclo_D4-R-XYZC/cyclo_D4-R-XYZC.ini` | D4-R-XYZC: lathe with turret X/Y/Z and spindle C (trivkins), example part shaft |
| `cyclo_D4-R-XZC/cyclo_D4-R-XZC.ini` | D4-R-XZC: lathe with turret X/Z and spindle C (trivkins), example part shaft |
| `cyclo_FD5-KT-BC-L/cyclo_FD5-KT-BC-L.ini` | FD5-KT-BC-L: mill-turn centre, milling head B above a horizontal turning spindle C (`cyclokins`), example part shaft |
| `cyclo_F5-TT-AB-H/cyclo_F5-TT-AB-H.ini` | F5-TT-AB-H: horizontal machining centre (horizontal spindle), tilting trunnion A + rotary table B (`cyclokins`), example part chamfer cube |
| `cyclo_FD5-TT-AB-H/cyclo_FD5-TT-AB-H.ini` | FD5-TT-AB-H: like F5-TT-AB-H, rotary table B can also turn, example part turned part |
| `cyclo_F6-KKT-BC45-C/cyclo_F6-KKT-BC45-C.ini` | F6-KKT-BC45-C: 6-axis, plate head B + nutating axis C45 (A) + rotary table C (`cyclokins`), example part chamfer block |
| `cyclo_F6-KKT-B45C45-C/cyclo_F6-KKT-B45C45-C.ini` | F6-KKT-B45C45-C: 6-axis, double nutating head B45/C45 (B/A) + rotary table C, example part chamfer block |
| `cyclo_F6-KKT-B45C45-C-ZH/cyclo_F6-KKT-B45C45-C-ZH.ini` | F6-KKT-B45C45-C-ZH: like F6-KKT-B45C45-C, horizontal Z, faceplate C, example part chamfer block |
| `cyclo_F6-KKT-BC-C-ZH/cyclo_F6-KKT-BC-C-ZH.ini` | F6-KKT-BC-C-ZH: 6-axis, head B + right-angle head C90 (A), horizontal Z, faceplate C, example part chamfer block |
| `cyclo_F6-KKT-BC-C-H/cyclo_F6-KKT-BC-C-H.ini` | F6-KKT-BC-C-H: 6-axis, plate head B + right-angle head C90 (A), horizontal spindle, rotary table C, example part chamfer block |
| `cyclo_F6-KKT-CA-C/cyclo_F6-KKT-CA-C.ini` | F6-KKT-CA-C: 6-axis, fork head C/A (head C is called B) + rotary table C, example part chamfer block |

The names F3, F4-T-C … follow the kinematics catalogue. Each simulation machine has a simple
3D model (machine view, limit and collision check) and opens its example part on start
(`[DISPLAY] OPEN_FILE`, template from `cyclo/examples/sim/`, copied to `~/.lcnc-cyclo/beispiele/`
on first start). Start command per machine: `cyclo-F3`, `cyclo-F4-T-C` and so on.
Overview of all simulation machines with pictures, short description and limitations: `configs/sim/cyclo/Simulationsmaschinen_ENG.pdf` (rebuild with `python3 tools/sim_uebersicht.py`).
Kinematics catalogue (naming scheme, schematic picture per kinematics, LinuxCNC kinematics of the simulation machine): `configs/sim/cyclo/Kinematiken_ENG.pdf` (rebuild with `python3 tools/kinematik_katalog.py`).

**Turning** (FD5-…, D4-…): the tool table has the types *Turning tool (outside)* and *Turning tool (inside,
boring bar)*. With a turning tool the material removal simulation treats the workpiece as rotating (rotary
table or spindle C runs); with every other tool it stands still. On the lathes the spindle axis Z is
horizontal, X is the radius and points up in the view; the tool comes from above. With a horizontal spindle
the removal view shows only the upper half of the part. Tool lengths are 0 on the lathes (tip = reference
point).

**6-axis** (F6-…): in the catalogue head and table are both called C. LinuxCNC knows each letter only once,
so the rotary table stays C and the head axes are called B (outer) and A (inner). Six axes for five degrees
of freedom: when tilting (PLANE, TCPM) the rotary table stays put and the head does the tilting; only if
the head cannot reach the orientation on its own does the table turn, as little as possible. To turn the
table on purpose, program C directly (example part: two chamfers with C ±90°). On the machines with a
horizontal spindle (-H, -BC-C-ZH) tool lengths are 0 and TCPM is switched on before the first cut.

**Without LinuxCNC** (programming, simulation, practising the operation):

```sh
cd cyclo
python3 -m cyclo --mock [--open examples/BOHREN_200.h] [--dark] [--font 12] [--size full]
```

| Option | Effect |
|---|---|
| `--mock` | simulated axes instead of LinuxCNC |
| `--open file` | open a program in Programming |
| `--mode run` | start operating mode (`start`, `files`, `tables`, `program`, `manual`, `run`) |
| `--dark`, `--font n`, `--size WxH\|full` | appearance |

The environment variable `CYCLO_MACHINE=mikron` selects the machine model even without an INI.

## Adding your own machine

This is how you bring a machine that already runs with LinuxCNC (e.g. with Axis) under LCNC-Cyclo.
**The existing configuration is only copied, nothing is changed in the original** – the machine
then still starts as usual with the old user interface.

**1. Create a copy**

```sh
cyclo-neue-maschine ~/linuxcnc/configs/my_mill/my_mill.ini   [name]
```

This creates `~/linuxcnc/configs/cyclo_<name>/` (without a name: the name of the INI) and in it
`cyclo_<name>.ini`. In the copy the following is adapted:

| What | Why |
|---|---|
| `[DISPLAY] DISPLAY = lcnc-cyclo` | new user interface; the old entry stays as a comment |
| PyVCP/GladeVCP panels and POSTGUI HAL files with panel pins commented out | the old panels do not exist under LCNC-Cyclo, LinuxCNC would otherwise abort at start-up |
| `[FILTER]` for `.h` | dialog programs run through `dialog2ngc` |
| `[RS274NGC] SUBROUTINE_PATH` | cycle folder of LCNC-Cyclo added at the front |
| `[CYCLO]` | working folder and commented-out templates for TCP and machine model |
| Paths | paths leading out of the folder become absolute; datum file and tool table are fetched into the copy so that the copy never writes into files of the original |

The script lists every change; lines with **PRÜFEN** (check) need your attention. If the target
folder already exists, it aborts instead of overwriting anything.

**2. Add back omitted signals**

If a POSTGUI HAL file was commented out, check whether it connects other signals apart from panel
pins (spindle, coolant, probe …). Take these over into a file of your own in the copy and enter it
there as `POSTGUI_HALFILE`. Controls and displays of the old panels can be rebuilt as
[custom pages under Status](#custom-pages-under-status).

**3. Complete `[CYCLO]`** (in `cyclo_<name>.ini`, see [INI entries](#ini-entries))

* Machine with swivel axes and TCP (switchkins): enter `M128`, `M129`, `TCP_PIN` to match your own
  remaps.
* `MACHINE_MODEL`: so far only the models `xyzb` and `mikron` exist. Without the entry only the
  machine view with head/table collision is missing; lines, material removal and limit switch
  check still work.
* `LANGUAGE = en` for the English user interface.

**4. Start**

```sh
cyclo-<name>
```

The command is created when the machine is taken over and is kept by `cyclo-update`.

**5. Dry run first**

Before there is material on the table: check emergency stop, homing, manual operation in all axes,
tool change, spindle and coolant, then run a program without a workpiece at a distance above the
table. The cycles are our own developments and still being tested – look at the result in the
simulation before it goes to the machine.

**Back to the old user interface:** simply start the original INI (`linuxcnc my_mill.ini`).
**Remove the copy:** delete the folder `~/linuxcnc/configs/cyclo_<name>` and run `cyclo-update`.

## INI entries

```ini
[CYCLO]
MACHINE_MODEL = mikron   # machine model for simulation and collision check (xyzb, mikron)
WORK_DIR = ~/.lcnc-cyclo           # MDI programs, generated G-code, comments of the datums
M128 = M428                  # M function for TCPM on (remap/switchkins)
M129 = M429                  # TCPM off
TCP_PIN = kinstype.is-1      # HAL pin that reports active TCP kinematics
NICE = 5                     # priority of the user interface behind task/io/halui (0 = same, 10 = further behind)
LANGUAGE = de                # default language of the user interface (de, en); the choice in Settings takes precedence

[CYCLO_FILES]                  # further locations under "Files" (buttons above the folder tree)
ROOT = Server | /mnt/datenpool/NC_Files    # name | path, can be given several times
EXAMPLES = 1                   # supplied examples as location "Examples" (0 = off)

[CYCLO_KEYS]                   # change the PC key assignment of the dialog functions
L = L
CYCL_DEF = Shift+Z
```

Also read: `[DISPLAY] PROGRAM_PREFIX` (program folder), `DEFAULT_LINEAR_VELOCITY` (jog feed rate),
`[RS274NGC] SUBROUTINE_PATH` and `PARAMETER_FILE`, `[EMCIO] TOOL_TABLE`, `[TRAJ] COORDINATES`.

Dialog programs can also be opened in Axis: `[FILTER] PROGRAM_EXTENSION = .h Dialog` and
`h = dialog2ngc`.

**Datums and tools in the repository:** files that LinuxCNC writes during operation
(`PARAMETER_FILE`, `TOOL_TABLE`) do not belong in Git. Instead the repository contains
`<file>.vorlage` (template); if the real file is missing, `cyclo-start` creates it from the template
at start-up.

## Language

**Settings → Appearance → Language** selects the language of the user interface (Deutsch, English).
The change happens when the user interface restarts – the question about it follows immediately;
LinuxCNC keeps running. The choice applies to the user (`~/.config/lcnc-cyclo/language`); without a
choice `[CYCLO] LANGUAGE` from the INI applies, otherwise German. For a test `CYCLO_LANG=en` is
enough as well.

The programs stay the same in every language (`TOOL CALL`, `L X+10`, `CYCL DEF 200 BOHREN` …), so a
program written in German also runs under the English user interface. Only the short comments after
the Q parameters are written by the form in the selected language; when reading they do not matter.
Messages from LinuxCNC itself come in the language of LinuxCNC. The help is shown in the language of
the user interface (`doc/help/<language>`, German in `doc/hilfe`); a page that does not exist in that
language is shown in German.

**Maintaining translations:** the texts are in German in the code (`_t("…")`), the translations in
`cyclo/cyclo/locale/<language>.po` – editable e.g. with Poedit. After changes to the code,
`python3 tools/i18n_extract.py` updates the files; `--missing en` lists what is still missing. A new
language: create a `.po` file and add it to `LANGUAGES` in `cyclo/i18n.py`. If a translation is
missing, the German text appears. Custom pages (`seiten/*.py`) can use the same: `from cyclo.i18n
import _t`. The help pages of a language are in `doc/help/<language>` with the same file names as in
`doc/hilfe`; the fixed anchors (`<a id="zyklus-200">`, `<a id="bezugspunkte">`) must stay the same,
the help button jumps to them.

## Machine parameters

**Settings → Machine parameters…** shows the most important values of the INI as a tree in two
levels:

| Level | Content | Code number |
|---|---|---|
| User parameters | manual operation (jog feed rate, increments), overrides, display | `[CYCLO_PARAMS] USER_CODE`, default 123 |
| Machine parameters | path (rapid traverse/path velocity), per axis rapid traverse, acceleration, software limits, backlash, following error; tool change position; spindle speed | `[CYCLO_PARAMS] MACHINE_CODE`, default 1234 |

Without a code number all values are only visible. Velocities are shown and entered **per minute**
(the INI has them per second). Every line shows the corresponding INI entry. **Save** lists the
changes for confirmation, creates a backup `Mikron.ini.bak-YYYYMMDD-HHMMSS` and changes only the
affected lines (comments stay). LinuxCNC reads the values only at start-up – the user interface
then offers a restart.

![Machine parameters](../../hilfe/bilder/maschinenparameter.png)

**Diagnostics** (also under Settings): HAL plan (see below) and, only with LinuxCNC, HAL
configuration (halshow), HAL oscilloscope (halscope), HAL meter (halmeter), axis tuning/PID
(emccalib) and latency test – each as a window of its own, as far as available in the installation.
If watch lists are saved in the folder of the INI (`*.halshow`, in halshow via
*File → Save Watch List*), there is a button for each one that opens halshow directly with this
list.

### HAL plan (block diagram)

**Settings → HAL plan…** shows the running HAL as a block diagram: every block is a HAL instance
(e.g. `J0_pid`, `joint.0`, `halui`, an EtherCAT terminal), every wire a signal. Sources (inputs,
controls) are on the left, sinks (controllers, outputs) on the right. The number in the block header
is the position in the servo thread.

- **Live**: the values are read about three times per second. Bit signals light up **green** as long
  as they are TRUE – if you press a key or a home switch switches, you see the wire light up.
  Numbers are blue, integers violet.
- **Clicking**: a wire or pin selects the signal (driver, readers, value and the line in the HAL file
  where it is wired with `net`). A block shows all pins with value, signal and short description
  from the LinuxCNC manual or the component sources.
- **Trace forward** marks in orange what the selected signal acts on further through the blocks,
  **Trace backward** where it comes from. **Clear marking** removes this again.
- **Search** finds blocks, pins and signals (part of the name is enough).
- The mouse wheel zooms, dragging pans the view, blocks can be rearranged with the mouse.
  **Also unconnected blocks** and **All pins** show the rest.

Without LinuxCNC (simulation) the HAL plan opens with example data of the Mikron configuration.

#### Editing

**Edit** switches on the second toolbar:

- **Add block…** selects a component from the LinuxCNC library (and2, or2, not, timedelay,
  oneshot, scale, mux2, limit2, pid, conv_bit_float … – over 100 components with pins and
  description). Enter name and thread, the block appears in the middle of the picture.
- **Connect:** click a pin (it gets an orange outline), then click the target pin – or drag from one
  pin to the other. Esc cancels. In edit mode blocks are moved by their header. If one of the pins
  is already on a signal, the other one is added to it; otherwise the HAL plan asks for a signal
  name. If the types do not match (e.g. bit → float), a hint names the matching conversion block.
- **Set value:** double-click an unconnected input (corresponds to `setp`).
- **Right-click** on a wire or pin: disconnect; on a block: show all pins, or – if it was created in
  the HAL plan – remove it.

Everything is first **pending** (dashed red). **Undo** takes back the last step, **Discard** all of
them. **Apply** shows the list of `halcmd` commands (and a warning if the machine is switched on),
executes them in the running HAL and saves them:

| File (next to the INI) | Content | Entry in the INI |
|---|---|---|
| `cyclo_halplan.hal` | `loadrt`/`addf` of new blocks | last `[HAL] HALFILE` |
| `cyclo_halplan_postgui.hal` | `net`, `setp`, `unlinkp` | last `[HAL] POSTGUI_HALFILE` |

The existing HAL files stay unchanged; the INI gets the two lines when saving for the first time
(with backup `*.bak-YYYYMMDD-HHMMSS`). Both files are normal HAL files and can also be changed or
deleted by hand.

New blocks of a component that is not loaded yet run immediately. If the component is already
loaded (e.g. `and2` in the machine HAL), LinuxCNC cannot load it a second time – the block then takes
effect **after the next start of LinuxCNC** and stays dashed until then. For this the INI must
contain `[HAL] TWOPASS = on` (the case on the Mikron): LinuxCNC then combines all `loadrt` of the
same component. Components with their own load parameters (Mesa, EtherCAT, lincurve with
`personality` …) cannot be created in the HAL plan.

![HAL plan editing: new blocks, pending](bilder/halplan_bearbeiten.png)

![HAL plan with traced signal](bilder/halplan.png)

![HAL plan: block with pin descriptions](bilder/halplan_block.png)

## Exchange drive (server via SSH)

Fetch NC programs from the server **without** mounting a network drive (SMB/NFS). A mounted drive
stays in the system permanently; if the server is gone, file dialogs and LinuxCNC hang, and name
lookup sends broadcasts on all network cards – including the machine network (Mesa/EtherCAT). The
exchange drive only connects for the duration of a transfer via SSH/SFTP, with a timeout, low
priority and limited bandwidth, and only while the machine is idle.

Requirement: SSH access to the server (Linux server: package `openssh-server`) with GNU `find`.

```bash
cyclo-tauschlaufwerk cnc@192.168.1.10:/Datenpool/LinuxCNC/NC_Files
```

The script creates an SSH key if needed, transfers it once (asking once for the password of the
server user), checks the folder and enters everything under *Settings → Exchange drive*. Further calls:

| Call | Effect |
|---|---|
| `cyclo-tauschlaufwerk` | asks for server, user and folder |
| `cyclo-tauschlaufwerk --pruefen` | test the connection with the saved settings |
| `cyclo-tauschlaufwerk --netz` | check the control's network (changes nothing) |
| `cyclo-tauschlaufwerk --aus` | switch the exchange drive off |
| `cyclo-tauschlaufwerk --zoller <folder>` | fetch the presetter's measurement files from there ([tool measurement](06_tabellen.md#fetching-measurement-files-from-the-server)) |

Enter the server **by IP**, not by name – then there is no name lookup by broadcast. *Settings →
Exchange drive* also has port, key, bandwidth (default 2000 KByte/s) and the local folder, plus the
button **Test connection**. For all users of the machine it also works in the INI:

```ini
[CYCLO]
SHARE_HOST = 192.168.1.10
SHARE_USER = cnc
SHARE_PATH = /Datenpool/LinuxCNC/NC_Files
```

### Network of the control

So that network traffic never disturbs the machine connection (`cyclo-tauschlaufwerk --netz` shows
the state):

1. Do not let NetworkManager manage the Mesa and EtherCAT cards:
   `sudo nmcli dev set <card> managed no`; the Mesa card with a fixed IP, no default route and no IPv6.
2. Only one default route, via the house LAN (`ip route show default`).
3. Switch off broadcasts: `sudo systemctl disable --now avahi-daemon avahi-daemon.socket`; in
   `/etc/systemd/resolved.conf` `LLMNR=no` and `MulticastDNS=no`.
4. Remove network drives (SMB/NFS) from `/etc/fstab`.
5. Put the interrupts of the house-LAN card on a core that is not isolated for real time.

## Machine data collection (MDC)

The `cyclo-mde` service reads a **Siemens SENTRON PAC3100** energy meter via Modbus RTU (RS485) and
records the runs in `mde.sqlite` (view and booking: [MDC / Projects](06_tabellen.md)).
It runs in user space at low priority, makes no network access and keeps recording without the
meter (then without kWh).

**Connection:** PAC connector X3 (Com, +/B, −/A) to a dedicated USB-RS485 adapter, preferably
isolated; not on the drive's USS bus. On the PAC: Modbus RTU, address 126, 19200 baud, 8N2 (factory
setting) and under SETTINGS > ENERGY COUNTER > ACTIVE ENERGY **IMPORT** (factory setting NET).

```ini
[HAL]
HALCMD = loadusr -W cyclo-mde

[MDE]
PORT = /dev/serial/by-id/usb-FTDI_…-if00-port0   # stable adapter name
ADDRESS = 126
BAUD = 19200
PARITY = N
STOPBITS = 2
DB = mde.sqlite        # relative to the INI
PRICE_KWH = 0.28       # initial price, later under MDC / Projects → Energy price
RATE_HOUR = 0          # machine hourly rate €/h (optional)
SIM = 0                # 1 = simulated meter (sim machines)
```

HAL pins of the `cyclo-mde` component: `power-kw`, `meter-kwh`, `session-kwh`, `session-eur`,
`comm-ok`, `comm-errors`, `run-kind` (0 off, 1 idle, 2 manual/MDI, 3 program).

**Console tool `pac-tool`** (`--port …`; LinuxCNC may be running, except for `reset`):

| Command | Effect |
|---|---|
| `show` | voltages, currents, power, meter readings and counting mode |
| `watch` | power and meter reading continuously |
| `dump [--json file]` | all measured values, counters, settings and device info in plain text |
| `set <key> <value>` | change a setting (e.g. `set energiezaehlung Bezug`, `set i_invert 7`); backup to `~/pac_sicherung/` first, read back afterwards |
| `reset energie\|minmax\|alles` | reset counters or min/max on the PAC to 0 |

**Checking the wiring:** under load (e.g. spindle on) all three active powers in `dump` must be
positive. If one phase is negative, its current transformer is reversed (`set i_invert …`, bit 0 = L1,
1 = L2, 2 = L3). If two phases look wrong and their angle from active and reactive power is about
120° off, two transformers are swapped – that can only be fixed by rewiring.

**Starting over:** quit LinuxCNC, `pac-tool --port … reset alles`, then
`cyclo-mde --ini machine.ini --reset-data` (deletes meter readings, runs and bookings after a backup
copy; projects and energy prices are kept).

## SolidCraft (optional, CAD model)

For the [CAD model](02_programmieren.md#cad-model-step) workspace Cyclo needs the command-line
program `solidcraft-cli` from SolidCraft. It is not installed along with Cyclo. The easiest way is
in the terminal:

    cyclo-solidcraft-add

The script detects the system (Debian/Ubuntu or Nobara/Fedora) and an existing SolidCraft
installation. If SolidCraft is already there, it updates it in the same way; otherwise it asks:

| Type | What happens | Good for |
|---|---|---|
| **paket** (package, recommended) | download the `.deb` or `.rpm` from the SolidCraft site, verify the checksum, install with apt/dnf (sudo) | Debian 13, Nobara |
| **flatpak** | add the SolidCraft repository and install or update the Flatpak (this user only); a Flatpak installed from a `.flatpak` file gets an update source in the process | Flatpak users |
| **appimage** | AppImage to `~/.local/lib/lcnc-cyclo`, unpacked once (no sudo, no FUSE needed) | without root rights |
| **quelle** (source) | fetch the own fork `Slayer1000/solidcraft` to `~/solidcraft` and build `solidcraft-cli` (Rust via rustup; slower with little RAM, but more economical) | own changes to SolidCraft |

Afterwards it enters the call under *Settings → CAD* and tests it with `examples/cad/TESTTEIL.step`.
Then restart Cyclo.

Further calls: `cyclo-solidcraft-add --pruefen` (show status and test), `--update`, `--neu` (even if
up to date), `--art paket|flatpak|appimage|quelle`, `--entfernen` (remove), `--ja` (no questions),
`--repo`/`--zweig`/`--ordner` (repository/branch/folder) for building it yourself, `--help`.

It also works by hand: under *Settings → CAD* enter the path to `solidcraft-cli` (file, folder or
just `solidcraft-cli` if it is in the search path) or `flatpak` (or `flatpak:<app ID>`, default
`io.tangencylabs.solidcraft`). With the Flatpak, Cyclo grants access to the folder of the STEP file
(read only) and to its working folder under `~/.cache/lcnc-cyclo/cad` – otherwise the Flatpak would
only see `~/Documents` and its own `/tmp`.

Cyclo calls SolidCraft only when loading a STEP file, never during machining; so it does not have
to be installed on the control computer.

## Simulation service (optional, additional computer)

Material removal in the simulation can be computed in the separate service
[cyclo-simd](https://github.com/Slayer1000/cyclo-simd) instead of on the control computer – on an
additional computer in the local network (ideally with a graphics card) or on a server. The user
interface only sends a job and shows the result: the result, the program test and the workpiece view
while machining come from the service, and the control computer is not slowed down. The control never
depends on the service: if it cannot be reached, the user interface computes as before and shows a
notice once.

### Setting up the additional computer

Requirements:

* Debian 13 on the additional computer, in the **local network** (never on the machine's
  EtherCAT/Mesa network)
* a graphics card with Vulkan (AMD, Intel incl. Arc, Nvidia) is recommended but not required –
  without one the service computes on the CPU
* SSH access to GitHub for this user (both repositories are private)

In a terminal on the additional computer, **as a normal user** (not with `sudo` – otherwise git uses
root's SSH key):

    sudo mkdir -p /opt/cyclo-simd && sudo chown "$USER": /opt/cyclo-simd
    git clone git@github.com:Slayer1000/cyclo-simd.git /opt/cyclo-simd
    /opt/cyclo-simd/install/install-zusatzrechner.sh

The script

1. installs the packages (Python, numpy, websockets, Vulkan drivers),
2. fetches lcnc-cyclo into `/opt/lcnc-cyclo` (simulation and machine models),
3. creates the Python environment with `wgpu` (Vulkan),
4. sets up the user `cyclo-simd`, the configuration `/etc/cyclo-simd/config.toml`, the access key
   `/etc/cyclo-simd/schluessel` and the systemd service `cyclo-simd`, and starts it,
5. finally shows the **address** and **access key** for Cyclo.

On first start the service measures its computing power (a few seconds) and recommends a quality
from it (see below).

| Option | Meaning |
|---|---|
| `--adresse IP` | local network address the service binds to (otherwise detected automatically) |
| `--port N` | port (default 8765) |
| `--lcnc-cyclo DIR` | use an existing lcnc-cyclo copy instead of cloning |
| `--lcnc-cyclo-stand REF` | branch, tag or commit of lcnc-cyclo (default `master`) |
| `--ohne-grafikkarte` | CPU only |
| `--trocken` | only show what would be done |
| `--hilfe` | all options |

The script can be run again at any time; the existing configuration and key are kept.

### Enabling it in Cyclo

On the control under *Settings → Simulation*:

* *Compute material removal*: **In the cyclo-simd simulation service**
* *Simulation service address*: the address shown by the script, e.g. `ws://192.168.1.20:8765`
* *Simulation service access key*: the key shown
  (on the additional computer at any time: `sudo cat /etc/cyclo-simd/schluessel`)
* *Quality in the service*: **Automatic** uses the recommendation from the performance test;
  *Normal*, *Fine*, *Very fine* and *Highest* set the grid resolution

While computing, the bottom of the simulation shows "Simulation service … %", afterwards the
computing time.

### Checking

On the additional computer:

    systemctl status cyclo-simd                     # is the service running?
    sudo journalctl -u cyclo-simd -f                # log: graphics card, performance test, connections

Measure the computing power again (e.g. after fitting a graphics card), then restart the service:

    sudo -u cyclo-simd /opt/cyclo-simd/venv/bin/python -m cyclo_simd leistungstest \
        --config /etc/cyclo-simd/config.toml
    sudo systemctl restart cyclo-simd

From the control computer, if cyclo-simd is cloned there:

    python3 -m cyclo_simd senden examples/auftrag_taschen.json \
        --adresse ws://192.168.1.20:8765 --schluessel …

### Updating

**lcnc-cyclo on the additional computer must be at the same version as on the control** – otherwise
the service rejects jobs (machine model does not match) and Cyclo computes itself. After an update on
the control, also run here:

    git -C /opt/cyclo-simd pull
    /opt/cyclo-simd/install/install-zusatzrechner.sh

The script brings `/opt/lcnc-cyclo` to `master` (other version: `--lcnc-cyclo-stand`) and restarts the
service. Settings → Simulation → **Test connection** in Cyclo shows whether everything fits (engine
with the lcnc-cyclo version, graphics card, recommended quality).

At boot the service waits up to one minute until the network has the address from the configuration –
“could not bind” messages right after booting are thus gone.

### Notes

* **Graphics card:** `vulkaninfo --summary` must list it. Older AMD graphics (e.g. in the HP t620)
  often run under Linux with the old radeon driver without Vulkan – the script detects this and
  names the GRUB entries. Intel Arc needs *Resizable BAR* enabled in the BIOS.
* **Security:** the service only accepts connections with the correct key. The key is sent
  unencrypted over the network – sufficient in your own local network; never expose the port to the
  internet. With an active firewall (ufw) the script shows the matching rule.
* **Service on the control computer itself:** also possible (local socket, leave the address in Cyclo
  empty); then use `niedrig = true` in the configuration so it only uses idle time and stays off the
  real-time cores.

| Notice in Cyclo | Cause |
|---|---|
| *Simulation service not reachable* | service stopped, wrong address, firewall, computer in the wrong network |
| *access key missing or wrong* | check the key in the settings |
| *machine model … different version* | keep lcnc-cyclo the same on the additional computer and the control (Updating) |
| *service grid does not match* | same as above |

## Step before start

Some machines must be prepared before LinuxCNC starts – e.g. if the drives home themselves and
EtherCAT would block this as soon as LinuxCNC runs. For this there is an **optional** section in the
INI; without it `cyclo-start` (or `lcnc-cyclo-start`) starts immediately.

```ini
[CYCLO_START]
TITLE = Prepare Mikron
MESSAGE = 1. Main switch on, release emergency stop.|2. Press the home button.|3. When all axes have stopped: start LinuxCNC.
CHECK = ./pruefe_antriebe.sh   # optional: command, return value 0 = ready (is repeated)
CHECK_PERIOD = 1.0             # seconds between two checks
AUTO_START = 0                 # 1 = start without a click when the check succeeds
```

`|` starts a new line. Without `CHECK` the operator confirms personally; with `CHECK` the window
shows the last output line of the command and turns green as soon as it returns 0. Starting is
possible at any time anyway (*Start anyway*).

![Step before start](../../hilfe/bilder/vorstart.png)

## Switching off and restarting

**Off** at the bottom of the control bar:

| Action | Effect |
|---|---|
| Restart user interface | LinuxCNC keeps running, the machine stays on; custom pages are connected to their HAL signals again |
| Restart LinuxCNC | machine off, quit LinuxCNC and restart it via `lcnc-cyclo-start` (with the step before start) |
| Quit LinuxCNC | machine off, quit everything |
| Restart computer / Shut down | machine off, quit LinuxCNC, then `[CYCLO_SYSTEM] REBOOT` or `POWEROFF` |

None of this is possible while a program is running. Without LinuxCNC (`--mock`) only restarting the
user interface works.

```ini
[CYCLO_SYSTEM]
REBOOT = systemctl reboot       # default
POWEROFF = systemctl poweroff   # default
```

**Kiosk computer** (automatic login, `startx` → `cyclo-session`, settings in
`/etc/default/lcnc-cyclo` with `CYCLO_DIR` and `CYCLO_INI`): `cyclo/install/cyclo-session` starts via
`lcnc-cyclo-start`, i.e. with the step before start. *Restart LinuxCNC*, *Restart computer* and
*Shut down* are then handed over by the user interface to the session; *Quit LinuxCNC* opens the
service terminal, and closing it starts the control again.

```sh
sudo install -m 755 ~/lcnc-cyclo/cyclo/install/cyclo-session /usr/local/bin/cyclo-session
```

![Switching off](bilder/ausschalten.png)

## Data backup

Like on the tool presetter, the **Off** button asks before *Shut down computer*, *Restart computer* and
*Quit LinuxCNC* whether the machine data should be backed up. With *Yes, back up* the backup runs as soon
as LinuxCNC has shut down (only then are the datums written to the `.var` and the MDC database released),
with a small progress window; afterwards the chosen action continues. The question also shows the last
backup.

![Question when switching off](bilder/sicherung_frage.png) ![Backup finished](bilder/sicherung_fertig.png)

Everything that would be missing after a disk replacement goes into one ZIP file
(`Mikron_cyclo_2026-12-20_173000.zip`):

| Part in the ZIP | Contents |
|---|---|
| `maschine/` | whole INI folder: INI, HAL, pages, macros, datums (`*.var`), tool table, tools, holders, fixtures, cutting data, tool measurement, retract points, MDC database (`mde.sqlite`, consistent copy), `mde_live.json` |
| `extern/`, `home/…` | files named in the INI outside the INI folder (e.g. `TOOL_DB` with an absolute path) |
| `programme/` | `[DISPLAY] PROGRAM_PREFIX` and local `[CYCLO_FILES] ROOT` – not network drives, they are on the server already |
| `arbeitsordner/` | `[CYCLO] WORK_DIR` (datum notes, MDI, file store, trash) |
| `einstellungen/` | `~/.config/lcnc-cyclo` (settings, language, exchange drive) |
| `home/` | `~/.xinitrc`, `~/.bash_profile`, `~/pac_sicherung`, own `INCLUDE`; `~/.ssh` only with `SSH = 1` |
| `repo/` | untracked files in the repo outside the INI folder, e.g. own programs under `nc_files/` |
| `system/` | readable system files of the machine installation: EtherCAT, network, firewall, udev, kiosk, fstab, apt sources |
| `info/` | Git state including local changes (`git_lokale_aenderungen.patch`), package list, kernel, network, EtherCAT slaves, serial adapters, PAC3100 settings |

Plus `manifest.json` (origin, size and SHA-256 of every file) and `WIEDERHERSTELLEN.txt`.

The ZIP stays locally in `~/cyclo-sicherung` (the last 3) and is sent to the server via SSH/SFTP – server,
user and key as for the [exchange drive](#exchange-drive-server-via-ssh), folder under
*Settings → Backup*. The last 30 backups of this machine are kept there, older ones are deleted. If no
server is set or it cannot be reached, the window says so; the local copy is there anyway.

![Settings → Backup](bilder/einstellungen_sicherung.png)

```ini
[CYCLO_BACKUP]
ASK = poweroff reboot lcnc_quit      # actions that ask (lcnc_restart too); nie = off
SERVER_PATH = /Datenpool/LinuxCNC/Sicherung   # or Settings → Backup
KEEP = 30                            # backups on the server
LOCAL_DIR = ~/cyclo-sicherung
LOCAL_KEEP = 3
INCLUDE = ~/linuxcnc/configs/old     # more folders/files (repeatable)
EXCLUDE = *.stl                      # leave out (repeatable)
SYSTEM = 1                           # system files
SSH = 0                              # ~/.ssh (off by default: private keys don't belong on the server)
PAC = 1                              # read the energy meter settings
```

On the kiosk computer `cyclo-session` runs the backup; reinstall it once after the update:
`sudo install -m 755 ~/lcnc-cyclo/cyclo/install/cyclo-session /usr/local/bin/cyclo-session`.

### By hand

| Command | Effect |
|---|---|
| `cyclo-backup create` | back up now (local + server); `--nur-lokal`, `--ziel /media/usb` for a USB stick |
| `cyclo-backup files` | only show what would be backed up |
| `cyclo-backup list` | backups on the server and locally |
| `cyclo-backup verify <zip>` | check the checksums |
| `cyclo-backup restore <zip or name>` | restore; `--probe` only shows, `--nur maschine,programme` only parts |

`cyclo-backup` finds the INI through `/etc/default/lcnc-cyclo` (`CYCLO_INI`), otherwise use `--ini`. While
LinuxCNC runs, the datums in the `.var` are as of the last shutdown.

### After a disk replacement

1. Install Debian 13 (easiest with the same user name), clone the repo and run
   `cyclo/install/install-maschine-debian13.sh` – it sets up EtherCAT, network, firewall, udev and kiosk
   again. `WIEDERHERSTELLEN.txt` names the Git state of the backup.
2. Set up the exchange drive (`cyclo-tauschlaufwerk …`, creates a new SSH key) or copy the ZIP from a USB stick.
3. `cyclo-backup list` and `cyclo-backup restore <name>` – fetches the file from the server, checks the
   checksums and puts everything back in place (different user name: paths are remapped; different
   machine folder: `--maschinenordner`). Existing files are saved to
   `~/cyclo-sicherung/vor_wiederherstellung` first.
4. `cyclo-backup restore <name> --system` also writes back the system files (asks for sudo). Usually not
   needed after step 1; for comparison they are in the ZIP under `system/`.
5. Start the control and check datums, tools and MDC.

## Custom pages under Status

Displays and buttons of the machine (formerly pyvcp panels in Axis) go into the *Status* workspace
as **custom pages** – every page is a tab of its own next to *Overview*, *POS*, *TOOL* …

```ini
[CYCLO_PAGES]
PAGE = seiten/maschine.py      # relative to the INI, can be given several times
HAL_NAME = cyclo               # HAL component (default)

[HAL]
POSTGUI_HALFILE = cyclo_postgui.hal   # connects the pins, runs after the user interface has started
```

A page is a small Python file:

```python
TITLE = "Machine"

def build(page):
    g = page.group("Compressed air", columns=2)     # frame, widgets in 2 columns
    g.led("druckluft-6bar", "Compressed air 6 bar OK", off_color="#d23b2f")
    g.led("schmierung", "Central lubrication")
    r = page.row()                                  # side by side
    r.button(None, "TCP on", mdi="M429")            # MDI command on click
    r.toggle("taster-ein", "Probe on")              # switch -> bit output
    page.number("pivot-len", "Pivot", fmt="{:.3f}", unit="mm")
```

| Widget | HAL pin | Purpose |
|---|---|---|
| `led(pin, text, on_color, off_color, invert)` | bit IN | indicator light |
| `number(pin, text, fmt, unit)` | float IN | number |
| `bar(pin, text, min, max, unit)` | float IN | bar |
| `state(text, {pin: text, …})` | bit IN per entry | text of the first active pin (like pyvcp multilabel) |
| `button(pin, text, mdi=, confirm=, needs=)` | bit OUT (TRUE while pressed) | push button; `mdi` executes G-code, `confirm` asks first |
| `toggle(pin, text, initial)` | bit OUT | switch |
| `label`, `group`, `row`, `stretch` | – | text and layout |
| `pin(name, type, direction)`, `widget(qwidget)`, `every(ms, fn)` | free | own PyQt5 widgets and logic |

Every pin is called `cyclo.<file>.<pin>` in HAL, e.g. `cyclo.maschine.druckluft-6bar`. `needs="on"`
or `"idle"` locks a button while the machine is off or a program is running (automatic with `mdi`).
The pages can be tried out without a machine:
`CYCLO_PAGES=seiten/maschine.py python3 -m cyclo --mock` – then a click on an indicator light toggles
it for testing. Errors in a page are shown in its tab, the user interface keeps running.

![Custom page](bilder/seite_maschine.png)

Page of the real Mikron VCE 1000 (old panel without Easy Probe): `maschinen/Mikron/seiten/maschine.py`
with `maschinen/Mikron/cyclo_postgui.hal`; example for the simulation:
`configs/sim/cyclo/cyclo_MikronSIM/seiten/maschine_sim.py`.

## Machine model Mikron VCE 1000

The 3D model comes from the CAD of the machine (`4achs.step`, one STL per assembly). Measured on the
machine: table centre at X 510 / Y 281, spindle nose 699 mm above the table at Z 0. The simulation
assumes a 100 mm clamping device; to match, the simulation configuration has G54 = X460 Y231 Z−579
(blank 100 × 100 × 20 centred).

## Regenerating the help

```sh
python3 tools/make_help.py                 # German: screenshots and cycle reference
python3 tools/make_help.py --zyklen        # German: cycle reference only
python3 tools/make_help.py --lang en       # English (doc/help/en)
python3 tools/hilfe_pdf.py                 # help as PDF (doc/LCNC-Cyclo_Hilfe_DE.pdf, …_Help_ENG.pdf)
```

The cycle texts are in `tools/zyklen_texte.py` and `tools/zyklen_texte_en.py`, the help graphics come
from `cyclo/gui/helpimages.py`. The other pages are written by hand. The PDF version needs `pandoc` and
Chromium; regenerate it after changes to the help and commit it as well.
