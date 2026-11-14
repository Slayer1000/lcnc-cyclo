# 5-Achs-Simulationsmaschine für LCNC-Cyclo

Tisch-Tisch-Maschine XYZ + A (Schwenkbrücke um X, -100°…+50°) + C (Rundtisch, endlos).
Läuft komplett ohne Hardware (`basic_sim.tcl`), mit 3D-Maschinenmodell (vismach) und
umschaltbarer Kinematik, damit `M128`/`FUNCTION TCPM` wie an der TNC getestet werden kann.

| Datei | Zweck |
|---|---|
| `cyclo_5achs.ini` | Start mit der TNC7-Oberfläche |
| `cyclo_5achs_axis.ini` | gleiche Maschine mit Axis (Vergleich/Fehlersuche) |
| `tool.tbl` | Werkzeugtabelle (Name = Kommentar, wird für `TOOL CALL "NAME"` genutzt) |

Start im Run-in-Place-Build:

```sh
cd LCNC-Cyclo/src && ./autogen.sh && ./configure --with-realtime=uspace && make
. ../scripts/rip-environment
linuxcnc ../configs/sim/cyclo/cyclo_5achs/cyclo_5achs.ini
```

Abbildung der TNC-Funktionen (Abschnitt `[CYCLO]` der INI):
`M128 → M428` (TCP-Kinematik ein), `M129 → M429` (identische Kinematik).
