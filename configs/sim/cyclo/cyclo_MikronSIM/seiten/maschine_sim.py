"""Beispielseite für die Simulation der Mikron VCE 1000 (Vorlage für eigene Seiten).

Pins: cyclo.maschine_sim.<name>, verbunden in cyclo_postgui.hal.
Die Seite der echten Maschine liegt unter maschinen/Mikron/seiten/maschine.py.
"""

TITLE = "Maschine"


def build(page):
    top = page.row()
    k = top.group("Kinematik")
    # xyzbh-kins (sparm=identityfirst): Typ 0 = Achsen direkt, Typ 1 = TCP; M428 = TCP ein, M429 = TCP aus
    k.state("Aktiv", {"kins-0": "TCP aus", "kins-1": "TCP ein"})
    r = k.row()
    r.button(None, "TCP ein (M428)", mdi="M428")
    r.button(None, "TCP aus (M429)", mdi="M429")

    j = top.group("Gelenke")
    for i, (axis, unit) in enumerate((("X", "mm"), ("Y", "mm"), ("Z", "mm"), ("B", "°"))):
        j.number(f"joint{i}", axis, fmt="{:+.4f}", unit=unit)

    m = page.group("Zustand", columns=2)
    m.led("maschine-an", "Maschine eingeschaltet")
    m.led("spindel-an", "Spindel läuft")
    m.led("kuehlmittel", "Kühlmittel ein")
    m.led("werkzeugwechsel", "Werkzeugwechsel angefordert")

    t = page.group("Testausgang")
    row = t.row()
    row.toggle("test-aus", "Testausgang")
    row.led("test-rueck", "Rückmeldung (über HAL zurückverbunden)")
