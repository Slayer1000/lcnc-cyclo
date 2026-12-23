"""Eigene Kurzbeschreibungen der umgesetzten Zyklen für die Hilfe (doc/hilfe/07_zyklen.md).

Bewusst eigene Formulierungen – keine Texte aus Herstellerhandbüchern.
"""

CHAPTER_ORDER = ["Bohren", "Gewinde", "Taschen, Zapfen, Nuten", "Planfräsen", "Muster",
                 "SL-Konturen", "Konturtaschen", "Koordinatenumrechnung", "Sonderzyklen"]

B, G, T, P, M, S, O, K, X = CHAPTER_ORDER

TEXTS = {
    # ---------------------------------------------------------------- Bohren
    200: dict(kapitel=B, text="""
Einfaches Bohren mit Spanbruch über Zustellung: Das Werkzeug fährt im Eilgang auf den
Sicherheitsabstand Q200 über der Oberfläche Q203, bohrt mit Q206 jeweils um Q202 tiefer,
fährt zwischendurch zum Entspänen auf den Sicherheitsabstand zurück und endet auf der
Tiefe Q201. Mit Q395 = 1 bezieht sich die Tiefe auf die volle Werkzeugbreite (Bohrerspitze
wird aus T-ANGLE berücksichtigt). Am Ende Rückzug auf den 2. Sicherheitsabstand Q204.""",
              hinweis="als LinuxCNC-Unterprogramm `cyclo_cycl200.ngc`, Q-Parameter zur Laufzeit",
              beispiel="""CYCL DEF 200 BOHREN ~
  Q200=+2 ;SICHERHEITS-ABST. ~
  Q201=-15 ;TIEFE ~
  Q206=+150 ;VORSCHUB TIEFENZ. ~
  Q202=+5 ;ZUSTELL-TIEFE ~
  Q210=+0 ;VERWEILZEIT OBEN ~
  Q203=+0 ;KOOR. OBERFLAECHE ~
  Q204=+50 ;2. SICHERHEITS-ABST. ~
  Q211=+0 ;VERWEILZEIT UNTEN ~
  Q395=+0 ;BEZUG TIEFE
L X+30 Y+20 R0 FMAX M99"""),
    201: dict(kapitel=B, text="""
Reiben: in einem Zug mit Q206 auf Tiefe Q201, Verweilzeit Q211 am Grund, Rückzug mit dem
Vorschub Q208 (0 = mit Q206)."""),
    202: dict(kapitel=B, text="""
Ausdrehen: Bohren auf Tiefe, Verweilzeit, Spindel orientiert anhalten (M19, Winkel Q336),
Schneide um Q214 von der Wand freifahren und erst dann herausziehen – keine Rückzugsriefe."""),
    203: dict(kapitel=B, text="""
Universal-Bohren: Zustellung Q202, die nach jedem Schritt um Q212 kleiner wird (nicht unter
Q205). Q213 bestimmt, wie oft nur kurz zum Spanbrechen (Q256) statt ganz zurückgefahren wird.
Verweilzeiten oben und unten, Rückzugsvorschub Q208."""),
    204: dict(kapitel=B, text="""
Rückwärts-Senken mit einem Senkwerkzeug, das durch die Bohrung passt: Spindel orientieren
(Q336), Werkzeug um das Freifahrmaß Q251 in Richtung Q214 versetzen, durch die Bohrung nach
unten fahren, zurück auf Mitte, mit M3 von unten auf die Senktiefe Q249 senken, Verweilzeit
Q255, dann wieder orientiert und versetzt herausfahren. Q250 Materialstärke, Q252
Schneidenhöhe."""),
    205: dict(kapitel=B, text="""
Universal-Tiefbohren: wie 203 mit Vorhalteabstand Q258/Q259 (nach dem Entspänen im Eilgang bis
kurz vor den letzten Bohrgrund), Spanbruch alle Q257 und tieferem Startpunkt Q379 für
vorgebohrte Bohrungen."""),
    208: dict(kapitel=B, text="""
Bohrfräsen: eine Bohrung mit dem Durchmesser Q335 wird schraubenförmig (Helix) gefräst,
Steigung je Umlauf Q334. Bei vorgebohrtem Durchmesser Q342 beginnt die Bahn größer. Q351
wählt Gleich- oder Gegenlauf."""),
    240: dict(kapitel=B, text="""
Zentrieren: wahlweise auf Durchmesser Q344 (Q343 = 1, Tiefe aus dem Spitzenwinkel T-ANGLE
des Werkzeugs) oder auf Tiefe Q201 (Q343 = 0). Verweilzeit Q211."""),
    241: dict(kapitel=B, text="""
Einlippen-Tiefbohren: mit Q253 auf den vertieften Startpunkt Q379 (Pilotbohrung), dort Spindel
in Richtung Q426 mit der Drehzahl Q428 einschalten (Ein-/Ausfahren mit Q427), Kühlung über
die M-Funktionen Q429/Q430, mit Q206 bohren, am Ende Verweilzeit und Rückzug mit Q208.
Optional Zustellung Q202 mit Abnahme Q212 bis Q205."""),
    # ---------------------------------------------------------------- Gewinde
    206: dict(kapitel=G, text="""
Gewindebohren mit Ausgleichsfutter: Vorschub = Drehzahl × Steigung (Q206), am Grund
Verweilzeit Q211, Drehrichtung wird zum Herausfahren umgekehrt."""),
    207: dict(kapitel=G, text="""
Gewindebohren ohne Ausgleichsfutter (Spindel synchronisiert): LinuxCNC `G33.1` mit der
Steigung Q239 (Vorzeichen = Rechts-/Linksgewinde). Braucht an der echten Maschine einen
Spindelgeber.""", hinweis="G33.1"),
    209: dict(kapitel=G, text="""
Wie 207 mit Spanbruch: Gewinde in Stufen von Q257, nach jeder Stufe Rückzug um Q256 bzw.
Spindelumkehr. Da `G33.1` immer zum Startpunkt zurückkehrt, beginnt jede Stufe am
Sicherheitsabstand.""", hinweis="G33.1, Stufen vom Sicherheitsabstand"),
    262: dict(kapitel=G, text="""
Gewindefräsen in eine vorgebohrte Bohrung (Nenndurchmesser Q335, Steigung Q239): Tangential
anfahren, Schraubenlinie(n) über die Gewindetiefe Q201, Q355 Gänge je Umlauf versetzt. Q351
Gleich-/Gegenlauf."""),
    263: dict(kapitel=G, text="""
Senkgewindefräsen: zuerst die Senkung an der Stirnseite (Q358/Q359), dann das Gewinde wie
262. Der Gewindefräser senkt mit seiner Stirn."""),
    264: dict(kapitel=G, text="""
Bohrgewindefräsen: bohren (Zustellung Q202, Spanbruch Q257/Q256), stirnseitig senken, dann
Gewinde fräsen – alles mit einem Werkzeug."""),
    265: dict(kapitel=G, text="""
Helix-Bohrgewindefräsen: ins volle Material in einer Schraubenbahn mit der Gewindesteigung,
stirnseitige Senkung vor oder nach dem Gewinde (Q360)."""),
    267: dict(kapitel=G, text="""
Außengewinde fräsen an einem Zapfen: Stirnsenken (optional), dann Gewinde von außen um den
Nenndurchmesser Q335."""),
    # ---------------------------------------------------------------- Taschen
    251: dict(kapitel=T, text="""
Rechtecktasche Q218 × Q219 mit Eckenradius Q220 und Drehlage Q224. Schruppen spiralförmig
von innen nach außen mit Bahnüberlappung Q370, Eintauchen nach Q366 (senkrecht, helix- oder
pendelnd mit dem Eintauchwinkel des Werkzeugs), Schlichten von Seite (Q368) und Boden (Q369)
mit Q385. Q215 wählt Schruppen/Schlichten/beides. Lage bezogen auf Q367.

Bahnführung beim Schruppen: Die Helix (Durchmesser knapp unter dem Werkzeugdurchmesser,
Steigung = Eintauchwinkel des Werkzeugs) beginnt 1 mm über der Oberfläche bzw. über der
vorigen Ebene. Die Ringe sind über tangentiale S-Bögen verbunden; der Startpunkt jedes Rings
wandert dabei in Fahrtrichtung weiter, damit keine Marke an einer Stelle entsteht. Innenringe
haben an den Ecken einen kleinen Mindestradius (6,4 % des Werkzeugradius), weiter außen den
Eckenradius Q220 minus Abstand zur Wand. Nach jeder Ebene fährt das Werkzeug mit einem Bogen
tangential nach innen weg und hebt dabei ab. Die Wand wird mit tangentialem An- und
Abfahrbogen geschlichtet. 253 nutzt dieselbe Bahnführung (Helix am Nutende), 252 eine eigene (siehe dort)."""),
    252: dict(kapitel=T, text="""
Kreistasche Durchmesser Q223, sonst wie 251.

Bahnführung beim Schruppen: Die Helix liegt neben der Mitte und endet tangential in der
Taschenmitte. Von dort läuft eine Spirale aus Halbkreisen nach außen, deren Mittelpunkte
abwechselnd in der Taschenmitte und um den halben Bahnabstand versetzt liegen. So gibt es
keine Übergänge zwischen den Bahnen. Außen schließt ein Vollkreis auf der Wandbahn ab, danach
fährt das Werkzeug mit einem Bogen nach innen weg und hebt dabei ab."""),
    253: dict(kapitel=T, text="""
Gerade Nut Länge Q218, Breite Q219, gedreht um Q374. Pendelndes oder helixförmiges
Eintauchen in der Nut, Schlichten der Wände.

Bahnführung beim Schruppen: Die Helix sitzt am Ende der Nut-Mittellinie und endet tangential in
einer dünnen Schleife um die Mittellinie. Von dort führt ein S-Bogen auf die Wandbahn; danach
fährt das Werkzeug mit einem Bogen nach innen weg und hebt dabei ab."""),
    254: dict(kapitel=T, text="""
Runde Nut auf einem Teilkreis (Mitte Q216/Q217, Teilkreisdurchmesser Q375, Startwinkel Q376,
Öffnungswinkel Q248), Breite Q219. Mehrere Nuten mit Winkelschritt Q378 und Anzahl Q377."""),
    256: dict(kapitel=T, text="""
Rechteckzapfen Q218 × Q219 aus einem Rohmaß Q424 × Q425: das Werkzeug fährt von außen an
(Anfahrposition Q437) und arbeitet in Umläufen nach innen."""),
    257: dict(kapitel=T, text="""
Kreiszapfen Durchmesser Q223 aus Rohteildurchmesser Q222."""),
    258: dict(kapitel=T, text="""
Vieleckzapfen: regelmäßiges Vieleck mit Q572 Ecken, Bezug auf Inkreis/Umkreis (Q573/Q571),
Eckenradius oder Fase Q220."""),
    # ---------------------------------------------------------------- Planen
    232: dict(kapitel=P, text="""
Planfräsen einer Fläche (Startpunkt Q225/Q226, Größe Q218 × Q219) von Q227 auf Q386 in
Zustellungen Q202, zeilenweise nach Strategie Q389. Bahnüberlappung Q370, Schlichtaufmaß Q369."""),
    233: dict(kapitel=P, text="""
Planfräsen mit Fräsrichtung Q350 und Begrenzungen Q347–Q349: an einer begrenzten Seite fährt
das Werkzeug nicht über den Rand hinaus (z. B. an einer Wand), sonst um den
Seitensicherheitsabstand Q357 darüber."""),
    # ---------------------------------------------------------------- Muster
    220: dict(kapitel=M, text="""
Punktemuster auf einem Kreis/Teilkreis (Mitte Q216/Q217, Durchmesser Q244, Start-/Endwinkel
Q245/Q246, Schritt Q247, Anzahl Q241). An jedem Punkt wird der zuletzt definierte
Bearbeitungszyklus aufgerufen. Q301 = 1: zwischen den Punkten auf den 2. Sicherheitsabstand."""),
    221: dict(kapitel=M, text="""
Punktemuster in Linien: Startpunkt Q225/Q226, Abstände Q237/Q238, Anzahl Q242 Spalten und
Q243 Zeilen, Drehlage Q224."""),
    # ---------------------------------------------------------------- SL
    14: dict(kapitel=S, text="""
Konturen festlegen: Liste der Unterprogramme (LBL), die zusammen eine Kontur ergeben. Die
erste Kontur bestimmt bei SL-Zyklen, ob Tasche (Umlauf mit RL/RR) oder Insel gilt; weitere
Konturen werden je nach Umlaufsinn addiert oder abgezogen.""",
             beispiel="""CYCL DEF 14.0 KONTUR
CYCL DEF 14.1 KONTURLABEL 1/2/3"""),
    20: dict(kapitel=S, text="""
Kontur-Daten für die SL-Zyklen 21–24: Frästiefe Q1, Bahnüberlappung Q2, Aufmaß Seite Q3 und
Tiefe Q4, Oberfläche Q5, Sicherheitsabstände Q6/Q7, Innenradius Q8, Drehsinn Q9."""),
    21: dict(kapitel=S, text="""
Vorbohren an den Eintauchpunkten, die 22 später verwendet."""),
    22: dict(kapitel=S, text="""
Ausräumen der SL-Kontur (Taschen minus Inseln) in Versatzbahnen; Nachräumen mit kleinerem
Werkzeug über Q18 (Vorräumwerkzeug)."""),
    23: dict(kapitel=S, text="""
Schlichten Tiefe: der Boden wird auf Endmaß gefräst (Aufmaß Q4 entfernt)."""),
    24: dict(kapitel=S, text="""
Schlichten Seite: die Wände werden mit Werkzeugradiuskorrektur auf Endmaß geschlichtet."""),
    25: dict(kapitel=S, text="""
Kontur-Zug: offene oder geschlossene Kontur abfahren (Tiefe Q1, Zustellung Q10). Die Seite
kommt aus der Kontur (RL/RR) bzw. aus 270; Q15 +1 = Gleichlauf (die Kontur wird bei RR
rückwärts gefahren), −1 = Gegenlauf. Mit 270 An- und Wegfahren auf Bogen, Gerade oder
senkrecht.""", hinweis="Radiuskorrektur über LinuxCNC G41.1/G42.1"),
    270: dict(kapitel=S, text="""
Konturzug-Daten für 25 und 275: Anfahrart Q390 (1 Kreisbogen, 2 Gerade tangential,
3 senkrecht), Radiuskorrektur Q391 (0 keine, 1 RL, 2 RR), Radius Q392, Winkel Q393 und
Abstand Q394."""),
    275: dict(kapitel=S, text="""
Konturnut Wirbelfräsen: eine Nut der Breite Q219 entlang einer Kontur. Ohne Korrektur ist die
Kontur die Nutmitte, mit RL/RR eine Nutwand. Geschruppt wird mit vorrückenden Vollkreisen
(Vorschub je Kreis Q436) – kleine Umschlingung, ruhiger Schnitt; danach werden die Wände mit
Q385 geschlichtet (runde Nutenden)."""),
    # ---------------------------------------------------------------- Konturtaschen
    271: dict(kapitel=O, text="""
Konturtaschen-Daten für freie Konturen aus Zyklus 14: Oberfläche Q203, Tiefe Q201, Aufmaße Q368/
Q369, Sicherheitshöhe Q260. Q569 = 1: die erste Kontur ist die Begrenzung (offene Tasche)."""),
    272: dict(kapitel=O, text="""
Konturtasche räumen: Material im Bereich (Figur oder Kontur) wird adaptiv mit gleichbleibender
Eingriffsbreite (höchstens Q370 × Werkzeugradius) ausgeräumt.

- Geschlossene Tasche: Helix im Mittelpunkt des größten freien Kreises (Durchmesser knapp unter
  dem Werkzeugdurchmesser, Steigung = Eintauchwinkel des Werkzeugs), danach eine Spirale nach
  außen, bis sie die Wand berührt.
- Offene Begrenzung: Eintauchen neben dem Rohteil, kein Eintauchen ins Material.
- Restmaterial (Ecken, Engstellen, um Inseln): Fräsbahnen als wachsende Fronten. Jede neue Front
  liegt höchstens Q370 × R vor dem bereits geräumten Bereich, so bleibt der Eingriff auch in
  Ecken und schmalen Bereichen begrenzt – kein Vollnutschnitt.
- Aus- und Einfahren tangential über Bögen (Radius 0,2 × R, mindestens 0,5 mm): beim Ausfahren
  0,2 mm anheben, die Verbindung durch geräumte Fläche aus Bogen–Gerade–Bogen, beim Einfahren
  wieder auf Tiefe absenken. Nur wenn kein Weg durch geräumte Fläche führt, über den
  Sicherheitsabstand – dann schräg oder im Bogen auf Tiefe statt senkrecht.""",
              hinweis="Annäherung: Versatzbahnen statt der echten Trochoidalbahn"),
    273: dict(kapitel=O, text="""
Boden schlichten: Boden auf Endmaß, Seitenaufmaß bleibt stehen."""),
    274: dict(kapitel=O, text="""
Seite schlichten: Wände auf Endmaß in Zustellungen Q338."""),
    277: dict(kapitel=O, text="""
Fase: Kanten des Bereichs mit einem Fas- oder Zentrierwerkzeug (T-ANGLE) brechen;
Q353 Tiefe der Werkzeugspitze, Q359 Fasenbreite."""),
    1271: dict(kapitel=O, text="""
Konturtaschen-Figur Rechteck Q218 × Q219, Ecken Q660/Q220, Drehlage Q224. Q650: Tasche, Insel oder
Planfläche. Daten für 272–277."""),
    1272: dict(kapitel=O, text="Konturtaschen-Figur Kreis, Durchmesser Q223."),
    1273: dict(kapitel=O, text="Konturtaschen-Figur Nut bzw. Steg (Breite Q219, Länge Q218)."),
    1278: dict(kapitel=O, text="Konturtaschen-Figur Vieleck mit Q572 Ecken."),
    1281: dict(kapitel=O, text="""
Begrenzung Rechteck Q651 × Q652 um eine Figur, z. B. für Inseln oder Planflächen. Die
Begrenzung wirkt als Rand des Bearbeitungsbereichs; Lage über Q654–Q656. Wo das Rohteil (`BLK FORM`)
über die Begrenzung hinausgeht, ist sie eine Wand – das Werkzeug bleibt innerhalb. Nur wo die
Begrenzung auf oder außerhalb der Rohteilkante liegt, fährt es zum Planfräsen darüber hinaus."""),
    1282: dict(kapitel=O, text="Begrenzung Kreis Q653. Wand und Überlauf wie bei 1281."),
    # ---------------------------------------------------------------- Umrechnung
    8: dict(kapitel=K, text="""
Spiegeln an den angegebenen Achsen (Bezug: aktiver Nullpunkt). Kreise, Radiuskorrektur und
Zyklusbahnen werden mit umgerechnet.""", hinweis="im Übersetzer gerechnet, LinuxCNC kann nicht spiegeln",
            beispiel="CYCL DEF 8.0 SPIEGELUNG\nCYCL DEF 8.1 X Y"),
    10: dict(kapitel=K, text="Drehung der Bearbeitungsebene um Z.", hinweis="LinuxCNC `G10 L2 P0 R`"),
    11: dict(kapitel=K, text="Maßfaktor für alle Achsen (um das Zentrum CC).",
             hinweis="im Übersetzer gerechnet"),
    26: dict(kapitel=K, text="Maßfaktor je Achse mit eigenem Zentrum.", hinweis="im Übersetzer gerechnet"),
    247: dict(kapitel=K, text="""
Bezugspunkt aus der Bezugspunkttabelle aktivieren: Q339 = Zeilennummer 0…8 (G54…G59.3)."""),
    # ---------------------------------------------------------------- Sonder
    2028: dict(kapitel=X, text="""
LCNC-Cyclo-eigener Zyklus (keine Heidenhain-Nummer): fährt wie LinuxCNC `G28`/`G30` die gespeicherte
Position in Maschinenkoordinaten an – **immer zuerst Z**, dann je nach Q597 X/Y und die Drehachsen,
ohne Zwischenpunkt. Q596: 0 = Grundstellung (`G28`, Position #5161…), 1 = 2. Position (`G30`, #5181…,
z. B. Wechsel- oder Parkposition). Gesetzt werden die Positionen in LinuxCNC mit `G28.1`/`G30.1` bzw.
in der Parameterdatei; ohne Eintrag ist es der Maschinennullpunkt (Referenz). Typisch am
Programmanfang und -ende – die Simulation startet dann an der richtigen Stelle statt auf dem
Werkstücknullpunkt.""", hinweis="`G91 G28 Z0`, `G28 X0 Y0`, `G90`",
               beispiel="""CYCL DEF 2028 GRUNDSTELLUNG ~
  Q596=+0 ;Position ~
  Q597=+1 ;Achsen"""),
    9: dict(kapitel=X, text="Verweilzeit in Sekunden.", hinweis="G4"),
    12: dict(kapitel=X, text="Programm als Zyklus festlegen, das mit CYCL CALL / M99 aufgerufen wird.",
             hinweis="o<name> call"),
    13: dict(kapitel=X, text="Spindel auf einen Winkel orientieren.", hinweis="M19 R"),
    32: dict(kapitel=X, text="Bahntoleranz für schnelle Konturbearbeitung.", hinweis="G64 P"),
    225: dict(kapitel=X, text="""
Gravieren: Text aus `QS500="…"` mit einer eigenen Einstrich-Schrift (A–Z, 0–9, ÄÖÜß, Ø, °, %
und Satzzeichen; Kleinbuchstaben werden groß graviert). Gerade (Bezugspunkt Q367, Drehlage
Q374) oder auf/innerhalb eines Kreisbogens (Q516, Radius Q517). Q513 Zeichenhöhe, Q514
Zeichenabstand, Q574 maximale Textlänge (die Schrift wird verkleinert), Tiefe Q201 in
Zustellungen Q202.""", beispiel="""CYCL DEF 225 GRAVIEREN ~
  QS500="TEIL 4711" ;GRAVIER-TEXT ~
  Q513=+8 ;ZEICHENHOEHE ~
  Q516=+0 ;TEXTANORDNUNG ~
  Q201=-0.3 ;TIEFE ~
  ...
L X+50 Y+20 R0 FMAX M99"""),
    2225: dict(kapitel=X, text="""
LCNC-Cyclo-eigener Zyklus (keine Heidenhain-Nummer, baut auf 225 auf): graviert wie 225 und hilft
beim Beschriften von Teilen. Platzhalter im Text: `{N}` bzw. `{N:4}` (vierstellig mit Nullen) ist ein
Zähler für Seriennummern, `{JJJJ}` `{JJ}` `{MM}` `{TT}` `{KW}` `{hh}` `{mm}` Datum, Kalenderwoche und
Uhrzeit, auch zusammengesetzt wie `{JJMMTT}` oder `{TT.MM.JJ}`. Steht die Woche im selben Feld wie das
Jahr (`{JJJJ-KW}`, `{JJKW}`), ist es das Jahr der Woche nach ISO 8601 (1.1.2027 = `2026-53`). Mit fester
Breite (`{N:4}`) hält der Zyklus bei einer Stelle mehr (10000) mit Fehler an. Der Zähler beginnt bei Q600 und zählt
um Q601 weiter, **erst wenn die Beschriftung auf der Maschine fertig gelaufen ist** – nicht bei
Abbruch, Programmtest oder Simulation. Der Stand gilt je Programm und bleibt über einen Neustart
erhalten; er wird nach jeder fertigen Beschriftung sofort gespeichert. Ein neuer Startwert in Q600 startet
den Zähler neu. Stammt die Zählerdatei von einem anderen Rechner (mitkopiert), sperrt der Zyklus, bis Q600
neu gesetzt ist – lieber eine Lücke als eine doppelte Nummer. Gezählt wird nur, wenn das Programm aus der
LCNC-Cyclo-Oberfläche läuft. Wird der Zyklus mehrmals aufgerufen
(mehrere Teile), bekommt jede Beschriftung die nächste Nummer. Passt der Text nicht in Q574, bricht
der Zyklus mit Fehler ab (Q602 = 0) oder verkleinert die Schrift mit Warnung (Q602 = 1). Q603 = 1
graviert einmal den Probetext „8888“ zum Prüfen von Höhe, Abstand und Lesbarkeit. Das Formular zeigt
den fertigen Text mit Breite und Höhe, bevor der Zyklus läuft.""",
               hinweis="Zähler über `(MSG,CYCLO-ZAEHLER …)` nach dem Aufruf",
               beispiel="""CYCL DEF 2225 BESCHRIFTEN ~
  QS500="SN {N:4} {JJMMTT}" ;Text ~
  Q513=+5 ;Zeichenhöhe ~
  Q574=+60 ;Max. Textlänge ~
  Q602=+0 ;Zu langer Text ~
  Q600=+1 ;Zähler Startwert ~
  Q601=+1 ;Zähler Schritt ~
  Q603=+0 ;Probetext ~
  ...
L X+50 Y+20 R0 FMAX M99"""),
}
