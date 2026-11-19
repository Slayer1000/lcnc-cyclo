# LCNC-Cyclo – offene Punkte

Stand: 19.11.2026. Erledigtes wird gestrichen bzw. ins Changelog übernommen.

## An der Maschine (Mikron VCE 1000)

### 1. Kinematik xyzbh-kins testen
Die Konfiguration ist umgestellt (`maschinen/Mikron`, siehe `CYCLO.md`), getestet wird an der
Maschine. Sicherungen der alten 5axiskins-Konfiguration liegen als `*.5axiskins` daneben.

- [ ] LinuxCNC startet ohne HAL-Fehler (vorher Gelenk 4/5 = C/W, jetzt 4 Gelenke)
- [ ] Referenzieren X/Y/Z/B wie bisher
- [ ] Seite *Maschine*: Kinematik zeigt nach dem Start „TCP aus“, Gelenke X Y Z B
- [ ] `M428` → TCP ein, `M429` → TCP aus (Anzeige und `kinstype.is-1`)
- [ ] **B-Drehsinn:** Werkzeug eingewechselt, Spitze auf einen Punkt (Messuhr/Papier), TCP ein,
      B langsam schwenken – die Spitze muss stehen bleiben. Weicht sie aus, in `Mikron.hal`
      `setp xyzbh-kins.b-direction -1` setzen und wiederholen.
- [ ] Werkzeugwechsel mit anderer Länge: TCP bleibt richtig (Werkzeuglänge kommt aus `motion.tooloffset.z`)
- [ ] Beispiel `4ACHS_PLANE.h` in der Luft fahren
- [ ] Wenn etwas nicht passt: `*.5axiskins` zurückkopieren (siehe `CYCLO.md`)

### 2. AMC-Ergebnisse automatisch eintragen (nach 1.)
Die Kalibrierung misst bisher nur und zeigt Pivot-Länge, B-Nullpunkt-Fehler und Restfehler an.
Geplant: Knopf „Übernehmen“ schreibt die Pivot-Länge (`setp xyzbh-kins.pivot-length` in
`Mikron.hal`) und den B-Nullpunkt (`[JOINT_3] HOME_OFFSET` in der INI), jeweils mit Sicherung
der alten Datei und Anzeige der Änderung vorher.

### 3. Auf echter Hardware testen
- [ ] Antasten: Kante, Ecke, Bohrung/Zapfen, Nut/Steg, Rechteck, Drehung, Taster kalibrieren
- [ ] Werkzeugvermessung: Zoller-Messung im Ordner `Werkzeugvermessung`, Auslösen über `M100`
- [ ] AMC-Messablauf an der Messkugel (alle B-Winkel)
- [ ] Bezugspunkt Z setzen ohne aktive Längenkorrektur (Cyclo schickt vorher `G43`)
- [ ] Einstellung „Werkzeuglänge im Handbetrieb automatisch einrechnen (G43)“
- [ ] Systemlast-Anzeige: RT-Kerne werden erkannt (`isolcpus`)
- [ ] Spindel-Knöpfe M3/M4/M5 leuchten passend, auch bei M3 aus dem Programm

### 4. Laufzeit messen
`python3 tools/make_perf_program.py` erzeugt `examples/PERF_GEHAEUSE.h` (19.000 Zeilen). Öffnen,
erneut öffnen, kleine Änderung – Zeiten notieren. Im Container: 1,4 s / 0,2 s / 1,5 s.
Ist die Änderung an der Maschine zu langsam, Programm an den TOOL CALLs aufteilen und nur ab dem
geänderten Abschnitt neu rechnen (Zustand je Abschnitt merken: modale Werte, Q-Parameter,
Nullpunktverschiebung/Spiegeln, Tracer-Zustand).

## Funktionen

### 5. SolidCraft als Option
SolidCraft parallel installieren (eigener Fork in eigenem Repo), Pfad in den Einstellungen
eintragen; erst dann werden die Funktionen eingeblendet: STEP-Import, Soll-Ist mit STEP-Modell,
genaue Kollisionsprüfung mit Netzen. Ohne SolidCraft bleibt alles wie jetzt.

**Als Nächstes dran:** STEP-Import über SolidCraft und Werkzeuge, mit denen die Geometrie des
Modells direkt in den Zyklen genutzt wird:
- [ ] STEP über SolidCraft importieren und in der Ansicht anzeigen (Lage zum Bezugspunkt einstellbar)
- [ ] **Taschen anklicken:** Tasche im Modell wählen → Zyklus (z. B. 251/252, bei Freiform SL-Kontur)
      wird mit Lage, Maßen, Tiefe und Eckenradius vorbelegt
- [ ] **Konturen übernehmen:** Kante/Fläche wählen → Dialog-Kontur (`LBL`) für SL-Zyklen bzw. 25
- [ ] **Bohrbilder:** Bohrung anklicken → Positionen als `PATTERN DEF` bzw. Punktetabelle;
      optional **alle Bohrungen gleichen Durchmessers automatisch mitwählen** (auf Wunsch, abwählbar),
      Durchmesser und Tiefe gehen in den Bohr-/Gewindezyklus
- [ ] Planflächen/Stufen: Höhe und Umriss für Planen (232) bzw. Absatz übernehmen
- [ ] Gewählte Geometrie im Zyklusformular sichtbar markieren; Änderung am Modell → Hinweis im Programm

### 6. Weitere Punkte aus dem TNC7-Abgleich
Nur Bedienideen übernehmen, keine Grafiken oder Texte des Herstellers.

**Q-Info (Programmlauf).** Fenster mit den aktuellen Werten der Q-Parameter (Q, QL, QR, QS) und
benannter Parameter während des Programmlaufs, filterbar nach Nummernbereich; Werte im
Einzelsatz/Halt änderbar. Quelle: Interpreter-Parameter von LinuxCNC (`#<…>`, `#1…#5399`), die
Zuordnung Q → `#` kommt vom Übersetzer.

**Korrekturtabellen (Programmlauf).** Werkzeugkorrekturen während des Laufs (DL/DR) und
Nullpunktkorrekturen ohne Programmabbruch ansehen und ändern – gehört zu „Halt bei M1 /
Überspringen / GOTO“, die schon fertig sind.

**Messen in der Simulation.** In der Ansicht zwei Punkte oder eine Kante anklicken und Abstand,
Koordinaten bzw. Winkel anzeigen (Werkzeugweg und Rohteil). Gehört zum Ansichtsmenü der
Simulation, das sonst fertig ist.

**Werkstück einrichten mit 3D-Modell (Manuell, „Antasten“).** 3D-Modell (STL, später STEP über
SolidCraft) laden und ungefähr auf dem Tisch platzieren. Dann mit den Achstasten an Flächen des
echten Werkstücks fahren, NC-Start nimmt den Punkt auf. Nach jedem Punkt passt Cyclo die Lage
des Modells an und zeigt je X/Y/Z/Drehung eine Ampel (rot = unbestimmt, orange = ungenau,
grün = bestimmt) und die geschätzte Abweichung je Tastpunkt. Zum Schluss „Aktiven Bezugspunkt
korrigieren“ (G54 und Grunddrehung).

**11 – Spannmittel einmessen.** Schraubstock, Spannpratzen oder Vorrichtung als Modell in die
Kollisionsprüfung aufnehmen und ihre Lage am Tisch antasten (ähnlich „Werkstück einrichten“).
Damit warnt die Simulation auch vor Kollisionen mit dem Spannmittel.

**12 – Grafisch programmieren.** Konturen in einer Skizze zeichnen (Linien, Bögen, Bemaßung,
Bedingungen wie tangential/parallel) und als Dialog-Kontur (L, CC, C, CR, RND, CHF) ins Programm
bzw. als Kontur-Unterprogramm für SL-Zyklen übernehmen; umgekehrt bestehende Konturen in der
Skizze öffnen.

**13 – Startmenü-Gruppen und kontextsensitive Hilfe.** Startseite mit gruppierten Kacheln
(Programmieren, Manuell, Tabellen, Einrichten …) statt einzelner Knöpfe. Die Hilfe soll aus jeder
Ansicht und jedem Dialogschritt direkt auf den passenden Abschnitt springen (zum Teil vorhanden:
Hilfe-Knopf öffnet die Seite zur aktuellen Anwendung).

**Ersatz für `hal_manualtoolchange`.** Handwerkzeugwechsel in der Cyclo-Oberfläche statt im
separaten LinuxCNC-Fenster: Meldung mit Werkzeugnummer, Name, Platz, Symbol und Länge/Radius,
Quittieren mit Knopf oder NC-Start (`iocontrol.0.tool-change` / `tool-changed`,
`tool-prep-number`). Optional: Hinweis, wenn das Werkzeug nicht vermessen ist.

### 6a. Später: MCP-Server – Dialogprogramm aus STEP-Modell (nach 5.)
Ein MCP-Server (Python, Paket `mcp`) gibt einer KI wie Claude Zugriff auf LCNC-Cyclo. Die KI plant
und schreibt das Dialogprogramm, die Simulation prüft es. Baut auf dem STEP-Import (5.) auf.

Werkzeuge des Servers:
- `step_laden` – Modell über SolidCraft einlesen
- `features_erkennen` – Bohrungen, Taschen, Stufen, Planflächen, Konturen als Liste (aus 5.)
- `werkzeuge_lesen` – Werkzeugtabelle und Schnittdaten-Presets
- `programm_schreiben` – Dialogprogramm mit den eigenen Zyklen
- `pruefen` – `dialog2ngc` + Simulation: Kollision, Endschalter, Eilgang im Material, Soll-Ist

Ablauf: Rohteil/Aufspannung festlegen → Programm schreiben → prüfen → korrigieren, bis die
Simulation sauber ist. Ergebnis ist ein normales Dialogprogramm, das der Bediener ansieht und
freigibt – nie direkt an die Maschine. Anfangen mit prismatischen Teilen von einer Seite
(Planen, Bohrbilder, Rechteck-/Kreistaschen), danach Konturen und mehrere Seiten mit PLANE.
Aufwand: Server und Anbindung wenige Tage; Feature-Erkennung und Zuverlässigkeit sind der
eigentliche Aufwand.

## Dokumentation

### 7. Hilfe auf Englisch
Oberfläche ist übersetzt, die Hilfeseiten (`doc/hilfe`) noch nicht. Ablage als `doc/help/en`,
Hilfe-Knopf wählt nach Sprache.

## Optional

### 8. xyzbh-kins an LinuxCNC weitergeben
Pull Request an LinuxCNC mit Manpage, Sim-Konfiguration (vismach), Test und englischen
Kommentaren. Geht nur mit ausdrücklicher Freigabe raus.

## Erledigt
- Höchstdrehzahl Mikron 12.000 1/min in `Mikron.ini` und `cyclo_MikronSIM.ini` (`[SPINDLE_0] MAX_FORWARD_VELOCITY`)

## Gestrichen
- Tester-Skript für Debian 12: Zielsystem ist Debian 13.
