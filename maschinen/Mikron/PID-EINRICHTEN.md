# PID der B-Achse automatisch einstellen

Programm: [`cyclo/tools/pid_einrichten.py`](../../cyclo/tools/pid_einrichten.py),
Startbefehl `cyclo-pid-einrichten` (legt `cyclo-update` bzw. das Installationsskript an).

Die B-Achse (Harmonic Drive FHA-40 am HA-220) bekommt vom Verstärker einen
**Drehzahl**-Sollwert (±10 V). LinuxCNC regelt die Lage mit der Komponente `pid.b`.
Das Programm stellt deren Werte so ein, dass die Achse beim Fahren möglichst wenig
nachläuft (schnell) und am Ziel ruhig und genau steht (genau).

Es arbeitet nur mit den Pins `pid.b.*` und `joint.3.*`. Darum funktioniert es mit der
jetzigen Mesa-Verdrahtung (7i77 `analogout0`, `encoder.00`) genauso wie nach der
Umstellung auf EtherCAT (EL4132/EL5101, PR #10) – nichts umstellen.

## Was das Programm macht

| Schritt | Was passiert | Ergebnis |
|---|---|---|
| 1 Ausgangsmessung | Prüffahrt mit den Werten aus der INI | Vergleichsbasis (Note 100) |
| 2 Strecke vermessen | je eine Fahrt hin und zurück mit 30, 60 und 100 % Geschwindigkeit; Ausgleichsrechnung Spannung ↔ Drehzahl | **FF1** (Geschwindigkeits-Vorsteuerung), **FF2** (Beschleunigung), **BIAS** (Nullpunktfehler des Verstärkers) |
| 3 P erhöhen | P in Schritten ×1,25, bis die Achse schlecht gedämpft wird oder deutlich schlechter abschneidet | P = 60 % der Grenze |
| 4 I und D | wenige Werte ausprobieren, nur behalten, was besser ist | meist I klein/0, D klein/0 |
| 5 Feinschliff | FF1 ±3/6 %, FF2 ×0,5…1,5 | |
| 6 Schlussvergleich | alt gegen neu, Protokoll, Frage: in die INI schreiben? | |

Die **Prüffahrt** (für jede Einstellung): ±Weg (Standard 10°) mit voller Geschwindigkeit hin
und zurück, dann ein kleiner Schritt 0,05° hin und zurück. Bewertet werden Schleppfehler
in Fahrt (Mittel und Spitze), Einschwingzeit, Überschwingen und Reststandfehler.
Die **Note** ist 100 für die alten Werte; kleiner ist besser.

Der größte Gewinn kommt fast immer von **FF1**: Jetzt steht FF1 = 0, dann muss der
Regler den ganzen Sollwert aus dem Schleppfehler machen – bei 30 °/s läuft die Achse
deshalb deutlich hinterher (darum musste FERROR auf 10° stehen). Mit richtigem FF1
macht die Vorsteuerung die Bewegung, P/I/D korrigieren nur noch den Rest.

## Sicherheit

* Vor jeder Fahrt mit neuen Werten wird 0,6 s im **Stillstand** gemessen. Schwingt die
  Achse, werden sofort die letzten guten Werte gesetzt.
* **Live-Wache**: übersteigt der Schleppfehler 3 × den größten Fehler der letzten guten
  Messung, bricht das Programm die Fahrt ab und setzt die guten Werte zurück.
* **Echtzeit-Wache** (im Servotakt, unabhängig vom Programm): `abs` + `wcomp` auf
  `joint.3.amp-fault-in` – beim doppelten Wert der Live-Wache schaltet LinuxCNC die
  Maschine aus. Wird beim Beenden wieder ausgebaut.
* Die Werte werden nur über `halcmd setp` geändert; die INI bleibt unverändert, bis du
  am Ende ausdrücklich mit `j` bestätigst (vorher wird eine Sicherung `Mikron.ini.vor-pid-…`
  angelegt).
* Abbruch jederzeit mit **Strg+C** (alte Werte werden zurückgesetzt) oder Not-Aus.

## So geht's an der Maschine

1. LinuxCNC mit der Mikron-Konfiguration starten, Not-Aus lösen, Maschine EIN,
   **B referenzieren**.
2. **Z hochfahren** und den Kopf so stellen, dass er ±10° frei schwenken kann.
   Spindel aus, kein Werkzeug mit Unwucht.
3. TCP aus (M429), Vorschub-Override ist egal (wird für die Messung auf 100 % gesetzt).
4. Zweites Terminal öffnen:

   ```
   cyclo-pid-einrichten --ini ~/linuxcnc/configs/Mikron/Mikron.ini
   ```

   (Pfad zur eigenen INI anpassen.) Sicherheitsfragen mit `j` bestätigen.
5. Dauer: etwa 3–6 Minuten. Die Achse fährt in dieser Zeit viele Male hin und her.
6. Am Ende: Vergleich alt/neu ansehen, mit `j` in die INI übernehmen. Danach wird auch
   ein **kleinerer FERROR** vorgeschlagen (5 × größter Schleppfehler) – das ist ein großer
   Sicherheitsgewinn gegenüber 10°.

Das Protokoll liegt danach neben der INI: `pid_einrichten_B_<Datum>.txt`.

### Nützliche Optionen

| Option | Bedeutung |
|---|---|
| `--weg 5` | kleinerer Prüfweg in Grad (Standard 10) |
| `--geschw 50` | Prüfgeschwindigkeit in % von MAX_VELOCITY (Standard 100) |
| `--grenze 0.5` | feste Abbruchgrenze in Grad statt automatisch |
| `--p-max 4` | P höchstens auf das 4-fache erhöhen (Standard 8) |
| `--sim` | ohne Maschine mit eingebautem Modell ausprobieren |
| `--joint 2 --achse Z --pid pid.z` | andere Servoachse mit eigener pid-Komponente |

Zum Ausprobieren daheim: `cyclo-pid-einrichten --sim` (oder `--sim --ini Mikron.ini`
für die eigenen Startwerte) – läuft in unter einer Sekunde und zeigt den ganzen Ablauf.

## Warum nicht `at_pid` (LinuxCNC-Autotune)?

`at_pid` schaltet die Achse in Relais-Schwingung und rechnet daraus P/I/D nach
Ziegler-Nichols. Das passt schlecht zu einem Verstärker im **Drehzahl**-Modus: dort ist
die Vorsteuerung FF1 der wichtigste Wert, und den liefert `at_pid` nicht. Außerdem muss
dafür `pid` in der HAL gegen `at_pid` getauscht werden, und die Achse schwingt dabei
absichtlich. Dieses Programm braucht keine HAL-Änderung und fährt nur normale Wege.

## Grenzen

* Gedacht für Achsen mit Drehzahl-Sollwert (±10 V). Bei Momentenregelung (Strom-Sollwert)
  wäre FF2 der Hauptwert – das Programm misst ihn zwar mit, ist dafür aber nicht abgestimmt.
* Getestet mit dem eingebauten Achsmodell und einer LinuxCNC-Simulation mit PID-Servoachse,
  noch **nicht an der echten Mikron**. Beim ersten Mal mit `--weg 5 --geschw 50` beginnen.
* Die `sampler`-Komponente darf nicht schon geladen sein (sonst LinuxCNC neu starten).
