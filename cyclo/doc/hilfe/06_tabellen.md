# Tabellen

[← Inhalt](README.md)

Die Betriebsart **Tabellen** hat die Anwendungen **Werkzeugverwaltung**, **Platztabelle**, **Halter**, **Spannmittel**, **Schnittdaten**, **MDE / Projekte** und **Bezugspunkte**.

## Werkzeugverwaltung

![Werkzeugverwaltung](bilder/werkzeugtabelle.png)

Die Werkzeugverwaltung ist eine eigene Datenbank mit **beliebig vielen Werkzeugen und beliebigen
Nummern** (z. B. 9952). LinuxCNC selbst sieht nur die Werkzeuge, die auf einem **Platz** stehen.

* **Links** die Werkzeugtypen mit Symbol (Schaftfräser, Torusfräser, Radiusfräser, Planfräser,
  Scheibenfräser, Fasfräser/Senker, Bohrer, Zentrierer, Reibahle, Gewindebohrer, Gewindefräser,
  Ausdrehkopf, Gravierstichel, Taster …) – ein Klick filtert die Liste.
* **Mitte** die Liste mit Suchfeld (Nummer oder Name). Gesperrte Werkzeuge sind rot.
* **Rechts** alle Daten des gewählten Werkzeugs in Gruppen: *Werkzeug*, *Geometrie*, *Korrektur*,
  *Technologie*, *Standzeit*. Mit ★ markierte Gruppen lassen sich über *Nur Favoriten* allein anzeigen.

| Feld | Bedeutung |
|---|---|
| T, NAME, TYPE, DOC | Nummer, Name (für `TOOL CALL "NAME"`), Typ, Kommentar |
| L, R, R2 | Länge, Radius, Eckenradius |
| LCUTS, LU | Schneidenlänge, nutzbare Länge |
| HOLDER | Halter aus [Tabellen → Halter](#halter) (Prüfung und Anzeige); darunter die Auskraglänge |
| L_EST | L nur gerechnet (Halter + Auskragung), noch nicht gemessen |
| T-ANGLE, ANGLE, PITCH | Spitzenwinkel, Eintauchwinkel, Steigung (Gewinde) |
| DL, DR, DR2 | Verschleißkorrekturen (werden zu L, R, R2 addiert) |
| NMAX, CUT | Maximaldrehzahl, Schneidenzahl |
| TIME1, CUR_TIME, TL, RT | Standzeit, aktuelle Zeit, gesperrt, Schwesterwerkzeug |
| TMAT | Schneidstoff (HM, HSS …) für die allgemeine Schnittdatentabelle |
| MFR, ORDER | Hersteller, Bestellnummer (z. B. aus dem Import) |

**Schnittwerte am Werkzeug:** In der Gruppe *Technologie* lassen sich je Werkzeug beliebig viele
**Schnittdaten-Presets** hinterlegen – Name, Werkstoff (Name, Gruppe wie N1 oder leer = alle),
Bearbeitung, vc, fz bzw. f/U, n, F, F Eintauchen, Kühlung; *+ Preset* / *− Preset* fügt hinzu bzw.
löscht. Beim `TOOL CALL` schlägt die Werkzeugauswahl daraus S und F für den Werkstoff des Programms
vor (siehe [Schnittdaten](#schnittdaten)). Beim Import einer Fusion-Werkzeugbibliothek werden die
Presets aus Fusion übernommen.

Funktionen: *Neues Werkzeug*, *Kopieren*, *Löschen*, *Platz zuweisen…*, *Werkzeuge importieren…* (DIN 4000, Fusion),
*Verwerfen*, *Speichern*.

### Herstellerdaten importieren (DIN 4000)

Werkzeughersteller bieten zu ihren Artikeln Datensätze im **DIN-4000-XML-Format** zum Download an
(oft neben STEP- und DXF-Dateien). *Importieren (DIN 4000)…* liest eine oder mehrere dieser Dateien
und legt die Werkzeuge ab der angegebenen Nummer an. Übernommen wird:

| DIN-4000-Merkmal | Bedeutung | Werkzeugverwaltung |
|---|---|---|
| BLD (Grundform), F72, G1 | Eckfräser, Winkelfräser, Gewindefräser …; Eckausführung, Eckenradius | Typ, R2 |
| A1 | Schneidendurchmesser | R = A1/2 |
| B2 / B3 | Schneidenlänge / Kraglänge | LCUTS / LU |
| F21 | Schneiden am Umfang | CUT |
| E1 / E4 | Einstellwinkel / Eintauchwinkel | T-ANGLE / ANGLE |
| D32, D6 | Gewindesteigung, Drehzahl max. | PITCH, NMAX |
| J21, J23, Hersteller | Bestellnummer, Beschreibung | NAME, ORDER, DOC, MFR |

Die Grundform wird für Fräser mit Schaft (Sachmerkmal-Liste DIN 4000-82) genau ausgewertet: ein Eckfräser
mit Eckenradius wird zum Torusfräser, mit Eckenradius = Radius zum Kugelfräser. Bei anderen Listen
(z. B. Bohrer) wird der Typ aus der Produktbezeichnung abgeleitet – bitte prüfen. Alle Merkmale der
Datei bleiben zusätzlich am Werkzeug gespeichert.

**Die Länge L** steht nicht in den Herstellerdaten (sie hängt von der Aufnahme ab) – nach dem Import
messen und eintragen. Wird eine Datei mit derselben Bestellnummer erneut importiert, werden nur die
Herstellerdaten aktualisiert; Nummer, Name, Länge, Korrekturen, Standzeit und Platz bleiben.

Zum Ausprobieren liegt `examples/werkzeuge_din4000_beispiel.xml` bei: fünf Werkzeuge eines erfundenen
Herstellers (Schaftfräser, Torusfräser, Kugelfräser, Fasenfräser, Gewindefräser).

**Schwesterwerkzeug:** Ist ein Werkzeug gesperrt (TL) oder hat es seine Standzeit TIME1
überschritten, nimmt `TOOL CALL` das Werkzeug aus RT (auch über mehrere Stufen). Die Übersetzung
meldet das als Hinweis.

### Werkzeugvermessung (Voreinstellgerät)

Das Werkzeugvoreinstellgerät (z. B. Zoller, Haimer usw.) legt nach jeder Messung eine Datei in den
Ordner
**Werkzeugvermessung** (`[CYCLO] PRESETTER_DIR`, Standard: Ordner `Werkzeugvermessung` neben der INI;
der Ordner wird beim Start angelegt). Übernommen wird **auf Knopfdruck**: Softkey **Messwerte
einlesen** in der Werkzeugverwaltung oder **M100**. Mit *Einstellungen → Bedienung → Werkzeugvermessung
automatisch einlesen* schaut LCNC-Cyclo zusätzlich alle 2 Sekunden hinein und übernimmt neue Dateien
selbst.

Derzeit wird das XML-Format von **Zoller** unterstützt (Angaben unten beziehen sich darauf). Andere
Hersteller lassen sich einbinden, sofern ihr Gerät die Messwerte in einem lesbaren Format ausgibt
(z. B. XML, CSV oder ähnlich).

Zoller-XML:

* `TNo` ist die Werkzeugnummer in der Werkzeugverwaltung (beliebig groß, z. B. 9952).
* Länge (Z, `CalculatedActualRD`) → **L**, Durchmesser (X, `CalculatedActualDA`) → **R** = D/2.
* Die Verschleißkorrekturen DL und DR werden dabei auf 0 gesetzt (`PRESETTER_RESET_CORR = 0` lässt sie stehen).
* **Neue Werkzeuge** (Nummer noch nicht in der Werkzeugverwaltung) fragt Cyclo nach: je Werkzeug
  **Werkzeugtyp** (Gruppe: Schaftfräser, Bohrer, Torusfräser …), Name (Vorgabe: Ident `ToolId` vom
  Voreinstellgerät, sonst die Beschreibung) und auf Wunsch ein freier **Platz** (vorgewählt, wenn der
  Platz mit der Werkzeugnummer frei ist). Der Typ ist aus Ident und Beschreibung geraten; „3 Schneider“
  in der Beschreibung ergibt CUT = 3. Haken aus = Werkzeug nicht anlegen. **Später** lässt die Dateien
  liegen; gefragt wird erst wieder nach **M100**, **Messwerte einlesen** oder einer neuen Messung.
* Das Tastsystem (`PROBE_TOOL`, 99) und die Nummern in `PRESETTER_EXCLUDE` werden nie überschrieben.

Danach wird die Datenbank gespeichert, die LinuxCNC-Werkzeugtabelle neu erzeugt und die Datei nach
`Werkzeugvermessung/importiert/` verschoben (nicht lesbare Dateien nach `fehler/`). Ist der Ordner
schreibgeschützt (Netzlaufwerk), bleiben die Dateien liegen; geänderte Dateien werden wieder gelesen.

Übernommen wird nur, wenn kein Programm läuft und die Werkzeugverwaltung keine ungespeicherten
Änderungen hat – sonst erscheint eine Meldung und die Übernahme folgt danach. Wurde das eingewechselte
Werkzeug neu vermessen, die Korrektur mit `G43` (oder erneutem `TOOL CALL`) neu aktivieren.

**M100** (aus einem Programm, per MDI oder über den Taster auf der Statusseite) bzw. der Softkey
**Messwerte einlesen** in der Werkzeugverwaltung liest sofort ein und
meldet, was übernommen wurde. Ein Beispiel liegt unter `examples/zoller_beispiel.xml`.

### Messdateien vom Server holen

Legt das Voreinstellgerät seine Dateien auf einem Server ab, holt Cyclo sie über das
[Tauschlaufwerk](09_einrichten.md#tauschlaufwerk-server-per-ssh) – ohne eingebundenes Netzlaufwerk:

```bash
cyclo-tauschlaufwerk --zoller /Datenpool/LinuxCNC/Tooltable
```

Abgefragt wird der Server **auf Knopfdruck**: Softkey **Messwerte einlesen** in der
Werkzeugverwaltung oder **M100**. Cyclo holt dann neue XML-Dateien in den lokalen Ordner
**Werkzeugvermessung** und übernimmt sie wie oben. Auf dem Server werden geholte Dateien nach
`importiert/` verschoben; ohne Schreibrechte bleiben sie liegen und werden erst nach einer Änderung
wieder geholt. Mit *Werkzeugvermessung automatisch einlesen* (siehe oben) fragt Cyclo den Server
zusätzlich im Stillstand alle 30 Sekunden (einstellbar unter *Einstellungen → Tauschlaufwerk*); ist der
Server nicht erreichbar, kommt einmal eine Meldung. Weitere Einstellungen dort (Ordner, Verschieben) bzw.
INI `[CYCLO] SHARE_PRESETTER`.

| Eintrag (`[CYCLO]`) | Standard | Bedeutung |
|---|---|---|
| `PRESETTER_DIR` | `Werkzeugvermessung` | Ordner (relativ zur INI oder absolut); `0` = aus |
| `PRESETTER_EXCLUDE` | – | weitere geschützte Werkzeugnummern |
| `PRESETTER_RESET_CORR` | 1 | DL/DR beim Vermessen auf 0 setzen |

## Platztabelle

![Platztabelle](bilder/platztabelle.png)

Die Platztabelle hat die Plätze 1 … `POCKETS` (Standard 99). Jedem Platz kann ein Werkzeug aus der
Datenbank zugeordnet werden (Doppelklick oder *Werkzeug zuweisen…*, *Platz leeren*). Ein Werkzeug
steht höchstens auf einem Platz.

**Werkzeug einwechseln** wechselt das Werkzeug des gewählten Platzes ein und schaltet die
Längenkorrektur ein (`T7 M6 G43` für Platz 7) – ohne Umweg über MDI. Vorher kommt eine Rückfrage;
ist das Werkzeug schon in der Spindel, wird nur `G43` gesetzt. Geht nur mit eingeschalteter Maschine,
wenn nichts läuft und die Werkzeugdaten gespeichert sind.

**Die Platznummer ist die Werkzeugnummer für LinuxCNC.** Beim Übersetzen wird aus
`TOOL CALL 9952 Z` → `T7 M6` und `G43 H7`, wenn Werkzeug 9952 auf Platz 7 steht. Werkzeuge ohne
Platz ergeben eine Fehlermeldung. Das gilt für Wechsler und für Handwechsel gleichermaßen – beim
Handwechsel ist die Platznummer einfach die Nummer, die LinuxCNC beim Wechsel anzeigt.

Änderungen in Werkzeugverwaltung und Platztabelle gelten für die Übersetzung **sofort**, auch vor dem
Speichern. Ein Programm starten (oder Satzvorlauf) geht aber erst nach *Speichern* – vorher kennt
LinuxCNC die neuen Plätze nicht.

*Speichern* schreibt die Datenbank und erzeugt daraus die LinuxCNC-Werkzeugtabelle
(`[EMCIO] TOOL_TABLE`) neu (Kommentar mit Name und `DB=`-Nummer); LinuxCNC lädt sie danach neu.
Die Tabelle von LinuxCNC nicht mehr von Hand bearbeiten.

**Ablage** (INI, Abschnitt `[CYCLO]`):

| Eintrag | Standard | Bedeutung |
|---|---|---|
| `TOOL_DB` | `werkzeuge.json` neben der INI | Datenbankdatei (Sicherung `.bak` beim Speichern) |
| `POCKETS` | 99 | Anzahl der Plätze |

Beim ersten Start ohne Datenbank werden die Werkzeuge der LinuxCNC-Tabelle übernommen
(Werkzeug n auf Platz n).

## Halter

Werkzeughalter für Vorschau und Kollisionsprüfung (Einstellungen → Prüfungen). Ein Halter wird als Rotationskörper
beschrieben, von der **Bezugslinie** (dort, wo die Werkzeuglänge L gemessen wird – Spindelnase bzw.
Planfläche) nach unten:

1. **Schnittstelle** – der immer gleiche Teil (SK30, SK40, SK50, BT40, HSK-A50/63/100). Die
   Vorlage bringt Flansch/Bund schon mit (grau angezeigt unter „fest“). Der Kegel steckt in der
   Spindel und wird nicht beschrieben.
2. **Segmente** darunter, von oben nach unten: `D1 H1`, `D2 H2` … – je Zeile Durchmesser und Höhe
   eines Zylinders. Mit *D unten* wird die Zeile ein Kegel (z. B. Spannzangenmutter, Schrumpffutter).
   `D = 0` ist ein Freiraum. **Zeile +** übernimmt den letzten Durchmesser, ↑/↓ verschieben.

Die Vorschau rechts zeigt den Halter im Schnitt mit Maßen, Länge und größtem Durchmesser – und das
erste Werkzeug, dem dieser Halter zugeordnet ist. Hinweise (z. B. Halter länger als das Werkzeug)
stehen unter der Tabelle.

**Schnittstellen…** öffnet die Vorlagen. Die mitgelieferten Werte sind **Richtwerte** – einmal mit
dem eigenen Halter bzw. den Herstellerdaten prüfen und anpassen; geänderte Vorlagen werden in der
Halterdatenbank gespeichert (*Richtwerte* setzt zurück). Eigene Schnittstellen über *Neue Schnittstelle…*.

**Importieren (STEP/DXF)…** liest eine Halter-Datei des Herstellers:

- **DXF**: Halbschnitt oder Vollschnitt des Halters (Linien, Bögen, Polylinien, Splines). Die
  Mittellinie wird gesucht; *Halterachse* bei Bedarf von Hand wählen.
- **Herstellerdaten nach ISO 13399** (die üblichen Downloads „2D-Zeichnung nach ISO/DTS 13399-70 (DXF)“
  und „3D-Modell nach DIN 4003 / ISO 13399 (STP)“): Lage und Richtung kommen aus der Datei – die
  Bezugsebene (Messpunkt der Werkzeuglänge) ist der Ursprung, der Kegel bleibt weg. Bei der DXF zählt
  nur die Ebene *NOCUT* (Kontur), Rahmen und Maße nicht. STEP-Dateien liest Cyclo selbst (ohne SolidCraft).
- **STEP/IGES** (STEP ohne ISO-Angaben selbst, sonst über SolidCraft, Einstellungen → CAD), **STL**, **3MF**: das Modell wird um die
  Achse abgerollt (größter Radius je Höhe); Zylinderflächen aus STEP geben exakte Durchmesser.

Im Dialog: *Schnittstelle* – *Keine* übernimmt die ganze Kontur aus der Datei (genau nach Hersteller);
mit z. B. *SK40* kommen Bund und Flansch aus der eigenen Vorlage und aus der Datei nur der Teil darunter.
*Einstiche füllen bis* füllt Nuten (Greifernut im Flansch, Gewindefreistiche) – für die Kollision zählt
nur die Hülle. *Umdrehen*, falls die Schnittstelle unten in der Datei liegt (sonst automatisch an der
Flanschseite erkannt); *Kegel/Schaft oberhalb des Flansches weglassen* schneidet den Spindelkegel ab;
*Abstand Bezugslinie → Halter* für Halter ohne Schnittstellenvorlage. Die erkannten Segmente lassen
sich danach wie von Hand angelegte bearbeiten – z. B. auf Schnittstelle SK40 umstellen und die
oberen Zeilen löschen.

Werkzeug und Halter verbinden: in der **Werkzeugverwaltung**, Gruppe *Geometrie*, Feld **Halter**.
Darunter steht die **Auskraglänge** = L − Halterlänge (Spitze bis Halterunterkante). Ist L gemessen,
wird sie nur angezeigt – mit Hinweis, wenn sie kleiner als die Schneidenlänge `LCUTS` ist. Ist das
Werkzeug noch nicht gemessen, trägt man die Auskragung ein und Cyclo setzt L = Halterlänge + Auskragung.
Dieses L ist als *gerechnet* markiert (Häkchen *L gerechnet*); der Programmtest meldet beim
`TOOL CALL`, dass vor dem Fräsen gemessen werden muss. Mit dem ersten gemessenen bzw. von Hand
eingetragenen L verschwindet die Markierung.

Die Datenbank liegt neben der Werkzeugdatenbank in `halter.json` (anderer Name: `[CYCLO] HOLDER_DB`
in der INI).

## Spannmittel

Schraubstöcke und Vorrichtungen für die Maschinenansicht der Simulation und die Kollisionsprüfung.

**Aufbau:** Ein Schraubstock besteht aus dem **Grundkörper** und einem oder mehreren **Backensätzen**
(fester + loser Backen, z. B. glatt, Stufenbacken, weiche Backen). Jedes Spannmittel hat ein eigenes
Bezugssystem: Ursprung = Spannfläche des festen Backens, Mitte über die Breite, Auflage
(Unterkante der Backen); +Y = Richtung, in die der lose Backen aufgeht; +Z = oben. Der lose Backen
wird geschlossen gespeichert – die Simulation schiebt ihn auf die Rohteilbreite in Öffnungsrichtung.
*Vorrichtung / Pratzen* sind feste Spannmittel ohne losen Backen (Ursprung oben in der Mitte).

**Importieren (STEP/STL)…** liest ein Modell. In einer STEP-Datei mit mehreren Volumenkörpern bekommt
jeder Körper eine **Rolle** – *Grundkörper*, *fester Backen*, *loser Backen* oder *weglassen*
(vorbelegt nach dem Namen im Modell, z. B. „fester Backen“). Daraus bestimmt Cyclo das Bezugssystem:
*Oben im Modell* (meist +Z) und die *Öffnungsrichtung* (automatisch vom festen zum losen Backen);
die Vorschau zeigt die Achsen. *Größte Öffnung* begrenzt den Weg des losen Backens, *Spannstufe der
Backen* ist die Auflagehöhe bei Stufenbacken. STEP liest Cyclo selbst (ebene Flächen genau, gekrümmte
über ihren Rand angenähert); eine STL-Datei ist ein Körper. Zum Ausprobieren:
`examples/spannmittel/NC_Schraubstock.step` (Grundkörper, fester und loser Backen).

**Backensatz importieren…** fügt einem Schraubstock weitere Backen hinzu – die Datei enthält nur den
festen und den losen Backen; sie werden an ihrer Spannfläche und Unterkante ausgerichtet.

**Aufspannung:** *Dieses Spannmittel ist aufgespannt* setzt das gewählte Spannmittel mit dem gewählten
Backensatz auf den Tisch (immer nur eins). *Lage* = Ursprung des Spannmittels in Maschinenkoordinaten
wie ein Bezugspunkt (leer: mittig auf dem Tisch), *Drehung um Z* (Vorgabe aus dem Spannmittel, Eintrag
`ROT_DEFAULT` in `spannmittel.json`; der Mikron-Schraubstock steht standardmäßig um 180° gedreht), *Unterlage* = Werkstückunterkante
über der Auflage (Parallelunterlagen; leer = Spannstufe des Backensatzes). Lage und Drehung trägst du
von Hand ein oder tastest sie im Manuell-Betrieb an: [Antasten → Lage Spannmittel](04_manuell.md#lage-spannmittel-antasten).

Mit Aufspannung legt die Programmier-Simulation das Rohteil (`BLK FORM`) an den festen Backen,
mittig über die Breite und auf die Unterlage; der lose Backen fährt an das Rohteil. Die
Kollisionsprüfung rechnet Kopf, Werkzeug und Halter gegen Grundkörper und beide Backen. Ist das
Rohteil breiter als die größte Öffnung, gibt es einen Hinweis. Gespeichert wird in `spannmittel.json`
neben der Werkzeugdatenbank (anderer Name: `[CYCLO] FIXTURE_DB`).

## Schnittdaten

![Schnittdaten](bilder/schnittdaten.png)

Drehzahl S und Vorschub F werden **beim Programmieren** berechnet und stehen sichtbar im `TOOL CALL`.
Dafür gibt es zwei Quellen, die zusammenspielen:

1. **Presets am Werkzeug** (Werkzeugverwaltung, Gruppe *Technologie*): beliebig viele Einträge mit
   Name, Werkstoff, Bearbeitung, vc, fz (Fräser) bzw. f/U (Bohrer), n, F, F Eintauchen, Kühlung –
   wie die Schnittdaten einer Fusion-Werkzeugbibliothek. Werkstoff leer = gilt für alle.
2. **Schnittdatentabelle** (Tabellen → *Schnittdaten*): je Werkstoff × Schneidstoff vc und
   Vorschub für Schruppen (VC1/F1) und Schlichten (VC2/F2). Sie gilt für Werkzeuge ohne eigenes
   Preset; der Schneidstoff kommt aus dem Feld **TMAT** des Werkzeugs (HM, HSS, …).

Im Programm legt `WMAT "AlMg3"` den Werkstoff fest (NC-Funktion einfügen → Werkzeug). Steht der
Cursor danach auf einem `TOOL CALL`, zeigt die Werkzeugauswahl unter *Schnittdaten* die passenden
Einträge mit fertigem S und F – der beste ist vorgewählt. *Werkzeug übernehmen* schreibt Nummer, S
und F in den Satz (bzw. als Vorgabe in die Dialogfragen). *S/F nicht ändern* lässt S und F stehen.

Gesucht wird in dieser Reihenfolge: Werkstoffname bzw. weiterer Name (z. B. „V2A“) → Werkstoffgruppe
(z. B. N1) → Hauptgruppe (N). Allgemeine Namen wie *Alu*, *Stahl*, *Edelstahl*, *Guss*, *Messing*
– so heißen Presets oft in Fusion – sind den Gruppen zugeordnet. Gerechnet wird
n = vc · 1000 / (π · D), F = n · fz · Schneiden (Fräser), F = n · f (Bohrwerkzeuge) und
F = S · Steigung (Gewindebohrer); Die Drehzahl wird auf NMAX des Werkzeugs und auf die Höchstdrehzahl der Maschine begrenzt (der kleinere Wert gilt, der Vorschub wird anteilig mit verringert). Die Maschinengrenze steht in der INI unter `[SPINDLE_0] MAX_FORWARD_VELOCITY` (in den Maschinenparametern: Spindel → Drehzahl höchstens) oder abweichend unter `[CYCLO] SPINDLE_MAX`.

**Werkstoffe:** Liste mit Name, Gruppe und weiteren Namen; ergänzen nach Bedarf. Der Reiter
*Werkstoffgruppen* zeigt die Einteilung P1…P6 (Stahl), M1…M3 (nichtrostend), K1…K3 (Guss),
N1…N7 (NE-Metalle, Kunststoffe, Verbund), S1…S4 (warmfest, Titan), H1…H4 (gehärtet) mit Festigkeit
und Härte.

**Austausch:** *Importieren (.TAB/.CDT)* liest Schnittdatentabellen der Klartext-Steuerungen (Spalten
WMAT, TMAT, VC1, F1, VC2, F2) und Werkstofftabellen (WMAT.TAB); *Exportieren* schreibt sie in diesem
Format. Fusion-Werkzeugbibliotheken (.json, aus der Fusion-Werkzeugbibliothek exportiert) liest
*Werkzeuge importieren…* in der Werkzeugverwaltung – mit Geometrie, Schneidstoff, Halterlänge als L
und allen Presets. Ein erneuter Import desselben Werkzeugs (gleiche Fusion-ID) aktualisiert die Daten,
Name, Länge, Korrekturen und Standzeit bleiben.

Ablage: `schnittdaten.json` neben der Werkzeugdatenbank (`[CYCLO] CUT_DATA`).

## MDE / Projekte

Die Maschinendatenerfassung (MDE) protokolliert, solange LinuxCNC läuft, was die Maschine tut und
wie viel Strom sie dabei bezieht. Die Laufzeiten lassen sich sofort oder später auf Projekte buchen.
Die Daten schreibt der Dienst `cyclo-mde` (siehe [Einrichten](09_einrichten.md#maschinendatenerfassung-mde));
diese Seite zeigt sie an und bucht.

### Laufzeiten

![Laufzeiten](bilder/mde_laufzeiten.png)

Jede Zeile ist ein Abschnitt mit Beginn, Art, Programm, Ergebnis, Dauer, kWh, Kosten und gebuchtem Anteil:

| Art | Bedeutung |
|---|---|
| Programm | Programm läuft (Pausen werden mitgezählt und getrennt ausgewiesen) |
| Hand/MDI | Maschine an, MDI oder Spindel von Hand |
| Leerlauf | Maschine an, nichts los (Rüsten, Messen) |
| Aus/Not-Aus | LinuxCNC läuft, Maschine aus |
| LinuxCNC aus | Energie zwischen zwei Starts, aus den Zählerständen |

Zu Programmen werden außerdem Dateipfad, Prüfsumme (SHA-1), Werkzeuge, Werkzeugwechsel und die
Spitzenleistung gespeichert. *fertig* oder *abgebrochen* wird aus der höchsten erreichten Programmzeile
geschätzt; Not-Aus während des Programms zählt immer als abgebrochen.

* **Auf Projekt buchen:** Zeilen markieren (Strg/Umschalt für mehrere), Projekt wählen, Anteil in %
  (z. B. 50 % auf zwei Projekte), **Arbeitsschritt** und Bemerkung. Lief dieselbe Datei schon einmal,
  wird das zuletzt gebuchte Projekt vorgeschlagen.
* **Buchung entfernen:** Buchungen der markierten Zeilen löschen.
* Filter: *nur ungebuchte*, *nur Programme und Hand/MDI*, Zeitraum in Tagen.

### Projekte

![Projekte](bilder/mde_projekte.png)

Felder: Projektnummer, Bezeichnung, Auftraggeber, Kundennummer, Lieferant, Bestellnummer,
Ansprechpartner, Teil-/Zeichnungsnummer, Stückzahl, Liefertermin, Status (offen/abgeschlossen) und
Bemerkung. Die Tabelle zeigt je Projekt die gebuchten Stunden, kWh und Kosten.
**Projekt exportieren** schreibt alle gebuchten Laufzeiten als CSV (Semikolon, Dezimalkomma) für die
Tabellenkalkulation.

### Strompreis

Strompreis in €/kWh und optional ein Maschinenstundensatz in €/h, jeweils mit **Gültig-ab-Datum**.
Ältere Laufzeiten behalten den Preis, der damals galt. Der Stundensatz wird nur für Programm und
Hand/MDI gerechnet (ohne Pausen).

### Stromversorgung

![Stromversorgung](bilder/mde_stromversorgung.png)

Reine Anzeige aller Werte des Energiezählers: Spannungen, Ströme, Schein-, Wirk- und Blindleistung je
Phase und gesamt, Leistungsfaktor, Frequenz, Maximal- und Minimalwerte, die aktuelle Messperiode und
die Zählerstände. Der Dienst liest die Werte alle 5 s, die Anzeige aktualisiert alle 2 s. Sind die
Werte älter als 20 s, steht oben in Rot *veraltet*.

Ablage: `mde.sqlite` neben der INI (`[MDE] DB`), aktuelle Zählerwerte in `mde_live.json` daneben.

## Bezugspunkte

![Bezugspunkttabelle](bilder/bezugspunkte.png)

Die Bezugspunkttabelle zeigt die neun Werkstück-Nullpunkte von LinuxCNC:

| NR | LinuxCNC | aktivieren im Programm |
|---|---|---|
| 0 | G54 | `CYCL DEF 247 … Q339=+0` |
| 1 | G55 | `Q339=+1` |
| … | … | … |
| 8 | G59.3 | `Q339=+8` |

Spalten: **DOC** (Kommentar), **X, Y, Z** und die Drehachsen der Maschine, **ROT** (Grunddrehung um Z).
Die Werte sind die **Lage des Werkstück-Nullpunkts in Maschinenkoordinaten**.
Die aktive Zeile ist mit ▶ markiert.

* **Wert ändern:** Zelle anklicken und Zahl eingeben – wird sofort in LinuxCNC geschrieben
  (`G10 L2 Pn`).
* **Bezugspunkt aktivieren:** Zeile wählen und *Bezugspunkt aktivieren* oder Doppelklick auf die
  Nummer (`G54` … `G59.3`).
* **Zeile zurücksetzen:** alle Werte der Zeile auf 0.
* **Bezugspunkt setzen:** springt in den Handbetrieb zum [Antasten/Setzen](04_manuell.md#bezugspunkt-setzen).

Änderungen sind nur bei eingeschalteter Maschine und ohne laufendes Programm möglich. LinuxCNC
speichert die Werte in seiner Parameterdatei (`[RS274NGC] PARAMETER_FILE`); die Oberfläche liest sie
beim Start, den Kommentar DOC hält sie in `preset_doc.json` im Arbeitsverzeichnis.
