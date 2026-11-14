0 BEGIN PGM 4ACHS_SCHWENKEN MM
1 BLK FORM 0.1 Z X+0 Y+0 Z-40
2 BLK FORM 0.2 X+120 Y+80 Z+0
3 * - Fase mit geschwenktem Kopf (B-Achse) und TCPM
4 TOOL CALL 2 Z S5000 F800
5 L Z+100 R0 FMAX M3
6 L X-10 Y+20 B+0 FMAX
7 FUNCTION TCPM F TCP AXIS POS PATHCTRL AXIS
8 L B-35 FMAX
9 L Z+2 FMAX
10 L Z-4 F200
11 L X+130 F600
12 L Y+60
13 L X-10
14 L Y+20
15 L Z+50 FMAX
16 L B+0 FMAX
17 FUNCTION RESET TCPM
18 * - Tasche gerade
19 CYCL DEF 252 KREISTASCHE ~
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
  Q203=+0 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q370=+1 ;Überlappung ~
  Q366=+1 ;Eintauchen ~
  Q385=+500 ;Vorschub Schlichten ~
  Q439=+0 ;Vorschubbezug
20 L X+60 Y+40 FMAX M99
21 L Z+100 FMAX M30
22 END PGM 4ACHS_SCHWENKEN MM
