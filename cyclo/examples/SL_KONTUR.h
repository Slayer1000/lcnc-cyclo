0 BEGIN PGM SL_KONTUR MM
1 BLK FORM 0.1 Z X+0 Y+0 Z-30
2 BLK FORM 0.2 X+120 Y+100 Z+0
3 * - Konturtasche mit zwei Inseln (Zyklus 14/20)
4 CYCL DEF 14.0 KONTUR
5 CYCL DEF 14.1 KONTURLABEL 1 /2 /3
6 CYCL DEF 20 KONTURDATEN ~
  Q1=-12 ;Frästiefe ~
  Q2=+1 ;Überlappung ~
  Q3=+0.3 ;Aufmaß seitlich ~
  Q4=+0.2 ;Aufmaß Boden ~
  Q5=+0 ;Oberfläche ~
  Q6=+2 ;Sicherheitsabstand ~
  Q7=+50 ;Sichere Höhe ~
  Q8=+0.1 ;Innenradius ~
  Q9=+1 ;Drehsinn
7 * - Vorbohren fuer Ausraeumwerkzeug T2
8 TOOL CALL 1 Z S3000 F200
9 L Z+100 R0 FMAX M3
10 CYCL DEF 21 VORBOHREN ~
  Q10=-4 ;Zustellung ~
  Q11=+150 ;Vorschub Tiefe ~
  Q13=+2 ;Räumwerkzeug
11 CYCL CALL
12 * - Ausraeumen, Schlichten Tiefe, Schlichten Seite
13 TOOL CALL 2 Z S4000 F800
14 L Z+100 R0 FMAX M3
15 CYCL DEF 22 RAEUMEN ~
  Q10=-4 ;Zustellung ~
  Q11=+150 ;Vorschub Tiefe ~
  Q12=+800 ;Vorschub Räumen ~
  Q18=+0 ;Vorräumwerkzeug ~
  Q19=+200 ;Vorschub Pendeln ~
  Q208=+99999 ;Vorschub Rückzug ~
  Q401=+100 ;Vorschubfaktor % ~
  Q404=+0 ;Nachräumen
16 CYCL CALL
17 CYCL DEF 23 BODEN SCHLICHTEN ~
  Q11=+100 ;Vorschub Tiefe ~
  Q12=+400 ;Vorschub Räumen ~
  Q208=+99999 ;Vorschub Rückzug
18 CYCL CALL
19 CYCL DEF 24 SEITE SCHLICHTEN ~
  Q9=+1 ;Drehsinn ~
  Q10=-6 ;Zustellung ~
  Q11=+100 ;Vorschub Tiefe ~
  Q12=+400 ;Vorschub Räumen ~
  Q14=+0 ;Aufmaß seitlich ~
  Q438=+0 ;Räumwerkzeug
20 CYCL CALL
21 * - Aussenkontur mit Kontur-Zug 25
22 CYCL DEF 14.0 KONTUR
23 CYCL DEF 14.1 KONTURLABEL 4
24 CYCL DEF 25 KONTURZUG ~
  Q1=-5 ;Frästiefe ~
  Q3=+0 ;Aufmaß seitlich ~
  Q5=+0 ;Oberfläche ~
  Q7=+50 ;Sichere Höhe ~
  Q10=-5 ;Zustellung ~
  Q11=+150 ;Vorschub Tiefe ~
  Q12=+600 ;Vorschub Räumen ~
  Q15=+0 ;Fräsrichtung ~
  Q18=+0 ;Vorräumwerkzeug ~
  Q446=+0.01 ;Restmaterial ~
  Q447=+10 ;Verbindungsabstand ~
  Q448=+2 ;Bahnverlängerung
25 CYCL CALL
26 L Z+100 R0 FMAX M30
27 * - Tasche: Rechteck mit Rundungen und Fase, im Uhrzeigersinn mit RR
28 LBL 1
29 L X+10 Y+10 RR
30 L Y+90
31 RND R10
32 L X+110
33 CHF 8
34 L Y+10
35 RND R6
36 L X+10
37 LBL 0
38 * - Insel 1: Kreis, im Uhrzeigersinn mit RL
39 LBL 2
40 CC X+40 Y+50
41 L X+55 Y+50 RL
42 C X+55 Y+50 DR-
43 LBL 0
44 * - Insel 2: Rechteck, im Uhrzeigersinn mit RL
45 LBL 3
46 L X+75 Y+35 RL
47 L Y+65
48 L X+90
49 L Y+35
50 L X+75
51 LBL 0
52 * - Aussenkontur fuer Kontur-Zug, gegen den Uhrzeigersinn mit RR (aussen)
53 LBL 4
54 L X+0 Y+0 RR
55 L X+120
56 CR X+120 Y+100 R+70 DR+
57 L X+0
58 L Y+0
59 LBL 0
60 END PGM SL_KONTUR MM
