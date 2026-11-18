# Über LCNC-Cyclo – Herkunft und Marken

## Was LCNC-Cyclo ist

LCNC-Cyclo ist eine eigenständige, werkstattorientierte Bedienoberfläche für
[LinuxCNC](https://linuxcnc.org). Die Maschine steuert ausschließlich das **unveränderte LinuxCNC**:
Bahnplanung, Kinematik, Werkzeugkorrektur, Echtzeit und Ein-/Ausgänge laufen im Original.
LCNC-Cyclo ist ein Fork von LinuxCNC und steht wie dieses unter der GNU General Public License.

## Was an LinuxCNC geändert ist

Am LinuxCNC-Quellcode ist fast nichts geändert. Grundlage ist der LinuxCNC-Entwicklungszweig
`master` vom 12.11.2026 (Commit `6a9c2b6349`, „Fixed broken links in README.md (#4834)“).
Gegenüber diesem Stand gibt es nur:

| Datei | Art | Zweck |
|---|---|---|
| `src/emc/kinematics/xyzbh-kins.c` | **neu** | Kinematikmodul für XYZ mit Schwenkkopf B (Drehachse parallel Y), umschaltbar Achsen direkt / TCP über switchkins, Parameter `pivot-length`, `tool-length`, `b-direction` |
| `src/Makefile` | 2 Ergänzungen | baut `xyzbh-kins` mit; nimmt `src/emc/usr_intf/cyclo` in die Oberflächen auf |
| `src/emc/usr_intf/cyclo/Submakefile` | **neu** | installiert die Startskripte `lcnc-cyclo`, `dialog2ngc`, `lcnc-cyclo-start` nach `bin/` |
| `README.md`, `.gitignore` | Ergänzung | Hinweis auf den Fork; Ablageort von linuxcnc-ethercat ausgenommen |

Alles andere ist neu hinzugekommen und liegt in eigenen Ordnern, die LinuxCNC nicht verwendet:
`cyclo/` (Oberfläche, Übersetzer, Simulation, Hilfe), `configs/sim/cyclo/` (Simulations-
konfigurationen), und `maschinen/` (Konfiguration der eigenen Maschine).
Interpreter, Bahnplaner, Motion, HAL, Treiber und alle anderen Kinematiken sind unverändert;
Funktionen wie die geschwenkte Bearbeitungsebene (`G68.2`, `G53.1`) oder die M428/M429-Remaps
kommen aus dem offiziellen LinuxCNC. Die Oberfläche spricht mit LinuxCNC nur über die
öffentlichen Schnittstellen (Python-Modul `linuxcnc`, `hal`, `halcmd`, INI-Dateien).

## Wie Dialogprogramme verarbeitet werden

Es wird **kein Steuerungscode eines Herstellers ausgeführt**. LCNC-Cyclo liest Programme in
Dialogsyntax (Dateiendung `.h`) und übersetzt sie vor dem Lauf mit einem eigenen Übersetzer in
**LinuxCNC-G-Code** (RS274NGC). Auf der Maschine läuft nur dieser G-Code. Jede Übersetzung lässt
sich in der G-Code-Ansicht Zeile für Zeile nachvollziehen; Zyklen werden entweder als eigene
LinuxCNC-Unterprogramme oder als beim Übersetzen berechnete Bahnen ausgegeben.

## Was nicht enthalten ist

* keine Software, Firmware, Programmteile oder Daten von HEIDENHAIN
* keine Texte, Bilder, Symbole oder Logos aus HEIDENHAIN-Handbüchern oder -Bedienoberflächen

Oberfläche, Symbole, Farben, Hilfe, Zyklenbeschreibungen, Hilfsbilder sowie Kurznamen, Fragen,
Vorgabewerte und Eingabebereiche der Zyklusparameter sind eigene Arbeit. Dem Programmformat folgt
nur, was zum Lesen vorhandener Programme gleich sein muss: die Befehlswörter (z. B. `L`, `CC`,
`TOOL CALL`, `CYCL DEF`), die Zyklusnummern sowie die Nummern der Q-Parameter und ihre Reihenfolge.

Die Matrixtastatur wird über einen Arduino mit eigener Firmware als normale USB-Tastatur und
serielle Schnittstelle angeschlossen; auch hier ist keine Herstellersoftware beteiligt.

## Bezug zu HEIDENHAIN

Die Bedienung ist aus praktischer Erfahrung an HEIDENHAIN-TNC-Steuerungen entstanden: Wer solche
Steuerungen kennt, soll sich an einer LinuxCNC-Maschine schnell zurechtfinden. LCNC-Cyclo kann
Dialogprogramme lesen, wie sie HEIDENHAIN-TNC-Steuerungen verwenden – in dem Umfang, den diese
Hilfe beschreibt ([Dialog-Befehle und G-Code](08_dialog.md), [Zyklen](07_zyklen.md)).

## Marken

HEIDENHAIN und TNC sind Marken der DR. JOHANNES HEIDENHAIN GmbH. LCNC-Cyclo ist ein unabhängiges
Projekt; es steht in keiner Verbindung zur DR. JOHANNES HEIDENHAIN GmbH und wird von ihr weder
unterstützt noch geprüft. Die Namen werden nur genannt, um die Herkunft der Bedienidee und die
Kompatibilität zu beschreiben.

## Fehler melden

Der Käfer oben rechts neben der Hilfe öffnet einen Fehlerbericht. Vor dem Öffnen wird ein
Bildschirmfoto gemacht. Im Dialog trägst du deinen Namen und eine kurze Beschreibung ein: was du
gemacht hast, was passiert ist und was du erwartet hättest. Das NC-Programm geht nur mit, wenn du
das Häkchen setzt.

Mitgeschickt werden außerdem die letzten Bedienschritte (geklickte Knöpfe und Reiter,
Sondertasten, Betriebsart, MDI-Befehle, Start/Stopp, Meldungen; eingetippter Text nicht), der
Maschinenzustand, die Version, die INI und die LinuxCNC-Logs.

Mit **Senden** geht der Bericht direkt an das Projekt. Klappt das nicht (keine Verbindung), bleibt
er in `~/lcnc-cyclo-berichte` liegen und wird beim nächsten erfolgreichen Senden mitgeschickt.
**Nur speichern** legt ihn dort ab, ohne zu senden.

Tritt ein Fehler in der Oberfläche auf, bietet das Hinweisfenster direkt **Fehler melden…** an.
Wurde LCNC-Cyclo beim letzten Mal nicht sauber beendet (Absturz), fragt es beim nächsten Start
nach einem Bericht. Das Bedienprotokoll bis zum Absturz ist dann schon gesichert.

## Berechnete Programme zwischenspeichern

Beim Öffnen übersetzt LCNC-Cyclo ein Programm, berechnet die Bahn für die Simulation und prüft
sie gegen Endschalter und Maschinenbauteile. Das Ergebnis wird in `~/.cache/lcnc-cyclo/berechnet`
abgelegt. Beim nächsten Öffnen wird es von dort geladen, wenn eine Prüfsumme über alle Einflüsse
passt: Programmtext, Daten der benutzten Werkzeuge, Einstellungen, Nullpunkt, Maschinenmodell,
aufgerufene Programme und Stand von Cyclo und Zyklen. Ändert sich davon etwas, wird neu gerechnet.

Der Ordner wird auf 300 MB begrenzt, die ältesten Einträge werden zuerst gelöscht. Er kann
jederzeit gelöscht werden, dann wird beim nächsten Öffnen einfach neu gerechnet.

Zum Messen gibt es ein großes Testprogramm: `python3 tools/make_perf_program.py` erzeugt
`examples/PERF_GEHAEUSE.h` (alle Beispiele, Bohrbild mit 300 Bohrungen, 3D-Schlichten mit
18.000 Sätzen).
