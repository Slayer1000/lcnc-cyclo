# linuxcncTNC – TNC7-Bedienung für LinuxCNC

Werkstattorientierte Oberfläche im Aufbau der TNC7 mit Klartext-Programmierung und
Heidenhain-Zyklen. Im Hintergrund läuft unverändert LinuxCNC mit echtem G-Code.
Konzept und Fahrplan: [ARCHITEKTUR.md](ARCHITEKTUR.md).
**Bedienungshilfe mit Bildern und Zyklenbeschreibung: [doc/hilfe](doc/hilfe/README.md)** (in der Oberfläche: **?** oder F1).

## Installation (Abhängigkeiten, Build, Startbefehle)

| System | Skript |
|---|---|
| Debian 13 (auch WSL2) | `bash tnc/install/install-debian13.sh` |
| Nobara / Fedora | `bash tnc/install/install-nobara.sh` |

Die Skripte richten Git über SSH ein (Schlüssel erzeugen und bei GitHub eintragen),
holen bzw. aktualisieren das Repo, installieren alle Pakete, bauen LinuxCNC als
Run-in-Place (`uspace`), führen die Tests aus und legen Befehle an: `tnc-mock`,
je Simulationsmaschine `tnc-<name>` (z. B. `tnc-slayer1000`) und `tnc-update`.
Aus einem Checkout gestartet bauen sie genau diesen Checkout. Optionen: `--no-tests`,
`--https` (ohne SSH), `--full` (komplette Historie).

## Schnellstart ohne Maschine

```sh
pip install PyQt5 numpy pyclipper   # Debian/Ubuntu: apt install python3-pyqt5 python3-numpy python3-pyclipper
                                    # Fedora/Nobara: dnf install python3-qt5 python3-numpy python3-pyclipper
cd tnc
python3 -m tnc7 --mock --open examples/BOHREN_200.h
```

`--mock` simuliert die Achsen ohne LinuxCNC. NOT-AUS lösen → *Maschine* → *Manuell /
Referenz anfahren* → *Alle Achsen* → *Programmlauf* → *Programm wählen* → **NC-Start**.

## Was es kann (Stand)

* TNC7-Aufbau mit allen Bereichen, Betriebsarten, Hell/Dunkel
* Klartext live nach LinuxCNC-G-Code (umschaltbar), `.ngc` direkt bearbeitbar
* 58 Zyklen (Bohren, Gewinde, Taschen, SL, OCM, Gravieren …), dialoggeführtes Formular mit Hilfsbildern
* `PLANE` (SPATIAL, PROJECTED, EULER, VECTOR, POINTS, RELATIV, AXIAL, RESET; MOVE/TURN/STAY) über die
  geschwenkte Bearbeitungsebene `G68.2`/`G53.x` von LinuxCNC, Beispiel `examples/4ACHS_PLANE.h`
* Simulation: Linien, **Abtrag** (Werkstück), **Maschine**, Soll-Ist mit STL
* Prüfungen: Endschalter, Eilgang im Material, Schaft/Halter, Kopf/Tisch-Kollision
* Sim-Maschinen: 4-Achs XYZ+B-Schwenkkopf (eigene Kinematik), 5-Achs XYZAC

## Mit LinuxCNC (4-Achs-Maschine XYZ+B)

```sh
linuxcnc ../configs/sim/tnc/tnc7_4achs_xyzb/tnc7_4achs.ini
```

## Mit LinuxCNC (5-Achs-Simulationsmaschine)

```sh
cd src && ./autogen.sh && ./configure --with-realtime=uspace && make -j4
. ../scripts/rip-environment
linuxcnc ../configs/sim/tnc/tnc7_5achs/tnc7_5achs.ini
```

Der Build kopiert `tnc/bin/tnc7.py` → `bin/tnc7` (Display) und `klartext2ngc` (Filter).

## Klartext-Übersetzer allein

```sh
python3 tnc/bin/klartext2ngc.py tnc/examples/BOHREN_200.h -o /tmp/bohren.ngc
```

## Verzeichnisse

| Pfad | Inhalt |
|---|---|
| `tnc7/gui` | Oberfläche (Bereiche, Arbeitsbereiche, Theme) |
| `tnc7/klartext` | Parser, Übersetzer, Zyklus-Registry, Formeln |
| `tnc7/sim` | Bahn-Tracer (Vorschau), später Abtrag/Kollision |
| `tnc7/backend` | LinuxCNC-Anbindung bzw. Simulation |
| `ngc` | Zyklen als LinuxCNC-Unterprogramme (`tnc_cyclNNN.ngc`) |
| `examples` | Beispielprogramme |
| `tnc7/sim` | Tracer, Abtrag (`dexel.py`), Maschinenprüfung (`machinecheck.py`) |
| `tnc7/machines` | Maschinenbeschreibungen (Kinematikkette, Bauteile) |
| `tools/extract_cycles.py` | erzeugt den Zyklus-Katalog aus dem Handbuch-Text |
| `tests` | `python3 -m pytest tests` (mit `TNC_RS274=../bin/rs274` zusätzlich gegen den Original-Interpreter) |
