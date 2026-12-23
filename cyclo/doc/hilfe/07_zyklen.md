# Zyklen

Alle Zyklen, die LCNC-Cyclo in LinuxCNC-G-Code übersetzt. Die Beschreibungen und Bilder sind eigene Texte und Zeichnungen; Parameternamen, Fragen und Eingabebereiche sind ebenfalls eigene Formulierungen. Im Formular (Programmieren) zeigt jedes Feld dasselbe Bild mit dem gerade bearbeiteten Maß orange hervorgehoben.

Umsetzung: **G-Code-Unterprogramm** = LinuxCNC rechnet zur Laufzeit; **berechnet** = Bahn wird beim Übersetzen erzeugt und relativ zur Aufrufposition eingebettet; **wirkt sofort** = Koordinatenumrechnung oder Daten für spätere Zyklen (DEF-aktiv).

## Übersicht

- **Bohren:** [200 BOHREN](#zyklus-200), [201 REIBEN](#zyklus-201), [202 AUSDREHEN](#zyklus-202), [203 BOHREN MIT ABNAHME](#zyklus-203), [204 SENKEN VON UNTEN](#zyklus-204), [205 TIEFBOHREN](#zyklus-205), [208 BOHRUNG FRAESEN](#zyklus-208), [240 ZENTRIEREN](#zyklus-240), [241 TIEFBOHREN EINSCHNEIDIG](#zyklus-241)
- **Gewinde:** [206 GEWINDEBOHREN](#zyklus-206), [207 GEWINDEBOHREN STARR](#zyklus-207), [209 GEWINDEBOHREN SPANBRUCH](#zyklus-209), [262 GEWINDEFRAESEN](#zyklus-262), [263 GEWINDE MIT SENKUNG](#zyklus-263), [264 GEWINDE MIT BOHREN](#zyklus-264), [265 GEWINDE HELIX](#zyklus-265), [267 AUSSENGEWINDE](#zyklus-267)
- **Taschen, Zapfen, Nuten:** [251 RECHTECKTASCHE](#zyklus-251), [252 KREISTASCHE](#zyklus-252), [253 NUT](#zyklus-253), [254 BOGENNUT](#zyklus-254), [256 RECHTECKZAPFEN](#zyklus-256), [257 KREISZAPFEN](#zyklus-257), [258 VIELECKZAPFEN](#zyklus-258)
- **Planfräsen:** [232 PLANEN](#zyklus-232), [233 PLANEN MIT WAENDEN](#zyklus-233)
- **Muster:** [220 PUNKTE AUF KREIS](#zyklus-220), [221 PUNKTE AUF RASTER](#zyklus-221)
- **SL-Konturen:** [14 KONTUR](#zyklus-14), [20 KONTURDATEN](#zyklus-20), [21 VORBOHREN](#zyklus-21), [22 RAEUMEN](#zyklus-22), [23 BODEN SCHLICHTEN](#zyklus-23), [24 SEITE SCHLICHTEN](#zyklus-24), [25 KONTURZUG](#zyklus-25), [270 KONTURZUG AN/AB](#zyklus-270), [275 KONTURNUT TROCHOIDAL](#zyklus-275)
- **Konturtaschen:** [271 KT DATEN](#zyklus-271), [272 KT RAEUMEN](#zyklus-272), [273 KT BODEN SCHLICHTEN](#zyklus-273), [274 KT SEITE SCHLICHTEN](#zyklus-274), [277 KT FASE](#zyklus-277), [1271 KT RECHTECK](#zyklus-1271), [1272 KT KREIS](#zyklus-1272), [1273 KT NUT/STEG](#zyklus-1273), [1278 KT VIELECK](#zyklus-1278), [1281 KT BEGRENZUNG RECHTECK](#zyklus-1281), [1282 KT BEGRENZUNG KREIS](#zyklus-1282)
- **Koordinatenumrechnung:** [8 SPIEGELN](#zyklus-8), [10 DREHUNG](#zyklus-10), [11 MASSFAKTOR](#zyklus-11), [26 MASSFAKTOR ACHSWEISE](#zyklus-26), [247 BEZUGSPUNKT](#zyklus-247)
- **Sonderzyklen:** [9 VERWEILZEIT](#zyklus-9), [12 PGM CALL](#zyklus-12), [13 ORIENTIERUNG](#zyklus-13), [32 TOLERANZ](#zyklus-32), [225 GRAVIEREN](#zyklus-225), [2028 GRUNDSTELLUNG](#zyklus-2028), [2225 BESCHRIFTEN](#zyklus-2225)

## Bohren

<a id="zyklus-200"></a>

### 200 BOHREN

Einfaches Bohren mit Spanbruch über Zustellung: Das Werkzeug fährt im Eilgang auf den
Sicherheitsabstand Q200 über der Oberfläche Q203, bohrt mit Q206 jeweils um Q202 tiefer,
fährt zwischendurch zum Entspänen auf den Sicherheitsabstand zurück und endet auf der
Tiefe Q201. Mit Q395 = 1 bezieht sich die Tiefe auf die volle Werkzeugbreite (Bohrerspitze
wird aus T-ANGLE berücksichtigt). Am Ende Rückzug auf den 2. Sicherheitsabstand Q204.

![Zyklus 200](bilder/zyklen/200.svg)

*Umsetzung:* G-Code-Unterprogramm – als LinuxCNC-Unterprogramm `cyclo_cycl200.ngc`, Q-Parameter zur Laufzeit

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Tiefe | -100000...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q202 | Zustellung | 0...100000 |
| Q210 | Pause oben | 0...3600 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q211 | Pause unten | 0...3600 alternativ PREDEF |
| Q395 | Tiefenbezug | 0...1 – 0: Werkzeugspitze, 1: Beginn des vollen Durchmessers |

Beispiel:

```
CYCL DEF 200 BOHREN ~
  Q200=+2 ;SICHERHEITS-ABST. ~
  Q201=-15 ;TIEFE ~
  Q206=+150 ;VORSCHUB TIEFENZ. ~
  Q202=+5 ;ZUSTELL-TIEFE ~
  Q210=+0 ;VERWEILZEIT OBEN ~
  Q203=+0 ;KOOR. OBERFLAECHE ~
  Q204=+50 ;2. SICHERHEITS-ABST. ~
  Q211=+0 ;VERWEILZEIT UNTEN ~
  Q395=+0 ;BEZUG TIEFE
L X+30 Y+20 R0 FMAX M99
```

<a id="zyklus-201"></a>

### 201 REIBEN

Reiben: in einem Zug mit Q206 auf Tiefe Q201, Verweilzeit Q211 am Grund, Rückzug mit dem
Vorschub Q208 (0 = mit Q206).

![Zyklus 201](bilder/zyklen/201.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Tiefe | -100000...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q211 | Pause unten | 0...3600 alternativ PREDEF |
| Q208 | Vorschub Rückzug | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |

<a id="zyklus-202"></a>

### 202 AUSDREHEN

Ausdrehen: Bohren auf Tiefe, Verweilzeit, Spindel orientiert anhalten (M19, Winkel Q336),
Schneide um Q214 von der Wand freifahren und erst dann herausziehen – keine Rückzugsriefe.

![Zyklus 202](bilder/zyklen/202.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Tiefe | -100000...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q211 | Pause unten | 0...3600 alternativ PREDEF |
| Q208 | Vorschub Rückzug | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q214 | Freifahren | 0...4 – 0: Nicht freifahren, 1: Minus 1. Achse, 2: Minus 2. Achse, 3: Plus 1. Achse, 4: Plus 2. Achse |
| Q336 | Spindelwinkel | 0...360 |

<a id="zyklus-203"></a>

### 203 BOHREN MIT ABNAHME

Universal-Bohren: Zustellung Q202, die nach jedem Schritt um Q212 kleiner wird (nicht unter
Q205). Q213 bestimmt, wie oft nur kurz zum Spanbrechen (Q256) statt ganz zurückgefahren wird.
Verweilzeiten oben und unten, Rückzugsvorschub Q208.

![Zyklus 203](bilder/zyklen/203.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Tiefe | -100000...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q202 | Zustellung | 0...100000 |
| Q210 | Pause oben | 0...3600 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q212 | Abnahme | 0...100000 |
| Q213 | Spanbrüche | 0...99999 |
| Q205 | Kleinste Zustellung | 0...100000 |
| Q211 | Pause unten | 0...3600 alternativ PREDEF |
| Q208 | Vorschub Rückzug | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q256 | Rückzug Spanbruch | 0...100000 alternativ PREDEF |
| Q395 | Tiefenbezug | 0...1 – 0: Werkzeugspitze, 1: Beginn des vollen Durchmessers |

<a id="zyklus-204"></a>

### 204 SENKEN VON UNTEN

Rückwärts-Senken mit einem Senkwerkzeug, das durch die Bohrung passt: Spindel orientieren
(Q336), Werkzeug um das Freifahrmaß Q251 in Richtung Q214 versetzen, durch die Bohrung nach
unten fahren, zurück auf Mitte, mit M3 von unten auf die Senktiefe Q249 senken, Verweilzeit
Q255, dann wieder orientiert und versetzt herausfahren. Q250 Materialstärke, Q252
Schneidenhöhe.

![Zyklus 204](bilder/zyklen/204.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q249 | Senktiefe | -100000...100000 |
| Q250 | Materialstärke | 0.0001...100000 |
| Q251 | Ausmittigkeit | 0.0001...100000 |
| Q252 | Schneidenhöhe | -100000...100000 |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q254 | Vorschub Senken | 0...100000 alternativ FAUTO, FU |
| Q255 | Pause | 0...99999 |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q214 | Freifahren | 0...4 – 0: Nicht freifahren, 1: Minus 1. Achse, 2: Minus 2. Achse, 3: Plus 1. Achse, 4: Plus 2. Achse |
| Q336 | Spindelwinkel | 0...360 |

<a id="zyklus-205"></a>

### 205 TIEFBOHREN

Universal-Tiefbohren: wie 203 mit Vorhalteabstand Q258/Q259 (nach dem Entspänen im Eilgang bis
kurz vor den letzten Bohrgrund), Spanbruch alle Q257 und tieferem Startpunkt Q379 für
vorgebohrte Bohrungen.

![Zyklus 205](bilder/zyklen/205.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Tiefe | -100000...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q202 | Zustellung | 0...100000 |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q212 | Abnahme | 0...100000 |
| Q205 | Kleinste Zustellung | 0...100000 |
| Q258 | Vorhalt oben | 0...100000 |
| Q259 | Vorhalt unten | 0...100000 |
| Q257 | Tiefe Spanbruch | 0...100000 |
| Q256 | Rückzug Spanbruch | 0...100000 alternativ PREDEF |
| Q211 | Pause unten | 0...3600 alternativ PREDEF |
| Q379 | Vertiefter Start | 0...100000 |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q208 | Vorschub Rückzug | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q395 | Tiefenbezug | 0...1 – 0: Werkzeugspitze, 1: Beginn des vollen Durchmessers |
| Q373 | Vorschub Wiederanfahren | 0...100000 alternativ FAUTO, FMAX, FU, FZ |

<a id="zyklus-208"></a>

### 208 BOHRUNG FRAESEN

Bohrfräsen: eine Bohrung mit dem Durchmesser Q335 wird schraubenförmig (Helix) gefräst,
Steigung je Umlauf Q334. Bei vorgebohrtem Durchmesser Q342 beginnt die Bahn größer. Q351
wählt Gleich- oder Gegenlauf.

![Zyklus 208](bilder/zyklen/208.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Tiefe | -100000...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q334 | Zustellung je Umlauf | 0...100000 |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q335 | Soll-Ø | 0...100000 |
| Q342 | Vorgebohrt-Ø | 0...100000 |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q370 | Überlappung | 0...1.999 |

<a id="zyklus-240"></a>

### 240 ZENTRIEREN

Zentrieren: wahlweise auf Durchmesser Q344 (Q343 = 1, Tiefe aus dem Spitzenwinkel T-ANGLE
des Werkzeugs) oder auf Tiefe Q201 (Q343 = 0). Verweilzeit Q211.

![Zyklus 240](bilder/zyklen/240.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q343 | Durchmesser/Tiefe | 0...1 – 0: Auf die Tiefe, 1: Auf den Durchmesser |
| Q201 | Tiefe | -100000...100000 |
| Q344 | Senk-Ø | -100000...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q211 | Pause unten | 0...3600 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q342 | Vorgebohrt-Ø | 0...100000 |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |

<a id="zyklus-241"></a>

### 241 TIEFBOHREN EINSCHNEIDIG

Einlippen-Tiefbohren: mit Q253 auf den vertieften Startpunkt Q379 (Pilotbohrung), dort Spindel
in Richtung Q426 mit der Drehzahl Q428 einschalten (Ein-/Ausfahren mit Q427), Kühlung über
die M-Funktionen Q429/Q430, mit Q206 bohren, am Ende Verweilzeit und Rückzug mit Q208.
Optional Zustellung Q202 mit Abnahme Q212 bis Q205.

![Zyklus 241](bilder/zyklen/241.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Tiefe | -100000...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q211 | Pause unten | 0...3600 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q379 | Vertiefter Start | 0...100000 |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q208 | Vorschub Rückzug | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q426 | Drehrichtung An/Ab | 3...5 – 3: Rechtslauf (M3), 4: Linkslauf (M4), 5: Spindel steht |
| Q427 | Drehzahl An/Ab | 1...99999 |
| Q428 | Drehzahl Bohren | 0...99999 |
| Q429 | Kühlung ein | 0...999 |
| Q430 | Kühlung aus | 0...999 |
| Q435 | Pausentiefe | 0...100000 |
| Q401 | Vorschubfaktor % | 0.0001...100 |
| Q202 | Zustellung | 0...100000 |
| Q212 | Abnahme | 0...100000 |
| Q205 | Kleinste Zustellung | 0...100000 |

## Gewinde

<a id="zyklus-206"></a>

### 206 GEWINDEBOHREN

Gewindebohren mit Ausgleichsfutter: Vorschub = Drehzahl × Steigung (Q206), am Grund
Verweilzeit Q211, Drehrichtung wird zum Herausfahren umgekehrt.

![Zyklus 206](bilder/zyklen/206.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Gewindetiefe | -100000...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q211 | Pause unten | 0...3600 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |

<a id="zyklus-207"></a>

### 207 GEWINDEBOHREN STARR

Gewindebohren ohne Ausgleichsfutter (Spindel synchronisiert): LinuxCNC `G33.1` mit der
Steigung Q239 (Vorzeichen = Rechts-/Linksgewinde). Braucht an der echten Maschine einen
Spindelgeber.

![Zyklus 207](bilder/zyklen/207.svg)

*Umsetzung:* berechnet – G33.1

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Gewindetiefe | -100000...100000 |
| Q239 | Steigung | -99.9999...99.9999 |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |

<a id="zyklus-209"></a>

### 209 GEWINDEBOHREN SPANBRUCH

Wie 207 mit Spanbruch: Gewinde in Stufen von Q257, nach jeder Stufe Rückzug um Q256 bzw.
Spindelumkehr. Da `G33.1` immer zum Startpunkt zurückkehrt, beginnt jede Stufe am
Sicherheitsabstand.

![Zyklus 209](bilder/zyklen/209.svg)

*Umsetzung:* berechnet – G33.1, Stufen vom Sicherheitsabstand

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Gewindetiefe | -100000...100000 |
| Q239 | Steigung | -99.9999...99.9999 |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q257 | Tiefe Spanbruch | 0...100000 |
| Q256 | Rückzug Spanbruch | 0...100000 alternativ PREDEF |
| Q336 | Spindelwinkel | 0...360 |
| Q403 | Drehzahlfaktor | 0.0001...10 |

<a id="zyklus-262"></a>

### 262 GEWINDEFRAESEN

Gewindefräsen in eine vorgebohrte Bohrung (Nenndurchmesser Q335, Steigung Q239): Tangential
anfahren, Schraubenlinie(n) über die Gewindetiefe Q201, Q355 Gänge je Umlauf versetzt. Q351
Gleich-/Gegenlauf.

![Zyklus 262](bilder/zyklen/262.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q335 | Soll-Ø | 0...100000 |
| Q239 | Steigung | -99.9999...99.9999 |
| Q201 | Gewindetiefe | -100000...100000 |
| Q355 | Gänge je Umlauf | 0...99999 |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q512 | Vorschub Anfahren | 0...100000 alternativ FAUTO |

<a id="zyklus-263"></a>

### 263 GEWINDE MIT SENKUNG

Senkgewindefräsen: zuerst die Senkung an der Stirnseite (Q358/Q359), dann das Gewinde wie
262. Der Gewindefräser senkt mit seiner Stirn.

![Zyklus 263](bilder/zyklen/263.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q335 | Soll-Ø | 0...100000 |
| Q239 | Steigung | -99.9999...99.9999 |
| Q201 | Gewindetiefe | -100000...100000 |
| Q356 | Senktiefe | -100000...100000 |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q357 | Seitenabstand | 0...100000 |
| Q358 | Stirnsenktiefe | -100000...100000 |
| Q359 | Stirnversatz | 0...100000 |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q254 | Vorschub Senken | 0...100000 alternativ FAUTO, FU |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q512 | Vorschub Anfahren | 0...100000 alternativ FAUTO |

<a id="zyklus-264"></a>

### 264 GEWINDE MIT BOHREN

Bohrgewindefräsen: bohren (Zustellung Q202, Spanbruch Q257/Q256), stirnseitig senken, dann
Gewinde fräsen – alles mit einem Werkzeug.

![Zyklus 264](bilder/zyklen/264.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q335 | Soll-Ø | 0...100000 |
| Q239 | Steigung | -99.9999...99.9999 |
| Q201 | Gewindetiefe | -100000...100000 |
| Q356 | Bohrtiefe | -100000...100000 |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q202 | Zustellung | 0...100000 |
| Q258 | Vorhalt oben | 0...100000 |
| Q257 | Tiefe Spanbruch | 0...100000 |
| Q256 | Rückzug Spanbruch | 0...100000 alternativ PREDEF |
| Q358 | Stirnsenktiefe | -100000...100000 |
| Q359 | Stirnversatz | 0...100000 |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q512 | Vorschub Anfahren | 0...100000 alternativ FAUTO |

<a id="zyklus-265"></a>

### 265 GEWINDE HELIX

Helix-Bohrgewindefräsen: ins volle Material in einer Schraubenbahn mit der Gewindesteigung,
stirnseitige Senkung vor oder nach dem Gewinde (Q360).

![Zyklus 265](bilder/zyklen/265.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q335 | Soll-Ø | 0...100000 |
| Q239 | Steigung | -99.9999...99.9999 |
| Q201 | Gewindetiefe | -100000...100000 |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q358 | Stirnsenktiefe | -100000...100000 |
| Q359 | Stirnversatz | 0...100000 |
| Q360 | Senken wann | 0...1 – 0: Vorher, 1: Nachher |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q254 | Vorschub Senken | 0...100000 alternativ FAUTO, FU |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |

<a id="zyklus-267"></a>

### 267 AUSSENGEWINDE

Außengewinde fräsen an einem Zapfen: Stirnsenken (optional), dann Gewinde von außen um den
Nenndurchmesser Q335.

![Zyklus 267](bilder/zyklen/267.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q335 | Soll-Ø | 0...100000 |
| Q239 | Steigung | -99.9999...99.9999 |
| Q201 | Gewindetiefe | -100000...100000 |
| Q355 | Gänge je Umlauf | 0...99999 |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q358 | Stirnsenktiefe | -100000...100000 |
| Q359 | Stirnversatz | 0...100000 |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q254 | Vorschub Senken | 0...100000 alternativ FAUTO, FU |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q512 | Vorschub Anfahren | 0...100000 alternativ FAUTO |

## Taschen, Zapfen, Nuten

<a id="zyklus-251"></a>

### 251 RECHTECKTASCHE

Rechtecktasche Q218 × Q219 mit Eckenradius Q220 und Drehlage Q224. Schruppen spiralförmig
von innen nach außen mit Bahnüberlappung Q370, Eintauchen nach Q366 (senkrecht, helix- oder
pendelnd mit dem Eintauchwinkel des Werkzeugs), Schlichten von Seite (Q368) und Boden (Q369)
mit Q385. Q215 wählt Schruppen/Schlichten/beides. Lage bezogen auf Q367.

Bahnführung beim Schruppen: Die Helix (Durchmesser knapp unter dem Werkzeugdurchmesser,
Steigung = Eintauchwinkel des Werkzeugs) beginnt 1 mm über der Oberfläche bzw. über der
vorigen Ebene. Die Ringe sind über tangentiale S-Bögen verbunden; der Startpunkt jedes Rings
wandert dabei in Fahrtrichtung weiter, damit keine Marke an einer Stelle entsteht. Innenringe
haben an den Ecken einen kleinen Mindestradius (6,4 % des Werkzeugradius), weiter außen den
Eckenradius Q220 minus Abstand zur Wand. Nach jeder Ebene fährt das Werkzeug mit einem Bogen
tangential nach innen weg und hebt dabei ab. Die Wand wird mit tangentialem An- und
Abfahrbogen geschlichtet. 253 nutzt dieselbe Bahnführung (Helix am Nutende), 252 eine eigene (siehe dort).

![Zyklus 251](bilder/zyklen/251.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q215 | Umfang | 0...2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q218 | Länge | -100000...100000 |
| Q219 | Breite | -100000...100000 |
| Q220 | Eckenradius | 0...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q224 | Drehung | -360...360 |
| Q367 | Lage | 0...4 – 0: Werkzeug steht in der Mitte der Figur, 1: Werkzeug steht an der Ecke links unten, 2: Werkzeug steht an der Ecke rechts unten, 3: Werkzeug steht an der Ecke rechts oben, 4: Werkzeug steht an der Ecke links oben |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q201 | Tiefe | -100000...100000 |
| Q202 | Zustellung | 0...100000 |
| Q369 | Aufmaß Boden | 0...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q338 | Zustellung Schlichten | 0...100000 |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q370 | Überlappung | 0.0001...1.999 |
| Q366 | Eintauchen | 0...2 alternativ PREDEF – 0: Senkrecht, 1: Auf einer Schraubenlinie, 2: Pendelnd |
| Q385 | Vorschub Schlichten | 0...100000 alternativ FAUTO, FU, FZ |
| Q439 | Vorschubbezug | 0...3 – 0: Werkzeugmitte, 1: Schneide nur beim Schlichten, 2: Schneide beim Schlichten und Eintauchen, 3: Immer Schneide |

<a id="zyklus-252"></a>

### 252 KREISTASCHE

Kreistasche Durchmesser Q223, sonst wie 251.

Bahnführung beim Schruppen: Die Helix liegt neben der Mitte und endet tangential in der
Taschenmitte. Von dort läuft eine Spirale aus Halbkreisen nach außen, deren Mittelpunkte
abwechselnd in der Taschenmitte und um den halben Bahnabstand versetzt liegen. So gibt es
keine Übergänge zwischen den Bahnen. Außen schließt ein Vollkreis auf der Wandbahn ab, danach
fährt das Werkzeug mit einem Bogen nach innen weg und hebt dabei ab.

![Zyklus 252](bilder/zyklen/252.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q215 | Umfang | 0...2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q223 | Durchmesser | 0...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q201 | Tiefe | -100000...100000 |
| Q202 | Zustellung | 0...100000 |
| Q369 | Aufmaß Boden | 0...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q338 | Zustellung Schlichten | 0...100000 |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q370 | Überlappung | 0.0001...1.999 |
| Q366 | Eintauchen | 0...1 alternativ PREDEF – 0: Senkrecht, 1: Auf einer Schraubenlinie |
| Q385 | Vorschub Schlichten | 0...100000 alternativ FAUTO, FU, FZ |
| Q439 | Vorschubbezug | 0...3 – 0: Werkzeugmitte, 1: Schneide nur beim Schlichten, 2: Schneide beim Schlichten und Eintauchen, 3: Immer Schneide |

<a id="zyklus-253"></a>

### 253 NUT

Gerade Nut Länge Q218, Breite Q219, gedreht um Q374. Pendelndes oder helixförmiges
Eintauchen in der Nut, Schlichten der Wände.

Bahnführung beim Schruppen: Die Helix sitzt am Ende der Nut-Mittellinie und endet tangential in
einer dünnen Schleife um die Mittellinie. Von dort führt ein S-Bogen auf die Wandbahn; danach
fährt das Werkzeug mit einem Bogen nach innen weg und hebt dabei ab.

![Zyklus 253](bilder/zyklen/253.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q215 | Umfang | 0...2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q218 | Nutlänge | 0...100000 |
| Q219 | Nutbreite | 0...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q374 | Drehung | -360...360 |
| Q367 | Nutlage | 0...4 – 0: Mitte der Nut, 1: Linkes Ende, 2: Mitte des linken Bogens, 3: Mitte des rechten Bogens, 4: Rechtes Ende |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q201 | Tiefe | -100000...100000 |
| Q202 | Zustellung | 0...100000 |
| Q369 | Aufmaß Boden | 0...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q338 | Zustellung Schlichten | 0...100000 |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q366 | Eintauchen | 0...2 alternativ PREDEF – 0: Senkrecht, 1: Auf einer Schraubenlinie, 2: Pendelnd |
| Q385 | Vorschub Schlichten | 0...100000 alternativ FAUTO, FU, FZ |
| Q439 | Vorschubbezug | 0...3 – 0: Werkzeugmitte, 1: Schneide nur beim Schlichten, 2: Schneide beim Schlichten und Eintauchen, 3: Immer Schneide |

<a id="zyklus-254"></a>

### 254 BOGENNUT

Runde Nut auf einem Teilkreis (Mitte Q216/Q217, Teilkreisdurchmesser Q375, Startwinkel Q376,
Öffnungswinkel Q248), Breite Q219. Mehrere Nuten mit Winkelschritt Q378 und Anzahl Q377.

![Zyklus 254](bilder/zyklen/254.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q215 | Umfang | 0...2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q219 | Nutbreite | 0...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q375 | Kreis-Ø | 0...100000 |
| Q367 | Nutlage | 0...3 – 0: Aktuelle Position ohne Bedeutung, 1: Mitte des linken Bogens, 2: Mitte der Nut, 3: Mitte des rechten Bogens |
| Q216 | Mitte X | -100000...100000 |
| Q217 | Mitte Y | -100000...100000 |
| Q376 | Startwinkel | -360...360 |
| Q248 | Öffnungswinkel | 0...360 |
| Q378 | Winkelschritt | -360...360 |
| Q377 | Anzahl | 1...99999 |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q201 | Tiefe | -100000...100000 |
| Q202 | Zustellung | 0...100000 |
| Q369 | Aufmaß Boden | 0...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q338 | Zustellung Schlichten | 0...100000 |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q366 | Eintauchen | 0...2 alternativ PREDEF – 0: Senkrecht, 1: Auf einer Schraubenlinie, 2: Pendelnd |
| Q385 | Vorschub Schlichten | 0...100000 alternativ FAUTO, FU, FZ |
| Q439 | Vorschubbezug | 0...3 – 0: Werkzeugmitte, 1: Schneide nur beim Schlichten, 2: Schneide beim Schlichten und Eintauchen, 3: Immer Schneide |

<a id="zyklus-256"></a>

### 256 RECHTECKZAPFEN

Rechteckzapfen Q218 × Q219 aus einem Rohmaß Q424 × Q425: das Werkzeug fährt von außen an
(Anfahrposition Q437) und arbeitet in Umläufen nach innen.

![Zyklus 256](bilder/zyklen/256.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q218 | Länge | -100000...100000 |
| Q424 | Rohteil Länge | 0...100000 |
| Q219 | Breite | -100000...100000 |
| Q425 | Rohteil Breite | 0...100000 |
| Q220 | Radius/Fase | -100000...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q224 | Drehung | -360...360 |
| Q367 | Lage | 0...4 – 0: Werkzeug steht in der Mitte der Figur, 1: Werkzeug steht an der Ecke links unten, 2: Werkzeug steht an der Ecke rechts unten, 3: Werkzeug steht an der Ecke rechts oben, 4: Werkzeug steht an der Ecke links oben |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q201 | Tiefe | -100000...100000 |
| Q202 | Zustellung | 0...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q370 | Überlappung | 0.0001...1.999 |
| Q437 | Anfahrpunkt | 0...4 – 0: Rechts neben der Figur, 1: Ecke links unten, 2: Ecke rechts unten, 3: Ecke rechts oben, 4: Ecke links oben |
| Q215 | Umfang | 0...2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q369 | Aufmaß Boden | 0...100000 |
| Q338 | Zustellung Schlichten | 0...100000 |
| Q385 | Vorschub Schlichten | 0...100000 alternativ FAUTO, FU, FZ |

<a id="zyklus-257"></a>

### 257 KREISZAPFEN

Kreiszapfen Durchmesser Q223 aus Rohteildurchmesser Q222.

![Zyklus 257](bilder/zyklen/257.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q223 | Fertig-Ø | 0...100000 |
| Q222 | Rohteil-Ø | 0...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q201 | Tiefe | -100000...100000 |
| Q202 | Zustellung | 0...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q370 | Überlappung | 0.0001...1.999 |
| Q376 | Startwinkel | -360...360 |
| Q215 | Umfang | 0...2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q369 | Aufmaß Boden | 0...100000 |
| Q338 | Zustellung Schlichten | 0...100000 |
| Q385 | Vorschub Schlichten | 0...100000 alternativ FAUTO, FU, FZ |

<a id="zyklus-258"></a>

### 258 VIELECKZAPFEN

Vieleckzapfen: regelmäßiges Vieleck mit Q572 Ecken, Bezug auf Inkreis/Umkreis (Q573/Q571),
Eckenradius oder Fase Q220.

![Zyklus 258](bilder/zyklen/258.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q573 | Kreisbezug | 0...1 – 0: Inkreis, 1: Umkreis |
| Q571 | Bezugs-Ø | 0...100000 |
| Q222 | Rohteil-Ø | 0...100000 |
| Q572 | Ecken | 3...30 |
| Q224 | Drehung | -360...360 |
| Q220 | Radius/Fase | -100000...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q201 | Tiefe | -100000...100000 |
| Q202 | Zustellung | 0...100000 |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q370 | Überlappung | 0.0001...1.999 |
| Q215 | Umfang | 0...2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q369 | Aufmaß Boden | 0...100000 |
| Q338 | Zustellung Schlichten | 0...100000 |
| Q385 | Vorschub Schlichten | 0...100000 alternativ FAUTO, FU, FZ |

## Planfräsen

<a id="zyklus-232"></a>

### 232 PLANEN

Planfräsen einer Fläche (Startpunkt Q225/Q226, Größe Q218 × Q219) von Q227 auf Q386 in
Zustellungen Q202, zeilenweise nach Strategie Q389. Bahnüberlappung Q370, Schlichtaufmaß Q369.

![Zyklus 232](bilder/zyklen/232.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q389 | Strategie | 0...2 – 0: Hin und her, Zustellung außerhalb, 1: Hin und her, Zustellung auf der Fläche, 2: Immer in eine Richtung, Rückweg im Eilgang |
| Q225 | Start X | -100000...100000 |
| Q226 | Start Y | -100000...100000 |
| Q227 | Start Z | -100000...100000 |
| Q386 | Ende Z | -100000...100000 |
| Q218 | Länge | -100000...100000 |
| Q219 | Breite | -100000...100000 |
| Q202 | Zustellung | 0...100000 |
| Q369 | Aufmaß Boden | 0...100000 |
| Q370 | Max. Überlappung | 0.0001...1.999 |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q385 | Vorschub Schlichten | 0...100000 alternativ FAUTO, FU, FZ |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q357 | Seitenabstand | 0...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |

<a id="zyklus-233"></a>

### 233 PLANEN MIT WAENDEN

Planfräsen mit Fräsrichtung Q350 und Begrenzungen Q347–Q349: an einer begrenzten Seite fährt
das Werkzeug nicht über den Rand hinaus (z. B. an einer Wand), sonst um den
Seitensicherheitsabstand Q357 darüber.

![Zyklus 233](bilder/zyklen/233.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q215 | Umfang | 0...2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q389 | Strategie | 0...4 – 0: Hin und her, Zustellung außerhalb, 1: Hin und her, Zustellung auf der Fläche, 2: Immer in eine Richtung, Rückweg im Eilgang, 3: Immer in eine Richtung, Rückweg über der Fläche, 4: Von außen nach innen (spiralförmig) |
| Q350 | Fräsrichtung | 1...2 – 1: 1. Achse, 2: 2. Achse |
| Q218 | Länge | -100000...100000 |
| Q219 | Breite | -100000...100000 |
| Q227 | Start Z | -100000...100000 |
| Q386 | Ende Z | -100000...100000 |
| Q369 | Aufmaß Boden | 0...100000 |
| Q202 | Zustellung | 0...100000 |
| Q370 | Max. Überlappung | 0.0001...1.999 |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q385 | Vorschub Schlichten | 0...100000 alternativ FAUTO, FU, FZ |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q357 | Seitenabstand | 0...100000 |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q347 | Begrenzung 1 | -2...2 – 0: Keine Wand, -1: Wand bei 1. Achse minus, +1: Wand bei 1. Achse plus, -2: Wand bei 2. Achse minus, +2: Wand bei 2. Achse plus |
| Q348 | Begrenzung 2 | -2...2 – 0: Keine Wand, -1: 1. Achse minus, +1: 1. Achse plus, -2: 2. Achse minus, +2: 2. Achse plus |
| Q349 | Begrenzung 3 | -2...2 – 0: Keine Wand, -1: 1. Achse minus, +1: 1. Achse plus, -2: 2. Achse minus, +2: 2. Achse plus |
| Q220 | Eckenradius | 0...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q338 | Zustellung Schlichten | 0...100000 |
| Q367 | Flächenlage | -1...4 – -1: Aktuelle Position ist die Mitte, 0: Werkzeug steht in der Mitte der Figur, 1: Werkzeug steht an der Ecke links unten, 2: Werkzeug steht an der Ecke rechts unten, 3: Werkzeug steht an der Ecke rechts oben, 4: Werkzeug steht an der Ecke links oben |

## Muster

<a id="zyklus-220"></a>

### 220 PUNKTE AUF KREIS

Punktemuster auf einem Kreis/Teilkreis (Mitte Q216/Q217, Durchmesser Q244, Start-/Endwinkel
Q245/Q246, Schritt Q247, Anzahl Q241). An jedem Punkt wird der zuletzt definierte
Bearbeitungszyklus aufgerufen. Q301 = 1: zwischen den Punkten auf den 2. Sicherheitsabstand.

![Zyklus 220](bilder/zyklen/220.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q216 | Mitte X | -100000...100000 |
| Q217 | Mitte Y | -100000...100000 |
| Q244 | Kreis-Ø | 0...100000 |
| Q245 | Startwinkel | -360...360 |
| Q246 | Endwinkel | -360...360 |
| Q247 | Winkelschritt | -360...360 |
| Q241 | Anzahl | 1...99999 |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q301 | Zwischenhöhe | 0...1 – 0: Sicherheitsabstand, 1: 2. Sicherheitsabstand |
| Q365 | Zwischenweg | 0...1 – 0: Auf einer Geraden, 1: Auf dem Teilkreis |

<a id="zyklus-221"></a>

### 221 PUNKTE AUF RASTER

Punktemuster in Linien: Startpunkt Q225/Q226, Abstände Q237/Q238, Anzahl Q242 Spalten und
Q243 Zeilen, Drehlage Q224.

![Zyklus 221](bilder/zyklen/221.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q225 | Start X | -100000...100000 |
| Q226 | Start Y | -100000...100000 |
| Q237 | Abstand X | -100000...100000 |
| Q238 | Abstand Y | -100000...100000 |
| Q242 | Spalten | 0...99999 |
| Q243 | Zeilen | 0...99999 |
| Q224 | Drehung | -360...360 |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q301 | Zwischenhöhe | 0...1 – 0: Sicherheitsabstand, 1: 2. Sicherheitsabstand |

## SL-Konturen

<a id="zyklus-14"></a>

### 14 KONTUR

Konturen festlegen: Liste der Unterprogramme (LBL), die zusammen eine Kontur ergeben. Die
erste Kontur bestimmt bei SL-Zyklen, ob Tasche (Umlauf mit RL/RR) oder Insel gilt; weitere
Konturen werden je nach Umlaufsinn addiert oder abgezogen.

![Zyklus 14](bilder/zyklen/14.svg)

*Umsetzung:* wirkt sofort

Beispiel:

```
CYCL DEF 14.0 KONTUR
CYCL DEF 14.1 KONTURLABEL 1/2/3
```

<a id="zyklus-20"></a>

### 20 KONTURDATEN

Kontur-Daten für die SL-Zyklen 21–24: Frästiefe Q1, Bahnüberlappung Q2, Aufmaß Seite Q3 und
Tiefe Q4, Oberfläche Q5, Sicherheitsabstände Q6/Q7, Innenradius Q8, Drehsinn Q9.

![Zyklus 20](bilder/zyklen/20.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q1 | Frästiefe | -100000...100000 |
| Q2 | Überlappung | 0.0001...1.9999 |
| Q3 | Aufmaß seitlich | -100000...100000 |
| Q4 | Aufmaß Boden | -100000...100000 |
| Q5 | Oberfläche | -100000...100000 |
| Q6 | Sicherheitsabstand | -100000...100000 |
| Q7 | Sichere Höhe | -100000...100000 |
| Q8 | Innenradius | 0...100000 |
| Q9 | Drehsinn | -1...1 – +1: Gegen den Uhrzeigersinn, -1: Im Uhrzeigersinn |

<a id="zyklus-21"></a>

### 21 VORBOHREN

Vorbohren an den Eintauchpunkten, die 22 später verwendet.

![Zyklus 21](bilder/zyklen/21.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q10 | Zustellung | -100000...100000 |
| Q11 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU, FZ |
| Q13 | Räumwerkzeug | 0...1e+06 |

<a id="zyklus-22"></a>

### 22 RAEUMEN

Ausräumen der SL-Kontur (Taschen minus Inseln) in Versatzbahnen; Nachräumen mit kleinerem
Werkzeug über Q18 (Vorräumwerkzeug).

![Zyklus 22](bilder/zyklen/22.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q10 | Zustellung | -100000...100000 |
| Q11 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU, FZ |
| Q12 | Vorschub Räumen | 0...100000 alternativ FAUTO, FU, FZ |
| Q18 | Vorräumwerkzeug | 0...99999.9 |
| Q19 | Vorschub Pendeln | 0...100000 alternativ FAUTO, FU, FZ |
| Q208 | Vorschub Rückzug | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q401 | Vorschubfaktor % | 0.0001...100 |
| Q404 | Nachräumen | 0...1 – 0: Auf Sicherheitsabstand anheben, 1: Auf der Tiefe bleiben |

<a id="zyklus-23"></a>

### 23 BODEN SCHLICHTEN

Schlichten Tiefe: der Boden wird auf Endmaß gefräst (Aufmaß Q4 entfernt).

![Zyklus 23](bilder/zyklen/23.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q11 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU, FZ |
| Q12 | Vorschub Räumen | 0...100000 alternativ FAUTO, FU, FZ |
| Q208 | Vorschub Rückzug | 0...100000 alternativ FMAX, FAUTO, PREDEF |

<a id="zyklus-24"></a>

### 24 SEITE SCHLICHTEN

Schlichten Seite: die Wände werden mit Werkzeugradiuskorrektur auf Endmaß geschlichtet.

![Zyklus 24](bilder/zyklen/24.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q9 | Drehsinn | -1...1 – +1: Gegen den Uhrzeigersinn, -1: Im Uhrzeigersinn |
| Q10 | Zustellung | -100000...100000 |
| Q11 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU, FZ |
| Q12 | Vorschub Räumen | 0...100000 alternativ FAUTO, FU, FZ |
| Q14 | Aufmaß seitlich | -100000...100000 |
| Q438 | Räumwerkzeug | -1...32767.9 |

<a id="zyklus-25"></a>

### 25 KONTURZUG

Kontur-Zug: offene oder geschlossene Kontur abfahren (Tiefe Q1, Zustellung Q10). Die Seite
kommt aus der Kontur (RL/RR) bzw. aus 270; Q15 +1 = Gleichlauf (die Kontur wird bei RR
rückwärts gefahren), −1 = Gegenlauf. Mit 270 An- und Wegfahren auf Bogen, Gerade oder
senkrecht.

![Zyklus 25](bilder/zyklen/25.svg)

*Umsetzung:* berechnet – Radiuskorrektur über LinuxCNC G41.1/G42.1

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q1 | Frästiefe | -100000...100000 |
| Q3 | Aufmaß seitlich | -100000...100000 |
| Q5 | Oberfläche | -100000...100000 |
| Q7 | Sichere Höhe | -100000...100000 |
| Q10 | Zustellung | -100000...100000 |
| Q11 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU, FZ |
| Q12 | Vorschub Räumen | 0...100000 alternativ FAUTO, FU, FZ |
| Q15 | Fräsrichtung | -1...1 – +1: Gleichlauf, -1: Gegenlauf |
| Q18 | Vorräumwerkzeug | 0...99999.9 |
| Q446 | Restmaterial | 0.001...9.999 |
| Q447 | Verbindungsabstand | 0...999.999 |
| Q448 | Bahnverlängerung | 0...99.999 |

<a id="zyklus-270"></a>

### 270 KONTURZUG AN/AB

Konturzug-Daten für 25 und 275: Anfahrart Q390 (1 Kreisbogen, 2 Gerade tangential,
3 senkrecht), Radiuskorrektur Q391 (0 keine, 1 RL, 2 RR), Radius Q392, Winkel Q393 und
Abstand Q394.

![Zyklus 270](bilder/zyklen/270.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q390 | An-/Wegfahren | 1...3 – 1: Tangential auf einem Kreisbogen, 2: Tangential auf einer Geraden, 3: Senkrecht zur Kontur |
| Q391 | Radiuskorrektur | 0...2 – 0: Auf der Kontur (R0), 1: Links (RL), 2: Rechts (RR) |
| Q392 | Anfahrradius | 0...100000 |
| Q393 | Bogenwinkel | 0...100000 |
| Q394 | Hilfspunktabstand | 0...100000 |

<a id="zyklus-275"></a>

### 275 KONTURNUT TROCHOIDAL

Konturnut Wirbelfräsen: eine Nut der Breite Q219 entlang einer Kontur. Ohne Korrektur ist die
Kontur die Nutmitte, mit RL/RR eine Nutwand. Geschruppt wird mit vorrückenden Vollkreisen
(Vorschub je Kreis Q436) – kleine Umschlingung, ruhiger Schnitt; danach werden die Wände mit
Q385 geschlichtet (runde Nutenden).

![Zyklus 275](bilder/zyklen/275.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Tiefe | -100000...100000 |
| Q202 | Zustellung | 0...100000 |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q215 | Umfang | 0...2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q219 | Nutbreite | 0...100000 |
| Q338 | Zustellung Schlichten | 0...100000 |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q366 | Eintauchen | 0...2 alternativ PREDEF – 0: Senkrecht, 1: Auf einer Schraubenlinie, 2: Pendelnd |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q369 | Aufmaß Boden | 0...100000 |
| Q385 | Vorschub Schlichten | 0...100000 alternativ FAUTO, FU, FZ |
| Q436 | Zustellung je Umlauf | 0...100000 |
| Q439 | Vorschubbezug | 0...3 – 0: Werkzeugmitte, 1: Schneide nur beim Schlichten, 2: Schneide beim Schlichten und Eintauchen, 3: Immer Schneide |

## Konturtaschen

<a id="zyklus-271"></a>

### 271 KT DATEN

Konturtaschen-Daten für freie Konturen aus Zyklus 14: Oberfläche Q203, Tiefe Q201, Aufmaße Q368/
Q369, Sicherheitshöhe Q260. Q569 = 1: die erste Kontur ist die Begrenzung (offene Tasche).

![Zyklus 271](bilder/zyklen/271.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q203 | Oberfläche | -100000...100000 |
| Q201 | Tiefe | -100000...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q369 | Aufmaß Boden | 0...100000 |
| Q260 | Sichere Höhe | -100000...100000 alternativ PREDEF |
| Q578 | Faktor Innenecken | 0.05...0.99 |
| Q569 | Erste Figur | 0...2 – 0: Tasche, 1: Begrenzung, 2: Begrenzung mit offener Seite |

<a id="zyklus-272"></a>

### 272 KT RAEUMEN

Konturtasche räumen: Material im Bereich (Figur oder Kontur) wird adaptiv mit gleichbleibender
Eingriffsbreite (höchstens Q370 × Werkzeugradius) ausgeräumt.

- Geschlossene Tasche: Helix im Mittelpunkt des größten freien Kreises (Durchmesser knapp unter
  dem Werkzeugdurchmesser, Steigung = Eintauchwinkel des Werkzeugs), danach eine Spirale nach
  außen, bis sie die Wand berührt.
- Offene Begrenzung: Eintauchen neben dem Rohteil, kein Eintauchen ins Material.
- Restmaterial (Ecken, Engstellen, um Inseln): Fräsbahnen als wachsende Fronten. Jede neue Front
  liegt höchstens Q370 × R vor dem bereits geräumten Bereich, so bleibt der Eingriff auch in
  Ecken und schmalen Bereichen begrenzt – kein Vollnutschnitt.
- Aus- und Einfahren tangential über Bögen (Radius 0,2 × R, mindestens 0,5 mm): beim Ausfahren
  0,2 mm anheben, die Verbindung durch geräumte Fläche aus Bogen–Gerade–Bogen, beim Einfahren
  wieder auf Tiefe absenken. Nur wenn kein Weg durch geräumte Fläche führt, über den
  Sicherheitsabstand – dann schräg oder im Bogen auf Tiefe statt senkrecht.

![Zyklus 272](bilder/zyklen/272.svg)

*Umsetzung:* berechnet – Annäherung: Versatzbahnen statt der echten Trochoidalbahn

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q202 | Zustellung | 0...100000 |
| Q370 | Überlappung | 0.0001...1.999 |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q568 | Faktor Eintauchen | 0.1...1 |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q438 | Räumwerkzeug | -1...32767.9 |
| Q577 | Faktor Anfahrradius | 0.15...0.99 |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q576 | Drehzahl | 0...99999 |
| Q579 | Faktor Eintauchdrehzahl | 0.2...1.5 |
| Q575 | Zustellfolge | 0...2 – 0: Von oben nach unten, 1: Von unten nach oben, 2: Wechselnd |

<a id="zyklus-273"></a>

### 273 KT BODEN SCHLICHTEN

Boden schlichten: Boden auf Endmaß, Seitenaufmaß bleibt stehen.

![Zyklus 273](bilder/zyklen/273.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q370 | Überlappung | 0.0001...1.999 |
| Q385 | Vorschub Schlichten | 0...100000 alternativ FAUTO, FU, FZ |
| Q568 | Faktor Eintauchen | 0.1...1 |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q438 | Räumwerkzeug | -1...32767.9 |
| Q595 | Schlichtart | 0...1 – 0: Gleiche Bahnabstände, 1: Gleicher Eingriff |
| Q577 | Faktor Anfahrradius | 0.15...0.99 |

<a id="zyklus-274"></a>

### 274 KT SEITE SCHLICHTEN

Seite schlichten: Wände auf Endmaß in Zustellungen Q338.

![Zyklus 274](bilder/zyklen/274.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q338 | Zustellung Schlichten | 0...100000 |
| Q385 | Vorschub Schlichten | 0...100000 alternativ FAUTO, FU, FZ |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q14 | Aufmaß seitlich | -100000...100000 |
| Q438 | Räumwerkzeug | -1...32767.9 |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |

<a id="zyklus-277"></a>

### 277 KT FASE

Fase: Kanten des Bereichs mit einem Fas- oder Zentrierwerkzeug (T-ANGLE) brechen;
Q353 Tiefe der Werkzeugspitze, Q359 Fasenbreite.

![Zyklus 277](bilder/zyklen/277.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q353 | Spitzentiefe | -1000...-0.0001 |
| Q359 | Fasenbreite | -1000...1000 |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q253 | Vorschub Positionieren | 0...100000 alternativ FMAX, FAUTO, PREDEF |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q438 | Räumwerkzeug | -1...32767.9 |
| Q351 | Fräsrichtung | -1...1 alternativ PREDEF – +1: Gleichlauf, -1: Gegenlauf |
| Q354 | Fasenwinkel | 0...89 |

<a id="zyklus-1271"></a>

### 1271 KT RECHTECK

Konturtaschen-Figur Rechteck Q218 × Q219, Ecken Q660/Q220, Drehlage Q224. Q650: Tasche, Insel oder
Planfläche. Daten für 272–277.

![Zyklus 1271](bilder/zyklen/1271.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q650 | Figurart | 0...2 – 0: Tasche, 1: Insel, 2: Begrenzung zum Planfräsen |
| Q218 | Länge | -100000...100000 |
| Q219 | Breite | -100000...100000 |
| Q660 | Eckenform | 0...4 – 0: Radius, 1: Fase, 2: Freistich in beide Achsen, 3: Freistich in der 1. Achse, 4: Freistich in der 2. Achse |
| Q220 | Radius/Fase | 0...100000 |
| Q367 | Lage | 0...4 – 0: Werkzeug steht in der Mitte der Figur, 1: Werkzeug steht an der Ecke links unten, 2: Werkzeug steht an der Ecke rechts unten, 3: Werkzeug steht an der Ecke rechts oben, 4: Werkzeug steht an der Ecke links oben |
| Q224 | Drehung | -360...360 |
| Q203 | Oberfläche | -100000...100000 |
| Q201 | Tiefe | -100000...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q369 | Aufmaß Boden | 0...100000 |
| Q260 | Sichere Höhe | -100000...100000 alternativ PREDEF |
| Q578 | Faktor Innenecken | 0.05...0.99 |

<a id="zyklus-1272"></a>

### 1272 KT KREIS

Konturtaschen-Figur Kreis, Durchmesser Q223.

![Zyklus 1272](bilder/zyklen/1272.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q650 | Figurart | 0...2 – 0: Tasche, 1: Insel, 2: Begrenzung zum Planfräsen |
| Q223 | Durchmesser | 0...100000 |
| Q367 | Lage | 0...4 – 0: Werkzeug steht in der Mitte der Figur, 1: Werkzeug steht an der Ecke links unten, 2: Werkzeug steht an der Ecke rechts unten, 3: Werkzeug steht an der Ecke rechts oben, 4: Werkzeug steht an der Ecke links oben |
| Q203 | Oberfläche | -100000...100000 |
| Q201 | Tiefe | -100000...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q369 | Aufmaß Boden | 0...100000 |
| Q260 | Sichere Höhe | -100000...100000 alternativ PREDEF |
| Q578 | Faktor Innenecken | 0.05...0.99 |

<a id="zyklus-1273"></a>

### 1273 KT NUT/STEG

Konturtaschen-Figur Nut bzw. Steg (Breite Q219, Länge Q218).

![Zyklus 1273](bilder/zyklen/1273.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q650 | Figurart | 0...2 – 0: Tasche, 1: Insel, 2: Begrenzung zum Planfräsen |
| Q219 | Breite | -100000...100000 |
| Q218 | Länge | -100000...100000 |
| Q367 | Lage | 0...4 – 0: Werkzeug steht in der Mitte der Figur, 1: Werkzeug steht an der Ecke links unten, 2: Werkzeug steht an der Ecke rechts unten, 3: Werkzeug steht an der Ecke rechts oben, 4: Werkzeug steht an der Ecke links oben |
| Q224 | Drehung | -360...360 |
| Q203 | Oberfläche | -100000...100000 |
| Q201 | Tiefe | -100000...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q369 | Aufmaß Boden | 0...100000 |
| Q260 | Sichere Höhe | -100000...100000 alternativ PREDEF |
| Q578 | Faktor Innenecken | 0.05...0.99 |

<a id="zyklus-1278"></a>

### 1278 KT VIELECK

Konturtaschen-Figur Vieleck mit Q572 Ecken.

![Zyklus 1278](bilder/zyklen/1278.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q650 | Figurart | 0...2 – 0: Tasche, 1: Insel, 2: Begrenzung zum Planfräsen |
| Q573 | Kreisbezug | 0...1 – 0: Inkreis, 1: Umkreis |
| Q571 | Bezugs-Ø | 0...100000 |
| Q572 | Ecken | 3...30 |
| Q660 | Eckenform | 0...4 – 0: Radius, 1: Fase, 2: Freistich in beide Achsen, 3: Freistich in der 1. Achse, 4: Freistich in der 2. Achse |
| Q220 | Radius/Fase | 0...100000 |
| Q224 | Drehung | -360...360 |
| Q203 | Oberfläche | -100000...100000 |
| Q201 | Tiefe | -100000...100000 |
| Q368 | Aufmaß seitlich | 0...100000 |
| Q369 | Aufmaß Boden | 0...100000 |
| Q260 | Sichere Höhe | -100000...100000 alternativ PREDEF |
| Q578 | Faktor Innenecken | 0.05...0.99 |

<a id="zyklus-1281"></a>

### 1281 KT BEGRENZUNG RECHTECK

Begrenzung Rechteck Q651 × Q652 um eine Figur, z. B. für Inseln oder Planflächen. Die
Begrenzung wirkt als Rand des Bearbeitungsbereichs; Lage über Q654–Q656. Wo das Rohteil (`BLK FORM`)
über die Begrenzung hinausgeht, ist sie eine Wand – das Werkzeug bleibt innerhalb. Nur wo die
Begrenzung auf oder außerhalb der Rohteilkante liegt, fährt es zum Planfräsen darüber hinaus.

![Zyklus 1281](bilder/zyklen/1281.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q651 | Länge | 0.001...10000 |
| Q652 | Breite | 0.001...10000 |
| Q654 | Mittenbezug | 0...1 – 0: Auf die Position beim Aufruf, 1: Auf die Mitte der Figur |
| Q655 | Versatz X | -999.999...999.999 |
| Q656 | Versatz Y | -999.999...999.999 |

<a id="zyklus-1282"></a>

### 1282 KT BEGRENZUNG KREIS

Begrenzung Kreis Q653. Wand und Überlauf wie bei 1281.

![Zyklus 1282](bilder/zyklen/1282.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q653 | Durchmesser | 0.001...10000 |
| Q654 | Mittenbezug | 0...1 – 0: Auf die Position beim Aufruf, 1: Auf die Mitte der Figur |
| Q655 | Versatz X | -999.999...999.999 |
| Q656 | Versatz Y | -999.999...999.999 |

## Koordinatenumrechnung

<a id="zyklus-8"></a>

### 8 SPIEGELN

Spiegeln an den angegebenen Achsen (Bezug: aktiver Nullpunkt). Kreise, Radiuskorrektur und
Zyklusbahnen werden mit umgerechnet.

![Zyklus 8](bilder/zyklen/8.svg)

*Umsetzung:* wirkt sofort – im Übersetzer gerechnet, LinuxCNC kann nicht spiegeln

Beispiel:

```
CYCL DEF 8.0 SPIEGELUNG
CYCL DEF 8.1 X Y
```

<a id="zyklus-10"></a>

### 10 DREHUNG

Drehung der Bearbeitungsebene um Z.

![Zyklus 10](bilder/zyklen/10.svg)

*Umsetzung:* wirkt sofort – LinuxCNC `G10 L2 P0 R`

<a id="zyklus-11"></a>

### 11 MASSFAKTOR

Maßfaktor für alle Achsen (um das Zentrum CC).

![Zyklus 11](bilder/zyklen/11.svg)

*Umsetzung:* wirkt sofort – im Übersetzer gerechnet

<a id="zyklus-26"></a>

### 26 MASSFAKTOR ACHSWEISE

Maßfaktor je Achse mit eigenem Zentrum.

![Zyklus 26](bilder/zyklen/26.svg)

*Umsetzung:* wirkt sofort – im Übersetzer gerechnet

<a id="zyklus-247"></a>

### 247 BEZUGSPUNKT

Bezugspunkt aus der Bezugspunkttabelle aktivieren: Q339 = Zeilennummer 0…8 (G54…G59.3).

![Zyklus 247](bilder/zyklen/247.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q339 | Bezugspunkt | 0...8 |

## Sonderzyklen

<a id="zyklus-9"></a>

### 9 VERWEILZEIT

Verweilzeit in Sekunden.

![Zyklus 9](bilder/zyklen/9.svg)

*Umsetzung:* wirkt sofort – G4

<a id="zyklus-12"></a>

### 12 PGM CALL

Programm als Zyklus festlegen, das mit CYCL CALL / M99 aufgerufen wird.

*Umsetzung:* wirkt sofort – o<name> call

<a id="zyklus-13"></a>

### 13 ORIENTIERUNG

Spindel auf einen Winkel orientieren.

![Zyklus 13](bilder/zyklen/13.svg)

*Umsetzung:* wirkt sofort – M19 R

<a id="zyklus-32"></a>

### 32 TOLERANZ

Bahntoleranz für schnelle Konturbearbeitung.

![Zyklus 32](bilder/zyklen/32.svg)

*Umsetzung:* wirkt sofort – G64 P

<a id="zyklus-225"></a>

### 225 GRAVIEREN

Gravieren: Text aus `QS500="…"` mit einer eigenen Einstrich-Schrift (A–Z, 0–9, ÄÖÜß, Ø, °, %
und Satzzeichen; Kleinbuchstaben werden groß graviert). Gerade (Bezugspunkt Q367, Drehlage
Q374) oder auf/innerhalb eines Kreisbogens (Q516, Radius Q517). Q513 Zeichenhöhe, Q514
Zeichenabstand, Q574 maximale Textlänge (die Schrift wird verkleinert), Tiefe Q201 in
Zustellungen Q202.

![Zyklus 225](bilder/zyklen/225.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| QS500 | Text | bis 255 Zeichen |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Tiefe | -100000...100000 |
| Q202 | Max. Zustellung | 0...100000 |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q367 | Textlage | 0...9 – 0: Links unten (wie 1), 1: Links unten, 2: Mitte unten, 3: Rechts unten, 4: Rechts oben, 5: Mitte oben, 6: Links oben, 7: Links Mitte, 8: Textmitte, 9: Rechts Mitte |
| Q374 | Drehung | -360...360 |
| Q513 | Zeichenhöhe | 0...100000 |
| Q514 | Zeichenabstand | 0...10 |
| Q515 | Schrift | 0...0 |
| Q516 | Textanordnung | 0...2 – 0: Auf einer Geraden, 1: Auf einem Kreisbogen (außen), 2: Auf einem Kreisbogen (innen) |
| Q517 | Textradius | 0...100000 |
| Q574 | Max. Textlänge | 0...100000 |

Beispiel:

```
CYCL DEF 225 GRAVIEREN ~
  QS500="TEIL 4711" ;GRAVIER-TEXT ~
  Q513=+8 ;ZEICHENHOEHE ~
  Q516=+0 ;TEXTANORDNUNG ~
  Q201=-0.3 ;TIEFE ~
  ...
L X+50 Y+20 R0 FMAX M99
```

<a id="zyklus-2028"></a>

### 2028 GRUNDSTELLUNG

LCNC-Cyclo-eigener Zyklus (keine Heidenhain-Nummer): fährt wie LinuxCNC `G28`/`G30` die gespeicherte
Position in Maschinenkoordinaten an – **immer zuerst Z**, dann je nach Q597 X/Y und die Drehachsen,
ohne Zwischenpunkt. Q596: 0 = Grundstellung (`G28`, Position #5161…), 1 = 2. Position (`G30`, #5181…,
z. B. Wechsel- oder Parkposition). Gesetzt werden die Positionen in LinuxCNC mit `G28.1`/`G30.1` bzw.
in der Parameterdatei; ohne Eintrag ist es der Maschinennullpunkt (Referenz). Typisch am
Programmanfang und -ende – die Simulation startet dann an der richtigen Stelle statt auf dem
Werkstücknullpunkt.

![Zyklus 2028](bilder/zyklen/2028.svg)

*Umsetzung:* wirkt sofort – `G91 G28 Z0`, `G28 X0 Y0`, `G90`

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q596 | Position | 0...1 – 0: Grundstellung (G28, Referenzpunkt), 1: 2. Position (G30, z. B. Wechselposition) |
| Q597 | Achsen | 0...2 – 0: Nur Z (Werkzeugachse), 1: Erst Z, dann X und Y, 2: Erst Z, dann X, Y und Drehachsen |

Beispiel:

```
CYCL DEF 2028 GRUNDSTELLUNG ~
  Q596=+0 ;Position ~
  Q597=+1 ;Achsen
```

<a id="zyklus-2225"></a>

### 2225 BESCHRIFTEN

LCNC-Cyclo-eigener Zyklus (keine Heidenhain-Nummer, baut auf 225 auf): graviert wie 225 und hilft
beim Beschriften von Teilen. Platzhalter im Text: `{N}` bzw. `{N:4}` (vierstellig mit Nullen) ist ein
Zähler für Seriennummern, `{JJJJ}` `{JJ}` `{MM}` `{TT}` `{KW}` `{hh}` `{mm}` Datum, Kalenderwoche und
Uhrzeit, auch zusammengesetzt wie `{JJMMTT}` oder `{TT.MM.JJ}`. Steht die Woche im selben Feld wie das
Jahr (`{JJJJ-KW}`, `{JJKW}`), ist es das Jahr der Woche nach ISO 8601 (1.1.2027 = `2026-53`). Mit fester
Breite (`{N:4}`) hält der Zyklus bei einer Stelle mehr (10000) mit Fehler an. Der Zähler beginnt bei Q600 und zählt
um Q601 weiter, **erst wenn die Beschriftung auf der Maschine fertig gelaufen ist** – nicht bei
Abbruch, Programmtest oder Simulation. Der Stand gilt je Programm und bleibt über einen Neustart
erhalten; er wird nach jeder fertigen Beschriftung sofort gespeichert. Ein neuer Startwert in Q600 startet
den Zähler neu. Stammt die Zählerdatei von einem anderen Rechner (mitkopiert), sperrt der Zyklus, bis Q600
neu gesetzt ist – lieber eine Lücke als eine doppelte Nummer. Gezählt wird nur, wenn das Programm aus der
LCNC-Cyclo-Oberfläche läuft. Wird der Zyklus mehrmals aufgerufen
(mehrere Teile), bekommt jede Beschriftung die nächste Nummer. Passt der Text nicht in Q574, bricht
der Zyklus mit Fehler ab (Q602 = 0) oder verkleinert die Schrift mit Warnung (Q602 = 1). Q603 = 1
graviert einmal den Probetext „8888“ zum Prüfen von Höhe, Abstand und Lesbarkeit. Das Formular zeigt
den fertigen Text mit Breite und Höhe, bevor der Zyklus läuft.

![Zyklus 2225](bilder/zyklen/2225.svg)

*Umsetzung:* berechnet – Zähler über `(MSG,CYCLO-ZAEHLER …)` nach dem Aufruf

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| QS500 | Text | bis 255 Zeichen |
| Q200 | Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q201 | Tiefe | -100000...100000 |
| Q202 | Max. Zustellung | 0...100000 |
| Q203 | Oberfläche | -100000...100000 |
| Q204 | 2. Sicherheitsabstand | 0...100000 alternativ PREDEF |
| Q206 | Vorschub Tiefe | 0...100000 alternativ FAUTO, FU |
| Q207 | Vorschub Fräsen | 0...100000 alternativ FAUTO, FU, FZ |
| Q367 | Textlage | 0...9 – 0: Links unten (wie 1), 1: Links unten, 2: Mitte unten, 3: Rechts unten, 4: Rechts oben, 5: Mitte oben, 6: Links oben, 7: Links Mitte, 8: Textmitte, 9: Rechts Mitte |
| Q374 | Drehung | -360...360 |
| Q513 | Zeichenhöhe | 0...100000 |
| Q514 | Zeichenabstand | 0...10 |
| Q515 | Schrift | 0...0 |
| Q516 | Textanordnung | 0...2 – 0: Auf einer Geraden, 1: Auf einem Kreisbogen (außen), 2: Auf einem Kreisbogen (innen) |
| Q517 | Textradius | 0...100000 |
| Q574 | Max. Textlänge | 0...100000 |
| Q602 | Zu langer Text | 0...1 – 0: Fehler, nicht gravieren, 1: Schrift verkleinern, Warnung |
| Q600 | Zähler Startwert | 0...999999 |
| Q601 | Zähler Schritt | 1...9999 |
| Q603 | Probetext | 0...1 – 0: Nein, Text gravieren, 1: Ja, Probetext 8888 |

Beispiel:

```
CYCL DEF 2225 BESCHRIFTEN ~
  QS500="SN {N:4} {JJMMTT}" ;Text ~
  Q513=+5 ;Zeichenhöhe ~
  Q574=+60 ;Max. Textlänge ~
  Q602=+0 ;Zu langer Text ~
  Q600=+1 ;Zähler Startwert ~
  Q601=+1 ;Zähler Schritt ~
  Q603=+0 ;Probetext ~
  ...
L X+50 Y+20 R0 FMAX M99
```
