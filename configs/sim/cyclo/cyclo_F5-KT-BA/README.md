# Simulationsmaschine F5-KT-BA – Schwenkkopf B, Teilapparat A

**Deutsch** · [English](README.en.md)

Wie F4-T-A (liegender Teilapparat A mit Reitstock), dazu ein Schwenkkopf B (±95°).

Kinematik: `cyclokins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `f5_kt_ba`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F5-KT-BA_FASENBLOCK.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40 im Teilapparat: Kreistasche, drei Fasen (die vierte Kante steckt im Futter) und eine um 30° geneigte Bohrung.

| Datei | Zweck |
|---|---|
| `cyclo_F5-KT-BA.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F5-KT-BA`) |
| `cyclo_F5-KT-BA.var.vorlage` | Nullpunkt G54 X-150 Y0 Z-290 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_F5-KT-BA.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
