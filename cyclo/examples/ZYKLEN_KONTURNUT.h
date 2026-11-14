0 BEGIN PGM ZYKLEN_KONTURNUT MM
1 BLK FORM 0.1 Z X+0 Y+0 Z-20
2 BLK FORM 0.2 X+200 Y+120 Z+0
3 TOOL CALL 2 Z S8000 F1500
4 L Z+50 R0 FMAX M3
5 * - Konturnut (Nutmitte = Kontur LBL 1) wirbelfraesen
6 CYCL DEF 14.0 KONTUR
7 CYCL DEF 14.1 KONTURLABEL 1
8 CYCL DEF 275 KONTURNUT TROCHOIDAL ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-8 ;Tiefe ~
  Q202=+4 ;Zustellung ~
  Q203=+0 ;Oberfläche ~
  Q204=+50 ;2. Sicherheitsabstand ~
  Q206=+300 ;Vorschub Tiefe ~
  Q207=+1500 ;Vorschub Fräsen ~
  Q215=+0 ;Umfang ~
  Q219=+14 ;Nutbreite ~
  Q338=+0 ;Zustellung Schlichten ~
  Q351=+1 ;Fräsrichtung ~
  Q366=+1 ;Eintauchen ~
  Q368=+0.2 ;Aufmaß seitlich ~
  Q369=+0.2 ;Aufmaß Boden ~
  Q385=+800 ;Vorschub Schlichten ~
  Q436=+2 ;Zustellung je Umlauf ~
  Q439=+0 ;Vorschubbezug
9 CYCL CALL
10 * - Kontur-Zug entlang X180 (Werkzeug links), tangential auf Kreisbogen anfahren
11 CYCL DEF 14.0 KONTUR
12 CYCL DEF 14.1 KONTURLABEL 2
13 CYCL DEF 270 KONTURZUG AN/AB ~
  Q390=+1 ;An-/Wegfahren ~
  Q391=+1 ;Radiuskorrektur ~
  Q392=+8 ;Anfahrradius ~
  Q393=+90 ;Bogenwinkel ~
  Q394=+0 ;Hilfspunktabstand
14 CYCL DEF 25 KONTURZUG ~
  Q1=-5 ;Frästiefe ~
  Q3=+0 ;Aufmaß seitlich ~
  Q5=+0 ;Oberfläche ~
  Q7=+50 ;Sichere Höhe ~
  Q10=-5 ;Zustellung ~
  Q11=+300 ;Vorschub Tiefe ~
  Q12=+800 ;Vorschub Räumen ~
  Q15=+1 ;Fräsrichtung ~
  Q18=+0 ;Vorräumwerkzeug ~
  Q446=+0.01 ;Restmaterial ~
  Q447=+10 ;Verbindungsabstand ~
  Q448=+2 ;Bahnverlängerung
15 CYCL CALL
16 L Z+100 R0 FMAX M30
17 LBL 1
18 L X+30 Y+30 R0
19 L X+90
20 CR X+130 Y+70 R+40 DR+
21 L Y+95
22 LBL 0
23 LBL 2
24 L X+180 Y+10 RL
25 L Y+110
26 LBL 0
27 END PGM ZYKLEN_KONTURNUT MM
