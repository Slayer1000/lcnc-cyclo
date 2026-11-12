# linuxcncTNC – TNC7-Bedienung für LinuxCNC

Werkstattorientierte Oberfläche im Aufbau der TNC7 mit Klartext-Programmierung und
Heidenhain-Zyklen. Im Hintergrund läuft unverändert LinuxCNC mit echtem G-Code.
Konzept und Fahrplan: [ARCHITEKTUR.md](ARCHITEKTUR.md).

## Schnellstart ohne Maschine

```sh
pip install PyQt5            # (Debian/Ubuntu: apt install python3-pyqt5)
cd tnc
python3 -m tnc7 --mock --open examples/BOHREN_200.h
```

`--mock` simuliert die Achsen ohne LinuxCNC. NOT-AUS lösen → *Maschine* → *Manuell /
Referenz anfahren* → *Alle Achsen* → *Programmlauf* → *Programm wählen* → **NC-Start**.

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
| `tests` | `python3 -m pytest tests` |
