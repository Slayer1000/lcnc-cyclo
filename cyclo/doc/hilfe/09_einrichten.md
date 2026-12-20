# Einrichten

[← Inhalt](README.md)

## Starten

**Mit LinuxCNC:** In der INI der Maschine

```ini
[DISPLAY]
DISPLAY = lcnc-cyclo
```

und mit `cyclo-start meine_maschine.ini` starten (oder wie gewohnt `linuxcnc meine_maschine.ini`;
`cyclo-start` kann zusätzlich einen [Schritt vor dem Start](#schritt-vor-dem-start) zeigen). Fertige Konfigurationen unter `configs/sim/cyclo/`:

| Konfiguration | Maschine |
|---|---|
| `cyclo_MikronSIM/cyclo_MikronSIM.ini` | Mikron VCE 1000: X 1025, Y 524, Z 580, B-Schwenkkopf ±120°, xyzbh-kins, Pivot 103,757 mm, manueller Werkzeugwechsel |
| `cyclo_4achs_xyzb/cyclo_4achs.ini` | Modell Fahrständer XYZ + B-Kopf (Kinematik `xyzbh-kins`) |
| `cyclo_F3/cyclo_F3.ini` | F3: 3-Achs-Fräse (Kreuztisch), Beispielteil Deckel |
| `cyclo_F4-T-C/cyclo_F4-T-C.ini` | F4-T-C: XYZ + Rundtisch C, Beispielteil Flansch |
| `cyclo_F4-T-A/cyclo_F4-T-A.ini` | F4-T-A: XYZ + liegender Teilapparat A, Beispielteil Vierkantwelle |
| `cyclo_F5-TT-AC/cyclo_F5-TT-AC.ini` | F5-TT-AC: XYZ + Schwenkbrücke A + Rundtisch C (`xyzac-trt-kins`), Beispielteil Fasenblock |
| `cyclo_F5-TT-BC/cyclo_F5-TT-BC.ini` | F5-TT-BC: XYZ + Schwenkwiege B + Rundtisch C (`xyzbc-trt-kins`), Beispielteil Fasenblock |
| `cyclo_F5-KK-CB-G/cyclo_F5-KK-CB-G.ini` | F5-KK-CB-G: XYZ + Gabelkopf C/B (`5axiskins`), Beispielteil Fasenblock |
| `cyclo_F5-KT-BC/cyclo_F5-KT-BC.ini` | F5-KT-BC: XYZ + Schwenkkopf B + Rundtisch C (`maxkins`, immer TCP), Beispielteil Fasenblock |
| `cyclo_F4-K-A/cyclo_F4-K-A.ini` | F4-K-A: XYZ + Schwenkkopf A (`cyclokins`), Beispielteil Fasenblock |
| `cyclo_F5-KK-CA-G/cyclo_F5-KK-CA-G.ini` | F5-KK-CA-G: XYZ + Gabelkopf C/A (`cyclokins`), Beispielteil Fasenblock |
| `cyclo_F5-KK-CB-E/cyclo_F5-KK-CB-E.ini` | F5-KK-CB-E: XYZ + einseitiger Kopf C/B (`cyclokins`), Beispielteil Fasenblock |
| `cyclo_F5-KK-CA-E/cyclo_F5-KK-CA-E.ini` | F5-KK-CA-E: XYZ + einseitiger Kopf C/A (`cyclokins`), Beispielteil Fasenblock |
| `cyclo_F5-KT-AC/cyclo_F5-KT-AC.ini` | F5-KT-AC: XYZ + Schwenkkopf A + Rundtisch C (`cyclokins`), Beispielteil Fasenblock |
| `cyclo_F5-KT-BA/cyclo_F5-KT-BA.ini` | F5-KT-BA: XYZ + Schwenkkopf B + Teilapparat A (`cyclokins`), Beispielteil Fasenblock |
| `cyclo_F5-KT-B45C/cyclo_F5-KT-B45C.ini` | F5-KT-B45C: XYZ + Nutationskopf 45° + Rundtisch C (`cyclokins`), Beispielteil Fasenblock |
| `cyclo_F5-TT-B45C/cyclo_F5-TT-B45C.ini` | F5-TT-B45C: XYZ + Nutationstisch 45° mit Rundtisch C (`cyclokins`), Beispielteil Fasenblock |
| `cyclo_FD5-KT-AC/cyclo_FD5-KT-AC.ini` | FD5-KT-AC: wie F5-KT-AC, Rundtisch C auch als Drehspindel, Beispielteil Drehteil |
| `cyclo_FD5-KT-BC/cyclo_FD5-KT-BC.ini` | FD5-KT-BC: wie F5-KT-BC (`maxkins`), Rundtisch C auch als Drehspindel, Beispielteil Drehteil |
| `cyclo_FD5-KT-B45C/cyclo_FD5-KT-B45C.ini` | FD5-KT-B45C: wie F5-KT-B45C, Rundtisch C auch als Drehspindel, Beispielteil Drehteil |
| `cyclo_FD5-TT-AC/cyclo_FD5-TT-AC.ini` | FD5-TT-AC: wie F5-TT-AC, Rundtisch C auch als Drehspindel, Beispielteil Drehteil |
| `cyclo_FD5-TT-BC/cyclo_FD5-TT-BC.ini` | FD5-TT-BC: wie F5-TT-BC, Rundtisch C auch als Drehspindel, Beispielteil Drehteil |
| `cyclo_FD5-TT-B45C/cyclo_FD5-TT-B45C.ini` | FD5-TT-B45C: wie F5-TT-B45C, Rundtisch C auch als Drehspindel, Beispielteil Drehteil |
| `cyclo_D4-R-XYZC/cyclo_D4-R-XYZC.ini` | D4-R-XYZC: Drehmaschine mit Revolver X/Y/Z und Spindel C (trivkins), Beispielteil Welle |
| `cyclo_D4-R-XZC/cyclo_D4-R-XZC.ini` | D4-R-XZC: Drehmaschine mit Revolver X/Z und Spindel C (trivkins), Beispielteil Welle |
| `cyclo_FD5-KT-BC-L/cyclo_FD5-KT-BC-L.ini` | FD5-KT-BC-L: Dreh-Fräs-Zentrum, Fräskopf B über liegender Drehspindel C (`cyclokins`), Beispielteil Welle |
| `cyclo_F5-TT-AB-H/cyclo_F5-TT-AB-H.ini` | F5-TT-AB-H: Horizontal-BAZ (liegende Spindel), Schwenkbrücke A + Rundtisch B (`cyclokins`), Beispielteil Fasenwürfel |
| `cyclo_FD5-TT-AB-H/cyclo_FD5-TT-AB-H.ini` | FD5-TT-AB-H: wie F5-TT-AB-H, Rundtisch B auch als Drehspindel, Beispielteil Drehteil |
| `cyclo_F6-KKT-BC45-C/cyclo_F6-KKT-BC45-C.ini` | F6-KKT-BC45-C: 6-Achs, Plattenkopf B + Nutationsachse C45 (A) + Rundtisch C (`cyclokins`), Beispielteil Fasenblock |
| `cyclo_F6-KKT-B45C45-C/cyclo_F6-KKT-B45C45-C.ini` | F6-KKT-B45C45-C: 6-Achs, Doppel-Nutationskopf B45/C45 (B/A) + Rundtisch C, Beispielteil Fasenblock |
| `cyclo_F6-KKT-B45C45-C-ZH/cyclo_F6-KKT-B45C45-C-ZH.ini` | F6-KKT-B45C45-C-ZH: wie F6-KKT-B45C45-C, Z waagerecht, Planscheibe C, Beispielteil Fasenblock |
| `cyclo_F6-KKT-BC-C-ZH/cyclo_F6-KKT-BC-C-ZH.ini` | F6-KKT-BC-C-ZH: 6-Achs, Kopf B + Winkelkopf C90 (A), Z waagerecht, Planscheibe C, Beispielteil Fasenblock |
| `cyclo_F6-KKT-BC-C-H/cyclo_F6-KKT-BC-C-H.ini` | F6-KKT-BC-C-H: 6-Achs, Plattenkopf B + Winkelkopf C90 (A), Spindel waagerecht, Rundtisch C, Beispielteil Fasenblock |
| `cyclo_F6-KKT-CA-C/cyclo_F6-KKT-CA-C.ini` | F6-KKT-CA-C: 6-Achs, Gabelkopf C/A (Kopf-C heißt B) + Rundtisch C, Beispielteil Fasenblock |

Die Namen F3, F4-T-C … folgen dem Kinematik-Katalog. Jede Simulationsmaschine hat ein einfaches
3D-Modell (Maschinenansicht, Endschalter- und Kollisionsprüfung) und öffnet beim Start ihr Beispielteil
(`[DISPLAY] OPEN_FILE`, Vorlage aus `cyclo/examples/sim/`, beim ersten Start nach
`~/.lcnc-cyclo/beispiele/` kopiert). Startbefehl je Maschine: `cyclo-F3`, `cyclo-F4-T-C` usw.
Übersicht aller Simulationsmaschinen mit Bildern, Kurzbeschreibung und Einschränkungen: `configs/sim/cyclo/Simulationsmaschinen_DE.pdf` (neu erzeugen mit `python3 tools/sim_uebersicht.py`).
Kinematik-Katalog (Namensschema, schematisches Bild je Kinematik, LinuxCNC-Kinematik der Simulationsmaschine): `configs/sim/cyclo/Kinematiken_DE.pdf` (neu erzeugen mit `python3 tools/kinematik_katalog.py`).

**Drehen** (FD5-…, D4-…): In der Werkzeugtabelle gibt es die Typen *Drehmeißel außen* und *Drehmeißel innen
(Bohrstange)*. Mit einem Drehmeißel rechnet die Abtragssimulation das Werkstück als drehend (Rundtisch bzw.
Spindel C läuft), mit allen anderen Werkzeugen steht es. Bei den Drehmaschinen liegt die Spindelachse Z
waagerecht, X ist der Radius und zeigt in der Ansicht nach oben; das Werkzeug kommt von oben. Im
Abtragsbild ist bei liegender Spindel nur die obere Hälfte des Teils zu sehen. Werkzeuglängen sind bei den
Drehmaschinen 0 (Spitze = Bezugspunkt).

**6-Achs** (F6-…): Kopf und Tisch heißen im Katalog beide C. LinuxCNC kennt jeden Buchstaben nur einmal,
deshalb bleibt der Rundtisch C, die Kopfachsen heißen B (außen) und A (innen). Sechs Achsen für fünf
Freiheitsgrade: beim Anstellen (PLANE, TCPM) bleibt der Rundtisch stehen und der Kopf stellt an; nur wenn
der Kopf die Lage allein nicht erreicht, dreht der Rundtisch so wenig wie möglich mit. Wer den Rundtisch
bewusst drehen will, programmiert C direkt (Beispielteil: zwei Fasen mit C ±90°). Bei den Maschinen mit
waagerechter Spindel (-H, -BC-C-ZH) sind die Werkzeuglängen 0 und TCPM wird vor der ersten Bearbeitung
eingeschaltet.

**Ohne LinuxCNC** (Programmieren, Simulation, Bedienung üben):

```sh
cd cyclo
python3 -m cyclo --mock [--open examples/BOHREN_200.h] [--dark] [--font 12] [--size full]
```

| Option | Wirkung |
|---|---|
| `--mock` | simulierte Achsen statt LinuxCNC |
| `--open datei` | Programm im Programmieren öffnen |
| `--mode run` | Start-Betriebsart (`start`, `files`, `tables`, `program`, `manual`, `run`) |
| `--dark`, `--font n`, `--size BxH\|full` | Darstellung |

Umgebungsvariable `CYCLO_MACHINE=mikron` wählt das Maschinenmodell auch ohne INI.

## Eigene Maschine einbinden

So bringst du eine Maschine, die schon mit LinuxCNC läuft (z. B. mit Axis), unter LCNC-Cyclo.
**Die vorhandene Konfiguration wird nur kopiert, am Original wird nichts geändert** – die Maschine
startet danach weiter wie gewohnt mit der alten Oberfläche.

**1. Kopie anlegen**

```sh
cyclo-neue-maschine ~/linuxcnc/configs/meine_fraese/meine_fraese.ini   [name]
```

Das legt `~/linuxcnc/configs/cyclo_<name>/` an (ohne Name: Name der INI) und darin
`cyclo_<name>.ini`. In der Kopie wird angepasst:

| Was | Warum |
|---|---|
| `[DISPLAY] DISPLAY = lcnc-cyclo` | neue Oberfläche; der alte Eintrag bleibt als Kommentar stehen |
| PyVCP/GladeVCP-Panels und POSTGUI-HAL-Dateien mit Panel-Pins auskommentiert | die alten Panels gibt es unter LCNC-Cyclo nicht, LinuxCNC würde sonst beim Start abbrechen |
| `[FILTER]` für `.h` | Dialogprogramme laufen über `dialog2ngc` |
| `[RS274NGC] SUBROUTINE_PATH` | Zyklenordner von LCNC-Cyclo vorne angefügt |
| `[CYCLO]` | Arbeitsordner und auskommentierte Vorlagen für TCP und Maschinenmodell |
| Pfade | Pfade aus dem Ordner hinaus werden absolut; Nullpunkt-Datei und Werkzeugtabelle werden in die Kopie geholt, damit die Kopie nie in Dateien des Originals schreibt |

Das Skript listet jede Änderung auf; Zeilen mit **PRÜFEN** brauchen deine Aufmerksamkeit. Gibt es
den Zielordner schon, bricht es ab, statt etwas zu überschreiben.

**2. Ausgelassene Signale nachtragen**

Wurde eine POSTGUI-HAL-Datei auskommentiert, prüfen, ob darin außer Panel-Pins noch andere Signale
verbunden werden (Spindel, Kühlmittel, Taster …). Diese in eine eigene Datei in der Kopie übernehmen
und dort als `POSTGUI_HALFILE` eintragen. Bedienelemente und Anzeigen der alten Panels lassen sich als
[eigene Seiten unter Status](#eigene-seiten-unter-status) nachbauen.

**3. `[CYCLO]` ergänzen** (in `cyclo_<name>.ini`, siehe [INI-Einträge](#ini-eintrage))

* Maschine mit Schwenkachsen und TCP (switchkins): `M128`, `M129`, `TCP_PIN` passend zu den eigenen
  Remaps eintragen.
* `MACHINE_MODEL`: Es gibt bisher nur die Modelle `xyzb` und `mikron`. Ohne Eintrag fehlt nur die
  Maschinenansicht mit Kopf/Tisch-Kollision; Linien, Abtrag und Endschalterprüfung laufen trotzdem.
* `LANGUAGE = en` für englische Oberfläche.

**4. Starten**

```sh
cyclo-<name>
```

Der Befehl wird beim Übernehmen angelegt und bleibt bei `cyclo-update` erhalten.

**5. Erst trocken testen**

Bevor Material auf dem Tisch liegt: Not-Aus, Referenzfahrt, Handbetrieb in allen Achsen,
Werkzeugwechsel, Spindel und Kühlmittel prüfen, dann ein Programm ohne Werkstück mit Abstand über dem
Tisch laufen lassen. Die Zyklen sind eigene Entwicklungen und noch im Test – Ergebnis in der
Simulation ansehen, bevor es an die Maschine geht.

**Zurück zur alten Oberfläche:** einfach die Original-INI starten (`linuxcnc meine_fraese.ini`).
**Kopie entfernen:** Ordner `~/linuxcnc/configs/cyclo_<name>` löschen und `cyclo-update` ausführen.

<a id="ini-eintrage"></a>

## INI-Einträge

```ini
[CYCLO]
MACHINE_MODEL = mikron   # Maschinenmodell für Simulation und Kollisionsprüfung (xyzb, mikron)
WORK_DIR = ~/.lcnc-cyclo           # MDI-Programme, erzeugter G-Code, Kommentare der Bezugspunkte
M128 = M428                  # M-Funktion für TCPM ein (Remap/switchkins)
M129 = M429                  # TCPM aus
TCP_PIN = kinstype.is-1      # HAL-Pin, der aktive TCP-Kinematik meldet
NICE = 5                     # Priorität der Oberfläche hinter task/io/halui (0 = gleich, 10 = noch weiter hinten)
LANGUAGE = de                # Vorgabesprache der Oberfläche (de, en); die Auswahl unter Einstell. hat Vorrang

[CYCLO_FILES]                  # weitere Ablagen unter "Dateien" (Knöpfe über dem Ordnerbaum)
ROOT = Server | /mnt/datenpool/NC_Files    # Name | Pfad, mehrfach möglich
EXAMPLES = 1                   # mitgelieferte Beispiele als Ablage "Beispiele" (0 = aus)

[CYCLO_KEYS]                   # PC-Tastenbelegung der Dialog-Funktionen ändern
L = L
CYCL_DEF = Shift+Z
```

Außerdem gelesen: `[DISPLAY] PROGRAM_PREFIX` (Programmordner), `DEFAULT_LINEAR_VELOCITY` (Tippvorschub),
`[RS274NGC] SUBROUTINE_PATH` und `PARAMETER_FILE`, `[EMCIO] TOOL_TABLE`, `[TRAJ] COORDINATES`.

Dialogprogramme lassen sich auch in Axis öffnen: `[FILTER] PROGRAM_EXTENSION = .h Dialog` und
`h = dialog2ngc`.

**Nullpunkte und Werkzeuge im Repo:** Dateien, die LinuxCNC im Betrieb schreibt (`PARAMETER_FILE`,
`TOOL_TABLE`), gehören nicht in Git. Im Repo liegt dafür `<datei>.vorlage`; fehlt die echte Datei,
legt `cyclo-start` sie beim Start daraus an.

## Sprache

**Einstell. → Sprache / Language** wählt die Sprache der Oberfläche (Deutsch, English). Gewechselt wird
beim Neustart der Oberfläche – die Frage danach kommt gleich; LinuxCNC läuft dabei weiter. Die Auswahl gilt
für den Benutzer (`~/.config/lcnc-cyclo/language`); ohne Auswahl gilt `[CYCLO] LANGUAGE` aus der INI,
sonst Deutsch. Für einen Test genügt auch `CYCLO_LANG=en`.

Die Programme bleiben in jeder Sprache gleich (`TOOL CALL`, `L X+10`, `CYCL DEF 200 BOHREN` …), ein
deutsch geschriebenes Programm läuft also auch unter der englischen Oberfläche. Nur die Kurzkommentare
hinter den Q-Parametern schreibt das Formular in der eingestellten Sprache; beim Einlesen sind sie egal.
Meldungen von LinuxCNC selbst kommen in der Sprache von LinuxCNC. Die Hilfe erscheint in der Sprache
der Oberfläche (`doc/help/<sprache>`, Deutsch in `doc/hilfe`); fehlt eine Seite in dieser Sprache,
kommt die deutsche.

**Übersetzungen pflegen:** Die Texte stehen deutsch im Code (`_t("…")`), die Übersetzungen in
`cyclo/cyclo/locale/<sprache>.po` – bearbeitbar z. B. mit Poedit. Nach Änderungen am Code gleicht
`python3 tools/i18n_extract.py` die Dateien ab; `--missing en` listet, was noch fehlt. Eine neue Sprache:
`.po`-Datei anlegen und in `cyclo/i18n.py` bei `LANGUAGES` eintragen. Fehlt eine Übersetzung, erscheint
der deutsche Text. Eigene Seiten (`seiten/*.py`) können dasselbe nutzen: `from cyclo.i18n import _t`.
Die Hilfeseiten einer Sprache liegen in `doc/help/<sprache>` mit denselben Dateinamen wie in
`doc/hilfe`; die festen Anker (`<a id="zyklus-200">`, `<a id="bezugspunkte">`) müssen gleich bleiben,
der Hilfe-Knopf springt dorthin. Wer eine deutsche Seite ändert, sollte die englische mitziehen.

## Maschinenparameter

**Einstell. → Maschinenparameter…** zeigt die wichtigsten Werte der INI als Baum in zwei Stufen:

| Stufe | Inhalt | Schlüsselzahl |
|---|---|---|
| Anwenderparameter | Handbetrieb (Tippvorschub, Schrittweiten), Overrides, Anzeige | `[CYCLO_PARAMS] USER_CODE`, Vorgabe 123 |
| Maschinenparameter | Bahn (Eilgang/Bahngeschwindigkeit), je Achse Eilgang, Beschleunigung, Software-Endschalter, Umkehrspiel, Schleppfehler; Werkzeugwechselposition; Spindeldrehzahl | `[CYCLO_PARAMS] MACHINE_CODE`, Vorgabe 1234 |

Ohne Schlüsselzahl sind alle Werte nur sichtbar. Geschwindigkeiten werden in **pro Minute** angezeigt
und eingegeben (in der INI stehen sie pro Sekunde). Jede Zeile zeigt den zugehörigen INI-Eintrag.
**Speichern** listet die Änderungen zur Bestätigung auf, legt eine Sicherung `Mikron.ini.bak-JJJJMMTT-HHMMSS`
an und ändert nur die betroffenen Zeilen (Kommentare bleiben). LinuxCNC liest die Werte nur beim Start –
die Oberfläche bietet danach den Neustart an.

![Maschinenparameter](bilder/maschinenparameter.png)

**Diagnose** (ebenfalls unter Einstell.): HAL-Plan (siehe unten) und, nur mit LinuxCNC, HAL-Anzeige (halshow), HAL-Oszilloskop
(halscope), HAL-Messgerät (halmeter), Achsen einstellen/PID (emccalib) und Latenztest – jeweils als
eigenes Fenster, soweit in der Installation vorhanden. Liegen im Ordner der INI gespeicherte Watch-Listen
(`*.halshow`, in halshow über *File → Save Watch List*), gibt es für jede einen eigenen Knopf, der halshow
gleich mit dieser Liste öffnet.

### HAL-Plan (Blockschaltbild)

**Einstell. → HAL-Plan…** zeigt die laufende HAL als Blockschaltbild: jeder Block ist eine HAL-Instanz
(z. B. `J0_pid`, `joint.0`, `halui`, eine EtherCAT-Klemme), jeder Draht ein Signal. Links stehen die
Quellen (Eingänge, Bedienelemente), rechts die Senken (Regler, Ausgänge). Die Zahl im Blockkopf ist die
Position im Servo-Thread.

- **Live**: die Werte werden etwa dreimal pro Sekunde gelesen. Bit-Signale leuchten **grün**, solange sie
  TRUE sind – drückt man eine Taste oder schaltet ein Referenzschalter, sieht man den Draht aufleuchten.
  Zahlen sind blau, Ganzzahlen violett.
- **Anklicken**: ein Draht oder Pin wählt das Signal (Treiber, Leser, Wert und die Zeile in der HAL-Datei,
  wo es mit `net` verdrahtet wird). Ein Block zeigt alle Pins mit Wert, Signal und Kurzbeschreibung aus dem
  LinuxCNC-Handbuch bzw. den Komponentenquellen.
- **Vorwärts verfolgen** markiert orange, worauf das gewählte Signal über die Blöcke weiterwirkt,
  **Rückwärts verfolgen**, woher es kommt. **Markierung aus** hebt das wieder auf.
- **Suchen** findet Blöcke, Pins und Signale (Teil des Namens genügt).
- Mausrad zoomt, Ziehen verschiebt die Ansicht, Blöcke lassen sich mit der Maus umstellen.
  **Auch unverdrahtete Blöcke** und **Alle Pins** blenden den Rest ein.

Ohne LinuxCNC (Simulation) öffnet sich der HAL-Plan mit Beispieldaten der Mikron-Konfiguration.

#### Bearbeiten

**Bearbeiten** schaltet die zweite Werkzeugleiste ein:

- **Block hinzufügen…** wählt einen Baustein aus der LinuxCNC-Bibliothek (and2, or2, not, timedelay,
  oneshot, scale, mux2, limit2, pid, conv_bit_float … – über 100 Komponenten mit Pins und
  Beschreibung). Name und Thread angeben, der Block erscheint in der Bildmitte.
- **Verbinden:** einen Pin anklicken (er wird orange umrandet), dann den Ziel-Pin anklicken – oder
  vom einen Pin zum anderen ziehen. Esc bricht ab. Im Bearbeiten-Modus verschiebt man Blöcke am Kopf. Ist einer der Pins
  schon an einem Signal, wird der andere dazugehängt; sonst fragt der HAL-Plan nach einem Signalnamen.
  Passen die Typen nicht (z. B. bit → float), kommt ein Hinweis auf den passenden Umwandlungsblock.
- **Wert setzen:** Doppelklick auf einen unverdrahteten Eingang (entspricht `setp`).
- **Rechtsklick** auf einen Draht oder Pin: trennen; auf einen Block: alle Pins zeigen, oder – wenn er im
  HAL-Plan angelegt wurde – entfernen.

Alles wird zuerst **vorgemerkt** (rot gestrichelt). **Rückgängig** nimmt den letzten Schritt zurück,
**Verwerfen** alle. **Übernehmen** zeigt die Liste mit den `halcmd`-Befehlen (und eine Warnung, wenn die
Maschine eingeschaltet ist), führt sie in der laufenden HAL aus und speichert sie:

| Datei (neben der INI) | Inhalt | Eintrag in der INI |
|---|---|---|
| `cyclo_halplan.hal` | `loadrt`/`addf` neuer Blöcke | letzte `[HAL] HALFILE` |
| `cyclo_halplan_postgui.hal` | `net`, `setp`, `unlinkp` | letzte `[HAL] POSTGUI_HALFILE` |

Die vorhandenen HAL-Dateien bleiben unverändert; die INI bekommt beim ersten Speichern die zwei Zeilen
(mit Sicherung `*.bak-JJJJMMTT-HHMMSS`). Beide Dateien sind normale HAL-Dateien und lassen sich auch von
Hand ändern oder löschen.

Neue Blöcke einer Komponente, die noch nicht geladen ist, laufen sofort. Ist die Komponente schon
geladen (z. B. `and2` in der Maschinen-HAL), kann LinuxCNC sie nicht ein zweites Mal laden – der Block
wirkt dann **nach dem nächsten Start von LinuxCNC** und bleibt bis dahin gestrichelt. Dafür muss in der
INI `[HAL] TWOPASS = on` stehen (bei der Mikron der Fall): LinuxCNC fasst dann alle `loadrt` derselben
Komponente zusammen. Komponenten mit eigenen Ladeparametern (Mesa, EtherCAT, lincurve mit
`personality` …) lassen sich nicht im HAL-Plan anlegen.

![HAL-Plan bearbeiten: neue Blöcke, vorgemerkt](bilder/halplan_bearbeiten.png)

![HAL-Plan mit verfolgtem Signal](bilder/halplan.png)

![HAL-Plan: Block mit Pin-Beschreibungen](bilder/halplan_block.png)

## Tauschlaufwerk (Server per SSH)

NC-Programme vom Server holen, **ohne** ein Netzlaufwerk (SMB/NFS) einzubinden. Ein eingebundenes
Laufwerk hängt dauerhaft im System; ist der Server weg, bleiben Dateidialoge und LinuxCNC hängen, und
die Namenssuche schickt Rundrufe auf alle Netzwerkkarten – auch ins Maschinennetz (Mesa/EtherCAT).
Das Tauschlaufwerk verbindet sich nur für die Dauer einer Übertragung per SSH/SFTP, mit Zeitlimit,
niedriger Priorität und begrenzter Bandbreite, und nur im Stillstand.

Voraussetzung: SSH-Zugang zum Server (Linux-Server: Paket `openssh-server`) und dort GNU `find`.

```bash
cyclo-tauschlaufwerk cnc@192.168.1.10:/Datenpool/LinuxCNC/NC_Files
```

Das Skript legt bei Bedarf einen SSH-Schlüssel an, überträgt ihn einmalig (dabei wird einmal das
Passwort des Server-Benutzers abgefragt), prüft den Ordner und trägt alles unter
*Einstellungen → Tauschlaufwerk* ein. Weitere Aufrufe:

| Aufruf | Wirkung |
|---|---|
| `cyclo-tauschlaufwerk` | fragt Server, Benutzer und Ordner ab |
| `cyclo-tauschlaufwerk --pruefen` | Verbindung mit den gespeicherten Einstellungen testen |
| `cyclo-tauschlaufwerk --netz` | Netzwerk der Steuerung prüfen (ändert nichts) |
| `cyclo-tauschlaufwerk --aus` | Tauschlaufwerk abschalten |
| `cyclo-tauschlaufwerk --zoller <ordner>` | Messdateien des Voreinstellgeräts von dort holen ([Werkzeugvermessung](06_tabellen.md#messdateien-vom-server-holen)) |

Den Server **per IP** eintragen, nicht per Name – dann gibt es keine Namenssuche per Rundruf. Unter
*Einstellungen → Tauschlaufwerk* stehen außerdem Port, Schlüssel, Bandbreite (Vorgabe 2000 KByte/s)
und der lokale Ordner, dazu der Knopf **Verbindung testen**. Für alle Benutzer der Maschine geht es
auch in der INI:

```ini
[CYCLO]
SHARE_HOST = 192.168.1.10
SHARE_USER = cnc
SHARE_PATH = /Datenpool/LinuxCNC/NC_Files
```

### Netzwerk der Steuerung

Damit Netzverkehr nie die Maschinenverbindung stört (`cyclo-tauschlaufwerk --netz` zeigt den Stand):

1. Mesa- und EtherCAT-Karte nicht vom NetworkManager verwalten lassen:
   `sudo nmcli dev set <karte> managed no`; die Mesa-Karte mit fester IP, ohne Standardroute und ohne IPv6.
2. Nur eine Standardroute, und zwar über das Haus-LAN (`ip route show default`).
3. Rundrufe abschalten: `sudo systemctl disable --now avahi-daemon avahi-daemon.socket`; in
   `/etc/systemd/resolved.conf` `LLMNR=no` und `MulticastDNS=no`.
4. Netzlaufwerke (SMB/NFS) aus `/etc/fstab` nehmen.
5. Interrupts der Haus-LAN-Karte auf einen Kern legen, der nicht für die Echtzeit isoliert ist.

## Maschinendatenerfassung (MDE)

Der Dienst `cyclo-mde` liest einen Energiezähler **Siemens SENTRON PAC3100** über Modbus RTU (RS485)
und protokolliert die Laufzeiten in `mde.sqlite` (Anzeige und Buchen: [MDE / Projekte](06_tabellen.md)).
Er läuft im Userspace mit niedriger Priorität, greift nicht aufs Netz zu und protokolliert auch ohne
Zähler weiter (dann ohne kWh).

**Anschluss:** PAC-Stecker X3 (Com, +/B, −/A) an einen eigenen USB-RS485-Adapter, am besten galvanisch
getrennt; nicht an den USS-Bus des Umrichters. Am PAC: Modbus RTU, Adresse 126, 19200 Baud, 8N2
(Werkseinstellung) und unter EINSTELLUNGEN > ENERGIEZÄHLER > WIRKENERGIE **BEZUG** (Werkseinstellung
SALDO).

```ini
[HAL]
HALCMD = loadusr -W cyclo-mde

[MDE]
PORT = /dev/serial/by-id/usb-FTDI_…-if00-port0   # fester Name des Adapters
ADDRESS = 126
BAUD = 19200
PARITY = N
STOPBITS = 2
DB = mde.sqlite        # relativ zur INI
PRICE_KWH = 0.28       # Anfangspreis, später unter MDE / Projekte → Strompreis
RATE_HOUR = 0          # Maschinenstundensatz €/h (optional)
SIM = 0                # 1 = simulierter Zähler (Sim-Maschinen)
```

HAL-Pins der Komponente `cyclo-mde`: `power-kw`, `meter-kwh`, `session-kwh`, `session-eur`,
`comm-ok`, `comm-errors`, `run-kind` (0 aus, 1 Leerlauf, 2 Hand/MDI, 3 Programm).

**Konsolenwerkzeug `pac-tool`** (`--port …`, LinuxCNC darf laufen, außer bei `reset`):

| Befehl | Wirkung |
|---|---|
| `show` | Spannungen, Ströme, Leistung, Zählerstände und Zählart |
| `watch` | Leistung und Zählerstand fortlaufend |
| `dump [--json datei]` | alle Messwerte, Zähler, Einstellungen und Geräteinfo im Klartext |
| `set <schlüssel> <wert>` | Einstellung ändern (z. B. `set energiezaehlung Bezug`, `set i_invert 7`); vorher Sicherung nach `~/pac_sicherung/`, danach zurücklesen |
| `reset energie\|minmax\|alles` | Zähler bzw. Min/Max am PAC auf 0 |

**Prüfen der Verdrahtung:** Unter Last (z. B. Spindel an) müssen bei `dump` alle drei Wirkleistungen
positiv sein. Ist eine Phase negativ, ist ihr Stromwandler verpolt (`set i_invert …`, Bit 0 = L1,
1 = L2, 2 = L3). Sind zwei Phasen auffällig und ihr Winkel aus Wirk- und Blindleistung liegt etwa
120° daneben, sind zwei Wandler vertauscht – das lässt sich nur durch Umklemmen beheben.

**Neu anfangen:** LinuxCNC beenden, `pac-tool --port … reset alles`, dann
`cyclo-mde --ini maschine.ini --reset-data` (löscht Zählerstände, Laufzeiten und Buchungen nach einer
Sicherungskopie; Projekte und Strompreise bleiben).

## SolidCraft (optional, CAD-Modell)

Für den Arbeitsbereich [CAD-Modell](02_programmieren.md#cad-modell-step) braucht Cyclo das
Kommandozeilenprogramm `solidcraft-cli` von SolidCraft. Es wird nicht mitinstalliert. Am
einfachsten im Terminal:

    cyclo-solidcraft-add

Das Skript erkennt das System (Debian/Ubuntu oder Nobara/Fedora) und eine schon vorhandene
SolidCraft-Installation. Ist SolidCraft schon da, aktualisiert es sie auf dieselbe Art; sonst fragt es:

| Art | was passiert | gut für |
|---|---|---|
| **paket** (empfohlen) | `.deb` bzw. `.rpm` der SolidCraft-Seite laden, Prüfsumme prüfen, mit apt/dnf installieren (sudo) | Debian 13, Nobara |
| **flatpak** | SolidCraft-Repo eintragen und das Flatpak installieren bzw. aktualisieren (nur dieser Benutzer); ein aus einer `.flatpak`-Datei installiertes Flatpak bekommt dabei eine Update-Quelle | wer Flatpak nutzt |
| **appimage** | AppImage nach `~/.local/lib/lcnc-cyclo`, einmal entpackt (kein sudo, kein FUSE nötig) | ohne Root-Rechte |
| **quelle** | eigenen Fork `Slayer1000/solidcraft` nach `~/solidcraft` holen und `solidcraft-cli` bauen (Rust über rustup; bei wenig RAM langsamer, aber sparsamer) | eigene Änderungen an SolidCraft |

Danach trägt es den Aufruf unter *Einstellungen → CAD* ein und prüft ihn mit
`examples/cad/TESTTEIL.step`. Cyclo danach neu starten.

Weitere Aufrufe: `cyclo-solidcraft-add --pruefen` (Stand anzeigen und testen), `--update`, `--neu`
(auch wenn aktuell), `--art paket|flatpak|appimage|quelle`, `--entfernen`, `--ja` (keine
Rückfragen), `--repo`/`--zweig`/`--ordner` für den Eigenbau, `--help`.

Von Hand geht es auch: unter *Einstellungen → CAD* den Pfad zu `solidcraft-cli` eintragen
(Datei, Ordner oder nur `solidcraft-cli`, wenn es im Suchpfad liegt) oder `flatpak` (bzw.
`flatpak:<App-ID>`, Vorgabe `io.tangencylabs.solidcraft`). Beim Flatpak gibt Cyclo den Ordner der
STEP-Datei (nur lesen) und seinen Arbeitsordner unter `~/.cache/lcnc-cyclo/cad` frei – sonst sähe
das Flatpak nur `~/Dokumente` und ein eigenes `/tmp`.

Cyclo ruft SolidCraft nur beim Laden einer STEP-Datei auf, nie während der Bearbeitung; auf dem
Steuerungsrechner muss es also nicht installiert sein.

## Simulationsdienst (optional, Zusatzrechner)

Der Abtrag in der Simulation kann statt auf dem Steuerungsrechner im eigenen Dienst
[cyclo-simd](https://github.com/Slayer1000/cyclo-simd) gerechnet werden – auf einem Zusatzrechner
im Haus-LAN (gern mit Grafikkarte) oder auf einem Server. Die Oberfläche schickt nur einen Auftrag
und zeigt das Ergebnis: Ergebnis, Programm-Test und die Werkstückansicht beim Fräsen kommen aus dem
Dienst, der Steuerungsrechner wird nicht ausgebremst. Die Steuerung hängt nie vom Dienst ab: Ist er
nicht erreichbar, rechnet die Oberfläche wie bisher selbst und zeigt einmal einen Hinweis.

### Zusatzrechner einrichten

Voraussetzungen:

* Debian 13 auf dem Zusatzrechner, im **Haus-LAN** (nie am EtherCAT-/Mesa-LAN der Maschine)
* Grafikkarte mit Vulkan (AMD, Intel inkl. Arc, Nvidia) empfohlen, aber nicht nötig – ohne rechnet
  der Dienst auf der CPU
* SSH-Zugang zu GitHub für diesen Benutzer (beide Repos sind privat)

Im Terminal des Zusatzrechners, **als normaler Benutzer** (nicht mit `sudo` – sonst nimmt git den
SSH-Schlüssel von root):

    sudo mkdir -p /opt/cyclo-simd && sudo chown "$USER": /opt/cyclo-simd
    git clone git@github.com:Slayer1000/cyclo-simd.git /opt/cyclo-simd
    /opt/cyclo-simd/install/install-zusatzrechner.sh

Das Skript

1. installiert die Pakete (Python, numpy, websockets, Vulkan-Treiber),
2. holt lcnc-cyclo nach `/opt/lcnc-cyclo` (Simulation und Maschinenmodelle),
3. legt die Python-Umgebung mit `wgpu` (Vulkan) an,
4. richtet den Benutzer `cyclo-simd`, die Konfiguration `/etc/cyclo-simd/config.toml`, den
   Zugangsschlüssel `/etc/cyclo-simd/schluessel` und den systemd-Dienst `cyclo-simd` ein und
   startet ihn,
5. zeigt am Ende **Adresse** und **Zugangsschlüssel** für Cyclo.

Beim ersten Start misst der Dienst seine Rechenleistung (einige Sekunden) und empfiehlt daraus die
Qualität (siehe unten).

| Option | Bedeutung |
|---|---|
| `--adresse IP` | Haus-LAN-Adresse, an die der Dienst bindet (sonst automatisch erkannt) |
| `--port N` | Port (Vorgabe 8765) |
| `--lcnc-cyclo ORDNER` | vorhandene lcnc-cyclo-Kopie benutzen statt zu klonen |
| `--lcnc-cyclo-stand REF` | Zweig, Tag oder Commit von lcnc-cyclo (Vorgabe `master`) |
| `--ohne-grafikkarte` | nur CPU |
| `--trocken` | nur anzeigen, was getan würde |
| `--hilfe` | alle Optionen |

Das Skript lässt sich jederzeit erneut starten; vorhandene Konfiguration und Schlüssel bleiben.

### In Cyclo einschalten

An der Steuerung unter *Einstellungen → Simulation*:

* *Abtragssimulation rechnen*: **Im Simulationsdienst cyclo-simd**
* *Adresse des Simulationsdienstes*: die vom Skript angezeigte Adresse, z. B. `ws://192.168.1.20:8765`
* *Zugangsschlüssel des Simulationsdienstes*: der angezeigte Schlüssel
  (auf dem Zusatzrechner jederzeit: `sudo cat /etc/cyclo-simd/schluessel`)
* *Qualität im Dienst*: **Automatisch** übernimmt die Empfehlung aus dem Leistungstest; *Normal*,
  *Fein*, *Sehr fein* und *Höchste* legen die Rasterfeinheit fest

Unten in der Simulation steht beim Rechnen „Simulationsdienst … %“, danach die Rechenzeit.

### Prüfen

Auf dem Zusatzrechner:

    systemctl status cyclo-simd                     # läuft der Dienst?
    sudo journalctl -u cyclo-simd -f                # Log: Grafikkarte, Leistungstest, Verbindungen

Rechenleistung neu messen (z. B. nach Einbau einer Grafikkarte), danach den Dienst neu starten:

    sudo -u cyclo-simd /opt/cyclo-simd/venv/bin/python -m cyclo_simd leistungstest \
        --config /etc/cyclo-simd/config.toml
    sudo systemctl restart cyclo-simd

Vom Steuerungsrechner aus, wenn dort cyclo-simd geklont ist:

    python3 -m cyclo_simd senden examples/auftrag_taschen.json \
        --adresse ws://192.168.1.20:8765 --schluessel …

### Aktualisieren

**lcnc-cyclo muss auf dem Zusatzrechner denselben Stand haben wie an der Steuerung** – sonst lehnt
der Dienst Aufträge ab (Maschinenmodell passt nicht) und Cyclo rechnet selbst. Nach einem Update
an der Steuerung also auch hier:

    git -C /opt/cyclo-simd pull
    /opt/cyclo-simd/install/install-zusatzrechner.sh

Das Skript bringt `/opt/lcnc-cyclo` auf `master` (anderer Stand: `--lcnc-cyclo-stand`) und startet den
Dienst neu. Ob alles passt, zeigt in Cyclo Einstellungen → Simulation → **Verbindung prüfen**
(Rechenkern mit dem Stand von lcnc-cyclo, Grafikkarte, empfohlene Qualität).

Beim Hochfahren wartet der Dienst bis zu einer Minute, bis das Netzwerk die Adresse aus der
Konfiguration hat – Meldungen „could not bind“ direkt nach dem Booten sind damit erledigt.

### Hinweise

* **Grafikkarte:** `vulkaninfo --summary` muss sie zeigen. Ältere AMD-Grafik (z. B. im HP t620) läuft
  unter Linux oft mit dem alten radeon-Treiber ohne Vulkan – das Skript erkennt das und nennt die
  Einträge für GRUB. Intel Arc braucht im BIOS *Resizable BAR*.
* **Sicherheit:** Der Dienst nimmt nur Verbindungen mit dem richtigen Schlüssel an. Der Schlüssel geht
  unverschlüsselt durchs Netz – im eigenen Haus-LAN reicht das; den Port nie ins Internet freigeben.
  Bei aktiver Firewall (ufw) zeigt das Skript die passende Freigabe.
* **Dienst auf dem Steuerungsrechner selbst:** geht auch (lokaler Socket, Adresse in Cyclo leer
  lassen); dann mit `niedrig = true` in der Konfiguration, damit er nur Leerlaufzeit nutzt und die
  Echtzeit-Kerne auslässt.

| Hinweis in Cyclo | Ursache |
|---|---|
| *Simulationsdienst nicht erreichbar* | Dienst aus, falsche Adresse, Firewall, Rechner im falschen Netz |
| *Zugangsschlüssel fehlt oder ist falsch* | Schlüssel in den Einstellungen prüfen |
| *Maschinenmodell … anderen Stand* | lcnc-cyclo auf Zusatzrechner und Steuerung gleich halten (Aktualisieren) |
| *Raster des Dienstes passt nicht* | dito |

## Schritt vor dem Start

Manche Maschinen müssen vorbereitet sein, bevor LinuxCNC startet – z. B. wenn die Antriebe selbst
referenzieren und EtherCAT das blockieren würde, sobald LinuxCNC läuft. Dafür gibt es einen
**optionalen** Abschnitt in der INI; ohne ihn startet `cyclo-start` (bzw. `lcnc-cyclo-start`) sofort.

```ini
[CYCLO_START]
TITLE = Mikron vorbereiten
MESSAGE = 1. Hauptschalter ein, Not-Aus entriegeln.|2. Referenztaste drücken.|3. Wenn alle Achsen stehen: LinuxCNC starten.
CHECK = ./pruefe_antriebe.sh   # optional: Befehl, Rückgabewert 0 = bereit (wird wiederholt)
CHECK_PERIOD = 1.0             # Sekunden zwischen zwei Prüfungen
AUTO_START = 0                 # 1 = bei erfolgreicher Prüfung ohne Klick starten
```

`|` beginnt eine neue Zeile. Ohne `CHECK` bestätigt der Bediener selbst; mit `CHECK` zeigt das Fenster
die letzte Ausgabezeile des Befehls und wird grün, sobald er 0 zurückgibt. Starten lässt sich
trotzdem jederzeit (*Trotzdem starten*).

![Schritt vor dem Start](bilder/vorstart.png)

## Ausschalten und Neustart

**Aus** unten in der Steuerungsleiste:

| Aktion | Wirkung |
|---|---|
| Oberfläche neu starten | LinuxCNC läuft weiter, die Maschine bleibt an; eigene Seiten werden wieder mit ihren HAL-Signalen verbunden |
| LinuxCNC neu starten | Maschine aus, LinuxCNC beenden und über `lcnc-cyclo-start` neu starten (mit dem Schritt vor dem Start) |
| LinuxCNC beenden | Maschine aus, alles beenden |
| Rechner neu starten / herunterfahren | Maschine aus, LinuxCNC beenden, dann `[CYCLO_SYSTEM] REBOOT` bzw. `POWEROFF` |

Während ein Programm läuft, ist nichts davon möglich. Ohne LinuxCNC (`--mock`) geht nur der Neustart
der Oberfläche.

```ini
[CYCLO_SYSTEM]
REBOOT = systemctl reboot       # Vorgabe
POWEROFF = systemctl poweroff   # Vorgabe
```

**Kiosk-Rechner** (automatische Anmeldung, `startx` → `cyclo-session`, Einstellungen in
`/etc/default/lcnc-cyclo` mit `CYCLO_DIR` und `CYCLO_INI`): `cyclo/install/cyclo-session` startet über
`lcnc-cyclo-start`, also mit dem Schritt vor dem Start. *LinuxCNC neu starten*, *Rechner neu starten* und
*Herunterfahren* übergibt die Oberfläche dann an die Sitzung; *LinuxCNC beenden* öffnet das
Service-Terminal, dessen Schließen die Steuerung wieder startet.

```sh
sudo install -m 755 ~/lcnc-cyclo/cyclo/install/cyclo-session /usr/local/bin/cyclo-session
```

![Ausschalten](bilder/ausschalten.png)

## Datensicherung

Wie am Voreinstellgerät fragt der Knopf **Aus** vor *Rechner herunterfahren*, *Rechner neu starten* und
*LinuxCNC beenden*, ob die Maschinendaten gesichert werden sollen. Mit *Ja, sichern* läuft die Sicherung,
sobald LinuxCNC beendet ist (erst dann stehen die Nullpunkte in der `.var` und die MDE-Datenbank ist frei),
mit einem kleinen Fortschrittsfenster; danach wird wie gewählt heruntergefahren. Das Fenster nennt auch
die letzte Sicherung.

![Frage beim Ausschalten](bilder/sicherung_frage.png) ![Sicherung fertig](bilder/sicherung_fertig.png)

Gesichert wird alles, was nach einem Plattentausch fehlen würde, als eine ZIP-Datei
(`Mikron_cyclo_2026-12-20_173000.zip`):

| Teil im ZIP | Inhalt |
|---|---|
| `maschine/` | ganzer INI-Ordner: INI, HAL, Seiten, Makros, Nullpunkte (`*.var`), Werkzeugtabelle, Werkzeuge, Halter, Spannmittel, Schnittdaten, Werkzeugvermessung, Rückzugspunkte, MDE-Datenbank (`mde.sqlite`, konsistent kopiert), `mde_live.json` |
| `extern/`, `home/…` | Dateien aus der INI außerhalb des INI-Ordners (z. B. `TOOL_DB` mit absolutem Pfad) |
| `programme/` | `[DISPLAY] PROGRAM_PREFIX` und lokale `[CYCLO_FILES] ROOT` – Netzlaufwerke nicht, die liegen schon auf dem Server |
| `arbeitsordner/` | `[CYCLO] WORK_DIR` (Bezugspunkt-Doku, MDI, Dateiablage, Papierkorb) |
| `einstellungen/` | `~/.config/lcnc-cyclo` (Einstellungen, Sprache, Tauschlaufwerk) |
| `home/` | `~/.xinitrc`, `~/.bash_profile`, `~/pac_sicherung`, eigene `INCLUDE`; `~/.ssh` nur mit `SSH = 1` |
| `repo/` | nicht versionierte Dateien im Repo außerhalb des INI-Ordners, z. B. eigene Programme unter `nc_files/` |
| `system/` | lesbare Systemdateien der Maschineninstallation: EtherCAT, Netz, Firewall, udev, Kiosk, fstab, apt-Quellen |
| `info/` | Git-Stand samt lokaler Änderungen (`git_lokale_aenderungen.patch`), Paketliste, Kernel, Netz, EtherCAT-Teilnehmer, serielle Adapter, Einstellungen des PAC3100 |

Dazu `manifest.json` (Herkunft, Größe und SHA-256 jeder Datei) und `WIEDERHERSTELLEN.txt`.

Die ZIP-Datei bleibt lokal in `~/cyclo-sicherung` (die letzten 3) und geht per SSH/SFTP auf den Server –
Server, Benutzer und Schlüssel wie beim [Tauschlaufwerk](#tauschlaufwerk-server-per-ssh), Ordner unter
*Einstellungen → Sicherung*. Dort bleiben die letzten 30 Sicherungen dieser Maschine, ältere werden
gelöscht. Ist kein Server eingetragen oder nicht erreichbar, meldet das Fenster das; die lokale Kopie ist
trotzdem da.

![Einstellungen → Sicherung](bilder/einstellungen_sicherung.png)

```ini
[CYCLO_BACKUP]
ASK = poweroff reboot lcnc_quit      # bei welchen Aktionen gefragt wird (auch lcnc_restart); nie = aus
SERVER_PATH = /Datenpool/LinuxCNC/Sicherung   # oder Einstellungen → Sicherung
KEEP = 30                            # Sicherungen auf dem Server
LOCAL_DIR = ~/cyclo-sicherung
LOCAL_KEEP = 3
INCLUDE = ~/linuxcnc/configs/alt     # weitere Ordner/Dateien (mehrfach)
EXCLUDE = *.stl                      # nicht mitsichern (mehrfach)
SYSTEM = 1                           # Systemdateien
SSH = 0                              # ~/.ssh (Vorgabe aus: private Schlüssel gehören nicht auf den Server)
PAC = 1                              # Einstellungen des Energiezählers auslesen
```

Auf dem Kiosk-Rechner übernimmt `cyclo-session` die Sicherung; nach dem Update einmal neu installieren:
`sudo install -m 755 ~/lcnc-cyclo/cyclo/install/cyclo-session /usr/local/bin/cyclo-session`.

### Von Hand

| Aufruf | Wirkung |
|---|---|
| `cyclo-backup create` | Sicherung jetzt (lokal + Server); `--nur-lokal`, `--ziel /media/usb` für einen USB-Stick |
| `cyclo-backup files` | nur anzeigen, was gesichert würde |
| `cyclo-backup list` | Sicherungen auf dem Server und lokal |
| `cyclo-backup verify <zip>` | Prüfsummen kontrollieren |
| `cyclo-backup restore <zip oder Name>` | zurückspielen; `--probe` zeigt nur an, `--nur maschine,programme` nur Teile |

Die INI findet `cyclo-backup` über `/etc/default/lcnc-cyclo` (`CYCLO_INI`), sonst `--ini`. Läuft
LinuxCNC, sind die Nullpunkte in der `.var` auf dem Stand des letzten Beendens.

### Nach einem Plattentausch

1. Debian 13 installieren (am einfachsten mit demselben Benutzernamen), Repo klonen und
   `cyclo/install/install-maschine-debian13.sh` laufen lassen – das richtet EtherCAT, Netz, Firewall,
   udev und Kiosk wieder ein. Den Git-Stand von damals nennt `WIEDERHERSTELLEN.txt`.
2. Tauschlaufwerk einrichten (`cyclo-tauschlaufwerk …`, legt einen neuen SSH-Schlüssel an) oder die ZIP-Datei per USB-Stick kopieren.
3. `cyclo-backup list` und `cyclo-backup restore <Name>` – holt die Datei vom Server, prüft die
   Prüfsummen und schreibt alles an seinen Platz (anderer Benutzername: Pfade werden umgebogen; anderer
   Maschinenordner: `--maschinenordner`). Vorhandene Dateien werden vorher in
   `~/cyclo-sicherung/vor_wiederherstellung` gesichert.
4. `cyclo-backup restore <Name> --system` schreibt zusätzlich die Systemdateien zurück (fragt nach sudo).
   Meist ist das nach Schritt 1 nicht nötig; zum Vergleichen liegen sie in der ZIP unter `system/`.
5. Steuerung starten und Nullpunkte, Werkzeuge und MDE kontrollieren.

## Eigene Seiten unter Status

Anzeigen und Knöpfe der Maschine (früher pyvcp-Panels in Axis) kommen als **eigene Seiten** in den
Arbeitsbereich *Status* – jede Seite ist ein eigener Reiter neben *Übersicht*, *POS*, *TOOL* …

```ini
[CYCLO_PAGES]
PAGE = seiten/maschine.py      # relativ zur INI, mehrfach möglich
HAL_NAME = cyclo               # HAL-Komponente (Vorgabe)

[HAL]
POSTGUI_HALFILE = cyclo_postgui.hal   # verbindet die Pins, läuft nach dem Start der Oberfläche
```

Eine Seite ist eine kleine Python-Datei:

```python
TITLE = "Maschine"

def build(page):
    g = page.group("Druckluft", columns=2)          # Rahmen, Bausteine in 2 Spalten
    g.led("druckluft-6bar", "Druckluft 6 bar i. O.", off_color="#d23b2f")
    g.led("schmierung", "Zentralschmierung")
    r = page.row()                                  # nebeneinander
    r.button(None, "TCP ein", mdi="M429")           # MDI-Befehl beim Klick
    r.toggle("taster-ein", "Taster ein")            # Schalter -> Bit-Ausgang
    page.number("pivot-len", "Drehpunkt", fmt="{:.3f}", unit="mm")
```

| Baustein | HAL-Pin | Zweck |
|---|---|---|
| `led(pin, text, on_color, off_color, invert)` | bit IN | Leuchte |
| `number(pin, text, fmt, unit)` | float IN | Zahl |
| `bar(pin, text, min, max, unit)` | float IN | Balken |
| `state(text, {pin: text, …})` | bit IN je Eintrag | Text des ersten aktiven Pins (wie pyvcp-multilabel) |
| `button(pin, text, mdi=, confirm=, needs=)` | bit OUT (TRUE solange gedrückt) | Taster; `mdi` führt G-Code aus, `confirm` fragt vorher |
| `toggle(pin, text, initial)` | bit OUT | Schalter |
| `label`, `group`, `row`, `stretch` | – | Text und Aufteilung |
| `pin(name, typ, richtung)`, `widget(qwidget)`, `every(ms, fn)` | frei | eigene PyQt5-Widgets und Logik |

Jeder Pin heißt in HAL `cyclo.<datei>.<pin>`, z. B. `cyclo.maschine.druckluft-6bar`. `needs="on"`
bzw. `"idle"` sperrt einen Knopf, solange die Maschine aus ist bzw. ein Programm läuft (bei `mdi`
automatisch). Die Seiten lassen sich ohne Maschine ausprobieren:
`CYCLO_PAGES=seiten/maschine.py python3 -m cyclo --mock` – dann schaltet ein Klick auf eine Leuchte sie
zum Testen um. Fehler in einer Seite stehen in ihrem Reiter, die Oberfläche läuft weiter.

![Eigene Seite](bilder/seite_maschine.png)

Seite der echten Mikron VCE 1000 (altes Panel ohne Easy Probe): `maschinen/Mikron/seiten/maschine.py` mit
`maschinen/Mikron/cyclo_postgui.hal`;
Beispiel für die Simulation: `configs/sim/cyclo/cyclo_MikronSIM/seiten/maschine_sim.py`.

## Maschinenmodell Mikron VCE 1000

Das 3D-Modell stammt aus dem CAD der Maschine (`4achs.step`, je Baugruppe als STL). An der Maschine
gemessen: Tischmitte bei X 510 / Y 281, Spindelnase 699 mm über dem Tisch bei Z 0. Ohne Aufspannung
nimmt die Simulation ein 100-mm-Spannmittel an. In der Sim-Konfiguration ist der NC-Schraubstock aus
den Beispielen mittig aufgespannt; passend dazu steht G54 = X460 Y91 Z−564 (Rohteil 100 × 100 × 20
am festen Backen).

## Hilfe neu erzeugen

```sh
python3 tools/make_help.py                 # Bildschirmfotos und Zyklenreferenz
python3 tools/make_help.py --zyklen        # nur Zyklenreferenz
python3 tools/make_help.py --lang en       # englische Hilfe (doc/help/en)
python3 tools/hilfe_pdf.py                 # Hilfe als PDF (doc/LCNC-Cyclo_Hilfe_DE.pdf, …_Help_ENG.pdf)
```

Die Zyklentexte stehen in `tools/zyklen_texte.py` bzw. `tools/zyklen_texte_en.py`, die Hilfsbilder
kommen aus `cyclo/gui/helpimages.py`. Die übrigen Seiten sind von Hand geschrieben. Die PDF-Fassung braucht
`pandoc` und Chromium; nach Änderungen an der Hilfe neu erzeugen und mit committen.
