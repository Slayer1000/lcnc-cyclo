# Simulationsmaschine F3 – 3-Achs-Fräse (Kreuztisch)

**Deutsch** · [English](README.en.md)

Kreuztisch-Fräse, Ständer hinten. Tisch X 600, Sattel Y 400, Spindel Z 500.

Kinematik: `trivkins`.
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `f3`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F3_DECKEL.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Deckel 100 × 80 × 30: Planen, Rechtecktasche, Kreistasche, 4 Bohrungen.

| Datei | Zweck |
|---|---|
| `cyclo_F3.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F3`) |
| `cyclo_F3.var.vorlage` | Nullpunkt G54 X0 Y0 Z-420 (Maschinenkoordinaten der Spindelnase); beim ersten Start als `cyclo_F3.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54.
