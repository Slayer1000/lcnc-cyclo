"""Eigener Zyklenkatalog von LCNC-Cyclo.

Enthält nur die Zyklen, die LCNC-Cyclo tatsächlich nach LinuxCNC-G-Code umsetzt. Kurznamen,
Fragen, Vorgabewerte, Eingabebereiche und Auswahltexte sind eigene Formulierungen.

Übernommen ist nur, was für das Lesen vorhandener Dialogprogramme zwingend gleich sein muss:
die Zyklusnummer, die Nummer jedes Q-Parameters und dessen Reihenfolge im ``CYCL DEF``.

Aufbau
------
``Q``       je Q-Nummer eine Grundbeschreibung (gilt in allen Zyklen)
``OVERRIDE`` abweichende Bedeutung eines Q-Parameters in einem bestimmten Zyklus
``CYCLES``   je Zyklus: Name, Gruppe und die Q-Nummern in Satzreihenfolge
"""

from __future__ import annotations

from dataclasses import dataclass, replace

BIG = 99999.9999


@dataclass(frozen=True)
class QDef:
    label: str          # Kurzname (steht als Kommentar hinter dem Wert im Programm)
    prompt: str         # Frage im Formular
    default: float = 0.0
    lo: float | None = None
    hi: float | None = None
    unit: str = "mm"    # mm | mm/min | s | ° | 1/min | "" (Zahl/Auswahl)
    group: str = "Geometrie"  # Geometrie | Standard | Erweitert | Sicherheit
    mode: str = ""      # inkremental | absolut | text | ""
    also: str = ""      # weitere zulässige Eingaben (FMAX, FAUTO, PREDEF ...)
    options: tuple = ()

    @property
    def range(self) -> str:
        if self.mode == "text":
            return "bis 255 Zeichen"
        if self.lo is None or self.hi is None:
            return ""
        def f(v):
            return f"{v:+g}" if v < 0 else f"{v:g}"
        r = f"{f(self.lo)}...{f(self.hi)}"
        return f"{r} alternativ {self.also}" if self.also else r


G, S, E, SI = "Geometrie", "Standard", "Erweitert", "Sicherheit"
INC, ABS = "inkremental", "absolut"
_F = "FAUTO, FU, FZ"


def _len(label, prompt, d=0.0, lo=-BIG, hi=BIG, g=G, mode="", **kw):
    return QDef(label, prompt, d, lo, hi, "mm", g, mode, **kw)


def _pos(label, prompt, d=0.0, g=G, mode="", **kw):
    """Länge ≥ 0."""
    return _len(label, prompt, d, 0.0, BIG, g, mode, **kw)


def _feed(label, prompt, d=0.0, also=_F, g=S):
    return QDef(label, prompt, d, 0.0, BIG, "mm/min", g, "", also)


def _ang(label, prompt, d=0.0, lo=-360.0, hi=360.0, g=G, mode=""):
    return QDef(label, prompt, d, lo, hi, "°", g, mode)


def _num(label, prompt, d=0.0, lo=0.0, hi=BIG, g=E, unit=""):
    return QDef(label, prompt, d, lo, hi, unit, g)


def _sel(label, prompt, d, options, g=S, also=""):
    vals = [float(a) for a, _ in options]
    return QDef(label, prompt, d, min(vals), max(vals), "", g, "", also, tuple(options))


_SIDE = (("+1", "Gleichlauf"), ("-1", "Gegenlauf"))
_CORNER5 = (("0", "Werkzeug steht in der Mitte der Figur"), ("1", "Werkzeug steht an der Ecke links unten"),
            ("2", "Werkzeug steht an der Ecke rechts unten"), ("3", "Werkzeug steht an der Ecke rechts oben"),
            ("4", "Werkzeug steht an der Ecke links oben"))

# --------------------------------------------------------------------------- Q-Parameter
Q: dict[int, QDef] = {
    # SL-Konturdaten (Zyklus 20) und SL-Bearbeitung
    1: _len("Frästiefe", "Wie tief wird die Kontur gefräst (Vorzeichen = Richtung)?", -10, mode=INC),
    2: _num("Überlappung", "Faktor für die seitliche Bahnüberlappung (× Werkzeugradius)?", 1, 0.0001, 1.9999, g=S),
    3: _len("Aufmaß seitlich", "Wie viel Material bleibt an den Wänden für das Schlichten stehen?", 0.2, g=S),
    4: _len("Aufmaß Boden", "Wie viel Material bleibt am Boden für das Schlichten stehen?", 0.1, g=S, mode=INC),
    5: _len("Oberfläche", "Auf welcher Höhe liegt die Werkstückoberfläche?", 0, g=SI, mode=ABS),
    6: _len("Sicherheitsabstand", "Abstand über der Oberfläche, ab dem mit Vorschub gefahren wird?", 2, g=SI, mode=INC),
    7: _len("Sichere Höhe", "Auf welcher Höhe fährt das Werkzeug kollisionsfrei zwischen den Bereichen?", 50, g=SI, mode=ABS),
    8: _pos("Innenradius", "Mit welchem Radius werden Innenecken der Werkzeugbahn verrundet?", 0, g=E),
    9: _sel("Drehsinn", "In welche Richtung läuft die Bearbeitung um die Tasche?", 1,
            (("+1", "Gegen den Uhrzeigersinn"), ("-1", "Im Uhrzeigersinn"))),
    10: _len("Zustellung", "Wie tief wird pro Durchgang zugestellt?", -5, g=S),
    11: _feed("Vorschub Tiefe", "Mit welchem Vorschub wird in die Tiefe gefahren?", 150),
    12: _feed("Vorschub Räumen", "Mit welchem Vorschub wird ausgeräumt?", 500),
    13: _num("Räumwerkzeug", "Nummer oder Name des Werkzeugs, das später ausräumt?", 0, 0, 999999.9),
    14: _len("Aufmaß seitlich", "Welches seitliche Aufmaß bleibt beim Schlichten stehen?", 0, g=S, mode=INC),
    15: _sel("Fräsrichtung", "Gleichlauf oder Gegenlauf fräsen?", 1, _SIDE),
    18: _num("Vorräumwerkzeug", "Nummer des Werkzeugs, das vorher geräumt hat (0 = keines)?", 0, 0, 99999.9),
    19: _feed("Vorschub Pendeln", "Mit welchem Vorschub wird beim Eintauchen gependelt?", 0),
    # Bohren, gemeinsame Parameter
    200: _pos("Sicherheitsabstand", "Abstand zwischen Werkzeugspitze und Oberfläche beim Anfahren?", 2, g=SI,
              mode=INC, also="PREDEF"),
    201: _len("Tiefe", "Wie tief wird bearbeitet (negativ = ins Material)?", -10, mode=INC),
    202: _pos("Zustellung", "Wie viel wird pro Schritt zugestellt?", 5, g=S, mode=INC),
    203: _len("Oberfläche", "Auf welcher Höhe liegt die Werkstückoberfläche?", 0, g=SI, mode=ABS),
    204: _pos("2. Sicherheitsabstand", "Auf welche Höhe über der Oberfläche fährt das Werkzeug zum Schluss?", 50,
              g=SI, mode=INC, also="PREDEF"),
    205: _pos("Kleinste Zustellung", "Kleinster Zustellschritt, wenn mit Abnahme gebohrt wird?", 0, g=E),
    206: _feed("Vorschub Tiefe", "Mit welchem Vorschub wird in die Tiefe gefahren?", 150, also="FAUTO, FU"),
    207: _feed("Vorschub Fräsen", "Mit welchem Vorschub wird gefräst?", 500),
    208: _feed("Vorschub Rückzug", "Mit welchem Vorschub fährt das Werkzeug heraus (0 = wie Zustellung)?", 0,
               also="FMAX, FAUTO, PREDEF"),
    210: QDef("Pause oben", "Wie lange wartet das Werkzeug oben nach dem Entspänen?", 0, 0, 3600, "s", E, "",
              "PREDEF"),
    211: QDef("Pause unten", "Wie lange wartet das Werkzeug am Grund?", 0, 0, 3600, "s", E, "", "PREDEF"),
    212: _pos("Abnahme", "Um wie viel wird die Zustellung nach jedem Schritt kleiner?", 0, g=E, mode=INC),
    213: _num("Spanbrüche", "Wie viele Spanbrüche bis zum vollständigen Herausfahren?", 0, 0, 99999),
    214: _sel("Freifahren", "In welche Richtung fährt die Schneide am Grund frei?", 0,
             (("0", "Nicht freifahren"), ("1", "Minus 1. Achse"), ("2", "Minus 2. Achse"),
              ("3", "Plus 1. Achse"), ("4", "Plus 2. Achse")), g=E),
    215: _sel("Umfang", "Was wird bearbeitet?", 0,
              (("0", "Schruppen und Schlichten"), ("1", "Nur Schruppen"), ("2", "Nur Schlichten"))),
    216: _len("Mitte X", "Mittelpunkt in der 1. Achse?", 50, mode=ABS),
    217: _len("Mitte Y", "Mittelpunkt in der 2. Achse?", 50, mode=ABS),
    218: _len("Länge", "Länge der Figur in der 1. Achse?", 60),
    219: _len("Breite", "Breite der Figur in der 2. Achse?", 40),
    220: _pos("Eckenradius", "Radius in den Ecken der Figur?", 0),
    222: _pos("Rohteil-Ø", "Durchmesser des Rohteils?", 52),
    223: _pos("Durchmesser", "Durchmesser der fertigen Figur?", 50),
    224: _ang("Drehung", "Um welchen Winkel ist die Figur gedreht?", 0, mode=ABS),
    225: _len("Start X", "Startpunkt in der 1. Achse?", 0, mode=ABS),
    226: _len("Start Y", "Startpunkt in der 2. Achse?", 0, mode=ABS),
    227: _len("Start Z", "Höhe der Rohteiloberfläche?", 2, mode=ABS),
    237: _len("Abstand X", "Abstand der Punkte in der 1. Achse?", 10),
    238: _len("Abstand Y", "Abstand der Punkte in der 2. Achse?", 10),
    239: _len("Steigung", "Gewindesteigung (positiv = Rechtsgewinde, negativ = Linksgewinde)?", 1, -99.9999, 99.9999),
    241: _num("Anzahl", "Wie viele Bearbeitungen auf dem Kreis?", 6, 1, 99999, g=G),
    242: _num("Spalten", "Wie viele Punkte je Zeile?", 3, 0, 99999, g=G),
    243: _num("Zeilen", "Wie viele Zeilen?", 2, 0, 99999, g=G),
    244: _pos("Kreis-Ø", "Durchmesser des Lochkreises?", 60),
    245: _ang("Startwinkel", "Bei welchem Winkel liegt die erste Bearbeitung?", 0, mode=ABS),
    246: _ang("Endwinkel", "Bei welchem Winkel endet der Kreisbogen (= Startwinkel bei Vollkreis)?", 360, mode=ABS),
    247: _ang("Winkelschritt", "Winkel zwischen zwei Bearbeitungen (0 = gleichmäßig verteilen)?", 0, mode=INC),
    248: _ang("Öffnungswinkel", "Über welchen Winkel erstreckt sich die Nut?", 90, 0, 360),
    249: _len("Senktiefe", "Wie tief wird von unten gesenkt?", 3, mode=INC),
    250: QDef("Materialstärke", "Wie dick ist das Werkstück?", 20, 0.0001, BIG),
    251: QDef("Ausmittigkeit", "Um wie viel ist die Schneide aus der Werkzeugmitte versetzt?", 3, 0.0001, BIG,
              mode=INC),
    252: _len("Schneidenhöhe", "Abstand von der Schneide bis zur Werkzeugspitze?", 10, mode=INC),
    253: _feed("Vorschub Positionieren", "Mit welchem Vorschub wird vorpositioniert?", 1000,
              also="FMAX, FAUTO, PREDEF"),
    254: _feed("Vorschub Senken", "Mit welchem Vorschub wird gesenkt?", 200, also="FAUTO, FU"),
    255: QDef("Pause", "Wie lange wartet das Werkzeug am Senkgrund?", 0, 0, 99999, "s", E),
    256: _pos("Rückzug Spanbruch", "Um wie viel fährt das Werkzeug zum Spanbrechen zurück?", 0.2, g=E, mode=INC,
              also="PREDEF"),
    257: _pos("Tiefe Spanbruch", "Nach wie viel Tiefe wird jeweils ein Span gebrochen (0 = nie)?", 0, g=E, mode=INC),
    258: _pos("Vorhalt oben", "Abstand vor dem letzten Bohrgrund beim ersten Wiederanfahren?", 0.2, g=E),
    259: _pos("Vorhalt unten", "Abstand vor dem letzten Bohrgrund beim letzten Wiederanfahren?", 0.2, g=E),
    260: _len("Sichere Höhe", "Auf welcher Höhe fährt das Werkzeug kollisionsfrei?", 50, g=SI, mode=ABS,
              also="PREDEF"),
    301: _sel("Zwischenhöhe", "Auf welche Höhe fährt das Werkzeug zwischen den Bearbeitungen?", 1,
              (("0", "Sicherheitsabstand"), ("1", "2. Sicherheitsabstand")), g=SI),
    334: _pos("Zustellung je Umlauf", "Wie viel wird pro Schraubenlinie zugestellt?", 0.5, g=S, mode=INC),
    335: _pos("Soll-Ø", "Welcher Durchmesser soll entstehen?", 10, mode=ABS),
    336: _ang("Spindelwinkel", "Unter welchem Winkel wird die Spindel ausgerichtet?", 0, 0, 360, g=E, mode=ABS),
    338: _pos("Zustellung Schlichten", "Wie viel wird beim Schlichten je Durchgang zugestellt (0 = auf einmal)?", 0,
              g=S, mode=INC),
    339: _num("Bezugspunkt", "Welche Zeile der Bezugspunkttabelle wird aktiv (0 = G54)?", 0, 0, 8, g=G),
    342: _pos("Vorgebohrt-Ø", "Durchmesser der vorhandenen Bohrung (0 = keine)?", 0, g=E, mode=ABS),
    343: _sel("Durchmesser/Tiefe", "Wird auf den Durchmesser oder auf die Tiefe zentriert?", 1,
              (("0", "Auf die Tiefe"), ("1", "Auf den Durchmesser"))),
    344: _len("Senk-Ø", "Durchmesser der Zentriersenkung?", 5),
    347: _sel("Begrenzung 1", "Ist die Fläche auf einer Seite durch eine Wand begrenzt?", 0,
              (("0", "Keine Wand"), ("-1", "Wand bei 1. Achse minus"), ("+1", "Wand bei 1. Achse plus"),
               ("-2", "Wand bei 2. Achse minus"), ("+2", "Wand bei 2. Achse plus")), g=E),
    348: _sel("Begrenzung 2", "Zweite begrenzende Wand?", 0,
              (("0", "Keine Wand"), ("-1", "1. Achse minus"), ("+1", "1. Achse plus"), ("-2", "2. Achse minus"),
               ("+2", "2. Achse plus")), g=E),
    349: _sel("Begrenzung 3", "Dritte begrenzende Wand?", 0,
              (("0", "Keine Wand"), ("-1", "1. Achse minus"), ("+1", "1. Achse plus"), ("-2", "2. Achse minus"),
               ("+2", "2. Achse plus")), g=E),
    350: _sel("Fräsrichtung", "In welcher Achse laufen die Bahnen?", 1, (("1", "1. Achse"), ("2", "2. Achse"))),
    351: _sel("Fräsrichtung", "Gleichlauf oder Gegenlauf fräsen?", 1, _SIDE, also="PREDEF"),
    353: _len("Spitzentiefe", "Wie tief taucht die Werkzeugspitze ein?", -1, -999.9999, -0.0001, mode=INC),
    354: _ang("Fasenwinkel", "Winkel der Fase (0 = halber Spitzenwinkel des Werkzeugs)?", 0, 0, 89),
    355: _num("Gänge je Umlauf", "Wie viele Gewindegänge pro Umlauf (0 = alle auf einmal)?", 0, 0, 99999),
    356: _len("Bohrtiefe", "Wie tief wird gebohrt?", -20, mode=INC),
    357: _pos("Seitenabstand", "Seitlicher Abstand des Werkzeugs zum Werkstück beim Anfahren?", 2, g=SI),
    358: _len("Stirnsenktiefe", "Wie tief wird an der Stirnseite gesenkt?", 0),
    359: _pos("Stirnversatz", "Um wie viel wird die Schneide beim Stirnsenken versetzt?", 0, mode=INC),
    360: _sel("Senken wann", "Wird vor oder nach dem Gewinde gesenkt?", 0, (("0", "Vorher"), ("1", "Nachher"))),
    365: _sel("Zwischenweg", "Wie fährt das Werkzeug zwischen den Bearbeitungen?", 0,
              (("0", "Auf einer Geraden"), ("1", "Auf dem Teilkreis")), g=E),
    366: _sel("Eintauchen", "Wie taucht das Werkzeug ein?", 1,
              (("0", "Senkrecht"), ("1", "Auf einer Schraubenlinie"), ("2", "Pendelnd")), also="PREDEF"),
    367: _sel("Lage", "Wo steht das Werkzeug beim Zyklusaufruf im Verhältnis zur Figur?", 0, _CORNER5),
    368: _pos("Aufmaß seitlich", "Wie viel Material bleibt an den Wänden für das Schlichten stehen?", 0, g=S),
    369: _pos("Aufmaß Boden", "Wie viel Material bleibt am Boden für das Schlichten stehen?", 0, g=S, mode=INC),
    370: _num("Überlappung", "Faktor für die seitliche Bahnüberlappung (× Werkzeugradius)?", 1, 0.0001, 1.999, g=S),
    373: _feed("Vorschub Wiederanfahren", "Mit welchem Vorschub wird nach dem Entspänen angefahren (0 = Eilgang)?",
              0, also="FAUTO, FMAX, FU, FZ", g=E),
    374: _ang("Drehung", "Um welchen Winkel ist die Figur gedreht?", 0),
    375: _pos("Kreis-Ø", "Durchmesser des Kreises, auf dem die Nut liegt?", 60),
    376: _ang("Startwinkel", "Bei welchem Winkel beginnt die Figur?", 0),
    377: _num("Anzahl", "Wie oft wird die Figur auf dem Kreis wiederholt?", 1, 1, 99999, g=G),
    378: _ang("Winkelschritt", "Winkel zwischen den Wiederholungen?", 0, mode=INC),
    379: _pos("Vertiefter Start", "Wie tief ist schon vorgebohrt (dort beginnt die Zustellung)?", 0, g=E, mode=INC),
    385: _feed("Vorschub Schlichten", "Mit welchem Vorschub wird geschlichtet?", 500),
    386: _len("Ende Z", "Auf welche Höhe wird plangefräst?", 0, mode=ABS),
    389: _sel("Strategie", "Wie werden die Bahnen gelegt?", 1,
              (("0", "Hin und her, Zustellung außerhalb"), ("1", "Hin und her, Zustellung auf der Fläche"),
               ("2", "Immer in eine Richtung, Rückweg im Eilgang"), ("3", "Immer in eine Richtung, Rückweg über der Fläche"),
               ("4", "Von außen nach innen (spiralförmig)"))),
    390: _sel("An-/Wegfahren", "Wie wird die Kontur an- und verlassen?", 1,
              (("1", "Tangential auf einem Kreisbogen"), ("2", "Tangential auf einer Geraden"),
               ("3", "Senkrecht zur Kontur"))),
    391: _sel("Radiuskorrektur", "Auf welcher Seite der Kontur fährt das Werkzeug?", 1,
              (("0", "Auf der Kontur (R0)"), ("1", "Links (RL)"), ("2", "Rechts (RR)"))),
    392: _pos("Anfahrradius", "Radius des An- und Abfahrbogens?", 5),
    393: _ang("Bogenwinkel", "Wie groß ist der An- und Abfahrbogen?", 90, 0, BIG),
    394: _pos("Hilfspunktabstand", "Abstand des Hilfspunkts vor dem Anfahren?", 0, g=E),
    395: _sel("Tiefenbezug", "Worauf bezieht sich die Tiefe?", 0,
              (("0", "Werkzeugspitze"), ("1", "Beginn des vollen Durchmessers")), g=E),
    401: _num("Vorschubfaktor %", "Auf wie viel Prozent wird der Vorschub beim Vollschnitt reduziert?", 100,
              0.0001, 100),
    403: _num("Drehzahlfaktor", "Mit welchem Faktor ändert sich die Drehzahl beim Herausfahren?", 1, 0.0001, 10),
    404: _sel("Nachräumen", "Wie fährt das Werkzeug zwischen den Nachräumbereichen?", 0,
              (("0", "Auf Sicherheitsabstand anheben"), ("1", "Auf der Tiefe bleiben"))),
    424: _pos("Rohteil Länge", "Länge des Rohteils in der 1. Achse?", 75),
    425: _pos("Rohteil Breite", "Breite des Rohteils in der 2. Achse?", 60),
    426: _sel("Drehrichtung An/Ab", "Wie dreht die Spindel beim Ein- und Ausfahren?", 5,
              (("3", "Rechtslauf (M3)"), ("4", "Linkslauf (M4)"), ("5", "Spindel steht")), g=E),
    427: _num("Drehzahl An/Ab", "Drehzahl beim Ein- und Ausfahren?", 50, 1, 99999, unit="1/min"),
    428: _num("Drehzahl Bohren", "Drehzahl beim Bohren?", 500, 0, 99999, g=S, unit="1/min"),
    429: _num("Kühlung ein", "Welche M-Funktion schaltet das Kühlmittel ein?", 8, 0, 999),
    430: _num("Kühlung aus", "Welche M-Funktion schaltet das Kühlmittel aus?", 9, 0, 999),
    435: _pos("Pausentiefe", "Nach welcher Tiefe wird kurz verweilt (0 = nie)?", 0, g=E, mode=INC),
    436: _pos("Zustellung je Umlauf", "Wie viel wird pro Umlauf in die Tiefe zugestellt?", 2, g=S, mode=ABS),
    437: _sel("Anfahrpunkt", "Von wo wird die Figur angefahren?", 0,
              (("0", "Rechts neben der Figur"), ("1", "Ecke links unten"), ("2", "Ecke rechts unten"),
               ("3", "Ecke rechts oben"), ("4", "Ecke links oben")), g=E),
    438: _num("Räumwerkzeug", "Werkzeug, das vorher ausgeräumt hat (-1 = zuletzt benutztes, 0 = keines)?", -1,
              -1, 32767.9),
    439: _sel("Vorschubbezug", "Worauf bezieht sich der Vorschub?", 0,
              (("0", "Werkzeugmitte"), ("1", "Schneide nur beim Schlichten"), ("2", "Schneide beim Schlichten und Eintauchen"),
               ("3", "Immer Schneide")), g=E),
    446: _num("Restmaterial", "Welche Restmaterialdicke darf stehen bleiben?", 0.01, 0.001, 9.999, unit="mm"),
    447: _num("Verbindungsabstand", "Bis zu welchem Abstand werden Bereiche ohne Abheben verbunden?", 10, 0, 999.999,
              unit="mm"),
    448: _num("Bahnverlängerung", "Um wie viel werden die Bahnen an offenen Enden verlängert?", 2, 0, 99.999, unit="mm"),
    500: QDef("Text", "Welcher Text wird graviert?", 0, None, None, "", G, "text"),
    512: _feed("Vorschub Anfahren", "Mit welchem Vorschub wird an das Gewinde gefahren (0 = Fräsvorschub)?", 0,
              also="FAUTO"),
    513: _pos("Zeichenhöhe", "Wie hoch sind die Zeichen?", 10),
    514: _num("Zeichenabstand", "Faktor für den Abstand zwischen den Zeichen?", 0.5, 0, 10, g=S),
    515: _num("Schrift", "Welche Schrift (0 = eingebaute Strichschrift)?", 0, 0, 0, g=E),
    516: _sel("Textanordnung", "Wie wird der Text angeordnet?", 0,
              (("0", "Auf einer Geraden"), ("1", "Auf einem Kreisbogen (außen)"), ("2", "Auf einem Kreisbogen (innen)"))),
    517: _pos("Textradius", "Radius des Kreises für Text auf dem Bogen?", 50),
    568: _num("Faktor Eintauchen", "Faktor für den Vorschub beim Eintauchen?", 0.6, 0.1, 1, g=S),
    569: _sel("Erste Figur", "Was ist die erste Figur der Kontur?", 0,
              (("0", "Tasche"), ("1", "Begrenzung"), ("2", "Begrenzung mit offener Seite"))),
    571: _pos("Bezugs-Ø", "Durchmesser des Bezugskreises?", 50),
    572: _num("Ecken", "Wie viele Ecken hat das Vieleck?", 6, 3, 30, g=G),
    573: _sel("Kreisbezug", "Bezieht sich der Durchmesser auf Inkreis oder Umkreis?", 0,
              (("0", "Inkreis"), ("1", "Umkreis")), g=G),
    574: _pos("Max. Textlänge", "Höchstens wie lang darf der Text werden (0 = beliebig)?", 0, g=E),
    575: _sel("Zustellfolge", "In welcher Reihenfolge wird zugestellt?", 0,
              (("0", "Von oben nach unten"), ("1", "Von unten nach oben"), ("2", "Wechselnd"))),
    576: _num("Drehzahl", "Drehzahl für den Zyklus (0 = wie beim Werkzeugaufruf)?", 0, 0, 99999, g=S, unit="1/min"),
    577: _num("Faktor Anfahrradius", "Faktor für den An- und Abfahrradius?", 0.2, 0.15, 0.99),
    578: _num("Faktor Innenecken", "Faktor für den Radius in Innenecken?", 0.2, 0.05, 0.99),
    579: _num("Faktor Eintauchdrehzahl", "Faktor für die Drehzahl beim Eintauchen?", 1, 0.2, 1.5),
    595: _sel("Schlichtart", "Wie wird der Boden geschlichtet?", 1,
              (("0", "Gleiche Bahnabstände"), ("1", "Gleicher Eingriff"))),
    650: _sel("Figurart", "Ist die Figur eine Tasche, eine Insel oder eine Planfläche?", 1,
              (("0", "Tasche"), ("1", "Insel"), ("2", "Begrenzung zum Planfräsen")), g=G),
    651: QDef("Länge", "Länge der Begrenzung in der 1. Achse?", 50, 0.001, 9999.999),
    652: QDef("Breite", "Breite der Begrenzung in der 2. Achse?", 50, 0.001, 9999.999),
    653: QDef("Durchmesser", "Durchmesser der Begrenzung?", 50, 0.001, 9999.999),
    654: _sel("Mittenbezug", "Worauf bezieht sich die Mitte der Begrenzung?", 0,
              (("0", "Auf die Position beim Aufruf"), ("1", "Auf die Mitte der Figur")), g=G),
    655: QDef("Versatz X", "Versatz der Begrenzung in der 1. Achse?", 0, -999.999, 999.999),
    656: QDef("Versatz Y", "Versatz der Begrenzung in der 2. Achse?", 0, -999.999, 999.999),
    660: _sel("Eckenform", "Wie werden die Ecken ausgeführt?", 0,
              (("0", "Radius"), ("1", "Fase"), ("2", "Freistich in beide Achsen"), ("3", "Freistich in der 1. Achse"),
               ("4", "Freistich in der 2. Achse")), g=G),
}

# Abweichende Bedeutung in einzelnen Zyklen (Zyklus, Q) -> geänderte Felder
OVERRIDE: dict[tuple[int, int], dict] = {
    (206, 201): dict(label="Gewindetiefe", prompt="Wie tief wird das Gewinde (negativ = ins Material)?", default=-18),
    (207, 201): dict(label="Gewindetiefe", prompt="Wie tief wird das Gewinde (negativ = ins Material)?", default=-18),
    (209, 201): dict(label="Gewindetiefe", prompt="Wie tief wird das Gewinde (negativ = ins Material)?", default=-18),
    (262, 201): dict(label="Gewindetiefe", prompt="Wie tief wird das Gewinde (negativ = ins Material)?", default=-18),
    (263, 201): dict(label="Gewindetiefe", prompt="Wie tief wird das Gewinde (negativ = ins Material)?", default=-18),
    (264, 201): dict(label="Gewindetiefe", prompt="Wie tief wird das Gewinde (negativ = ins Material)?", default=-18),
    (265, 201): dict(label="Gewindetiefe", prompt="Wie tief wird das Gewinde (negativ = ins Material)?", default=-18),
    (267, 201): dict(label="Gewindetiefe", prompt="Wie tief wird das Gewinde (negativ = ins Material)?", default=-18),
    (225, 201): dict(prompt="Wie tief wird graviert?", default=-0.5),
    (225, 202): dict(label="Max. Zustellung", default=0.5),
    (225, 367): dict(label="Textlage", prompt="Auf welchen Punkt des Textes bezieht sich die Position?",
                     options=(("0", "Links unten"), ("1", "Mitte unten"), ("2", "Rechts unten"), ("3", "Rechts oben"),
                              ("4", "Mitte oben"), ("5", "Links oben"), ("6", "Links Mitte"), ("7", "Textmitte"),
                              ("8", "Rechts Mitte")), lo=0.0, hi=8.0),
    (232, 218): dict(prompt="Länge der Fläche in der 1. Achse?", default=100, mode=INC),
    (232, 219): dict(prompt="Breite der Fläche in der 2. Achse?", default=60, mode=INC),
    (232, 389): dict(options=Q[389].options[:3], hi=2.0),
    (233, 218): dict(prompt="Länge der Fläche in der 1. Achse?", default=100),
    (233, 219): dict(prompt="Breite der Fläche in der 2. Achse?", default=60),
    (233, 367): dict(label="Flächenlage", prompt="Wo steht das Werkzeug im Verhältnis zur Fläche?", default=-1,
                     options=(("-1", "Aktuelle Position ist die Mitte"),) + _CORNER5, lo=-1.0),
    (253, 218): dict(label="Nutlänge", prompt="Länge der Nut?", default=60, lo=0.0),
    (253, 219): dict(label="Nutbreite", prompt="Breite der Nut?", default=10, lo=0.0),
    (253, 367): dict(label="Nutlage", options=(("0", "Mitte der Nut"), ("1", "Linkes Ende"),
                                              ("2", "Mitte des linken Bogens"), ("3", "Mitte des rechten Bogens"),
                                              ("4", "Rechtes Ende"))),
    (254, 219): dict(label="Nutbreite", prompt="Breite der Nut?", default=10, lo=0.0),
    (254, 367): dict(label="Nutlage", lo=0.0, hi=3.0,
                     options=(("0", "Aktuelle Position ohne Bedeutung"), ("1", "Mitte des linken Bogens"),
                              ("2", "Mitte der Nut"), ("3", "Mitte des rechten Bogens"))),
    (275, 219): dict(label="Nutbreite", prompt="Breite der Nut?", default=12, lo=0.0),
    (275, 201): dict(default=-10), (275, 202): dict(default=3),
    (256, 220): dict(label="Radius/Fase", prompt="Eckenradius (+) oder Fase (−)?", lo=-BIG),
    (258, 220): dict(label="Radius/Fase", prompt="Eckenradius (+) oder Fase (−)?", lo=-BIG),
    (1271, 220): dict(label="Radius/Fase", prompt="Größe von Radius oder Fase an den Ecken?"),
    (1278, 220): dict(label="Radius/Fase", prompt="Größe von Radius oder Fase an den Ecken?"),
    (1273, 219): dict(label="Breite", prompt="Breite der Nut bzw. des Stegs?", default=10),
    (1273, 218): dict(label="Länge", prompt="Länge der Nut bzw. des Stegs?", default=60),
    (257, 223): dict(label="Fertig-Ø", prompt="Durchmesser des fertigen Zapfens?"),
    (264, 356): dict(label="Bohrtiefe"),
    (263, 356): dict(label="Senktiefe", prompt="Wie tief wird gesenkt?"),
    (277, 359): dict(label="Fasenbreite", prompt="Breite der Fase (negativ = in die andere Richtung)?", default=0.2,
                     lo=-999.9999, hi=999.9999),
    (208, 370): dict(prompt="Faktor für die seitliche Bahnüberlappung (0 = automatisch)?", default=0, lo=0.0),
    (232, 370): dict(label="Max. Überlappung"),
    (233, 370): dict(label="Max. Überlappung"),
    (252, 366): dict(options=Q[366].options[:2], hi=1.0),
    (257, 366): dict(options=Q[366].options[:2], hi=1.0),
    (204, 253): dict(default=750),
    (240, 201): dict(prompt="Tiefe der Zentrierung (wenn auf Tiefe zentriert wird)?", default=-2),
}

# --------------------------------------------------------------------------- Zyklen
# Nummer: (Name, Gruppe, Q-Nummern in Satzreihenfolge)
GROUP_NAMES = {
    "bohren": "Bohren", "gewinde": "Gewinde", "fraesen": "Taschen, Zapfen, Nuten, Planen",
    "umrechnung": "Koordinaten-Umrechnung", "kontur": "Konturbearbeitung", "kt": "Konturtaschen",
    "muster": "Punktemuster", "sonder": "Sonderzyklen",
}

CYCLES: dict[int, tuple[str, str, tuple[int, ...]]] = {
    8: ("SPIEGELN", "umrechnung", ()),
    9: ("VERWEILZEIT", "sonder", ()),
    10: ("DREHUNG", "umrechnung", ()),
    11: ("MASSFAKTOR", "umrechnung", ()),
    12: ("PGM CALL", "sonder", ()),
    13: ("ORIENTIERUNG", "sonder", ()),
    14: ("KONTUR", "kontur", ()),
    20: ("KONTURDATEN", "kontur", (1, 2, 3, 4, 5, 6, 7, 8, 9)),
    21: ("VORBOHREN", "kontur", (10, 11, 13)),
    22: ("RAEUMEN", "kontur", (10, 11, 12, 18, 19, 208, 401, 404)),
    23: ("BODEN SCHLICHTEN", "kontur", (11, 12, 208)),
    24: ("SEITE SCHLICHTEN", "kontur", (9, 10, 11, 12, 14, 438)),
    25: ("KONTURZUG", "kontur", (1, 3, 5, 7, 10, 11, 12, 15, 18, 446, 447, 448)),
    26: ("MASSFAKTOR ACHSWEISE", "umrechnung", ()),
    32: ("TOLERANZ", "sonder", ()),
    200: ("BOHREN", "bohren", (200, 201, 206, 202, 210, 203, 204, 211, 395)),
    201: ("REIBEN", "bohren", (200, 201, 206, 211, 208, 203, 204)),
    202: ("AUSDREHEN", "bohren", (200, 201, 206, 211, 208, 203, 204, 214, 336)),
    203: ("BOHREN MIT ABNAHME", "bohren", (200, 201, 206, 202, 210, 203, 204, 212, 213, 205, 211, 208, 256, 395)),
    204: ("SENKEN VON UNTEN", "bohren", (200, 249, 250, 251, 252, 253, 254, 255, 203, 204, 214, 336)),
    205: ("TIEFBOHREN", "bohren", (200, 201, 206, 202, 203, 204, 212, 205, 258, 259, 257, 256, 211, 379, 253, 208,
                                   395, 373)),
    206: ("GEWINDEBOHREN", "gewinde", (200, 201, 206, 211, 203, 204)),
    207: ("GEWINDEBOHREN STARR", "gewinde", (200, 201, 239, 203, 204)),
    208: ("BOHRUNG FRAESEN", "bohren", (200, 201, 206, 334, 203, 204, 335, 342, 351, 370)),
    209: ("GEWINDEBOHREN SPANBRUCH", "gewinde", (200, 201, 239, 203, 204, 257, 256, 336, 403)),
    220: ("PUNKTE AUF KREIS", "muster", (216, 217, 244, 245, 246, 247, 241, 200, 203, 204, 301, 365)),
    221: ("PUNKTE AUF RASTER", "muster", (225, 226, 237, 238, 242, 243, 224, 200, 203, 204, 301)),
    225: ("GRAVIEREN", "sonder", (500, 200, 201, 202, 203, 204, 206, 207, 367, 374, 513, 514, 515, 516, 517, 574)),
    232: ("PLANEN", "fraesen", (389, 225, 226, 227, 386, 218, 219, 202, 369, 370, 207, 385, 253, 200, 357, 204)),
    233: ("PLANEN MIT WAENDEN", "fraesen", (215, 389, 350, 218, 219, 227, 386, 369, 202, 370, 207, 385, 253, 357, 200,
                                           204, 347, 348, 349, 220, 368, 338, 367)),
    240: ("ZENTRIEREN", "bohren", (200, 343, 201, 344, 206, 211, 203, 204, 342, 253)),
    241: ("TIEFBOHREN EINSCHNEIDIG", "bohren", (200, 201, 206, 211, 203, 204, 379, 253, 208, 426, 427, 428, 429, 430,
                                                435, 401, 202, 212, 205)),
    247: ("BEZUGSPUNKT", "umrechnung", (339,)),
    251: ("RECHTECKTASCHE", "fraesen", (215, 218, 219, 220, 368, 224, 367, 207, 351, 201, 202, 369, 206, 338, 200,
                                        203, 204, 370, 366, 385, 439)),
    252: ("KREISTASCHE", "fraesen", (215, 223, 368, 207, 351, 201, 202, 369, 206, 338, 200, 203, 204, 370, 366, 385,
                                     439)),
    253: ("NUT", "fraesen", (215, 218, 219, 368, 374, 367, 207, 351, 201, 202, 369, 206, 338, 200, 203, 204, 366, 385,
                             439)),
    254: ("BOGENNUT", "fraesen", (215, 219, 368, 375, 367, 216, 217, 376, 248, 378, 377, 207, 351, 201, 202, 369, 206,
                                  338, 200, 203, 204, 366, 385, 439)),
    256: ("RECHTECKZAPFEN", "fraesen", (218, 424, 219, 425, 220, 368, 224, 367, 207, 351, 201, 202, 206, 200, 203, 204,
                                        370, 437, 215, 369, 338, 385)),
    257: ("KREISZAPFEN", "fraesen", (223, 222, 368, 207, 351, 201, 202, 206, 200, 203, 204, 370, 376, 215, 369, 338,
                                     385)),
    258: ("VIELECKZAPFEN", "fraesen", (573, 571, 222, 572, 224, 220, 368, 207, 351, 201, 202, 206, 200, 203, 204, 370,
                                       215, 369, 338, 385)),
    262: ("GEWINDEFRAESEN", "gewinde", (335, 239, 201, 355, 253, 351, 200, 203, 204, 207, 512)),
    263: ("GEWINDE MIT SENKUNG", "gewinde", (335, 239, 201, 356, 253, 351, 200, 357, 358, 359, 203, 204, 254, 207,
                                            512)),
    264: ("GEWINDE MIT BOHREN", "gewinde", (335, 239, 201, 356, 253, 351, 202, 258, 257, 256, 358, 359, 200, 203, 204,
                                           206, 207, 512)),
    265: ("GEWINDE HELIX", "gewinde", (335, 239, 201, 253, 358, 359, 360, 200, 203, 204, 254, 207)),
    267: ("AUSSENGEWINDE", "gewinde", (335, 239, 201, 355, 253, 351, 200, 358, 359, 203, 204, 254, 207, 512)),
    270: ("KONTURZUG AN/AB", "kontur", (390, 391, 392, 393, 394)),
    271: ("KT DATEN", "kt", (203, 201, 368, 369, 260, 578, 569)),
    272: ("KT RAEUMEN", "kt", (202, 370, 207, 568, 253, 200, 438, 577, 351, 576, 579, 575)),
    273: ("KT BODEN SCHLICHTEN", "kt", (370, 385, 568, 253, 200, 438, 595, 577)),
    274: ("KT SEITE SCHLICHTEN", "kt", (338, 385, 253, 200, 14, 438, 351)),
    275: ("KONTURNUT TROCHOIDAL", "kontur", (200, 201, 202, 203, 204, 206, 207, 215, 219, 338, 351, 366, 368, 369, 385,
                                            436, 439)),
    277: ("KT FASE", "kt", (353, 359, 207, 253, 200, 438, 351, 354)),
    1271: ("KT RECHTECK", "kt", (650, 218, 219, 660, 220, 367, 224, 203, 201, 368, 369, 260, 578)),
    1272: ("KT KREIS", "kt", (650, 223, 367, 203, 201, 368, 369, 260, 578)),
    1273: ("KT NUT/STEG", "kt", (650, 219, 218, 367, 224, 203, 201, 368, 369, 260, 578)),
    1278: ("KT VIELECK", "kt", (650, 573, 571, 572, 660, 220, 224, 203, 201, 368, 369, 260, 578)),
    1281: ("KT BEGRENZUNG RECHTECK", "kt", (651, 652, 654, 655, 656)),
    1282: ("KT BEGRENZUNG KREIS", "kt", (653, 654, 655, 656)),
}


def qdef(cycle: int, q: int) -> QDef:
    base = Q[q]
    o = OVERRIDE.get((cycle, q))
    return replace(base, **o) if o else base
