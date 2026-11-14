"""Seite "Maschine" für die Slayer 1000 (Nachbau des alten Axis-Panels ohne Easy Probe).

HAL-Pins: cyclo.maschine.<name> – verbunden in cyclo_postgui.hal (eingetragen in Mikron.ini).
"""

TITLE = "Maschine"

RED = "#d23b2f"


def build(page):
    top = page.row()

    # --- Kinematik (switchkins): an dieser Maschine schaltet M429 TCP ein, M428 aus
    k = top.group("Kinematik")
    k.state("Aktiv", {"kins-0": "TCP ein", "kins-1": "TCP aus", "kins-2": "Benutzer"})
    r = k.row()
    r.button(None, "TCP ein (M429)", mdi="M429")
    r.button(None, "TCP aus (M428)", mdi="M428")
    k.number("pivot-len", "Drehpunkt (Pivot + Werkzeuglänge)", fmt="{:.3f}", unit="mm")

    # --- Gelenkwerte
    j = top.group("Gelenke (Maschinenkoordinaten)")
    for i, (axis, unit) in enumerate((("X", "mm"), ("Y", "mm"), ("Z", "mm"), ("B", "°"), ("C", "°"))):
        j.number(f"joint{i}", axis, fmt="{:+.4f}", unit=unit)

    # --- Maschinenzustand
    m = page.group("Maschine", columns=2)
    m.led("druckluft-6bar", "Druckluft 6 bar i. O.", off_color=RED)
    m.led("druckluft-4bar", "Druckluft 4 bar i. O.", off_color=RED)
    m.led("zentralschmierung", "Druck Zentralschmierung i. O.", off_color=RED)
    m.led("kuehlung-durchfluss", "Kühlung Durchfluss i. O.", off_color=RED)
    m.led("alarm-4-achse", "4. Achse (H220) Alarm", off_color=RED)
    m.led("spindel-at-speed", "Spindel auf Drehzahl")

    # --- Messtaster
    t = page.group("Messtaster")
    row = t.row()
    row.toggle("taster-ein", "Taster ein")
    row.stretch()
    g = t.group("Zustand", columns=2)
    g.led("taster-aktiv", "Taster versorgt")
    g.led("taster-signal", "Tastsignal (ausgelenkt)", on_color=RED, off_color="#2e9a47")
    g.led("taster-messung", "Messung")
    g.led("taster-batterie", "Batterie")
    g.led("taster-fehler", "Fehler", off_color=RED)
    g.led("spindel-gesperrt", "Spindel gesperrt (Taster eingewechselt)", on_color=RED, off_color="#9aa1a8")

    # --- Werkzeugdaten
    w = page.group("Werkzeugdaten")
    w.button(None, "Zoller-XML laden (M100)", mdi="M100",
             confirm="Werkzeugdaten aus der Zoller-XML in die Werkzeugtabelle übernehmen?")
    w.label("Nach dem Import die Werkzeugtabelle neu laden.", color="gray")
