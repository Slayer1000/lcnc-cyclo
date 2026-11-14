0 BEGIN PGM ZYKLEN_GEWINDE MM
1 BLK FORM 0.1 Z X+0 Y+0 Z-30
2 BLK FORM 0.2 X+120 Y+80 Z+0
3 * - Einlippen-Tiefbohren 241
4 TOOL CALL 1 Z S3000 F200
5 L Z+50 R0 FMAX M3
6 CYCL DEF 241 TIEFBOHREN EINSCHNEIDIG ~
  Q200=+2 ;Sicherheitsabstand ~
  Q201=-25 ;Tiefe ~
  Q206=+150 ;Vorschub Tiefe ~
  Q211=+0.5 ;Pause unten ~
  Q203=+0 ;Oberfläche ~
  Q204=+30 ;2. Sicherheitsabstand ~
  Q379=+0 ;Vertiefter Start ~
  Q253=+750 ;Vorschub Positionieren ~
  Q208=+1000 ;Vorschub Rückzug ~
  Q426=+3 ;Drehrichtung An/Ab ~
  Q427=+300 ;Drehzahl An/Ab ~
  Q428=+3000 ;Drehzahl Bohren ~
  Q429=+8 ;Kühlung ein ~
  Q430=+9 ;Kühlung aus ~
  Q435=+20 ;Pausentiefe ~
  Q401=+50 ;Vorschubfaktor % ~
  Q202=+10 ;Zustellung ~
  Q212=+2 ;Abnahme ~
  Q205=+4 ;Kleinste Zustellung
7 L X+15 Y+15 FMAX M99
8 L X+15 Y+65 FMAX M99
9 * - Gewindefraesen mit Gewindefraeser D8
10 TOOL CALL 6 Z S4000 F400
11 L Z+50 R0 FMAX M3
12 CYCL DEF 264 GEWINDE MIT BOHREN ~
  Q335=+12 ;Soll-Ø ~
  Q239=+1.75 ;Steigung ~
  Q201=-15 ;Gewindetiefe ~
  Q356=-18 ;Bohrtiefe ~
  Q253=+750 ;Vorschub Positionieren ~
  Q351=+1 ;Fräsrichtung ~
  Q202=+6 ;Zustellung ~
  Q258=+0.2 ;Vorhalt oben ~
  Q257=+0 ;Tiefe Spanbruch ~
  Q256=+0.2 ;Rückzug Spanbruch ~
  Q358=-1 ;Stirnsenktiefe ~
  Q359=+0.5 ;Stirnversatz ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+0 ;Oberfläche ~
  Q204=+30 ;2. Sicherheitsabstand ~
  Q206=+150 ;Vorschub Tiefe ~
  Q207=+400 ;Vorschub Fräsen ~
  Q512=+0 ;Vorschub Anfahren
13 L X+45 Y+40 FMAX M99
14 CYCL DEF 265 GEWINDE HELIX ~
  Q335=+16 ;Soll-Ø ~
  Q239=+1.5 ;Steigung ~
  Q201=-12 ;Gewindetiefe ~
  Q253=+750 ;Vorschub Positionieren ~
  Q358=+0 ;Stirnsenktiefe ~
  Q359=+0 ;Stirnversatz ~
  Q360=+0 ;Senken wann ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+0 ;Oberfläche ~
  Q204=+30 ;2. Sicherheitsabstand ~
  Q254=+200 ;Vorschub Senken ~
  Q207=+300 ;Vorschub Fräsen
15 L X+75 Y+40 FMAX M99
16 * - Zapfen D20 und Aussengewinde M20x1.5
17 TOOL CALL 2 Z S5000 F800
18 L Z+50 R0 FMAX M3
19 CYCL DEF 257 KREISZAPFEN ~
  Q223=+20 ;Fertig-Ø ~
  Q222=+34 ;Rohteil-Ø ~
  Q368=+0 ;Aufmaß seitlich ~
  Q207=+800 ;Vorschub Fräsen ~
  Q351=+1 ;Fräsrichtung ~
  Q201=-12 ;Tiefe ~
  Q202=+4 ;Zustellung ~
  Q206=+300 ;Vorschub Tiefe ~
  Q200=+2 ;Sicherheitsabstand ~
  Q203=+0 ;Oberfläche ~
  Q204=+30 ;2. Sicherheitsabstand ~
  Q370=+1 ;Überlappung ~
  Q376=-1 ;Startwinkel ~
  Q215=+0 ;Umfang ~
  Q369=+0 ;Aufmaß Boden ~
  Q338=+0 ;Zustellung Schlichten ~
  Q385=+500 ;Vorschub Schlichten
20 L X+100 Y+40 FMAX M99
21 TOOL CALL 6 Z S4000 F400
22 L Z+50 R0 FMAX M3
23 CYCL DEF 267 AUSSENGEWINDE ~
  Q335=+20 ;Soll-Ø ~
  Q239=+1.5 ;Steigung ~
  Q201=-10 ;Gewindetiefe ~
  Q355=+0 ;Gänge je Umlauf ~
  Q253=+750 ;Vorschub Positionieren ~
  Q351=+1 ;Fräsrichtung ~
  Q200=+2 ;Sicherheitsabstand ~
  Q358=+0 ;Stirnsenktiefe ~
  Q359=+0 ;Stirnversatz ~
  Q203=+0 ;Oberfläche ~
  Q204=+30 ;2. Sicherheitsabstand ~
  Q254=+150 ;Vorschub Senken ~
  Q207=+400 ;Vorschub Fräsen ~
  Q512=+0 ;Vorschub Anfahren
24 L X+100 Y+40 FMAX M99
25 L Z+100 FMAX M30
26 END PGM ZYKLEN_GEWINDE MM
