0 BEGIN PGM F4-T-A_WELLE MM
1 * - Beispielteil für die 4-Achs-Simulation F4-T-A (Teilapparat A): Vierkantwelle
2 * - Nullpunkt: auf der A-Achse an der Futter-Spannfläche, das Teil ragt nach +X
3 BLK FORM 0.1 Z X+0 Y-25 Z-25
4 BLK FORM 0.2 X+120 Y+25 Z+25
5 * - Zapfen 40 x 40 am Ende (ab X+60): vier Seiten planen, Teilapparat dreht je 90°
6 TOOL CALL 3 Z S3000 F1200
7 L Z+100 R0 FMAX M3
8 CYCL DEF 233 PLANEN MIT WAENDEN ~
  Q215=+0 ;Umfang ~
  Q389=+1 ;Strategie ~
  Q350=+1 ;Fräsrichtung ~
  Q218=+50 ;Länge ~
  Q219=+50 ;Breite ~
  Q227=+25 ;Start Z ~
  Q386=+20 ;Ende Z ~
  Q369=+0 ;Aufmaß Boden ~
  Q202=+2.5 ;Zustellung ~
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
9 L A+0 FMAX
10 L X+70 Y-25 FMAX M99
11 L A+90 FMAX
12 L X+70 Y-25 FMAX M99
13 L A+180 FMAX
14 L X+70 Y-25 FMAX M99
15 L A+270 FMAX
16 L X+70 Y-25 FMAX M99
17 * - Passfedernut 30 x 12 auf dem Zapfen (A0)
18 TOOL CALL 2 Z S4000 F800
19 L A+0 FMAX
20 CYCL DEF 253 NUT ~
  Q215=+0 ;Umfang ~
  Q218=+30 ;Nutlänge ~
  Q219=+12 ;Nutbreite ~
  Q368=+0 ;Aufmaß seitlich ~
  Q374=+0 ;Drehung ~
  Q367=+0 ;Nutlage ~
  Q207=+800 ;Vorschub Fräsen ~
  Q351=+1 ;Fräsrichtung ~
  Q201=-4 ;Tiefe ~
  Q202=+4 ;Zustellung ~
  Q369=+0 ;Aufmaß Boden ~
  Q206=+150 ;Vorschub Tiefe ~
  Q338=+0 ;Zustellung Schlichten ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+20 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q366=+0 ;Eintauchen ~
  Q385=+500 ;Vorschub Schlichten ~
  Q439=+0 ;Vorschubbezug
21 L X+92 Y+0 FMAX M3 M99
22 * - Querbohrung Ø 6 im Vierkant, 30 tief
23 TOOL CALL 1 Z S2500 F250
24 CYCL DEF 200 BOHREN ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-30 ;Tiefe ~
  Q206=+250 ;Vorschub Tiefe ~
  Q202=+6 ;Zustelltiefe ~
  Q210=+0 ;Verweilzeit oben ~
  Q203=+25 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q211=+0 ;Verweilzeit unten ~
  Q395=+0 ;Bezug Tiefe
25 L X+40 Y+0 FMAX M3 M99
26 L Z+100 FMAX
27 L A+0 FMAX M30
28 END PGM F4-T-A_WELLE MM
