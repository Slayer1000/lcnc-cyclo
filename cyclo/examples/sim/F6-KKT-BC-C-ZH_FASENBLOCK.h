0 BEGIN PGM F6-KKT-BC-C-ZH_FASENBLOCK MM
1 * - Beispielteil für die 6-Achs-Simulation F6-KKT-BC-C-ZH: Block mit Tasche, 4 Fasen (TCPM) und Schrägbohrung
2 * - Nullpunkt: Mitte der Planscheibe C (Spannfläche), Z zeigt zur Spindel, Y nach oben, Rohteil 60 x 60 x 40
3 * - 6 Achsen für 5 Freiheitsgrade: Kopf B, A stellt das Werkzeug an, Rundtisch C dreht nur, wo es nötig/gewollt ist
4 BLK FORM 0.1 Z X-30 Y-30 Z+0
5 BLK FORM 0.2 X+30 Y+30 Z+40
6 * - Kreistasche Ø 30, 10 tief (Werkzeug senkrecht auf der Oberseite)
7 TOOL CALL 2 Z S4000 F800
8 L Z+150 R0 FMAX M3
9 * - Die Spindel liegt bei A 0° B 0° waagerecht: TCPM ein, dann Kopf senkrecht stellen
10 FUNCTION TCPM F TCP AXIS POS PATHCTRL AXIS
11 L A+0 B+90 C+0 FMAX
12 CYCL DEF 252 KREISTASCHE ~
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
13 L X+0 Y+0 FMAX M99
14 L Z+150 FMAX
15 * - Fase an Kante -X: Rundtisch steht (C 0°), nur der Kopf schwenkt
16 L A+180 B-45 C+0 FMAX
17 L X-48.213 Y-38.000 Z+58.213 FMAX
18 L X-27.000 Y-38.000 Z+37.000 F300
19 L X-27.000 Y+38.000 Z+37.000 F600
20 L X-48.213 Y+38.000 Z+58.213 FMAX
21 * - Fase an Kante +X: Rundtisch steht (C 0°), nur der Kopf schwenkt
22 L A+0 B+45 C+0 FMAX
23 L X+48.213 Y-38.000 Z+58.213 FMAX
24 L X+27.000 Y-38.000 Z+37.000 F300
25 L X+27.000 Y+38.000 Z+37.000 F600
26 L X+48.213 Y+38.000 Z+58.213 FMAX
27 * - Fase an Kante -Y: Rundtisch C+90° dreht die Kante zur Seite, der Kopf stellt den Rest an
28 L A+0 B+45 C+90 FMAX
29 L X-38.000 Y-48.213 Z+58.213 FMAX
30 L X-38.000 Y-27.000 Z+37.000 F300
31 L X+38.000 Y-27.000 Z+37.000 F600
32 L X+38.000 Y-48.213 Z+58.213 FMAX
33 * - Fase an Kante +Y: Rundtisch C-90° dreht die Kante zur Seite, der Kopf stellt den Rest an
34 L A+0 B+45 C-90 FMAX
35 L X-38.000 Y+48.213 Z+58.213 FMAX
36 L X-38.000 Y+27.000 Z+37.000 F300
37 L X+38.000 Y+27.000 Z+37.000 F600
38 L X+38.000 Y+48.213 Z+58.213 FMAX
39 L Z+150 FMAX
40 * - Schrägbohrung Ø 6, 30° geneigt, 14 tief
41 TOOL CALL 1 Z S2500 F250
42 L A-30 B+90 C+0 FMAX M3
43 L X+15.000 Y-37.000 Z+65.981 FMAX
44 L X+15.000 Y-23.000 Z+41.732 FMAX
45 L X+15.000 Y-15.000 Z+27.876 F250
46 L X+15.000 Y-37.000 Z+65.981 FMAX
47 L Z+150 FMAX
48 FUNCTION RESET TCPM
49 L A+0 B+90 C+0 FMAX M30
50 END PGM F6-KKT-BC-C-ZH_FASENBLOCK MM
