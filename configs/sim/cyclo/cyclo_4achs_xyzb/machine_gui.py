#!/usr/bin/env python3
"""vismach-Modell der LCNC-Cyclo-4-Achs-Maschine (XYZ + B-Schwenkkopf).

Die Geometrie kommt aus cyclo/cyclo/machines (dieselbe Beschreibung nutzt die
LCNC-Cyclo-Oberfläche für Maschinenansicht und Kollisionsprüfung).
"""
import os
import sys

from vismach import (Box, Capture, Collection, Color, CylinderX, CylinderY, CylinderZ, HalRotate,
                     HalTranslate, Hud, Translate, main)
import hal

here = os.path.dirname(os.path.abspath(__file__))
for base in (os.environ.get("EMC2_HOME", ""), os.path.join(here, "..", "..", "..", "..")):
    if os.path.isdir(os.path.join(base, "cyclo", "cyclo")):
        sys.path.insert(0, os.path.join(base, "cyclo"))
        break
from cyclo.machines import xyzb_fahrstaender  # noqa: E402

m = xyzb_fahrstaender()
c = hal.component("cyclo-machine-gui")
for pin in ("joint-x", "joint-y", "joint-z", "joint-b", "tool-length", "tool-radius"):
    c.newpin(pin, hal.Type.REAL, hal.Dir.IN)
c.ready()


def shape(p):
    d = p.dims
    if p.shape == "box":
        s = Box(*d)
    elif p.shape == "cyl_z":
        s = CylinderZ(*d)
    elif p.shape == "cyl_y":
        s = Translate([CylinderY(d[0], d[1], d[2], d[1])], *p.origin)
    else:
        s = Translate([CylinderX(d[0], d[1], d[2], d[1])], *p.origin)
    return Color(list(p.color) + [0], [s])


links = {k: [shape(p) for p in m.parts if p.link == k] for k in ("base", "y", "x", "z", "b")}

# Werkstück-Bezug auf der Tischmitte
work = Capture()
table_marks = Collection([work,
                          Color([1, 1, 1, 0], [Box(-60, -1, m.table_top, 60, 1, m.table_top + 1)]),
                          Color([1, 1, 1, 0], [Box(-1, -60, m.table_top, 1, 60, m.table_top + 1)])])
xtable = HalTranslate([Collection(links["x"] + [table_marks])], c, "joint-x", -1, 0, 0)
ysaddle = HalTranslate([Collection(links["y"] + [xtable])], c, "joint-y", 0, -1, 0)

# Werkzeug: Länge aus der Werkzeugkorrektur
tooltip = Capture()
tool = HalTranslate([tooltip], c, "tool-length", 0, 0, -1)
toolbody = Color([0.85, 0.15, 0.1, 0], [CylinderZ(0, 5, -80, 5)])
head = Collection(links["b"] + [toolbody, tool])
# um die Pivot-Achse (parallel Y) schwenken
head = Translate([head], 0, 0, -m.pivot_length)
# Kinematik: Spitze bei +L*sin(B) -> Drehung um +Y mit negativem Vorzeichen
head = HalRotate([head], c, "joint-b", -m.b_direction, 0, 1, 0)
head = Translate([head], 0, 0, m.pivot_length)
zslide = HalTranslate([Collection(links["z"] + [head])], c, "joint-z", 0, 0, 1)

model = Collection([Collection(links["base"]), ysaddle, zslide])
hud = Hud()
hud.show("LCNC-Cyclo XYZ+B")
main(model, tooltip, work, size=2200, hud=hud, lat=-65, lon=-35)
