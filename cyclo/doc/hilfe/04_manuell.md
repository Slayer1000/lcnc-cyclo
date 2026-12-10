# Manueller Betrieb

[← Inhalt](README.md)

Die Betriebsart **Manuell** hat drei Anwendungen: **Handbetrieb**, **MDI** und **Referenz anfahren**.

## Referenz anfahren

Nach dem Einschalten der Maschine: *Alle Achsen* oder *Achse X / Y / …* einzeln. Nicht referenzierte
Achsen zeigen in den Positionen das Zeichen ⊘.

### Parkposition

Vor dem Ausschalten die Maschine in die **Parkposition** fahren: Softkey *Parkposition* unter
*Referenz anfahren* oder im *Handbetrieb*. Cyclo zeigt das Ziel und fährt nach *Ja* in
Maschinenkoordinaten (G53). Liegt die Parkposition nahe den Referenzschaltern, ist die
Referenzfahrt beim nächsten Einschalten kurz.

- Z fährt **zuerst**, wenn es nach oben geht (Freifahren), sonst **zuletzt**.
- Nur bei eingeschalteter, referenzierter Maschine und wenn nichts läuft.
- Einstellen unter *Einstellungen → Bedienung*: *Parkposition* (z. B. `X990 Y500 Z-10`) und
  *Vorschub* (0 = Eilgang). Leer gelassen gilt die Maschinenkonfiguration:

| INI `[CYCLO]` | Bedeutung |
|---|---|
| `PARK_POSITION` | z. B. `X990 Y500 Z-10` – nur genannte Achsen fahren |
| `PARK_FEED` | Vorschub in mm/min; leer oder 0 = Eilgang (G0) |

## Handbetrieb

![Handbetrieb mit Bezugspunkt setzen](bilder/bezugspunkt_setzen.png)

* **Positionen** – Achswerte groß; Auswahl der Anzeige: *IST* (Werkstückkoordinaten), *SOLL*,
  *REFIST* (Maschinenkoordinaten), *RESTW* (Restweg). Oben steht der aktive Bezugspunkt, z. B.
  `⌖ 0 (G54)`. Darunter Werkzeug, Länge, Drehzahl, Vorschub.
* **Status** – Programm, Zustand, Betriebsart, Bezugspunkt, Overrides, TCPM; Reiter POS, TOOL, CYC/GM.
* **Simulation** – folgt der Maschine und zeigt die **Werkzeugwege des Programms aus Programmlauf**
  (das Programm, das mit NC-Start laufen würde), am aktiven Bezugspunkt. So siehst du beim Verfahren,
  ob die Bahn Spannschrauben, Pratzen oder den Schraubstock trifft. Ein- und ausblenden: *Ansicht ▾ →
  Werkzeugwege*.

Funktionsleiste:

| Schaltfläche | Wirkung |
|---|---|
| Schritt | *kontinuierlich* oder Schrittmaß 1 / 0,1 / 0,01 / 0,001 mm |
| X− X+ Y− … | Tippen: gedrückt halten (kontinuierlich) bzw. ein Schritt |
| T… | Werkzeug einwechseln (`T n M6 G43`) |
| S… | Spindel mit Drehzahl einschalten |
| Bezugspunkt setzen | blendet den Bereich *Bezugspunkt setzen* ein/aus |
| Bezugspunktverwaltung | springt zur [Bezugspunkttabelle](06_tabellen.md#bezugspunkte) |
| Parkposition | fährt die [Parkposition](#parkposition) an |

### Pfeiltasten (wie Axis)

In der Betriebsart *Manuell* fahren die Tasten, solange sie gedrückt sind:

| Taste | Achse |
|---|---|
| ← / → | X− / X+ |
| ↑ / ↓ | Y+ / Y− |
| Bild↑ / Bild↓ | Z+ / Z− |
| [ / ] | 4. Achse − / + (z. B. B) |

Mit **Umschalt** (wie in Axis) oder **Strg** im Eilgang. Ist im Handbetrieb eine Schrittweite
gewählt, fährt jeder Tastendruck genau einen Schritt. Loslassen, Fokuswechsel auf ein anderes Fenster,
ein Dialog oder ein Wechsel der Betriebsart hält an. Hat ein Eingabefeld den Fokus, gehören die Tasten
dem Feld. Abschaltbar unter *Einstellungen → Bedienung*.

### Gamepad (Xbox-Controller)

Ein Gamepad verfährt die Maschine in der Betriebsart *Manuell* – bequem, solange keine
Maschinentastatur mit Handrad da ist. Xbox-Controller gehen per USB, Funkempfänger und Bluetooth
(Treiber `xpad` bzw. `xpadneo`); andere Controller auch, die Belegung lernt man dann.

**Sicherheit:** Gefahren wird nur, solange die **Zustimmtaste (LB)** gehalten wird. Die
**Schwenkachse** hat eine eigene Zustimmtaste (**RB**): mit LB allein dreht B nicht mit, auch wenn man
Z am rechten Stick nicht ganz gerade zieht, und mit RB allein fährt Z nicht. Beide gehalten: alle
Achsen. Abschaltbar unter *Einstellungen → Gamepad* (dann gibt LB alle Achsen frei). Loslassen,
Wechsel der Betriebsart, Abziehen des Controllers oder ein laufendes Programm/MDI halten sofort an.
Im Einstellungsfenster fährt die Maschine nie. Außerdem:

- Cyclo fragt den Controller alle 50 ms nach seinem **aktuellen Zustand** (evdev) – ein verlorenes
  Ereignis kann keine Bewegung mehr „hängen“ lassen. Jeder Stopp wird in den nächsten Takten wiederholt.
- **Überwachung:** Kommen länger als 0,4 s keine aktuellen Controllerdaten (Oberfläche beschäftigt,
  Funkverbindung weg), hält Cyclo alle Achsen an und sperrt, bis Zustimmtaste und Sticks einmal
  losgelassen wurden.
- Steht in *Gamepad-Belegung* „Nur js-Schnittstelle“, fehlt das Leserecht auf `/dev/input/event*`:
  `sudo usermod -aG input $USER`, dann neu anmelden.

**Nullpunkt der Sticks:** Unter *Einstellungen → Gamepad-Belegung* zeigt die Zeile neben
**Nullpunkt setzen** den Ausschlag von LX, LY, RX, RY in Prozent. Steht ein losgelassener Stick nicht
bei etwa 0 %, Sticks loslassen, **Nullpunkt setzen** drücken und mit OK speichern (gilt je Controller).
Bleibt ein Stick zittrig, die *Totzone* unter *Einstellungen → Gamepad* erhöhen (Vorgabe 20 %).

| Bedienelement | Standardbelegung |
|---|---|
| **LB** (halten) | Zustimmtaste für X, Y, Z |
| **RB** (halten) | Zustimmtaste für die Schwenkachse (4. Achse, z. B. B) |
| Linker Stick | X und Y stufenlos (Stick hoch = Y+) |
| Rechter Stick | hoch/runter = Z+/Z− (mit LB), links/rechts = 4. Achse (mit RB) |
| **RT** | schneller, voll gedrückt bis Eilgang |
| Steuerkreuz | X / Y je ein Schritt |
| Y / A | Z+ / Z− ein Schritt |
| X / B | Schrittweite kleiner / größer (0,001 … 10, Start 0,1) |
| View | Stopp (alle Bewegungen) |
| Menu | Handbetrieb öffnen |

Der Stickausschlag wirkt quadratisch: wenig Ausschlag = sehr langsam zum Ankratzen, voll =
Tippvorschub (`[DISPLAY] DEFAULT_LINEAR_VELOCITY`), mit RT bis zum Eilgang.

*Einstellungen → Gamepad* zeigt den Controller live (gedrückte Tasten leuchten, Sticks zeigen den
Ausschlag) und die Belegung (Reiter *Gamepad-Belegung*): *Lernen* in der Zeile drücken, dann die Taste am Controller drücken
bzw. Stick oder Trigger in die Richtung bewegen. Dort auch: Gamepad an/aus, Zustimmtaste nötig,
Totzone der Sticks, Gerät (`auto` = erstes `/dev/input/js*`).

Kein Controller gefunden? `ls /dev/input/js*` – fehlt es, `sudo modprobe joydev` (dauerhaft:
`echo joydev | sudo tee /etc/modules-load.d/joydev.conf`).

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

## Antasten

![Antasten](bilder/antasten.png)

Messen mit einem schaltenden Tastsystem (3D-Taster) und Bezugspunkt setzen. Voraussetzungen:
Maschine eingeschaltet und referenziert, Tastsystem eingewechselt (*Tastsystem einwechseln*, Werkzeug
`[CYCLO] PROBE_TOOL`, Standard **99**, Typ *Tastsystem* in der [Werkzeugverwaltung](06_tabellen.md#werkzeugverwaltung)),
Tastereingang in HAL an `motion.probe-input` angeschlossen.

**Ablauf:** Taster von Hand vor/über die Messstelle fahren → Messmethode wählen → Parameter →
*Antasten starten*. Das Ergebnis erscheint rechts. Sollwerte eintragen, Achsen anhaken, Bezugspunkt
wählen → *Bezugspunkt setzen*.

| Methode | Startposition | Ergebnis |
|---|---|---|
| Position / Kante | vor der Fläche, Richtung X±, Y±, Z− | Lage der Fläche |
| Ecke außen | diagonal außerhalb der Ecke, unter der Oberkante | X und Y der Ecke (Versatz = wie weit der Taster vor jeder Messung auf die Fläche fährt) |
| Ecke innen | in der Tasche nahe der Ecke | X und Y der Ecke |
| Mitte Bohrung | ungefähr in der Mitte, auf Messtiefe | Mitte X/Y und Durchmesser (3 oder 4 Punkte) |
| Mitte Zapfen | über der Mitte, oberhalb des Zapfens | wie oben; Durchmesser ca., Absenken und Sicherheitsabstand angeben |
| Mitte Nut / Steg | in der Nut bzw. über dem Steg | Mitte in X oder Y und Breite |
| Mitte Rechtecktasche / -zapfen | in der Tasche bzw. über dem Zapfen | Mitte X/Y, Breite X und Y |
| Drehung über Kante | vor der Kante; zweiter Punkt um *Abstand* entlang der Kante | Winkel der Kante, als Grunddrehung (ROT) übernehmbar |
| Lage Spannmittel (Schraubstock) | zwischen den Backen vor der Spannfläche des festen Backens | Ursprung und Drehung des Schraubstocks für die Aufspannung, siehe unten |
| Tastsystem kalibrieren | im Lehrring (Ring-Ø) bzw. über einer Fläche mit bekannter Höhe | wirksamer Kugelradius bzw. Längenfehler; *Kalibrierung speichern* schreibt R bzw. L in die Werkzeugverwaltung |

Gemessen wird mit `G38.2`, positioniert mit `G38.3`: berührt der Taster beim Positionieren
unerwartet, hält die Maschine an und das Antasten wird abgebrochen. Nach jeder Berührung fährt der
Taster um den *Rückzug* zurück. In X/Y wird der Kugelradius berücksichtigt (Werkzeugverwaltung R+DR),
in Z misst die Kugelunterkante (Länge L bis Kugelunterkante). *Abbrechen* oder NC-Stopp beenden das
Antasten sofort.

Erst die **Drehung** messen und übernehmen, dann die Ecke oder Mitte – eine geänderte Grunddrehung
dreht das Koordinatensystem um den Nullpunkt.

### Funktaster prüfen und einschalten

Vor jedem Antasten prüft Cyclo das Tastsystem:

- **Bereits ausgelöst?** Meldet der Tasteingang (`motion.probe-input`) schon eine Berührung, startet
  das Antasten nicht. Das gilt auch für kabelgebundene Taster (z. B. Stecker gezogen).
- **Funktaster an?** Ist ein Bereit-Eingang eingetragen und der Taster aus, schaltet Cyclo ihn ein und
  wartet, bis er sich bereit meldet (höchstens `PROBE_ON_TIMEOUT` Sekunden). Danach lässt er ihm
  `PROBE_ON_SETTLE` Sekunden zum Beruhigen und wartet, bis der Tasteingang frei ist – manche Empfänger
  melden direkt nach dem Einschalten kurz „Berührung“. Dann **läuft das Antasten von selbst los**, du
  musst nicht neu starten. Kommt nichts, erscheint eine Meldung (Batterie, Sichtverbindung zum
  Empfänger prüfen) und das Antasten startet nicht.
- **Tastsystem eingewechselt:** Sobald das Tastsystem in der Spindel ist (nach dem Werkzeugwechsel),
  schaltet Cyclo den Funktaster gleich ein.
- **Fehler / Batterie:** Ein Fehler-Eingang sperrt das Antasten, der Batterie-Eingang gibt nur einen
  Hinweis.

Nach dem letzten Antasten bleibt der Taster `PROBE_OFF_DELAY` Sekunden an und wird dann wieder
ausgeschaltet – sofort, sobald das Tastsystem aus der Spindel ist. Ausgeschaltet wird nur, was Cyclo
selbst eingeschaltet hat. Auf der Seite *Antasten* zeigt eine Zeile den Zustand (● bereit / ○ aus).

Das automatische Einschalten lässt sich unter *Einstellungen → Bedienung* abschalten („Funktaster vor
dem Antasten prüfen und automatisch einschalten“, Standard **ein**); dann prüft Cyclo nur und
meldet einen ausgeschalteten Taster. Wer einen kabelgebundenen Taster hat, trägt einfach nichts ein.

Einträge in der INI, Abschnitt `[CYCLO]` (alle optional; `!` vor einem Namen kehrt den Eingang um):

| Eintrag | Bedeutung |
|---|---|
| `PROBE_READY_PIN` | HAL-Pin oder -Signal „Taster an/bereit“ vom Empfänger |
| `PROBE_ON_PIN` | zum Einschalten: ein Schalter-Ausgang einer Status-Seite (z. B. `cyclo.maschine.taster-ein`) oder ein HAL-Signal ohne anderen Schreiber; Cyclo setzt ihn auf 1 bzw. 0 |
| `PROBE_ON_MDI` / `PROBE_OFF_MDI` | statt bzw. zusätzlich: MDI-Befehle zum Ein-/Ausschalten, z. B. `M64 P2` / `M65 P2` (mehrere mit `;`) |
| `PROBE_BATTERY_PIN` | Batterie schwach (nur Hinweis) |
| `PROBE_ERROR_PIN` | Fehler am Taster/Empfänger (sperrt das Antasten) |
| `PROBE_INPUT_PIN` | Tasteingang für die Prüfung „schon ausgelöst“, Standard `motion.probe-input` |
| `PROBE_ON_TIMEOUT` | Sekunden bis „bereit“ und freiem Tasteingang, Standard 8 |
| `PROBE_ON_SETTLE` | nach „bereit“ so lange warten, bevor angetastet wird, Standard 1 |
| `PROBE_ON_WAIT` | ohne Bereit-Eingang: so lange nach dem Einschalten warten, Standard 1 |
| `PROBE_OFF_DELAY` | Sekunden bis zum Ausschalten nach dem letzten Antasten, Standard 60; 0 = sofort, −1 = nie |

Beispiel Mikron (Funktaster, Versorgung über EL2008 dout-2):

    PROBE_ON_PIN = cyclo.maschine.taster-ein
    PROBE_READY_PIN = probe-messstatus
    PROBE_OFF_DELAY = 120

### Lage Spannmittel antasten

Misst, wo der Schraubstock auf dem Tisch steht, und trägt das als Aufspannung unter
[Tabellen → Spannmittel](06_tabellen.md#spannmittel) ein. Simulation und Kollisionsprüfung rechnen dann
mit der echten Lage. Der Bezugspunkt bleibt unverändert. Gemessen wird das Spannmittel, das dort
aufgespannt ist; steht nur eins in der Tabelle, dieses.

1. Schraubstock etwas öffnen. Taster zwischen die Backen fahren: einige Millimeter vor die
   Spannfläche des festen Backens, unter seine Oberkante und über den Grundkörper. Quer möglichst in
   die Mitte des Backens.
2. Methode *Lage Spannmittel* wählen, *Antastrichtung* zur Spannfläche hin (X±, Y±).
3. *Abstand der Punkte*: so weit fährt der Taster für den zweiten Punkt entlang der Spannfläche
   (Vorzeichen = Richtung). Daraus kommt die Drehung. Der Abstand muss auf den Backen passen.
4. *Mitte quer*: **Startposition** nimmt die Startposition als Mitte. **Backenseiten antasten** fährt
   über den festen Backen hoch (Höhe aus dem Backensatz + *Sicherheitsabstand*) und tastet beide
   Stirnseiten an. Das ist genauer und vergleicht nebenbei die Backenbreite mit dem Backensatz.
5. *Antasten starten*. Ablauf: 1. Punkt auf der Spannfläche, 2. Punkt um den Abstand versetzt,
   Oberkante Grundkörper (Z−) an der Startposition, wahlweise die beiden Seiten. Danach steht der
   Taster wieder an der Startposition.
6. *Spannmittellage setzen* trägt Ursprung (Spannfläche, Mitte, Oberkante Grundkörper =
   Auflage) und Drehung ein und speichert `spannmittel.json`.

Die Lage wird über den aktiven Bezugspunkt in Maschinenkoordinaten umgerechnet, eine Grunddrehung ist
berücksichtigt, ein G92-Versatz nicht.

Einstellungen (INI, Abschnitt `[CYCLO]`):

| Eintrag | Standard | Bedeutung |
|---|---|---|
| `PROBE_TOOL` | 99 | Werkzeugnummer des Tastsystems |
| `PROBE_FEED` | 100 | Antastvorschub mm/min |
| `PROBE_FAST` | 1000 | Positioniervorschub mm/min |
| `PROBE_SEARCH` | 20 | maximaler Antastweg mm |
| `PROBE_RETRACT` | 2 | Rückzug mm |

## AMC – Automated Machine Calibration (Kalibrieraufbau und Kinematik)

![AMC](bilder/kalibrieren.png)

Reiter **AMC** (letzter Reiter im Handbetrieb).

Ausmessen der Maschinenkinematik an einer Messkugel – bei einem Schwenkkopf B die Pivot-Länge
(Spindelnase bis B-Drehachse) und der B-Nullpunkt. Der Kalibrieraufbau besteht aus einem Alu-Klotz
mit Planfläche und einer Messkugel auf Stiel; er erscheint in der Maschinenansicht der Simulation
(vor dem Einmessen mittig auf dem Tisch). Die Schritte links arbeiten der Reihe nach ab, erledigte
Schritte bekommen ein ✓. Alles wird in `kalibrieraufbau.json` neben der Werkzeugdatenbank gespeichert.

1. **Aufbau beschreiben:** Klotz X/Y/Z, Planfläche (Lage und Größe auf dem Klotz), Abfräsen um,
   Kugeldurchmesser (vom Kalibrierschein), Kugelmitte über der Klotzecke X−/Y−/Oberkante, Stiel.
   Die Seite warnt, wenn Kugel oder Stiel in der Planfläche stehen.
2. **Aufbau einmessen:** Ecke X−/Y− und Oberkante antasten, dann *Bezugspunkt auf Klotzecke setzen*.
3. **Planfläche fräsen:** Kalibrierfräser wählen (vermessen, aus der Werkzeugverwaltung), S/F kommen
   aus den Schnittdaten für Alu. Das Programm `KALIBRIERUNG_PLANEN.h` (Zyklus 233) wird erzeugt und im
   Programmlauf gewählt. Nach dem Fräsen *Fläche ist gefräst* – ihre Höhe ist damit genau bekannt.
4. **Tasterlänge:** Taster über die gefräste Fläche, *Länge messen*, *Kalibrierung speichern* – L des
   Tasters in der Werkzeugverwaltung wird korrigiert.
5. **Taster an der Kugel:** Taster mittig über die Kugel, *Kugel antasten* (oben, vier Punkte am
   Äquator, oben nachmessen). Ergebnis: Kugelmitte und wirksamer Tasterradius; *Tasterradius
   speichern* und einmal wiederholen.
6. **Kinematik:** Die Kugel wird bei mehreren B-Winkeln mit TCP gemessen.
   *Automatisch messen:* B-Winkel eintragen (B=0 wird immer mitgemessen), Sicherheitsabstand zum
   Schwenken und Anfahrhöhe über der Kugel. Je Winkel fährt die Steuerung mit TCP (M128) auf den
   Sicherheitsabstand hoch, schwenkt B, positioniert über die Kugelmitte aus Schritt 5, senkt mit
   Kollisionsüberwachung (G38.3) auf die Anfahrhöhe ab und tastet die Kugel an; am Ende zurück auf B0
   und TCP aus (M129). Winkel außerhalb des Verfahrbereichs werden abgelehnt. *Abbrechen* oder
   NC-Stopp beenden den Ablauf sofort.
   *Von Hand:* TCP ein, B schwenken, Taster über die Kugel, *Kugel bei aktuellem B messen*.
   *Auswerten* (beim automatischen Ablauf sofort) zeigt die richtige Pivot-Länge, den Fehler des
   B-Nullpunkts, den Restfehler und die Wanderung in Y.

Die Werte werden derzeit angezeigt und im Protokoll gespeichert; eintragen in HAL (Pivot-Länge) bzw.
INI (`HOME_OFFSET` der B-Achse) von Hand. Bei großen B-Winkeln darauf achten, dass der Tasterschaft
die Kugel nicht berührt.

## MDI

MDI führt einzelne Sätze aus, wahlweise in **Dialog** oder direkt in **LinuxCNC-G-Code** –
Umschalter *Dialog | G-Code* in der Funktionsleiste.

![MDI Dialog](bilder/mdi_dialog.png)

**Dialog:** Das MDI-Programm `$mdi.h` wird wie im Programmieren bearbeitet (Funktionstasten,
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
