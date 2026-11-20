# Programmieren

[← Inhalt](README.md)

![Programmieren mit Formular und Simulation](bilder/programmieren.png)

Die Betriebsart **Programmieren** zeigt je geöffnetem Programm einen Reiter. Standard-Aufteilung:
links das **Programm**, in der Mitte **Formular** und **Simulation**, ein- und ausblendbar die
Bildschirm-**Tastatur**.

Funktionsleiste: *Hinzufügen* (neues Programm), *Öffnen…*, *Speichern*, *Schließen*,
*NC-Funktion einfügen*, *Programm-Test* ([Simulation abspielen](03_simulation.md#programm-test-simulation-abspielen)), *Tastatur*, *Formular*,
*CAD-Modell* (nur mit SolidCraft, siehe [unten](#cad-modell-step)), *Satznummern neu*, *Im Programmlauf wählen*.

Programme werden beim Tippen laufend übersetzt (kurz nach der letzten Eingabe). Fehler stehen rot
markiert im Editor und in der Liste unter dem Programm – ein Klick springt zur Zeile. Ein Programm
mit Fehlern lässt sich nicht starten.

## Dialog-Editor (Eingabe mit Dialogfragen)

Der Schalter **Dialog-Editor** im Kopf des Programms schaltet zwischen

* **Ein** – Eingabe über Funktionstasten mit Dialog, wie an der Steuerung. Der Text ist schreibgeschützt,
  Pfeiltasten bewegen den Cursor satzweise.
* **Aus** – freier Texteditor (Kopieren, Einfügen, beliebig tippen). Während des Tippens wird nur das
  Rohteil (BLK FORM) in der Simulation nachgeführt; Übersetzung, Bahn und Simulation werden erst beim
  Wiedereinschalten des Dialog-Editors neu berechnet. Bis dahin steht im Kopf der gelbe Knopf
  **Neu berechnen**, mit dem man das jederzeit auslösen kann. Vor NC-Start wird immer neu berechnet.
  Wer lieber sofort neu rechnen lässt: *Einstellungen → Bedienung*.

![Dialog für einen L-Satz](bilder/dialog_l.png)

Mit eingeschaltetem Dialog-Editor:

1. Eine **Funktionstaste** (z. B. `L`) beginnt einen neuen Satz **unter** der Cursorzeile; die
   Satznummern danach werden nachgezogen.
2. Die **Dialogzeile** über dem Programm fragt die Werte nacheinander ab (bei `L`: Koordinaten →
   Radiuskorrektur → Vorschub → Zusatzfunktion M). Unter der Frage stehen die möglichen Antworten
   als Schaltflächen (z. B. *RL · RR · R0*).
3. **ENT** (Enter) übernimmt den Wert und geht zur nächsten Frage. Leer gelassen gilt die Vorgabe
   der Frage (z. B. `R0`, `FMAX`).
4. **NO ENT** (Umschalt+Enter) lässt den Wert weg.
5. **END** (Ende-Taste) schließt den Satz ab und ergänzt fehlende Vorgaben. Innerhalb einer Kontur
   mit RL/RR bleiben Radiuskorrektur und Vorschub modal stehen und werden nicht neu geschrieben.
6. **Esc** bricht den Dialog ab (ein neu begonnener Satz wird wieder entfernt).

**Enter auf einem vorhandenen Satz** öffnet ihn zum Ändern – wieder Wert für Wert. **Entf** (DEL)
löscht den Satz unter dem Cursor. **Strg+Z** macht Änderungen rückgängig.

### Tastenbelegung (PC-Tastatur)

| Funktion | Taste | Funktion | Taste |
|---|---|---|---|
| L Gerade | `L` | TOOL CALL | `Umschalt+T` |
| C Kreis | `C` | TOOL DEF | `Umschalt+D` |
| CC Kreismittelpunkt | `K` | CYCL DEF | `Umschalt+Z` |
| CR Kreis mit Radius | `R` | CYCL CALL | `Umschalt+C` |
| CT tangentialer Kreis | `T` | LBL SET / LBL CALL | `Umschalt+L` / `Umschalt+K` |
| RND Rundung | `N` | STOP | `Umschalt+S` |
| CHF Fase | `F` | SPEC FCT / PGM CALL | `Umschalt+X` / `Umschalt+P` |
| APPR/DEP | `A` | TOUCH PROBE | `Umschalt+B` |
| FK | `Umschalt+F` | GOTO | `G` |
| ENT / NO ENT | `Enter` / `Umschalt+Enter` | END / DEL | `Ende` / `Entf` |

Die Belegung lässt sich in der INI ändern (`[CYCLO_KEYS]`, siehe [Einrichten](09_einrichten.md)).
Dieselben Funktionen lösen die Bildschirm-Tastatur und später die Matrixtastatur aus.

### Bildschirm-Tastatur

![Bildschirm-Tastatur](bilder/tastatur.png)

*Tastatur* in der Funktionsleiste blendet das Tastenfeld im Aufbau des Bedienfelds ein:
Bahnfunktionen, Programmfunktionen, Dialogtasten und weitere. Neben jeder Taste steht die
zugehörige PC-Taste.

## Gliederung

Links neben dem Programm zeigt die **Gliederung** die Werkzeugaufrufe (`TOOL CALL`), Zyklen
(`CYCL DEF`), Labels (`LBL`), Gliederungssätze (`* - Text`) sowie Programmanfang und -ende – jeweils mit
Satznummer. Ein Klick springt im Programm zu diesem Satz. Der Eintrag, in dessen Abschnitt der Cursor steht
(im Programmlauf: der laufende Satz), ist markiert. **Gliederung** im Kopf des Programmfensters blendet sie
aus und ein; die Breite lässt sich an der Trennlinie ziehen. Bei G-Code-Dateien erscheinen
Unterprogramme (`o<…> sub`), Werkzeugwechsel (`T… M6`), Kommentare der Form `(* Text)` und `M30`.

**Reihenfolge ändern.** Einen Eintrag in der Gliederung mit der Maus an eine andere Stelle ziehen,
mit **Strg+↑/↓** (oder Alt+↑/↓) verschieben oder über das Kontextmenü *Nach oben/unten verschieben*.
Verschoben wird immer der ganze Abschnitt bis zum nächsten Eintrag: der Zyklus mit seinen Q-Parametern,
`PATTERN DEF`, `CYCL CALL` bzw. `M99` und den Verfahrsätzen danach, dazu die direkt davor stehenden
`;`-Kommentare (z. B. die Markierung aus dem CAD-Modell). Konturzyklen 14 und 20 bleiben mit dem
folgenden Zyklus (z. B. 22) zusammen. Programmkopf (`BEGIN PGM`, `BLK FORM`), `END PGM` und Sätze mit
`M2`/`M30` bleiben fest; Labels hinter `M30` lassen sich nur untereinander tauschen. Die Satznummern
werden neu vergeben, **Rückgängig** stellt die alte Reihenfolge in einem Schritt wieder her. Gilt für
Dialogprogramme, nicht für G-Code-Dateien.

## NC-Funktion einfügen

![NC-Funktion einfügen](bilder/nc_einfuegen.png)

*NC-Funktion einfügen* (oder die Tasten CYCL DEF, SPEC FCT …) öffnet die Auswahl aller Funktionen:

* links **Suchergebnis, Favoriten, Letzte Funktionen, Alle Funktionen**, daneben die Gruppen
  (Zyklen nach Kapiteln, Bahnfunktionen, Sonderfunktionen …),
* oben die **Suche** – Nummer oder Wort, z. B. `251` oder `tasche`,
* rechts die Vorschau mit Hilfsbild,
* *Favorit* merkt die Funktion, *Einfügen* setzt den Satz unter den Cursor.

Ein eingefügter Zyklus öffnet sofort das Formular.

## Werkzeugauswahl

![Werkzeugauswahl](bilder/werkzeugauswahl.png)

Steht der Cursor auf einem `TOOL CALL` oder `TOOL DEF` (auch während der Dialogfrage
„Werkzeug-Nummer / Name?“), zeigt die rechte Seite statt des Zyklus-Formulars die Werkzeuge aus der
Werkzeugverwaltung: suchen (Nummer, Name, Kommentar), nach Typ filtern, *nur im Magazin* zeigt nur
Werkzeuge mit Platz. Das Werkzeug im Satz ist vorgewählt; darunter stehen seine Daten.

Doppelklick oder *Werkzeug übernehmen* trägt die Nummer in den Satz ein – im laufenden Dialog als
Eingabe, danach geht es mit der nächsten Frage weiter. Grau = steht auf keinem Platz (Programm kann so
nicht laufen), rot = gesperrt.

Steht im Programm vorher ein `WMAT "Werkstoff"`, schlägt die Auswahl dazu Drehzahl und Vorschub
vor (siehe [Schnittdaten](06_tabellen.md#schnittdaten)); sie werden beim Übernehmen mit eingetragen.

## Zyklus-Formular

Steht der Cursor auf einem `CYCL DEF`, zeigt der Arbeitsbereich **Formular** alle Parameter des
Zyklus, gruppiert (*Geometrie, Standard, Erweitert, Sicherheit*). Zum gewählten Parameter stehen
oben Dialogfrage, Eingabebereich, Auswahlwerte und ein **Hilfsbild**, in dem das zugehörige Maß
orange hervorgehoben ist.

| Taste | Wirkung |
|---|---|
| ↑ / ↓ | Parameter wählen |
| Enter | Wert bearbeiten; nach der Eingabe weiter zum nächsten Parameter |
| Strg+Enter | **Bestätigen** – Werte prüfen und den Satz schließen |
| Bild↑ / Bild↓ | gleicher Parameter im vorherigen / nächsten Zyklus des Programms |

Werte gehen sofort in den NC-Satz. Ungültige oder fehlende Werte (Bereich verletzt, Pflichtwert leer)
werden rot markiert; *Bestätigen* nennt den ersten Fehler. *Verwerfen* stellt den Satz wie vor dem
Bearbeiten her (ein gerade eingefügter Zyklus wird entfernt), *Zeile löschen* entfernt ihn.
Auswahlparameter (z. B. Fräsart) haben eine Liste.

Steht nur die Kopfzeile `CYCL DEF 200 BOHREN` im Programm, ergänzt das Formular alle Parameter.

Beschreibung aller Zyklen: [Zyklen](07_zyklen.md).

## CAD-Modell (STEP)

![CAD-Modell: Lage aufgeklappt, Bohrungen und Rechtecktasche übernommen, Außenkontur gewählt](bilder/cad_modell.png)

Optional: Ist **SolidCraft** installiert und in den Einstellungen (Reiter **CAD**) der Pfad zu
`solidcraft-cli` eingetragen, zeigt die Funktionsleiste *CAD-Modell*. Der Arbeitsbereich lädt
STEP- oder IGES-Dateien (*Öffnen…*), zeigt das Teil in Programmkoordinaten und übernimmt angeklickte
Geometrie mit Lage, Maßen und Tiefe als Zyklus ins Programm. Ohne SolidCraft bleibt alles wie bisher.

SolidCraft wird nur als Programm aufgerufen: Es liest die Datei und gibt das Netz mit den
Flächennummern sowie die Art jeder Fläche (Ebene, Zylinder mit Achse und Radius) zurück. Erkennen
und Programmieren macht Cyclo selbst. Eine einmal geladene Datei wird zwischengespeichert und öffnet
beim nächsten Mal sofort.

**Ablauf in Kürze.**

1. *CAD-Modell* in der Funktionsleiste einblenden, *Öffnen…* und die STEP-Datei wählen.
2. *Lage* aufklappen (Zeile oben rechts „Lage: …“) und das Werkstück-Koordinatensystem einstellen:
   Ausrichtung (welche Seite oben liegt) und Ursprung (wo der Nullpunkt sitzt).
3. *Rohteil aus Modell…* – Quader, Zylinder oder Rohr um das Teil legen (schreibt `BLK FORM`).
4. Optional: Ursprung auf *Punkt auf Rohteilrahmen* stellen.
5. Geometrie im Modell oder in der Liste anklicken, Zyklus wählen, *Ins Programm*. Ist noch kein
   Programm offen, wird eines angelegt (siehe unten).
6. Reihenfolge der Bearbeitungen bei Bedarf in der [Gliederung](#gliederung) verschieben, Werte im
   Formular anpassen, speichern.

**Werkstück-Koordinatensystem (Lage).** Damit Bohrungen, Taschen und Planflächen richtig erkannt
werden, muss die Werkzeugachse des Programms (+Z) zum Teil passen – auch wenn das Modell in der
CAD-Datei anders liegt. Die Einstellungen stehen im Bereich *Lage*, der sich mit einem Klick auf die
Zeile „Lage: …“ auf- und zuklappt; die Zeile selbst zeigt die aktuelle Lage in Kurzform. Ist wenig
Platz, rollt der Bereich, die Geometrieliste darunter bleibt sichtbar. Jede Änderung wirkt sofort:
Modell, Nullpunkt-Symbol und erkannte Geometrie werden neu berechnet.

* *Ausrichtung*
  * *Modellausrichtung* – *Werkzeugachse* wählt, welche Modellachse nach oben zeigt.
  * *Z-Achse/-Ebene und X-Achse* – bei *Z-Achse* auf *Auswählen* drücken und eine Fläche im Modell
    anklicken: bei einer Ebene wird ihre Normale die Z-Achse (die angeklickte Fläche zeigt also nach
    oben zur Spindel), bei einer Bohrung oder einem Zylinder die Achse. Ebenso optional die *X-Achse*
    (Ebene: Normale, Zylinder: Achse); ohne Auswahl wird die X-Achse des Modells genommen (senkrecht
    zu Z gestellt). *umkehren* dreht die jeweilige Achse um.
  * *Z-Achse/-Ebene und Y-Achse* und *X- und Y-Achse* entsprechend.
* *Drehung um Z* dreht das Teil danach auf dem Tisch in 90°-Schritten.
* *Ursprung*
  * *Punkt auf Modellrahmen* – einer der 27 Punkte des Begrenzungsquaders: je Achse links/Mitte/rechts,
    vorne/Mitte/hinten, unten/Mitte/oben (Standard: links vorne oben).
  * *Punkt auf Rohteilrahmen* – derselbe Punkt auf dem Rohteil (BLK FORM). Modell und BLK FORM werden
    gemeinsam verschoben, sodass dieser Punkt der Nullpunkt wird. Reihenfolge daher: Ausrichtung,
    dann *Rohteil aus Modell…*, dann Ursprung auf dem Rohteil.
  * *Ausgewählter Punkt* – *Auswählen* und ins Modell klicken: auf einer Bohrung wird die Mitte am
    oberen Ende genommen, sonst der nächste Eckpunkt der Fläche (bis 12 Pixel) oder der Klickpunkt.
  * *Modellursprung* – der Nullpunkt der CAD-Datei.
* *liegt bei* verschiebt den Ursprung zusätzlich.

Die Lage steht im Programmkopf in der Zeile `; CAD-MODELL …` und wird beim Öffnen wiederhergestellt.
Oben im Kopf wählen *ISO*, *Oben*, *Vorne* und *Seite* die Standardansichten wie in der Simulation.

**Ansicht drehen.** Mit gedrückter linker Taste ziehen dreht das Modell frei in jede Richtung, auch
über Kopf, und zwar um den Punkt des Modells unter dem Cursor (neben dem Modell um die Modellmitte).
Das Mausrad zoomt zum Cursor, die rechte oder mittlere Taste verschiebt. Unter *Einstellungen → CAD*
lassen sich *Umkreisen um* (Unter dem Cursor / Modellmitte) und *Drehstil* (Frei / Drehteller, Z bleibt
oben) umstellen.

**Rohteil aus Modell.** *Rohteil aus Modell…* (unten im Bereich *Lage*) öffnet einen Dialog mit Vorschau im Modell:

* *Relative Quadergröße* – Begrenzungsquader des Teils plus Aufmaß: kein Aufmaß, seitlich (X/Y)
  und oben/unten getrennt, oder jede der sechs Seiten einzeln.
* *Quader mit fester Größe* – Breite, Tiefe und Höhe des vorhandenen Rohmaterials; je Achse
  liegt das Rohteil bündig links/vorne/unten, mittig, bündig rechts/hinten/oben oder zum Nullpunkt
  (in Z: Oberkante), jeweils mit Versatz. Ragt das Teil heraus, warnt der Dialog.
* *Aufrunden auf* – Rohteilgröße auf 0,5/1/5/10 mm aufrunden; in X/Y je zur Hälfte auf beide Seiten,
  in Z nach unten, damit die Oberkante bleibt.
* *Relative Zylindergröße* / *Zylinder mit fester Größe* – rundes Rohteil mit Achse Z (stehend) oder
  X/Y (liegend). Relativ: kleinster Zylinder um das Teil plus radialem Aufmaß und Aufmaß an beiden
  Enden; fest: Durchmesser und Länge, entlang der Achse bündig oben/hinten, mittig oder unten/vorne
  mit Versatz.
* *Rohr mit relativer / fester Größe* – wie Zylinder, zusätzlich mit Innendurchmesser.
  Ergebnis ist ein Satz `BLK FORM CYLINDER …`. Die Simulation zeigt das Rohr stehend mit Bohrung;
  bei liegendem Rohr ist die Bohrung im Höhenfeld nicht darstellbar (nur die gewölbte Oberseite).

Mit *BLK FORM setzen* werden vorhandene `BLK FORM`-Sätze im Programm ersetzt (sonst hinter
`BEGIN PGM` eingefügt). Die Einstellungen bleiben für das nächste Mal gespeichert.

**Anklicken.** Ein Klick auf eine Fläche wählt die passende Geometrie (Auswahl *Automatisch*,
*Bohrung*, *Tasche*, *Planfläche* oder *Kontur*); mit Umschalt kommen weitere Bohrungen dazu. Die
Liste rechts zeigt alles Erkannte (*Bohrungen* nach Durchmesser, *Taschen*, *Planflächen / Absätze*,
*Außenkontur*, *Im Programm übernommen*), ein Klick dort wählt ebenfalls. Den Zyklus wählt der Knopf links
neben *Ins Programm*: er öffnet ein Menü (Taschen, Bohren und Gewinde getrennt), das immer ganz auf
den Bildschirm passt.

| Geometrie | wird zu |
|---|---|
| Bohrung (Wand anklicken) | Bohr- oder Gewindezyklus (200, 201, 203, 205, 208, 240, 207, 209, 262) mit `PATTERN DEF` und `CYCL CALL PAT`. Tiefe Q201 bis zum tiefsten Punkt der Bohrung (mit Bohrspitze), Oberfläche Q203, bei 208/262 der Durchmesser. Gewindezyklen bei Durchmessern eines Regelgewindes (Nenn- oder Kernloch-Ø) mit Steigung. *Alle gleichen Ø* wählt alle Bohrungen dieses Durchmessers mit (abwählbar); unterschiedliche Höhen oder Tiefen bekommen je einen eigenen Zyklus. Gleichmäßig auf einem Kreis verteilte Bohrungen werden `CIRC`, sonst `POS` (höchstens 9 je `PATTERN DEF`). Bohrungen über Ø12 werden zusätzlich (und zuerst) als *252 Kreistasche* angeboten: Q223 = Durchmesser, Tiefe bis zum Ende des zylindrischen Teils (bei Durchgangsbohrungen ohne Überlauf, Q201 bei Bedarf vergrößern). |
| Tasche (Boden oder Wand anklicken) | Rechteck mit Eckenradius, auch gedreht → **251**; Kreis → **252**; Nut → **253**; jede andere Form (und mit Inseln) → SL-Kontur **14/20/22** mit `LBL`-Konturen. Lage, Länge, Breite, Drehung, Tiefe und Oberfläche aus dem Modell. |
| Planfläche / Absatz | **232** Planen: Startpunkt und Größe aus dem Umriss, Ende Z = Höhe der Fläche, Start Z = Rohteil-Oberseite (`BLK FORM`). |
| Kontur (waagrechte Fläche oder Wand) | `LBL` mit L/CC/C; innen als SL-Tasche, außen (z. B. Zapfen) als Konturzug **25**. |
| Außenkontur (Außenwand anklicken oder in der Liste) | Umriss der Unterseite des Teils als Konturzug **25** (RR, gegen den Uhrzeiger), Q5 = Oberkante, Q1 = ganze Höhe des Teils. |

Ist noch kein Programm offen, legt *Ins Programm* (oder *Rohteil aus Modell…*) automatisch ein Dialogprogramm im Programmordner an, benannt nach der CAD-Datei (`Halter.step` → `Halter.h`, ist der Name belegt: `Halter_2.h` …; Leerzeichen werden zu `_`), mit dem Begrenzungsquader des Modells als `BLK FORM`. Es lässt sich dann normal speichern.

Eingefügt wird hinter dem Satz unter dem Cursor; Konturen (`LBL`) kommen ans Programmende vor
`END PGM` (fehlt `M30`, wird es davor ergänzt). Vorschübe, Zustellungen und Sicherheitsabstände
stehen auf den Vorgaben – im Formular anpassen.

**Markierung.** Vor jeder übernommenen Bearbeitung steht eine Kommentarzeile `; CAD … #kennung`,
im Programmkopf `; CAD-MODELL "datei.step" …` mit Datei, Lage und Prüfsumme. Steht der Cursor auf
einem solchen Zyklus, zeigt das Formular *◆ Aus CAD-Modell* und die Flächen sind im Modell grün.
Öffnet man das Programm wieder, lädt *CAD-Modell* die Datei mit derselben Lage. Wurde das Modell
inzwischen geändert, meldet Cyclo das; in der Liste *Im Programm übernommen* sind Bearbeitungen,
deren Geometrie es so nicht mehr gibt, mit ⚠ markiert.

Zum Ausprobieren: `examples/cad/TESTTEIL.step` (Taschen, Nut, Absatz, Bohrungen).

Grenzen derzeit: Bearbeitung nur von oben (Werkzeugachse Z, ohne `PLANE`) – für eine andere Seite
das Koordinatensystem neu ausrichten und ein eigenes Programm anlegen; Achsen und Punkte werden über
Flächen gewählt, nicht über Kanten; Taschen mit Bodenrundung werden als Kontur am Boden übernommen;
Gewinde im Modell (nur kosmetisch) werden über den Durchmesser erkannt; die Außenkontur ist der
Umriss der Unterseite.

## G-Code-Ansicht

![G-Code-Ansicht](bilder/gcode_ansicht.png)

Der Schalter **G-Code** im Kopf des Programms zeigt den erzeugten LinuxCNC-G-Code (nur lesen). Die
G-Code-Zeilen des Dialogsatzes unter dem Cursor sind hinterlegt; ein Klick auf eine G-Code-Zeile setzt
den Dialog-Cursor auf den zugehörigen Satz. Im Programm-Test und im Programmlauf zeigt ein grüner
Balken auch hier die gerade ausgeführte Zeile.
Zyklen erscheinen dort als eingebettete Unterprogramme. `.ngc`-Dateien öffnet *Programmieren*
direkt als G-Code-Editor mit derselben Simulation.

## Beispiele

Im Ordner `examples`:

| Programm | Inhalt |
|---|---|
| `BOHREN_200.h` | Bohren, Kontur mit RND/CHF, LBL-Wiederholung |
| `ZYKLEN_BOHREN.h`, `ZYKLEN_GEWINDE.h` | Bohr- und Gewindezyklen, Muster |
| `ZYKLEN_TASCHEN.h`, `ZYKLEN_NUT_VIELECK.h` | Taschen, Zapfen, Nuten, Planfräsen |
| `SL_KONTUR.h`, `ZYKLEN_KONTURNUT.h` | SL-Konturen, Konturzug, Wirbelfräsen |
| `KONTURTASCHEN.h` | Konturtaschen mit Figuren und Begrenzung |
| `ZYKLEN_SPIEGELN.h` | Spiegeln und Maßfaktor |
| `GRAVIEREN.h` | Gravieren gerade und auf Kreisbogen |
| `4ACHS_PLANE.h`, `4ACHS_SCHWENKEN.h` | geschwenkte Ebene mit B-Kopf |
