# About LCNC-Cyclo – origin and trademarks

[← Contents](README.md)

## What LCNC-Cyclo is

LCNC-Cyclo is an independent, shop-floor oriented user interface for
[LinuxCNC](https://linuxcnc.org). The machine is controlled exclusively by **unmodified LinuxCNC**:
trajectory planning, kinematics, tool compensation, real time and inputs/outputs run in the
original. LCNC-Cyclo is a fork of LinuxCNC and, like it, is licensed under the GNU General Public
License.

## What is changed in LinuxCNC

Almost nothing is changed in the LinuxCNC source code. The basis is the LinuxCNC development branch
`master` of 12 Nov 2026 (commit `6a9c2b6349`, “Fixed broken links in README.md (#4834)”). Compared
with this state there are only:

| File | Kind | Purpose |
|---|---|---|
| `src/emc/kinematics/xyzbh-kins.c` | **new** | kinematics module for XYZ with B swivel head (axis of rotation parallel to Y), switchable between direct axes / TCP via switchkins, parameters `pivot-length`, `tool-length`, `b-direction` |
| `src/Makefile` | 2 additions | builds `xyzbh-kins` as well; adds `src/emc/usr_intf/cyclo` to the user interfaces |
| `src/emc/usr_intf/cyclo/Submakefile` | **new** | installs the start scripts `lcnc-cyclo`, `dialog2ngc`, `lcnc-cyclo-start` into `bin/` |
| `README.md`, `.gitignore` | addition | note about the fork; location of linuxcnc-ethercat excluded |

Everything else is new and lives in folders of its own that LinuxCNC does not use: `cyclo/` (user
interface, translator, simulation, help), `configs/sim/cyclo/` (simulation configurations) and
`maschinen/` (configuration of our own machine). Interpreter, trajectory planner, motion, HAL,
drivers and all other kinematics are unchanged; functions such as the tilted working plane
(`G68.2`, `G53.1`) or the M428/M429 remaps come from official LinuxCNC. The user interface talks to
LinuxCNC only through the public interfaces (Python module `linuxcnc`, `hal`, `halcmd`, INI files).

## How dialog programs are processed

**No control code of any manufacturer is executed.** LCNC-Cyclo reads programs in dialog syntax
(file extension `.h`) and translates them before the run with a translator of its own into
**LinuxCNC G-code** (RS274NGC). Only this G-code runs on the machine. Every translation can be
followed line by line in the G-code view; cycles are output either as LinuxCNC subroutines of their
own or as paths calculated during translation.

## What is not included

* no software, firmware, program parts or data from HEIDENHAIN
* no texts, pictures, symbols or logos from HEIDENHAIN manuals or user interfaces

User interface, symbols, colours, help, cycle descriptions, help graphics as well as short names,
prompts, default values and input ranges of the cycle parameters are our own work. The program
format is followed only where it has to be identical to read existing programs: the command words
(e.g. `L`, `CC`, `TOOL CALL`, `CYCL DEF`), the cycle numbers as well as the numbers of the Q
parameters and their order.

The matrix keyboard is connected via an Arduino with firmware of its own as a normal USB keyboard
and serial interface; no manufacturer software is involved here either.

## Relation to HEIDENHAIN

The operation grew out of practical experience with HEIDENHAIN TNC controls: anyone who knows such
controls should quickly find their way around a LinuxCNC machine. LCNC-Cyclo can read dialog
programs as used by HEIDENHAIN TNC controls – to the extent described in this help
([Dialog commands and G-code](08_dialog.md), [Cycles](07_zyklen.md)).

## Trademarks

HEIDENHAIN and TNC are trademarks of DR. JOHANNES HEIDENHAIN GmbH. LCNC-Cyclo is an independent
project; it is not affiliated with DR. JOHANNES HEIDENHAIN GmbH and is neither endorsed nor reviewed
by it. The names are mentioned only to describe the origin of the operating concept and the
compatibility.

## Reporting a problem

The bug at the top right next to the help opens a problem report. A screenshot is taken before it
opens. In the dialog you enter your name and a short description: what you did, what happened and
what you would have expected. The NC program is only included if you tick the box.

Also included are the last operating steps (clicked buttons and tabs, special keys, operating mode,
MDI commands, start/stop, messages; typed text is not included), the machine state, the version, the
INI and the LinuxCNC logs.

**Send** sends the report directly to the project. If that does not work (no connection), it stays
in `~/lcnc-cyclo-berichte` and is sent along with the next successful send. **Save only** stores it
there without sending.

If an error occurs in the user interface, the message window directly offers
**Report a problem…**. If LCNC-Cyclo was not shut down cleanly last time (crash), it asks for a
report at the next start. The operating log up to the crash has then already been saved.

## Caching calculated programs

When opening a program, LCNC-Cyclo translates it, calculates the path for the simulation and checks
it against limit switches and machine components. The result is stored in
`~/.cache/lcnc-cyclo/berechnet`. The next time the program is opened it is loaded from there if a
checksum over all influences matches: program text, data of the tools used, settings, datum,
machine model, called programs and the version of Cyclo and the cycles. If any of this changes, it is
recalculated.

The folder is limited to 300 MB, the oldest entries are deleted first. It can be deleted at any time;
the program is then simply recalculated the next time it is opened.

For measurements there is a large test program: `python3 tools/make_perf_program.py` generates
`examples/PERF_GEHAEUSE.h` (all examples, a hole pattern with 300 holes, 3D finishing with 18,000
blocks).
