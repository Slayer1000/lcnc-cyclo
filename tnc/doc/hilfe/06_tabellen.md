# Tabellen

[← Inhalt](README.md)

Die Betriebsart **Tabellen** hat die Anwendungen **Werkzeugverwaltung** und **Bezugspunkte**.

## Werkzeugverwaltung

![Werkzeugtabelle](bilder/werkzeugtabelle.png)

Die Werkzeugtabelle von LinuxCNC (`[EMCIO] TOOL_TABLE`) in TNC-Spalten:

| Spalte | Bedeutung | in der LinuxCNC-Tabelle |
|---|---|---|
| T | Werkzeugnummer | `T` |
| NAME | Name (für `TOOL CALL "NAME"`) | erstes Wort im Kommentar |
| L | Länge (ab Spindelnase) | `Z` |
| R | Radius | `D` / 2 |
| ANGLE | Eintauchwinkel für Helix/Pendeln | `ANGLE=` im Kommentar |
| T-ANGLE | Spitzenwinkel (Bohrer, Zentrierer, Fasfräser) | `TANGLE=` im Kommentar |
| LCUTS | Schneidenlänge | `LCUTS=` im Kommentar |
| P | Platz | `P` |

Zellen direkt bearbeiten; *Zeile einfügen*, *Zeile löschen*, *Neu laden*, *Speichern*. Gespeichert wird im
LinuxCNC-Format, LinuxCNC lädt die Tabelle danach neu. Zyklen und Simulation nehmen Radius, Länge,
Winkel und Schneidenlänge aus dieser Tabelle.

## Bezugspunkte

![Bezugspunkttabelle](bilder/bezugspunkte.png)

Die Bezugspunkttabelle (an der TNC `PRESET.PR`) zeigt die neun Werkstück-Nullpunkte von LinuxCNC:

| NR | LinuxCNC | aktivieren im Programm |
|---|---|---|
| 0 | G54 | `CYCL DEF 247 … Q339=+0` |
| 1 | G55 | `Q339=+1` |
| … | … | … |
| 8 | G59.3 | `Q339=+8` |

Spalten: **DOC** (Kommentar), **X, Y, Z** und die Drehachsen der Maschine, **ROT** (Grunddrehung um Z).
Die Werte sind – wie an der TNC – die **Lage des Werkstück-Nullpunkts in Maschinenkoordinaten**.
Die aktive Zeile ist mit ▶ markiert.

* **Wert ändern:** Zelle anklicken und Zahl eingeben – wird sofort in LinuxCNC geschrieben
  (`G10 L2 Pn`).
* **Bezugspunkt aktivieren:** Zeile wählen und *Bezugspunkt aktivieren* oder Doppelklick auf die
  Nummer (`G54` … `G59.3`).
* **Zeile zurücksetzen:** alle Werte der Zeile auf 0.
* **Bezugspunkt setzen:** springt in den Handbetrieb zum [Antasten/Setzen](04_manuell.md#bezugspunkt-setzen).

Änderungen sind nur bei eingeschalteter Maschine und ohne laufendes Programm möglich. LinuxCNC
speichert die Werte in seiner Parameterdatei (`[RS274NGC] PARAMETER_FILE`); die Oberfläche liest sie
beim Start, den Kommentar DOC hält sie in `preset_doc.json` im Arbeitsverzeichnis.
