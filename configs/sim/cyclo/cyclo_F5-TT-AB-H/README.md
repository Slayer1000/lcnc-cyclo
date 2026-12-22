# Simulationsmaschine F5-TT-AB-H – Horizontal, Schwenkbrücke A, Rundtisch B

**Deutsch** · [English](README.en.md)

Horizontal-Bearbeitungszentrum: liegende Spindel (Maschinen-Z waagerecht, Y senkrecht), Fahrständer fährt X/Y/Z. Auf dem Bett eine Schwenkbrücke A (um X, −30…+100°) mit Rundtisch B (um Y), beide Achsen schneiden sich in der Rundtisch-Mitte oben. Ein 80 mm hoher Spannturm hebt das Werkstück an.

Kinematik: `cyclokins` (umschaltbar: `M128`/`FUNCTION TCPM` → `M428` TCP, `M129`/`FUNCTION RESET TCPM` → `M429` Achsen direkt).
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `f5_tt_ab_h`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F5-TT-AB-H_FASENWUERFEL.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Würfel 60 × 60 × 40 auf dem Spannturm: Kreistasche in der Vorderseite, drei Fasen 6 × 45° (Tisch schwenkt, TCPM) und eine um 30° geneigte Bohrung.

| Datei | Zweck |
|---|---|
| `cyclo_F5-TT-AB-H.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F5-TT-AB-H`) |
| `cyclo_F5-TT-AB-H.var.vorlage` | Nullpunkt G54 X0 Y-300 Z-500 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_F5-TT-AB-H.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
