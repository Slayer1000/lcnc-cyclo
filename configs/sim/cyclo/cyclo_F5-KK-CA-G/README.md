# Simulationsmaschine F5-KK-CA-G – Gabelkopf C/A

**Deutsch** · [English](README.en.md)

Wie F3, ohne Drehachsen im Tisch: ein Gabelkopf dreht mit C um Z und schwenkt die Spindel mit A (um X, ±110°) in der Gabel. Drehpunkt 150 mm über der Spindelnase.

Kinematik: `cyclokins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `f5_kk_ca_g`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F5-KK-CA-G_FASENBLOCK.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40: Kreistasche, vier Fasen 6 × 45° (der Kopf schwenkt, TCPM) und eine um 30° geneigte Bohrung.

| Datei | Zweck |
|---|---|
| `cyclo_F5-KK-CA-G.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F5-KK-CA-G`) |
| `cyclo_F5-KK-CA-G.var.vorlage` | Nullpunkt G54 X0 Y0 Z-450 (Maschinenkoordinaten der Spindelnase); beim ersten Start als `cyclo_F5-KK-CA-G.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54.
