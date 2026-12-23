0 BEGIN PGM BESCHRIFTEN MM
1 BLK FORM 0.1 Z X+0 Y+0 Z-20
2 BLK FORM 0.2 X+160 Y+100 Z+0
3 TOOL CALL 4 Z S12000 F400
4 L Z+50 R0 FMAX M3
5 * - Seriennummer mit Datum auf drei Teilen, jedes bekommt die naechste Nummer
6 CYCL DEF 2225 BESCHRIFTEN ~
  QS500="SN {N:4} {JJMMTT}" ;Text ~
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
  Q574=+70 ;Max. Textlänge ~
  Q602=+0 ;Zu langer Text ~
  Q600=+1 ;Zähler Startwert ~
  Q601=+1 ;Zähler Schritt ~
  Q603=+0 ;Probetext
7 L X+10 Y+15 R0 FMAX M99
8 L X+10 Y+45 R0 FMAX M99
9 L X+10 Y+75 R0 FMAX M99
10 L Z+100 R0 FMAX M30
11 END PGM BESCHRIFTEN MM
