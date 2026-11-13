# Manueller Betrieb

[← Inhalt](README.md)

Die Betriebsart **Manuell** hat drei Anwendungen: **Handbetrieb**, **MDI** und **Referenz anfahren**.

## Referenz anfahren

Nach dem Einschalten der Maschine: *Alle Achsen* oder *Achse X / Y / …* einzeln. Nicht referenzierte
Achsen zeigen in den Positionen das Zeichen ⊘.

## Handbetrieb

![Handbetrieb mit Bezugspunkt setzen](bilder/bezugspunkt_setzen.png)

* **Positionen** – Achswerte groß; Auswahl der Anzeige: *IST* (Werkstückkoordinaten), *SOLL*,
  *REFIST* (Maschinenkoordinaten), *RESTW* (Restweg). Oben steht der aktive Bezugspunkt, z. B.
  `⌖ 0 (G54)`. Darunter Werkzeug, Länge, Drehzahl, Vorschub.
* **Status** – Programm, Zustand, Betriebsart, Bezugspunkt, Overrides, TCPM; Reiter POS, TOOL, CYC/GM.
* **Simulation** – folgt der Maschine.

Funktionsleiste:

| Schaltfläche | Wirkung |
|---|---|
| Schritt | *kontinuierlich* oder Schrittmaß 1 / 0,1 / 0,01 / 0,001 mm |
| X− X+ Y− … | Tippen: gedrückt halten (kontinuierlich) bzw. ein Schritt |
| T… | Werkzeug einwechseln (`T n M6 G43`) |
| S… | Spindel mit Drehzahl einschalten |
| Bezugspunkt setzen | blendet den Bereich *Bezugspunkt setzen* ein/aus |
| Bezugspunktverwaltung | springt zur [Bezugspunkttabelle](06_tabellen.md#bezugspunkte) |

### Bezugspunkt setzen

1. Werkzeug an die Bezugskante bzw. -fläche fahren (ankratzen, Kantentaster, Lehre).
2. Im Bereich **Bezugspunkt setzen** beim Feld der Achse den Wert eingeben, den die **aktuelle
   Position** haben soll – z. B. `X = −5` mit einem 10-mm-Kantentaster an der linken Kante, oder
   `Z = 0` auf der Oberfläche.
3. **X setzen** (oder Enter im Feld). Die Taste **0** setzt die Achse sofort auf 0,
   *X Y Z = 0* alle drei, *Alle Eingaben übernehmen* alle ausgefüllten Felder.

In Z gilt die **Werkzeugspitze**: die Länge des eingewechselten Werkzeugs wird berücksichtigt.

Der Wert wird in den **aktiven Bezugspunkt** geschrieben oder – Auswahl *In Bezugspunkt* oben – in
eine andere Zeile der Bezugspunkttabelle, ohne sie zu aktivieren. Technisch ist das `G10 L20`; die
Werte stehen danach in der Tabelle und in LinuxCNC.

Voraussetzung: Maschine eingeschaltet, kein Programm aktiv (LinuxCNC verlangt außerdem
referenzierte Achsen).

## MDI

MDI führt einzelne Sätze aus, wahlweise in **Klartext** oder direkt in **LinuxCNC-G-Code** –
Umschalter *Klartext | G-Code* in der Funktionsleiste.

![MDI Klartext](bilder/mdi_klartext.png)

**Klartext:** Das MDI-Programm `$mdi.h` wird wie im Programmieren bearbeitet (Funktionstasten,
Dialog). **NC-Start** oder *Satz ausführen* führt den Satz unter dem Cursor aus.

![MDI G-Code](bilder/mdi_gcode.png)

**G-Code:**

* Das MDI-Programm `$mdi.ngc` enthält beliebige LinuxCNC-Sätze. **NC-Start** führt die Cursorzeile
  aus, bei markierten Zeilen alle markierten nacheinander. Kommentarzeilen werden übersprungen.
* Die **MDI-Zeile** unten führt eine Eingabe sofort mit **Enter** aus – z. B. `G54`, `G28.1`,
  `G0 G53 Z0`, `G10 L20 P0 Z0`, `M19 R0`. Mehrere Sätze mit `;` trennen. ↑/↓ blättert im Verlauf,
  Doppelklick auf einen Verlaufseintrag übernimmt ihn in die Zeile.

Beispiele für direkten G-Code:

| Eingabe | Wirkung |
|---|---|
| `G54` … `G59.3` | Bezugspunkt 0 … 8 aktivieren |
| `G10 L20 P0 X0 Y0` | aktuelle Position wird X0 Y0 im aktiven Bezugspunkt |
| `G10 L2 P2 X100 Y50 Z-300` | Bezugspunkt 1 (G55) direkt setzen |
| `G28.1` / `G28` | aktuelle Position als Referenzpunkt merken / ihn anfahren |
| `G0 G53 Z0` | in Maschinenkoordinaten auf Z0 |
| `T3 M6 G43` | Werkzeug 3 einwechseln mit Längenkorrektur |
