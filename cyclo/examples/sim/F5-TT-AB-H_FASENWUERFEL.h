0 BEGIN PGM F5-TT-AB-H_FASENWUERFEL MM
1 * - Beispielteil für die Simulation F5-TT-AB-H (liegende Spindel): Würfel mit Tasche, Fasen und Schrägbohrung
2 * - Nullpunkt: Rundtisch-Mitte oben = Schnittpunkt A/B; Y zeigt nach oben, Z zur Spindel
3 * - Rohteil 60 x 60 x 40 steht auf einem 80 mm hohen Spannturm, bearbeitet wird die Vorderseite (Z+20)
4 BLK FORM 0.1 Z X-30 Y+80 Z-20
5 BLK FORM 0.2 X+30 Y+140 Z+20
6 * - Kreistasche Ø 30, 10 tief
7 TOOL CALL 2 Z S4000 F800
8 L Z+150 R0 FMAX M3
9 L A+0 B+0 FMAX
10 CYCL DEF 252 KREISTASCHE ~
  Q215=+0 ;Umfang ~
  Q223=+30 ;Durchmesser ~
  Q368=+0 ;Aufmaß seitlich ~
  Q207=+800 ;Vorschub Fräsen ~
  Q351=+1 ;Fräsrichtung ~
  Q201=-10 ;Tiefe ~
  Q202=+5 ;Zustellung ~
  Q369=+0 ;Aufmaß Boden ~
  Q206=+150 ;Vorschub Tiefe ~
  Q338=+0 ;Zustellung Schlichten ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+20 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q370=+1 ;Überlappung ~
  Q366=+1 ;Eintauchen ~
  Q385=+500 ;Vorschub Schlichten ~
  Q439=+0 ;Vorschubbezug
11 L X+0 Y+110 FMAX M99
12 * - Drei Fasen 6 x 45° an der Vorderseite (unten steht der Tisch): Tisch schwenkt, TCPM
13 L Z+150 FMAX
14 FUNCTION TCPM F TCP AXIS POS PATHCTRL AXIS
15 * - Fase an Kante +X
16 L A+0 B-45 FMAX
17 L X+48.213 Y+86.000 Z+38.213 FMAX
18 L X+27.000 Y+86.000 Z+17.000 F300
19 L X+27.000 Y+148.000 Z+17.000 F600
20 L X+48.213 Y+148.000 Z+38.213 FMAX
21 * - Fase an Kante -X
22 L A+0 B+45 FMAX
23 L X-48.213 Y+86.000 Z+38.213 FMAX
24 L X-27.000 Y+86.000 Z+17.000 F300
25 L X-27.000 Y+148.000 Z+17.000 F600
26 L X-48.213 Y+148.000 Z+38.213 FMAX
27 * - Fase an Kante +Y
28 L A+45 B+0 FMAX
29 L X-38.000 Y+158.213 Z+38.213 FMAX
30 L X-38.000 Y+137.000 Z+17.000 F300
31 L X+38.000 Y+137.000 Z+17.000 F600
32 L X+38.000 Y+158.213 Z+38.213 FMAX
33 L Z+150 FMAX
34 * - Schrägbohrung Ø 6, 30° geneigt, 14 tief
35 TOOL CALL 1 Z S2500 F250
36 L A+0 B-30 FMAX M3
37 L X+27.000 Y+92.000 Z+45.981 FMAX
38 L X+13.000 Y+92.000 Z+21.732 FMAX
39 L X+5.000 Y+92.000 Z+7.876 F250
40 L X+27.000 Y+92.000 Z+45.981 FMAX
41 L Z+150 FMAX
42 FUNCTION RESET TCPM
43 L A+0 B+0 FMAX M30
44 END PGM F5-TT-AB-H_FASENWUERFEL MM
