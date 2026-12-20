# LCNC-Cyclo – dialog operation for LinuxCNC

[Deutsch](README.md) · **English**

Shop-floor oriented user interface with dialog (conversational) programming and machining
cycles. Underneath, unmodified LinuxCNC runs with real G-code.
Concept and roadmap: [ARCHITEKTUR.en.md](ARCHITEKTUR.en.md).
**User help with pictures and cycle descriptions: [doc/help/en](doc/help/en/README.md)** (also as a [PDF](doc/LCNC-Cyclo_Help_ENG.pdf)) (in the user interface: **?** or F1).

> Only LinuxCNC G-code runs on the machine: dialog programs are converted beforehand by a
> translator of our own. No software and no data from HEIDENHAIN are included. HEIDENHAIN and TNC
> are trademarks of DR. JOHANNES HEIDENHAIN GmbH; LCNC-Cyclo is an independent project with no
> connection to it. Details: [About LCNC-Cyclo](doc/help/en/11_hinweise.md).


Open items and plans: [TODO.en.md](TODO.en.md).
Matching the cycles against CAM output (procedure and status): [doc/zyklenabgleich.en.md](doc/zyklenabgleich.en.md).

## Installation (dependencies, build, start commands)

**Just try it out** (Debian 13, also WSL2; no GitHub account needed), one line in the terminal:

```sh
curl -fsSL https://raw.githubusercontent.com/Slayer1000/lcnc-cyclo/master/cyclo/install/lcnc-cyclo-tester.sh | bash
```

This fetches the current state into `~/lcnc-cyclo`, builds everything and creates the start commands
(details: [install/TESTER.en.md](install/TESTER.en.md)). **For development** (with push via SSH):

| System | Script |
|---|---|
| Debian 13 (also WSL2) | `bash cyclo/install/install-debian13.sh` |
| Nobara / Fedora | `bash cyclo/install/install-nobara.sh` |

The scripts set up Git over SSH (create a key and add it to GitHub), fetch or update the
repo, install all packages, build LinuxCNC as run-in-place (`uspace`), run the tests and create
commands: `cyclo-mock`, one `cyclo-<name>` per simulation machine (e.g. `cyclo-MikronSIM`),
`cyclo-neue-maschine` (take over your own LinuxCNC machine as a copy, see
[Help → Setup](doc/help/en/09_einrichten.md#adding-your-own-machine)) and `cyclo-update`.
Started from a checkout, they build exactly that checkout. Options: `--no-tests`,
`--https` (without SSH), `--full` (complete history).

## Quick start without a machine

```sh
pip install PyQt5 numpy pyclipper   # Debian/Ubuntu: apt install python3-pyqt5 python3-numpy python3-pyclipper
                                    # Fedora/Nobara: dnf install python3-qt5 python3-numpy python3-pyclipper
cd cyclo
python3 -m cyclo --mock --open examples/BOHREN_200.h
```

`--mock` simulates the axes without LinuxCNC. Release the E-STOP → *Machine* → *Manual /
Home* → *All axes* → *Program run* → *Select program* → **NC start**.

## What it can do (status)

* Control layout with all areas and operating modes, light/dark
* Dialog live to LinuxCNC G-code (switchable), `.ngc` directly editable
* 58 cycles (drilling, threads, pockets, SL, contour pockets, engraving …), dialog-guided form with help graphics
* `PLANE` (SPATIAL, PROJECTED, EULER, VECTOR, POINTS, RELATIV, AXIAL, RESET; MOVE/TURN/STAY) via the
  tilted working plane `G68.2`/`G53.x` of LinuxCNC, example `examples/4ACHS_PLANE.h`
* **CAD model (STEP, optional via SolidCraft)**: click holes, pockets, faces and contours →
  cycle with `PATTERN DEF` or `LBL` contour, position relative to the datum adjustable
* Simulation: lines, **material removal** (workpiece), **machine**, target/actual comparison with STL
* Checks: limit switches, rapid in material, shank/holder, head/table collision
* Sim machines: 4-axis XYZ+B swivel head (own kinematics), 5-axis XYZAC
* Tool management with arbitrary numbers, pocket table, sister tools and **cutting data
  directly on the tool** (presets per material); import of manufacturer data (DIN 4000) and
  Fusion tool libraries; measured values from the tool presetter (Zoller XML) taken over automatically
* Cutting data: materials (P/M/K/N/S/H), cutting data table; S and F at `TOOL CALL` from `WMAT`
* Probing (edge, corner, hole/boss, slot/web, rectangle, rotation, sphere, calibrate probe)
* **AMC – Automated Machine Calibration**: calibration setup with a reference sphere, probe length via
  a face-milled surface, kinematics of the swivel head (pivot length, B zero point) measured automatically

## With LinuxCNC (4-axis machine XYZ+B)

```sh
linuxcnc ../configs/sim/cyclo/cyclo_4achs_xyzb/cyclo_4achs.ini
```

## With LinuxCNC (simulation machines F3 … F6, FD5, D4)

```sh
cd src && ./autogen.sh && ./configure --with-realtime=uspace && make -j4
. ../scripts/rip-environment
linuxcnc ../configs/sim/cyclo/cyclo_F5-TT-AC/cyclo_F5-TT-AC.ini
```

The build copies `cyclo/bin/lcnc_cyclo.py` → `bin/lcnc-cyclo` (display) and `dialog2ngc` (filter).

## Dialog translator on its own

```sh
python3 cyclo/bin/dialog2ngc.py cyclo/examples/BOHREN_200.h -o /tmp/bohren.ngc
```

## Directories

| Path | Content |
|---|---|
| `cyclo/gui` | User interface (areas, workspaces, theme) |
| `cyclo/dialog` | Parser, translator, cycle catalogue (`catalog.py`), formulas |
| `cyclo/sim` | Path tracer (preview), later removal/collision |
| `cyclo/backend` | LinuxCNC connection or simulation |
| `ngc` | Cycles as LinuxCNC subroutines (`cyclo_cyclNNN.ngc`) |
| `examples` | Example programs |
| `cyclo/sim` | Tracer, material removal (`dexel.py`), machine check (`machinecheck.py`) |
| `cyclo/machines` | Machine descriptions (kinematic chain, components) |
| `tests` | `python3 -m pytest tests` (with `CYCLO_RS274=../bin/rs274` additionally against the original interpreter) |
