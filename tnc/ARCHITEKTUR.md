# linuxcncTNC – Architektur und Fahrplan

Ziel: Wer an einer TNC7 arbeitet, soll an seiner LinuxCNC-Fräse daheim genauso
weiterarbeiten können – gleiche Bereiche, gleiche Abläufe, Klartext mit Zyklen.
Unter der Oberfläche bleibt **LinuxCNC unverändert die Steuerung**: Bahnplanung,
Kinematik, Werkzeugkorrektur und Echtzeit laufen im Original, ausgeführt wird immer
echter LinuxCNC-G-Code.

> Eigene Gestaltung im TNC7-Aufbau. Logos, Original-Symbole und Bildschirmgrafiken des
> Steuerungsherstellers werden nicht kopiert; "Heidenhain", "TNC" und "Klartext" werden
> nur beschreibend für die Kompatibilität verwendet.

## 1. Schichten

```
┌───────────────────────────── tnc7 (Python/PyQt5, DISPLAY = tnc7) ─────────────────────────────┐
│ TNC-Leiste │ Informationsleiste · Anwendungsleiste · Arbeitsbereiche · Funktionsleiste │ Hersteller│
│            │ Positionen | Programm | Simulation | Status | Tastatur | Tabellen | Dateien │  -leiste  │
└──────┬───────────────────────────┬───────────────────────────────┬────────────────────────────┘
       │ Klartext (.h)             │ Bahn/Vorschau                 │ Status, Befehle
┌──────▼────────────┐   G-Code   ┌─▼──────────────────┐     ┌──────▼───────────────────────┐
│ klartext/         │──(.ngc)──▶ │ sim/               │     │ backend/                     │
│ Parser            │  +Satz-    │ Tracer (Vorschau)  │     │ lcnc.py: linuxcnc.stat/      │
│ Übersetzer        │  zuordnung │ Abtrag (Dexel) *   │     │          command/error       │
│ Zyklus-Registry   │            │ Kollision (DCM) *  │     │ mock.py: ohne LinuxCNC       │
└──────┬────────────┘            └─────────┬──────────┘     └──────┬───────────────────────┘
       │ CALL o<tnc_cyclNNN>               │ Netze, Abstände       │ NML
┌──────▼────────────┐            ┌─────────▼──────────┐     ┌──────▼───────────────────────┐
│ tnc/ngc/*.ngc     │            │ solidcraft/ (Rust) │     │ LinuxCNC (unverändert):      │
│ Zyklen als        │            │ B-Rep-Kern, STEP,  │     │ rs274ngc-Interpreter, task,  │
│ O-Wort-Unterprog. │            │ Booleans, Abstand *│     │ motion, Kinematik, HAL       │
└───────────────────┘            └────────────────────┘     └──────────────────────────────┘
                                                                        * = in Arbeit / geplant
```

## 2. Oberfläche (`tnc/tnc7/gui`)

Aufbau wie TNC7 (Benutzerhandbuch *Programmieren und Testen*, Kap. 3.5/3.6):

| Bereich | Umsetzung |
|---|---|
| 1 TNC-Leiste | `frame.TncBar`: Zurück, Betriebsarten, Status, Taschenrechner, Tastatur, Einstellungen (Hell/Dunkel, Schriftgröße), Uhr |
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
| Tabellen | Werkzeugverwaltung | Werkzeugtabelle in TNC-Spalten (T, NAME, L, R, P) ↔ LinuxCNC `.tbl` |
| Programmieren | ein Reiter je Programm | Programm (Klartext ⇄ G-Code), Simulation, Tastatur |
| Manuell | Handbetrieb, MDI, Referenz anfahren | Positionen, Status, Simulation, MDI-Programm `$mdi.h` |
| Programmlauf | Programmlauf | Positionen, Programm mit Ausführungscursor, Simulation, Status |

Warum eigenständiges PyQt5 statt qtvcp-Screen: Der TNC7-Aufbau (Betriebsart → Anwendungen →
frei kombinierbare Arbeitsbereiche) passt schlecht in eine feste `.ui`-Datei. Die Oberfläche
spricht nur mit `backend.Backend`; dadurch läuft sie auch ohne LinuxCNC (`--mock`) und ist
testbar. qtvcp-Widgets (z. B. Kamera, HAL-Anzeigen) können später als Arbeitsbereich
eingebettet werden.

## 3. Klartext → LinuxCNC-G-Code (`tnc/tnc7/klartext`)

**Ablauf:** Parser (Sätze mit Quellzeile, `~`-Fortsetzung, Kommentare) → Übersetzer →
G-Code + `blockmap` (G-Code-Zeile → Klartext-Zeile). Die `blockmap` treibt Ausführungscursor,
Einzelsatz, Fehlermarken und später den Satzvorlauf.

| Klartext | LinuxCNC | Hinweis |
|---|---|---|
| `Q1`, `QL1`, `QR1` | `#<_q1>`, `#<ql1>`, `#<_qr1>` | Laufzeitauswertung, Formeln mit SIN/SQ/… |
| `L X+10 IY+5 RL F200` | `G1 G41 X10 Y[#5421+5] F200` | inkremental statisch gerechnet, sonst über #5420.. |
| `FMAX` / `FAUTO` | `G0` / `F#<_tnc_fauto>` | FMAX satzweise wie an der TNC |
| `CC` + `C … DR±` | `G3`/`G2` mit I/J | |
| `CR … R± DR±` | `G2`/`G3 R±` | |
| `RND`, `CHF` | Tangentialpunkte berechnet | zwischen Geraden; Bögen folgen mit Kontur-Modul |
| `TOOL CALL n Z S F DL DR` | `T n M6`, `G43 H n`, `G43.2`, `G41.1 D[#5410+2·DR]` | Werkzeugnamen über Tabelle |
| `LBL n … LBL 0` (nach M30) | `o<lbl_n> sub` … `endsub` | Unterprogramme stehen vorn in der Datei |
| `LBL n … CALL LBL n REP k` | `oNNN repeat [k+1]` | Programmteil-Wiederholung |
| `CYCL DEF 200 …` | `#<_q200> = …` | Zyklusparameter = Q-Parameter, wie an der TNC |
| `CYCL CALL` / `M99` | `o<tnc_cycl200> call` | Zyklus-Unterprogramm wird in die erzeugte Datei eingebettet: eindeutige Zeilennummern → Cursor bleibt während des Zyklus auf dem Aufrufsatz |
| `M128` / `FUNCTION TCPM` | `M428` (konfigurierbar `[TNC] M128`) | |
| `M13` / `M14` | `M3 M8` / `M4 M8` | M-Funktionen mit Satzende-Wirkung nach der Bewegung |
| `/` Satz | `o if [#<_tnc_skip> EQ 0]` | Ausblendsatz |

Übersetzungsfehler werden gesammelt (nie Absturz), im Editor rot markiert und sperren NC-Start.

**Zyklen** – zwei Umsetzungsarten (`cycles.py`):
1. **`ngc`** – Zyklus als LinuxCNC-Unterprogramm `tnc/ngc/tnc_cyclNNN.ngc`, liest die
   Q-Parameter zur Laufzeit. Für alles, was ohne Geometrieberechnung auskommt:
   Bohren 200–209, 240, Gewinde 206/207/209, Taschen/Zapfen 251–258, Planfräsen 232/233,
   Muster 220/221, Koordinatenumrechnung 7/8/10/11/26 (über G52/G10, G68 bzw. Skalierung).
   Fertig: **200**.
2. **`python`** – Bahn wird beim Übersetzen berechnet und als G-Code eingesetzt.
   Für SL-/OCM-Zyklen (14, 20–24, 25, 270–275): Kontur aus `LBL` sammeln → Polygon mit
   Bögen → Versatz/Ausräumen mit Clipper (`pyclipper`) → Bahnen mit Zustellung, Eintauchen
   (senkrecht/helix/pendelnd nach `ANGLE`/`LCUTS`), Schlichtaufmaß. Parameter und
   Formulare sind bereits hinterlegt; **Zyklus 22** ist der nächste Schritt.

**Offene Klartext-Punkte und Lösungsweg**
- *Sprünge* `FN 9–12 … GOTO LBL`: LinuxCNC kennt kein GOTO. Lösung: Programm mit Sprüngen
  wird als Zustandsautomat übersetzt (`o1 while [#<_tnc_pc> NE -1]` + `if`-Kette je Label) –
  damit ist jeder Sprung abbildbar, strukturierte Fälle werden direkt zu `if`/`while`.
- `PLANE SPATIAL/PROJECTED/EULER/VECTOR`, `PLANE RESET`, `M144`: über die
  Tilted-Work-Plane-Remaps von LinuxCNC 2.10 (`G68.2`/`G53.x`, Vorlage
  `configs/sim/axis/vismach/5axis/bridgemill`).
- `CT`, Polarkoordinaten `LP/CP/PA/PR`, FK-Programmierung: Kontur-Modul mit statischer Geometrie.
- `TRANS DATUM`, `ROT`, `SCALE`, `MIRROR`: G52, G68, Skalierung über Remap.
- DIN/ISO-Programme (`.i`) abarbeiten: eigener kleiner Übersetzer, G-Code-nah.

**Direkter G-Code**: `.ngc`-Dateien öffnet *Programmieren* als LinuxCNC-Editor mit gleicher
Simulation. Später: Zyklen auch dort als Formular einfügbar (`o<tnc_cycl200> call` +
Q-Zuweisungen).

## 4. Simulation (`tnc/tnc7/sim`)

| Stufe | Inhalt | Technik |
|---|---|---|
| 1 ✔ | Linienmodell, Rohteil (BLK FORM), abgefahrene Bahn, Werkzeug live | `tracer.py` (eigener RS274-Tracer, auch ohne LinuxCNC) |
| 1b | Abgleich mit Original-Interpreter | LinuxCNC-Modul `gcode` (wie Axis); Test-Suite vergleicht Tracer ↔ `gcode` |
| 2 | **Abtragssimulation** wie TNC-Testgrafik (Werkstück, Werkzeug, Restmaterial) | Tri-Dexel-Modell (3+2- und 5-Achs-fähig), Rechenkern in Rust neben SolidCraft, Darstellung OpenGL |
| 3 | **Maschinenmodell**, Arbeitsraum, Endschalter | Kinematikbeschreibung aus INI/HAL; vismach-Modelle der Sim-Maschine; später eigenes Modellformat |
| 4 | **Kollisionsüberwachung** (DCM-ähnlich) | Netze von Maschine, Spannmittel, Werkzeug/Halter; Abstandsabfragen (parry3d/SolidCraft-Kern), Vorab im Test, online über HAL-Komponente |
| 5 | Soll-Ist-Vergleich mit CAD | SolidCraft-Booleans: CAD-Fertigteil minus simuliertes Werkstück |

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
für die GUI); (2) eigenes Crate `tnc-bridge` im SolidCraft-Workspace mit **pyo3**-Bindings für
direkte Aufrufe aus Python (Netz holen, Kontur extrahieren, Abstand).

## 6. Test-Maschine (`configs/sim/tnc/tnc7_5achs`)

XYZ + A (Schwenkbrücke) + C (Rundtisch), `xyzac-trt-kins` mit Umschaltung:
`M129`→`M429` (Achsen direkt), `M128`→`M428` (TCP). 3D-Maschinenmodell über vismach,
reine Software (`basic_sim.tcl`). Zum Vergleich dieselbe Maschine mit Axis
(`tnc7_5achs_axis.ini`). Klartext ist in Axis über `[FILTER] h = klartext2ngc` ladbar.

## 7. Verifikation

- `tests/test_klartext.py` – Übersetzer (Bahn, Q-Parameter, RND/CHF, LBL/REP, Zyklen, Fehler)
- `tests/test_against_linuxcnc.py` – erzeugter G-Code läuft durch den **Original-Interpreter**
  (`rs274`); Endpunkte aller Bewegungen = Tracer. Start: `TNC_RS274=<build>/bin/rs274 pytest tests`
- `tests/test_gui_smoke.py` – Oberfläche offscreen: Maschine ein, Referenz, Programm wählen,
  NC-Start, Ausführungscursor läuft mit
- Maschinentest (manuell/CI): `TNC7_AUTORUN=<programm.h> TNC7_SCREENSHOT=<bild.png>` beim Start
  von `linuxcnc …/tnc7_5achs.ini` → schaltet ein, referenziert, startet, fotografiert

## 8. Fahrplan

1. ✔ Gerüst: Repos, Oberfläche mit allen Bereichen, Klartext-Kern, Zyklus 200, Tracer-Simulation, Sim-Maschine
2. Oberfläche schärfen: Klartext-Dialogführung (Formular-Editor, Schalter *Klartext-Editor*),
   Positionsanzeige-Varianten, Bezugspunkttabelle, Handrad/Tippen über HAL, Satzvorlauf
3. Zyklen: SL 14/20/21/22/23/24 (Kontur-Modul), Taschen/Zapfen 251–257, Bohren 201–209,
   Muster `PATTERN DEF`, Koordinatenumrechnungen
4. Abtragssimulation (Dexel) in Programmieren und Programmlauf
5. 5-Achs: `PLANE`, `FUNCTION TCPM` vollständig, `M140`, Maschinenmodell
6. Kollision, CAD-Import über SolidCraft, Antastzyklen (4xx) mit Simulations-Tastsystem
