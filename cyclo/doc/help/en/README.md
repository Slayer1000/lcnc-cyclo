# LCNC-Cyclo – Help

Shop-floor oriented operation for LinuxCNC: dialog programming with cycles, simulation with
material removal and machine model, datums, MDI. Underneath, unmodified LinuxCNC runs with real
G-code.

> This help as a PDF to download: [LCNC-Cyclo_Help_ENG.pdf](../../LCNC-Cyclo_Help_ENG.pdf)

> The texts and pictures of this help are our own. Notes on origin and trademarks: [About LCNC-Cyclo](11_hinweise.md)

![Start menu](bilder/start.png)

## Contents

1. [User interface layout](01_oberflaeche.md) – bars, operating modes, workspaces, settings
2. [Programming](02_programmieren.md) – dialog editor, function keys, dialog, insert NC function, cycle form, G-code view
3. [Simulation](03_simulation.md) – lines, material removal, machine, checks, target/actual comparison
4. [Manual operation](04_manuell.md) – jogging, referencing, setting datums, probing, MDI in dialog and G-code, AMC (Automated Machine Calibration: kinematics on the calibration sphere)
5. [Program run](05_programmlauf.md) – select program, NC start, single block, stop
6. [Tables](06_tabellen.md) – tool management (with cutting values per tool, import DIN 4000/Fusion, tool presetting), pocket table, cutting data, MDC / projects (runs, energy cost, project booking), datum table
7. [Cycles](07_zyklen.md) – all implemented cycles with picture and parameters
8. [Dialog commands and G-code](08_dialog.md) – what is translated into LinuxCNC and how
9. [Setup](09_einrichten.md) – start, step before start, switching off, data backup, custom pages under Status, INI entries, machine data collection (energy meter), simulation service on an additional computer
10. [Machine keyboard TE 420](10_tastatur.md) – matrix keyboard via Arduino Giga: USB keyboard + control function keys, potentiometers, keyboard test
11. [About LCNC-Cyclo](11_hinweise.md) – origin, what is translated, trademarks

## Quick start

Without a machine (user interface only, simulated axes):

```sh
cd cyclo
python3 -m cyclo --mock --open examples/BOHREN_200.h
```

1. In the manufacturer bar on the right, release **E-STOP** and switch on **Machine**.
2. **Manual → Reference axes → All axes**.
3. **Program run → Select program…** and **NC start**.

With LinuxCNC the user interface is started via the INI (`[DISPLAY] DISPLAY = lcnc-cyclo`), e.g. the
simulation of the Mikron VCE 1000:

```sh
linuxcnc configs/sim/cyclo/cyclo_MikronSIM/cyclo_MikronSIM.ini
```

In the user interface the **?** key at the top right (or **F1**) opens this help. The help is shown
in the language of the user interface (Settings → Appearance → Language). [Deutsche Hilfe](../../hilfe/README.md)

---
Part of this help is generated: `python3 tools/make_help.py --lang en` (screenshots and cycle
reference). Program names, dialog keywords and cycle names (`CYCL DEF 200 BOHREN`) are the same in
every language and are therefore not translated.
