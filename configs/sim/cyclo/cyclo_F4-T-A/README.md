# Simulationsmaschine F4-T-A – Teilapparat A (liegend)

**Deutsch** · [English](README.en.md)

Wie F3, dazu ein liegender Teilapparat A (Achse ∥ X) mit Futter und Reitstock. Die A-Achse positioniert (keine TCP-Kinematik).

Kinematik: `trivkins`.
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `f4_t_a`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F4-T-A_WELLE.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Vierkantwelle 50 × 50 × 120: Zapfen 40 × 40 von vier Seiten geplant (A 0/90/180/270), Passfedernut, Querbohrung.

| Datei | Zweck |
|---|---|
| `cyclo_F4-T-A.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F4-T-A`) |
| `cyclo_F4-T-A.var.vorlage` | Nullpunkt G54 X-150 Y0 Z-290 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_F4-T-A.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
