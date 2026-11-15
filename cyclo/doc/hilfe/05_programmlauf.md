# Programmlauf

[← Inhalt](README.md)

![Programmlauf](bilder/programmlauf.png)

1. **Programm wählen…** in der Funktionsleiste (oder in Dateien *Wählen (Programmlauf)*, oder im
   Programmieren *Im Programmlauf wählen*). Das Programm wird übersetzt; bei Fehlern ist der Start
   gesperrt und die Meldung nennt den Satz.
2. Bezugspunkt prüfen (Positionen oben: `⌖ 0 (G54)`) und Werkzeuge in der Werkzeugtabelle.
3. **NC-Start** in der Herstellerleiste.

Während des Laufs markiert der **Ausführungscursor** den Dialogsatz, der gerade abgearbeitet wird –
auch innerhalb von Zyklen bleibt er auf dem Aufrufsatz. Die Simulation zeigt die gefahrene Bahn grün.

| Funktion | Wirkung |
|---|---|
| Einzelsatz | jeder Satz einzeln mit NC-Start |
| Halt bei M1 | wahlweiser Programmhalt `M1` hält an (aus: wird übergangen) |
| Überspringen / | Sätze mit `/` (z. B. `5 /L X+20`) werden ausgelassen; wirkt beim nächsten Start |
| GOTO Satznummer | Cursor auf einen Satz setzen (z. B. für den Satzvorlauf) |
| Satzvorlauf | Programm ab dem Satz unter dem Cursor starten (siehe unten) |
| Öffnen im Editor | dasselbe Programm im Programmieren öffnen, Cursor auf demselben Satz; zurück mit *Im Programmlauf wählen* |
| NC-Stopp | einmal: Halt (fortsetzen mit NC-Start), zweimal: Abbruch |
| Interner Stopp | Programm abbrechen |
| Override-Regler | Vorschub, Eilgang, Drehzahl während des Laufs |

## Satzvorlauf

Den Startsatz in der **Gliederung** antippen (oder mit GOTO bzw. dem Cursor wählen), dann
**Satzvorlauf**. Die Oberfläche ermittelt aus dem Programm, was bis dahin gilt – Werkzeug, Nullpunkt,
Maßeinheit, Spindel, Kühlmittel – und den Punkt, an dem das Programm an diesem Satz steht. Sie zeigt den
Anfahrweg an und fährt ihn nach Bestätigung per MDI:

1. Freifahren (`G53 G0 Z0`, einstellbar mit `[CYCLO] BLOCKSCAN_RETRACT`)
2. Werkzeug einwechseln (`T… M6 G43`), Nullpunkt, Spindel und Kühlmittel einschalten
3. In der Ebene im Eilgang auf X/Y (und Drehachsen), dann **im Vorschub** auf Z
   (`[CYCLO] BLOCKSCAN_FEED`, Vorgabe 1000 mm/min)

Danach läuft das Programm ab dem gewählten Satz. Override-Regler vorher niedrig stellen und die
Anfahrbewegung beobachten. Am sichersten ist ein Start an einem `TOOL CALL`, einem Zyklus oder einem
Gliederungssatz (`* - …`). Sätze innerhalb von Unterprogrammen (`LBL`) lassen sich nicht wählen.

Die Ansicht des Programms lässt sich wie im Programmieren auf **G-Code** umschalten.

Werkzeugwechsel: Bei manuellem Wechsel (`hal_manualtoolchange`) fragt LinuxCNC nach dem Werkzeug. Vor
`TOOL CALL` mit `L Z-10 R0 FMAX M91` in Maschinenkoordinaten hochfahren.
