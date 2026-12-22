# Simulationsmaschine F6-KKT-CA-C – Gabelkopf C/A, Rundtisch C

**Deutsch** · [English](README.en.md)

6-Achs-Fräse: Gabelkopf wie F5-KK-CA-G – die Kopf-C-Achse (um Z) heißt in LinuxCNC B, A schwenkt die Spindel in der Gabel (um X, ±110°) – dazu ein Rundtisch C in der Tischmitte. Sechs Achsen für fünf Freiheitsgrade: beim Anstellen (PLANE, TCPM) bleibt der Rundtisch C stehen und der Kopf stellt das Werkzeug an; nur wenn der Kopf die Lage allein nicht erreicht, dreht der Rundtisch so wenig wie möglich mit. Kopf und Tisch heißen im Katalog beide C – LinuxCNC kennt jeden Buchstaben nur einmal, daher heißen die Kopfachsen hier B (außen) und A (innen), der Rundtisch bleibt C.

Kinematik: `cyclokins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/sim6.py` (Schlüssel `f6_kkt_ca_c`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F6-KKT-CA-C_FASENBLOCK.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40 auf dem Rundtisch: Kreistasche Ø 30, vier Fasen 6 × 45° mit TCPM (zwei nur mit dem Kopf, zwei mit gedrehtem Rundtisch C ±90°) und eine um 30° geneigte Bohrung Ø 6.

| Datei | Zweck |
|---|---|
| `cyclo_F6-KKT-CA-C.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F6-KKT-CA-C`) |
| `cyclo_F6-KKT-CA-C.var.vorlage` | Nullpunkt G54 X0 Y0 Z-360 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_F6-KKT-CA-C.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
