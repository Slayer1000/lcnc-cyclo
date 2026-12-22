"""Hilfsbilder für Zyklusparameter (eigene Zeichnungen, SVG).

Das Bild zeigt die Bearbeitung schematisch; der Parameter, der gerade
bearbeitet wird, ist farbig hervorgehoben. Die Bilder sind nach Zyklusfamilien
gruppiert (Bohren, Taschen, Zapfen, Nut, Planen, Muster, Kontur ...).

Reines Python ohne Qt, damit die Bilder auch in Tests/Dokumentation erzeugt werden können.
"""

from __future__ import annotations

from ..i18n import _t

import math

W, H = 420, 300
HL = "#e8730c"  # Hervorhebung
DIM = "#2b5d9b"  # Maßlinien
MAT = "#c9ced6"  # Werkstoff
MAT_EDGE = "#6b737b"
TOOL = "#8d96a0"
BG = "#ffffff"


class Svg:
    def __init__(self, hl: set[int]):
        self.hl = hl
        self.parts: list[str] = []

    def add(self, s: str):
        self.parts.append(s)

    def c(self, qs) -> tuple[str, float, str]:
        """Farbe, Strichstärke, Schriftgewicht für Parameter qs."""
        qs = {qs} if isinstance(qs, int) else set(qs or ())
        on = bool(qs & self.hl)
        return (HL, 2.6, "bold") if on else (DIM, 1.2, "normal")

    # Grundelemente ------------------------------------------------------
    def line(self, x1, y1, x2, y2, col="#333", w=1.2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add('<line x1="{0:.1f}" y1="{1:.1f}" x2="{2:.1f}" y2="{3:.1f}" stroke="{4}" stroke-width="{5}"{6}/>'.format(x1, y1, x2, y2, col, w, d))

    def rect(self, x, y, w, h, fill=MAT, stroke=MAT_EDGE, sw=1.2, rx=0, extra=""):
        self.add('<rect x="{0:.1f}" y="{1:.1f}" width="{2:.1f}" height="{3:.1f}" rx="{4}" fill="{5}" stroke="{6}" stroke-width="{7}" {8}/>'.format(x, y, w, h, rx, fill, stroke, sw, extra))

    def path(self, d, fill="none", stroke="#333", sw=1.2, dash=None):
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        self.add('<path d="{0}" fill="{1}" stroke="{2}" stroke-width="{3}"{4}/>'.format(d, fill, stroke, sw, ds))

    def circle(self, cx, cy, r, fill="none", stroke="#333", sw=1.2, dash=None):
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        self.add('<circle cx="{0:.1f}" cy="{1:.1f}" r="{2:.1f}" fill="{3}" stroke="{4}" stroke-width="{5}"{6}/>'.format(cx, cy, r, fill, stroke, sw, ds))

    def text(self, x, y, s, col="#333", size=12, weight="normal", anchor="middle"):
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" fill="{col}" font-size="{size}" font-weight="{weight}" '
                 f'font-family="DejaVu Sans" text-anchor="{anchor}">{s}</text>')

    def arrowhead(self, x, y, ang, col, size=7):
        a1, a2 = ang + math.radians(155), ang - math.radians(155)
        self.add('<polygon points="{0:.1f},{1:.1f} {2:.1f},{3:.1f} {4:.1f},{5:.1f}" fill="{6}"/>'.format(x, y, x + size * math.cos(a1), y + size * math.sin(a1), x + size * math.cos(a2), y + size * math.sin(a2), col))

    # Maße ---------------------------------------------------------------
    def dim(self, x1, y1, x2, y2, label, q, both=True, lx=None, ly=None, anchor="middle"):
        col, w, fw = self.c(q)
        self.line(x1, y1, x2, y2, col, w)
        ang = math.atan2(y2 - y1, x2 - x1)
        self.arrowhead(x2, y2, ang, col)
        if both:
            self.arrowhead(x1, y1, ang + math.pi, col)
        mx = (x1 + x2) / 2 if lx is None else lx
        my = (y1 + y2) / 2 if ly is None else ly
        self.text(mx, my, label, col, 12 if fw == "normal" else 13, fw, anchor)

    def vdim(self, x, y1, y2, label, q, side="r"):
        col, w, _ = self.c(q)
        self.dim(x, y1, x, y2, label, q, lx=x + (6 if side == "r" else -6), ly=(y1 + y2) / 2 + 4,
                 anchor="start" if side == "r" else "end")

    def hdim(self, x1, x2, y, label, q):
        self.dim(x1, y, x2, y, label, q, ly=y - 5)

    def leader(self, x, y, tx, ty, label, q, anchor="start"):
        col, w, fw = self.c(q)
        self.line(x, y, tx, ty, col, w)
        self.circle(x, y, 2.5, fill=col, stroke=col)
        self.text(tx + (3 if anchor == "start" else -3), ty + 4, label, col, 12 if fw == "normal" else 13, fw, anchor)

    def feed_arrow(self, x, y1, y2, label, q):
        col, w, fw = self.c(q)
        self.line(x, y1, x, y2, col, w + 0.6)
        self.arrowhead(x, y2, math.atan2(y2 - y1, 0), col, 9)
        self.text(x + 6, (y1 + y2) / 2 + 4, label, col, 12, fw, "start")

    def clock(self, x, y, label, q):
        col, w, fw = self.c(q)
        self.circle(x, y, 8, stroke=col, sw=w)
        self.line(x, y, x, y - 5, col, w)
        self.line(x, y, x + 4, y, col, w)
        self.text(x + 12, y + 4, label, col, 12, fw, "start")

    def hatch_defs(self):
        pass  # Qt-SVG (Tiny) kennt keine Muster -> flächige Werkstofffarbe

    def material(self, d):
        self.path(d, fill=MAT, stroke=MAT_EDGE, sw=1.4)

    def svg(self, title="") -> str:
        t = f'<text x="8" y="16" font-size="11" fill="#6b737b" font-family="DejaVu Sans">{title}</text>' if title else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
                f'<rect width="{W}" height="{H}" fill="{BG}"/>' + "".join(self.parts) + t + "</svg>")


# --------------------------------------------------------------------------- Schnittbilder
def _side_view(s: Svg, x0, x1, top, bottom, hole_l, hole_r, depth_y, label_x, *, tool=True, pocket=False,
               floor_allow=None, step_y=None, stud=False, q203_inside=False):
    """Seitlicher Schnitt: Oberfläche (Q203), Tiefe (Q201), Sicherheitsabstände (Q200/Q204)."""
    if stud:
        d = (f"M{x0},{bottom} L{x0},{depth_y} L{hole_l},{depth_y} L{hole_l},{top} L{hole_r},{top} "
             f"L{hole_r},{depth_y} L{x1},{depth_y} L{x1},{bottom} Z")
    else:
        d = (f"M{x0},{bottom} L{x0},{top} L{hole_l},{top} L{hole_l},{depth_y} L{hole_r},{depth_y} "
             f"L{hole_r},{top} L{x1},{top} L{x1},{bottom} Z")
    s.material(d)
    # Oberfläche Q203
    col, w, fw = s.c(203)
    if q203_inside:
        s.text(x0 + 3, top - 4, "Q203", col, 12, fw, "start")
    else:
        s.line(x0 - 18, top, x0, top, col, w, "4,3")
        s.text(x0 - 20, top + 4, "Q203", col, 12, fw, "end")
        s.text(x0 - 20, top + 16, "Z", "#888", 10, "normal", "end")
    # Sicherheitsabstände
    safe = top - 26
    sec = top - 70
    s.line(hole_l - 10, safe, x1 + 10, safe, "#999", 1, "3,3")
    s.line(hole_l - 10, sec, x1 + 10, sec, "#999", 1, "3,3")
    s.vdim(label_x, top, safe, "Q200", 200)
    s.vdim(label_x + 48, top, sec, "Q204", 204)
    s.vdim(label_x, top, depth_y, "Q201", 201)
    if step_y is not None:
        s.vdim(hole_l - 12, top, step_y, "Q202", 202, side="l")
    if floor_allow is not None:
        col, w, fw = s.c(floor_allow)
        y = depth_y - 7 if not stud else depth_y - 7
        s.line(hole_l + 2, y, hole_r - 2, y, col, w, "4,3")
        s.text((hole_l + hole_r) / 2, y - 4, f"Q{floor_allow}", col, 11, fw)
    return safe, sec


def _tool(s: Svg, cx, tip_y, r, length=90, drill=True):
    if drill:
        s.path(f"M{cx - r},{tip_y - length} L{cx - r},{tip_y - r * 0.6} L{cx},{tip_y} L{cx + r},{tip_y - r * 0.6} "
               f"L{cx + r},{tip_y - length}", fill=TOOL, stroke="#555")
    else:
        s.rect(cx - r, tip_y - length, 2 * r, length, fill=TOOL, stroke="#555")
    s.line(cx, tip_y - length - 8, cx, tip_y + 6, "#555", 0.8, "6,2,1,2")


# --------------------------------------------------------------------------- Familien
def drill(hl: set[int], num: int) -> str:
    s = Svg(hl)
    s.hatch_defs()
    top, bottom, depth = 140, 280, 245
    hl_, hr_ = 190, 226
    safe, sec = _side_view(s, 60, 360, top, bottom, hl_, hr_, depth, 240, step_y=180)
    _tool(s, (hl_ + hr_) / 2, 196, 16, 100)
    s.feed_arrow(160, 90, 130, "Q206", 206)
    col, w, fw = s.c(208)
    s.line(110, 130, 110, 90, col, w + 0.6)
    s.arrowhead(110, 90, -math.pi / 2, col, 9)
    s.text(104, 114, "Q208", col, 12, fw, "end")
    s.clock(330, safe - 2, "Q210", 210)
    s.clock(330, depth - 2, "Q211", 211)
    extra = {
        256: ("Q256", 110, 200, 110, 190), 257: ("Q257", 160, top, 160, 165),
        205: ("Q205", 132, 210, 132, 228), 212: ("Q212", 100, 220, 100, 235),
        379: ("Q379", 300, top, 300, 170), 258: ("Q258", 300, 200, 300, 208),
    }
    for q, (lab, x1, y1, x2, y2) in extra.items():
        if q in hl:
            s.dim(x1, y1, x2, y2, lab, q, lx=x1 - 4, ly=(y1 + y2) / 2 + 4, anchor="end")
    if 395 in hl:
        s.leader((hl_ + hr_) / 2, 196, 290, 215, _t("Q395 Bezug Spitze/Ø"), 395)
    if 343 in hl or 344 in hl or 342 in hl:
        s.hdim(hl_, hr_, top - 6, "Q344" if 344 in hl else "Q343", {343, 344, 342})
    if 336 in hl or 214 in hl:
        s.leader(hr_, 230, 300, 250, _t("Q336 / Q214 Freifahren"), {336, 214})
    if 239 in hl or 335 in hl:  # Gewinde
        s.hdim(hl_ - 4, hr_ + 4, top - 8, "Q335", 335)
        s.text(120, 268, _t("Q239 Steigung"), s.c(239)[0], 12, s.c(239)[2])
    return s.svg(_t('Zyklus {0}').format(num))


def _topview_frame(s: Svg, x0=10, y0=24, w=230, h=200):
    s.rect(x0, y0, w, h, fill="#f4f6f8", stroke="#c5cbd2")
    s.text(x0 + 6, y0 + 14, _t("Draufsicht"), "#888", 10, "normal", "start")


def rect_pocket(hl: set[int], num: int, stud=False) -> str:
    s = Svg(hl)
    s.hatch_defs()
    _topview_frame(s)
    cx, cy = 125, 128
    ang = -12 if 224 in hl else 0
    w, h, r = 150, 90, 14
    fill = "#ffffff" if not stud else MAT
    g = '<g transform="rotate({0} {1} {2})">'.format(ang, cx, cy)
    s.add(g)
    if stud:
        col, wid, _ = s.c({424, 425})
        s.rect(cx - w / 2 - 18, cy - h / 2 - 16, w + 36, h + 32, fill="none", stroke=col, sw=wid, extra='stroke-dasharray="5,3"')
    s.rect(cx - w / 2, cy - h / 2, w, h, fill=fill if stud else "#ffffff", stroke="#444", sw=1.6, rx=r)
    col, wid, _ = s.c(368)
    off = -7 if not stud else 7
    s.rect(cx - w / 2 - off, cy - h / 2 - off, w + 2 * off, h + 2 * off, fill="none", stroke=col, sw=wid, rx=max(r + off, 0),
           extra='stroke-dasharray="4,3"')
    s.add("</g>")
    s.hdim(cx - w / 2, cx + w / 2, cy + h / 2 + 22, "Q218", 218 if not stud else {218})
    s.vdim(cx + w / 2 + 14, cy - h / 2, cy + h / 2, "Q219", 219)
    s.leader(cx + w / 2 - 5, cy - h / 2 + 5, cx + w / 2 + 6, cy - h / 2 - 16, "Q220", 220)
    col, wid, fw = s.c(367)
    s.circle(cx, cy, 4, fill=col, stroke=col)
    s.text(cx, cy + 18, "Q367", col, 12, fw)
    if 224 in hl:
        s.path(f"M{cx + 60},{cy} A60,60 0 0,0 {cx + 60 * math.cos(math.radians(12))},{cy - 60 * math.sin(math.radians(12))}",
               stroke=HL, sw=2.4)
        s.text(cx + 72, cy - 6, "Q224", HL, 13, "bold", "start")
        s.line(cx, cy, cx + 70, cy, "#999", 1, "3,3")
    if stud and ({424, 425} & hl):
        s.text(cx, cy - h / 2 - 22, _t("Q424 / Q425 Rohteil"), HL, 12, "bold")
    _side_section(s, hl, stud=stud)
    return s.svg(_t('Zyklus {0}').format(num))


def _side_section(s: Svg, hl, stud=False):
    s.rect(250, 24, 165, 270, fill="#f4f6f8", stroke="#c5cbd2")
    s.text(256, 38, _t("Schnitt"), "#888", 10, "normal", "start")
    top, depth = 150, 230
    _side_view(s, 262, 410, top, 286, 300, 372, depth, 380, step_y=185 if not stud else None,
               floor_allow=369 if 369 in hl else None, stud=stud, tool=False, q203_inside=True)
    if 338 in hl:
        s.vdim(296, depth - 22, depth, "Q338", 338, side="l")
    s.feed_arrow(336, 60, 100, "Q206", 206)
    if 207 in hl or 385 in hl:
        col = HL
        s.text(336, 118, "Q207 / Q385", col, 12, "bold")
    if 351 in hl:
        s.text(336, 118, _t("Q351 Gleich-/Gegenlauf"), HL, 11, "bold")
    if 370 in hl:
        s.text(336, 118, _t("Q370 Überlappung"), HL, 11, "bold")
    if 366 in hl:
        s.path("M326,120 l6,6 l-6,6 l6,6 l-6,6", stroke=HL, sw=2.4)
        s.text(340, 140, "Q366", HL, 12, "bold", "start")


def circ_pocket(hl: set[int], num: int, stud=False) -> str:
    s = Svg(hl)
    s.hatch_defs()
    _topview_frame(s)
    cx, cy, r = 125, 124, 62
    if stud:
        col, wid, _ = s.c(222)
        s.circle(cx, cy, r + 22, stroke=col, sw=wid, dash="5,3")
        s.hdim(cx - r - 22, cx + r + 22, cy - r - 30, "Q222", 222)
    s.circle(cx, cy, r, fill=MAT if stud else "#ffffff", stroke="#444", sw=1.6)
    col, wid, _ = s.c(368)
    s.circle(cx, cy, r + (8 if stud else -8), stroke=col, sw=wid, dash="4,3")
    s.hdim(cx - r, cx + r, cy + r + 18, "Q223", 223)
    s.circle(cx, cy, 3, fill="#444")
    _side_section(s, hl, stud=stud)
    return s.svg(_t('Zyklus {0}').format(num))


def slot(hl: set[int], num: int) -> str:
    s = Svg(hl)
    s.hatch_defs()
    _topview_frame(s)
    cx, cy, L, Wd = 125, 124, 170, 46
    ang = -15 if 374 in hl else 0
    s.add('<g transform="rotate({0} {1} {2})">'.format(ang, cx, cy))
    s.rect(cx - L / 2, cy - Wd / 2, L, Wd, fill="#ffffff", stroke="#444", sw=1.6, rx=Wd / 2)
    s.add("</g>")
    s.hdim(cx - L / 2, cx + L / 2, cy + Wd / 2 + 26, "Q218", 218)
    s.vdim(cx + L / 2 + 10, cy - Wd / 2, cy + Wd / 2, "Q219", 219)
    col, wid, fw = s.c(367)
    s.circle(cx, cy, 4, fill=col, stroke=col)
    s.text(cx, cy - 10, "Q367", col, 12, fw)
    if 374 in hl:
        s.text(cx + 40, cy - 40, _t("Q374 Drehlage"), HL, 13, "bold")
    _side_section(s, hl)
    return s.svg(_t('Zyklus {0}').format(num))


def round_slot(hl: set[int], num: int) -> str:
    s = Svg(hl)
    s.hatch_defs()
    _topview_frame(s)
    cx, cy, R, wd = 70, 190, 130, 34
    a0, a1 = math.radians(15), math.radians(75)
    def p(rr, a):
        return cx + rr * math.cos(a), cy - rr * math.sin(a)
    o0, o1, i1, i0 = p(R + wd / 2, a0), p(R + wd / 2, a1), p(R - wd / 2, a1), p(R - wd / 2, a0)
    s.path(f"M{o0[0]:.1f},{o0[1]:.1f} A{R + wd / 2},{R + wd / 2} 0 0,0 {o1[0]:.1f},{o1[1]:.1f} "
           f"A{wd / 2},{wd / 2} 0 0,0 {i1[0]:.1f},{i1[1]:.1f} A{R - wd / 2},{R - wd / 2} 0 0,1 {i0[0]:.1f},{i0[1]:.1f} "
           f"A{wd / 2},{wd / 2} 0 0,0 {o0[0]:.1f},{o0[1]:.1f} Z", fill="#fff", stroke="#444", sw=1.6)
    col, wid, fw = s.c({216, 217})
    s.circle(cx, cy, 4, fill=col, stroke=col)
    s.text(cx + 6, cy + 16, "Q216/Q217", col, 11, fw, "start")
    pm = p(R, a0)
    s.dim(cx, cy, pm[0], pm[1], "Q375/2", 375, both=False, lx=(cx + pm[0]) / 2 + 30, ly=(cy + pm[1]) / 2 - 6)
    col, wid, fw = s.c(376)
    s.path(f"M{cx + 50},{cy} A50,50 0 0,0 {p(50, a0)[0]:.1f},{p(50, a0)[1]:.1f}", stroke=col, sw=wid)
    s.text(cx + 54, cy + 14, "Q376", col, 11, fw, "start")
    col, wid, fw = s.c(248)
    s.path(f"M{p(80, a0)[0]:.1f},{p(80, a0)[1]:.1f} A80,80 0 0,0 {p(80, a1)[0]:.1f},{p(80, a1)[1]:.1f}", stroke=col, sw=wid)
    s.text(p(86, 0.7)[0], p(86, 0.7)[1], "Q248", col, 11, fw, "start")
    m = p(R, a1)
    s.text(m[0] + 30, m[1] - 4, "Q219", s.c(219)[0], 12, s.c(219)[2], "start")
    _side_section(s, hl)
    return s.svg(_t('Zyklus {0}').format(num))


def polygon_stud(hl: set[int], num: int) -> str:
    s = Svg(hl)
    s.hatch_defs()
    _topview_frame(s)
    cx, cy, R = 125, 124, 70
    pts = " ".join(f"{cx + R * math.cos(math.radians(30 + 60 * i)):.1f},{cy - R * math.sin(math.radians(30 + 60 * i)):.1f}"
                   for i in range(6))
    col, wid, _ = s.c(222)
    s.circle(cx, cy, R + 20, stroke=col, sw=wid, dash="5,3")
    s.add('<polygon points="{0}" fill="{1}" stroke="#444" stroke-width="1.6"/>'.format(pts, MAT))
    col, wid, _ = s.c(571)
    s.circle(cx, cy, R, stroke=col, sw=wid, dash="2,3")
    s.dim(cx - R, cy + 6, cx + R, cy + 6, "Q571", 571, ly=cy + 22)
    s.text(cx, 40 + 6, _t("Q572 Ecken · Q573 In-/Umkreis"), s.c({572, 573})[0], 11, s.c({572, 573})[2])
    _side_section(s, hl, stud=True)
    return s.svg(_t('Zyklus {0}').format(num))


def face(hl: set[int], num: int) -> str:
    s = Svg(hl)
    s.hatch_defs()
    _topview_frame(s)
    x0, y0, w, h = 50, 60, 160, 120
    s.rect(x0, y0, w, h, fill=MAT, stroke="#444", sw=1.4)
    col, wid, _ = s.c(389)
    for i in range(5):
        y = y0 + 12 + i * 24
        s.line(x0 - 8, y, x0 + w + 8, y, col, wid, "6,3")
    col, wid, fw = s.c({225, 226})
    s.circle(x0, y0 + h, 5, fill=col, stroke=col)
    s.text(x0 - 4, y0 + h + 18, "Q225/Q226", col, 11, fw, "start")
    s.hdim(x0, x0 + w, y0 + h + 34, "Q218", 218)
    s.vdim(x0 + w + 16, y0, y0 + h, "Q219", 219)
    # Schnitt
    s.rect(250, 24, 165, 270, fill="#f4f6f8", stroke="#c5cbd2")
    s.text(256, 38, _t("Schnitt"), "#888", 10, "normal", "start")
    s.material("M262,286 L262,170 L410,170 L410,286 Z")
    s.rect(262, 150, 148, 20, fill="#e6e9ed", stroke=MAT_EDGE, extra='stroke-dasharray="4,3"')
    s.vdim(290, 150, 170, "Q227→Q386", {227, 386}, side="r")
    s.vdim(398, 150, 160, "Q202", 202)
    col, wid, fw = s.c(369)
    s.line(262, 165, 410, 165, col, wid, "4,3")
    s.text(336, 200, "Q369", col, 11, fw)
    s.vdim(380, 150, 120, "Q200", 200)
    s.feed_arrow(320, 70, 110, "Q207", 207)
    return s.svg(_t('Zyklus {0}').format(num))


def pattern_circle(hl: set[int], num: int) -> str:
    s = Svg(hl)
    _topview_frame(s, w=400, h=266)
    cx, cy, R = 200, 140, 80
    col, wid, fw = s.c(244)
    s.circle(cx, cy, R, stroke=col, sw=wid, dash="5,3")
    s.hdim(cx - R, cx + R, cy + R + 16, "Q244", 244)
    a0, a1, n = 20, 290, 7
    for i in range(n):
        a = math.radians(a0 + (a1 - a0) * i / (n - 1))
        x, y = cx + R * math.cos(a), cy - R * math.sin(a)
        s.circle(x, y, 7, fill="#fff", stroke="#444", sw=1.4)
    col, wid, fw = s.c({216, 217})
    s.circle(cx, cy, 4, fill=col, stroke=col)
    s.text(cx + 8, cy + 4, "Q216 / Q217", col, 12, fw, "start")
    s.line(cx, cy, cx + R + 20, cy, "#999", 1, "3,3")
    for q, ang, rr, lab in ((245, a0, 40, "Q245"), (246, a1, 60, "Q246")):
        col, wid, fw = s.c(q)
        a = math.radians(ang)
        large = 1 if ang > 180 else 0
        s.path(f"M{cx + rr},{cy} A{rr},{rr} 0 {large},0 {cx + rr * math.cos(a):.1f},{cy - rr * math.sin(a):.1f}",
               stroke=col, sw=wid)
        s.text(cx + (rr + 8) * math.cos(a / 2 if ang < 180 else math.radians(200)),
               cy - (rr + 8) * math.sin(a / 2 if ang < 180 else math.radians(200)), lab, col, 12, fw)
    col, wid, fw = s.c({247, 241})
    s.text(60, 270, _t("Q247 Winkelschritt · Q241 Anzahl"), col, 12, fw, "start")
    col, wid, fw = s.c({200, 203, 204, 301, 365})
    s.text(60, 254, _t("Q200/Q203/Q204 Höhen · Q301 Fahren auf sichere Höhe · Q365 Verfahrart"), col, 11, fw, "start")
    return s.svg(_t('Zyklus {0}').format(num))


def pattern_lines(hl: set[int], num: int) -> str:
    s = Svg(hl)
    _topview_frame(s, w=400, h=266)
    x0, y0, dx, dy, nx, ny = 70, 210, 60, 50, 5, 3
    for j in range(ny):
        for i in range(nx):
            s.circle(x0 + i * dx, y0 - j * dy, 7, fill="#fff", stroke="#444", sw=1.4)
    col, wid, fw = s.c({225, 226})
    s.circle(x0, y0, 4, fill=col, stroke=col)
    s.text(x0 - 56, y0 - 12, "Q225/Q226", col, 11, fw, "start")
    s.hdim(x0, x0 + dx, y0 + 30, "Q237", 237)
    s.vdim(x0 + (nx - 1) * dx + 22, y0, y0 - dy, "Q238", 238)
    col, wid, fw = s.c({242, 243})
    s.text(250, 60, _t("Q242 Spalten · Q243 Zeilen"), col, 12, fw)
    col, wid, fw = s.c(224)
    s.text(250, 78, _t("Q224 Drehlage"), col, 12, fw)
    return s.svg(_t('Zyklus {0}').format(num))


def contour(hl: set[int], num: int) -> str:
    s = Svg(hl)
    s.hatch_defs()
    _topview_frame(s)
    s.path("M40,190 L40,70 Q40,50 60,50 L170,50 L215,95 L215,190 Z", fill="#fff", stroke="#444", sw=1.6)
    s.circle(140, 130, 26, fill=MAT, stroke="#444", sw=1.4)
    s.text(140, 134, _t("Insel"), "#444", 10)
    col, wid, fw = s.c({3, 14, 368})
    s.path("M50,180 L50,72 Q50,60 62,60 L166,60 L205,99 L205,180 Z", stroke=col, sw=wid, dash="4,3")
    s.text(128, 76, "Q3", col, 12, fw)
    col, wid, fw = s.c(9)
    s.path("M70,170 L70,90", stroke=col, sw=wid)
    s.arrowhead(70, 90, -math.pi / 2, col)
    s.text(80, 160, "Q9", col, 12, fw, "start")
    col, wid, fw = s.c(2)
    s.text(128, 210, _t("Q2 · R = seitliche Zustellung"), col, 11, fw)
    col, wid, fw = s.c(8)
    s.text(200, 112, "Q8", col, 12, fw, "start")
    # Schnitt
    s.rect(250, 24, 165, 270, fill="#f4f6f8", stroke="#c5cbd2")
    s.text(256, 38, _t("Schnitt"), "#888", 10, "normal", "start")
    top, depth = 150, 235
    s.material(f"M262,286 L262,{top} L295,{top} L295,{depth} L378,{depth} L378,{top} L410,{top} L410,286 Z")
    col, wid, fw = s.c(5)
    s.line(250, top, 262, top, col, wid, "4,3")
    s.text(254, top - 4, "Q5", col, 12, fw, "start")
    s.vdim(385, top, top - 24, "Q6", 6)
    s.vdim(385, top, depth, "Q1", 1)
    s.vdim(300, top, 185, "Q10", 10, side="r")
    col, wid, fw = s.c(4)
    s.line(297, depth - 7, 376, depth - 7, col, wid, "4,3")
    s.text(336, depth - 11, "Q4", col, 11, fw)
    col, wid, fw = s.c(7)
    s.line(262, 70, 410, 70, col, wid, "6,3")
    s.text(266, 66, _t("Q7 sichere Höhe"), col, 11, fw, "start")
    s.feed_arrow(336, 90, 130, "Q11", 11)
    col, wid, fw = s.c({12, 19, 208, 401, 404, 18, 13})
    s.text(336, 270, "Q12 Q18 Q19 Q208", col, 11, fw)
    return s.svg(_t('Zyklus {0}').format(num))


def coord(hl: set[int], num: int) -> str:
    s = Svg(hl)
    _topview_frame(s, w=400, h=266)
    ox, oy = 120, 220
    s.line(ox, oy, ox + 230, oy, "#444", 1.4)
    s.line(ox, oy, ox, oy - 170, "#444", 1.4)
    s.arrowhead(ox + 230, oy, 0, "#444")
    s.arrowhead(ox, oy - 170, -math.pi / 2, "#444")
    s.text(ox + 238, oy + 4, "X", "#444", 12)
    s.text(ox - 4, oy - 176, "Y", "#444", 12)
    s.path(f"M{ox + 40},{oy - 30} l70,0 l0,-60 l-35,-25 l-35,25 Z", fill="#e6e9ed", stroke="#888", sw=1.2)
    label = {8: _t("Spiegeln"), 10: _t("Drehen ROT"), 11: _t("Maßfaktor SCL"), 26: _t("Maßfaktor achsspezifisch"), 7: _t("Nullpunkt"),
             9: _t("Verweilzeit"), 247: _t("Bezugspunkt setzen"), 13: _t("Orientierung"), 32: _t("Toleranz")}.get(num, "")
    if num == 10:
        s.add('<g transform="rotate(-30 {0} {1})">'.format(ox, oy))
        s.path(f"M{ox + 40},{oy - 30} l70,0 l0,-60 l-35,-25 l-35,25 Z", fill="none", stroke=HL, sw=2.2)
        s.add("</g>")
    elif num == 8:
        s.path(f"M{ox - 40},{oy - 30} l-70,0 l0,-60 l35,-25 l35,25 Z", fill="none", stroke=HL, sw=2.2)
    elif num in (11, 26):
        s.path(f"M{ox + 60},{oy - 45} l105,0 l0,-90 l-52,-37 l-53,37 Z", fill="none", stroke=HL, sw=2.2)
    s.text(320, 60, label, HL, 15, "bold")
    return s.svg(_t('Zyklus {0}').format(num))


def home(hl: set[int], num: int) -> str:
    """2028 GRUNDSTELLUNG: Seitenansicht – erst Z hoch, dann X/Y zur gespeicherten Position."""
    s = Svg(hl)
    s.hatch_defs()
    s.rect(10, 24, 410, 270, fill="#f4f6f8", stroke="#c5cbd2")
    s.text(16, 38, _t("Ansicht von vorn"), "#888", 10, "normal", "start")
    s.material("M60,280 L60,230 L230,230 L230,280 Z")           # Werkstück
    s.rect(40, 280, 360, 8, fill="#cfd5dc", stroke="#9aa3ad")    # Tisch
    # Werkzeug unten am Werkstück
    tx, ty = 150, 212
    s.rect(tx - 7, ty - 60, 14, 60, fill="#d9b43c", stroke="#8a7020")
    s.rect(tx - 16, ty - 90, 32, 30, fill="#9aa3ad", stroke="#5b636c")
    hx, hy = 350, 70   # gespeicherte Position (Maschinenkoordinaten)
    col, wid, fw = s.c(596)
    s.circle(hx, hy, 6, fill="none", stroke=col, sw=wid + 0.8)
    s.line(hx - 10, hy, hx + 10, hy, col, 1)
    s.line(hx, hy - 10, hx, hy + 10, col, 1)
    s.text(hx, hy - 14, _t("G28 / G30 (Q596)"), col, 11, fw)
    col, wid, fw = s.c(597)
    s.line(tx, ty - 92, tx, hy, col, wid + 0.6, "6,3")             # 1. Z hoch
    s.arrowhead(tx, hy, -math.pi / 2, col)
    s.text(tx - 8, (ty - 92 + hy) / 2, _t("1. Z"), col, 12, fw, "end")
    s.line(tx, hy, hx - 8, hy, col, wid + 0.6, "6,3")              # 2. X/Y
    s.arrowhead(hx - 8, hy, 0, col)
    s.text((tx + hx) / 2, hy - 8, _t("2. X/Y (Q597)"), col, 12, fw)
    return s.svg(_t('Zyklus {0}').format(num))


def _teeth(s: Svg, x, y0, y1, depth, step, side, col="#555", sw=1.2):
    """Gewindeprofil (Zickzack) an der senkrechten Linie x von y0 bis y1."""
    d = f"M{x},{y0}"
    y = y0
    k = 0
    while y + step / 2 <= y1 + 1e-6:
        d += f" L{x + side * depth},{y + step / 2} L{x},{y + step}"
        y += step
        k += 1
    s.path(d, stroke=col, sw=sw)


def thread(hl: set[int], num: int) -> str:
    """262..267 Gewindefräsen: Schnitt durch Bohrung (bzw. Zapfen bei 267) mit Gewindefräser."""
    s = Svg(hl)
    outer = num == 267
    x0, x1, top, bottom = 40, 300, 130, 285
    cx = 170
    tdepth = 245  # Gewindetiefe Q201
    ddepth = 268  # Bohr-/Senktiefe Q356
    r_th = 42  # Gewinderadius im Bild
    if outer:  # Zapfen
        s.material(f"M{x0},{bottom} L{x0},{tdepth + 6} L{cx - r_th},{tdepth + 6} L{cx - r_th},{top} "
                   f"L{cx + r_th},{top} L{cx + r_th},{tdepth + 6} L{x1},{tdepth + 6} L{x1},{bottom} Z")
        _teeth(s, cx - r_th, top + 8, tdepth, 7, 12, 1)
        _teeth(s, cx + r_th, top + 8, tdepth, 7, 12, -1)
    else:
        hole_d = ddepth if num in (263, 264) else tdepth
        s.material(f"M{x0},{bottom} L{x0},{top} L{cx - r_th},{top} L{cx - r_th},{hole_d} L{cx + r_th},{hole_d} "
                   f"L{cx + r_th},{top} L{x1},{top} L{x1},{bottom} Z")
        _teeth(s, cx - r_th, top + 8, tdepth, -7, 12, 1)
        _teeth(s, cx + r_th, top + 8, tdepth, -7, 12, -1)
    # Oberfläche, Sicherheitsabstände
    safe, sec = top - 26, top - 70
    s.line(x0, safe, x1, safe, "#999", 1, "3,3")
    s.line(x0, sec, x1, sec, "#999", 1, "3,3")
    lx = x1 + 12
    col, w, fw = s.c(203)
    s.line(x0 - 34, top, x0, top, col, w, "4,3")
    s.text(x0 - 4, top - 4, "Q203", col, 12, fw, "end")
    s.vdim(lx, top, safe, "Q200", 200)
    s.vdim(lx + 44, top, sec, "Q204", 204)
    s.vdim(lx, top, tdepth, "Q201", 201)
    if num in (263, 264):
        s.vdim(lx + 44, top, ddepth, "Q356", 356)
    # Steigung
    col, w, fw = s.c(239)
    s.dim(x0 + 8, top + 20, x0 + 8, top + 32, "", 239)
    s.text(x0 + 14, top + 30, "Q239", col, 12, fw, "start")
    # Gewindefräser in der Bohrung (bzw. neben dem Zapfen)
    tx = cx + r_th - 26 if not outer else cx + r_th + 26
    tool_top, tool_tip = sec + 30, tdepth
    s.rect(tx - 18, tool_top, 36, tool_tip - 60 - tool_top, fill=TOOL, stroke="#555")
    s.rect(tx - 20, tool_tip - 60, 40, 60, fill="#a7afb8", stroke="#555")
    for k in range(5):
        y = tool_tip - 56 + k * 12
        s.path(f"M{tx - 20},{y} L{tx - 26},{y + 6} L{tx - 20},{y + 12}", fill="#a7afb8", stroke="#555")
        s.path(f"M{tx + 20},{y} L{tx + 26},{y + 6} L{tx + 20},{y + 12}", fill="#a7afb8", stroke="#555")
    s.line(tx, tool_top - 8, tx, tool_tip + 6, "#555", 0.8, "6,2,1,2")
    # Durchmesser über dem Werkzeug
    s.line(cx - r_th, top, cx - r_th, top - 48, "#999", 0.8)
    s.line(cx + r_th, top, cx + r_th, top - 48, "#999", 0.8)
    s.hdim(cx - r_th, cx + r_th, top - 44, "Q335", 335)
    # Fräsart / Helix
    col, w, fw = s.c(351)
    s.path(f"M{cx - 30},{bottom - 6} A30,9 0 1,0 {cx + 30},{bottom - 6}", stroke=col, sw=w)
    s.arrowhead(cx + 30, bottom - 6, -math.pi / 2, col)
    s.text(cx, bottom + 10, _t("Q351 Gleich-/Gegenlauf"), col, 11, fw)
    # Stirnseitig senken / Senken
    if {358, 359} & hl:
        col, w, fw = s.c({358, 359})
        s.leader(cx - r_th, top + 4, x0 + 4, top - 40, _t("Q358 Tiefe / Q359 Versatz stirnseitig"), {358, 359})
    if 357 in hl:
        s.leader(cx + r_th - 4, ddepth - 10, x1 - 40, ddepth + 12, _t("Q357 Abstand Seite"), 357)
    if 355 in hl:
        s.text(x0 + 4, top - 80, _t("Q355 Gänge je Nachsetzen"), HL, 12, "bold", "start")
    if 360 in hl:
        s.text(x0 + 4, top - 80, _t("Q360 Senken vor/nach Gewinde"), HL, 12, "bold", "start")
    for q, lab, y in ((253, _t("Q253 Vorpositionieren"), 60), (207, _t("Q207 Fräsen"), 74), (206, _t("Q206 Bohren"), 88),
                      (254, _t("Q254 Senken"), 102), (512, _t("Q512 Anfahren"), 116)):
        if q in hl:
            s.text(x0 + 4, y - 30, lab, HL, 12, "bold", "start")
    if {202, 257, 256, 258} & hl:
        s.text(x0 + 4, top - 80, _t("Q202 Zustellung / Q257, Q256, Q258 Spanbruch"), HL, 12, "bold", "start")
    return s.svg(_t('Zyklus {0}').format(num))


def back_bore(hl: set[int], num: int) -> str:
    """204 Rückwärtssenken: Platte mit Durchgangsbohrung, Senkung an der Unterseite."""
    s = Svg(hl)
    x0, x1, top, bot = 40, 300, 120, 220
    cx, r = 170, 22
    sink_r, sink_h = 40, 26
    s.material(f"M{x0},{bot} L{x0},{top} L{cx - r},{top} L{cx - r},{bot - sink_h} L{cx - sink_r},{bot - sink_h} "
               f"L{cx - sink_r},{bot} Z")
    s.material(f"M{x1},{bot} L{x1},{top} L{cx + r},{top} L{cx + r},{bot - sink_h} L{cx + sink_r},{bot - sink_h} "
               f"L{cx + sink_r},{bot} Z")
    safe, sec = top - 26, top - 70
    s.line(x0, safe, x1, safe, "#999", 1, "3,3")
    s.line(x0, sec, x1, sec, "#999", 1, "3,3")
    lx = x1 + 12
    col, w, fw = s.c(203)
    s.line(x0 - 34, top, x0, top, col, w, "4,3")
    s.text(x0 - 4, top - 4, "Q203", col, 12, fw, "end")
    s.vdim(lx, top, safe, "Q200", 200)
    s.vdim(lx + 44, top, sec, "Q204", 204)
    s.vdim(lx, top, bot, "Q250", 250)
    s.vdim(x0 - 6, bot, bot - sink_h, "Q249", 249, side="l")
    # Werkzeug: Schaft exzentrisch, Schneide unten
    ecc = 8
    tx = cx - ecc if 251 in hl or 214 in hl else cx
    tip = bot + 34
    s.rect(tx - 12, sec - 6, 24, tip - 20 - (sec - 6), fill=TOOL, stroke="#555")
    s.rect(tx - 12, tip - 20, 50, 12, fill="#a7afb8", stroke="#555")
    s.line(tx, sec - 14, tx, tip + 4, "#555", 0.8, "6,2,1,2")
    s.vdim(tx + 44, tip - 8, tip, "Q252", 252)
    s.line(x0, bot + 20, x1, bot + 20, "#999", 1, "3,3")
    s.text(x0 + 2, bot + 32, _t("Q200 unter der Unterkante"), s.c(200)[0], 10, "normal", "start")
    s.hdim(cx - ecc - 30, cx - ecc, top + 40, "", 251)
    col, w, fw = s.c(251)
    s.text(cx - ecc - 32, top + 44, "Q251", col, 12, fw, "end")
    if {214, 336} & hl:
        s.leader(cx - ecc, top + 20, x0 + 4, top + 40, _t("Q214 Richtung / Q336 Spindelwinkel"), {214, 336})
    for q, lab, y in ((253, _t("Q253 Vorpositionieren"), 40), (254, _t("Q254 Senken"), 54), (255, _t("Q255 Verweilzeit"), 68)):
        col, w, fw = s.c(q)
        s.text(x0 + 4, y, lab, col, 11, fw, "start")
    return s.svg(_t('Zyklus {0}').format(num))


def ocm_boundary(hl: set[int], num: int) -> str:
    """1281/1282: Begrenzung um die Konturtaschen-Figur (eigene Zeichnung)."""
    s = Svg(hl)
    s.hatch_defs()
    _topview_frame(s)
    cx, cy = 125, 124
    col, wid, _ = s.c({651, 652, 653})
    if num == 1281:
        s.rect(cx - 92, cy - 72, 184, 144, fill="#ffffff", stroke=col, sw=max(wid, 1.6))
        s.hdim(cx - 92, cx + 92, cy + 72 + 16, "Q651", 651)
        s.vdim(cx + 92 + 8, cy - 72, cy + 72, "Q652", 652)
    else:
        s.circle(cx, cy, 86, fill="#ffffff", stroke=col, sw=max(wid, 1.6))
        s.hdim(cx - 86, cx + 86, cy + 86 + 10, "Q653", 653)
    # Figur (z. B. Insel) im Inneren, Begrenzung als Rand des Bearbeitungsbereichs
    s.circle(cx + 6, cy - 4, 30, fill=MAT, stroke="#444", sw=1.4)
    s.text(cx + 6, cy - 12, _t("Figur"), "#555", 10)
    col, wid, fw = s.c(654)
    s.circle(cx, cy, 3, fill=col, stroke=col)
    s.text(cx - 6, cy + 18, "Q654", col, 11, fw, "end")
    col, wid, fw = s.c({655, 656})
    s.line(cx, cy, cx + 6, cy - 4, col, max(wid, 1), "3,2")
    s.text(x := 250, 60, _t("Q654 Bezug: 0 Figurmitte"), s.c(654)[0], 11, s.c(654)[2], "start")
    s.text(x, 76, _t("1 Werkstück-Nullpunkt"), s.c(654)[0], 11, s.c(654)[2], "start")
    s.text(x, 100, _t("Q655/Q656 Versatz"), col, 11, fw, "start")
    s.text(x, 116, _t("der Begrenzung"), col, 11, fw, "start")
    return s.svg(_t('Zyklus {0}').format(num))


def engrave(hl: set[int], num: int) -> str:
    """225 Gravieren: Text gerade bzw. auf Kreisbogen mit Bezugspunkten (eigene Zeichnung)."""
    from ..dialog.engrave import layout

    s = Svg(hl)
    s.hatch_defs()
    _topview_frame(s)
    arc = bool({516, 517} & hl)
    col, wid, fw = s.c(500)
    if not arc:
        strokes, length, _ = layout("ABC 12", 30, 0.5)
        x0, y0 = 125 - length / 2, 140
        for st in strokes:
            s.path("M" + " L".join(f"{x0 + x:.1f},{y0 - y:.1f}" for x, y in st), stroke=col, sw=max(wid, 1.8))
        s.hdim(x0, x0 + length, y0 + 38, "Q574", 574)
        s.vdim(x0 + length + 26, y0 - 30, y0, "Q513", 513)
        ac = s.c(367)
        for k, (fx, fy) in {1: (0, 0), 2: (0.5, 0), 3: (1, 0), 4: (1, 1), 5: (0.5, 1), 6: (0, 1), 7: (0, 0.5),
                            8: (0.5, 0.5), 9: (1, 0.5)}.items():
            px, py = x0 + fx * length, y0 - fy * 30
            s.circle(px, py, 3, fill=ac[0], stroke=ac[0])
            s.text(px + (-8 if fx == 0 else 8 if fx == 1 else 0), py + (14 if fy == 0 else -6), str(k), ac[0], 10,
                   ac[2], "end" if fx == 0 else "start" if fx == 1 else "middle")
        if 374 in hl:
            s.text(125, 60, _t("Q374 Drehlage um den Bezugspunkt"), HL, 12, "bold")
    else:
        import math as _m
        cx, cy, r = 125, 158, 60
        rc = s.c(517)
        s.circle(cx, cy, r, stroke=rc[0], sw=rc[1], dash="5,3")
        s.line(cx, cy, cx + r * _m.cos(_m.radians(-60)), cy + r * _m.sin(_m.radians(-60)), rc[0], rc[1])
        s.text(cx + 36, cy - 22, "Q517", rc[0], 12, rc[2], "start")
        strokes, length, _ = layout("ABCDE", 20, 0.5)
        for st in strokes:
            pts = []
            for x, y in st:
                a = _m.pi / 2 - (x - length / 2) / r
                rr = r + y
                pts.append((cx + rr * _m.cos(a), cy - rr * _m.sin(a)))
            s.path("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts), stroke=col, sw=max(wid, 1.8))
        s.circle(cx, cy, 3, fill="#444")
    oc = s.c(516)
    s.text(250, 60, _t("Q516 Anordnung:"), oc[0], 11, oc[2], "start")
    s.text(250, 76, _t("0 Gerade"), oc[0], 11, oc[2], "start")
    s.text(250, 92, _t("1 auf Kreisbogen"), oc[0], 11, oc[2], "start")
    s.text(250, 108, _t("2 innerhalb Kreisbogen"), oc[0], 11, oc[2], "start")
    tc = s.c(500)
    s.text(250, 140, "QS500 Text", tc[0], 11, tc[2], "start")
    dc = s.c({201, 202})
    s.text(250, 164, _t("Q201 Tiefe,"), dc[0], 11, dc[2], "start")
    s.text(250, 180, _t("Q202 Zustellung"), dc[0], 11, dc[2], "start")
    return s.svg(_t('Zyklus {0}').format(num))


FAMILY = {}
for n in (200, 201, 202, 203, 205, 206, 207, 208, 209, 240, 241, 18):
    FAMILY[n] = drill
for n in (262, 263, 264, 265, 267):
    FAMILY[n] = thread
FAMILY[204] = back_bore
for n in (251, 1271):
    FAMILY[n] = rect_pocket
FAMILY[256] = lambda hl, n: rect_pocket(hl, n, stud=True)
for n in (252, 1272):
    FAMILY[n] = circ_pocket
FAMILY[257] = lambda hl, n: circ_pocket(hl, n, stud=True)
FAMILY[253] = slot
FAMILY[1273] = slot
FAMILY[254] = round_slot
FAMILY[258] = polygon_stud
FAMILY[1278] = polygon_stud
FAMILY[1281] = ocm_boundary
FAMILY[225] = engrave
FAMILY[2225] = engrave
FAMILY[1282] = ocm_boundary
for n in (232, 233):
    FAMILY[n] = face
FAMILY[220] = pattern_circle
FAMILY[221] = pattern_lines
for n in (14, 20, 21, 22, 23, 24, 25, 270, 271, 272, 273, 274, 275, 276, 277):
    FAMILY[n] = contour
for n in (7, 8, 9, 10, 11, 13, 26, 32, 247):
    FAMILY[n] = coord
FAMILY[2028] = home


def help_svg(cycle: int, q: int | None = None) -> str | None:
    """SVG-Text des Hilfsbilds für Zyklus ``cycle`` mit hervorgehobenem Parameter ``q``."""
    fn = FAMILY.get(cycle)
    if fn is None:
        return None
    return fn({q} if q is not None else set(), cycle)
