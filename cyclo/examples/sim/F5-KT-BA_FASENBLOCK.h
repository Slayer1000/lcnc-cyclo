0 BEGIN PGM F5-KT-BA_FASENBLOCK MM
1 * - Beispielteil für die Simulation F5-KT-BA: Block mit Tasche, Fasen (mit TCPM) und Schrägbohrung
2 * - Nullpunkt: A-Achse an der Spannfläche des Futters, Rohteil 60 x 60 x 40 ab X+10 (Spannzapfen im Futter)
3 BLK FORM 0.1 Z X+10 Y-30 Z-20
4 BLK FORM 0.2 X+70 Y+30 Z+20
5 * - Kreistasche Ø 30, 10 tief (Werkzeug senkrecht)
6 TOOL CALL 2 Z S4000 F800
7 L Z+150 R0 FMAX M3
8 L B+0 A+0 FMAX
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
  Q203=+20 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q370=+1 ;Überlappung ~
  Q366=+1 ;Eintauchen ~
  Q385=+500 ;Vorschub Schlichten ~
  Q439=+0 ;Vorschubbezug
10 L X+40 Y+0 FMAX M99
11 * - 3 Fasen 6 x 45°: TCPM hält die Werkzeugspitze auf dem Werkstück, die Drehachsen stellen das Werkzeug senkrecht zur Fase
12 L Z+150 FMAX
13 FUNCTION TCPM F TCP AXIS POS PATHCTRL AXIS
14 * - Fase an Kante -Y
15 L B+0 A-45 FMAX
16 L X+8.000 Y-48.213 Z+38.213 FMAX
17 L X+8.000 Y-27.000 Z+17.000 F300
18 L X+78.000 Y-27.000 Z+17.000 F600
19 L X+78.000 Y-48.213 Z+38.213 FMAX
20 * - Fase an Kante +Y
21 L B+0 A+45 FMAX
22 L X+8.000 Y+48.213 Z+38.213 FMAX
23 L X+8.000 Y+27.000 Z+17.000 F300
24 L X+78.000 Y+27.000 Z+17.000 F600
25 L X+78.000 Y+48.213 Z+38.213 FMAX
26 * - Fase an Kante +X
27 L B-45 A+0 FMAX
28 L X+88.213 Y-38.000 Z+38.213 FMAX
29 L X+67.000 Y-38.000 Z+17.000 F300
30 L X+67.000 Y+38.000 Z+17.000 F600
31 L X+88.213 Y+38.000 Z+38.213 FMAX
32 L Z+150 FMAX
33 * - Schrägbohrung Ø 6, 30° geneigt, 14 tief
34 TOOL CALL 1 Z S2500 F250
35 L B+0 A-30 FMAX M3
36 L X+55.000 Y-37.000 Z+45.981 FMAX
37 L X+55.000 Y-23.000 Z+21.732 FMAX
38 L X+55.000 Y-15.000 Z+7.876 F250
39 L X+55.000 Y-37.000 Z+45.981 FMAX
40 L Z+150 FMAX
41 FUNCTION RESET TCPM
42 L B+0 A+0 FMAX M30
43 END PGM F5-KT-BA_FASENBLOCK MM
