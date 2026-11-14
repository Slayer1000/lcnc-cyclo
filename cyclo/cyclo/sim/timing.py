"""Bearbeitungszeit und Zeitachse für den Programm-Test.

Vereinfachtes Modell: Vorschubbewegungen mit dem programmierten Vorschub, Eilgang mit der
maximalen Achsgeschwindigkeit der Maschine (INI ``[TRAJ] MAX_LINEAR_VELOCITY``), Verweilzeiten
(G4) und eine feste Zeit je Werkzeugwechsel. Beschleunigungen bleiben unberücksichtigt – die
echte Zeit ist bei vielen kurzen Bewegungen daher etwas länger.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


def move_length(mv) -> float:
    L = 0.0
    pts = mv.points
    for a, b in zip(pts, pts[1:]):
        L += math.dist(a[:3], b[:3])
    return L


@dataclass
class Timeline:
    starts: list = field(default_factory=list)   # Startzeit jeder Bewegung (s)
    durations: list = field(default_factory=list)
    total: float = 0.0
    feed_time: float = 0.0
    rapid_time: float = 0.0
    other_time: float = 0.0                       # Verweilzeit, Werkzeugwechsel
    per_tool: dict = field(default_factory=dict)  # T -> Sekunden
    stops: dict = field(default_factory=dict)     # Bewegungsindex -> (Art, G-Code-Zeile) vor dieser Bewegung

    def index_at(self, t: float) -> int:
        """Index der Bewegung, die zur Zeit t läuft (len = fertig)."""
        import bisect

        i = bisect.bisect_right(self.starts, t) - 1
        if i < 0:
            return 0
        if i >= len(self.starts):
            return len(self.starts)
        if t >= self.starts[i] + self.durations[i] and i == len(self.starts) - 1:
            return len(self.starts)
        return i


def build_timeline(moves, events=(), rapid_mm_min: float = 10000.0, toolchange_s: float = 10.0) -> Timeline:
    tl = Timeline()
    ev_by_idx: dict[int, list] = {}
    for idx, kind, val, line in events or ():
        ev_by_idx.setdefault(idx, []).append((kind, val, line))
    t = 0.0
    for i, mv in enumerate(moves):
        for kind, val, line in ev_by_idx.get(i, ()):
            if kind == "dwell":
                t += max(0.0, val)
                tl.other_time += max(0.0, val)
            elif kind == "toolchange":
                t += toolchange_s
                tl.other_time += toolchange_s
            elif kind in ("stop", "optstop"):
                tl.stops[i] = (kind, line)
        L = move_length(mv)
        if mv.kind == "rapid":
            v = rapid_mm_min
        else:
            v = mv.feed if mv.feed and mv.feed > 0 else rapid_mm_min
        d = L / v * 60.0 if v > 0 else 0.0
        tl.starts.append(t)
        tl.durations.append(d)
        t += d
        if mv.kind == "rapid":
            tl.rapid_time += d
        else:
            tl.feed_time += d
        tl.per_tool[mv.tool] = tl.per_tool.get(mv.tool, 0.0) + d
    for kind, val, line in ev_by_idx.get(len(moves), ()):
        if kind == "dwell":
            t += max(0.0, val)
            tl.other_time += max(0.0, val)
    tl.total = t
    return tl


def fmt_time(s: float) -> str:
    s = int(round(s))
    h, rest = divmod(s, 3600)
    m, sec = divmod(rest, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"
