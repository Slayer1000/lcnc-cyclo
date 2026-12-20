# 4-Achs-Simulationsmaschine XYZ + B-Schwenkkopf

**Deutsch** · [English](README.en.md)

Modell der eigenen Fräse: Fahrständer-Bauweise, **Tisch X 1000 mm**, **Sattel Y 500 mm**,
**Spindel Z 700 mm**, **Schwenkkopf B ±180°** (Drehachse parallel zu Y).

| Datei | Zweck |
|---|---|
| `cyclo_4achs.ini` | Start mit LCNC-Cyclo |
| `cyclo_4achs_axis.ini` | gleiche Maschine mit Axis |
| `machine_gui.py` | 3D-Modell (vismach) – nur für `cyclo_4achs_axis.ini`; LCNC-Cyclo zeigt die Maschine selbst |
| `tool.tbl.vorlage` | Vorlage der Werkzeugtabelle, beim ersten Start als `tool.tbl` angelegt, inkl. Dialog-Spalten im Kommentar (`ANGLE=`, `TANGLE=`, `LCUTS=`) |

**Kinematik `xyzbh-kins`** (neu in `src/emc/kinematics/xyzbh-kins.c`), umschaltbar:

* `M129` / `FUNCTION RESET TCPM` → `M429`: Achsen fahren direkt (Identität)
* `M128` / `FUNCTION TCPM` → `M428`: TCP, die Werkzeugspitze bleibt beim Schwenken stehen

Werkzeugspitze = Gelenkpunkt + L·(sin B, 0, 1 − cos B), L = Pivotlänge (150 mm,
HAL `xyzbh-kins.pivot-length`) + aktive Werkzeuglänge (`motion.tooloffset.z`).
Geprüft auf der Steuerung: B = 45° mit TCP → Gelenk X −106,066 / Z −143,934.

Die Abmessungen (Pivotlänge, Tischhöhe, Bauteile) stehen in `cyclo/cyclo/machines/__init__.py`
und werden von vismach und der Maschinenansicht von LCNC-Cyclo gemeinsam genutzt.
