# Simulationsmaschine FD5-TT-AC – Schwenkbrücke A, Drehtisch C

**Deutsch** · [English](README.en.md)

Wie F5-TT-AC (Schwenkbrücke A mit Rundtisch C, Drehpunkt in der Rundtisch-Mitte oben). Drehbetrieb: der Rundtisch C kann als Drehspindel laufen; gedreht wird mit Drehmeißeln (Werkzeugtyp „Drehmeißel außen/innen“) in der stehenden Frässpindel. In der LinuxCNC-Simulation dreht sich C dabei nicht mit – die Abtragssimulation von LCNC-Cyclo rechnet das Werkstück für Drehmeißel als drehend.

Kinematik: `xyzac-trt-kins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `fd5_tt_ac`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/FD5-TT-AC_DREHTEIL.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Drehteil aus Ø 80 × 40 auf dem Drehtisch: plandrehen, Außendurchmesser Ø 76, Absatz Ø 60 mit Fase, Mittenbohrung Ø 12 und Ausdrehen Ø 19 (Drehtisch läuft), dann zwei Schlüsselflächen und vier Bohrungen (Drehtisch steht).

| Datei | Zweck |
|---|---|
| `cyclo_FD5-TT-AC.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-FD5-TT-AC`) |
| `cyclo_FD5-TT-AC.var.vorlage` | Nullpunkt G54 X0 Y0 Z-220 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_FD5-TT-AC.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
