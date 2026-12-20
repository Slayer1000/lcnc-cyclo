# Simulationsmaschine F5-TT-BC – Schwenkwiege B/C

**Deutsch** · [English](README.en.md)

Wie F3, dazu eine einseitig gelagerte Schwenkwiege B (um Y, −30…+110°) mit Rundtisch C. B- und C-Achse schneiden sich in der Rundtisch-Mitte oben.

Kinematik: `xyzbc-trt-kins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `f5_tt_bc`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F5-TT-BC_FASENBLOCK.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40 wie bei F5-TT-AC, hier mit B/C-Stellungen.

| Datei | Zweck |
|---|---|
| `cyclo_F5-TT-BC.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F5-TT-BC`) |
| `cyclo_F5-TT-BC.var.vorlage` | Nullpunkt G54 X0 Y0 Z-220 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_F5-TT-BC.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
