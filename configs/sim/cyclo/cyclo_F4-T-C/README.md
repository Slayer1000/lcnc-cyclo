# Simulationsmaschine F4-T-C – Rundtisch C

**Deutsch** · [English](README.en.md)

Wie F3, dazu ein Rundtisch C (Ø 260) in der Tischmitte. Die C-Achse positioniert (keine TCP-Kinematik).

Kinematik: `trivkins`.
Das 3D-Modell steht in `cyclo/cyclo/machines/__init__.py` (Schlüssel `f4_t_c`) und wird von der
Maschinenansicht, der Endschalter- und der Kollisionsprüfung von LCNC-Cyclo gemeinsam genutzt.

**Beispielteil** (`cyclo/examples/sim/F4-T-C_FLANSCH.h`, öffnet sich beim Start über `[DISPLAY] OPEN_FILE`):
Flansch aus 80 × 80 × 30: Rundzapfen, Mittenbohrung, 4 radiale Nuten und 4 Eckbohrungen – der Rundtisch dreht das Teil jeweils weiter.

| Datei | Zweck |
|---|---|
| `cyclo_F4-T-C.ini` | Start mit LCNC-Cyclo (Befehl `cyclo-F4-T-C`) |
| `cyclo_F4-T-C.var.vorlage` | Nullpunkt G54 X0 Y0 Z-360 (Maschinenkoordinaten der Spindelnase) = Drehpunkt der Tischkinematik; beim ersten Start als `cyclo_F4-T-C.var` angelegt |
| `tool.tbl.vorlage` | Werkzeuge für die Beispielteile, beim ersten Start als `tool.tbl` angelegt |

Der Werkstück-Nullpunkt der Beispielteile liegt auf G54 im Drehpunkt – nur dann stimmen Abtrag und Maschinenansicht ohne TCP (Achsen direkt).
