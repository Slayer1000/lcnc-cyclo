0 BEGIN PGM ZYKLEN_SPIEGELN MM
1 BLK FORM 0.1 Z X-100 Y-60 Z-20
2 BLK FORM 0.2 X+100 Y+60 Z+0
3 * - Kontur und Tasche: Original, an Y gespiegelt, an X gespiegelt mit Massfaktor 0.5
4 TOOL CALL 2 Z S4000 F600
5 L Z+50 R0 FMAX M3
6 CALL LBL 1
7 CYCL DEF 8.0 SPIEGELUNG
8 CYCL DEF 8.1 X
9 CALL LBL 1
10 CYCL DEF 8.0 SPIEGELUNG
11 CYCL DEF 8.1
12 CYCL DEF 11.0 MASSFAKTOR
13 CYCL DEF 11.1 SCL 0.5
14 CYCL DEF 8.0 SPIEGELUNG
15 CYCL DEF 8.1 Y
16 CALL LBL 1
17 CYCL DEF 8.0 SPIEGELUNG
18 CYCL DEF 8.1
19 CYCL DEF 11.0 MASSFAKTOR
20 CYCL DEF 11.1 SCL 1
21 L Z+100 FMAX M30
22 LBL 1
23 L X+20 Y+10 R0 FMAX
24 L Z-2 F200
25 L X+60 Y+10 RL F600
26 L Y+40
27 RND R12
28 L X+30
29 CC X+30 Y+25
30 C X+30 Y+10 DR+
31 L X+20 R0
32 L Z+5 FMAX
33 CYCL DEF 251 RECHTECKTASCHE ~
  Q215=+0 ;Umfang ~
  Q218=+40 ;Länge ~
  Q219=+24 ;Breite ~
  Q220=+3 ;Eckenradius ~
  Q368=+0 ;Aufmaß seitlich ~
  Q224=+0 ;Drehung ~
  Q367=+0 ;Lage ~
  Q207=+500 ;Vorschub Fräsen ~
  Q351=+1 ;Fräsrichtung ~
  Q201=-5 ;Tiefe ~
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
34 L X+70 Y+45 FMAX M99
35 L Z+50 FMAX
36 LBL 0
37 END PGM ZYKLEN_SPIEGELN MM
