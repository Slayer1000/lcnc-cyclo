"""Zyklus-Registry.

Jeder Heidenhain-Zyklus wird hier mit Nummer, Name und Parameterliste beschrieben.
Aus diesen Daten baut die Oberfläche später die Eingabeformulare (wie
"NC-Funktion einfügen" an der TNC7) und der Übersetzer erzeugt den G-Code.

Zwei Umsetzungsarten (siehe ARCHITEKTUR.md):
  * "ngc":    Zyklus ist ein LinuxCNC-O-Wort-Unterprogramm in tnc/ngc/tnc_cyclNNN.ngc.
              Der Übersetzer erzeugt nur den Aufruf; Q-Parameter bleiben zur Laufzeit
              auswertbar.  -> Bohr-, Gewinde-, Taschen-, Zapfen-Zyklen.
  * "python": Bahn wird beim Übersetzen in Python berechnet (z. B. SL-/OCM-Zyklen
              mit Konturversatz).  -> Zyklen 20-24, 270-27x.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class CycleParam:
    q: int
    label: str  # Kurzname wie im NC-Satz-Kommentar, z. B. "SICHERHEITS-ABST."
    prompt: str  # Dialogtext, z. B. "Sicherheits-Abstand?"
    default: float = 0.0


@dataclass
class Cycle:
    number: int
    name: str
    group: str
    params: list[CycleParam] = field(default_factory=list)
    call_active: bool = True  # False = DEF-aktiv (wirkt ab Definition)
    impl: str | None = None  # "ngc" | "python" | None (noch nicht umgesetzt)
    iso: str = ""

    def param(self, q: int) -> CycleParam | None:
        return next((p for p in self.params if p.q == q), None)

    def template(self) -> str:
        """Klartext-Vorlage für "NC-Funktion einfügen"."""
        lines = [f"CYCL DEF {self.number} {self.name} ~"]
        for i, p in enumerate(self.params):
            tail = " ~" if i < len(self.params) - 1 else ""
            lines.append(f"  Q{p.q}={p.default:+g} ;{p.label}{tail}")
        return "\n".join(lines)


REGISTRY: dict[int, Cycle] = {}


def register(c: Cycle) -> Cycle:
    REGISTRY[c.number] = c
    return c


P = CycleParam

# --- Bohren -------------------------------------------------------------------
register(Cycle(200, "BOHREN", "Bohren / Gewinde", iso="G200", impl="ngc", params=[
    P(200, "SICHERHEITS-ABST.", "Sicherheits-Abstand?", 2),
    P(201, "TIEFE", "Tiefe?", -20),
    P(206, "VORSCHUB TIEFENZ.", "Vorschub Tiefenzustellung?", 150),
    P(202, "ZUSTELL-TIEFE", "Zustell-Tiefe?", 5),
    P(210, "VERWEILZEIT OBEN", "Verweilzeit oben?", 0),
    P(203, "KOOR. OBERFLAECHE", "Koord. Werkstück-Oberfläche?", 0),
    P(204, "2. SICHERHEITS-ABST.", "2. Sicherheits-Abstand?", 50),
    P(211, "VERWEILZEIT UNTEN", "Verweilzeit unten?", 0),
    P(395, "BEZUG TIEFE", "Bezug auf Durchmesser (0/1)?", 0),
]))

# --- SL-Zyklen (Konturtaschen) ------------------------------------------------
register(Cycle(14, "KONTUR", "SL-Zyklen", call_active=False, iso="G37", impl="python"))
register(Cycle(20, "KONTUR-DATEN", "SL-Zyklen", call_active=False, iso="G120", impl="python", params=[
    P(1, "FRAESTIEFE", "Frästiefe?", -20),
    P(2, "BAHN-UEBERLAPPUNG", "Bahn-Überlappung Faktor?", 1),
    P(3, "AUFMASS SEITE", "Schlichtaufmaß Seite?", 0.2),
    P(4, "AUFMASS TIEFE", "Schlichtaufmaß Tiefe?", 0.1),
    P(5, "KOOR. OBERFLAECHE", "Koord. Werkstück-Oberfläche?", 0),
    P(6, "SICHERHEITS-ABST.", "Sicherheits-Abstand?", 2),
    P(7, "SICHERE HOEHE", "Sichere Höhe?", 50),
    P(8, "RUNDUNGSRADIUS", "Innen-Rundungsradius?", 0.1),
    P(9, "DREHSINN", "Drehsinn? Uhrzeigersinn = -1", 1),
]))
register(Cycle(21, "VORBOHREN", "SL-Zyklen", iso="G121", params=[
    P(10, "ZUSTELL-TIEFE", "Zustell-Tiefe?", -5),
    P(11, "VORSCHUB TIEFENZ.", "Vorschub Tiefenzustellung?", 150),
    P(13, "AUSRAEUM-WERKZEUG", "Ausräum-Werkzeug Nummer/Name?", 0),
]))
register(Cycle(22, "AUSRAEUMEN", "SL-Zyklen", iso="G122", params=[
    P(10, "ZUSTELL-TIEFE", "Zustell-Tiefe?", -5),
    P(11, "VORSCHUB TIEFENZ.", "Vorschub Tiefenzustellung?", 150),
    P(12, "VORSCHUB RAEUMEN", "Vorschub ausräumen?", 500),
    P(18, "VORRAEUM-WERKZEUG", "Vorräum-Werkzeug?", 0),
    P(19, "VORSCHUB PENDELN", "Vorschub pendeln?", 200),
    P(208, "VORSCHUB RUECKZUG", "Vorschub Rückzug?", 99999),
    P(401, "VORSCHUBFAKTOR", "Vorschubfaktor in %?", 100),
    P(404, "NACHRAEUMSTRATEGIE", "Nachräumstrategie (0/1)?", 0),
]))
register(Cycle(23, "SCHLICHTEN TIEFE", "SL-Zyklen", iso="G123", params=[
    P(11, "VORSCHUB TIEFENZ.", "Vorschub Tiefenzustellung?", 100),
    P(12, "VORSCHUB RAEUMEN", "Vorschub ausräumen?", 200),
    P(208, "VORSCHUB RUECKZUG", "Vorschub Rückzug?", 99999),
]))
register(Cycle(24, "SCHLICHTEN SEITE", "SL-Zyklen", iso="G124", params=[
    P(9, "DREHSINN", "Drehsinn? Uhrzeigersinn = -1", 1),
    P(10, "ZUSTELL-TIEFE", "Zustell-Tiefe?", -5),
    P(11, "VORSCHUB TIEFENZ.", "Vorschub Tiefenzustellung?", 100),
    P(12, "VORSCHUB RAEUMEN", "Vorschub ausräumen?", 350),
    P(14, "AUFMASS SEITE", "Schlichtaufmaß Seite?", 0),
]))
