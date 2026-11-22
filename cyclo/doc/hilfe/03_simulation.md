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
| **Werkstück** | Materialabtrag: das Rohteil wird mit den Werkzeugen aus der Werkzeugtabelle (Radius, Schneidenlänge, Spitzenwinkel) bearbeitet; rundes Rohteil (`BLK FORM CYLINDER`) stehend als Scheibe bzw. Ring, liegend mit gewölbter Oberseite (die Bohrung eines liegenden Rohrs ist nicht darstellbar) |
| **Maschine** | Maschinenmodell mit Tisch, Achsen, Kopf und Rohteil in der Spannung, bewegt nach der Bahn |

![Abtrag](bilder/simulation_werkstueck.png)

![Maschinenansicht](bilder/simulation_maschine.png)

### Ansicht ▾

Im Kopf der Simulation schaltet **Ansicht ▾** (bleibt gespeichert):

- **Werkzeugwege** – Bahnen über dem Werkstück ein/aus
- **Rohteilrahmen** – Umriss des Rohteils (`BLK FORM`) gestrichelt über dem bearbeiteten Werkstück
- **Werkstück nach Werkzeug einfärben** – jede bearbeitete Fläche in der Farbe des Werkzeugs, das sie
  zuletzt bearbeitet hat; unbearbeitetes Rohteil grau
- **Schnittansicht** quer zu X oder Y – der vordere Teil wird weggeschnitten, der Regler daneben verschiebt
  den Schnitt (schaltet automatisch auf die Werkstückansicht)
- **Rohteil zurücksetzen** – wie ⏮

Die Maschine blendet man über die Auswahl *Linien / Werkstück / Maschine* ein und aus.

## Verfahrweg einblenden

![Verfahrweg](bilder/simulation_verfahrweg.png)

Die Taste **Verfahrweg** blendet – wie in Axis – den maximalen Verfahrweg der Maschine als rot
gepunkteten Quader ein, dazu die Ausdehnung des Programms mit Maßen. Der Quader steht in
Programmkoordinaten: Software-Endschalter aus der INI (`[AXIS_X] MIN_LIMIT/MAX_LIMIT`, sonst aus dem
Maschinenmodell) minus aktiver Bezugspunkt, in Z zusätzlich minus Werkzeuglänge. So sieht man sofort, ob
das Programm mit dem gewählten Bezugspunkt in den Arbeitsraum passt; liegt eine Bewegung außerhalb,
steht oben rot **Außerhalb des Verfahrwegs!** (in Z mit der Länge des jeweils eingesetzten Werkzeugs
geprüft).

* Programmieren: Bezugspunkt aus LinuxCNC bzw. angenommene Werkstücklage, Werkzeuglänge des Werkzeugs am
  Cursor.
* Manuell und Programmlauf: aktiver Bezugspunkt (G54 …) und eingewechseltes Werkzeug – ändert sich mit.

Die Einstellung bleibt gespeichert.

Ansichten: **ISO, Oben, Vorne, Seite**. Maus: linke Taste ziehen = drehen, rechte Taste = verschieben,
Rad = zoomen.

### G-Code aus dem CAM (z. B. Fusion 360)

G-Code-Programme aus einem Postprozessor werden direkt simuliert, auch mit Zahlen wie `Z0.` oder
`Y.5` und mit Bögen in G18/G19 (Ein- und Ausfahrbögen).

**G28/G30** fahren wie in LinuxCNC: zuerst auf den Zwischenpunkt der Achsworte (G90 oder G91
beachtet), dann die genannten Achsen – ohne Achsworte alle – zur gespeicherten Position in
Maschinenkoordinaten (#5161 ff. bzw. #5181 ff.). Diese Position setzt `G28.1` bzw. `G30.1` an der
aktuellen Stelle. LinuxCNC speichert sie in der `.var`-Datei aber erst beim Beenden; damit die
Simulation den neuen Punkt sofort kennt, schreibt Cyclo ihn selbst mit (MDI `G28.1`/`G30.1` oder
ein Programm, das sie setzt und vollständig läuft) und legt ihn als `rueckzugspunkte.json` neben die
INI. Sobald LinuxCNC die `.var` neu geschrieben hat, gelten wieder deren Werte.

Achtung bei `G28 X0 Y0 Z0` mit G90: der Zwischenpunkt ist dann der Werkstück-Nullpunkt – die
Simulation zeigt diese Fahrt so, wie die Maschine sie fahren würde.

## Programm-Test (Simulation abspielen)

![Programm-Test](bilder/programmtest.png)

Unter der Simulation im Programmieren liegen die Bedienelemente für den Programm-Test – auch über
*Programm-Test* in der Funktionsleiste oder die Taste **Programm-Test** der Maschinentastatur:

| Element | Wirkung |
|---|---|
| ⏮ | Zurücksetzen: Rohteil neu, Simulation an den Programmanfang |
| ▶ / ⏸ | Start bzw. Halt (vor dem Start Prüfung, ob alle Werkzeuge in der Tabelle stehen) |
| ⏭ | Einzelsatz: bis zum Ende des nächsten Satzes |
| ⇥ | Bis Cursor: bis zum Satz unter dem Cursor im Programm und dort anhalten |
| 1× … 50× · Max | Geschwindigkeit (Max = so schnell wie möglich) |
| M1 | auch beim wahlweisen Programmhalt M1 anhalten |
| Schieberegler | im Programm springen |
| Zeit | bisher / gesamt; der Tooltip zeigt Vorschub-, Eilgang- und Wechselzeiten und die Zeit je Werkzeug |

Während des Tests markiert ein grüner Balken im Programm den Satz, der gerade simuliert wird; Linien,
Abtrag und Maschine zeigen den Stand bis dorthin. Die Simulation hält bei `STOP`/`M0`, auf Wunsch bei `M1`
und an jedem Satz mit einer Prüfmeldung (Kollision, Endschalter, Eilgang im Material …). Sobald das
Programm geändert wird, endet der Test und die Simulation zeigt wieder das fertige Ergebnis.

Die **Bearbeitungszeit** rechnet mit dem programmierten Vorschub, dem Eilgang aus der INI
(`[TRAJ] MAX_LINEAR_VELOCITY`), Verweilzeiten und 10 s je Werkzeugwechsel; Beschleunigungen bleiben
unberücksichtigt, die echte Zeit ist daher etwas länger.

### Rechenlast

Die Abtragsdarstellung wird ohne Grafikkarte berechnet. Damit die Steuerung nie wartet, gilt:

* Beim Abspielen und im Programmlauf wird das Abtragsbild höchstens viermal je Sekunde neu gezeichnet;
  auf einem langsamen Rechner seltener, so dass die Simulation höchstens etwa ein Drittel eines
  Prozessorkerns belegt. Drehen und Zoomen zeichnet sofort neu.
* Bei *Max* rechnet die Simulation je Takt nur ein festes Zeitstück und gibt den Rest frei.
* Die Oberfläche läuft mit niedrigerer Priorität als die LinuxCNC-Prozesse (`[CYCLO] NICE`). Der
  Echtzeit-Servotakt von LinuxCNC hängt ohnehin nicht von der Oberfläche ab.
* Ganz vom Steuerungsrechner weg: Der [Simulationsdienst](09_einrichten.md#simulationsdienst-optional-zusatzrechner)
  rechnet den Abtrag auf einem Zusatzrechner (gern mit Grafikkarte), auch für Programm-Test und Programmlauf.

## Prüfungen

Beim Übersetzen und beim Abtrag wird geprüft; Funde erscheinen als Meldung mit Satznummer:

* **Endschalter** – jede Achse gegen die Verfahrwege aus der INI (in der Programmier-Simulation mit
  angenommener Werkstücklage, im Betrieb mit dem aktiven Bezugspunkt),
* **Eilgang im Material**,
* **Werkzeug unter Rohteilunterkante** (Tisch, Spannmittel),
* **Schaft und Halter im Material** – Material oberhalb der Schneidenlänge `LCUTS` und an der
  Halterkontur aus [Tabellen → Halter](06_tabellen.md#halter), auch bei geschwenkter B-Achse,
* **Kollision** von Kopf, Spindel, Werkzeug und Halter mit Tisch, Schlitten und Rohteil (Maschinenmodell).

Welche Prüfungen laufen, steht in Einstellungen → **Prüfungen** – einzeln oder per Schnellwahl
(alles, ohne Maschinenmodell, Grundprüfungen, keine). Abgeschaltete Prüfungen kosten keine Rechenzeit.

**Klick auf eine Meldung** in der Liste unter dem Programm: Der Editor springt auf den Satz, die
Simulation läuft im Programm-Test bis zu dieser Stelle und das Werkzeug steht dort, wo die Kollision
bzw. der Eilgang im Material passiert (Abtrag in der Ansicht *Werkstück*). Mit ▶ geht es von dort weiter.

Das Werkzeug zeigt die Simulation je nach Einstellung (Einstellungen → Simulation) als **Pfeil**, als
**Fräswerkzeug** in echter Form (Schneide gelb, Schaft grau; Kugel, Bohrerspitze, Eckenradius, auch
geschwenkt) oder als **Halter mit Fräswerkzeug**.

In der Betriebsart Programmieren gibt es keinen echten Bezugspunkt. Die Simulation legt das Rohteil
deshalb mittig auf den Tisch, bei der Mikron VCE 1000 auf ein angenommenes 100-mm-Spannmittel – oder,
wenn unter [Tabellen → Spannmittel](06_tabellen.md#spannmittel) ein Spannmittel aufgespannt ist, an
dessen festen Backen; der lose Backen fährt ans Rohteil, und Grundkörper und Backen gehen in die
Kollisionsprüfung ein.

## Soll-Ist-Vergleich

*Soll-Ist…* lädt ein STL-Fertigteil. Nach dem Abtrag wird die Differenz farbig gezeigt: gelb/rot =
Restmaterial, blau = zu tief.
