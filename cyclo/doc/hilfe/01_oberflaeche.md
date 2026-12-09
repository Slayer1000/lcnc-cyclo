# Aufbau der Oberfläche

[← Inhalt](README.md)

![Programmieren](bilder/programmieren.png)

Die Oberfläche ist in feste Bereiche gegliedert:

| Bereich | Lage | Inhalt |
|---|---|---|
| **Steuerungsleiste** | links | Zurück, die Betriebsarten (Start, Dateien, Tabellen, Programmieren, Manuell, Programmlauf), darunter Status, Rechner, Bildschirmtastatur, Einstellungen und die Uhr |
| **Informationsleiste** | oben | aktive Betriebsart und Anwendung, Zustandsfelder (Maschine, Programm, T, S, F, Overrides, TCPM), Steuerung (LinuxCNC oder Simulation), Meldungen (Glocke), Hilfe **?** |
| **Anwendungsleiste** | unter der Informationsleiste | Reiter der Anwendungen der Betriebsart (z. B. *Handbetrieb · MDI · Referenz anfahren*) bzw. der geöffneten Programme; rechts das Menü **Arbeitsbereiche** |
| **Arbeitsbereiche** | Mitte | Positionen, Programm, Formular, Simulation, Status, Tabellen … – in Spalten angeordnet |
| **Funktionsleiste** | unten | Schaltflächen der aktiven Anwendung (wie die Softkeys) |
| **Herstellerleiste** | rechts | NOT-AUS, Maschine EIN, Spindel, Kühlmittel, Override-Regler F% / FMAX / S%, **NC-Start**, **NC-Stopp** |

## Betriebsarten

| Betriebsart | Anwendungen | Wofür |
|---|---|---|
| Start | Startmenü | Kacheln zu den Betriebsarten, Maschineninfo |
| Dateien | Dateiverwaltung | Programme anlegen, öffnen (→ Programmieren) oder wählen (→ Programmlauf), Ordner wechseln; links Favoriten (★), Letzte Dateien und Papierkorb |
| Tabellen | Werkzeugverwaltung, Bezugspunkte | [Tabellen](06_tabellen.md) |
| Programmieren | ein Reiter je geöffnetem Programm | [Programmieren](02_programmieren.md), [Simulation](03_simulation.md) |
| Manuell | Handbetrieb, MDI, Referenz anfahren | [Manueller Betrieb](04_manuell.md) |
| Programmlauf | Programmlauf | [Programmlauf](05_programmlauf.md) |

## Arbeitsbereiche anpassen

* Jeder Arbeitsbereich hat oben rechts **□** (maximieren / zurück) und **×** (ausblenden).
* Über **Arbeitsbereiche ▾** in der Anwendungsleiste werden Bereiche ein- und ausgeblendet.
* Die Spaltenbreiten lassen sich an den Trennlinien ziehen.

## Meldungen

Fehler (z. B. Übersetzungsfehler, Endschalter, LinuxCNC-Fehlermeldungen) erscheinen kurz in der
Statuszeile unten und bleiben in der Liste hinter der **Glocke** in der Informationsleiste.

## Einstellungen

**Einstell.** in der Steuerungsleiste öffnet die Einstellungen mit mehreren Reitern:

- **Darstellung**: Hell / Dunkelmodus, Schriftgröße und Sprache. Gilt sofort, die Sprache nach dem
  Neustart der Oberfläche. Startoptionen dazu in [Einrichten](09_einrichten.md).
- **Bedienung**: persönliche Einstellungen, die jeder Benutzer für sich festlegt. Sie liegen in
  `~/.config/lcnc-cyclo/einstellungen.json`, nicht in der Maschinenkonfiguration.
  - *Werkzeuglänge im Handbetrieb automatisch einrechnen (G43)*: Ist ein Werkzeug eingewechselt,
    seine Längenkorrektur aber nicht aktiv (z. B. nach dem Einschalten), schaltet Cyclo im
    Handbetrieb G43 ein. Die Positionsanzeige zeigt dann immer die Werkzeugspitze, wie an einer
    TNC. Ausgeschaltet (Vorgabe) gilt das LinuxCNC-Verhalten: bis zum ersten TOOL CALL bzw. G43
    bezieht sich die Anzeige auf die Spindelnase. Beim Setzen eines Bezugspunkts in Z wird die
    Werkzeuglänge in jedem Fall berücksichtigt.
- **Anzeige**:
  - *Systemlast unten rechts anzeigen*: unter NC-Stopp drei Zeilen, jede Sekunde neu. **RT** ist
    die mittlere Last der isolierten Echtzeit-Kerne (`isolcpus`), **GUI** die der übrigen Kerne,
    auf denen die Oberfläche läuft, **RAM** der belegte Arbeitsspeicher. Gelb ab 60 %, rot ab
    85 %. Der Tooltip zeigt die Kernnummern und die Last je Kern. Ohne isolierte Kerne steht bei
    RT ein Strich.
- **Simulation**:
  - *Werkzeug in der Simulation*: **Pfeil** (schnelle Markierung), **Fräswerkzeug** (Schneide gelb,
    Schaft grau, in echter Form – Kugel, Bohrerspitze, Eckenradius, auch geschwenkt) oder **Halter mit
    Fräswerkzeug** (zusätzlich der zugeordnete Halter aus Tabellen → Halter, grün).
  - Klick auf einen Befund in der Meldungsliste (Kollision, Eilgang im Material, Halter …) springt
    im Programm-Test an die Stelle: der Abtrag läuft bis dorthin, das Werkzeug steht dort, wo es
    passiert.
  - *Abtragssimulation rechnen*: *In der Oberfläche* (Vorgabe) wie bisher, oder *Im
    Simulationsdienst cyclo-simd*. Der Dienst ist ein eigenes Programm
    ([cyclo-simd](https://github.com/Slayer1000/cyclo-simd)), das den Abtrag in einem anderen
    Prozess rechnet – auf diesem Rechner mit niedrigster Priorität oder auf einem Zusatzrechner
    im Haus-LAN. Die Oberfläche bleibt dabei flüssig; unten in der Simulation steht der
    Fortschritt. Ist der Dienst nicht erreichbar oder meldet einen Fehler, rechnet die Oberfläche
    wie bisher selbst und zeigt einmal einen Hinweis. Endschalter und Maschinenkollision prüft
    die Oberfläche weiterhin selbst. Der Dienst liefert auch die Zwischenstände: Programm-Test
    (Abspielen, Einzelsatz, Schieberegler) und die Werkstückansicht beim Fräsen zeigen den Abtrag,
    ohne ihn auf diesem Rechner zu rechnen.
  - *Qualität im Dienst*: wie fein der Dienst rechnet – *Automatisch* (Vorgabe: Empfehlung aus dem
    Leistungstest, den der Dienst auf seinem Rechner macht), *Normal* (wie in der Oberfläche), *Fein*,
    *Sehr fein* oder *Höchste*. Feinere Stufen zeigen kleine Absätze und Restmaterial genauer, brauchen
    aber mehr Rechenzeit im Dienst. Zum Zeichnen verkleinert die Oberfläche sehr feine Raster, damit sie
    flüssig bleibt; die Statuszeile zeigt das gerechnete Raster.
  - *Adresse des Simulationsdienstes*: Dienst auf diesem Rechner – Pfad zu seinem Socket, leer =
    Standard (`$XDG_RUNTIME_DIR/cyclo-simd.sock`). Dienst auf einem Zusatzrechner oder Server im
    Haus-LAN – `ws://rechner:port`, z. B. `ws://192.168.21.50:8765`.
  - *Zugangsschlüssel des Simulationsdienstes*: nur für einen Dienst im Netz; derselbe Schlüssel wie
    beim Dienst. Einrichten des Zusatzrechners: [Simulationsdienst](09_einrichten.md#simulationsdienst-optional-zusatzrechner).
  - **Verbindung prüfen**: verbindet sich mit den eingetragenen Werten (auch noch nicht gespeichert)
    und zeigt Name des Dienstes, Rechenkern, Grafikkarte und die empfohlene Qualität aus dem
    Leistungstest – oder den Grund, warum es nicht klappt (nicht erreichbar, Schlüssel falsch …).
- **Prüfungen**: was Simulation und Prüfung beim Berechnen machen. Oben die Schnellwahl *Umfang*:
  *Alles*, *Ohne Maschinenmodell*, *Grundprüfungen*, *Keine Prüfungen* – oder einzelne Häkchen
  (dann steht dort *Eigene Auswahl*).

  | Prüfung | Woher | Braucht |
  |---|---|---|
  | *Maschine als 3D-Modell* | Ansicht „Maschine“ in der Simulation | Maschinenmodell (`[CYCLO] MACHINE_MODEL`) |
  | *Maschinenkollision* | Bahn gegen Kopf, Tisch, Spannmittel, Rohteil; mit Halter auch Halter gegen Tisch | 3D-Modell an |
  | *Verfahrbereich* | Bahn gegen die Software-Endschalter | – |
  | *Eilgang im Material* | Abtragssimulation | – |
  | *Werkzeug unter Rohteilunterkante* | Abtragssimulation | – |
  | *Schaft und Halter gegen Werkstück* | Abtragssimulation: LCUTS und Halterkontur | Halter im Werkzeug (Feld *Halter*) für die Kontur |
  | *Halter in der Maschinenansicht* | nur Anzeige | 3D-Modell an |

  Ausgeschaltete Prüfungen kosten keine Rechenzeit und erscheinen nicht in den Befunden; offene
  Programme werden nach dem Übernehmen neu geprüft. Auch der Simulationsdienst rechnet nur die
  eingeschalteten Prüfungen. Schaft und Halter werden auch bei geschwenkter B-Achse geprüft.
- **CAD**:
  - *SolidCraft (Pfad zu solidcraft-cli)* – optional; erst mit diesem Eintrag gibt es in
    Programmieren den Arbeitsbereich [CAD-Modell](02_programmieren.md#cad-modell-step). Leer = aus.
  - *Umkreisen um*: Drehpunkt beim Drehen der CAD-Ansicht mit der Maus – *Unter dem Cursor*
    (Vorgabe; neben dem Modell die Modellmitte) oder immer die *Modellmitte*.
  - *Drehstil*: *Frei* (Vorgabe; das Modell folgt der Maus in jede Richtung, auch über Kopf) oder
    *Drehteller* (waagrecht ziehen dreht um die senkrechte Achse, Z bleibt oben).
- **Maschine**: Maschinenparameter, Diagnose (HAL-Plan, HAL-Werkzeuge) und Test der
  Maschinentastatur.

## Ausschalten

**Aus** (unten in der Steuerungsleiste) startet die Oberfläche oder LinuxCNC neu oder fährt den
Rechner herunter – siehe [Einrichten](09_einrichten.md#ausschalten-und-neustart).

## Herstellerleiste

| Taste | Wirkung |
|---|---|
| NOT-AUS | löst bzw. setzt den Not-Aus (LinuxCNC `estop`) |
| Maschine | Maschine ein / aus |
| Spindel ↻ / Spindel 0 | Spindel rechts mit Handdrehzahl (1000 1/min) / aus; andere Drehzahl über *S…* im Handbetrieb |
| Kühlmittel | Kühlung ein / aus |
| F% · FMAX · S% | Vorschub-, Eilgang- und Drehzahl-Override |
| NC-Start | im Programmlauf: Programm starten bzw. fortsetzen; im MDI: Satz ausführen |
| NC-Stopp | erst Halt (Pause), zweites Drücken bricht ab |


## Favoriten, Letzte Dateien, Papierkorb

In **Dateien** stehen links neben dem Ordnerbaum drei Listen:

- **★ Favoriten** – Datei markieren und **Favorit ☆/★** drücken; nochmals drücken entfernt sie wieder.
- **🕘 Letzte Dateien** – die zuletzt geöffneten oder im Programmlauf gewählten Programme (25).
- **🗑 Papierkorb** – **Löschen** verschiebt Dateien hierher. **Wiederherstellen** legt sie an den alten
  Ort zurück (ist der Name dort schon belegt, mit dem Zusatz „(wiederhergestellt)“). Endgültig weg sind
  sie erst nach **Papierkorb leeren**.

Doppelklick in Favoriten und Letzte Dateien öffnet das Programm. Alles liegt im Arbeitsordner der
Oberfläche (`[CYCLO] WORK_DIR`, Vorgabe `~/.lcnc-cyclo`: `dateien.json`, `papierkorb/`).

## Tauschlaufwerk (Server)

**⇄ Tauschlaufwerk** links in **Dateien** zeigt einen Ordner auf dem Server (per SSH, ohne
eingebundenes Netzlaufwerk). Einrichten: [Einrichten → Tauschlaufwerk](09_einrichten.md#tauschlaufwerk-server-per-ssh).

- Doppelklick auf einen Ordner wechselt hinein, **⬆** wieder hinaus.
- **Vom Server holen** kopiert die gewählten Dateien in den lokalen Ordner (Vorgabe
  `Tauschlaufwerk` im Programmordner, Unterordner wie auf dem Server). Doppelklick auf eine Datei
  holt sie und öffnet sie gleich in Programmieren.
- **Auf Server schreiben** schreibt die im Ordnerbaum gewählte Datei (sonst Dateiauswahl) in den gerade
  angezeigten Serverordner – mit Rückfrage, vorhandene Dateien werden erst nach *Ja* ersetzt.
- Spalte **Lokal**: ✓ gleich, ↓ Server ist neuer, ↑ lokale Kopie ist neuer (dann fragt *Holen* nach).

Gefräst wird immer von der lokalen Kopie. Übertragen wird nur im Stillstand; startet ein Programm
oder MDI-Satz, bricht die Übertragung ab. Die Softkeys erscheinen erst, wenn ein Server eingetragen ist.
