# LCNC-Cyclo – Architektur und Fahrplan

**Deutsch** · [English](ARCHITEKTUR.en.md)

Ziel: Wer eine Dialogsteuerung gewohnt ist, soll an seiner LinuxCNC-Fräse daheim genauso
weiterarbeiten können – gleiche Bereiche, gleiche Abläufe, Dialog mit Zyklen.
Unter der Oberfläche bleibt **LinuxCNC unverändert die Steuerung**: Bahnplanung,
Kinematik, Werkzeugkorrektur und Echtzeit laufen im Original, ausgeführt wird immer
echter LinuxCNC-G-Code.

> Herkunft und Marken: [doc/hilfe/11_hinweise.md](doc/hilfe/11_hinweise.md)

## 1. Schichten

```
┌───────────────────────────── cyclo (Python/PyQt5, DISPLAY = lcnc-cyclo) ─────────────────────────────┐
│ Steuerungsleiste │ Informationsleiste · Anwendungsleiste · Arbeitsbereiche · Funktionsleiste │ Hersteller│
│            │ Positionen | Programm | Simulation | Status | Tastatur | Tabellen | Dateien │  -leiste  │
└──────┬───────────────────────────┬───────────────────────────────┬────────────────────────────┘
       │ Dialog (.h)             │ Bahn/Vorschau                 │ Status, Befehle
┌──────▼────────────┐   G-Code   ┌─▼──────────────────┐     ┌──────▼───────────────────────┐
│ dialog/         │──(.ngc)──▶ │ sim/               │     │ backend/                     │
│ Parser            │  +Satz-    │ Tracer (Vorschau)  │     │ lcnc.py: linuxcnc.stat/      │
│ Übersetzer        │  zuordnung │ Abtrag (Dexel) *   │     │          command/error       │
│ Zyklus-Registry   │            │ Kollision (DCM) *  │     │ mock.py: ohne LinuxCNC       │
└──────┬────────────┘            └─────────┬──────────┘     └──────┬───────────────────────┘
       │ CALL o<cyclo_cyclNNN>               │ Netze, Abstände       │ NML
┌──────▼────────────┐            ┌─────────▼──────────┐     ┌──────▼───────────────────────┐
│ cyclo/ngc/*.ngc     │            │ SolidCraft (opt.) *│     │ LinuxCNC (unverändert):      │
│ Zyklen als        │            │ separat installiert│     │ rs274ngc-Interpreter, task,  │
│ O-Wort-Unterprog. │            │ STEP, Booleans     │     │ motion, Kinematik, HAL       │
└───────────────────┘            └────────────────────┘     └──────────────────────────────┘
                                                                        * = in Arbeit / geplant
```

## 2. Oberfläche (`cyclo/cyclo/gui`)

Aufbau der Oberfläche:

| Bereich | Umsetzung |
|---|---|
| 1 Steuerungsleiste | `frame.ModeBar`: Zurück, Betriebsarten, Status, Taschenrechner, Tastatur, Einstellungen (Hell/Dunkel, Schriftgröße), Uhr |
| 2 Informationsleiste | `frame.InfoBar`: aktive Betriebsart/Anwendung, Status-Chips (Maschine, Programm, T, S, F, Overrides, TCPM), Benachrichtigungen, Hilfe |
| 3 Anwendungsleiste | `frame.AppBar`: Reiter der Anwendungen bzw. geöffneten Programme, Menü *Arbeitsbereiche* |
| 4 Arbeitsbereiche | `frame.Workspace` (Kopfzeile mit Maximieren/Schließen), in Spalten-Splittern frei aufteilbar |
| 5 Herstellerleiste | `frame.OemBar`: NOT-AUS, Maschine EIN, Spindel, Kühlmittel, Overrides F/FMAX/S, NC-Start, NC-Stopp |
| 6 Funktionsleiste | `frame.FunctionBar`: Schaltflächen je Anwendung |

Betriebsarten → Anwendungen → Arbeitsbereiche:

| Betriebsart | Anwendungen | Arbeitsbereiche |
|---|---|---|
| Start | Startmenü | Kacheln, Maschineninfo |
| Dateien | Dateiverwaltung | Datei öffnen (Öffnen → Programmieren, Wählen → Programmlauf) |
| Tabellen | Werkzeugverwaltung, Bezugspunkte | Werkzeugtabelle in Dialog-Spalten (T, NAME, L, R, P) ↔ LinuxCNC `.tbl`; Bezugspunkttabelle (PRESET) 0…8 = G54…G59.3 |
| Programmieren | ein Reiter je Programm | Programm (Dialog ⇄ G-Code), Simulation, Tastatur |
| Manuell | Handbetrieb, MDI, Referenz anfahren | Positionen, Bezugspunkt setzen, Status, Simulation; MDI in Dialog (`$mdi.h`) oder LinuxCNC-G-Code (`$mdi.ngc` + MDI-Zeile mit Verlauf) |
| Programmlauf | Programmlauf | Positionen, Programm mit Ausführungscursor, Simulation, Status |

**Geführte Dialog-Eingabe** (`dialog/guided.py`, `gui/keys.py`, `gui/program.py`): Schalter
*Dialog-Editor* im Programm. Funktionstasten beginnen einen neuen Satz unter der Cursorzeile
(Satznummern werden nachgezogen), die Dialogzeile fragt die Parameter ab (L: Koordinaten →
Radiuskorr. → Vorschub → M). ENT übernimmt (leer = Vorgabe der Frage, z. B. R0 / FMAX), NO ENT lässt
weg, END beendet den Satz und ergänzt Vorgaben – in einer Kontur mit RL/RR bleiben R und F modal.
Enter auf einem vorhandenen Satz ändert ihn Parameter für Parameter, DEL löscht ihn. Alle Tasten sind
**Aktionen** (`keys.ACTIONS`): PC-Tastatur (Belegung in `[CYCLO_KEYS]` änderbar), Bildschirm-Tastatur
im Steuerungs-Tastenfeld-Aufbau und später die Matrixtastatur lösen dieselben Aktionen aus.

| Taste | PC | Taste | PC |
|---|---|---|---|
| L | L | TOOL CALL | Umschalt+T |
| C | C | TOOL DEF | Umschalt+D |
| CC | K | CYCL DEF | Umschalt+Z |
| CR | R | CYCL CALL | Umschalt+C |
| CT | T | LBL SET / LBL CALL | Umschalt+L / Umschalt+K |
| RND | N | STOP | Umschalt+S |
| CHF | F | SPEC FCT / PGM CALL | Umschalt+X / Umschalt+P |
| ENT / NO ENT | Enter / Umschalt+Enter | END / DEL | Ende / Entf |

**Bezugspunkte** (`presets.py`, `gui/presetws.py`): Die Bezugspunkttabelle zeigt die neun
LinuxCNC-Nullpunkte als Zeilen 0…8 (G54…G59.3) mit X/Y/Z/Drehachsen und ROT (Grunddrehung,
`G10 L2 R`); `CYCL DEF 247 Q339=n` aktiviert Zeile n. Werte kommen beim Start aus der
LinuxCNC-Parameterdatei (#5221…), danach aus dem Status (aktive Zeile); geändert wird nur über
G-Code: Zelle bearbeiten → `G10 L2 Pn`, *Bezugspunkt aktivieren* → `G5x`, *Bezugspunkt setzen*
im Handbetrieb (je Achse Wert für die aktuelle Position, in Z die Werkzeugspitze) → `G10 L20`.
Der Kommentar DOC liegt in `preset_doc.json` im Arbeitsverzeichnis.

**Maschinentastatur** (`firmware/te420_giga`, `gui/matrixkbd.py`): TE 420 an Arduino Giga R1 als
USB-Verbundgerät – Schreibmaschinen-/Zifferntasten, ENT/END/DEL und Pfeile als USB-Tastatur (im ganzen
Betriebssystem), Funktions- und Betriebsarttasten sowie die Override-Potis als Ereigniszeilen über
USB-Seriell, von der Oberfläche per QSocketNotifier gelesen und auf dieselben Aktionen wie PC- und
Bildschirmtastatur abgebildet (Zuordnung in `[CYCLO_KEYBOARD]`). Not-Aus und NC-Start bleiben auf der
Maschinentafel.

**Eigene Seiten, Start und Ausschalten** (`gui/pages.py`, `gui/system.py`, `bin/lcnc_cyclo_start.py`):
Seiten sind Python-Dateien aus `[CYCLO_PAGES] PAGE`, aufgebaut mit Bausteinen (LED, Zahl, Balken, Taster,
Schalter, MDI-Knopf, eigene Widgets); ihre HAL-Pins `cyclo.<seite>.<pin>` legt die Oberfläche an, danach
führt sie `[HAL] POSTGUI_HALFILE` aus (wie Axis). Die Seiten gibt es einmal und wandern in den sichtbaren
Status-Arbeitsbereich. *Aus* startet die Oberfläche per `exec` neu (gleiche PID, Pins werden wieder mit
ihren Signalen verbunden) oder beendet LinuxCNC; ein Hilfsprozess wartet auf das Ende und startet
LinuxCNC/den Rechner neu bzw. fährt ihn herunter. `lcnc-cyclo-start` zeigt vor `linuxcnc` optional den
Schritt aus `[CYCLO_START]` (Hinweis, Prüfbefehl).

**Datensicherung** (`backup.py`, `bin/cyclo_backup.py` → `cyclo-backup`): *Aus* fragt vor Herunterfahren,
Neustart und Beenden; gesichert wird erst nach dem Ende von LinuxCNC (Hilfsprozess bzw. Zeile `backup` in
der Auftragsdatei von `cyclo-session`), weil LinuxCNC die `.var` beim Beenden schreibt. Eine ZIP mit
Manifest (Quelle, SHA-256), lokal und per `netshare` (SFTP) auf den Server; `restore` biegt Home und
Maschinenordner um, Systemdateien nur mit `--system` über sudo.

Warum eigenständiges PyQt5 statt qtvcp-Screen: Der Steuerungsaufbau (Betriebsart → Anwendungen →
frei kombinierbare Arbeitsbereiche) passt schlecht in eine feste `.ui`-Datei. Die Oberfläche
spricht nur mit `backend.Backend`; dadurch läuft sie auch ohne LinuxCNC (`--mock`) und ist
testbar. qtvcp-Widgets (z. B. Kamera, HAL-Anzeigen) können später als Arbeitsbereich
eingebettet werden.

## 3. Dialog → LinuxCNC-G-Code (`cyclo/cyclo/dialog`)

**Ablauf:** Parser (Sätze mit Quellzeile, `~`-Fortsetzung, Kommentare) → Übersetzer →
G-Code + `blockmap` (G-Code-Zeile → Dialog-Programmzeile). Die `blockmap` treibt Ausführungscursor,
Einzelsatz, Fehlermarken und später den Satzvorlauf.

| Dialog | LinuxCNC | Hinweis |
|---|---|---|
| `Q1`, `QL1`, `QR1` | `#<_q1>`, `#<ql1>`, `#<_qr1>` | Laufzeitauswertung, Formeln mit SIN/SQ/… |
| `L X+10 IY+5 RL F200` | `G1 G41 X10 Y[#5421+5] F200` | inkremental statisch gerechnet, sonst über #5420.. |
| `FMAX` / `FAUTO` | `G0` / `F#<_cyclo_fauto>` | FMAX satzweise |
| `CC` + `C … DR±` | `G3`/`G2` mit I/J | |
| `CR … R± DR±` | `G2`/`G3 R±` | |
| `RND`, `CHF` | Tangentialpunkte berechnet | zwischen Geraden; Bögen folgen mit Kontur-Modul |
| `TOOL CALL n Z S F DL DR` | `T n M6`, `G43 H n`, `G43.2`, `G41.1 D[#5410+2·DR]` | Werkzeugnamen über Tabelle |
| `LBL n … LBL 0` (nach M30) | `o<lbl_n> sub` … `endsub` | Unterprogramme stehen vorn in der Datei |
| `LBL n … CALL LBL n REP k` | `oNNN repeat [k+1]` | Programmteil-Wiederholung |
| `CYCL DEF 200 …` | `#<_q200> = …` | Zyklusparameter = Q-Parameter |
| `CYCL CALL` / `M99` | `o<cyclo_cycl200> call` | Zyklus-Unterprogramm wird in die erzeugte Datei eingebettet: eindeutige Zeilennummern → Cursor bleibt während des Zyklus auf dem Aufrufsatz |
| `M128` / `FUNCTION TCPM` | `M428` (konfigurierbar `[CYCLO] M128`) | |
| `PLANE SPATIAL SPA SPB SPC` | `G68.2 P1 Q123 I J K` | Raumwinkel um feste Achsen (nativ in LinuxCNC) |
| `PLANE EULER EULPR EULNU EULROT` | `G68.2 P0 Q313 I J K` | Euler-Winkel |
| `PLANE VECTOR` / `POINTS` / `PROJECTED` | `G68.2 P3 Q1 …` + `G68.2 P3 Q2 …` | Basis- und Normalenvektor; Basis wird in die Ebene projiziert, Ursprung bleibt der aktive Nullpunkt |
| `PLANE RELATIV SPx` | `G68.4 P1 …` (ohne aktive Ebene `G68.2`) | inkrementell auf die aktive Ebene |
| `PLANE AXIAL B` | `G68.2 P1 … J[−B]` | Achswinkel als Raumwinkel, Vorzeichen je Maschine `axial_signs` |
| `… MOVE` / `TURN` / `STAY` | `G53.6` / `G53.1` / `G53.2` + `#<_q120..122>` | Lösung der Kinematik (`kins_ops.tool`), Q120–Q122 |
| `SEQ+`/`SEQ−` (`SYM±`), `TABLE ROT`, `MB MAX`/`MBn` | `P1`/`P2`, `Q1`, `G53 G0 Z0`/`G91 G0 Z` | Rückzug vor dem Schwenken |
| `PLANE RESET [MOVE/TURN]` | `G69` (+ Drehachsen auf 0) | `M428` wird vor der Ebene eingeschaltet und mit `RESET` wieder aus |
| `M13` / `M14` | `M3 M8` / `M4 M8` | M-Funktionen mit Satzende-Wirkung nach der Bewegung |
| `/` Satz | `o if [#<_cyclo_skip> EQ 0]` | Ausblendsatz |

Übersetzungsfehler werden gesammelt (nie Absturz), im Editor rot markiert und sperren NC-Start.

**Zyklen** – eigener Katalog `dialog/catalog.py` mit den umgesetzten Zyklen: Kurzname, Frage,
Vorgabe, Eingabebereich, Einheit, Formulargruppe und Auswahlwerte je Q-Parameter sind eigene
Formulierungen; gleich zum Dialogformat sind nur Zyklus- und Q-Nummern und ihre Reihenfolge.
Umsetzungsarten (`cycles.py`):
1. **`ngc`** – LinuxCNC-Unterprogramm `cyclo/ngc/cyclo_cyclNNN.ngc`, liest die Q-Parameter zur
   Laufzeit: **200**.
2. **`python`** – Bahn wird beim Übersetzen berechnet (`cyclegen.py`, `slcycles.py`) und als
   eingebettetes O-Unterprogramm **relativ zur Aufrufposition** (`#5420/#5421`) ausgegeben:
   **201–209, 240, 241, 262–265, 267** (Bohren, Rückwärtssenken, Einlippen-Tiefbohren, Gewindefräsen innen/außen),
   **251, 252, 253, 254, 256, 257, 258, 232, 233** (Taschen, Nuten, Zapfen, Vieleck, Planen),
   **14, 20, 21, 22, 23, 24, 25** (SL: Taschen/Inseln mit pyclipper, Kontur-Modul `contour.py`
   für L/CC/C/CR/CT/RND/CHF),
   **272, 273, 274, 277** (Konturtasche räumen, Boden/Seite schlichten, Fase, `pocket.py`): Bereich aus
   einer Konturtaschen-Figur **1271/1272/1273/1278** (Tasche, Insel oder Planfläche, Q650) mit optionaler
   Begrenzung **1281/1282**, oder aus Zyklus 14 + **271** (Q569=1: erste Kontur = Begrenzung).
   Annäherung: die trochoidale Bahn wird durch konstante Eingriffsbreite k = Q370·R über
   Versatzbahnen (pyclipper) ersetzt, Eintauchen helixförmig mit dem Eintauchwinkel des
   Werkzeugs (ANGLE), bei offener Begrenzung von außen. 277 versetzt um |Q353|·tan(T_ANGLE/2) − Q359.
   **275** Konturnut Wirbelfräsen (`slot275.py`): Kontur R0 = Nutmitte, RL/RR (Kontur oder 270
   Q391) = Nutwand; Schruppen als vorrückende Vollkreise (Q436), Schlichten der Nutwände mit
   runden Enden (Q338), Q351 Gleich-/Gegenlauf. **25** mit **270**: An-/Wegfahren auf Kreisbogen
   (Q392/Q393), tangentialer Gerade oder senkrecht (Q394); Q15 bestimmt die Fahrtrichtung.
   **225** Gravieren (`engrave.py`, eigene Einstrich-Schrift 4×6): Text `QS500="…"` im
   Zyklus, Gerade mit Bezugspunkt Q367 oder auf/innerhalb Kreisbogen Q516/Q517, Q574 begrenzt
   die Länge. CYCL DEF darf die Q-Werte auch einzeilig enthalten.
3. **`def`** – im Übersetzer: **8 Spiegeln, 11 Maßfaktor, 26 achsspez. Maßfaktor** (LinuxCNC hat
   dafür nichts: Koordinaten, Kreise, RL/RR, Zyklusbahnen und Z werden beim Übersetzen
   umgerechnet, Reihenfolge: Spiegeln am Nullpunkt, dann Maßfaktor um CC; dafür werden
   Unterprogramme an der Aufrufstelle eingesetzt), **9, 10** (G10 L2 R), **12, 13** (M19), **32** (G64 P), **247**
   (G54…), **270** (Konturzug-Daten), **271, 1271–1278, 1281/1282** (Konturtaschen-Daten), **220, 221** (Muster), `PATTERN DEF` POS/ROW/PAT/FRAME/CIRC/PITCHCIRC +
   `CYCL CALL PAT`, `TRANS DATUM` (G52).
Offen: 18 Gewindeschneiden (G33.1), 276 Konturzug 3D, 224 DataMatrix,
Zylindermantel 27–29/39, Antastzyklen.

**Dialogführung mit Hilfsbildern** (`gui/cycleform.py`, `gui/helpimages.py`): Steht der
Cursor auf einem `CYCL DEF`, zeigt der Arbeitsbereich *Formular* alle Parameter. Der aktive
Parameter zeigt Dialogfrage, Eingabebereich, Auswahlwerte und ein eigenes Hilfsbild, in dem
das zugehörige Maß orange hervorgehoben ist (Familien: Bohren/Gewinde, Rechteck-/Kreis-
tasche, Zapfen, Nut, runde Nut, Vieleck, Planen, Gewindefräsen innen/außen, Rückwärtssenken,
Muster Kreis/Linien, SL-Kontur, Konturtaschen-Begrenzung, Gravieren, Koordinatenumrechnung). Enter = nächster Parameter, Werte gehen sofort in den NC-Satz,
Bereichsverletzungen werden rot markiert.

**Offene Dialog-Punkte und Lösungsweg**
- *Sprünge* `FN 9–12 … GOTO LBL`: LinuxCNC kennt kein GOTO. Lösung: Programm mit Sprüngen
  wird als Zustandsautomat übersetzt (`o1 while [#<_cyclo_pc> NE -1]` + `if`-Kette je Label) –
  damit ist jeder Sprung abbildbar, strukturierte Fälle werden direkt zu `if`/`while`.
- `M144`, `PLANE … DIST`: offen (`PLANE` selbst ist über die native geschwenkte Bearbeitungsebene
  `G68.2`/`G53.x` des LinuxCNC-Masters umgesetzt, gegen `rs274` und die laufende 4-Achs-Sim geprüft).
- `CT`, Polarkoordinaten `LP/CP/PA/PR`, FK-Programmierung: Kontur-Modul mit statischer Geometrie.
- `TRANS DATUM`, `ROT`, `SCALE`, `MIRROR`: G52, G68, Skalierung über Remap.
- DIN/ISO-Programme (`.i`) abarbeiten: eigener kleiner Übersetzer, G-Code-nah.

**Direkter G-Code**: `.ngc`-Dateien öffnet *Programmieren* als LinuxCNC-Editor mit gleicher
Simulation. Später: Zyklen auch dort als Formular einfügbar (`o<cyclo_cycl200> call` +
Q-Zuweisungen).

## 4. Simulation (`cyclo/cyclo/sim`)

| Stufe | Inhalt | Technik |
|---|---|---|
| 1 ✔ | Linienmodell, Rohteil (BLK FORM), abgefahrene Bahn, Werkzeug live | `tracer.py` (RS274-Tracer inkl. G41/G42 wie LinuxCNC, G43-Längenwechsel, G33.1, G52, geschwenkte Ebene G68.2/G68.4/G69 mit G53.x über `Machine.orient`) |
| 1b ✔ | Abgleich mit Original-Interpreter | Testsuite: jedes Beispiel durch `rs274` (LinuxCNC-Interpreter) – Endpunkte identisch. `lcnc_preview.py` (gcode-Modul, RendererCanon) vorbereitet, aber M6 stürzt im master noch ab |
| 2 ✔ | **Abtragssimulation** (Werkstück, Werkzeug, Restmaterial) | `dexel.py`: Z-Dexel-Höhenfeld (numpy), Schaft-/Kugel-/Bohrwerkzeug, geschwenktes Werkzeug als Kugelkette; Software-Renderer ohne OpenGL. Tri-Dexel (Hinterschnitte) und Rust-Kern folgen |
| 3 ✔ | **Maschinenmodell**, Arbeitsraum, Endschalter | `machines/` (gemeinsame Beschreibung für vismach + Ansicht), `machinecheck.py` prüft Endschalter je Bahnpunkt |
| 4 ✔ (einfach) | **Kollision** | Eilgang im Material, Schaft/Halter über LCUTS, Werkzeug unter Rohteil; Maschinenbauteile Kopf/Schlitten/Werkzeug gegen Tisch/Sattel/Rohteil (Hüllquader). Exakte Netze (parry3d/SolidCraft) und Spannmittel folgen |
| 5 ✔ (STL) | Soll-Ist-Vergleich | STL-Fertigteil rastern, Differenz farbig (gelb/rot Restmaterial, blau zu tief). STEP über SolidCraft folgt |

**Simulationsdienst (optional):** Der Abtrag kann statt im Oberflächen-Prozess im eigenen Dienst
[cyclo-simd](https://github.com/Slayer1000/cyclo-simd) laufen (Einstellungen → Simulation).
`sim/remote.py` baut den Auftrag (G-Code, Werkzeuge, Rohteil, Nullpunkt, Maschine mit
Modell-Prüfsumme) und spricht im Hintergrund-Thread über einen Unix-Socket oder per WebSocket im
Haus-LAN (mit Zugangsschlüssel) mit dem Dienst; das
Dienst schickt die Änderungen am Werkstück abschnittsweise (`RemoteTimeline`); daraus entstehen
Ergebnis, Programm-Test und Live-Anzeige (Änderungen eintragen, Rest der Bewegungen lokal – bitgleich).
Qualität (Zellen) nach Einstellung oder Empfehlung aus dem Leistungstest des Dienstes; sehr feine
Raster zeichnet `SimView` verkleinert (`display_zmap`). Der Dienst rechnet mit genau diesem `cyclo/sim`, das
Ergebnis ist bitgleich (`tests/test_remote_sim.py`). Ist er nicht erreichbar, rechnet die
Oberfläche selbst. Das Schnittstellenpaket liegt als Kopie in `cyclo/vendor/cyclo_sim_protocol`
(nicht hier ändern, siehe `cyclo/vendor/README.md`).

## 5. SolidCraft als optionaler CAD-Kern

SolidCraft ist **nicht** Teil dieses Repos (bis 17.11.2026 lag es als `solidcraft/` per Subtree
hier, wurde aber nie benutzt). Geplant ist es als Option: Wer die CAD-Funktionen braucht,
installiert SolidCraft parallel (eigenes Repo bzw. eigener Fork für nötige Anpassungen) und trägt
den Pfad in den Einstellungen ein. Erst dann blendet LCNC-Cyclo die zugehörigen Funktionen ein
(STEP-Import, Soll-Ist mit STEP, exakte Kollision); ohne SolidCraft bleibt alles wie bisher.
Lizenz: Geometrie-/IO-Code MIT/Apache.
Die **Optik** (UI-Kit, Theme, Symbole, Name) steht unter der *SolidCraft Brand Licence* – wir
nutzen nur Kern und Import/Export, nicht das Aussehen.

Aufgaben im Projekt:
- CAD-Import wie *CAD-Viewer/CAD-Import*: STEP/IGES öffnen, Konturen und Bohrpositionen
  auswählen → Dialog (`LBL`-Konturen, `PATTERN DEF`).
- Rohteil/Fertigteil als Datei (`BLK FORM FILE`), Spannmittel für Kollisionsprüfung.
- Booleans/Abstände für Abtrag-Nachbereitung, STL-Export des simulierten Werkstücks.

Anbindung in zwei Stufen: (1) `solidcraft-cli` als Prozess (Skripte/JSON, kein Build-Zwang
für die GUI); (2) eigenes Crate `cyclo-bridge` im eigenen SolidCraft-Fork mit **pyo3**-Bindings für
direkte Aufrufe aus Python (Netz holen, Kontur extrahieren, Abstand).

**Stufe 1 umgesetzt (`cyclo/cyclo/cad`, Arbeitsbereich *CAD-Modell* in Programmieren):**

```
teil.step ──solidcraft-cli run──▶ model.3mf (3mf-tagged: Flächennummer je Dreieck)
          ──solidcraft-cli run --results──▶ model.faces je Körper (Ebene, Zylinder: Achse, Radius)
                     │  ~/.cache/lcnc-cyclo/cad/<sha1>/ (Zwischenspeicher)
                     ▼
cad/model.py     Netz + Topologie (Halbkanten, Randzüge, Innen-/Außenkante), Lage → Programmkoordinaten
cad/features.py  Bohrungen, Taschen (251/252/253/frei), Planflächen/Absätze, Konturen (L, CC/C)
cad/todialog.py  CYCL DEF + PATTERN DEF / M99 / LBL; Markierung `; CAD … #kennung`, Kopf `; CAD-MODELL`
gui/cadws.py     Ansicht (Software-Zeichnung, Anklicken), Lage, Liste, Einfügen, Prüfung nach Modelländerung
```

Ohne Eintrag in den Einstellungen (Reiter *CAD*, `solidcraft_cli`) ist der Arbeitsbereich
ausgeblendet. Der SolidCraft-Fork braucht dafür keine Änderung. Offen: Bearbeitung aus anderen
Richtungen (`PLANE`), Soll-Ist und Kollision mit STEP, MCP-Server (TODO 6a).

## 6. Test-Maschinen

**`configs/sim/cyclo/cyclo_4achs_xyzb`** – Modell der eigenen Fräse: Fahrständer, Tisch X 1000,
Sattel Y 500, Z 700, Schwenkkopf B ±180° (Achse ∥ Y), Pivotlänge 150 mm. Neue Kinematik
`src/emc/kinematics/xyzbh-kins.c` (switchkins: Identität ↔ TCP über M429/M428, auf der
Steuerung nachgerechnet). Geometrie in `cyclo/cyclo/machines`.

**`configs/sim/cyclo/cyclo_MikronSIM`** – die echte Maschine als Simulation (Befehl
`cyclo-MikronSIM`): Achsen, Verfahrwege, Pivot 103,757 mm wie in der alten Mikron-Konfiguration
(Axis), Kinematik `xyzbh-kins` (XYZ + B-Kopf ohne Hilfsachsen), M428/M429 als TCP an/aus; 3D-Modell aus `4achs.step` als STL je Baugruppe
(`cyclo/cyclo/machines/mikron`, Werkzeug `cyclo/tools/step2stl.py`), gemeinsam für vismach
(`cyclo/bin/cyclo_vismach.py <modell>`), Maschinenansicht und Kollisionsprüfung (Netzpunkte).
In der Sim mit PLANE-Beispiel ausgeführt (SPB+30 → B−30, C bleibt 0).

**Simulationsmaschinen nach Kinematik-Katalog** (`configs/sim/cyclo/cyclo_<Kurzname>`)

| Kurzname | Aufbau | Kinematik |
|---|---|---|
| F3 | XYZ Kreuztisch | trivkins |
| F4-T-C | + Rundtisch C | trivkins (positionierend) |
| F4-T-A | + Teilapparat A ∥ X | trivkins (positionierend) |
| F5-TT-AC | + Schwenkbrücke A, Rundtisch C | `xyzac-trt-kins`, M428/M429 |
| F5-TT-BC | + Schwenkwiege B, Rundtisch C | `xyzbc-trt-kins`, M428/M429 |
| F5-KK-CB-G | Gabelkopf C/B (Kopf dreht um Z, Spindel schwenkt in der Gabel) | `5axiskins` (XYZBCW), M428/M429 |
| F5-KT-BC | Schwenkkopf B + Rundtisch C | `maxkins` (immer TCP) |
| F4-K-A | Schwenkkopf A | `cyclokins`, M428/M429 |
| F5-KK-CA-G | Gabelkopf C/A | `cyclokins` |
| F5-KK-CB-E / F5-KK-CA-E | einseitiger Kopf C/B bzw. C/A (Schwenkachse 60 mm versetzt) | `cyclokins` |
| F5-KT-AC | Schwenkkopf A + Rundtisch C | `cyclokins` |
| F5-KT-BA | Schwenkkopf B + Teilapparat A | `cyclokins` |
| F5-KT-B45C | Nutationskopf 45° + Rundtisch C | `cyclokins` |
| F5-TT-B45C | Nutationstisch 45° mit Rundtisch C | `cyclokins` |
| FD5-KT-AC / -BC / -B45C | wie F5-KT-…, Rundtisch C auch als Drehspindel | `cyclokins` / `maxkins` |
| FD5-TT-AC / -BC / -B45C | wie F5-TT-…, Rundtisch C auch als Drehspindel | trt-kins / `cyclokins` |
| D4-R-XYZC / D4-R-XZC | Drehmaschine, Revolver (X Y Z bzw. X Z), Spindel als C | trivkins |
| FD5-KT-BC-L | Dreh-Fräs-Zentrum: Fräskopf B über liegender Drehspindel C | `cyclokins` (`tool-d` = +X) |
| F5-TT-AB-H / FD5-TT-AB-H | Horizontal-BAZ (Spindel ∥ Z waagerecht, Y oben): Schwenkbrücke A + Rundtisch B (FD5: B dreht) | `cyclokins` |
| F6-KKT-BC45-C / -B45C45-C / -B45C45-C-ZH / -BC-C-ZH / -BC-C-H / -CA-C | 6-Achs: zwei Kopfachsen (LinuxCNC B außen, A innen) + Rundtisch bzw. Planscheibe C | `cyclokins` |

Reine Software (`basic_sim.tcl`). Modelle in `machines/__init__.py` (`sim_f3` …): Tischdrehachsen
als `TableAxis` (Glieder `ta`/`tb`/`tc`, Werkstück `work`), Drehpunkt = G54 = `x/y/z-rot-point`.
Gleiche Drehrichtung wie trt-kins mit `conventional-directions = 0` (Test gegen die Formeln aus
`trtfuncs.c`). Der Tracer merkt sich TCP (M428/M429) je Bewegung; `sim/workframe.py` rechnet Bahn
und Werkzeugachse ins ungedrehte Werkstück (ohne TCP: Gelenke um den Drehpunkt zurückgedreht,
mit TCP: Programm = Werkstück). Abtrag mit beliebiger Werkzeugachse; Bearbeitung von unten zeigt
das Z-Höhenfeld nicht. Kollision bei gedrehten Bauteilen über Oberflächenpunkte statt Hüllquader.
Beispielteile in `cyclo/examples/sim/`, beim Start über `[DISPLAY] OPEN_FILE` geöffnet.

Kopfdrehachsen als `HeadAxis` (Reihenfolge Z-Schlitten → Spindel, Glieder `ha`/`hb`/`hc`, Werkzeug
`tool`), Punkt relativ zur Spindelnase. `joints_for` gleicht mit TCP den Kopfschwenk über X/Y/Z aus
(Spitze bleibt am Programmpunkt), ohne TCP schwenkt die Spitze aus – `work_frame` braucht dafür die
Werkzeuglänge. `always_tcp` für nicht umschaltbare Kinematiken (maxkins, `[CYCLO] M128/M129` nur
Kommentar). Getestet gegen die Vorwärtskinematik aus `5axiskins.c` und `maxkins.c`. `orient` (G53.x)
sucht bei Kopfachsen numerisch (Raster + Feinsuche, kleinste Winkel innerhalb der Endschalter).

**`cyclokins`** (`src/emc/kinematics/cyclokins.c`): eine umschaltbare Kinematik (switchkins, wie
`xyzbh-kins`) für bis zu zwei Kopf- und zwei Tischdrehachsen beliebiger Lage. Jede Achse ist eine
Gerade (Richtung + Punkt) und dreht A, B oder C – HAL-Parameter `cyclokins.head1-*`, `head2-*`,
`table1-*`, `table2-*`, Werkzeuglänge `cyclokins.tool-length`. Die Konfigurationen holen die Werte
aus dem Maschinenmodell (`Machine.cyclokins_params`), `tests/test_sim_machines.py` übersetzt den
C-Code mit `tests/cyclokins/cyclokins_math.c` und vergleicht vorwärts, rückwärts und die Frames mit
dem Modell (auch für die 5axiskins-/maxkins-/trt-Maschinen). Werkstück-/Werkzeug-Frame für G68.2 und
G53.x liefert das Modul selbst. Eine Kopie im LinuxCNC-Fork ist für den Upstream-Weg gedacht.
Werkzeugrichtung `cyclokins.tool-dx/dy/dz` (Standard 0, 0, 1): Spitze → Halter bei Kopfachsen 0, z. B.
+X beim Fräskopf über einer liegenden Drehspindel; Werkzeuglänge und Werkzeug-Frame folgen ihr.

**Drehbetrieb** (`sim/dexel.py`, `machines/simturn.py`): Werkzeugtypen `turn` (Drehmeißel außen) und
`turn_in` (Bohrstange). `Machine.turn_axis` nennt die Tischachse, die als Drehspindel laufen kann; mit einem
Drehmeißel rechnet der Abtrag das Werkstück als drehend (`ZMap.turn`): der Meißel belegt im Längsschnitt
die Viertelebene außen (innen) von der Spitze und zur freien Seite hin, je Bewegung wird daraus ein
Rotationsprofil (stehende Achse: Höhe über dem Radius; liegende Achse: Radius über der Länge). Der
C-Winkel spielt beim Drehen keine Rolle. Drehmaschinen: `tool_slide` (Revolver/Kopf fährt X Y Z, Futter
steht), `tool_dir` (Werkzeug zeigt nach −X), `view_rot` dreht Ansicht und Abtragsraster (Spindelachse Z
waagerecht, X nach oben); `zmap_for` legt das Raster passend zur Maschine an. Im liegenden Raster ist
nur die obere Hälfte des Teils zu sehen (Bearbeitung von unten wird nicht gezeigt), Ausdrehen dort nicht.
Werkzeuglängen der Drehmaschinen sind 0 (G43 wirkt in LinuxCNC nur in Z).
`view_rot` (Ansicht) und `raster_rot` (Abtragsraster, Höhen entlang Raster-Z) sind getrennt: beim
Horizontal-BAZ bleibt das Raster im Werkstück (Spindel = Z), nur die Ansicht stellt Y nach oben; beim
Drehtisch B (FD5-TT-AB-H) legt `raster_rot` die Drehachse Y auf Raster-X.
6-Achs (`machines/sim6.py`): Kopf und Tisch heißen im Katalog beide C, LinuxCNC kennt jeden Buchstaben
nur einmal – der Rundtisch bleibt C, die Kopfachsen heißen B (außen) und A (innen). Die Redundanz löst
`Machine.orient` (`_orient_redundant`): Rundtisch auf 0, der Kopf stellt an; erreicht der Kopf die Lage
nicht, dreht der Rundtisch in 15°-Schritten so wenig wie möglich. `orient(n, lock={"C": 90})` gibt Achsen
fest vor. `cyclokins` selbst ist nicht redundant (rechnet mit den programmierten Winkeln). Die Feinsuche in
`_orient_numeric` läuft mit Levenberg-Marquardt (schräge Täler bei Nutationsköpfen) und rastet an
Faltstellen auf glatte Winkel ein. `-ZH` = Z waagerecht (Horizontal-BAZ mit Planscheibe C, nur Aufbau und
Ansicht anders), `-H` = Winkelkopf mit waagerechter Spindel (`tool_dir` +X, Werkzeuglängen 0).

## 7. Verifikation

- `tests/test_dialog.py` – Übersetzer (Bahn, Q-Parameter, RND/CHF, LBL/REP, Zyklen, Fehler)
- `tests/test_against_linuxcnc.py` – erzeugter G-Code läuft durch den **Original-Interpreter**
  (`rs274`); Endpunkte aller Bewegungen = Tracer. Start: `CYCLO_RS274=<build>/bin/rs274 pytest tests`
- `tests/test_gui_smoke.py` – Oberfläche offscreen: Maschine ein, Referenz, Programm wählen,
  NC-Start, Ausführungscursor läuft mit
- Maschinentest (manuell/CI): `CYCLO_AUTORUN=<programm.h> CYCLO_SCREENSHOT=<bild.png>` beim Start
  von `linuxcnc …/cyclo_F5-TT-AC.ini` → schaltet ein, referenziert, startet, fotografiert

## 8. Fahrplan

1. ✔ Gerüst: Repos, Oberfläche mit allen Bereichen, Dialog-Kern, Zyklus 200, Tracer-Simulation, Sim-Maschine
2. Oberfläche schärfen: Dialog-Eingabeführung (Formular-Editor, Schalter *Dialog-Editor*),
   Positionsanzeige-Varianten, Bezugspunkttabelle, Handrad/Tippen über HAL, Satzvorlauf
3. Zyklen: SL 14/20/21/22/23/24 (Kontur-Modul), Taschen/Zapfen 251–257, Bohren 201–209,
   Muster `PATTERN DEF`, Koordinatenumrechnungen
4. Abtragssimulation (Dexel) in Programmieren und Programmlauf
5. 5-Achs: ✔ `PLANE` (alle Arten, MOVE/TURN/STAY), ✔ Maschinenmodell; offen: `FUNCTION TCPM` Optionen, `M140`, `M144`
6. Kollision, ✔ CAD-Import über SolidCraft (STEP → Zyklen, von oben), Antastzyklen (4xx) mit Simulations-Tastsystem
