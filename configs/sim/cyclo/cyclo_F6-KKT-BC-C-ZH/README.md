# Simulationsmaschine F6-KKT-BC-C-ZH – Kopf B/C90, Z waagerecht, Planscheibe C

**Deutsch** · [English](README.en.md)

Horizontal-BAZ (Maschinen-Z waagerecht, Y senkrecht) mit Kopf B (um −Y) und Winkelkopf C90 (LinuxCNC A, Achse ∥ Z), die Spindel liegt bei B 0°/A 0° waagerecht quer (Werkzeug nach −X). Werkstück auf einer Planscheibe C. Werkzeuglängen sind 0: der Bezugspunkt liegt 60 mm vor der Spindelnase (die Werkzeugkorrektur G43 von LinuxCNC wirkt ohne TCP nur in Z, die Spindel liegt aber waagerecht). Die Beispielprogramme schalten TCPM deshalb vor der ersten Bearbeitung ein. Sechs Achsen für fünf Freiheitsgrade: beim Anstellen (PLANE, TCPM) bleibt der Rundtisch C stehen und der Kopf stellt das Werkzeug an; nur wenn der Kopf die Lage allein nicht erreicht, dreht der Rundtisch so wenig wie möglich mit. Kopf und Tisch heißen im Katalog beide C – LinuxCNC kennt jeden Buchstaben nur einmal, daher heißen die Kopfachsen hier B (außen) und A (innen), der Rundtisch bleibt C.

Kinematik: `cyclokins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/sim6.py` (Schlüssel `f6_kkt_bc_c_zh`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F6-KKT-BC-C-ZH_FASENBLOCK.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40 auf der Planscheibe: Kreistasche Ø 30, vier Fasen 6 × 45° mit TCPM (zwei nur mit dem Kopf, zwei mit gedrehtem Rundtisch C ±90°) und eine um 30° geneigte Bohrung Ø 6.

| Datei | Zweck |
|---|---|
| `cyclo_F6-KKT-BC-C-ZH.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F6-KKT-BC-C-ZH`) |
| `cyclo_F6-KKT-BC-C-ZH.var.vorlage` | Nullpunkt G54 X0 Y-300 Z-560 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_F6-KKT-BC-C-ZH.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
