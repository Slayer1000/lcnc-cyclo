0 BEGIN PGM ZYKLEN_BOHREN MM
1 BLK FORM 0.1 Z X+0 Y+0 Z-30
2 BLK FORM 0.2 X+200 Y+150 Z+0
3 * - Zentrieren (240) auf Lochkreis (220)
4 TOOL CALL 4 Z S2500 F200
5 L Z+100 R0 FMAX M3
6 CYCL DEF 240 ZENTRIEREN ~
  Q200=+2 ;Sicherheitsabstand ~
  Q343=+0 ;Durchmesser/Tiefe ~
  Q201=-2 ;Tiefe ~
  Q344=-9 ;Senk-Ø ~
  Q206=+250 ;Vorschub Tiefe ~
  Q211=+0.1 ;Pause unten ~
  Q203=+0 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q342=+0 ;Vorgebohrt-Ø ~
  Q253=+750 ;Vorschub Positionieren
7 CYCL DEF 220 PUNKTE AUF KREIS ~
  Q216=+50 ;Mitte X ~
  Q217=+50 ;Mitte Y ~
  Q244=+60 ;Kreis-Ø ~
  Q245=+0 ;Startwinkel ~
  Q246=+360 ;Endwinkel ~
  Q247=+0 ;Winkelschritt ~
  Q241=+6 ;Anzahl ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+0 ;Oberfläche ~
  Q204=+30 ;2. Sicherheitsabstand ~
  Q301=+1 ;Zwischenhöhe ~
  Q365=+0 ;Zwischenweg
8 * - Tieflochbohren (203 Spanbruch) auf Lochreihe (221)
9 TOOL CALL 1 Z S3000 F200
10 L Z+100 R0 FMAX M3
11 CYCL DEF 203 BOHREN MIT ABNAHME ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-20 ;Tiefe ~
  Q206=+150 ;Vorschub Tiefe ~
  Q202=+5 ;Zustellung ~
  Q210=+0 ;Pause oben ~
  Q203=+0 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q212=+0.5 ;Abnahme ~
  Q213=+2 ;Spanbrüche ~
  Q205=+2 ;Kleinste Zustellung ~
  Q211=+0 ;Pause unten ~
  Q208=+1000 ;Vorschub Rückzug ~
  Q256=+0.2 ;Rückzug Spanbruch ~
  Q395=+0 ;Tiefenbezug
12 CYCL DEF 221 PUNKTE AUF RASTER ~
  Q225=+110 ;Start X ~
  Q226=+20 ;Start Y ~
  Q237=+20 ;Abstand X ~
  Q238=+15 ;Abstand Y ~
  Q242=+4 ;Spalten ~
  Q243=+2 ;Zeilen ~
  Q224=+0 ;Drehung ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+0 ;Oberfläche ~
  Q204=+20 ;2. Sicherheitsabstand ~
  Q301=+1 ;Zwischenhöhe
13 * - Universal-Tiefbohren 205 und Reiben 201 per PATTERN DEF
14 CYCL DEF 205 TIEFBOHREN ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-25 ;Tiefe ~
  Q206=+150 ;Vorschub Tiefe ~
  Q202=+8 ;Zustellung ~
  Q203=+0 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q212=+1 ;Abnahme ~
  Q205=+3 ;Kleinste Zustellung ~
  Q258=+0.5 ;Vorhalt oben ~
  Q259=+1 ;Vorhalt unten ~
  Q257=+4 ;Tiefe Spanbruch ~
  Q256=+0.2 ;Rückzug Spanbruch ~
  Q211=+0.2 ;Pause unten ~
  Q379=+0 ;Vertiefter Start ~
  Q253=+750 ;Vorschub Positionieren ~
  Q208=+3000 ;Vorschub Rückzug ~
  Q395=+0 ;Tiefenbezug
15 PATTERN DEF ~
  POS1 (X+20 Y+120 Z+0) ~
  ROW1 (X+40 Y+120 D+15 NUM3 ROT+0 Z+0)
16 CYCL CALL PAT FMAX M3
17 CYCL DEF 201 REIBEN ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-15 ;Tiefe ~
  Q206=+100 ;Vorschub Tiefe ~
  Q211=+0.5 ;Pause unten ~
  Q208=+250 ;Vorschub Rückzug ~
  Q203=+0 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand
18 L X+180 Y+120 FMAX M99
19 * - Ausdrehen 202, Bohrfräsen 208, Gewinde 206/207/209/262
20 TOOL CALL 2 Z S4000 F600
21 CYCL DEF 202 AUSDREHEN ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-15 ;Tiefe ~
  Q206=+100 ;Vorschub Tiefe ~
  Q211=+0.5 ;Pause unten ~
  Q208=+250 ;Vorschub Rückzug ~
  Q203=+0 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q214=+1 ;Freifahren ~
  Q336=+0 ;Spindelwinkel
22 L X+150 Y+80 FMAX M3 M99
23 CYCL DEF 208 BOHRUNG FRAESEN ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-12 ;Tiefe ~
  Q206=+300 ;Vorschub Tiefe ~
  Q334=+1.5 ;Zustellung je Umlauf ~
  Q203=+0 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q335=+18 ;Soll-Ø ~
  Q342=+0 ;Vorgebohrt-Ø ~
  Q351=+1 ;Fräsrichtung ~
  Q370=+0 ;Überlappung
24 L X+180 Y+80 FMAX M99
25 CYCL DEF 262 GEWINDEFRAESEN ~
  Q335=+16 ;Soll-Ø ~
  Q239=+1.5 ;Steigung ~
  Q201=-10 ;Gewindetiefe ~
  Q355=+0 ;Gänge je Umlauf ~
  Q253=+750 ;Vorschub Positionieren ~
  Q351=+1 ;Fräsrichtung ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+0 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q207=+500 ;Vorschub Fräsen ~
  Q512=+0 ;Vorschub Anfahren
26 L X+180 Y+80 FMAX M99
27 TOOL CALL 5 Z S500
28 CYCL DEF 207 GEWINDEBOHREN STARR ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-12 ;Gewindetiefe ~
  Q239=+1.25 ;Steigung ~
  Q203=+0 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand
29 L X+120 Y+80 FMAX M3 M99
30 L Z+100 FMAX M30
31 END PGM ZYKLEN_BOHREN MM
