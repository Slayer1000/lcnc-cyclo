# LCNC-Cyclo – offene Punkte

**Deutsch** · [English](TODO.en.md)

Stand: 22.11.2026. Erledigtes wird gestrichen bzw. ins Changelog übernommen.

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
STEP-Import über SolidCraft ist umgesetzt (Arbeitsbereich *CAD-Modell* in Programmieren, siehe
Erledigt). Offen:
- [ ] Test an echten Teilen (eigene STEP-Dateien, auch aus Fusion 360) und mit SolidCraft-Paket statt Eigenbau
- [ ] Bearbeitung aus anderen Richtungen: Werkzeugachse auf eine angeklickte Fläche → `PLANE` + Zyklus
- [ ] Taschen mit Bodenrundung/Fase: Wandkontur statt Bodenkontur, Eckenradius erkennen
- [ ] Soll-Ist-Vergleich mit dem STEP-Modell (statt STL) und genaue Kollisionsprüfung mit Netzen
- [x] Spannmittel als STEP für die Kollision (gehört zu 11 – Spannmittel einmessen)
- [ ] Gewinde aus dem Modell (kosmetische Gewinde aus STEP lesen, wenn SolidCraft sie liefert)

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

**11 – Spannmittel einmessen.** Spannmittel-Datenbank, Import (STEP mit Rollen, Backensätze),
Aufspannung mit Lage/Drehung/Unterlage, loser Backen am Rohteil und Kollision sind fertig
(Tabellen → Spannmittel, 22.11.2026). Offen:
- [x] Lage antasten: Antasten → *Lage Spannmittel* (Spannfläche fester Backen mit 2 Punkten für die Drehung,
      Oberkante Grundkörper, wahlweise beide Backenseiten für die Mitte) → *Spannmittellage setzen*
      (22.11.2026)
- [ ] Spannmittel auch in der Ansicht *Werkstück* zeigen und Werkzeug/Halter genau gegen die Netze prüfen
      (bisher Hüllquader der Körper)
- [ ] mehrere Spannmittel gleichzeitig (Pratzen, zwei Schraubstöcke)
- [ ] gekrümmte Flächen und Löcher in STEP genau (über SolidCraft)

**12 – Grafisch programmieren.** Konturen in einer Skizze zeichnen (Linien, Bögen, Bemaßung,
Bedingungen wie tangential/parallel) und als Dialog-Kontur (L, CC, C, CR, RND, CHF) ins Programm
bzw. als Kontur-Unterprogramm für SL-Zyklen übernehmen; umgekehrt bestehende Konturen in der
Skizze öffnen.

**13 – Startmenü-Gruppen und kontextsensitive Hilfe.** Startseite mit gruppierten Kacheln
(Programmieren, Manuell, Tabellen, Einrichten …) statt einzelner Knöpfe. Die Hilfe soll aus jeder
Ansicht und jedem Dialogschritt direkt auf den passenden Abschnitt springen (zum Teil vorhanden:
Hilfe-Knopf öffnet die Seite zur aktuellen Anwendung).

**Zyklus 2225 BESCHRIFTEN (LCNC-Cyclo-eigen).** Umgesetzt 22.12.2026. Zyklus 225 bleibt wie im Dialogformat; ein eigener
Zyklus übernimmt dessen Parameter und ergänzt, was beim Beschriften von Teilen Fehler spart (Anregung
aus dem LinuxCNC-Forum, 22.12.2026):
- [x] Textbreite und -höhe im Formular anzeigen, bevor der Zyklus läuft (Vorschau unter der Frage)
- [x] Zähler für Seriennummern: Platzhalter im Text (z. B. `{N:4}`), Startwert und Schrittweite; zählt erst
      nach fertig gelaufenem Zyklus weiter, nicht bei Abbruch oder Programmtest; Stand bleibt über Neustart erhalten
- [x] Datum/Uhrzeit als Platzhalter (z. B. `{JJMMTT}`, Kalenderwoche)
- [x] Fehler statt stiller Verkleinerung, wenn der Text nicht in die verfügbare Länge (Q574) passt (Q602 = 1: verkleinern mit Warnung)
- [x] Probetext „8888“ in der gewählten Zeichenhöhe (Q603 = 1), für Abstand und Lesbarkeit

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

### 6b. Werkzeugvermessung in der Maschine (Laser/Taster) und „L gerechnet“
Ist L nur aus Halterlänge + Auskragung gerechnet (`L_EST`, Werkzeugverwaltung unter *Halter*), nimmt
bisher nur das Voreinstellgerät (Zoller) oder ein von Hand eingetragenes L die Markierung weg. Die
Messung mit dem Tastsystem in der Maschine trägt die Länge als Korrektur auf das alte L ein, die
Markierung bleibt stehen. Mit Laservermessung an der Maschine:

- [ ] Messung in der Maschine (Laser oder Werkzeugtaster) setzt L absolut und löscht `L_EST`
- [ ] Ergebnis in Werkzeugdatenbank und LinuxCNC-Werkzeugtabelle zurückschreiben, mit Meldung
      „L gemessen: alt → neu“ (große Abweichung zur gerechneten Länge hervorheben)
- [ ] optional: Bruchkontrolle/Verschleiß über DL bei Lasermessung

## Dokumentation

### 7. Restliche Bilder der englischen Hilfe
`cad_modell.png` (braucht SolidCraft), `maschinenparameter.png` und `vorstart.png` erzeugt
`make_help.py` nicht; die englische Hilfe zeigt dafür noch die deutschen Bilder. Auf dem eigenen
Rechner bzw. an der Maschine mit englischer Oberfläche aufnehmen und nach `doc/help/en/bilder/`
legen (Verweise in `02_`/`09_` dann auf `bilder/…` ändern). `vorstart.png` zeigt außerdem noch den
alten Namen „Slayer 1000“ – deutsches Bild ebenfalls neu aufnehmen.

## Optional

### 8. xyzbh-kins an LinuxCNC weitergeben
Pull Request an LinuxCNC mit Manpage, Sim-Konfiguration (vismach), Test und englischen
Kommentaren. Eingereicht als [LinuxCNC PR #4995](https://github.com/LinuxCNC/linuxcnc/pull/4995)
aus dem Fork `Slayer1000/linuxcnc` (Branch `xyzbh-kins`); dort heißt der Drehrichtungs-Pin jetzt
`conventional-directions` wie in maxkins.

## Erledigt
- Funktaster (06.12.2026): vor jedem Antasten prüfen (Bereit-, Fehler-, Batterie-Eingang, Tasteingang schon
  ausgelöst), bei Bedarf einschalten (Schalter-Pin einer Status-Seite, HAL-Signal oder MDI) und auf „bereit“
  warten; nach PROBE_OFF_DELAY bzw. beim Auswechseln wieder aus. Option in Einstellungen → Bedienung
  (Standard ein), Zustand auf der Seite Antasten. Mikron: PROBE_ON_PIN/PROBE_READY_PIN eingetragen –
  an der Maschine prüfen, ob „Messung“ (din-2) wirklich „bereit“ meldet; Fehler/Batterie-Polarität offen.
- Hilfe auf Englisch (20.11.2026): `doc/help/en` mit denselben Dateinamen und festen Ankern wie
  `doc/hilfe`; das Hilfe-Fenster wählt nach Sprache der Oberfläche (fehlende Seite → deutsch).
  `make_help.py --lang en` erzeugt Zyklenreferenz (`tools/zyklen_texte_en.py`), Hilfsbilder und
  Bildschirmfotos auf Englisch. Test prüft Seiten, Bilder, Links und Anker in allen Sprachen.
  Dabei: neuere Zyklentexte (251/252/253/272) aus der Hilfe zurück nach `zyklen_texte.py`,
  fehlende Übersetzungen in Katalog und Hilfsbildern ergänzt, toter Link `#ini-einträge` behoben.
- STEP-Import über SolidCraft (19.11.2026): Pfad zu `solidcraft-cli` unter Einstellungen → CAD, dann
  Arbeitsbereich *CAD-Modell*: Modell anzeigen, Lage zum Bezugspunkt einstellbar, Rohteil aus Modell;
  Bohrungen anklicken → Bohr-/Gewindezyklus mit `PATTERN DEF` (alle gleichen Ø, abwählbar; Kreis als CIRC);
  Taschen → 251/252/253 bzw. SL-Kontur mit Inseln; Planfläche/Absatz → 232; Konturen → `LBL` (SL bzw. 25);
  Markierung `; CAD … #kennung`, Formular zeigt *Aus CAD-Modell* und die Flächen grün;
  Prüfung nach Modell- oder Lageänderung (⚠ in der Liste, Meldung). SolidCraft-Fork unverändert.
- Höchstdrehzahl Mikron 12.000 1/min in `Mikron.ini` und `cyclo_MikronSIM.ini` (`[SPINDLE_0] MAX_FORWARD_VELOCITY`)

## Gestrichen
- Tester-Skript für Debian 12: Zielsystem ist Debian 13.
