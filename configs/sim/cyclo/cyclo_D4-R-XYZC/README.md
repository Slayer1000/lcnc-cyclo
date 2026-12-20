# Simulationsmaschine D4-R-XYZC – Drehmaschine mit Revolver, Y und C

**Deutsch** · [English](README.en.md)

Drehmaschine: Spindelachse = Z (waagerecht), X = Radius (Werkzeug kommt von oben), Scheibenrevolver mit angetriebenen Werkzeugen, Y-Achse, Spindel als C-Achse positionierbar. Programmiert wird im Radius (G8). Werkzeuglängen sind 0 (Spitze = Bezugspunkt im Revolver).

Kinematik: `trivkins`.
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `d4_r_xyzc`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/D4-R-XYZC_WELLE.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Welle aus Ø 50 × 91 im Vierbackenfutter: plandrehen, Ø 44 und Zapfen Ø 30 mit Fase, zwei Schlüsselflächen mit dem angetriebenen Fräser (C 0° und 180°), radiale Querbohrung Ø 6.

| Datei | Zweck |
|---|---|
| `cyclo_D4-R-XYZC.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-D4-R-XYZC`) |
| `cyclo_D4-R-XYZC.var.vorlage` | Nullpunkt G54 X0 Y0 Z0 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_D4-R-XYZC.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
