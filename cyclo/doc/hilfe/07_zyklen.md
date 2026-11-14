# Zyklen

Alle Zyklen, die LCNC-Cyclo in LinuxCNC-G-Code übersetzt. Die Beschreibungen und Bilder sind eigene Texte und Zeichnungen; Parameternamen und Eingabebereiche entsprechen dem Klartext-Dialog. Im Formular (Programmieren) zeigt jedes Feld dasselbe Bild mit dem gerade bearbeiteten Maß orange hervorgehoben.

Umsetzung: **G-Code-Unterprogramm** = LinuxCNC rechnet zur Laufzeit; **berechnet** = Bahn wird beim Übersetzen erzeugt und relativ zur Aufrufposition eingebettet; **wirkt sofort** = Koordinatenumrechnung oder Daten für spätere Zyklen (DEF-aktiv).

## Übersicht

- **Bohren:** [200 BOHREN](#zyklus-200), [201 REIBEN](#zyklus-201), [202 AUSDREHEN](#zyklus-202), [203 UNIVERSAL-BOHREN](#zyklus-203), [204 RUECKWAERTS-SENKEN](#zyklus-204), [205 UNIVERSAL-TIEFBOHREN](#zyklus-205), [208 BOHRFRAESEN](#zyklus-208), [240 ZENTRIEREN](#zyklus-240), [241 EINLIPPEN-TIEFBOHREN](#zyklus-241)
- **Gewinde:** [206 GEWINDEBOHREN](#zyklus-206), [207 GEW.-BOHREN GS](#zyklus-207), [209 GEW.-BOHREN SPANBR.](#zyklus-209), [262 GEWINDEFRAESEN](#zyklus-262), [263 SENKGEWINDEFRAESEN](#zyklus-263), [264 BOHRGEWINDEFRAESEN](#zyklus-264), [265 HELIX-BOHRGEWINDEFR.](#zyklus-265), [267 AUSSENGEWINDE FR.](#zyklus-267)
- **Taschen, Zapfen, Nuten:** [251 RECHTECKTASCHE](#zyklus-251), [252 KREISTASCHE](#zyklus-252), [253 NUTENFRAESEN](#zyklus-253), [254 RUNDE NUT](#zyklus-254), [256 RECHTECKZAPFEN](#zyklus-256), [257 KREISZAPFEN](#zyklus-257), [258 VIELECKZAPFEN](#zyklus-258)
- **Planfräsen:** [232 PLANFRAESEN](#zyklus-232), [233 PLANFRAESEN](#zyklus-233)
- **Muster:** [220 MUSTER KREIS](#zyklus-220), [221 MUSTER LINIEN](#zyklus-221)
- **SL-Konturen:** [14 KONTUR](#zyklus-14), [20 KONTUR-DATEN](#zyklus-20), [21 VORBOHREN](#zyklus-21), [22 AUSRAEUMEN](#zyklus-22), [23 SCHLICHTEN TIEFE](#zyklus-23), [24 SCHLICHTEN SEITE](#zyklus-24), [25 KONTUR-ZUG](#zyklus-25), [270 KONTURZUG-DATEN](#zyklus-270), [275 KONTURNUT WIRBELFR.](#zyklus-275)
- **OCM:** [271 OCM KONTURDATEN](#zyklus-271), [272 OCM SCHRUPPEN](#zyklus-272), [273 OCM SCHLICHTEN TIEFE](#zyklus-273), [274 OCM SCHLICHTEN SEITE](#zyklus-274), [277 OCM ANFASEN](#zyklus-277), [1271 OCM RECHTECK](#zyklus-1271), [1272 OCM KREIS](#zyklus-1272), [1273 OCM NUT / STEG](#zyklus-1273), [1278 OCM VIELECK](#zyklus-1278), [1281 OCM BEGRENZUNG RECHTECK](#zyklus-1281), [1282 OCM BEGRENZUNG KREIS](#zyklus-1282)
- **Koordinatenumrechnung:** [8 SPIEGELUNG](#zyklus-8), [10 DREHUNG](#zyklus-10), [11 MASSFAKTOR](#zyklus-11), [26 MASSFAKTOR ACHSSPEZ.](#zyklus-26), [247 BEZUGSPUNKT SETZEN](#zyklus-247)
- **Sonderzyklen:** [9 VERWEILZEIT](#zyklus-9), [12 PGM CALL](#zyklus-12), [13 ORIENTIERUNG](#zyklus-13), [32 TOLERANZ](#zyklus-32), [225 GRAVIEREN](#zyklus-225)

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
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU |
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q210 | VERWEILZEIT OBEN | 0...3600.0000 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q211 | VERWEILZEIT UNTEN | 0...3600.0000 alternativ PREDEF |
| Q395 | BEZUG TIEFE | 0, 1 – 0: Tiefe bezogen auf die Werkzeugspitze, 1: Tiefe bezogen auf den zylindrischen Teil des … |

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
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU |
| Q211 | VERWEILZEIT UNTEN | 0...3600.0000 alternativ PREDEF |
| Q208 | VORSCHUB RUECKZUG | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |

<a id="zyklus-202"></a>

### 202 AUSDREHEN

Ausdrehen: Bohren auf Tiefe, Verweilzeit, Spindel orientiert anhalten (M19, Winkel Q336),
Schneide um Q214 von der Wand freifahren und erst dann herausziehen – keine Rückzugsriefe.

![Zyklus 202](bilder/zyklen/202.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU |
| Q211 | VERWEILZEIT UNTEN | 0...3600.0000 alternativ PREDEF |
| Q208 | VORSCHUB RUECKZUG | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q214 | FREIFAHR-RICHTUNG | 0, 1, 2, 3, 4 – 0: Werkzeug nicht freifahren, 1: Werkzeug freifahren in Minus-Richtung der …, 2: Werkzeug freifahren in Minus-Richtung der …, 3: Werkzeug freifahren in Plus-Richtung der …, 4: Werkzeug freifahren in Plus-Richtung der … |
| Q336 | WINKEL SPINDEL | 0...360 |

<a id="zyklus-203"></a>

### 203 UNIVERSAL-BOHREN

Universal-Bohren: Zustellung Q202, die nach jedem Schritt um Q212 kleiner wird (nicht unter
Q205). Q213 bestimmt, wie oft nur kurz zum Spanbrechen (Q256) statt ganz zurückgefahren wird.
Verweilzeiten oben und unten, Rückzugsvorschub Q208.

![Zyklus 203](bilder/zyklen/203.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU |
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q210 | VERWEILZEIT OBEN | 0...3600.0000 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q212 | ABNAHMEBETRAG | 0...99999.9999 |
| Q213 | ANZ. SPANBRUECHE | 0...99999 |
| Q205 | MIN. ZUSTELL-TIEFE | 0...99999.9999 |
| Q211 | VERWEILZEIT UNTEN | 0...3600.0000 alternativ PREDEF |
| Q208 | VORSCHUB RUECKZUG | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q256 | RZ BEI SPANBRUCH | 0...99999.999 alternativ PREDEF |
| Q395 | BEZUG TIEFE | 0, 1 – 0: Tiefe bezogen auf die Werkzeugspitze, 1: Tiefe bezogen auf den zylindrischen Teil des … |

<a id="zyklus-204"></a>

### 204 RUECKWAERTS-SENKEN

Rückwärts-Senken mit einem Senkwerkzeug, das durch die Bohrung passt: Spindel orientieren
(Q336), Werkzeug um das Freifahrmaß Q251 in Richtung Q214 versetzen, durch die Bohrung nach
unten fahren, zurück auf Mitte, mit M3 von unten auf die Senktiefe Q249 senken, Verweilzeit
Q255, dann wieder orientiert und versetzt herausfahren. Q250 Materialstärke, Q252
Schneidenhöhe.

![Zyklus 204](bilder/zyklen/204.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q249 | TIEFE SENKUNG | –99999.9999...+99999.9999 |
| Q250 | MATERIALSTAERKE | 0.0001...99999.9999 |
| Q251 | EXZENTERMASS | 0.0001...99999.9999 |
| Q252 | SCHNEIDENHOEHE |  |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q254 | VORSCHUB SENKEN | 0...99999.999 alternativ FAUTO, FU |
| Q255 | VERWEILZEIT | 0...99999 |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q214 | FREIFAHR-RICHTUNG | 1, 2, 3, 4 – 1: Werkzeug freifahren in negative Richtung der …, 2: Werkzeug freifahren in negative Richtung der …, 3: Werkzeug freifahren in positive Richtung der …, 4: Werkzeug freifahren in positive Richtung der … |
| Q336 | WINKEL SPINDEL | 0...360 |

<a id="zyklus-205"></a>

### 205 UNIVERSAL-TIEFBOHREN

Universal-Tiefbohren: wie 203 mit Vorhalteabstand Q258/Q259 (nach dem Entspänen im Eilgang bis
kurz vor den letzten Bohrgrund), Spanbruch alle Q257 und tieferem Startpunkt Q379 für
vorgebohrte Bohrungen.

![Zyklus 205](bilder/zyklen/205.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU |
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q212 | ABNAHMEBETRAG | 0...99999.9999 |
| Q205 | MIN. ZUSTELL-TIEFE | 0...99999.9999 |
| Q258 | VORHALTEABSTAND OBEN | 0...99999.9999 |
| Q259 | VORHALTEABST. UNTEN | 0...99999.9999 |
| Q257 | BOHRTIEFE SPANBRUCH | 0...99999.9999 |
| Q256 | RZ BEI SPANBRUCH | 0...99999.999 alternativ PREDEF |
| Q211 | VERWEILZEIT UNTEN | 0...3600.0000 alternativ PREDEF |
| Q379 | STARTPUNKT | 0...99999.9999 |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q208 | VORSCHUB RUECKZUG | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q395 | BEZUG TIEFE | 0, 1 – 0: Tiefe bezogen auf die Werkzeugspitze, 1: Tiefe bezogen auf den zylindrischen Teil des … |
| Q373 | ANFAHRVORSCHUB ENTSP | 0...99999 alternativ FAUTO, FMAX, FU, FZ – 0: Fahren mit FMAX |

<a id="zyklus-208"></a>

### 208 BOHRFRAESEN

Bohrfräsen: eine Bohrung mit dem Durchmesser Q335 wird schraubenförmig (Helix) gefräst,
Steigung je Umlauf Q334. Bei vorgebohrtem Durchmesser Q342 beginnt die Bahn größer. Q351
wählt Gleich- oder Gegenlauf.

![Zyklus 208](bilder/zyklen/208.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q334 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q335 | SOLL-DURCHMESSER | 0...99999.9999 |
| Q342 | VORGEB. DURCHMESSER | 0...99999.9999 |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q370 | BAHN-UEBERLAPPUNG | 0.1...1.999 alternativ PREDEF – 0: Die Steuerung wählt bei der ersten Helixbahn … |

<a id="zyklus-240"></a>

### 240 ZENTRIEREN

Zentrieren: wahlweise auf Durchmesser Q344 (Q343 = 1, Tiefe aus dem Spitzenwinkel T-ANGLE
des Werkzeugs) oder auf Tiefe Q201 (Q343 = 0). Verweilzeit Q211.

![Zyklus 240](bilder/zyklen/240.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q343 | AUSWAHL DURCHM/TIEFE | 0, 1 – 0: Auf eingegebene Tiefe zentrieren, 1: Auf eingegebenen Durchmesser zentrieren |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q344 | DURCHMESSER | –99999.9999...+99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU |
| Q211 | VERWEILZEIT UNTEN | 0...3600.0000 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q342 | VORGEB. DURCHMESSER | 0...99999.9999 – 0: Keine Bohrung vorhanden |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |

<a id="zyklus-241"></a>

### 241 EINLIPPEN-TIEFBOHREN

Einlippen-Tiefbohren: mit Q253 auf den vertieften Startpunkt Q379 (Pilotbohrung), dort Spindel
in Richtung Q426 mit der Drehzahl Q428 einschalten (Ein-/Ausfahren mit Q427), Kühlung über
die M-Funktionen Q429/Q430, mit Q206 bohren, am Ende Verweilzeit und Rückzug mit Q208.
Optional Zustellung Q202 mit Abnahme Q212 bis Q205.

![Zyklus 241](bilder/zyklen/241.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU |
| Q211 | VERWEILZEIT UNTEN | 0...3600.0000 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q379 | STARTPUNKT | 0...99999.9999 |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q208 | VORSCHUB RUECKZUG | 0...99999.999 alternativ FMAX, FAUTO, PREDEF |
| Q426 | SP.-DREHRICHTUNG | 3, 4, 5 – 3: Spindel mit M3 drehen, 4: Spindel mit M4 drehen, 5: Mit stehender Spindel fahren |
| Q427 | DREHZAHL EIN-/AUSF. | 1...99999 |
| Q428 | DREHZAHL BOHREN | 0...99999 |
| Q429 | KUEHLUNG EIN | 0...999 |
| Q430 | KUEHLUNG AUS | 0...999 |
| Q435 | VERWEILTIEFE | 0...99999.9999 |
| Q401 | VORSCHUBFAKTOR | 0.0001...100 |
| Q202 | MAX. ZUSTELL-TIEFE | 0...99999.9999 |
| Q212 | ABNAHMEBETRAG | 0...99999.9999 |
| Q205 | MIN. ZUSTELL-TIEFE | 0...99999.9999 |

## Gewinde

<a id="zyklus-206"></a>

### 206 GEWINDEBOHREN

Gewindebohren mit Ausgleichsfutter: Vorschub = Drehzahl × Steigung (Q206), am Grund
Verweilzeit Q211, Drehrichtung wird zum Herausfahren umgekehrt.

![Zyklus 206](bilder/zyklen/206.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q201 | GEWINDETIEFE | –99999.9999...+99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO |
| Q211 | VERWEILZEIT UNTEN | 0...3600.0000 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |

<a id="zyklus-207"></a>

### 207 GEW.-BOHREN GS

Gewindebohren ohne Ausgleichsfutter (Spindel synchronisiert): LinuxCNC `G33.1` mit der
Steigung Q239 (Vorzeichen = Rechts-/Linksgewinde). Braucht an der echten Maschine einen
Spindelgeber.

![Zyklus 207](bilder/zyklen/207.svg)

*Umsetzung:* berechnet – G33.1

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q201 | GEWINDETIEFE | –99999.9999...+99999.9999 |
| Q239 | GEWINDESTEIGUNG | –99.9999...+99.9999 |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |

<a id="zyklus-209"></a>

### 209 GEW.-BOHREN SPANBR.

Wie 207 mit Spanbruch: Gewinde in Stufen von Q257, nach jeder Stufe Rückzug um Q256 bzw.
Spindelumkehr. Da `G33.1` immer zum Startpunkt zurückkehrt, beginnt jede Stufe am
Sicherheitsabstand.

![Zyklus 209](bilder/zyklen/209.svg)

*Umsetzung:* berechnet – G33.1, Stufen vom Sicherheitsabstand

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q201 | GEWINDETIEFE | –99999.9999...+99999.9999 |
| Q239 | GEWINDESTEIGUNG | –99.9999...+99.9999 |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q257 | BOHRTIEFE SPANBRUCH | 0...99999.9999 |
| Q256 | RZ BEI SPANBRUCH | 0...99999.9999 |
| Q336 | WINKEL SPINDEL | 0...360 |
| Q403 | FAKTOR DREHZAHL | 0.0001...10 |

<a id="zyklus-262"></a>

### 262 GEWINDEFRAESEN

Gewindefräsen in eine vorgebohrte Bohrung (Nenndurchmesser Q335, Steigung Q239): Tangential
anfahren, Schraubenlinie(n) über die Gewindetiefe Q201, Q355 Gänge je Umlauf versetzt. Q351
Gleich-/Gegenlauf.

![Zyklus 262](bilder/zyklen/262.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q335 | SOLL-DURCHMESSER | 0...99999.9999 |
| Q239 | GEWINDESTEIGUNG | –99.9999...+99.9999 |
| Q201 | GEWINDETIEFE | –99999.9999...+99999.9999 |
| Q355 | NACHSETZEN | 0...99999 – 0: eine Schraubenlinie auf die Gewindetiefe |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO |
| Q512 | VORSCHUB ANFAHREN | 0...99999.999 alternativ FAUTO |

<a id="zyklus-263"></a>

### 263 SENKGEWINDEFRAESEN

Senkgewindefräsen: zuerst die Senkung an der Stirnseite (Q358/Q359), dann das Gewinde wie
262. Der Gewindefräser senkt mit seiner Stirn.

![Zyklus 263](bilder/zyklen/263.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q335 | SOLL-DURCHMESSER | 0...99999.9999 |
| Q239 | GEWINDESTEIGUNG | –99.9999...+99.9999 |
| Q201 | GEWINDETIEFE | –99999.9999...+99999.9999 |
| Q356 | SENKTIEFE | –99999.9999...+99999.9999 |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q357 | SI.-ABSTAND SEITE | 0...99999.9999 |
| Q358 | TIEFE STIRNSEITIG | –99999.9999...+99999.9999 |
| Q359 | VERSATZ STIRNSEITE | 0...99999.9999 |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q254 | VORSCHUB SENKEN | 0...99999.999 alternativ FAUTO, FU |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO |
| Q512 | VORSCHUB ANFAHREN | 0...99999.999 alternativ FAUTO |

<a id="zyklus-264"></a>

### 264 BOHRGEWINDEFRAESEN

Bohrgewindefräsen: bohren (Zustellung Q202, Spanbruch Q257/Q256), stirnseitig senken, dann
Gewinde fräsen – alles mit einem Werkzeug.

![Zyklus 264](bilder/zyklen/264.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q335 | SOLL-DURCHMESSER | 0...99999.9999 |
| Q239 | GEWINDESTEIGUNG | –99.9999...+99.9999 |
| Q201 | GEWINDETIEFE | –99999.9999...+99999.9999 |
| Q356 | BOHRTIEFE | –99999.9999...+99999.9999 |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q258 | VORHALTEABSTAND OBEN | 0...99999.9999 |
| Q257 | BOHRTIEFE SPANBRUCH | 0...99999.9999 |
| Q256 | RZ BEI SPANBRUCH | 0...99999.999 alternativ PREDEF |
| Q358 | TIEFE STIRNSEITIG | –99999.9999...+99999.9999 |
| Q359 | VERSATZ STIRNSEITE | 0...99999.9999 |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO |
| Q512 | VORSCHUB ANFAHREN | 0...99999.999 alternativ FAUTO |

<a id="zyklus-265"></a>

### 265 HELIX-BOHRGEWINDEFR.

Helix-Bohrgewindefräsen: ins volle Material in einer Schraubenbahn mit der Gewindesteigung,
stirnseitige Senkung vor oder nach dem Gewinde (Q360).

![Zyklus 265](bilder/zyklen/265.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q335 | SOLL-DURCHMESSER | 0...99999.9999 |
| Q239 | GEWINDESTEIGUNG | –99.9999...+99.9999 |
| Q201 | GEWINDETIEFE | –99999.9999...+99999.9999 |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q358 | TIEFE STIRNSEITIG | –99999.9999...+99999.9999 |
| Q359 | VERSATZ STIRNSEITE | 0...99999.9999 |
| Q360 | SENKVORGANG | 0, 1 – 0: vor der Gewindebearbeitung, 1: nach der Gewindebearbeitung |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q254 | VORSCHUB SENKEN | 0...99999.999 alternativ FAUTO, FU |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO |

<a id="zyklus-267"></a>

### 267 AUSSENGEWINDE FR.

Außengewinde fräsen an einem Zapfen: Stirnsenken (optional), dann Gewinde von außen um den
Nenndurchmesser Q335.

![Zyklus 267](bilder/zyklen/267.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q335 | SOLL-DURCHMESSER | 0...99999.9999 |
| Q239 | GEWINDESTEIGUNG | –99.9999...+99.9999 |
| Q201 | GEWINDETIEFE | –99999.9999...+99999.9999 |
| Q355 | NACHSETZEN | 0...99999 – 0: eine Schraubenlinie auf die Gewindetiefe |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q358 | TIEFE STIRNSEITIG | –99999.9999...+99999.9999 |
| Q359 | VERSATZ STIRNSEITE | 0...99999.9999 |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q254 | VORSCHUB SENKEN | 0...99999.999 alternativ FAUTO, FU |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO |
| Q512 | VORSCHUB ANFAHREN | 0...99999.999 alternativ FAUTO |

## Taschen, Zapfen, Nuten

<a id="zyklus-251"></a>

### 251 RECHTECKTASCHE

Rechtecktasche Q218 × Q219 mit Eckenradius Q220 und Drehlage Q224. Schruppen spiralförmig
von innen nach außen mit Bahnüberlappung Q370, Eintauchen nach Q366 (senkrecht, helix- oder
pendelnd mit dem Eintauchwinkel des Werkzeugs), Schlichten von Seite (Q368) und Boden (Q369)
mit Q385. Q215 wählt Schruppen/Schlichten/beides. Lage bezogen auf Q367.

![Zyklus 251](bilder/zyklen/251.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q215 | BEARBEITUNGS-UMFANG | 0, 1, 2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q218 | 1. SEITEN-LAENGE | 0...99999.9999 |
| Q219 | 2. SEITEN-LAENGE | 0...99999.9999 |
| Q220 | ECKENRADIUS | 0...99999.9999 |
| Q368 | AUFMASS SEITE | 0...99999.9999 |
| Q224 | DREHLAGE | –360.000...+360.000 |
| Q367 | TASCHENLAGE | 0, 1, 2, 3, 4 – 0: Werkzeugposition = Taschenmitte, 1: Werkzeugposition = Linke untere Ecke, 2: Werkzeugposition = Rechte untere Ecke, 3: Werkzeugposition = Rechte obere Ecke, 4: Werkzeugposition = Linke obere Ecke |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q338 | ZUST. SCHLICHTEN | 0...99999.9999 |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q370 | BAHN-UEBERLAPPUNG | 0.0001...1.41 alternativ PREDEF |
| Q366 | EINTAUCHEN | 0, 1, 2 alternativ PREDEF – 1: Helixförmig eintauchen. In der …, 2: Pendelnd eintauchen. In der Werkzeugtabelle … |
| Q385 | VORSCHUB SCHLICHTEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q439 | BEZUG VORSCHUB | 0, 1, 2, 3 – 0: Vorschub bezieht sich auf die …, 1: Vorschub bezieht sich nur beim Schlichten …, 3: Vorschub bezieht sich immer auf die … |

<a id="zyklus-252"></a>

### 252 KREISTASCHE

Kreistasche Durchmesser Q223, sonst wie 251.

![Zyklus 252](bilder/zyklen/252.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q215 | BEARBEITUNGS-UMFANG | 0, 1, 2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q223 | KREISDURCHMESSER | 0...99999.9999 |
| Q368 | AUFMASS SEITE | 0...99999.9999 |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q338 | ZUST. SCHLICHTEN | 0...99999.9999 |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q370 | BAHN-UEBERLAPPUNG | 0.1...1.999 alternativ PREDEF |
| Q366 | EINTAUCHEN | 0, 1 alternativ PREDEF – 0: Senkrecht eintauchen. In der Werkzeugtabelle …, 1: Helixförmig eintauchen. In der … |
| Q385 | VORSCHUB SCHLICHTEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q439 | BEZUG VORSCHUB | 0, 1, 2, 3 – 0: Vorschub bezieht sich auf die …, 1: Vorschub bezieht sich nur beim Schlichten …, 3: Vorschub bezieht sich immer auf die … |

<a id="zyklus-253"></a>

### 253 NUTENFRAESEN

Gerade Nut Länge Q218, Breite Q219, gedreht um Q374. Pendelndes oder helixförmiges
Eintauchen in der Nut, Schlichten der Wände.

![Zyklus 253](bilder/zyklen/253.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q215 | BEARBEITUNGS-UMFANG | 0, 1, 2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q218 | NUTLAENGE | 0...99999.9999 |
| Q219 | NUTBREITE | 0...99999.9999 |
| Q368 | AUFMASS SEITE | 0...99999.9999 |
| Q374 | DREHLAGE | –360.000...+360.000 |
| Q367 | NUTLAGE | 0, 1, 2, 3, 4 – 0: Werkzeugposition = Figurmitte, 1: Werkzeugposition = Linkes Ende der Figur, 2: Werkzeugposition = Zentrum linker Figurkreis, 3: Werkzeugposition = Zentrum rechter Figurkreis, 4: Werkzeugposition = Rechtes Ende der Figur |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q338 | ZUST. SCHLICHTEN | 0...99999.9999 |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q366 | EINTAUCHEN | 0, 1, 2 – 0: Senkrecht eintauchen. Der Eintauchwinkel … |
| Q385 | VORSCHUB SCHLICHTEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q439 | BEZUG VORSCHUB | 0, 1, 2, 3 – 0: Vorschub bezieht sich auf die …, 1: Vorschub bezieht sich nur beim Schlichten …, 3: Vorschub bezieht sich immer auf die … |

<a id="zyklus-254"></a>

### 254 RUNDE NUT

Runde Nut auf einem Teilkreis (Mitte Q216/Q217, Teilkreisdurchmesser Q375, Startwinkel Q376,
Öffnungswinkel Q248), Breite Q219. Mehrere Nuten mit Winkelschritt Q378 und Anzahl Q377.

![Zyklus 254](bilder/zyklen/254.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q215 | BEARBEITUNGS-UMFANG | 0, 1, 2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q219 | NUTBREITE | 0...99999.9999 |
| Q368 | AUFMASS SEITE | 0...99999.9999 |
| Q375 | TEILKREIS-DURCHM. | 0...99999.9999 |
| Q367 | BEZUG NUTLAGE | 0, 1, 2, 3 – 0: Werkzeugposition wird nicht berücksichtigt. …, 1: Werkzeugposition = Zentrum linker Nutkreis. …, 2: Werkzeugposition = Zentrum Mittelachse. …, 3: Werkzeugposition = Zentrum rechter Nutkreis. … |
| Q216 | MITTE 1. ACHSE | –99999.9999...+99999.9999 |
| Q217 | MITTE 2. ACHSE | –99999.9999...+99999.9999 |
| Q376 | STARTWINKEL | –360.000...+360.000 |
| Q248 | OEFFNUNGSWINKEL | 0...360 |
| Q378 | WINKELSCHRITT | –360.000...+360.000 |
| Q377 | ANZAHL BEARBEITUNGEN | 1...99999 |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q338 | ZUST. SCHLICHTEN | 0...99999.9999 |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q366 | EINTAUCHEN | 0, 1, 2 – 0: Senkrecht eintauchen. Der Eintauchwinkel … |
| Q385 | VORSCHUB SCHLICHTEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q439 | BEZUG VORSCHUB | 0, 1, 2, 3 – 0: Vorschub bezieht sich auf die …, 1: Vorschub bezieht sich nur beim Schlichten …, 3: Vorschub bezieht sich immer auf die … |

<a id="zyklus-256"></a>

### 256 RECHTECKZAPFEN

Rechteckzapfen Q218 × Q219 aus einem Rohmaß Q424 × Q425: das Werkzeug fährt von außen an
(Anfahrposition Q437) und arbeitet in Umläufen nach innen.

![Zyklus 256](bilder/zyklen/256.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q218 | 1. SEITEN-LAENGE | 0...99999.9999 |
| Q424 | ROHTEILMASS 1 | 0...99999.9999 |
| Q219 | 2. SEITEN-LAENGE | 0...99999.9999 |
| Q425 | ROHTEILMASS 2 | 0...99999.9999 |
| Q220 | ECKENRADIUS | –99999.9999...+99999.9999 |
| Q368 | AUFMASS SEITE | –99999.9999...+99999.9999 |
| Q224 | DREHLAGE | –360.000...+360.000 |
| Q367 | ZAPFENLAGE | 0, 1, 2, 3, 4 – 0: Werkzeugposition = Zapfenmitte, 1: Werkzeugposition = Linke untere Ecke, 2: Werkzeugposition = Rechte untere Ecke, 3: Werkzeugposition = Rechte obere Ecke, 4: Werkzeugposition = Linke obere Ecke |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FMAX, FU, FZ |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q370 | BAHN-UEBERLAPPUNG | 0.0001...1.9999 alternativ PREDEF |
| Q437 | ANFAHRPOSITION | 0, 1, 2, 3, 4 – 0: Rechts vom Zapfen (Grundeinstellung), 1: Linke untere Ecke, 2: Rechte untere Ecke, 3: Rechte obere Ecke, 4: Linke obere Ecke |
| Q215 | BEARBEITUNGS-UMFANG | 0, 1, 2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q338 | ZUST. SCHLICHTEN | 0...99999.9999 |
| Q385 | VORSCHUB SCHLICHTEN | 0...99999.999 alternativ FAUTO, FU, FZ |

<a id="zyklus-257"></a>

### 257 KREISZAPFEN

Kreiszapfen Durchmesser Q223 aus Rohteildurchmesser Q222.

![Zyklus 257](bilder/zyklen/257.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q223 | FERTIGTEIL-DURCHM. | 0...99999.9999 |
| Q222 | ROHTEIL-DURCHMESSER | 0...99999.9999 |
| Q368 | AUFMASS SEITE | –99999.9999...+99999.9999 |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FMAX, FU, FZ |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q370 | BAHN-UEBERLAPPUNG | 0.0001...1.9999 alternativ PREDEF |
| Q376 | STARTWINKEL | –1...+359 |
| Q215 | BEARBEITUNGS-UMFANG | 0, 1, 2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q338 | ZUST. SCHLICHTEN |  |
| Q385 | VORSCHUB SCHLICHTEN | 0...99999.999 alternativ FAUTO, FU, FZ |

<a id="zyklus-258"></a>

### 258 VIELECKZAPFEN

Vieleckzapfen: regelmäßiges Vieleck mit Q572 Ecken, Bezug auf Inkreis/Umkreis (Q573/Q571),
Eckenradius oder Fase Q220.

![Zyklus 258](bilder/zyklen/258.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q573 | BEZUGSKREIS | 0, 1 – 0: Bemaßung bezieht sich auf den Innenkreis, 1: Bemaßung bezieht sich auf den Umkreis |
| Q571 | BEZUGSKREIS-DURCHM. | 0...99999.9999 |
| Q222 | ROHTEIL-DURCHMESSER | 0...99999.9999 |
| Q572 | ANZAHL DER ECKEN | 3...30 |
| Q224 | DREHLAGE | –360.000...+360.000 |
| Q220 | RADIUS / FASE | –99999.9999...+99999.9999 |
| Q368 | AUFMASS SEITE | –99999.9999...+99999.9999 |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FMAX, FU, FZ |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q370 | BAHN-UEBERLAPPUNG | 0.0001...1.9999 alternativ PREDEF |
| Q215 | BEARBEITUNGS-UMFANG | 0, 1, 2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q338 | ZUST. SCHLICHTEN | 0...99999.9999 |
| Q385 | VORSCHUB SCHLICHTEN | 0...99999.999 alternativ FAUTO, FU, FZ |

## Planfräsen

<a id="zyklus-232"></a>

### 232 PLANFRAESEN

Planfräsen einer Fläche (Startpunkt Q225/Q226, Größe Q218 × Q219) von Q227 auf Q386 in
Zustellungen Q202, zeilenweise nach Strategie Q389. Bahnüberlappung Q370, Schlichtaufmaß Q369.

![Zyklus 232](bilder/zyklen/232.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q389 | STRATEGIE | 0, 1, 2 – 1: Mäanderförmig bearbeiten, seitliche …, 2: Zeilenweise bearbeiten, Rückzug und … |
| Q225 | STARTPUNKT 1. ACHSE | –99999.9999...+99999.9999 |
| Q226 | STARTPUNKT 2. ACHSE | –99999.9999...+99999.9999 |
| Q227 | STARTPUNKT 3. ACHSE | –99999.9999...+99999.9999 |
| Q386 | ENDPUNKT 3. ACHSE | –99999.9999...+99999.9999 |
| Q218 | 1. SEITEN-LAENGE | –99999.9999...+99999.9999 |
| Q219 | 2. SEITEN-LAENGE | –99999.9999...+99999.9999 |
| Q202 | MAX. ZUSTELL-TIEFE | 0...99999.9999 |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q370 | MAX. UEBERLAPPUNG | 0.001...1.999 |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q385 | VORSCHUB SCHLICHTEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q357 | SI.-ABSTAND SEITE | 0...99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |

<a id="zyklus-233"></a>

### 233 PLANFRAESEN

Planfräsen mit Fräsrichtung Q350 und Begrenzungen Q347–Q349: an einer begrenzten Seite fährt
das Werkzeug nicht über den Rand hinaus (z. B. an einer Wand), sonst um den
Seitensicherheitsabstand Q357 darüber.

![Zyklus 233](bilder/zyklen/233.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q215 | BEARBEITUNGS-UMFANG | 0, 1, 2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q389 | FRAESSTRATEGIE | 0, 1, 2, 3, 4 – 1: Mäanderförmig bearbeiten, seitliche …, 2: Zeilenweise bearbeiten, Rückzug und …, 4: Spiralförmig bearbeiten, gleichmäßige … |
| Q350 | FRAESRICHTUNG | 1, 2 – 1: Hauptachse = Bearbeitungsrichtung, 2: Nebenachse = Bearbeitungsrichtung |
| Q218 | 1. SEITEN-LAENGE | –99999.9999...+99999.9999 |
| Q219 | 2. SEITEN-LAENGE | –99999.9999...+99999.9999 |
| Q227 | STARTPUNKT 3. ACHSE | –99999.9999...+99999.9999 |
| Q386 | ENDPUNKT 3. ACHSE | –99999.9999...+99999.9999 |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q202 | MAX. ZUSTELL-TIEFE | 0...99999.9999 |
| Q370 | BAHN-UEBERLAPPUNG | 0.0001...1.9999 |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q385 | VORSCHUB SCHLICHTEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q357 | SI.-ABSTAND SEITE | 0...99999.9999 |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q347 | 1.BEGRENZUNG | –2, –1, 0, +1, +2 – 0: keine Begrenzung, -1: Begrenzung in negativer Hauptachse, +1: Begrenzung in positiver Hauptachse, -2: Begrenzung in negativer Nebenachse, +2: Begrenzung in positiver Nebenachse |
| Q348 | 2.BEGRENZUNG | –2, –1, 0, +1, +2 |
| Q349 | 3.BEGRENZUNG | –2, –1, 0, +1, +2 |
| Q220 | ECKENRADIUS | 0...99999.9999 |
| Q368 | AUFMASS SEITE | 0...99999.9999 |
| Q338 | ZUST. SCHLICHTEN | 0...99999.9999 |
| Q367 | FLAECHENLAGE | –1, 0, +1, +2, +3, +4 – -1: Werkzeugposition = Aktuelle Position, 0: Werkzeugposition = Zapfenmitte, 1: Werkzeugposition = Linke untere Ecke, 2: Werkzeugposition = Rechte untere Ecke, 3: Werkzeugposition = Rechte obere Ecke, 4: Werkzeugposition = Linke obere Ecke |

## Muster

<a id="zyklus-220"></a>

### 220 MUSTER KREIS

Punktemuster auf einem Kreis/Teilkreis (Mitte Q216/Q217, Durchmesser Q244, Start-/Endwinkel
Q245/Q246, Schritt Q247, Anzahl Q241). An jedem Punkt wird der zuletzt definierte
Bearbeitungszyklus aufgerufen. Q301 = 1: zwischen den Punkten auf den 2. Sicherheitsabstand.

![Zyklus 220](bilder/zyklen/220.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q216 | MITTE 1. ACHSE | –99999.9999...+99999.9999 |
| Q217 | MITTE 2. ACHSE | –99999.9999...+99999.9999 |
| Q244 | TEILKREIS-DURCHM. | 0...99999.9999 |
| Q245 | STARTWINKEL | –360.000...+360.000 |
| Q246 | ENDWINKEL | –360.000...+360.000 |
| Q247 | WINKELSCHRITT | –360.000...+360.000 |
| Q241 | ANZAHL BEARBEITUNGEN | 1...99999 |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q301 | FAHREN AUF S. HOEHE | 0, 1 – 0: Zwischen den Bearbeitungen auf …, 1: Zwischen den Bearbeitungen auf 2. … |
| Q365 | VERFAHRART | 0, 1 – 0: Zwischen den Bearbeitungen auf einer Geraden … |

<a id="zyklus-221"></a>

### 221 MUSTER LINIEN

Punktemuster in Linien: Startpunkt Q225/Q226, Abstände Q237/Q238, Anzahl Q242 Spalten und
Q243 Zeilen, Drehlage Q224.

![Zyklus 221](bilder/zyklen/221.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q225 | STARTPUNKT 1. ACHSE | –99999.9999...+99999.9999 |
| Q226 | STARTPUNKT 2. ACHSE | –99999.9999...+99999.9999 |
| Q237 | ABSTAND 1. ACHSE | –99999.9999...+99999.9999 |
| Q238 | ABSTAND 2. ACHSE | –99999.9999...+99999.9999 |
| Q242 | ANZAHL SPALTEN | 0...99999 |
| Q243 | ANZAHL ZEILEN | 0...99999 |
| Q224 | DREHLAGE | –360.000...+360.000 |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q301 | FAHREN AUF S. HOEHE | 0, 1 – 0: Zwischen den Bearbeitungen auf …, 1: Zwischen den Bearbeitungen auf 2. … |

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

### 20 KONTUR-DATEN

Kontur-Daten für die SL-Zyklen 21–24: Frästiefe Q1, Bahnüberlappung Q2, Aufmaß Seite Q3 und
Tiefe Q4, Oberfläche Q5, Sicherheitsabstände Q6/Q7, Innenradius Q8, Drehsinn Q9.

![Zyklus 20](bilder/zyklen/20.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q1 | FRAESTIEFE | –99999.9999...+99999.9999 |
| Q2 | BAHN-UEBERLAPPUNG | 0.0001...1.9999 |
| Q3 | AUFMASS SEITE | –99999.9999...+99999.9999 |
| Q4 | AUFMASS TIEFE | –99999.9999...+99999.9999 |
| Q5 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q6 | SICHERHEITS-ABST. | –99999.9999...+99999.9999 |
| Q7 | SICHERE HOEHE | –99999.9999...+99999.9999 |
| Q8 | RUNDUNGSRADIUS | 0...99999.9999 |
| Q9 | DREHSINN | –1, 0, +1 |

<a id="zyklus-21"></a>

### 21 VORBOHREN

Vorbohren an den Eintauchpunkten, die 22 später verwendet.

![Zyklus 21](bilder/zyklen/21.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q10 | ZUSTELL-TIEFE | –99999.9999...+99999.9999 |
| Q11 | VORSCHUB TIEFENZ. | 0...99999.9999 alternativ FAUTO, FU, FZ |
| Q13 | AUSRAEUM-WERKZEUG | 0...999999.9 bzw. maximal 255 Zeichen |

<a id="zyklus-22"></a>

### 22 AUSRAEUMEN

Ausräumen der SL-Kontur (Taschen minus Inseln) in Versatzbahnen; Nachräumen mit kleinerem
Werkzeug über Q18 (Vorräumwerkzeug).

![Zyklus 22](bilder/zyklen/22.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q10 | ZUSTELL-TIEFE | –99999.9999...+99999.9999 |
| Q11 | VORSCHUB TIEFENZ. | 0...99999.9999 alternativ FAUTO, FU, FZ |
| Q12 | VORSCHUB RAEUMEN | 0...99999.9999 alternativ FAUTO, FU, FZ |
| Q18 | VORRAEUM-WERKZEUG | 0...99999.9 alternativ maximal 255 Zeichen |
| Q19 | VORSCHUB PENDELN | 0...99999.9999 alternativ FAUTO, FU, FZ |
| Q208 | VORSCHUB RUECKZUG | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q401 | VORSCHUBFAKTOR | 0.0001...100 |
| Q404 | NACHRAEUMSTRATEGIE | 0, 1 – 0: Die Steuerung verfährt das Werkzeug zwischen … |

<a id="zyklus-23"></a>

### 23 SCHLICHTEN TIEFE

Schlichten Tiefe: der Boden wird auf Endmaß gefräst (Aufmaß Q4 entfernt).

![Zyklus 23](bilder/zyklen/23.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q11 | VORSCHUB TIEFENZ. | 0...99999.9999 alternativ FAUTO, FU, FZ |
| Q12 | VORSCHUB RAEUMEN | 0...99999.9999 alternativ FAUTO, FU, FZ |
| Q208 | VORSCHUB RUECKZUG | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |

<a id="zyklus-24"></a>

### 24 SCHLICHTEN SEITE

Schlichten Seite: die Wände werden mit Werkzeugradiuskorrektur auf Endmaß geschlichtet.

![Zyklus 24](bilder/zyklen/24.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q9 | DREHSINN | –1, +1 – +1: Drehung im Gegen-Uhrzeigersinn |
| Q10 | ZUSTELL-TIEFE | –99999.9999...+99999.9999 |
| Q11 | VORSCHUB TIEFENZ. | 0...99999.9999 alternativ FAUTO, FU, FZ |
| Q12 | VORSCHUB RAEUMEN | 0...99999.9999 alternativ FAUTO, FU, FZ |
| Q14 | AUFMASS SEITE | –99999.9999...+99999.9999 |
| Q438 | AUSRAEUM-WERKZEUG | –1...+32767.9 alternativ 255 Zeichen |

<a id="zyklus-25"></a>

### 25 KONTUR-ZUG

Kontur-Zug: offene oder geschlossene Kontur abfahren (Tiefe Q1, Zustellung Q10). Die Seite
kommt aus der Kontur (RL/RR) bzw. aus 270; Q15 +1 = Gleichlauf (die Kontur wird bei RR
rückwärts gefahren), −1 = Gegenlauf. Mit 270 An- und Wegfahren auf Bogen, Gerade oder
senkrecht.

![Zyklus 25](bilder/zyklen/25.svg)

*Umsetzung:* berechnet – Radiuskorrektur über LinuxCNC G41.1/G42.1

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q1 | FRAESTIEFE | –99999.9999...+99999.9999 |
| Q3 | AUFMASS SEITE | –99999.9999...+99999.9999 |
| Q5 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q7 | SICHERE HOEHE | –99999.9999...+99999.9999 |
| Q10 | ZUSTELL-TIEFE | –99999.9999...+99999.9999 |
| Q11 | VORSCHUB TIEFENZ. | 0...99999.9999 alternativ FAUTO, FU, FZ |
| Q12 | VORSCHUB RAEUMEN | 0...99999.9999 alternativ FAUTO, FU, FZ |
| Q15 | FRAESART | –1, 0, +1 – +1: Gleichlauf-Fräsen, -1: Gegenlauf-Fräsen |
| Q18 | VORRAEUM-WERKZEUG | 0...99999.9 alternativ maximal 255 Zeichen |
| Q446 | RESTMATERIAL | 0.001...9.999 |
| Q447 | VERBINDUNGSABSTAND | 0...999.999 |
| Q448 | BAHNVERLAENGERUNG | 0...99.999 |

<a id="zyklus-270"></a>

### 270 KONTURZUG-DATEN

Konturzug-Daten für 25 und 275: Anfahrart Q390 (1 Kreisbogen, 2 Gerade tangential,
3 senkrecht), Radiuskorrektur Q391 (0 keine, 1 RL, 2 RR), Radius Q392, Winkel Q393 und
Abstand Q394.

![Zyklus 270](bilder/zyklen/270.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q390 | ANFAHRART | 1, 2, 3 – 1: Kontur tangential auf einem Kreisbogen …, 2: Kontur tangential auf einer Geraden anfahren, 3: Kontur senkrecht anfahren |
| Q391 | RADIUS-KORREKTUR | 0, 1, 2 – 0: Definierte Kontur ohne Radiuskorrektur …, 1: Definierte Kontur linkskorrigiert bearbeiten, 2: Definierte Kontur rechtskorrigiert bearbeiten |
| Q392 | RADIUS | 0...99999.9999 |
| Q393 | MITTELPUNKTSWINKEL | 0...99999.9999 |
| Q394 | ABSTAND | 0...99999.9999 |

<a id="zyklus-275"></a>

### 275 KONTURNUT WIRBELFR.

Konturnut Wirbelfräsen: eine Nut der Breite Q219 entlang einer Kontur. Ohne Korrektur ist die
Kontur die Nutmitte, mit RL/RR eine Nutwand. Geschruppt wird mit vorrückenden Vollkreisen
(Vorschub je Kreis Q436) – kleine Umschlingung, ruhiger Schnitt; danach werden die Wände mit
Q385 geschlichtet (runde Nutenden).

![Zyklus 275](bilder/zyklen/275.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q215 | BEARBEITUNGS-UMFANG | 0, 1, 2 – 0: Schruppen und Schlichten, 1: Nur Schruppen, 2: Nur Schlichten |
| Q219 | NUTBREITE | 0...99999.9999 |
| Q338 | ZUST. SCHLICHTEN | 0...99999.9999 |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q366 | EINTAUCHEN | 0, 1, 2 alternativ PREDEF – 1: Ohne Funktion, 2: Pendelnd eintauchen. In der Werkzeugtabelle … |
| Q368 | AUFMASS SEITE | 0...99999.9999 |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q385 | VORSCHUB SCHLICHTEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q436 | ZUSTELLUNG PRO UMLAUF | 0...99999.9999 |
| Q439 | BEZUG VORSCHUB | 0, 1, 2, 3 – 0: Vorschub bezieht sich auf die …, 1: Vorschub bezieht sich nur beim Schlichten …, 3: Vorschub bezieht sich immer auf die … |

## OCM

<a id="zyklus-271"></a>

### 271 OCM KONTURDATEN

OCM-Konturdaten für freie Konturen aus Zyklus 14: Oberfläche Q203, Tiefe Q201, Aufmaße Q368/
Q369, Sicherheitshöhe Q260. Q569 = 1: die erste Kontur ist die Begrenzung (offene Tasche).

![Zyklus 271](bilder/zyklen/271.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q201 | TIEFE | –99999.9999...+0 |
| Q368 | AUFMASS SEITE | 0...99999.9999 |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q260 | SICHERE HOEHE | –99999.9999...+99999.9999 alternativ PREDEF |
| Q578 | FAKTOR INNENECKEN | 0.05...0.99 |
| Q569 | OFFENE BEGRENZUNG | 0, 1, 2 |

<a id="zyklus-272"></a>

### 272 OCM SCHRUPPEN

OCM Schruppen: Material im Bereich (Figur oder Kontur) wird mit konstanter Eingriffsbreite
(Q370 × Werkzeugradius) ausgeräumt, Eintauchen helixförmig mit dem Eintauchwinkel des
Werkzeugs, bei offener Begrenzung von außen.

![Zyklus 272](bilder/zyklen/272.svg)

*Umsetzung:* berechnet – Annäherung: Versatzbahnen statt der echten Trochoidalbahn

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q202 | ZUSTELL-TIEFE | 0...99999.9999 |
| Q370 | BAHN-UEBERLAPPUNG | 0.04...1.99 alternativ PREDEF |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q568 | FAKTOR EINTAUCHEN | 0.1...1 |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q200 | SICHERHEITS-ABSTAND | 0...99999.9999 alternativ PREDEF |
| Q438 | AUSRAEUM-WERKZEUG | –1...+32767.9 alternativ maximal 255 Zeichen – -1: Das zuletzt in einem Zyklus 272 verwendete …, 0: Falls nicht vorgeräumt wurde, geben Sie die … |
| Q577 | FAKTOR ANFAHRRADIUS | 0.15...0.99 |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q576 | SPINDELDREHZAHL | 0...99999 – 0: Es wird die Drehzahl aus dem TOOL CALL-Satz … |
| Q579 | FAKTOR S EINTAUCHEN | 0.2...1.5 |
| Q575 | ZUSTELLSTRATEGIE | 0, 1, 2 – 0: Die Steuerung bearbeitet die Kontur von oben …, 1: Die Steuerung bearbeitet die Kontur von …, 2: Die Steuerung bearbeitet die Kontur von … |

<a id="zyklus-273"></a>

### 273 OCM SCHLICHTEN TIEFE

OCM Schlichten Tiefe: Boden auf Endmaß, Seitenaufmaß bleibt stehen.

![Zyklus 273](bilder/zyklen/273.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q370 | BAHN-UEBERLAPPUNG | 0.0001...1.9999 alternativ PREDEF |
| Q385 | VORSCHUB SCHLICHTEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q568 | FAKTOR EINTAUCHEN | 0.1...1 |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q438 | AUSRAEUM-WERKZEUG | –1...+32767.9 alternativ maximal 255 Zeichen |
| Q595 | STRATEGIE | 0, 1 – 0: Äquidistante Strategie = Gleichbleibende …, 1: Strategie mit konstantem Eingriffswinkel |
| Q577 | FAKTOR ANFAHRRADIUS | 0.15...0.99 |

<a id="zyklus-274"></a>

### 274 OCM SCHLICHTEN SEITE

OCM Schlichten Seite: Wände auf Endmaß in Zustellungen Q338.

![Zyklus 274](bilder/zyklen/274.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q338 | ZUST. SCHLICHTEN | 0...99999.9999 |
| Q385 | VORSCHUB SCHLICHTEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q14 | AUFMASS SEITE | –99999.9999...+99999.9999 |
| Q438 | AUSRAEUM-WERKZEUG | –1...+32767.9 alternativ maximal 255 Zeichen |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |

<a id="zyklus-277"></a>

### 277 OCM ANFASEN

OCM Anfasen: Kanten des Bereichs mit einem Fas- oder Zentrierwerkzeug (T-ANGLE) brechen;
Q353 Tiefe der Werkzeugspitze, Q359 Fasenbreite.

![Zyklus 277](bilder/zyklen/277.svg)

*Umsetzung:* berechnet

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q353 | TIEFE WERKZEUGSPITZE | –999.9999...–0.0001 |
| Q359 | FASENBREITE | –999.9999...+999.9999 |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q253 | VORSCHUB VORPOS. | 0...99999.9999 alternativ FMAX, FAUTO, PREDEF |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q438 | AUSRAEUM-WERKZEUG | –1...+32767.9 alternativ maximal 255 Zeichen |
| Q351 | FRAESART | –1, 0, +1 alternativ PREDEF – +1: Gleichlauffräsen |
| Q354 | FASENWINKEL | 0...89 – 0: Fasenwinkel ist die Hälfte des definierten … |

<a id="zyklus-1271"></a>

### 1271 OCM RECHTECK

OCM-Figur Rechteck Q218 × Q219, Ecken Q660/Q220, Drehlage Q224. Q650: Tasche, Insel oder
Planfläche. Daten für 272–277.

![Zyklus 1271](bilder/zyklen/1271.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q650 | FIGURTYP | 0, 1, 2 – 0: Tasche, 1: Insel, 2: Begrenzung zum Planfräsen |
| Q218 | 1. SEITEN-LAENGE | 0...99999.9999 |
| Q219 | 2. SEITEN-LAENGE | 0...99999.9999 |
| Q660 | TYP DER ECKEN | 0, 1, 2, 3, 4 – 0: Radius, 1: Fase, 2: Eckenfreifräsung in Richtung der Haupt- und …, 3: Eckenfreifräsung in Richtung der Hauptachse, 4: Eckenfreifräsung in Richtung der Nebenachse |
| Q220 | ECKENRADIUS | 0...99999.9999 |
| Q367 | TASCHENLAGE | 0, 1, 2, 3, 4 – 0: Werkzeugposition = Figurmitte, 1: Werkzeugposition = Linke untere Ecke, 2: Werkzeugposition = Rechte untere Ecke, 3: Werkzeugposition = Rechte obere Ecke, 4: Werkzeugposition = Linke obere Ecke |
| Q224 | DREHLAGE | –360.000...+360.000 |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q201 | TIEFE | –99999.9999...+0 |
| Q368 | AUFMASS SEITE | 0...99999.9999 |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q260 | SICHERE HOEHE | –99999.9999...+99999.9999 alternativ PREDEF |
| Q578 | FAKTOR INNENECKEN | 0.05...0.99 |

<a id="zyklus-1272"></a>

### 1272 OCM KREIS

OCM-Figur Kreis, Durchmesser Q223.

![Zyklus 1272](bilder/zyklen/1272.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q650 | FIGURTYP | 0, 1, 2 – 0: Tasche, 1: Insel, 2: Begrenzung zum Planfräsen |
| Q223 | KREISDURCHMESSER | 0...99999.9999 |
| Q367 | TASCHENLAGE | 0, 1, 2, 3, 4 – 0: Werkzeugpos. = Figurmitte, 1: Werkzeugpos. = Quadrantenübergang bei 90°, 2: Werkzeugpos. = Quadrantenübergang bei 0°, 3: Werkzeugpos. = Quadrantenübergang bei 270°, 4: Werkzeugpos. = Quadrantenübergang bei 180° |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q201 | TIEFE | –99999.9999...+0 |
| Q368 | AUFMASS SEITE | 0...99999.9999 |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q260 | SICHERE HOEHE | –99999.9999...+99999.9999 alternativ PREDEF |
| Q578 | FAKTOR INNENECKEN | 0.05...0.99 |

<a id="zyklus-1273"></a>

### 1273 OCM NUT / STEG

OCM-Figur Nut bzw. Steg (Breite Q219, Länge Q218).

![Zyklus 1273](bilder/zyklen/1273.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q650 | FIGURTYP | 0, 1, 2 – 0: Tasche, 1: Insel, 2: Begrenzung zum Planfräsen |
| Q219 | NUTBREITE | 0...99999.9999 |
| Q218 | NUTLAENGE | 0...99999.9999 |
| Q367 | NUTLAGE | 0, 1, 2, 3, 4 – 0: Werkzeugposition = Figurmitte, 1: Werkzeugposition = Linkes Ende der Figur, 2: Werkzeugposition = Zentrum linker Figurkreis, 3: Werkzeugposition = Zentrum rechter Figurkreis, 4: Werkzeugposition = Rechtes Ende der Figur |
| Q224 | DREHLAGE | –360.000...+360.000 |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q201 | TIEFE | –99999.9999...+0 |
| Q368 | AUFMASS SEITE | 0...99999.9999 |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q260 | SICHERE HOEHE | –99999.9999...+99999.9999 alternativ PREDEF |
| Q578 | FAKTOR INNENECKEN | 0.05...0.99 |

<a id="zyklus-1278"></a>

### 1278 OCM VIELECK

OCM-Figur Vieleck mit Q572 Ecken.

![Zyklus 1278](bilder/zyklen/1278.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q650 | FIGURTYP | 0, 1, 2 – 0: Tasche, 1: Insel, 2: Begrenzung zum Planfräsen |
| Q573 | BEZUGSKREIS | 0, 1 – 0: Bemaßung bezieht sich auf den Innenkreis, 1: Bemaßung bezieht sich auf den Umkreis |
| Q571 | BEZUGSKREIS-DURCHM. | 0...99999.9999 |
| Q572 | ANZAHL DER ECKEN | 3...30 |
| Q660 | TYP DER ECKEN | 0, 1 – 0: Radius, 1: Fase |
| Q220 | ECKENRADIUS | 0...99999.9999 |
| Q224 | DREHLAGE | –360.000...+360.000 |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q201 | TIEFE | –99999.9999...+0 |
| Q368 | AUFMASS SEITE | 0...99999.9999 |
| Q369 | AUFMASS TIEFE | 0...99999.9999 |
| Q260 | SICHERE HOEHE | –99999.9999...+99999.9999 alternativ PREDEF |
| Q578 | FAKTOR INNENECKEN | 0.05...0.99 |

<a id="zyklus-1281"></a>

### 1281 OCM BEGRENZUNG RECHTECK

Begrenzung Rechteck Q651 × Q652 um eine Figur, z. B. für Inseln oder Planflächen. Die
Begrenzung wirkt als Rand des Bearbeitungsbereichs; Lage über Q654–Q656.

![Zyklus 1281](bilder/zyklen/1281.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q651 | LAENGE 1 | 0.001...9999.999 |
| Q652 | LAENGE 2 | 0.001...9999.999 |
| Q654 | POSITIONSBEZUG | 0, 1 – 0: Die Mitte der Begrenzung bezieht sich auf …, 1: Die Mitte der Begrenzung bezieht sich auf … |
| Q655 | VERSCHIEBUNG 1 | –999.999...+999.999 |
| Q656 | VERSCHIEBUNG 2 | –999.999...+999.999 |

<a id="zyklus-1282"></a>

### 1282 OCM BEGRENZUNG KREIS

Begrenzung Kreis Q653.

![Zyklus 1282](bilder/zyklen/1282.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q653 | DURCHMESSER | 0.001...9999.999 |
| Q654 | POSITIONSBEZUG | 0, 1 – 0: Die Mitte der Begrenzung bezieht sich auf …, 1: Die Mitte der Begrenzung bezieht sich auf … |
| Q655 | VERSCHIEBUNG 1 | –999.999...+999.999 |
| Q656 | VERSCHIEBUNG 2 | –999.999...+999.999 |

## Koordinatenumrechnung

<a id="zyklus-8"></a>

### 8 SPIEGELUNG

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

### 26 MASSFAKTOR ACHSSPEZ.

Maßfaktor je Achse mit eigenem Zentrum.

![Zyklus 26](bilder/zyklen/26.svg)

*Umsetzung:* wirkt sofort – im Übersetzer gerechnet

<a id="zyklus-247"></a>

### 247 BEZUGSPUNKT SETZEN

Bezugspunkt aus der Bezugspunkttabelle aktivieren: Q339 = Zeilennummer 0…8 (G54…G59.3).

![Zyklus 247](bilder/zyklen/247.svg)

*Umsetzung:* wirkt sofort

| Parameter | Bedeutung | Eingabe |
|---|---|---|
| Q339 | BEZUGSPUNKT-NUMMER |  |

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
| QS500 | GRAVIER-TEXT | max. 255 Zeichen |
| Q200 | SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q201 | TIEFE | –99999.9999...+99999.9999 |
| Q202 | MAX. ZUSTELLTIEFE | 0...99999.9999 |
| Q203 | KOOR. OBERFLAECHE | –99999.9999...+99999.9999 |
| Q204 | 2. SICHERHEITS-ABST. | 0...99999.9999 alternativ PREDEF |
| Q206 | VORSCHUB TIEFENZ. | 0...99999.999 alternativ FAUTO, FU |
| Q207 | VORSCHUB FRAESEN | 0...99999.999 alternativ FAUTO, FU, FZ |
| Q367 | TEXTLAGE | 0...9 – 0: Zentrum des Kreises 0 = Links unten, 1: Links unten 1 = Links unten, 2: Mitte unten 2 = Mitte unten, 3: Rechts unten 3 = Rechts unten, 4: Rechts oben 4 = Rechts oben, 5: Mitte oben 5 = Mitte oben, 6: Links oben 6 = Links oben, 7: Links Mitte 7 = Links Mitte, 8: Textmitte 8 = Textmitte, 9: Rechts Mitte 9 = Rechts Mitte |
| Q374 | DREHLAGE | –360.000...+360.000 |
| Q513 | ZEICHENHOEHE | 0...999.999 |
| Q514 | ZEICHENABSTAND | 0...10 |
| Q515 | SCHRIFTART |  |
| Q516 | TEXTANORDNUNG | 0, 1, 2 – 0: Text entlang einer Geraden gravieren, 1: Text auf einem Kreisbogen gravieren, 2: Text innerhalb eines Kreisbogens gravieren, … |
| Q517 | RADIUS | 0...99999.9999 |
| Q574 | MAX. TEXTLAENGE | 0...999.999 |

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
