# Simulationsmaschine F5-KT-BC – Schwenkkopf B, Rundtisch C

**Deutsch** · [English](README.en.md)

Wie F4-T-C, dazu ein Schwenkkopf B (um Y, ±95°) – Kinematik maxkins wie die LinuxCNC-Beispielmaschine max5. Der Rundtisch C dreht um Maschinen-X0 Y0. Die Kinematik rechnet immer mit TCP. Gelenk 3 (A) ist nur Platzhalter, weil maxkins die Gelenke fest X Y Z A B C … zuordnet.

Kinematik: `maxkins` (immer TCP, `FUNCTION TCPM` und `M128`/`M129` ändern nichts).
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `f5_kt_bc`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F5-KT-BC_FASENBLOCK.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Block 60 × 60 × 40 wie bei F5-TT-AC: Kreistasche, vier Fasen 6 × 45° (Kopf schwenkt, Rundtisch dreht) und eine um 30° geneigte Bohrung.

| Datei | Zweck |
|---|---|
| `cyclo_F5-KT-BC.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F5-KT-BC`) |
| `cyclo_F5-KT-BC.var.vorlage` | Nullpunkt G54 X0 Y0 Z-360 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_F5-KT-BC.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
