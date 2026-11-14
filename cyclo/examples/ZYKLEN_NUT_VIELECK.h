0 BEGIN PGM ZYKLEN_NUT_VIELECK MM
1 BLK FORM 0.1 Z X+0 Y+0 Z-30
2 BLK FORM 0.2 X+160 Y+100 Z+0
3 TOOL CALL 2 Z S4000 F800
4 L Z+100 R0 FMAX M3
5 * - Runde Nut 254: drei Nuten auf Teilkreis um X50 Y50
6 CYCL DEF 254 BOGENNUT ~
  Q215=+0 ;Umfang ~
  Q219=+12 ;Nutbreite ~
  Q368=+0 ;Aufmaß seitlich ~
  Q375=+70 ;Kreis-Ø ~
  Q367=+0 ;Nutlage ~
  Q216=+50 ;Mitte X ~
  Q217=+50 ;Mitte Y ~
  Q376=+10 ;Startwinkel ~
  Q248=+70 ;Öffnungswinkel ~
  Q378=+120 ;Winkelschritt ~
  Q377=+3 ;Anzahl ~
  Q207=+700 ;Vorschub Fräsen ~
  Q351=+1 ;Fräsrichtung ~
  Q201=-6 ;Tiefe ~
  Q202=+3 ;Zustellung ~
  Q369=+0 ;Aufmaß Boden ~
  Q206=+150 ;Vorschub Tiefe ~
  Q338=+0 ;Zustellung Schlichten ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+0 ;Oberfläche ~
  Q204=+30 ;2. Sicherheitsabstand ~
  Q366=+0 ;Eintauchen ~
  Q385=+500 ;Vorschub Schlichten ~
  Q439=+0 ;Vorschubbezug
7 CYCL CALL
8 * - Vieleckzapfen 258: Sechskant SW30 bei X120 Y50
9 CYCL DEF 258 VIELECKZAPFEN ~
  Q573=+0 ;Kreisbezug ~
  Q571=+30 ;Bezugs-Ø ~
  Q222=+45 ;Rohteil-Ø ~
  Q572=+6 ;Ecken ~
  Q224=+0 ;Drehung ~
  Q220=+2 ;Radius/Fase ~
  Q368=+0 ;Aufmaß seitlich ~
  Q207=+700 ;Vorschub Fräsen ~
  Q351=+1 ;Fräsrichtung ~
  Q201=-10 ;Tiefe ~
  Q202=+5 ;Zustellung ~
  Q206=+150 ;Vorschub Tiefe ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+0 ;Oberfläche ~
  Q204=+30 ;2. Sicherheitsabstand ~
  Q370=+1 ;Überlappung ~
  Q215=+0 ;Umfang ~
  Q369=+0 ;Aufmaß Boden ~
  Q338=+0 ;Zustellung Schlichten ~
  Q385=+500 ;Vorschub Schlichten
10 L X+120 Y+50 FMAX M99
11 L Z+100 FMAX M30
12 END PGM ZYKLEN_NUT_VIELECK MM