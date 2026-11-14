# Einrichten

[← Inhalt](README.md)

## Starten

**Mit LinuxCNC:** In der INI der Maschine

```ini
[DISPLAY]
DISPLAY = lcnc-cyclo
```

und `linuxcnc meine_maschine.ini` starten. Fertige Konfigurationen unter `configs/sim/cyclo/`:

| Konfiguration | Maschine |
|---|---|
| `cyclo_slayer1000/cyclo_slayer1000.ini` | Slayer 1000: X 1025, Y 524, Z 580, B-Schwenkkopf ±120°, 5axiskins, Pivot 103,757 mm, manueller Werkzeugwechsel |
| `cyclo_4achs_xyzb/cyclo_4achs.ini` | Modell Fahrständer XYZ + B-Kopf (Kinematik `xyzbh-kins`) |
| `cyclo_5achs/cyclo_5achs.ini` | XYZ + A-Schwenkbrücke + C-Rundtisch |

**Ohne LinuxCNC** (Programmieren, Simulation, Bedienung üben):

```sh
cd cyclo
python3 -m cyclo --mock [--open examples/BOHREN_200.h] [--dark] [--font 12] [--size full]
```

| Option | Wirkung |
|---|---|
| `--mock` | simulierte Achsen statt LinuxCNC |
| `--open datei` | Programm im Programmieren öffnen |
| `--mode run` | Start-Betriebsart (`start`, `files`, `tables`, `program`, `manual`, `run`) |
| `--dark`, `--font n`, `--size BxH\|full` | Darstellung |

Umgebungsvariable `CYCLO_MACHINE=slayer1000` wählt das Maschinenmodell auch ohne INI.

## INI-Einträge

```ini
[CYCLO]
MACHINE_MODEL = slayer1000   # Maschinenmodell für Simulation und Kollisionsprüfung (xyzb, slayer1000)
WORK_DIR = ~/.lcnc-cyclo           # MDI-Programme, erzeugter G-Code, Kommentare der Bezugspunkte
M128 = M428                  # M-Funktion für TCPM ein (Remap/switchkins)
M129 = M429                  # TCPM aus
TCP_PIN = kinstype.is-1      # HAL-Pin, der aktive TCP-Kinematik meldet
NICE = 5                     # Priorität der Oberfläche hinter task/io/halui (0 = gleich, 10 = noch weiter hinten)

[CYCLO_KEYS]                   # PC-Tastenbelegung der Klartext-Funktionen ändern
L = L
CYCL_DEF = Shift+Z
```

Außerdem gelesen: `[DISPLAY] PROGRAM_PREFIX` (Programmordner), `DEFAULT_LINEAR_VELOCITY` (Tippvorschub),
`[RS274NGC] SUBROUTINE_PATH` und `PARAMETER_FILE`, `[EMCIO] TOOL_TABLE`, `[TRAJ] COORDINATES`.

Klartext-Programme lassen sich auch in Axis öffnen: `[FILTER] PROGRAM_EXTENSION = .h Klartext` und
`h = dialog2ngc`.

## Maschinenmodell Slayer 1000

Das 3D-Modell stammt aus dem CAD der Maschine (`4achs.step`, je Baugruppe als STL). An der Maschine
gemessen: Tischmitte bei X 510 / Y 281, Spindelnase 699 mm über dem Tisch bei Z 0. Die Simulation
nimmt ein 100-mm-Spannmittel an; in der Sim-Konfiguration steht passend dazu G54 = X460 Y231 Z−579
(Rohteil 100 × 100 × 20 mittig).

## Hilfe neu erzeugen

```sh
python3 tools/make_help.py          # Bildschirmfotos und Zyklenreferenz
python3 tools/make_help.py --zyklen # nur Zyklenreferenz
```

Die Zyklentexte stehen in `tools/zyklen_texte.py`, die Hilfsbilder kommen aus `cyclo/gui/helpimages.py`.
