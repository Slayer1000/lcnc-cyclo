# Simulationsmaschine F5-TT-B45C – Nutationstisch B45/C

**Deutsch** · [English](README.en.md)

Nutationstisch: die B-Achse liegt 45° geneigt (zwischen −Y und Z) und trägt den Rundtisch C. B 180° stellt die Planfläche senkrecht. B- und C-Achse schneiden sich in der Rundtisch-Mitte oben.

Kinematik: `cyclokins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `f5_tt_b45c`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F5-TT-B45C_FASENBLOCK.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40: Kreistasche, vier Fasen 6 × 45° (der Tisch nutiert) und eine um 30° geneigte Bohrung.

| Datei | Zweck |
|---|---|
| `cyclo_F5-TT-B45C.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F5-TT-B45C`) |
| `cyclo_F5-TT-B45C.var.vorlage` | Nullpunkt G54 X0 Y0 Z-220 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_F5-TT-B45C.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
