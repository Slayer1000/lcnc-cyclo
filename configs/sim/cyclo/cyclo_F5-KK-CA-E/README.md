# Simulationsmaschine F5-KK-CA-E – einseitiger Kopf C/A

**Deutsch** · [English](README.en.md)

Wie F5-KK-CA-G, aber einseitig gelagert: die A-Achse liegt 60 mm neben der Spindelachse (Versatz in Y).

Kinematik: `cyclokins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `f5_kk_ca_e`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F5-KK-CA-E_FASENBLOCK.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40 wie bei F5-KK-CA-G.

| Datei | Zweck |
|---|---|
| `cyclo_F5-KK-CA-E.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F5-KK-CA-E`) |
| `cyclo_F5-KK-CA-E.var.vorlage` | Nullpunkt G54 X0 Y0 Z-450 (Maschinenkoordinaten der Spindelnase); beim ersten Start als `cyclo_F5-KK-CA-E.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54.
