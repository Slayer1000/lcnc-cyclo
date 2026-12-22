# Simulationsmaschine FD5-KT-BC-L – Fräskopf B, liegende Drehspindel C

**Deutsch** · [English](README.en.md)

Dreh-Fräs-Zentrum: liegende Drehspindel C (∥ Z), darüber ein Fräskopf, der mit B um Y schwenkt (B 0° = Werkzeug radial nach −X, B −90° = Werkzeug axial auf die Planseite). Gedreht wird mit Drehmeißeln im geklemmten Fräskopf. Werkzeuglängen sind 0: der Bezugspunkt liegt 60 mm vor der Spindelnase (die Werkzeugkorrektur G43 von LinuxCNC wirkt nur in Z).

Kinematik: `cyclokins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `fd5_kt_bc_l`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/FD5-KT-BC-L_WELLE.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Welle aus Ø 50 × 91: drehen wie bei D4-R-XYZC, zwei Schlüsselflächen, eine um 30° geneigte Bohrung Ø 6 mit TCPM.

| Datei | Zweck |
|---|---|
| `cyclo_FD5-KT-BC-L.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-FD5-KT-BC-L`) |
| `cyclo_FD5-KT-BC-L.var.vorlage` | Nullpunkt G54 X0 Y0 Z0 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_FD5-KT-BC-L.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
