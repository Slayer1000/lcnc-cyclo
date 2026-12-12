0 BEGIN PGM F5-KT-B45C_FASENBLOCK MM
1 * - Beispielteil für die Simulation F5-KT-B45C: Block mit Tasche, Fasen (mit TCPM) und Schrägbohrung
2 * - Nullpunkt: Mitte Rundtisch oben = Drehpunkt der Kinematik, Rohteil 60 x 60 x 40 liegt auf
3 BLK FORM 0.1 Z X-30 Y-30 Z+0
4 BLK FORM 0.2 X+30 Y+30 Z+40
5 * - Kreistasche Ø 30, 10 tief (Werkzeug senkrecht)
6 TOOL CALL 2 Z S4000 F800
7 L Z+150 R0 FMAX M3
8 L B+0 C+0 FMAX
9 CYCL DEF 252 KREISTASCHE ~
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
  Q203=+40 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q370=+1 ;Überlappung ~
  Q366=+1 ;Eintauchen ~
  Q385=+500 ;Vorschub Schlichten ~
  Q439=+0 ;Vorschubbezug
10 L X+0 Y+0 FMAX M99
11 * - 4 Fasen 6 x 45°: TCPM hält die Werkzeugspitze auf dem Werkstück, die Drehachsen stellen das Werkzeug senkrecht zur Fase
12 L Z+150 FMAX
13 FUNCTION TCPM F TCP AXIS POS PATHCTRL AXIS
14 * - Fase an Kante -Y
15 L B+65.53 C+114.47 FMAX
16 L X-38.000 Y-48.213 Z+58.213 FMAX
17 L X-38.000 Y-27.000 Z+37.000 F300
18 L X+38.000 Y-27.000 Z+37.000 F600
19 L X+38.000 Y-48.213 Z+58.213 FMAX
20 * - Fase an Kante -X
21 L B-65.53 C-24.47 FMAX
22 L X-48.213 Y-38.000 Z+58.213 FMAX
23 L X-27.000 Y-38.000 Z+37.000 F300
24 L X-27.000 Y+38.000 Z+37.000 F600
25 L X-48.213 Y+38.000 Z+58.213 FMAX
26 * - Fase an Kante +Y
27 L B-65.53 C+65.53 FMAX
28 L X-38.000 Y+48.213 Z+58.213 FMAX
29 L X-38.000 Y+27.000 Z+37.000 F300
30 L X+38.000 Y+27.000 Z+37.000 F600
31 L X+38.000 Y+48.213 Z+58.213 FMAX
32 * - Fase an Kante +X
33 L B+65.53 C+24.47 FMAX
34 L X+48.213 Y-38.000 Z+58.213 FMAX
35 L X+27.000 Y-38.000 Z+37.000 F300
36 L X+27.000 Y+38.000 Z+37.000 F600
37 L X+48.213 Y+38.000 Z+58.213 FMAX
38 L Z+150 FMAX
39 * - Schrägbohrung Ø 6, 30° geneigt, 14 tief
40 TOOL CALL 1 Z S2500 F250
41 L B-42.941 C-105.542 FMAX M3
42 L X+15.000 Y-37.000 Z+65.981 FMAX
43 L X+15.000 Y-23.000 Z+41.732 FMAX
44 L X+15.000 Y-15.000 Z+27.876 F250
45 L X+15.000 Y-37.000 Z+65.981 FMAX
46 L Z+150 FMAX
47 FUNCTION RESET TCPM
48 L B+0 C+0 FMAX M30
49 END PGM F5-KT-B45C_FASENBLOCK MM
