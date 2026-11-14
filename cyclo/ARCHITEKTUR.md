# LCNC-Cyclo – Architektur und Fahrplan

Ziel: Wer an einer TNC7 arbeitet, soll an seiner LinuxCNC-Fräse daheim genauso
weiterarbeiten können – gleiche Bereiche, gleiche Abläufe, Klartext mit Zyklen.
Unter der Oberfläche bleibt **LinuxCNC unverändert die Steuerung**: Bahnplanung,
Kinematik, Werkzeugkorrektur und Echtzeit laufen im Original, ausgeführt wird immer
echter LinuxCNC-G-Code.

> Eigene Gestaltung im TNC7-Aufbau. Logos, Original-Symbole und Bildschirmgrafiken des
> Steuerungsherstellers werden nicht kopiert; "Heidenhain", "CYCLO" und "Klartext" werden
> nur beschreibend für die Kompatibilität verwendet.

## 1. Schichten

```
┌───────────────────────────── cyclo (Python/PyQt5, DISPLAY = lcnc-cyclo) ─────────────────────────────┐
│ TNC-Leiste │ Informationsleiste · Anwendungsleiste · Arbeitsbereiche · Funktionsleiste │ Hersteller│
│            │ Positionen | Programm | Simulation | Status | Tastatur | Tabellen | Dateien │  -leiste  │
└──────┬───────────────────────────┬───────────────────────────────┬────────────────────────────┘
       │ Klartext (.h)             │ Bahn/Vorschau                 │ Status, Befehle
┌──────▼────────────┐   G-Code   ┌─▼──────────────────┐     ┌──────▼───────────────────────┐
│ dialog/         │──(.ngc)──▶ │ sim/               │     │ backend/                     │
│ Parser            │  +Satz-    │ Tracer (Vorschau)  │     │ lcnc.py: linuxcnc.stat/      │
│ Übersetzer        │  zuordnung │ Abtrag (Dexel) *   │     │          command/error       │
│ Zyklus-Registry   │            │ Kollision (DCM) *  │     │ mock.py: ohne LinuxCNC       │
└──────┬────────────┘            └─────────┬──────────┘     └──────┬───────────────────────┘
       │ CALL o<cyclo_cyclNNN>               │ Netze, Abstände       │ NML
┌──────▼────────────┐            ┌─────────▼──────────┐     ┌──────▼───────────────────────┐
│ cyclo/ngc/*.ngc     │            │ solidcraft/ (Rust) │     │ LinuxCNC (unverändert):      │
│ Zyklen als        │            │ B-Rep-Kern, STEP,  │     │ rs274ngc-Interpreter, task,  │
│ O-Wort-Unterprog. │            │ Booleans, Abstand *│     │ motion, Kinematik, HAL       │
└───────────────────┘            └────────────────────┘     └──────────────────────────────┘
                                                                        * = in Arbeit / geplant
```

## 2. Oberfläche (`cyclo/cyclo/gui`)

Aufbau wie TNC7 (Benutzerhandbuch *Programmieren und Testen*, Kap. 3.5/3.6):

| Bereich | Umsetzung |
|---|---|
| 1 TNC-Leiste | `frame.ModeBar`: Zurück, Betriebsarten, Status, Taschenrechner, Tastatur, Einstellungen (Hell/Dunkel, Schriftgröße), Uhr |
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
| Tabellen | Werkzeugverwaltung, Bezugspunkte | Werkzeugtabelle in TNC-Spalten (T, NAME, L, R, P) ↔ LinuxCNC `.tbl`; Bezugspunkttabelle (PRESET) 0…8 = G54…G59.3 |
| Programmieren | ein Reiter je Programm | Programm (Klartext ⇄ G-Code), Simulation, Tastatur |
| Manuell | Handbetrieb, MDI, Referenz anfahren | Positionen, Bezugspunkt setzen, Status, Simulation; MDI in Klartext (`$mdi.h`) oder LinuxCNC-G-Code (`$mdi.ngc` + MDI-Zeile mit Verlauf) |
| Programmlauf | Programmlauf | Positionen, Programm mit Ausführungscursor, Simulation, Status |

**Klartext-Dialog wie an der TNC** (`dialog/guided.py`, `gui/keys.py`, `gui/program.py`): Schalter
*Klartext-Editor* im Programm. Funktionstasten beginnen einen neuen Satz unter der Cursorzeile
(Satznummern werden nachgezogen), die Dialogzeile fragt die Parameter ab (L: Koordinaten →
Radiuskorr. → Vorschub → M). ENT übernimmt (leer = Vorgabe der Frage, z. B. R0 / FMAX), NO ENT lässt
weg, END beendet den Satz und ergänzt Vorgaben – in einer Kontur mit RL/RR bleiben R und F modal.
Enter auf einem vorhandenen Satz ändert ihn Parameter für Parameter, DEL löscht ihn. Alle Tasten sind
**Aktionen** (`keys.ACTIONS`): PC-Tastatur (Belegung in `[CYCLO_KEYS]` änderbar), Bildschirm-Tastatur
im TNC-Tastenfeld-Aufbau und später die Heidenhain-Matrixtastatur lösen dieselben Aktionen aus.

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

**Heidenhain-Tastatur** (`firmware/te420_giga`, `gui/matrixkbd.py`): TE 420 an Arduino Giga R1 als
USB-Verbundgerät – Schreibmaschinen-/Zifferntasten, ENT/END/DEL und Pfeile als USB-Tastatur (im ganzen
Betriebssystem), TNC-Funktions- und Betriebsarttasten sowie die Override-Potis als Ereigniszeilen über
USB-Seriell, von der Oberfläche per QSocketNotifier gelesen und auf dieselben Aktionen wie PC- und
Bildschirmtastatur abgebildet (Zuordnung in `[CYCLO_KEYBOARD]`). Not-Aus und NC-Start bleiben auf der
Maschinentafel.

Warum eigenständiges PyQt5 statt qtvcp-Screen: Der TNC7-Aufbau (Betriebsart → Anwendungen →
frei kombinierbare Arbeitsbereiche) passt schlecht in eine feste `.ui`-Datei. Die Oberfläche
spricht nur mit `backend.Backend`; dadurch läuft sie auch ohne LinuxCNC (`--mock`) und ist
testbar. qtvcp-Widgets (z. B. Kamera, HAL-Anzeigen) können später als Arbeitsbereich
eingebettet werden.

## 3. Klartext → LinuxCNC-G-Code (`cyclo/cyclo/klartext`)

**Ablauf:** Parser (Sätze mit Quellzeile, `~`-Fortsetzung, Kommentare) → Übersetzer →
G-Code + `blockmap` (G-Code-Zeile → Klartext-Zeile). Die `blockmap` treibt Ausführungscursor,
Einzelsatz, Fehlermarken und später den Satzvorlauf.

| Klartext | LinuxCNC | Hinweis |
|---|---|---|
| `Q1`, `QL1`, `QR1` | `#<_q1>`, `#<ql1>`, `#<_qr1>` | Laufzeitauswertung, Formeln mit SIN/SQ/… |
| `L X+10 IY+5 RL F200` | `G1 G41 X10 Y[#5421+5] F200` | inkremental statisch gerechnet, sonst über #5420.. |
| `FMAX` / `FAUTO` | `G0` / `F#<_cyclo_fauto>` | FMAX satzweise wie an der TNC |
| `CC` + `C … DR±` | `G3`/`G2` mit I/J | |
| `CR … R± DR±` | `G2`/`G3 R±` | |
| `RND`, `CHF` | Tangentialpunkte berechnet | zwischen Geraden; Bögen folgen mit Kontur-Modul |
| `TOOL CALL n Z S F DL DR` | `T n M6`, `G43 H n`, `G43.2`, `G41.1 D[#5410+2·DR]` | Werkzeugnamen über Tabelle |
| `LBL n … LBL 0` (nach M30) | `o<lbl_n> sub` … `endsub` | Unterprogramme stehen vorn in der Datei |
| `LBL n … CALL LBL n REP k` | `oNNN repeat [k+1]` | Programmteil-Wiederholung |
| `CYCL DEF 200 …` | `#<_q200> = …` | Zyklusparameter = Q-Parameter, wie an der TNC |
| `CYCL CALL` / `M99` | `o<cyclo_cycl200> call` | Zyklus-Unterprogramm wird in die erzeugte Datei eingebettet: eindeutige Zeilennummern → Cursor bleibt während des Zyklus auf dem Aufrufsatz |
| `M128` / `FUNCTION TCPM` | `M428` (konfigurierbar `[CYCLO] M128`) | |
| `PLANE SPATIAL SPA SPB SPC` | `G68.2 P1 Q123 I J K` | Raumwinkel um feste Achsen (nativ in LinuxCNC) |
| `PLANE EULER EULPR EULNU EULROT` | `G68.2 P0 Q313 I J K` | Euler-Winkel |
| `PLANE VECTOR` / `POINTS` / `PROJECTED` | `G68.2 P3 Q1 …` + `G68.2 P3 Q2 …` | Basis- und Normalenvektor; Basis wird wie an der TNC in die Ebene projiziert, Ursprung bleibt der aktive Nullpunkt |
| `PLANE RELATIV SPx` | `G68.4 P1 …` (ohne aktive Ebene `G68.2`) | inkrementell auf die aktive Ebene |
| `PLANE AXIAL B` | `G68.2 P1 … J[−B]` | Achswinkel als Raumwinkel, Vorzeichen je Maschine `axial_signs` |
| `… MOVE` / `TURN` / `STAY` | `G53.6` / `G53.1` / `G53.2` + `#<_q120..122>` | Lösung der Kinematik (`kins_ops.tool`), Q120–Q122 wie TNC |
| `SEQ+`/`SEQ−` (`SYM±`), `TABLE ROT`, `MB MAX`/`MBn` | `P1`/`P2`, `Q1`, `G53 G0 Z0`/`G91 G0 Z` | Rückzug vor dem Schwenken |
| `PLANE RESET [MOVE/TURN]` | `G69` (+ Drehachsen auf 0) | `M428` wird vor der Ebene eingeschaltet und mit `RESET` wieder aus |
| `M13` / `M14` | `M3 M8` / `M4 M8` | M-Funktionen mit Satzende-Wirkung nach der Bewegung |
| `/` Satz | `o if [#<_cyclo_skip> EQ 0]` | Ausblendsatz |

Übersetzungsfehler werden gesammelt (nie Absturz), im Editor rot markiert und sperren NC-Start.

**Zyklen** – Katalog aller 118 TNC7-Zyklen in `dialog/data/zyklen_tnc7.json`
(aus dem Zyklen-Handbuch extrahiert mit `tools/extract_cycles.py`: Dialogfrage,
Eingabebereich, inkremental/absolut, Auswahlwerte, Kurzname, Beispielwert – keine
Beschreibungstexte). Umsetzungsarten (`cycles.py`):
1. **`ngc`** – LinuxCNC-Unterprogramm `cyclo/ngc/cyclo_cyclNNN.ngc`, liest die Q-Parameter zur
   Laufzeit: **200**.
2. **`python`** – Bahn wird beim Übersetzen berechnet (`cyclegen.py`, `slcycles.py`) und als
   eingebettetes O-Unterprogramm **relativ zur Aufrufposition** (`#5420/#5421`) ausgegeben:
   **201–209, 240, 241, 262–265, 267** (Bohren, Rückwärtssenken, Einlippen-Tiefbohren, Gewindefräsen innen/außen),
   **251, 252, 253, 254, 256, 257, 258, 232, 233** (Taschen, Nuten, Zapfen, Vieleck, Planen),
   **14, 20, 21, 22, 23, 24, 25** (SL: Taschen/Inseln mit pyclipper, Kontur-Modul `contour.py`
   für L/CC/C/CR/CT/RND/CHF),
   **272, 273, 274, 277** (OCM Schruppen/Schlichten Tiefe/Seite/Anfasen, `ocm.py`): Bereich aus
   einer OCM-Figur **1271/1272/1273/1278** (Tasche, Insel oder Planfläche, Q650) mit optionaler
   Begrenzung **1281/1282**, oder aus Zyklus 14 + **271** (Q569=1: erste Kontur = Begrenzung).
   Annäherung: die TNC-Trochoidalbahn wird durch konstante Eingriffsbreite k = Q370·R über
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
   umgerechnet, Reihenfolge wie TNC: Spiegeln am Nullpunkt, dann Maßfaktor um CC; dafür werden
   Unterprogramme an der Aufrufstelle eingesetzt), **9, 10** (G10 L2 R), **12, 13** (M19), **32** (G64 P), **247**
   (G54…), **270** (Konturzug-Daten), **271, 1271–1278, 1281/1282** (OCM-Daten), **220, 221** (Muster), `PATTERN DEF` POS/ROW/PAT/FRAME/CIRC/PITCHCIRC +
   `CYCL CALL PAT`, `TRANS DATUM` (G52).
Offen: 18 Gewindeschneiden (G33.1), 276 Konturzug 3D, 224 DataMatrix,
Zylindermantel 27–29/39, Antastzyklen.

**Dialogführung mit Hilfsbildern** (`gui/cycleform.py`, `gui/helpimages.py`): Steht der
Cursor auf einem `CYCL DEF`, zeigt der Arbeitsbereich *Formular* alle Parameter. Der aktive
Parameter zeigt Dialogfrage, Eingabebereich, Auswahlwerte und ein eigenes Hilfsbild, in dem
das zugehörige Maß orange hervorgehoben ist (Familien: Bohren/Gewinde, Rechteck-/Kreis-
tasche, Zapfen, Nut, runde Nut, Vieleck, Planen, Gewindefräsen innen/außen, Rückwärtssenken,
Muster Kreis/Linien, SL-Kontur, OCM-Begrenzung, Gravieren, Koordinatenumrechnung). Enter = nächster Parameter, Werte gehen sofort in den NC-Satz,
Bereichsverletzungen werden rot markiert.

**Offene Klartext-Punkte und Lösungsweg**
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
| 3 ✔ | **Maschinenmodell**, Arbeitsraum, Endschalter | `machines/` (gemeinsame Beschreibung für vismach + TNC-Ansicht), `machinecheck.py` prüft Endschalter je Bahnpunkt |
| 4 ✔ (einfach) | **Kollision** | Eilgang im Material, Schaft/Halter über LCUTS, Werkzeug unter Rohteil; Maschinenbauteile Kopf/Schlitten/Werkzeug gegen Tisch/Sattel/Rohteil (Hüllquader). Exakte Netze (parry3d/SolidCraft) und Spannmittel folgen |
| 5 ✔ (STL) | Soll-Ist-Vergleich | STL-Fertigteil rastern, Differenz farbig (gelb/rot Restmaterial, blau zu tief). STEP über SolidCraft folgt |

## 5. SolidCraft als CAD-Kern (`solidcraft/`)

Per `git subtree` eingebunden (Upstream-Stand im Branch `solidcraft-upstream`, Aktualisieren:
`git subtree pull --prefix=solidcraft <url> main --squash`). Lizenz: Geometrie-/IO-Code MIT/Apache.
Die **Optik** (UI-Kit, Theme, Symbole, Name) steht unter der *SolidCraft Brand Licence* – wir
nutzen nur Kern und Import/Export, nicht das Aussehen.

Aufgaben im Projekt:
- CAD-Import wie *CAD-Viewer/CAD-Import*: STEP/IGES öffnen, Konturen und Bohrpositionen
  auswählen → Klartext (`LBL`-Konturen, `PATTERN DEF`).
- Rohteil/Fertigteil als Datei (`BLK FORM FILE`), Spannmittel für Kollisionsprüfung.
- Booleans/Abstände für Abtrag-Nachbereitung, STL-Export des simulierten Werkstücks.

Anbindung in zwei Stufen: (1) `solidcraft-cli` als Prozess (Skripte/JSON, kein Build-Zwang
für die GUI); (2) eigenes Crate `cyclo-bridge` im SolidCraft-Workspace mit **pyo3**-Bindings für
direkte Aufrufe aus Python (Netz holen, Kontur extrahieren, Abstand).

## 6. Test-Maschinen

**`configs/sim/cyclo/cyclo_4achs_xyzb`** – Modell der eigenen Fräse: Fahrständer, Tisch X 1000,
Sattel Y 500, Z 700, Schwenkkopf B ±180° (Achse ∥ Y), Pivotlänge 150 mm. Neue Kinematik
`src/emc/kinematics/xyzbh-kins.c` (switchkins: Identität ↔ TCP über M429/M428, auf der
Steuerung nachgerechnet). Geometrie in `cyclo/cyclo/machines`.

**`configs/sim/cyclo/cyclo_slayer1000`** – die echte Maschine: Achsen, Verfahrwege, 5axiskins
(`coordinates=xyzbcw`, C/W nur Kinematik), Pivot 103,757 mm und M428/M429 wie in
`Slayer_1000.ini/.hal`; 3D-Modell aus `4achs.step` als STL je Baugruppe
(`cyclo/cyclo/machines/slayer1000`, Werkzeug `cyclo/tools/step2stl.py`), gemeinsam für vismach
(`cyclo/bin/cyclo_vismach.py <modell>`), Maschinenansicht und Kollisionsprüfung (Netzpunkte).
In der Sim mit PLANE-Beispiel ausgeführt (SPB+30 → B−30, C bleibt 0).

**`configs/sim/cyclo/cyclo_5achs`**

XYZ + A (Schwenkbrücke) + C (Rundtisch), `xyzac-trt-kins` mit Umschaltung:
`M129`→`M429` (Achsen direkt), `M128`→`M428` (TCP). 3D-Maschinenmodell über vismach,
reine Software (`basic_sim.tcl`). Zum Vergleich dieselbe Maschine mit Axis
(`cyclo_5achs_axis.ini`). Klartext ist in Axis über `[FILTER] h = dialog2ngc` ladbar.

## 7. Verifikation

- `tests/test_dialog.py` – Übersetzer (Bahn, Q-Parameter, RND/CHF, LBL/REP, Zyklen, Fehler)
- `tests/test_against_linuxcnc.py` – erzeugter G-Code läuft durch den **Original-Interpreter**
  (`rs274`); Endpunkte aller Bewegungen = Tracer. Start: `CYCLO_RS274=<build>/bin/rs274 pytest tests`
- `tests/test_gui_smoke.py` – Oberfläche offscreen: Maschine ein, Referenz, Programm wählen,
  NC-Start, Ausführungscursor läuft mit
- Maschinentest (manuell/CI): `CYCLO_AUTORUN=<programm.h> CYCLO_SCREENSHOT=<bild.png>` beim Start
  von `linuxcnc …/cyclo_5achs.ini` → schaltet ein, referenziert, startet, fotografiert

## 8. Fahrplan

1. ✔ Gerüst: Repos, Oberfläche mit allen Bereichen, Klartext-Kern, Zyklus 200, Tracer-Simulation, Sim-Maschine
2. Oberfläche schärfen: Klartext-Dialogführung (Formular-Editor, Schalter *Klartext-Editor*),
   Positionsanzeige-Varianten, Bezugspunkttabelle, Handrad/Tippen über HAL, Satzvorlauf
3. Zyklen: SL 14/20/21/22/23/24 (Kontur-Modul), Taschen/Zapfen 251–257, Bohren 201–209,
   Muster `PATTERN DEF`, Koordinatenumrechnungen
4. Abtragssimulation (Dexel) in Programmieren und Programmlauf
5. 5-Achs: ✔ `PLANE` (alle Arten, MOVE/TURN/STAY), ✔ Maschinenmodell; offen: `FUNCTION TCPM` Optionen, `M140`, `M144`
6. Kollision, CAD-Import über SolidCraft, Antastzyklen (4xx) mit Simulations-Tastsystem
