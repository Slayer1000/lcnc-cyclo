# LCNC-Cyclo – Hilfe

Werkstattorientierte Bedienung für LinuxCNC: Dialogprogrammierung mit
Zyklen, Simulation mit Abtrag und Maschinenmodell, Bezugspunkte, MDI. Im Hintergrund läuft
unverändert LinuxCNC mit echtem G-Code.

> Diese Hilfe als PDF zum Herunterladen: [LCNC-Cyclo_Hilfe_DE.pdf](../LCNC-Cyclo_Hilfe_DE.pdf)

> Texte und Bilder dieser Hilfe sind eigene. Hinweise zu Herkunft und Marken: [Über LCNC-Cyclo](11_hinweise.md)

![Startmenü](bilder/start.png)

## Inhalt

1. [Aufbau der Oberfläche](01_oberflaeche.md) – Leisten, Betriebsarten, Arbeitsbereiche, Einstellungen
2. [Programmieren](02_programmieren.md) – Dialog-Editor, Funktionstasten, Dialog, NC-Funktion einfügen, Zyklus-Formular, G-Code-Ansicht
3. [Simulation](03_simulation.md) – Linien, Abtrag, Maschine, Prüfungen, Soll-Ist-Vergleich
4. [Manueller Betrieb](04_manuell.md) – Tippen, Referenzieren, Bezugspunkt setzen, Antasten, MDI in Dialog und G-Code, AMC (Automated Machine Calibration: Kinematik an der Messkugel)
5. [Programmlauf](05_programmlauf.md) – Programm wählen, NC-Start, Einzelsatz, Stopp
6. [Tabellen](06_tabellen.md) – Werkzeugverwaltung (mit Schnittwerten je Werkzeug, Import DIN 4000/Fusion, Werkzeugvermessung), Platztabelle, Schnittdaten, MDE / Projekte (Laufzeiten, Stromkosten, Projektbuchung), Bezugspunkttabelle
7. [Zyklen](07_zyklen.md) – alle umgesetzten Zyklen mit Bild und Parametern
8. [Dialog-Befehle und G-Code](08_dialog.md) – was wie in LinuxCNC übersetzt wird
9. [Einrichten](09_einrichten.md) – Start, Schritt vor dem Start, Ausschalten, Datensicherung, eigene Seiten unter Status, INI-Einträge, Maschinendatenerfassung (Energiezähler), Simulationsdienst auf einem Zusatzrechner
10. [Maschinentastatur TE 420](10_tastatur.md) – Matrixtastatur über Arduino Giga: USB-Tastatur + Steuerungs-Funktionstasten, Potis, Tastaturtest
11. [Über LCNC-Cyclo](11_hinweise.md) – Herkunft, was übersetzt wird, Marken

## Schnellstart

Ohne Maschine (nur Oberfläche, simulierte Achsen):

```sh
cd cyclo
python3 -m cyclo --mock --open examples/BOHREN_200.h
```

1. Rechts in der Herstellerleiste **NOT-AUS** lösen und **Maschine** einschalten.
2. **Manuell → Referenz anfahren → Alle Achsen**.
3. **Programmlauf → Programm wählen…** und **NC-Start**.

Mit LinuxCNC startet die Oberfläche über die INI (`[DISPLAY] DISPLAY = lcnc-cyclo`), z. B. die
Simulation der Mikron VCE 1000:

```sh
linuxcnc configs/sim/cyclo/cyclo_MikronSIM/cyclo_MikronSIM.ini
```

In der Oberfläche öffnet die **?**-Taste oben rechts (oder **F1**) diese Hilfe – in der Sprache der
Oberfläche ([English help](../help/en/README.md)).

---
Diese Hilfe wird teilweise erzeugt: `python3 tools/make_help.py` (Bildschirmfotos und
Zyklenreferenz neu).
