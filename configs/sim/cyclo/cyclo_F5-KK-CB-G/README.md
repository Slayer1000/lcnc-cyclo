# Simulationsmaschine F5-KK-CB-G – Gabelkopf C/B

**Deutsch** · [English](README.en.md)

Wie F3, aber ohne Drehachsen im Tisch: ein Gabelkopf dreht mit C um Z und schwenkt die Spindel mit B (±110°) in der Gabel. Drehpunkt 150 mm über der Spindelnase. W ist nur eine Kinematik-Achse (Werkzeugauszug) und bleibt auf 0.

Kinematik: `5axiskins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `f5_kk_cb_g`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F5-KK-CB-G_FASENBLOCK.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40 wie bei F5-TT-AC: Kreistasche, vier Fasen 6 × 45° simultan mit TCPM (der Kopf schwenkt) und eine um 30° geneigte Bohrung.

| Datei | Zweck |
|---|---|
| `cyclo_F5-KK-CB-G.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F5-KK-CB-G`) |
| `cyclo_F5-KK-CB-G.var.vorlage` | Nullpunkt G54 X0 Y0 Z-450 (Maschinenkoordinaten der Spindelnase); beim ersten Start als `cyclo_F5-KK-CB-G.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54.
