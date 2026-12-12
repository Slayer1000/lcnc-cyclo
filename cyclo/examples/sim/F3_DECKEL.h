0 BEGIN PGM F3_DECKEL MM
1 * - Beispielteil für die 3-Achs-Simulation F3: Deckel 100 x 80 x 29
2 * - Nullpunkt: Mitte Oberseite Rohteil
3 BLK FORM 0.1 Z X-50 Y-40 Z-30
4 BLK FORM 0.2 X+50 Y+40 Z+0
5 * - Oberseite planen (1 mm), Aufruf an der Ecke links vorn
6 TOOL CALL 3 Z S3000 F1200
7 L Z+100 R0 FMAX M3
8 CYCL DEF 233 PLANEN MIT WAENDEN ~
  Q215=+0 ;Umfang ~
  Q389=+1 ;Strategie ~
  Q350=+1 ;Fräsrichtung ~
  Q218=+100 ;Länge ~
  Q219=+80 ;Breite ~
  Q227=+0 ;Start Z ~
  Q386=-1 ;Ende Z ~
  Q369=+0 ;Aufmaß Boden ~
  Q202=+1 ;Zustellung ~
  Q370=+1.2 ;Max. Überlappung ~
  Q207=+1500 ;Vorschub Fräsen ~
  Q385=+800 ;Vorschub Schlichten ~
  Q253=+750 ;Vorschub Positionieren ~
  Q357=+2 ;Seitenabstand ~
  Q200=+2 ;Sicherheitsabstand ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q347=+0 ;Begrenzung 1 ~
  Q348=+0 ;Begrenzung 2 ~
  Q349=+0 ;Begrenzung 3 ~
  Q220=+0 ;Eckenradius ~
  Q368=+0 ;Aufmaß seitlich ~
  Q338=+0 ;Zustellung Schlichten ~
  Q367=+0 ;Flächenlage
9 L X-50 Y-40 FMAX M99
10 * - Rechtecktasche 60 x 40, 10 tief
11 TOOL CALL 2 Z S4000 F800
12 CYCL DEF 251 RECHTECKTASCHE ~
  Q215=+0 ;Umfang ~
  Q218=+60 ;Länge ~
  Q219=+40 ;Breite ~
  Q220=+8 ;Eckenradius ~
  Q368=+0 ;Aufmaß seitlich ~
  Q224=+0 ;Drehung ~
  Q367=+0 ;Lage ~
  Q207=+800 ;Vorschub Fräsen ~
  Q351=+1 ;Fräsrichtung ~
  Q201=-10 ;Tiefe ~
  Q202=+5 ;Zustellung ~
  Q369=+0 ;Aufmaß Boden ~
  Q206=+150 ;Vorschub Tiefe ~
  Q338=+0 ;Zustellung Schlichten ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=-1 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q370=+1 ;Überlappung ~
  Q366=+1 ;Eintauchen ~
  Q385=+500 ;Vorschub Schlichten ~
  Q439=+0 ;Vorschubbezug
13 L X+0 Y+0 FMAX M3 M99
14 * - Kreistasche Ø 20 im Taschenboden, 8 tief
15 CYCL DEF 252 KREISTASCHE ~
  Q215=+0 ;Umfang ~
  Q223=+20 ;Durchmesser ~
  Q368=+0 ;Aufmaß seitlich ~
  Q207=+800 ;Vorschub Fräsen ~
  Q351=+1 ;Fräsrichtung ~
  Q201=-8 ;Tiefe ~
  Q202=+4 ;Zustellung ~
  Q369=+0 ;Aufmaß Boden ~
  Q206=+150 ;Vorschub Tiefe ~
  Q338=+0 ;Zustellung Schlichten ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=-11 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q370=+1 ;Überlappung ~
  Q366=+1 ;Eintauchen ~
  Q385=+500 ;Vorschub Schlichten ~
  Q439=+0 ;Vorschubbezug
16 L X+0 Y+0 FMAX M99
17 * - 4 Bohrungen Ø 6 in den Ecken
18 TOOL CALL 1 Z S2500 F250
19 CYCL DEF 200 BOHREN ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-20 ;Tiefe ~
  Q206=+250 ;Vorschub Tiefe ~
  Q202=+5 ;Zustelltiefe ~
  Q210=+0 ;Verweilzeit oben ~
  Q203=-1 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q211=+0 ;Verweilzeit unten ~
  Q395=+0 ;Bezug Tiefe
20 L X-40 Y-30 FMAX M3 M99
21 L X+40 Y-30 FMAX M99
22 L X+40 Y+30 FMAX M99
23 L X-40 Y+30 FMAX M99
24 L Z+100 FMAX M30
25 END PGM F3_DECKEL MM
