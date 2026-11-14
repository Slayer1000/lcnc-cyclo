#!/usr/bin/env python3
"""vismach-3D-Modell aus einer LCNC-Cyclo-Maschinenbeschreibung (cyclo/cyclo/machines).

Aufruf in der HAL:  loadusr -Wn cyclo-machine-gui <pfad>/cyclo_vismach.py <modell>
Pins: cyclo-machine-gui.joint-x/-y/-z/-b, .tool-length, .tool-radius
Dieselbe Beschreibung nutzt die LCNC-Cyclo-Oberfläche (Maschinenansicht, Kollisionsprüfung).
"""
import os
import sys

from vismach import (AsciiSTL, Box, Capture, Collection, Color, CylinderX, CylinderY, CylinderZ, HalRotate,
                     HalTranslate, Hud, Translate, main)
import hal

here = os.path.dirname(os.path.abspath(__file__))
for base in (os.environ.get("EMC2_HOME", ""), os.path.join(here, "..", ".."), os.path.join(here, "..")):
    if os.path.isdir(os.path.join(base, "cyclo", "cyclo")):
        sys.path.insert(0, os.path.join(base, "cyclo"))
        break
from cyclo.machines import MACHINES  # noqa: E402

model = sys.argv[1] if len(sys.argv) > 1 else "xyzb"
m = MACHINES[model]()
c = hal.component("cyclo-machine-gui")
for pin in ("joint-x", "joint-y", "joint-z", "joint-b", "tool-length", "tool-radius"):
    c.newpin(pin, hal.Type.REAL, hal.Dir.IN)
c.ready()


def mesh_lines(tri):
    out = []
    for t in tri:
        out.append("facet normal 0 0 0")
        out += [f"vertex {v[0]:.3f} {v[1]:.3f} {v[2]:.3f}" for v in t]
    return out


def shape(p):
    d = p.dims
    if p.shape == "mesh":
        s = AsciiSTL(data=mesh_lines(p.mesh(coarse=False)))
    elif p.shape == "box":
        s = Box(*d)
    elif p.shape == "cyl_z":
        s = CylinderZ(*d)
    elif p.shape == "cyl_y":
        s = Translate([CylinderY(d[0], d[1], d[2], d[1])], *p.origin)
    else:
        s = Translate([CylinderX(d[0], d[1], d[2], d[1])], *p.origin)
    return Color(list(p.color) + [0], [s])


links = {k: [shape(p) for p in m.parts if p.link == k] for k in ("base", "y", "x", "z", "b")}

# Werkstück-Bezug: Kreuz in der Tischmitte
work = Capture()
tx, ty = m.table_center
table_marks = Collection([work,
                          Color([1, 1, 1, 0], [Box(tx - 60, ty - 1, m.table_top, tx + 60, ty + 1, m.table_top + 1)]),
                          Color([1, 1, 1, 0], [Box(tx - 1, ty - 60, m.table_top, tx + 1, ty + 60, m.table_top + 1)])])
xtable = HalTranslate([Collection(links["x"] + [table_marks])], c, "joint-x", -1, 0, 0)
ysaddle = HalTranslate([Collection(links["y"] + [xtable])], c, "joint-y", 0, -1, 0)

# Werkzeug: Länge aus der Werkzeugkorrektur
tooltip = Capture()
tool = HalTranslate([tooltip], c, "tool-length", 0, 0, -1)
toolbody = Color([0.85, 0.15, 0.1, 0], [CylinderZ(0, 5, -80, 5)])
head = Collection(links["b"] + [toolbody, tool])
# um die Pivot-Achse (parallel Y) schwenken; Kinematik: Spitze bei +L*sin(B)
head = Translate([head], 0, 0, -m.pivot_length)
head = HalRotate([head], c, "joint-b", -m.b_direction, 0, 1, 0)
head = Translate([head], 0, 0, m.pivot_length)
zslide = HalTranslate([Collection(links["z"] + [head])], c, "joint-z", 0, 0, 1)

model3d = Collection([Collection(links["base"]), ysaddle, zslide])
hud = Hud()
hud.show(m.name)
main(model3d, tooltip, work, size=max(2200, int(m.view_size)), hud=hud, lat=-65, lon=-35)
