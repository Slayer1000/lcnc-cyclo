# Simulation

[← Inhalt](README.md)

Der Arbeitsbereich **Simulation** steht in Programmieren, Manuell und Programmlauf zur Verfügung.
In Programmieren zeigt er das gerade bearbeitete Programm, in Manuell und Programmlauf zusätzlich
die aktuelle Werkzeugposition.

## Darstellungen

Auswahl oben links im Arbeitsbereich:

| Darstellung | Zeigt |
|---|---|
| **Linien** | Rohteil (`BLK FORM`) als Rahmen, Eilgang orange gestrichelt, Vorschub blau, bereits gefahrene Bahn grün, Werkzeug |
| **Werkstück** | Materialabtrag: das Rohteil wird mit den Werkzeugen aus der Werkzeugtabelle (Radius, Schneidenlänge, Spitzenwinkel) bearbeitet |
| **Maschine** | Maschinenmodell mit Tisch, Achsen, Kopf und Rohteil in der Spannung, bewegt nach der Bahn |

![Abtrag](bilder/simulation_werkstueck.png)

![Maschinenansicht](bilder/simulation_maschine.png)

Ansichten: **ISO, Oben, Vorne, Seite**. Maus: linke Taste ziehen = drehen, rechte Taste = verschieben,
Rad = zoomen.

## Prüfungen

Beim Übersetzen und beim Abtrag wird geprüft; Funde erscheinen als Meldung mit Satznummer:

* **Endschalter** – jede Achse gegen die Verfahrwege aus der INI (in der Programmier-Simulation mit
  angenommener Werkstücklage, im Betrieb mit dem aktiven Bezugspunkt),
* **Eilgang im Material**,
* **Schaft/Halter im Material** – tiefer als die Schneidenlänge `LCUTS`,
* **Kollision** von Kopf, Spindel und Werkzeug mit Tisch, Schlitten und Rohteil (Maschinenmodell).

In der Betriebsart Programmieren gibt es keinen echten Bezugspunkt. Die Simulation legt das Rohteil
deshalb mittig auf den Tisch, bei der Slayer 1000 auf ein angenommenes 100-mm-Spannmittel.

## Soll-Ist-Vergleich

*Soll-Ist…* lädt ein STL-Fertigteil. Nach dem Abtrag wird die Differenz farbig gezeigt: gelb/rot =
Restmaterial, blau = zu tief.
