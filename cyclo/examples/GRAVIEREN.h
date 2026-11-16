0 BEGIN PGM GRAVIEREN MM
1 BLK FORM 0.1 Z X+0 Y+0 Z-20
2 BLK FORM 0.2 X+160 Y+100 Z+0
3 TOOL CALL 4 Z S12000 F400
4 L Z+50 R0 FMAX M3
5 * - Gerade, Bezug Textmitte, 10 Grad gedreht
6 CYCL DEF 225 GRAVIEREN ~
  QS500="LCNC CYCLO" ;Text ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-0.4 ;Tiefe ~
  Q202=+0.2 ;Max. Zustellung ~
  Q203=+0 ;Oberfläche ~
  Q204=+20 ;2. Sicherheitsabstand ~
  Q206=+100 ;Vorschub Tiefe ~
  Q207=+400 ;Vorschub Fräsen ~
  Q367=+8 ;Textlage ~
  Q374=+10 ;Drehung ~
  Q513=+8 ;Zeichenhöhe ~
  Q514=+0.5 ;Zeichenabstand ~
  Q515=+0 ;Schrift ~
  Q516=+0 ;Textanordnung ~
  Q517=+50 ;Textradius ~
  Q574=+0 ;Max. Textlänge
7 L X+55 Y+75 R0 FMAX M99
8 * - Auf einem Kreisbogen um X120 Y35
9 CYCL DEF 225 GRAVIEREN ~
  QS500="MIKRON VCE 1000" ;Text ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-0.4 ;Tiefe ~
  Q202=+0.4 ;Max. Zustellung ~
  Q203=+0 ;Oberfläche ~
  Q204=+20 ;2. Sicherheitsabstand ~
  Q206=+100 ;Vorschub Tiefe ~
  Q207=+400 ;Vorschub Fräsen ~
  Q367=+0 ;Textlage ~
  Q374=+0 ;Drehung ~
  Q513=+6 ;Zeichenhöhe ~
  Q514=+0.5 ;Zeichenabstand ~
  Q515=+0 ;Schrift ~
  Q516=+1 ;Textanordnung ~
  Q517=+25 ;Textradius ~
  Q574=+0 ;Max. Textlänge
10 L X+120 Y+35 R0 FMAX M99
11 * - Kleine Schrift, Laenge begrenzt
12 CYCL DEF 225 GRAVIEREN ~
  QS500="Ø12 H7 - 0,5x45°" ;Text ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-0.2 ;Tiefe ~
  Q202=+0.2 ;Max. Zustellung ~
  Q203=+0 ;Oberfläche ~
  Q204=+20 ;2. Sicherheitsabstand ~
  Q206=+100 ;Vorschub Tiefe ~
  Q207=+400 ;Vorschub Fräsen ~
  Q367=+1 ;Textlage ~
  Q374=+0 ;Drehung ~
  Q513=+5 ;Zeichenhöhe ~
  Q514=+0.5 ;Zeichenabstand ~
  Q515=+0 ;Schrift ~
  Q516=+0 ;Textanordnung ~
  Q517=+50 ;Textradius ~
  Q574=+60 ;Max. Textlänge
13 L X+10 Y+20 R0 FMAX M99
14 L Z+100 R0 FMAX M30
15 END PGM GRAVIEREN MM
