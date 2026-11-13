# Programmlauf

[← Inhalt](README.md)

![Programmlauf](bilder/programmlauf.png)

1. **Programm wählen…** in der Funktionsleiste (oder in Dateien *Wählen (Programmlauf)*, oder im
   Programmieren *Im Programmlauf wählen*). Das Programm wird übersetzt; bei Fehlern ist der Start
   gesperrt und die Meldung nennt den Satz.
2. Bezugspunkt prüfen (Positionen oben: `⌖ 0 (G54)`) und Werkzeuge in der Werkzeugtabelle.
3. **NC-Start** in der Herstellerleiste.

Während des Laufs markiert der **Ausführungscursor** den Klartext-Satz, der gerade abgearbeitet wird –
auch innerhalb von Zyklen bleibt er auf dem Aufrufsatz. Die Simulation zeigt die gefahrene Bahn grün.

| Funktion | Wirkung |
|---|---|
| Einzelsatz | jeder Satz einzeln mit NC-Start |
| NC-Stopp | einmal: Halt (fortsetzen mit NC-Start), zweimal: Abbruch |
| Interner Stopp | Programm abbrechen |
| Override-Regler | Vorschub, Eilgang, Drehzahl während des Laufs |

Die Ansicht des Programms lässt sich wie im Programmieren auf **G-Code** umschalten.

Werkzeugwechsel: Bei manuellem Wechsel (`hal_manualtoolchange`) fragt LinuxCNC nach dem Werkzeug. Vor
`TOOL CALL` mit `L Z-10 R0 FMAX M91` in Maschinenkoordinaten hochfahren.
