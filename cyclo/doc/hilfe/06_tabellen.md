# Tabellen

[← Inhalt](README.md)

Die Betriebsart **Tabellen** hat die Anwendungen **Werkzeugverwaltung**, **Platztabelle** und **Bezugspunkte**.

## Werkzeugverwaltung

![Werkzeugverwaltung](bilder/werkzeugtabelle.png)

Die Werkzeugverwaltung ist eine eigene Datenbank mit **beliebig vielen Werkzeugen und beliebigen
Nummern** (z. B. 9952). LinuxCNC selbst sieht nur die Werkzeuge, die auf einem **Platz** stehen.

* **Links** die Werkzeugtypen mit Symbol (Schaftfräser, Torusfräser, Radiusfräser, Planfräser,
  Scheibenfräser, Fasfräser/Senker, Bohrer, Zentrierer, Reibahle, Gewindebohrer, Gewindefräser,
  Ausdrehkopf, Gravierstichel, Taster …) – ein Klick filtert die Liste.
* **Mitte** die Liste mit Suchfeld (Nummer oder Name). Gesperrte Werkzeuge sind rot.
* **Rechts** alle Daten des gewählten Werkzeugs in Gruppen: *Werkzeug*, *Geometrie*, *Korrektur*,
  *Technologie*, *Standzeit*. Mit ★ markierte Gruppen lassen sich über *Nur Favoriten* allein anzeigen.

| Feld | Bedeutung |
|---|---|
| T, NAME, TYPE, DOC | Nummer, Name (für `TOOL CALL "NAME"`), Typ, Kommentar |
| L, R, R2 | Länge, Radius, Eckenradius |
| LCUTS, LU | Schneidenlänge, nutzbare Länge |
| T-ANGLE, ANGLE, PITCH | Spitzenwinkel, Eintauchwinkel, Steigung (Gewinde) |
| DL, DR, DR2 | Verschleißkorrekturen (werden zu L, R, R2 addiert) |
| NMAX, CUT | Maximaldrehzahl, Schneidenzahl |
| TIME1, CUR_TIME, TL, RT | Standzeit, aktuelle Zeit, gesperrt, Schwesterwerkzeug |

Funktionen: *Neues Werkzeug*, *Kopieren*, *Löschen*, *Platz zuweisen…*, *Verwerfen*, *Speichern*.

**Schwesterwerkzeug:** Ist ein Werkzeug gesperrt (TL) oder hat es seine Standzeit TIME1
überschritten, nimmt `TOOL CALL` das Werkzeug aus RT (auch über mehrere Stufen). Die Übersetzung
meldet das als Hinweis.

## Platztabelle

![Platztabelle](bilder/platztabelle.png)

Die Platztabelle hat die Plätze 1 … `POCKETS` (Standard 99). Jedem Platz kann ein Werkzeug aus der
Datenbank zugeordnet werden (Doppelklick oder *Werkzeug zuweisen…*, *Platz leeren*). Ein Werkzeug
steht höchstens auf einem Platz.

**Die Platznummer ist die Werkzeugnummer für LinuxCNC.** Beim Übersetzen wird aus
`TOOL CALL 9952 Z` → `T7 M6` und `G43 H7`, wenn Werkzeug 9952 auf Platz 7 steht. Werkzeuge ohne
Platz ergeben eine Fehlermeldung. Das gilt für Wechsler und für Handwechsel gleichermaßen – beim
Handwechsel ist die Platznummer einfach die Nummer, die LinuxCNC beim Wechsel anzeigt.

*Speichern* schreibt die Datenbank und erzeugt daraus die LinuxCNC-Werkzeugtabelle
(`[EMCIO] TOOL_TABLE`) neu (Kommentar mit Name und `DB=`-Nummer); LinuxCNC lädt sie danach neu.
Die Tabelle von LinuxCNC nicht mehr von Hand bearbeiten.

**Ablage** (INI, Abschnitt `[CYCLO]`):

| Eintrag | Standard | Bedeutung |
|---|---|---|
| `TOOL_DB` | `werkzeuge.json` neben der INI | Datenbankdatei (Sicherung `.bak` beim Speichern) |
| `POCKETS` | 99 | Anzahl der Plätze |

Beim ersten Start ohne Datenbank werden die Werkzeuge der LinuxCNC-Tabelle übernommen
(Werkzeug n auf Platz n).

## Bezugspunkte

![Bezugspunkttabelle](bilder/bezugspunkte.png)

Die Bezugspunkttabelle zeigt die neun Werkstück-Nullpunkte von LinuxCNC:

| NR | LinuxCNC | aktivieren im Programm |
|---|---|---|
| 0 | G54 | `CYCL DEF 247 … Q339=+0` |
| 1 | G55 | `Q339=+1` |
| … | … | … |
| 8 | G59.3 | `Q339=+8` |

Spalten: **DOC** (Kommentar), **X, Y, Z** und die Drehachsen der Maschine, **ROT** (Grunddrehung um Z).
Die Werte sind die **Lage des Werkstück-Nullpunkts in Maschinenkoordinaten**.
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
