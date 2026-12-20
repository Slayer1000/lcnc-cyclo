# Simulationsmaschine FD5-TT-AB-H – Horizontal, Schwenkbrücke A, Drehtisch B

**Deutsch** · [English](README.en.md)

Wie F5-TT-AB-H, die Drehachse B steht senkrecht. Der Drehmeißel steht waagerecht in der Spindel, der Radius wird in Z programmiert. Drehbetrieb: der Rundtisch B kann als Drehspindel laufen; gedreht wird mit Drehmeißeln (Werkzeugtyp „Drehmeißel außen/innen“) in der stehenden Frässpindel. In der LinuxCNC-Simulation dreht sich B dabei nicht mit – die Abtragssimulation von LCNC-Cyclo rechnet das Werkstück für Drehmeißel als drehend.

Kinematik: `cyclokins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `fd5_tt_ab_h`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/FD5-TT-AB-H_DREHTEIL.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Drehteil Ø 80 × 60 auf dem Spannturm: plandrehen, Ø 76, Absatz Ø 60 mit Fase, Schlüsselflächen vorn und hinten (B 180°) und eine radiale Bohrung.

| Datei | Zweck |
|---|---|
| `cyclo_FD5-TT-AB-H.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-FD5-TT-AB-H`) |
| `cyclo_FD5-TT-AB-H.var.vorlage` | Nullpunkt G54 X0 Y-300 Z-500 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_FD5-TT-AB-H.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
