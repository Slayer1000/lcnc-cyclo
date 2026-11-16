"""Antasten mit einem schaltenden Tastsystem (Handbetrieb).

Jede Messmethode ist ein Generator. Er gibt Fahrbefehle aus und bekommt nach jedem Befehl die aktuelle
Position und – beim Antasten – den Berührpunkt zurück. Am Ende liefert er ein :class:`Result`.

    ("move", {"X": x, "Y": y, "Z": z})     Positionieren, absolut im aktiven Bezugspunkt (G38.3: hält
                                          bei unerwarteter Berührung an, das ist dann ein Fehler)
    ("probe", (dx, dy, dz), weg)          Antasten in Richtung (G38.2), danach Rückzug um RETRACT

Gefahren wird mit absoluten Koordinaten (G90) im aktiven Bezugspunkt, damit eine Grunddrehung und
G91 keine Rolle spielen. :class:`ProbeRunner` setzt die Befehle in MDI-Sätze um; er braucht kein Qt
und läuft mit dem echten und dem Simulations-Backend.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .i18n import N_
from .i18n import tr as _t


@dataclass
class ProbeSettings:
    feed: float = 100.0      # Antastvorschub mm/min
    fast: float = 1000.0     # Positioniervorschub mm/min
    search: float = 20.0     # maximaler Antastweg mm
    retract: float = 2.0     # Rückzug nach der Berührung mm
    ball_r: float = 0.0      # wirksamer Kugelradius mm


@dataclass
class Result:
    values: dict = field(default_factory=dict)   # X, Y, Z (Bezugspunkt), D, W, H, ROT, R, L, DL …
    points: list = field(default_factory=list)   # Berührpunkte (Werkstück, Kugelradius korrigiert)
    text: str = ""


class ProbeError(Exception):
    pass


# Messmethoden: Schlüssel -> Anzeigename
METHODS = {
    "edge": N_("Position / Kante"),
    "corner": N_("Ecke"),
    "circle": N_("Mitte Bohrung / Zapfen"),
    "slot": N_("Mitte Nut / Steg"),
    "rect": N_("Mitte Rechtecktasche / -zapfen"),
    "rotation": N_("Drehung über Kante"),
    "calib": N_("Tastsystem kalibrieren"),
    "sphere": N_("Kugel (Mitte, Taster an Kugel kalibrieren)"),
}

DIRS = {"X+": (1, 0, 0), "X-": (-1, 0, 0), "Y+": (0, 1, 0), "Y-": (0, -1, 0), "Z-": (0, 0, -1)}


def _xyz(p):
    return {"X": p[0], "Y": p[1], "Z": p[2]}


def contact(probed, d, r):
    """Berührpunkt am Werkstück aus der Kugelmitte: in X/Y um den Kugelradius in Antastrichtung versetzt.
    In Z ist der Messpunkt die Werkzeugspitze (Länge bis Kugelunterkante)."""
    n = math.hypot(d[0], d[1])
    if n < 1e-9:
        return list(probed)
    return [probed[0] + r * d[0] / n, probed[1] + r * d[1] / n, probed[2]]


def fit_circle(pts):
    """Kreis durch ≥3 Punkte (X, Y), Ausgleich nach Kasa. -> (cx, cy, r)"""
    if len(pts) < 3:
        raise ProbeError(_t("Für einen Kreis sind mindestens 3 Punkte nötig"))
    n = len(pts)
    sx = sum(p[0] for p in pts) / n
    sy = sum(p[1] for p in pts) / n
    u = [(p[0] - sx, p[1] - sy) for p in pts]
    suu = sum(a * a for a, _ in u)
    svv = sum(b * b for _, b in u)
    suv = sum(a * b for a, b in u)
    suuu = sum(a ** 3 for a, _ in u)
    svvv = sum(b ** 3 for _, b in u)
    suvv = sum(a * b * b for a, b in u)
    svuu = sum(b * a * a for a, b in u)
    det = suu * svv - suv * suv
    if abs(det) < 1e-12:
        raise ProbeError(_t("Punkte liegen auf einer Geraden – kein Kreis"))
    b1 = 0.5 * (suuu + suvv)
    b2 = 0.5 * (svvv + svuu)
    uc = (b1 * svv - b2 * suv) / det
    vc = (b2 * suu - b1 * suv) / det
    r = math.sqrt(uc * uc + vc * vc + (suu + svv) / n)
    return sx + uc, sy + vc, r


# ---------------------------------------------------------------- Bausteine
def _probe_from_start(start, d, s, dist=None):
    """Von start aus antasten, danach zurück auf start. Gibt den Berührpunkt (Kugelmitte) zurück."""
    res = yield ("probe", d, dist or s.search)
    p = res["probed"]
    yield ("move", _xyz(start))
    return p


def _inside(start, angles, s):
    """Innen antasten (Bohrung, Tasche, Nut): radial von start nach außen.
    -> [(Kugelmitte, Richtung)]"""
    pts = []
    for a in angles:
        d = (math.cos(a), math.sin(a), 0.0)
        p = yield from _probe_from_start(start, d, s)
        pts.append((p, d))
    return pts


def _outside(start, angles, size, depth, safety, s):
    """Außen antasten (Zapfen, Steg): neben das Element, absenken, zur Mitte hin antasten, hochfahren.
    size: geschätzter Durchmesser/Breite je Winkel (Liste) oder Zahl."""
    pts = []
    for i, a in enumerate(angles):
        half = (size[i] if isinstance(size, (list, tuple)) else size) / 2.0
        ca, sa = math.cos(a), math.sin(a)
        off = half + safety + s.ball_r
        x, y = start[0] + off * ca, start[1] + off * sa
        yield ("move", {"X": x, "Y": y, "Z": start[2]})
        yield ("move", {"X": x, "Y": y, "Z": start[2] - depth})
        d = (-ca, -sa, 0.0)
        res = yield ("probe", d, safety + s.search)
        pts.append((res["probed"], d))
        yield ("move", {"X": res["pos"][0], "Y": res["pos"][1], "Z": start[2]})
    yield ("move", _xyz(start))
    return pts


def _check(p, keys):
    for k in keys:
        if p.get(k) is None or (isinstance(p[k], (int, float)) and p[k] <= 0):
            raise ProbeError(_t("Parameter {0} fehlt oder ist nicht größer 0").format(k))


# ---------------------------------------------------------------- Messmethoden
def m_edge(p, s, start):
    """p: dir = X+ | X- | Y+ | Y- | Z-"""
    d = DIRS[p.get("dir", "X+")]
    pr = yield from _probe_from_start(start, d, s)
    c = contact(pr, d, s.ball_r)
    ax = "XYZ"[[abs(v) for v in d].index(1)]
    return Result({ax: c["XYZ".index(ax)]}, [c], _t("Kante {0}: {1:+.4f}").format(p.get("dir"), c["XYZ".index(ax)]))


def m_corner(p, s, start):
    """p: corner = "--" | "+-" | "-+" | "++" (Lage der Ecke am Werkstück: X-/X+, Y-/Y+),
    inside = False (Werkstückecke außen) | True (Taschenecke innen), offset = Versatz für außen."""
    cx, cy = (-1 if p.get("corner", "--")[0] == "-" else 1), (-1 if p.get("corner", "--")[1] == "-" else 1)
    if p.get("inside"):
        px = yield from _probe_from_start(start, (cx, 0, 0), s)
        py = yield from _probe_from_start(start, (0, cy, 0), s)
        x = contact(px, (cx, 0, 0), s.ball_r)[0]
        y = contact(py, (0, cy, 0), s.ball_r)[1]
    else:
        _check(p, ["offset"])
        v = p["offset"]
        # X-Fläche: in Y auf die Fläche versetzen, in X zum Werkstück hin antasten
        yield ("move", {"X": start[0], "Y": start[1] - cy * v, "Z": start[2]})
        px = yield from _probe_from_start([start[0], start[1] - cy * v, start[2]], (-cx, 0, 0), s)
        yield ("move", _xyz(start))
        yield ("move", {"X": start[0] - cx * v, "Y": start[1], "Z": start[2]})
        py = yield from _probe_from_start([start[0] - cx * v, start[1], start[2]], (0, -cy, 0), s)
        yield ("move", _xyz(start))
        x = contact(px, (-cx, 0, 0), s.ball_r)[0]
        y = contact(py, (0, -cy, 0), s.ball_r)[1]
    return Result({"X": x, "Y": y}, [[x, y, start[2]]], _t("Ecke X{0:+.4f} Y{1:+.4f}").format(x, y))


def m_circle(p, s, start):
    """p: inside (Bohrung) | Zapfen mit d (Schätzdurchmesser), depth, safety; points = 3 | 4."""
    n = int(p.get("points", 4))
    ang = [2 * math.pi * i / n for i in range(n)]
    if p.get("inside", True):
        pts = yield from _inside(start, ang, s)
    else:
        _check(p, ["d", "depth", "safety"])
        pts = yield from _outside(start, ang, p["d"], p["depth"], p["safety"], s)
    # Kreis durch die Kugelmitten; der Kugelradius ändert nur den Durchmesser (Berührung in Normalenrichtung)
    cx, cy, rc = fit_circle([q[0] for q in pts])
    inside = p.get("inside", True)
    r = rc + s.ball_r if inside else rc - s.ball_r
    cont = []
    for q, _d in pts:
        a = math.atan2(q[1] - cy, q[0] - cx)
        cont.append([cx + r * math.cos(a), cy + r * math.sin(a), q[2]])
    yield ("move", {"X": cx, "Y": cy, "Z": start[2]})
    what = _t("Bohrung") if inside else _t("Zapfen")
    return Result({"X": cx, "Y": cy, "D": 2 * r}, cont,
                  _t("{0}: Mitte X{1:+.4f} Y{2:+.4f}  Ø{3:.4f}").format(what, cx, cy, 2 * r))


def _two_sided(p, s, start, axis):
    ang = [0.0, math.pi] if axis == "X" else [math.pi / 2, 3 * math.pi / 2]
    i = "XY".index(axis)
    if p.get("inside", True):
        pts = yield from _inside(start, ang, s)
    else:
        size = p["w"] if axis == "X" else p["h"]
        pts = yield from _outside(start, ang, size, p["depth"], p["safety"], s)
    pts = [contact(q, d, s.ball_r) for q, d in pts]
    return (pts[0][i] + pts[1][i]) / 2.0, abs(pts[0][i] - pts[1][i]), pts


def m_slot(p, s, start):
    """p: axis X | Y (Richtung quer zur Nut), inside (Nut) | Steg mit w (Schätzbreite), depth, safety."""
    ax = p.get("axis", "X")
    if not p.get("inside", True):
        _check(p, ["w", "depth", "safety"])
        p = dict(p, h=p["w"])
    m, w, pts = yield from _two_sided(p, s, start, ax)
    pos = {"X": start[0], "Y": start[1], "Z": start[2]}
    pos[ax] = m
    yield ("move", pos)
    what = _t("Nut") if p.get("inside", True) else _t("Steg")
    return Result({ax: m, "W": w}, pts, _t("{0}: Mitte {1}{2:+.4f}  Breite {3:.4f}").format(what, ax, m, w))


def m_rect(p, s, start):
    """p: inside (Tasche) | Zapfen mit w, h (Schätzmaße), depth, safety."""
    if not p.get("inside", True):
        _check(p, ["w", "h", "depth", "safety"])
    mx, w, px = yield from _two_sided(p, s, start, "X")
    cstart = [mx, start[1], start[2]]
    yield ("move", _xyz(cstart))
    my, h, py = yield from _two_sided(p, s, cstart, "Y")
    yield ("move", {"X": mx, "Y": my, "Z": start[2]})
    what = _t("Tasche") if p.get("inside", True) else _t("Zapfen")
    return Result({"X": mx, "Y": my, "W": w, "H": h}, px + py,
                  _t("{0}: Mitte X{1:+.4f} Y{2:+.4f}  {3:.4f} × {4:.4f}").format(what, mx, my, w, h))


def m_rotation(p, s, start):
    """p: dir = Antastrichtung (Y+/Y-: Kante parallel X, X+/X-: Kante parallel Y), dist = Abstand der
    beiden Punkte entlang der Kante (Vorzeichen = Richtung)."""
    d = DIRS[p.get("dir", "Y+")]
    dist = float(p.get("dist", 0))
    if abs(dist) < 1:
        raise ProbeError(_t("Abstand der Punkte zu klein"))
    p1 = yield from _probe_from_start(start, d, s)
    along = (dist, 0) if d[1] else (0, dist)
    s2 = [start[0] + along[0], start[1] + along[1], start[2]]
    yield ("move", _xyz(s2))
    p2 = yield from _probe_from_start(s2, d, s)
    yield ("move", _xyz(start))
    c1, c2 = contact(p1, d, s.ball_r), contact(p2, d, s.ball_r)
    a = math.degrees(math.atan2(c2[1] - c1[1], c2[0] - c1[0]))
    if d[0]:  # Kante parallel Y: Winkel gegen die Y-Achse
        a -= 90.0
    a = (a + 180.0) % 360.0 - 180.0
    if a > 90:
        a -= 180
    elif a < -90:
        a += 180
    return Result({"ROT": a}, [c1, c2], _t("Drehung der Kante: {0:+.4f}°").format(a))


def m_calib(p, s, start):
    """p: kind = radius (im Lehrring mit Durchmesser ring) | length (auf Fläche mit Höhe zref im
    aktiven Bezugspunkt)."""
    if p.get("kind", "radius") == "radius":
        _check(p, ["ring"])
        n = 4
        ang = [2 * math.pi * i / n for i in range(n)]
        pts = []
        for a in ang:
            d = (math.cos(a), math.sin(a), 0.0)
            pr = yield from _probe_from_start(start, d, s)
            pts.append(pr[:2])
        cx, cy, rc = fit_circle(pts)   # Kreis der Kugelmitten
        r = p["ring"] / 2.0 - rc
        yield ("move", {"X": cx, "Y": cy, "Z": start[2]})
        return Result({"R": r, "X": cx, "Y": cy}, [], _t("Wirksamer Kugelradius R = {0:.4f}").format(r))
    pr = yield from _probe_from_start(start, (0, 0, -1), s)
    dl = pr[2] - float(p.get("zref", 0.0))
    return Result({"DL": dl}, [], _t("Längenabweichung {0:+.4f} (gemessen Z{1:+.4f})").format(dl, pr[2]))


def m_sphere(p, s, start):
    """Messkugel: Start über der Kugel (ungefähr mittig, über der Oberkante).
    p: d = Kugeldurchmesser, safety, points (4). Oben antasten, dann am Äquator ringsum, oben nachmessen.
    Ergebnis: X/Y/Z Kugelmitte, D (Kugel), RB = wirksamer Kugelradius des Tasters aus der Ausgleichskugel."""
    from .kincalib import fit_sphere

    _check(p, ["d", "safety"])
    rs, r = p["d"] / 2.0, s.ball_r
    n = int(p.get("points", 4))
    res = yield ("probe", (0, 0, -1), s.search)
    top = res["probed"]
    yield ("move", _xyz(start))
    ztip = top[2] - rs - r          # Spitze so tief, dass die Tasterkugel am Äquator liegt
    pts = [(top[0], top[1], top[2] + r)]
    off = rs + r + p["safety"]
    for i in range(n):
        a = 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        x, y = top[0] + off * ca, top[1] + off * sa
        yield ("move", {"X": x, "Y": y, "Z": start[2]})
        yield ("move", {"X": x, "Y": y, "Z": ztip})
        res = yield ("probe", (-ca, -sa, 0.0), p["safety"] + s.search)
        q = res["probed"]
        pts.append((q[0], q[1], q[2] + r))
        yield ("move", {"X": res["pos"][0], "Y": res["pos"][1], "Z": start[2]})
    c, rho = fit_sphere(pts)
    yield ("move", {"X": c[0], "Y": c[1], "Z": start[2]})       # oben genau über der Mitte nachmessen
    res = yield ("probe", (0, 0, -1), s.search)
    q = res["probed"]
    pts.append((q[0], q[1], q[2] + r))
    yield ("move", {"X": c[0], "Y": c[1], "Z": start[2]})
    c, rho = fit_sphere(pts)
    rb = rho - rs
    return Result({"X": c[0], "Y": c[1], "Z": c[2], "D": 2 * rs, "RB": rb}, [list(c)],
                  _t("Kugel: Mitte X{0:+.4f} Y{1:+.4f} Z{2:+.4f}  wirksamer Tasterradius {3:.4f}").format(
                      c[0], c[1], c[2], rb))


def m_kinematics(p, s, start):
    """Kinematik-Messablauf an der Messkugel über mehrere Winkel der Drehachse (automatisch).

    p: center (Kugelmitte im aktiven Bezugspunkt), d (Kugel-Ø), angles (Liste, Grad), axis ("B"),
       clear (Sicherheitsabstand über der Kugel zum Schwenken), approach (Starthöhe über der Kugel),
       safety, tcp_on / tcp_off (z. B. M428 / M429).
    Je Winkel: hochfahren, schwenken, über die Kugel, absenken (G38.3), Kugel antasten, hochfahren.
    Ergebnis: points = [(Winkel, X, Y, Z)] der Kugelmitten."""
    _check(p, ["d", "clear", "approach"])
    cx, cy, cz = p["center"]
    ax = p.get("axis", "B")
    top = cz + p["d"] / 2.0
    angles = list(p.get("angles") or [])
    if not angles:
        raise ProbeError(_t("Keine Winkel angegeben"))
    if p.get("clear") <= p.get("approach"):
        raise ProbeError(_t("Sicherheitsabstand muss größer als die Anfahrhöhe sein"))
    samples = []
    if p.get("tcp_on"):
        yield ("mdi", [p["tcp_on"]])
    for b in angles:
        yield ("mdi", [f"G90 G0 Z{_f(top + p['clear'])}"])
        yield ("mdi", [f"G90 G0 {ax}{_f(b)}"])
        yield ("mdi", [f"G90 G0 X{_f(cx)} Y{_f(cy)}"])
        st = [cx, cy, top + p["approach"]]
        yield ("move", _xyz(st))
        res = yield from m_sphere({"d": p["d"], "safety": p.get("safety", 5.0), "points": p.get("points", 4)}, s, st)
        v = res.values
        samples.append((float(b), v["X"], v["Y"], v["Z"]))
    yield ("mdi", [f"G90 G0 Z{_f(top + p['clear'])}"])
    yield ("mdi", [f"G90 G0 {ax}0"])
    if p.get("tcp_off"):
        yield ("mdi", [p["tcp_off"]])
    return Result({}, samples, _t("Kinematik: {0} Winkel gemessen").format(len(samples)))


RUNNERS = {"edge": m_edge, "corner": m_corner, "circle": m_circle, "slot": m_slot, "rect": m_rect,
           "rotation": m_rotation, "calib": m_calib, "sphere": m_sphere,
           "kinematics": m_kinematics}


def method(key, params, settings, start):
    return RUNNERS[key](params, settings, list(start[:3]))


# ---------------------------------------------------------------- Ausführung
def to_wcs(st, probed):
    """Berührposition (Maschinenkoordinaten, LinuxCNC stat.probed_position) -> aktiver Bezugspunkt.
    Über die Differenz zur aktuellen Position, so sind Werkzeuglänge, G92 und Grunddrehung erfasst."""
    dx = probed[0] - st.machine[0]
    dy = probed[1] - st.machine[1]
    dz = probed[2] - st.machine[2]
    a = math.radians(-st.rotation_xy)
    rx = dx * math.cos(a) - dy * math.sin(a)
    ry = dx * math.sin(a) + dy * math.cos(a)
    return [st.actual[0] + rx, st.actual[1] + ry, st.actual[2] + dz]


def _f(v):
    return f"{v:.4f}"


class ProbeRunner:
    """Führt einen Messmethoden-Generator über MDI aus. ``step(st)`` bei jedem Statusabruf aufrufen."""

    IDLE_TICKS = 6

    def __init__(self, backend, gen, settings: ProbeSettings):
        self.backend = backend
        self.gen = gen
        self.s = settings
        self.result: Result | None = None
        self.error: str | None = None
        self.done = False
        self._op = None
        self._lines: list = []
        self._phase = None
        self._idle = 0
        self._last = None
        self._send(None)

    # Generator weiterschalten
    def _send(self, value):
        while True:
            try:
                op = self.gen.send(value) if self._op is not None else next(self.gen)
            except StopIteration as e:
                self.result = e.value
                self.done = True
                return
            except ProbeError as e:
                self.fail(str(e))
                return
            self._op = op
            if op[0] == "mdi":     # freie Sätze (Drehachse schwenken, TCP ein/aus), warten bis fertig
                self._start(list(op[1]), "mdi")
                return
            if op[0] != "move":
                self._start(None, "probe")
                return
            st = self.backend.poll()
            cur = dict(zip("XYZ", st.actual[:3]))
            moves = {a: v for a, v in op[1].items() if abs(v - cur[a]) > 1e-4}
            if not moves:      # schon dort (G38.3 mit Weg 0 wäre ein Fehler)
                value = {"pos": list(st.actual[:3]), "probed": None}
                continue
            words = " ".join(f"{a}{_f(v)}" for a, v in moves.items())
            self._start([f"G90 G38.3 {words} F{self.s.fast:g}"], "move")
            return

    def _start(self, lines, phase):
        self._phase = phase
        self._idle = 0
        if phase == "probe":
            st = self.backend.poll()
            d, dist = self._op[1], self._op[2]
            n = math.sqrt(sum(v * v for v in d)) or 1.0
            tgt = [st.actual[i] + d[i] / n * dist for i in range(3)]
            words = " ".join(f"{a}{_f(tgt[i])}" for i, a in enumerate("XYZ") if abs(d[i]) > 1e-9)
            lines = [f"G90 G38.2 {words} F{self.s.feed:g}"]
        self.backend.mdi(lines)

    def fail(self, text):
        if self.done:
            return
        self.error = text
        self.done = True
        try:
            self.gen.close()
        except Exception:
            pass

    def step(self, st):
        if self.done:
            return
        if st.estop or not st.machine_on:
            self.fail(_t("Antasten abgebrochen: Maschine aus"))
            return
        if self.backend.mdi_busy() or st.interp != "idle":
            self._idle = 0
            return
        self._idle += 1
        if self._idle < self.IDLE_TICKS:
            return
        if self._phase == "move":
            if st.probe_tripped:
                self.fail(_t("Unerwartete Berührung beim Positionieren – Antasten abgebrochen"))
                return
            self._send({"pos": list(st.actual[:3]), "probed": None})
        elif self._phase == "probe":
            if not st.probe_tripped:
                self.fail(_t("Keine Berührung innerhalb von {0:g} mm").format(self._op[2]))
                return
            self._last = to_wcs(st, st.probed_position)
            d = self._op[1]
            n = math.sqrt(sum(v * v for v in d)) or 1.0
            back = [self._last[i] - d[i] / n * self.s.retract for i in range(3)]
            words = " ".join(f"{a}{_f(back[i])}" for i, a in enumerate("XYZ") if abs(d[i]) > 1e-9)
            self._start([f"G90 G1 {words} F{self.s.fast:g}"], "retract")
        elif self._phase == "retract":
            self._send({"pos": list(st.actual[:3]), "probed": self._last})
        elif self._phase == "mdi":
            self._send({"pos": list(st.actual[:3]), "probed": None})
