0 BEGIN PGM F4-T-C_FLANSCH MM
1 * - Beispielteil für die 4-Achs-Simulation F4-T-C (Rundtisch C): Flansch
2 * - Nullpunkt: Mitte Rundtisch oben (Drehpunkt C), Rohteil 80 x 80 x 30 liegt auf
3 BLK FORM 0.1 Z X-40 Y-40 Z+0
4 BLK FORM 0.2 X+40 Y+40 Z+30
5 * - Rundzapfen Ø 70, 10 tief
6 TOOL CALL 2 Z S4000 F800
7 L Z+100 R0 FMAX M3
8 L C+0 FMAX
9 CYCL DEF 257 KREISZAPFEN ~
  Q223=+70 ;Fertig-Ø ~
  Q222=+114 ;Rohteil-Ø ~
  Q368=+0 ;Aufmaß seitlich ~
  Q207=+800 ;Vorschub Fräsen ~
  Q351=+1 ;Fräsrichtung ~
  Q201=-10 ;Tiefe ~
  Q202=+5 ;Zustellung ~
  Q206=+150 ;Vorschub Tiefe ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+30 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q370=+1 ;Überlappung ~
  Q376=+0 ;Startwinkel ~
  Q215=+0 ;Umfang ~
  Q369=+0 ;Aufmaß Boden ~
  Q338=+0 ;Zustellung Schlichten ~
  Q385=+500 ;Vorschub Schlichten
10 L X+0 Y+0 FMAX M99
11 * - Mittenbohrung Ø 24 als Kreistasche, 20 tief
12 CYCL DEF 252 KREISTASCHE ~
  Q215=+0 ;Umfang ~
  Q223=+24 ;Durchmesser ~
  Q368=+0 ;Aufmaß seitlich ~
  Q207=+800 ;Vorschub Fräsen ~
  Q351=+1 ;Fräsrichtung ~
  Q201=-20 ;Tiefe ~
  Q202=+5 ;Zustellung ~
  Q369=+0 ;Aufmaß Boden ~
  Q206=+150 ;Vorschub Tiefe ~
  Q338=+0 ;Zustellung Schlichten ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+30 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q370=+1 ;Überlappung ~
  Q366=+1 ;Eintauchen ~
  Q385=+500 ;Vorschub Schlichten ~
  Q439=+0 ;Vorschubbezug
13 L X+0 Y+0 FMAX M99
14 * - 4 radiale Nuten: Nut immer bei X+25, der Rundtisch dreht das Teil weiter
15 CYCL DEF 253 NUT ~
  Q215=+0 ;Umfang ~
  Q218=+18 ;Nutlänge ~
  Q219=+12 ;Nutbreite ~
  Q368=+0 ;Aufmaß seitlich ~
  Q374=+0 ;Drehung ~
  Q367=+0 ;Nutlage ~
  Q207=+800 ;Vorschub Fräsen ~
  Q351=+1 ;Fräsrichtung ~
  Q201=-5 ;Tiefe ~
  Q202=+5 ;Zustellung ~
  Q369=+0 ;Aufmaß Boden ~
  Q206=+150 ;Vorschub Tiefe ~
  Q338=+0 ;Zustellung Schlichten ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+30 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q366=+0 ;Eintauchen ~
  Q385=+500 ;Vorschub Schlichten ~
  Q439=+0 ;Vorschubbezug
16 L C+0 FMAX
17 L X+25 Y+0 FMAX M99
18 L C+90 FMAX
19 L X+25 Y+0 FMAX M99
20 L C+180 FMAX
21 L X+25 Y+0 FMAX M99
22 L C+270 FMAX
23 L X+25 Y+0 FMAX M99
24 * - 4 Bohrungen Ø 6 in den Ecken des Vierkants, Tisch dreht 45° weiter
25 TOOL CALL 1 Z S2500 F250
26 CYCL DEF 200 BOHREN ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-15 ;Tiefe ~
  Q206=+250 ;Vorschub Tiefe ~
  Q202=+5 ;Zustelltiefe ~
  Q210=+0 ;Verweilzeit oben ~
  Q203=+20 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q211=+0 ;Verweilzeit unten ~
  Q395=+0 ;Bezug Tiefe
27 L C+45 FMAX
28 L X+48 Y+0 FMAX M3 M99
29 L C+135 FMAX
30 L X+48 Y+0 FMAX M99
31 L C+225 FMAX
32 L X+48 Y+0 FMAX M99
33 L C+315 FMAX
34 L X+48 Y+0 FMAX M99
35 L Z+100 FMAX
36 L C+0 FMAX M30
37 END PGM F4-T-C_FLANSCH MM
