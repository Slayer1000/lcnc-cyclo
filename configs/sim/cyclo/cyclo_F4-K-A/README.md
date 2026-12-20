# Simulationsmaschine F4-K-A – Schwenkkopf A

**Deutsch** · [English](README.en.md)

Wie F3, aber der Spindelkopf schwenkt mit A um eine Achse parallel zu X (±100°), Drehpunkt 150 mm über der Spindelnase.

Kinematik: `cyclokins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `f4_k_a`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F4-K-A_FASENBLOCK.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40: Kreistasche, zwei Fasen 6 × 45° an den Y-Kanten (mehr erreicht der A-Kopf nicht) und eine um 30° geneigte Bohrung.

| Datei | Zweck |
|---|---|
| `cyclo_F4-K-A.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F4-K-A`) |
| `cyclo_F4-K-A.var.vorlage` | Nullpunkt G54 X0 Y0 Z-450 (Maschinenkoordinaten der Spindelnase); beim ersten Start als `cyclo_F4-K-A.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54.
