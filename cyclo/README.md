# LCNC-Cyclo – Dialogbedienung für LinuxCNC

**Deutsch** · [English](README.en.md)

Werkstattorientierte Oberfläche mit Dialogprogrammierung und
Bearbeitungszyklen. Im Hintergrund läuft unverändert LinuxCNC mit echtem G-Code.
Konzept und Fahrplan: [ARCHITEKTUR.md](ARCHITEKTUR.md).
**Bedienungshilfe mit Bildern und Zyklenbeschreibung: [doc/hilfe](doc/hilfe/README.md)** (auch als [PDF](doc/LCNC-Cyclo_Hilfe_DE.pdf)) (in der Oberfläche: **?** oder F1).

> Auf der Maschine läuft ausschließlich LinuxCNC-G-Code: Dialogprogramme werden vorher mit einem
> eigenen Übersetzer umgesetzt. Es ist keine Software und es sind keine Daten von HEIDENHAIN
> enthalten. HEIDENHAIN und TNC sind Marken der DR. JOHANNES HEIDENHAIN GmbH; LCNC-Cyclo ist ein
> unabhängiges Projekt ohne Verbindung zu ihr. Details: [Über LCNC-Cyclo](doc/hilfe/11_hinweise.md).


Offene Punkte und Pläne: [TODO.md](TODO.md).
Zyklen gegen CAM-Ausgabe abgleichen (Ablauf und Stand): [doc/zyklenabgleich.md](doc/zyklenabgleich.md).

## Installation (Abhängigkeiten, Build, Startbefehle)

**Nur ausprobieren** (Debian 13, auch WSL2; kein GitHub-Konto nötig), eine Zeile im Terminal:

```sh
curl -fsSL https://raw.githubusercontent.com/Slayer1000/lcnc-cyclo/master/cyclo/install/lcnc-cyclo-tester.sh | bash
```

Das holt den aktuellen Stand nach `~/lcnc-cyclo`, baut alles und legt die Startbefehle an
(Details: [install/TESTER.md](install/TESTER.md)). **Zum Mitentwickeln** (mit Push über SSH):

| System | Skript |
|---|---|
| Debian 13 (auch WSL2) | `bash cyclo/install/install-debian13.sh` |
| Nobara / Fedora | `bash cyclo/install/install-nobara.sh` |

Die Skripte richten Git über SSH ein (Schlüssel erzeugen und bei GitHub eintragen),
holen bzw. aktualisieren das Repo, installieren alle Pakete, bauen LinuxCNC als
Run-in-Place (`uspace`), führen die Tests aus und legen Befehle an: `cyclo-mock`,
je Simulationsmaschine `cyclo-<name>` (z. B. `cyclo-MikronSIM`), `cyclo-neue-maschine` (eigene LinuxCNC-Maschine als
Kopie übernehmen, siehe [Hilfe → Einrichten](doc/hilfe/09_einrichten.md#eigene-maschine-einbinden)) und `cyclo-update`.
Aus einem Checkout gestartet bauen sie genau diesen Checkout. Optionen: `--no-tests`,
`--https` (ohne SSH), `--full` (komplette Historie).

## Schnellstart ohne Maschine

```sh
pip install PyQt5 numpy pyclipper   # Debian/Ubuntu: apt install python3-pyqt5 python3-numpy python3-pyclipper
                                    # Fedora/Nobara: dnf install python3-qt5 python3-numpy python3-pyclipper
cd cyclo
python3 -m cyclo --mock --open examples/BOHREN_200.h
```

`--mock` simuliert die Achsen ohne LinuxCNC. NOT-AUS lösen → *Maschine* → *Manuell /
Referenz anfahren* → *Alle Achsen* → *Programmlauf* → *Programm wählen* → **NC-Start**.

## Was es kann (Stand)

* Steuerungsaufbau mit allen Bereichen, Betriebsarten, Hell/Dunkel
* Dialog live nach LinuxCNC-G-Code (umschaltbar), `.ngc` direkt bearbeitbar
* 58 Zyklen (Bohren, Gewinde, Taschen, SL, Konturtaschen, Gravieren …), dialoggeführtes Formular mit Hilfsbildern
* `PLANE` (SPATIAL, PROJECTED, EULER, VECTOR, POINTS, RELATIV, AXIAL, RESET; MOVE/TURN/STAY) über die
  geschwenkte Bearbeitungsebene `G68.2`/`G53.x` von LinuxCNC, Beispiel `examples/4ACHS_PLANE.h`
* **CAD-Modell (STEP, optional über SolidCraft)**: Bohrungen, Taschen, Planflächen und Konturen anklicken →
  Zyklus mit `PATTERN DEF` bzw. `LBL`-Kontur, Lage zum Bezugspunkt einstellbar
* Simulation: Linien, **Abtrag** (Werkstück), **Maschine**, Soll-Ist mit STL
* Prüfungen: Endschalter, Eilgang im Material, Schaft/Halter, Kopf/Tisch-Kollision
* Sim-Maschinen: 4-Achs XYZ+B-Schwenkkopf (eigene Kinematik), 5-Achs XYZAC
* Werkzeugverwaltung mit beliebigen Nummern, Platztabelle, Schwesterwerkzeugen und **Schnittwerten
  direkt am Werkzeug** (Presets je Werkstoff); Import von Herstellerdaten (DIN 4000) und
  Fusion-Werkzeugbibliotheken; Messwerte vom Voreinstellgerät (Zoller-XML) automatisch übernehmen
* Schnittdaten: Werkstoffe (P/M/K/N/S/H), Schnittdatentabelle; S und F beim `TOOL CALL` aus `WMAT`
* Antasten (Kante, Ecke, Bohrung/Zapfen, Nut/Steg, Rechteck, Drehung, Kugel, Taster kalibrieren)
* **AMC – Automated Machine Calibration**: Kalibrieraufbau mit Messkugel, Tasterlänge über
  plangefräste Fläche, Kinematik des Schwenkkopfs (Pivot-Länge, B-Nullpunkt) automatisch messen

## Mit LinuxCNC (4-Achs-Maschine XYZ+B)

```sh
linuxcnc ../configs/sim/cyclo/cyclo_4achs_xyzb/cyclo_4achs.ini
```

## Mit LinuxCNC (Simulationsmaschinen F3 … F6, FD5, D4)

```sh
cd src && ./autogen.sh && ./configure --with-realtime=uspace && make -j4
. ../scripts/rip-environment
linuxcnc ../configs/sim/cyclo/cyclo_F5-TT-AC/cyclo_F5-TT-AC.ini
```

Der Build kopiert `cyclo/bin/lcnc_cyclo.py` → `bin/lcnc-cyclo` (Display) und `dialog2ngc` (Filter).

## Dialog-Übersetzer allein

```sh
python3 cyclo/bin/dialog2ngc.py cyclo/examples/BOHREN_200.h -o /tmp/bohren.ngc
```

## Verzeichnisse

| Pfad | Inhalt |
|---|---|
| `cyclo/gui` | Oberfläche (Bereiche, Arbeitsbereiche, Theme) |
| `cyclo/dialog` | Parser, Übersetzer, Zyklenkatalog (`catalog.py`), Formeln |
| `cyclo/sim` | Bahn-Tracer (Vorschau), später Abtrag/Kollision |
| `cyclo/backend` | LinuxCNC-Anbindung bzw. Simulation |
| `ngc` | Zyklen als LinuxCNC-Unterprogramme (`cyclo_cyclNNN.ngc`) |
| `examples` | Beispielprogramme |
| `cyclo/sim` | Tracer, Abtrag (`dexel.py`), Maschinenprüfung (`machinecheck.py`) |
| `cyclo/machines` | Maschinenbeschreibungen (Kinematikkette, Bauteile) |
| `tests` | `python3 -m pytest tests` (mit `CYCLO_RS274=../bin/rs274` zusätzlich gegen den Original-Interpreter) |
