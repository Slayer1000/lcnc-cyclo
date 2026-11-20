"""Erkannte Features → Dialog-Sätze (ohne Satznummern; das Programm nummeriert danach neu).

Jede eingefügte Bearbeitung beginnt mit einer Markierungszeile

    ; CAD Bohrung Ø8 x6 #1a2b3c4d,5e6f7a8b

``#…`` sind die Kennungen der Features (aus ihrer Geometrie). Das Zyklusformular zeigt damit,
dass die Werte aus dem Modell stammen, und nach einer Modelländerung prüft Cyclo, ob es die
Geometrie noch gibt. Die Programmkopfzeile ``; CAD-MODELL "teil.step" … PRUEF <sha1>`` merkt
sich Datei und Lage.
"""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass

from ..dialog import CYCLES
from ..i18n import N_
from ..dialog.cycles import _fmt_default
from .features import Contour, ContourFeature, Hole, PlaneFace, Pocket

MARK_RE = re.compile(r";\s*CAD\s+(?P<what>[^#]*?)\s*#(?P<sig>[0-9a-f,]+)\s*$", re.I)
MODEL_RE = re.compile(r';\s*CAD-MODELL\s+"(?P<path>[^"]*)"(?P<rest>.*)$', re.I)

# Bohrzyklen: welcher Q-Wert bekommt was
DRILL_CYCLES = {
    200: N_("Bohren"), 201: N_("Reiben"), 203: N_("Universalbohren"), 205: N_("Universal-Tiefbohren"),
    208: N_("Bohrfräsen"), 240: N_("Zentrieren"), 207: N_("Gewindebohren"), 209: N_("Gewindebohren Spanbruch"),
    262: N_("Gewindefräsen"),
}
THREAD_CYCLES = (207, 209, 262)
HOLE_POCKET_D = 12.0      # ab diesem Ø werden Bohrungen auch als Kreistasche (252) angeboten

# ISO-Regelgewinde: Nenndurchmesser, Steigung, Kernlochbohrer
METRIC = [(1.6, 0.35, 1.25), (2, 0.4, 1.6), (2.5, 0.45, 2.05), (3, 0.5, 2.5), (4, 0.7, 3.3), (5, 0.8, 4.2),
          (6, 1.0, 5.0), (8, 1.25, 6.8), (10, 1.5, 8.5), (12, 1.75, 10.2), (14, 2.0, 12.0), (16, 2.0, 14.0),
          (18, 2.5, 15.5), (20, 2.5, 17.5), (22, 2.5, 19.5), (24, 3.0, 21.0), (27, 3.0, 24.0), (30, 3.5, 26.5)]


def thread_for(d: float):
    """Regelgewinde zu einem Bohrungs-Ø → (Nenn-Ø, Steigung) oder None. Kernloch-Ø geht vor
    (Gewindebohrungen sind im Modell meist als Kernloch gezeichnet), sonst Nenn-Ø."""
    for nom, pitch, core in METRIC:
        if abs(d - core) < 0.06:
            return nom, pitch
    for nom, pitch, core in METRIC:
        if abs(d - nom) < 0.06:
            return nom, pitch
    return None


def _n(v: float) -> str:
    return _fmt_default(round(float(v), 4) + 0.0)


def _xy(v: float) -> str:
    s = f"{float(v):+.4f}".rstrip("0").rstrip(".")
    return "+0" if s in ("+", "-", "-0", "+0") else s


def cycle_text(num: int, values: dict) -> list[str]:
    """CYCL DEF mit allen Parametern des Katalogs; ``values`` überschreibt die Vorgaben."""
    c = CYCLES[num]
    lines = [f"CYCL DEF {c.number} {c.name} ~"]
    for i, p in enumerate(c.params):
        tail = " ~" if i < len(c.params) - 1 else ""
        v = values.get(p.q, p.default)
        if p.mode == "text":
            lines.append(f'  QS{p.q}="{v or ""}" ;{p.label}{tail}')
        else:
            lines.append(f"  Q{p.q}={_n(v)} ;{p.label}{tail}")
    return lines


def marker(what: str, feats) -> str:
    return f"; CAD {what} #" + ",".join(f.signature() for f in feats)


@dataclass
class Snippet:
    """Einzufügende Sätze: ``main`` an der Cursorposition, ``labels`` als Unterprogramme ans Ende."""
    main: list
    labels: list
    title: str = ""


# --------------------------------------------------------------------------- Bohrungen
def _order(pts):
    """Kurzer Weg: nächster Nachbar ab der Ecke links vorne."""
    rest = list(pts)
    if not rest:
        return []
    cur = min(rest, key=lambda p: (p[1], p[0]))
    out = [cur]
    rest.remove(cur)
    while rest:
        cur = min(rest, key=lambda p: math.hypot(p[0] - cur[0], p[1] - cur[1]))
        out.append(cur)
        rest.remove(cur)
    return out


def _circle_pattern(pts):
    """Gleichmäßig verteilte Punkte auf einem Vollkreis → (cx, cy, d, start, n) oder None."""
    n = len(pts)
    if n < 3:
        return None
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    rs = [math.hypot(p[0] - cx, p[1] - cy) for p in pts]
    r = sum(rs) / n
    if r < 1e-3 or max(abs(x - r) for x in rs) > 1e-3:
        return None
    angs = sorted((math.degrees(math.atan2(p[1] - cy, p[0] - cx)) % 360.0) for p in pts)
    step = 360.0 / n
    if any(abs((angs[(i + 1) % n] - angs[i]) % 360.0 - step) > 0.01 for i in range(n)):
        return None
    return cx, cy, 2 * r, angs[0], n


def pattern_lines(pts) -> list[list[str]]:
    """PATTERN DEF-Sätze (je höchstens 9 POS wie an der Steuerung), Kreis als CIRC."""
    circ = _circle_pattern(pts)
    if circ:
        cx, cy, d, start, n = circ
        return [["PATTERN DEF ~",
                 f"  CIRC1 (X{_xy(cx)} Y{_xy(cy)} D{_xy(d)} START{_xy(start)} NUM{n} Z+0)"]]
    pts = _order(pts)
    blocks = []
    for k in range(0, len(pts), 9):
        chunk = pts[k:k + 9]
        lines = ["PATTERN DEF ~"]
        for i, (x, y) in enumerate(chunk, start=1):
            lines.append(f"  POS{i} (X{_xy(x)} Y{_xy(y)} Z+0)" + (" ~" if i < len(chunk) else ""))
        blocks.append(lines)
    return blocks


def holes_snippet(hs: list[Hole], cycle: int = 200, overrides: dict | None = None) -> Snippet:
    """Bohrungen gleichen Ø: je Höhe/Tiefe ein Zyklus mit PATTERN DEF und CYCL CALL PAT.
    cycle 252: große Bohrungen als Kreistasche (Tiefe = zylindrischer Teil)."""
    if cycle == 252:
        return _holes_as_pockets(hs, overrides)
    groups: dict[tuple, list[Hole]] = {}
    for h in hs:
        groups.setdefault((round(h.ztop, 3), round(h.depth if cycle not in THREAD_CYCLES else h.ztop - h.zcyl, 3)),
                          []).append(h)
    main = []
    for (ztop, depth), grp in sorted(groups.items(), key=lambda kv: (-kv[0][0], kv[0][1])):
        d = grp[0].diameter
        v = {201: -depth, 203: ztop}
        th = thread_for(d)
        if cycle == 208:
            v[335] = d
        elif cycle == 240:
            v.update({343: 1, 344: d, 201: -min(depth, d / 2)})
        elif cycle in THREAD_CYCLES and th:
            v[239] = th[1]
            if cycle == 262:
                v[335] = th[0]
        v.update(overrides or {})
        what = f"{DRILL_CYCLES.get(cycle, cycle)} Ø{d:g}"
        if cycle in THREAD_CYCLES and th:
            what = f"{DRILL_CYCLES.get(cycle, cycle)} M{th[0]:g}"
        main.append(marker(f"{what} x{len(grp)}", grp))
        main += cycle_text(cycle, v)
        for blk in pattern_lines([(h.x, h.y) for h in grp]):
            main += blk
            main.append("CYCL CALL PAT FMAX")
    title = f"{DRILL_CYCLES.get(cycle, cycle)} · {len(hs)} Bohrung(en)"
    return Snippet(main, [], title)


def _holes_as_pockets(hs: list[Hole], overrides: dict | None = None) -> Snippet:
    groups: dict[tuple, list[Hole]] = {}
    for h in hs:
        groups.setdefault((round(h.diameter, 4), round(h.ztop, 3), round(h.ztop - h.zcyl, 3)), []).append(h)
    main = []
    for (d, ztop, depth), grp in sorted(groups.items(), key=lambda kv: (-kv[0][1], kv[0][2], kv[0][0])):
        v = {201: -depth, 203: ztop, 223: d}
        v.update(overrides or {})
        main.append(marker(f"Kreistasche Ø{d:g} x{len(grp)}", grp))
        main += cycle_text(252, v)
        for blk in pattern_lines([(h.x, h.y) for h in grp]):
            main += blk
            main.append("CYCL CALL PAT FMAX")
    return Snippet(main, [], f"252 Kreistasche · {len(hs)} Bohrung(en)")


# --------------------------------------------------------------------------- Konturen als LBL
def contour_lines(c: Contour, label: int, comp: str) -> list[str]:
    """LBL n … LBL 0 mit L/CC/C; ``comp`` (RL/RR) steht am ersten Element."""
    out = [f"LBL {label}"]
    x0, y0 = c.start
    els = c.elements
    if len(els) == 1 and els[0][0] == "C":                  # Vollkreis
        _, end, ctr, dr = els[0]
        out.append(f"CC X{_xy(ctr[0])} Y{_xy(ctr[1])}")
        out.append(f"L X{_xy(x0)} Y{_xy(y0)} {comp}")
        out.append(f"C X{_xy(end[0])} Y{_xy(end[1])} DR{'+' if dr > 0 else '-'}")
        out.append("LBL 0")
        return out
    out.append(f"L X{_xy(x0)} Y{_xy(y0)} {comp}")
    for e in els:
        if e[0] == "L":
            out.append(f"L X{_xy(e[1][0])} Y{_xy(e[1][1])}")
        else:
            _, end, ctr, dr = e
            out.append(f"CC X{_xy(ctr[0])} Y{_xy(ctr[1])}")
            out.append(f"C X{_xy(end[0])} Y{_xy(end[1])} DR{'+' if dr > 0 else '-'}")
    out.append("LBL 0")
    return out


def _ccw(c: Contour) -> Contour:
    return c if c.area > 0 else c.reversed()


def _cw(c: Contour) -> Contour:
    return c if c.area < 0 else c.reversed()


def sl_snippet(outline: Contour, islands: list, ztop: float, zfloor: float, first_label: int, what: str,
               feats, overrides: dict | None = None) -> Snippet:
    """SL-Tasche: Kontur 14 + Konturdaten 20 + Räumen 22; Tasche gegen, Inseln im Uhrzeigersinn, RL."""
    labels = []
    nums = []
    n = first_label
    labels += contour_lines(_ccw(outline), n, "RL")
    nums.append(n)
    for isl in islands:
        n += 1
        labels += contour_lines(_cw(isl), n, "RL")
        nums.append(n)
    v20 = {1: -(ztop - zfloor), 5: ztop}
    v20.update(overrides or {})
    main = [marker(what, feats),
            "CYCL DEF 14.0 KONTUR",
            "CYCL DEF 14.1 KONTURLABEL " + " /".join(str(k) for k in nums)]
    main += cycle_text(20, v20)
    main += cycle_text(22, {10: -min(5.0, ztop - zfloor)})
    main.append("CYCL CALL")
    return Snippet(main, labels, what)


def pocket_snippet(p: Pocket, first_label: int = 1, overrides: dict | None = None) -> Snippet:
    v = {201: -p.depth, 203: p.ztop}
    call = f"L X{_xy(p.x)} Y{_xy(p.y)} R0 FMAX M99"
    if p.shape == "rect":
        v.update({218: p.length, 219: p.width, 220: p.radius, 224: p.angle, 367: 0})
        v.update(overrides or {})
        return Snippet([marker(f"Rechtecktasche {p.length:g}x{p.width:g}", [p])] + cycle_text(251, v) + [call],
                       [], "251 Rechtecktasche")
    if p.shape == "circle":
        v[223] = 2 * p.radius
        v.update(overrides or {})
        return Snippet([marker(f"Kreistasche Ø{2 * p.radius:g}", [p])] + cycle_text(252, v) + [call],
                       [], "252 Kreistasche")
    if p.shape == "slot":
        v.update({218: p.length, 219: p.width, 374: p.angle, 367: 0})
        v.update(overrides or {})
        return Snippet([marker(f"Nut {p.length:g}x{p.width:g}", [p])] + cycle_text(253, v) + [call],
                       [], "253 Nut")
    return sl_snippet(p.outline, p.islands, p.ztop, p.zfloor, first_label, "Kontur-Tasche", [p], overrides)


def contour_snippet(cf: ContourFeature, first_label: int = 1, overrides: dict | None = None) -> Snippet:
    """Kontur übernehmen: innen → SL-Tasche (mit Inseln), außen → Konturzug 25 (RR, gegen den Uhrzeiger)."""
    outer = cf.contours[0]
    if cf.inside:
        return sl_snippet(outer, cf.contours[1:], cf.ztop, cf.z, first_label, "Kontur innen", [cf], overrides)
    labels = contour_lines(_ccw(outer), first_label, "RR")
    v = {1: -max(cf.ztop - cf.z, 1.0), 5: cf.ztop}
    v.update(overrides or {})
    main = [marker("Kontur außen", [cf]), "CYCL DEF 14.0 KONTUR", f"CYCL DEF 14.1 KONTURLABEL {first_label}"]
    main += cycle_text(25, v)
    main.append("CYCL CALL")
    return Snippet(main, labels, "25 Konturzug")


def plane_snippet(pf: PlaneFace, stock_top: float | None = None, overrides: dict | None = None) -> Snippet:
    top = stock_top if stock_top is not None and stock_top > pf.z + 1e-6 else pf.z + 1.0
    v = {225: pf.xmin, 226: pf.ymin, 227: top, 386: pf.z, 218: pf.xmax - pf.xmin, 219: pf.ymax - pf.ymin,
         202: min(5.0, max(top - pf.z, 0.1))}
    v.update(overrides or {})
    main = [marker(("Absatz" if pf.step else "Planfläche") + f" Z{pf.z:+g}", [pf])] + cycle_text(232, v)
    main.append("CYCL CALL")
    return Snippet(main, [], "232 Planen")


# --------------------------------------------------------------------------- Programm
def next_label(program: str) -> int:
    nums = [int(m.group(1)) for m in re.finditer(r"^\s*\d*\s*LBL\s+(\d+)\s*$", program, re.M | re.I)]
    return max([0] + nums) + 1


def stock_top(program: str) -> float | None:
    zs = [float(m.group(1)) for m in re.finditer(r"BLK FORM 0\.[12][^\n]*?\bZ([+-]?\d+(?:\.\d*)?)", program, re.I)]
    return max(zs) if zs else None


def model_line(path: str, placement, digest: str, program_path: str | None = None) -> str:
    p = path
    if program_path:
        try:
            rel = os.path.relpath(path, os.path.dirname(os.path.abspath(program_path)))
            if not rel.startswith(".."):
                p = rel
        except ValueError:
            pass
    return f'; CAD-MODELL "{p}" {placement.to_text()} PRUEF {digest[:12]}'


def find_model_line(program: str):
    """→ (Zeilennummer, Pfad, Rest) oder None."""
    for i, line in enumerate(program.splitlines()):
        m = MODEL_RE.search(line)
        if m:
            return i, m.group("path"), m.group("rest")
    return None


def markers(program: str) -> list[tuple[int, str, list[str]]]:
    out = []
    for i, line in enumerate(program.splitlines()):
        m = MARK_RE.search(line)
        if m and not MODEL_RE.search(line):
            out.append((i, m.group("what").strip(), m.group("sig").split(",")))
    return out


def marker_for_block(program: str, line: int):
    """Markierung vor einem Satz (z. B. CYCL DEF): → (Text, Kennungen) oder None.

    Zwischen Markierung und Satz dürfen nur weitere CYCL DEF-Sätze stehen (SL: 14.0, 14.1, 20 …)."""
    lines = program.splitlines()
    k = line - 1
    while k >= 0:
        txt = lines[k]
        m = MARK_RE.search(txt)
        if m and not MODEL_RE.search(txt):
            return m.group("what").strip(), m.group("sig").split(",")
        if k > 0 and lines[k - 1].rstrip().endswith("~"):   # Fortsetzungszeile eines Satzes
            k -= 1
            continue
        if not re.match(r"\s*\d*\s*CYCL DEF", txt, re.I):
            return None
        k -= 1
    return None


_GROUP_RE = re.compile(r"\s*\d*\s*(CYCL DEF|CYCL CALL|PATTERN DEF|L\b.*\bM99\b|;\s*CAD\s)", re.I)


def _block_end(lines, i):
    while i < len(lines) - 1 and lines[i].rstrip().endswith("~"):
        i += 1
    return i


def _group_end(lines, pos, end) -> int:
    """Letzte Zeile des Satzes unter dem Cursor – steht er in einer übernommenen CAD-Bearbeitung
    (Markierung, CYCL DEF, PATTERN DEF, Aufruf), die letzte Zeile dieser ganzen Gruppe."""
    last = _block_end(lines, pos)
    if not _GROUP_RE.match(lines[pos]):
        return last
    k = pos                                       # gehört der Satz zu einer Gruppe mit Markierung?
    while k >= 0 and (_GROUP_RE.match(lines[k]) or (k > 0 and lines[k - 1].rstrip().endswith("~"))):
        if MARK_RE.search(lines[k]) and not MODEL_RE.search(lines[k]):
            break
        k -= 1
    if k < 0 or not MARK_RE.search(lines[k]):
        return last
    i = last + 1
    while i < end and _GROUP_RE.match(lines[i]) and not MARK_RE.search(lines[i]):
        last = _block_end(lines, i)
        i = last + 1
    return last


def insert_into(program: str, cursor_line: int, snip: Snippet, header: str | None = None) -> tuple[str, int]:
    """Sätze einfügen (hinter dem Satz unter dem Cursor, LBLs vor END PGM, Kopfzeile nach BLK FORM).
    → (neuer Text ohne Nummerierung, Zeile der ersten eingefügten Zeile)."""
    from ..dialog.format import renumber

    lines = program.splitlines()
    if header is not None:
        found = find_model_line(program)
        if found:
            lines[found[0]] = header
        else:
            at = 0
            for i, l in enumerate(lines):
                if re.search(r"BEGIN PGM|BLK FORM", l, re.I):
                    at = i + 1
                    while at < len(lines) and lines[at - 1].rstrip().endswith("~"):
                        at += 1
            lines.insert(at, header)
            if cursor_line >= at:
                cursor_line += 1
    end = next((i for i in range(len(lines) - 1, -1, -1) if re.search(r"END PGM", lines[i], re.I)), len(lines))
    pos = min(max(cursor_line, 0), max(len(lines) - 1, 0))
    while pos > 0 and lines[pos - 1].rstrip().endswith("~"):    # Cursor in einer Fortsetzungszeile
        pos -= 1
    pos = _group_end(lines, pos, end)
    pos = min(pos + 1, end)
    if snip.labels:
        # LBLs nach dem Programmende (M30) – vor END PGM; ohne M30 liefen sie sonst mit
        has_end = any(re.search(r"\bM(30|2)\b", l, re.I) and not l.lstrip().startswith(";") for l in lines[:end])
        lines[end:end] = ([] if has_end else ["M30"]) + snip.labels
    lines[pos:pos] = snip.main
    return renumber("\n".join(lines) + "\n"), pos
