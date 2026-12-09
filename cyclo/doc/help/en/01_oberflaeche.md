# User interface layout

[← Contents](README.md)

![Programming](bilder/programmieren.png)

The user interface is divided into fixed areas:

| Area | Position | Content |
|---|---|---|
| **Control bar** | left | Back, the operating modes (Start, Files, Tables, Programming, Manual, Program run), below them Status, Calculator, on-screen keyboard, Settings and the clock |
| **Information bar** | top | active operating mode and application, status fields (machine, program, T, S, F, overrides, TCPM), control (LinuxCNC or simulation), messages (bell), help **?** |
| **Application bar** | below the information bar | tabs of the applications of the operating mode (e.g. *Manual operation · MDI · Reference axes*) or of the open programs; on the right the **Workspaces** menu |
| **Workspaces** | centre | positions, program, form, simulation, status, tables … – arranged in columns |
| **Function bar** | bottom | buttons of the active application (like the soft keys) |
| **Manufacturer bar** | right | E-STOP, machine ON, spindle, coolant, override controls F% / FMAX / S%, **NC start**, **NC stop** |

## Operating modes

| Operating mode | Applications | Used for |
|---|---|---|
| Start | Start menu | tiles to the operating modes, machine info |
| Files | File manager | create programs, open them (→ Programming) or select them (→ Program run), change folders; on the left favorites (★), recent files and trash |
| Tables | Tool management, pocket table, cutting data, datums | [Tables](06_tabellen.md) |
| Programming | one tab per open program | [Programming](02_programmieren.md), [Simulation](03_simulation.md) |
| Manual | Manual operation, MDI, Reference axes | [Manual operation](04_manuell.md) |
| Program run | Program run | [Program run](05_programmlauf.md) |

## Adjusting workspaces

* Every workspace has **□** (maximize / restore) and **×** (hide) at its top right.
* **Workspaces ▾** in the application bar shows and hides workspaces.
* The column widths can be dragged at the dividing lines.

## Messages

Errors (e.g. translation errors, limit switches, LinuxCNC error messages) appear briefly in the
status line at the bottom and stay in the list behind the **bell** in the information bar.

## Settings

**Settings** in the control bar opens the settings with several tabs:

- **Appearance**: light / dark mode, font size and language. Takes effect immediately, the language
  after the user interface has been restarted. Related start options in [Setup](09_einrichten.md).
- **Operation**: personal settings that every user chooses for themselves. They are stored in
  `~/.config/lcnc-cyclo/einstellungen.json`, not in the machine configuration.
  - *Apply tool length automatically in manual mode (G43)*: if a tool is loaded but its length
    compensation is not active (e.g. after switching on), Cyclo switches on G43 in manual mode.
    The position display then always shows the tool tip, as on a TNC. Switched off (default), the
    LinuxCNC behaviour applies: until the first TOOL CALL or G43 the display refers to the spindle
    nose. When a datum is set in Z, the tool length is always taken into account.
- **Display**:
  - *Show system load in the bottom right corner*: three lines below NC stop, updated every
    second. **RT** is the average load of the isolated real-time cores (`isolcpus`), **GUI** that
    of the other cores on which the user interface runs, **RAM** the memory in use. Yellow from
    60 %, red from 85 %. The tooltip shows the core numbers and the load per core. Without isolated
    cores RT shows a dash.
- **Simulation**:
  - *Tool in the simulation*: **Arrow** (quick marker), **Milling tool** (cutting part yellow, shank
    grey, in its real shape – ball, drill point, corner radius, also tilted) or **Holder with milling
    tool** (additionally the assigned holder from Tables → Holders, green).
  - Clicking a finding in the message list (collision, rapid in material, holder …) jumps there in
    the program test: material removal runs up to that point and the tool stands where it happens.
  - *Compute material removal*: *In the user interface* (default) as before, or *In the cyclo-simd
    simulation service*. The service is a separate program
    ([cyclo-simd](https://github.com/Slayer1000/cyclo-simd)) that computes material removal in
    another process – on this computer at lowest priority or on an additional computer in the local
    network. The
    user interface stays responsive; progress is shown at the bottom of the simulation. If the
    service cannot be reached or reports an error, the user interface computes it itself as before
    and shows a notice once. Travel limits and machine collisions are still checked by the user
    interface. The service also supplies the intermediate states: the program test (play, single
    block, slider) and the workpiece view while machining show material removal without computing it
    on this computer.
  - *Quality in the service*: how finely the service computes – *Automatic* (default: recommendation
    from the performance test the service runs on its computer), *Normal* (as in the user
    interface), *Fine*, *Very fine* or *Highest*. Finer levels show small steps and residual material
    more accurately but need more computing time in the service. For drawing, the user interface
    reduces very fine grids so it stays responsive; the status line shows the computed grid.
  - *Simulation service address*: service on this computer – path to its socket, empty = default
    (`$XDG_RUNTIME_DIR/cyclo-simd.sock`). Service on an additional computer or server in the local
    network – `ws://host:port`, e.g. `ws://192.168.21.50:8765`.
  - *Simulation service access key*: only for a service on the network; the same key as configured
    for the service. Setting up the additional computer: [simulation service](09_einrichten.md#simulation-service-optional-additional-computer).
  - **Test connection**: connects with the values entered (even if not saved yet) and shows the
    service name, engine, graphics card and the recommended quality from the benchmark – or why it
    fails (not reachable, wrong key …).
- **Checks**: what simulation and checking do when computing. At the top the quick choice *Scope*:
  *Everything*, *Without machine model*, *Basic checks*, *No checks* – or single tick boxes (then it
  shows *Custom selection*).

  | Check | Source | Needs |
  |---|---|---|
  | *Machine as 3D model* | “Machine” view in the simulation | machine model (`[CYCLO] MACHINE_MODEL`) |
  | *Machine collision* | toolpath against head, table, fixture, stock; with a holder also holder against table | 3D model on |
  | *Travel range* | toolpath against the software limits | – |
  | *Rapid in material* | material removal simulation | – |
  | *Tool below stock bottom* | material removal simulation | – |
  | *Shank and holder against workpiece* | material removal simulation: LCUTS and holder contour | holder in the tool (field *Holder*) for the contour |
  | *Holder in the machine view* | display only | 3D model on |

  Switched-off checks cost no computing time and do not appear in the findings; open programs are
  checked again after applying. The simulation service also computes only the enabled checks. Shank and
  holder are also checked with a tilted B axis.
- **CAD**:
  - *SolidCraft (path to solidcraft-cli)* – optional; only with this entry does Programming offer
    the [CAD model](02_programmieren.md#cad-model-step) workspace. Empty = off.
  - *Orbit around*: pivot point when rotating the CAD view with the mouse – *Under the cursor*
    (default; next to the model the model centre) or always the *Model centre*.
  - *Rotation style*: *Free* (default; the model follows the mouse in every direction, even upside
    down) or *Turntable* (dragging horizontally rotates about the vertical axis, Z stays up).
- **Machine**: machine parameters, diagnostics (HAL plan, HAL tools) and test of the machine
  keyboard.

## Switching off

**Off** (at the bottom of the control bar) restarts the user interface or LinuxCNC or shuts down
the computer – see [Setup](09_einrichten.md#switching-off-and-restarting).

## Manufacturer bar

| Key | Effect |
|---|---|
| E-STOP | releases or sets the emergency stop (LinuxCNC `estop`) |
| Machine | machine on / off |
| Spindle ↻ / Spindle 0 | spindle clockwise at manual speed (1000 rpm) / off; other speeds via *S…* in manual operation |
| Coolant | coolant on / off |
| F% · FMAX · S% | feed rate, rapid traverse and spindle speed override |
| NC start | in program run: start or continue the program; in MDI: execute the block |
| NC stop | first a hold (pause), pressing it a second time aborts |


## Favorites, recent files, trash

In **Files** there are three lists to the left of the folder tree:

- **★ Favorites** – select a file and press **Favorite ☆/★**; pressing it again removes it.
- **🕘 Recent files** – the programs opened or selected in program run most recently (25).
- **🗑 Trash** – **Delete** moves files here. **Restore** puts them back in their old place (if the
  name is already taken there, with the suffix “(wiederhergestellt)”). They are only gone for good
  after **Empty trash**.

Double-clicking in favorites and recent files opens the program. Everything is kept in the working
folder of the user interface (`[CYCLO] WORK_DIR`, default `~/.lcnc-cyclo`: `dateien.json`,
`papierkorb/`).

## Exchange drive (server)

**⇄ Exchange drive** on the left in **Files** shows a folder on the server (via SSH,
without a mounted network drive). Setup: [Setup → Exchange drive](09_einrichten.md#exchange-drive-server-via-ssh).

- Double-click a folder to enter it, **⬆** to go back up.
- **Fetch from server** copies the selected files into the local folder (default `Tauschlaufwerk`
  in the program folder, subfolders as on the server). Double-clicking a file fetches it and opens it
  in Programming right away.
- **Write to server** writes the file selected in the folder tree (otherwise a file dialog) into the
  server folder currently shown – after a confirmation; existing files are only replaced after *Yes*.
- Column **Local**: ✓ same, ↓ server is newer, ↑ local copy is newer (then *Fetch* asks first).

Machining always runs from the local copy. Transfers only happen while the machine is idle; if a
program or MDI block starts, the transfer is aborted. The soft keys only appear once a server is set.
