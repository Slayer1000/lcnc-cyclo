# Zyklen-Abgleich mit CAM-Ausgabe

**Deutsch** · [English](zyklenabgleich.en.md)

Ziel: Jeden Bearbeitungszyklus einmal gegen die Ausgabe eines CAM-Systems (Fusion-Postprozessor
für LinuxCNC) legen und die Bahnführung angleichen, wo die CAM-Bahn schonender oder sauberer ist.
Die Parameterbedeutung (Q-Parameter) bleibt dabei unverändert.

## Ablauf je Zyklus

1. Im Dialog ein kleines Testprogramm mit dem Zyklus anlegen (Rohteil 100 × 100 × 20, Nullpunkt
   links unten auf der Oberfläche, Werkzeug D10, ANGLE 3°). Übersetzte G-Code-Ausgabe speichern.
2. Dieselbe Geometrie in Fusion programmieren (passende Strategie, gleiches Werkzeug, gleiche
   Tiefe, Zustellung, Seitenzustellung), mit dem LinuxCNC-Post ausgeben.
3. Beide Dateien zusammen mit dem Prompt unten in den Chat geben.

## Prompt-Vorlage

```text
Zyklenabgleich Zyklus <NR> <NAME> (Repo lcnc-cyclo, Vorgaben: cyclo/doc/zyklenabgleich.md).
Anhang: <NR>Cyclo.ngc (Dialog + übersetzter G-Code), <NR>fusion.ngc (Fusion-Post).
Fusion-Strategie: <z. B. 2D-Tasche / 2D-Kontur / Bohren>, Werkzeug <D, Typ>, Besonderheiten: <…>.

Bitte:
1. Beide Dateien mit unserem Tracer simulieren und die Bahnen nebeneinander als Bild zeigen.
2. Tabelle Fusion vs. Cyclo zu diesen Punkten:
   - Anfahren/Eintauchen (Höhe, Helix/Rampe/senkrecht, Winkel, Durchmesser)
   - Zustellung seitlich und in der Tiefe, Anzahl Bahnen/Ebenen
   - Ecken (Radien der Bahnen, scharfe Richtungswechsel)
   - Übergänge zwischen Bahnen und Ebenen (tangential, Abheben, Rückweg)
   - Schlichten (An-/Abfahren, Freistellen), Wegfahren am Ende
   - Leerwege, doppelte Sätze, Vorschübe
   - Kollisions-/Maßhaltigkeit (Wand, Boden, Inseln)
3. Bewerten, was wir übernehmen (Q-Parameter-Bedeutung bleibt) und was bewusst anders bleibt.
4. Umsetzen in cyclo/dialog/cyclegen.py (gemeinsame Bahnhelfer in pathgeom.py nutzen), Tests in
   tests/test_cycles.py ergänzen (Maße, Richtungswechsel, Steigung, keine Wandverletzung),
   Hilfe 07_zyklen.md (deutsch und englisch) anpassen, alle Tests laufen lassen, committen und pushen.
5. Status-Tabelle in cyclo/doc/zyklenabgleich.md und zyklenabgleich.en.md aktualisieren.
```

## Status

| Zyklus | Thema | Stand |
|---|---|---|
| 251 | Rechtecktasche | angeglichen: gerundete Ringecken, S-Übergänge mit wanderndem Start, Helix ab 1 mm über Oberfläche, tangentiales Wegfahren/Schlichten |
| 252 | Kreistasche | angeglichen: Halbkreis-Spirale ohne Übergänge, Helix neben der Mitte endet tangential im Spiralanfang, Vollkreis an der Wand, tangential wegfahren |
| 253 | Nut | angeglichen: Helix am Nutende endet tangential in dünner Innenschleife, S-Übergang zur Wandbahn; pendelndes Eintauchen (Q366=2) noch offen |
| 254 | Bogennut | offen |
| 256 | Rechteckzapfen | offen |
| 257 | Kreiszapfen | offen |
| 258 | Vieleckzapfen | offen |
| 200–209, 240, 241 | Bohren, Reiben, Tiefbohren, Gewinde | offen |
| 262–267 | Gewindefräsen | offen |
| 220, 221 | Punktemuster | offen (nur Positionierung) |
| 232, 233 | Planfräsen | offen |
| 272 | KT Räumen | neu entwickelt: adaptives Räumen (Helix, Spirale, wachsende Fronten, offene Begrenzung von außen); gegen Fusion 2D-Adaptiv 80 × 80 R18 und freie Kontur verglichen |
| 14, 20–25, 270, 271, 273, 274, 277, 1271 ff. | übrige Konturtaschen, Konturzug | offen |
| 275 | Wirbelnut | offen |
