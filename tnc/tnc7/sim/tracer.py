"""Bahn-Tracer für RS274NGC (LinuxCNC-Dialekt, Teilmenge).

Liefert die Werkzeugbahn eines G-Code-Programms als Liste von Bewegungen mit
G-Code-Zeilennummer. Grundlage für den Arbeitsbereich Simulation, den Ausführungs-
cursor in der Testsimulation und (später) die Abtragssimulation.

Unterstützt: G0/G1/G2/G3 (G17, I/J oder R, Helix), G90/G91, G4, G17/18/19 (Bögen nur
G17), Parameter (#1, #<lokal>, #<_global>, #5420..), Ausdrücke mit Funktionen,
O-Wörter sub/endsub/call/return, repeat, while, do, if/elseif/else, externe
Unterprogramme aus SUBROUTINE_PATH.

Hinweis: Auf einer Maschine mit installiertem LinuxCNC ist der Original-Interpreter
(Modul ``gcode``) die Referenz. Dieser Tracer dient der Vorschau ohne LinuxCNC und
wird mit Tests gegen den Original-Interpreter abgeglichen.
"""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field

AXES = "XYZABCUVW"


class TraceError(Exception):
    def __init__(self, line: int, msg: str, file: str = ""):
        super().__init__(f"{os.path.basename(file) or 'Programm'} Zeile {line + 1}: {msg}")
        self.line = line
        self.file = file


@dataclass
class Move:
    kind: str  # rapid | feed | arc
    line: int  # Zeile im Hauptprogramm (bei Unterprogrammen: Aufrufzeile)
    points: list  # [(x,y,z,a,b,c), ...] inkl. Startpunkt
    feed: float = 0.0
    tool: int = 0
    start_known: bool = True  # False: Startpunkt angenommen (Programmanfang, nach Werkzeugwechsel)


@dataclass
class TraceResult:
    moves: list[Move] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)
    bounds: tuple | None = None  # ((minx,miny,minz),(maxx,maxy,maxz)) der Vorschubbewegungen


# ----------------------------------------------------------------- Ausdrücke
_ETOK = re.compile(
    r"\s*(?:(?P<num>\d+\.?\d*|\.\d+)|(?P<par>#<[^>]+>|#\d+)|(?P<word>[A-Z_]+)|(?P<op>\*\*|[-+*/\[\]#]))",
    re.I,
)
_FUNCS = {
    "SIN": lambda x: math.sin(math.radians(x)),
    "COS": lambda x: math.cos(math.radians(x)),
    "TAN": lambda x: math.tan(math.radians(x)),
    "ASIN": lambda x: math.degrees(math.asin(x)),
    "ACOS": lambda x: math.degrees(math.acos(x)),
    "SQRT": math.sqrt,
    "ABS": abs,
    "FIX": math.floor,
    "FUP": math.ceil,
    "ROUND": lambda x: float(round(x)),
    "LN": math.log,
    "EXP": math.exp,
}
_BINOPS = [
    {"OR": lambda a, b: float(bool(a) or bool(b)), "XOR": lambda a, b: float(bool(a) != bool(b)),
     "AND": lambda a, b: float(bool(a) and bool(b))},
    {"EQ": lambda a, b: float(a == b), "NE": lambda a, b: float(a != b), "GT": lambda a, b: float(a > b),
     "GE": lambda a, b: float(a >= b), "LT": lambda a, b: float(a < b), "LE": lambda a, b: float(a <= b)},
    {"+": lambda a, b: a + b, "-": lambda a, b: a - b},
    {"*": lambda a, b: a * b, "/": lambda a, b: a / b, "MOD": lambda a, b: math.fmod(a, b)},
    {"**": lambda a, b: a ** b},
]


class _Expr:
    def __init__(self, text: str, lookup):
        self.toks = []
        pos = 0
        text = text.strip()
        while pos < len(text):
            m = _ETOK.match(text, pos)
            if not m or m.end() == pos:
                raise ValueError(f"Ausdruck nicht lesbar: {text[pos:]!r}")
            pos = m.end()
            self.toks.append((m.lastgroup, m.group(m.lastgroup).upper() if m.lastgroup != "par" else m.group("par")))
        self.i = 0
        self.lookup = lookup

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None)

    def take(self):
        t = self.peek()
        self.i += 1
        return t

    def value(self):
        v = self.binary(0)
        return v

    def binary(self, level):
        if level == len(_BINOPS):
            return self.unary()
        v = self.binary(level + 1)
        while True:
            k, t = self.peek()
            if t in _BINOPS[level]:
                self.take()
                v = _BINOPS[level][t](v, self.binary(level + 1))
            else:
                return v

    def unary(self):
        k, t = self.peek()
        if t == "-":
            self.take()
            return -self.unary()
        if t == "+":
            self.take()
            return self.unary()
        return self.atom()

    def atom(self):
        k, t = self.take()
        if k == "num":
            return float(t)
        if k == "par":
            return self.lookup(t)
        if t == "[":
            v = self.binary(0)
            if self.take()[1] != "]":
                raise ValueError("fehlende ]")
            return v
        if t == "#":
            return self.lookup("#%d" % int(self.atom()))
        if k == "word":
            if t == "ATAN":
                y = self.atom()
                if self.take()[1] != "/":
                    raise ValueError("ATAN[y]/[x] erwartet")
                x = self.atom()
                return math.degrees(math.atan2(y, x))
            if t == "EXISTS":
                return 1.0
            if t in _FUNCS:
                return _FUNCS[t](self.atom())
        raise ValueError(f"Unerwartet im Ausdruck: {t}")


# ----------------------------------------------------------------- Interpreter
_OWORD = re.compile(r"^O\s*(<[^>]+>|\d+)\s*(SUB|ENDSUB|CALL|RETURN|REPEAT|ENDREPEAT|WHILE|ENDWHILE|DO|IF|ELSEIF|ELSE|ENDIF|BREAK|CONTINUE)\b(.*)$", re.I)


def _strip(line: str) -> str:
    line = re.sub(r"\([^)]*\)", "", line)
    line = line.split(";", 1)[0]
    return line.strip()


@dataclass
class _File:
    path: str
    lines: list[str]


@dataclass
class _Frame:
    file: _File
    ret_pc: int
    locals: dict
    call_line: int
    label: str


class Tracer:
    def __init__(self, subroutine_path: list[str] | None = None, max_moves: int = 500000, arc_seg_deg: float = 6.0,
                 tool_lengths: dict | None = None, tool_radii: dict | None = None):
        self.subpath = subroutine_path or []
        self.tool_radii = tool_radii or {}
        # Werkzeuglängen {T: L}: G43 ändert die Programm-Z-Position, die Maschine bleibt stehen
        self.tool_lengths = tool_lengths or {}
        self.max_moves = max_moves
        self.arc_seg = math.radians(arc_seg_deg)

    # -- Parameter
    def _get(self, name: str):
        if name.startswith("#<"):
            key = name[2:-1].lower()
            store = self.globals if key.startswith("_") else self.frames[-1].locals
            if key not in store:
                raise ValueError(f"Parameter {name} nicht gesetzt")
            return store[key]
        n = int(name[1:])
        if 5420 <= n <= 5428:
            return self.pos[n - 5420]
        if n == 5410:
            return 0.0
        if 1 <= n <= 30:
            return self.frames[-1].locals.get(n, 0.0)
        return self.numbered.get(n, 0.0)

    def _set(self, name: str, v: float):
        if name.startswith("#<"):
            key = name[2:-1].lower()
            (self.globals if key.startswith("_") else self.frames[-1].locals)[key] = v
        else:
            n = int(name[1:])
            if 1 <= n <= 30:
                self.frames[-1].locals[n] = v
            else:
                self.numbered[n] = v

    def eval(self, text: str) -> float:
        e = _Expr(text, self._get)
        v = e.value()
        if e.i != len(e.toks):
            raise ValueError(f"Ausdruck unvollständig: {text}")
        return v

    # -- Dateien / Unterprogramme
    def _load_sub(self, name: str) -> tuple[_File, int]:
        if name in self.subs:
            return self.subs[name]
        for d in self.subpath:
            p = os.path.join(d, name.strip("<>") + ".ngc")
            if os.path.exists(p):
                with open(p, encoding="utf-8", errors="replace") as f:
                    fobj = _File(p, f.read().splitlines())
                self._index_subs(fobj)
                if name in self.subs:
                    return self.subs[name]
        raise ValueError(f"Unterprogramm o{name} nicht gefunden")

    def _index_subs(self, f: _File):
        for i, raw in enumerate(f.lines):
            m = _OWORD.match(_strip(raw))
            if m and m.group(2).upper() == "SUB":
                self.subs[m.group(1).lower()] = (f, i)

    def _find(self, f: _File, start: int, label: str, kinds: tuple[str, ...]) -> int:
        depth_label = label.lower()
        for i in range(start, len(f.lines)):
            m = _OWORD.match(_strip(f.lines[i]))
            if m and m.group(1).lower() == depth_label and m.group(2).upper() in kinds:
                return i
        raise ValueError(f"o{label}: kein passendes {'/'.join(kinds)}")

    # -- Hauptschleife
    def trace_text(self, text: str, path: str = "", start_pos=None) -> TraceResult:
        self.res = TraceResult()
        self.globals: dict = {}
        self.numbered: dict = {}
        self.subs: dict = {}
        self.pos = list(start_pos) if start_pos else [0.0] * 9
        self.absolute = True
        self.motion = 0
        self.feed = 0.0
        self.plane = 17
        self.tool = 0
        self.tlo = 0.0
        self.known = False
        self.comp = None  # (seite +1 links / -1 rechts, radius)
        self.comp_buf = []
        main = _File(path, text.splitlines())
        self._index_subs(main)
        self.frames = [_Frame(main, -1, {}, -1, "")]
        f, pc = main, 0
        loops: list = []
        steps = 0
        try:
            while pc < len(f.lines):
                steps += 1
                if steps > 5_000_000:
                    raise ValueError("Endlosschleife?")
                raw = f.lines[pc]
                line = _strip(raw)
                main_line = pc if len(self.frames) == 1 else self.frames[1].call_line
                if not line or line == "%":
                    pc += 1
                    continue
                m = _OWORD.match(line)
                if m:
                    f, pc, loops = self._oword(m, f, pc, loops, main_line)
                    continue
                am = re.match(r"^(#<[^>]+>|#\d+)\s*=\s*(.+)$", line)
                if am:
                    self._set(am.group(1), self.eval(am.group(2)))
                    pc += 1
                    continue
                if self._exec_line(line, main_line):
                    break
                pc += 1
        except (ValueError, ZeroDivisionError) as e:
            self.res.errors.append(str(TraceError(pc, str(e), f.path)))
        self._flush_comp(None)
        self._bounds()
        return self.res

    def _oword(self, m, f, pc, loops, main_line):
        label, kw, rest = m.group(1).lower(), m.group(2).upper(), m.group(3).strip()
        if kw == "SUB":
            return f, self._find(f, pc + 1, label, ("ENDSUB",)) + 1, loops
        if kw == "CALL":
            args = [self.eval(a) for a in re.findall(r"\[[^\]]*(?:\[[^\]]*\][^\]]*)*\]", rest)]
            sf, start = self._load_sub(label)
            loc = {i + 1: v for i, v in enumerate(args)}
            self.frames.append(_Frame(f, pc + 1, loc, main_line, label))
            loops.append(("CALLMARK", len(self.frames)))
            return sf, start + 1, loops
        if kw in ("ENDSUB", "RETURN"):
            if len(self.frames) == 1:
                return f, pc + 1, loops
            fr = self.frames.pop()
            while loops and loops[-1] != ("CALLMARK", len(self.frames) + 1):
                loops.pop()
            if loops:
                loops.pop()
            return fr.file, fr.ret_pc, loops
        if kw == "REPEAT":
            n = int(self.eval(rest))
            if n <= 0:
                return f, self._find(f, pc + 1, label, ("ENDREPEAT",)) + 1, loops
            loops.append(("REPEAT", label, pc, n))
            return f, pc + 1, loops
        if kw == "ENDREPEAT":
            _, lab, start, n = loops.pop()
            if n > 1:
                loops.append(("REPEAT", lab, start, n - 1))
                return f, start + 1, loops
            return f, pc + 1, loops
        if kw == "WHILE":
            if self.eval(rest):
                loops.append(("WHILE", label, pc))
                return f, pc + 1, loops
            return f, self._find(f, pc + 1, label, ("ENDWHILE",)) + 1, loops
        if kw == "ENDWHILE":
            if rest:  # do ... while
                start = loops[-1][2]
                if self.eval(rest):
                    return f, start + 1, loops
                loops.pop()
                return f, pc + 1, loops
            _, lab, start = loops.pop()
            return f, start, loops
        if kw == "DO":
            loops.append(("DO", label, pc))
            return f, pc + 1, loops
        if kw == "IF":
            return f, self._branch(f, pc, label, self.eval(rest)), loops
        if kw in ("ELSEIF", "ELSE"):
            return f, self._find(f, pc + 1, label, ("ENDIF",)) + 1, loops
        if kw == "ENDIF":
            return f, pc + 1, loops
        if kw == "BREAK":
            kind = loops.pop()
            end = {"REPEAT": "ENDREPEAT", "WHILE": "ENDWHILE", "DO": "ENDWHILE"}[kind[0]]
            return f, self._find(f, pc + 1, label, (end,)) + 1, loops
        if kw == "CONTINUE":
            kind = loops[-1]
            end = {"REPEAT": "ENDREPEAT", "WHILE": "ENDWHILE", "DO": "ENDWHILE"}[kind[0]]
            return f, self._find(f, pc + 1, label, (end,)), loops
        raise ValueError(f"O-Wort {kw} nicht unterstützt")

    def _branch(self, f, pc, label, cond):
        if cond:
            return pc + 1
        i = pc + 1
        while True:
            i = self._find(f, i, label, ("ELSEIF", "ELSE", "ENDIF"))
            m = _OWORD.match(_strip(f.lines[i]))
            kw = m.group(2).upper()
            if kw == "ENDIF" or kw == "ELSE":
                return i + 1
            if self.eval(m.group(3)):
                return i + 1
            i += 1

    # -- Sätze
    def _words(self, line: str) -> list[tuple[str, float]]:
        out = []
        i = 0
        s = line.upper()
        while i < len(s):
            ch = s[i]
            if ch.isspace():
                i += 1
                continue
            if not ch.isalpha():
                raise ValueError(f"Unerwartetes Zeichen {ch!r}")
            i += 1
            while i < len(s) and s[i].isspace():
                i += 1
            if i < len(s) and s[i] == "[":
                depth, j = 0, i
                while j < len(s):
                    depth += s[j] == "["
                    depth -= s[j] == "]"
                    j += 1
                    if depth == 0:
                        break
                out.append((ch, self.eval(line[i:j])))
                i = j
            elif i < len(s) and s[i] == "#":
                m = re.match(r"#<[^>]+>|#\d+", line[i:])
                out.append((ch, self._get(m.group(0))))
                i += m.end()
            else:
                m = re.match(r"[-+]?\d*\.?\d+", s[i:])
                if not m:
                    raise ValueError(f"Zahl nach {ch} erwartet")
                out.append((ch, float(m.group(0))))
                i += m.end()
        return out

    def _exec_line(self, line: str, main_line: int) -> bool:
        words = self._words(line)
        target = list(self.pos)
        has_axis = False
        ij = {}
        r = None
        motion = None
        comp_cmd = None
        hval = next((v for l, v in words if l == "H"), None)
        dval = next((v for l, v in words if l == "D"), None)
        for letter, v in words:
            if letter == "G":
                g = round(v, 1)
                if g == 43 or g == 49:
                    new = 0.0 if g == 49 else self.tool_lengths.get(int(hval) if hval is not None else self.tool, 0.0)
                    self.pos[2] += self.tlo - new
                    self.tlo = new
                    self.known = False
                    continue
                if g in (40.0, 41.0, 42.0, 41.1, 42.1):
                    comp_cmd = g
                    continue
                if g == 33.1:
                    motion = 331
                elif g in (0, 1, 2, 3):
                    motion = int(g)
                elif g == 90:
                    self.absolute = True
                elif g == 91:
                    self.absolute = False
                elif g in (17, 18, 19):
                    self.plane = int(g)
            elif letter in AXES:
                k = AXES.index(letter)
                target[k] = v if self.absolute else self.pos[k] + v
                has_axis = True
            elif letter in "IJK":
                ij[letter] = v
            elif letter == "R":
                r = v
            elif letter == "F":
                self.feed = v
            elif letter == "T":
                self.tool = int(v)
            elif letter == "M" and int(v) in (2, 30):
                return True
        if motion == 331:  # Gewindebohren synchronisiert: hinein und zurück zum Startpunkt
            down = list(self.pos)
            down[2] = target[2]
            self._add(Move("feed", main_line, [tuple(self.pos[:6]), tuple(down[:6])], self.feed, self.tool))
            self._add(Move("feed", main_line, [tuple(down[:6]), tuple(self.pos[:6])], self.feed, self.tool))
            return False
        if motion is not None:
            self.motion = motion
        exit_comp = False
        if comp_cmd is not None:
            if comp_cmd == 40.0:
                exit_comp = self.comp is not None
            else:
                side = 1 if comp_cmd in (41.0, 41.1) else -1
                if comp_cmd in (41.1, 42.1):
                    rad = (dval or 0.0) / 2
                else:
                    rad = self.tool_radii.get(int(dval) if dval else self.tool, 0.0)
                self._flush_comp(None)
                self.comp = (side, rad) if rad > 0 else None
                self.comp_buf = []
        if has_axis:
            if self.motion in (2, 3):
                self._arc(target, ij, r, main_line)
            else:
                self._add(Move("rapid" if self.motion == 0 else "feed", main_line,
                               [tuple(self.pos[:6]), tuple(target[:6])], self.feed, self.tool))
            self.pos = target
        if exit_comp:
            exit_mv = self.comp_buf.pop() if self.comp_buf else None
            self._flush_comp(exit_mv)
            self.comp = None
        return False

    # -- Werkzeugradiuskorrektur G41/G42 (wie LinuxCNC: Außenecken Bogen, Innenecken Schnittpunkt)
    def _flush_comp(self, exit_mv):
        buf, self.comp_buf = self.comp_buf, []
        comp, self.comp = self.comp, None
        if not buf:
            if exit_mv:
                self.res.moves.append(exit_mv)
            return
        side, rad = comp
        verts = [(buf[0].points[0], buf[0].line, buf[0].kind, buf[0].feed)]
        for mv in buf:
            for q in mv.points[1:]:
                verts.append((q, mv.line, mv.kind, mv.feed))
        pts = [v[0] for v in verts]
        segs = []  # (i0, i1, d, n)
        i0 = 0
        for i in range(1, len(pts)):
            dx, dy = pts[i][0] - pts[i0][0], pts[i][1] - pts[i0][1]
            ln = math.hypot(dx, dy)
            if ln < 1e-7:
                continue
            d = (dx / ln, dy / ln)
            n = (-d[1] * side, d[0] * side)
            segs.append((i0, i, d, n))
            i0 = i
        out = []  # (punkt, zeile, art, vorschub)

        def off(i, n):
            p = pts[i]
            return (p[0] + n[0] * rad, p[1] + n[1] * rad) + tuple(p[2:])

        cur = pts[0]
        for k, (a, b, d, n) in enumerate(segs):
            end = off(b, n)
            if k + 1 < len(segs):
                a2, b2, d2, n2 = segs[k + 1]
                cross = d[0] * d2[1] - d[1] * d2[0]
                convex = cross * side < -1e-9
                if convex:
                    out.append((end, verts[b][1], verts[b][2], verts[b][3]))
                    st = off(b, n2)
                    c = pts[b]
                    a0 = math.atan2(end[1] - c[1], end[0] - c[0])
                    a1 = math.atan2(st[1] - c[1], st[0] - c[0])
                    sw = a1 - a0
                    while sw > math.pi:
                        sw -= 2 * math.pi
                    while sw < -math.pi:
                        sw += 2 * math.pi
                    nseg = max(1, int(abs(sw) / self.arc_seg))
                    for j in range(1, nseg + 1):
                        aa = a0 + sw * j / nseg
                        out.append(((c[0] + rad * math.cos(aa), c[1] + rad * math.sin(aa)) + tuple(c[2:]),
                                    verts[b][1], "arc", verts[b][3]))
                    continue
                if abs(cross) > 1e-9:  # Innenecke: Schnittpunkt der versetzten Geraden
                    p1 = off(a, n)
                    q1 = off(a2, n2)
                    den = d[0] * d2[1] - d[1] * d2[0]
                    t = ((q1[0] - p1[0]) * d2[1] - (q1[1] - p1[1]) * d2[0]) / den
                    end = (p1[0] + d[0] * t, p1[1] + d[1] * t) + tuple(pts[b][2:])
            out.append((end, verts[b][1], verts[b][2], verts[b][3]))
        prev = cur
        for pt, line, kind, feed in out:
            self.res.moves.append(Move("rapid" if kind == "rapid" else "feed", line, [tuple(prev[:6]), tuple(pt[:6])],
                                       feed, self.tool))
            prev = pt
        if exit_mv:
            exit_mv.points[0] = tuple(prev[:6])
            self.res.moves.append(exit_mv)

    def _arc(self, target, ij, r, line):
        if self.plane != 17:
            raise ValueError("Bögen vorerst nur in G17")
        sx, sy = self.pos[0], self.pos[1]
        ex, ey = target[0], target[1]
        cw = self.motion == 2
        if r is not None:
            dx, dy = ex - sx, ey - sy
            d = math.hypot(dx, dy)
            if d < 1e-9 or abs(r) < d / 2 - 1e-6:
                raise ValueError("Radius zu klein für Bogen")
            h = math.sqrt(max(r * r - d * d / 4, 0))
            mx, my = (sx + ex) / 2, (sy + ey) / 2
            # LinuxCNC: R>0 kleiner Bogen, R<0 großer Bogen
            sgn = (1 if cw else -1) * (1 if r > 0 else -1)
            cx, cy = mx + sgn * h * dy / d, my - sgn * h * dx / d
        else:
            cx, cy = sx + ij.get("I", 0.0), sy + ij.get("J", 0.0)
        a0 = math.atan2(sy - cy, sx - cx)
        a1 = math.atan2(ey - cy, ex - cx)
        rad = math.hypot(sx - cx, sy - cy)
        if cw:
            sweep = a0 - a1
            if sweep <= 1e-9:
                sweep += 2 * math.pi
            sweep = -sweep
        else:
            sweep = a1 - a0
            if sweep <= 1e-9:
                sweep += 2 * math.pi
        seg = self.arc_seg if self.comp is None else math.radians(0.5)  # unter G41/G42 feiner (Eckpunkte genau)
        n = max(2, int(abs(sweep) / seg) + 1)
        pts = []
        for i in range(n + 1):
            t = i / n
            a = a0 + sweep * t
            p = list(self.pos[:6])
            p[0] = cx + rad * math.cos(a)
            p[1] = cy + rad * math.sin(a)
            for k in range(2, 6):
                p[k] = self.pos[k] + (target[k] - self.pos[k]) * t
            pts.append(tuple(p))
        pts[-1] = tuple(target[:6])
        self._add(Move("arc", line, pts, self.feed, self.tool))

    def _add(self, mv: Move):
        if len(self.res.moves) >= self.max_moves:
            raise ValueError("Zu viele Bewegungen für die Vorschau")
        mv.start_known = self.known
        self.known = True
        if self.comp is not None:
            self.comp_buf.append(mv)
            return
        self.res.moves.append(mv)

    def _bounds(self):
        pts = [p for m in self.res.moves if m.kind != "rapid" for p in m.points]
        if not pts:
            pts = [p for m in self.res.moves for p in m.points]
        if pts:
            self.res.bounds = (
                tuple(min(p[i] for p in pts) for i in range(3)),
                tuple(max(p[i] for p in pts) for i in range(3)),
            )


def trace(text: str, subroutine_path: list[str] | None = None, path: str = "") -> TraceResult:
    return Tracer(subroutine_path).trace_text(text, path)
