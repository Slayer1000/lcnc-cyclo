"""Maschinenkalibrierung mit Kalibrieraufbau (Alu-Klotz + Messkugel).

Ablauf (Manuell → Kalibrieren):

1. Aufbau beschreiben: Klotz (Länge X, Breite Y, Höhe Z), Planfläche auf dem Klotz, Messkugel
   (Durchmesser, Mittelpunkt relativ zur Klotzecke X−/Y−/Oberkante, Stiel).
2. Aufbau einmessen: Ecke X−/Y− und Oberkante antasten -> Lage in Maschinenkoordinaten; der
   Aufbau erscheint damit in der Maschinenansicht der Simulation.
3. Planfräsen: mit einem vermessenen Kalibrierfräser wird die Planfläche um ``depth`` abgefräst
   (Programm wird erzeugt) -> Fläche mit genau bekannter Höhe.
4. Tasterlänge: Taster auf die gefräste Fläche antasten -> L des Tasters.
5. Taster an der Kugel kalibrieren: Kugel antasten (oben + 4 Punkte am Äquator) -> Kugelmitte und
   wirksamer Kugelradius des Tasters.
6. Kinematik: Kugel bei mehreren B-Winkeln (TCP an) antasten; aus der Wanderung der Kugelmitte
   folgen Fehler der Pivot-Länge und des B-Nullpunkts (:func:`solve_pivot`).

"Maschinenpunkt" heißt hier: Lage eines Punkts als Maschinenkoordinate, also aktiver Bezugspunkt
plus Nullpunktverschiebung (G5x) – unabhängig vom gewählten Bezugspunkt.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass, field

from .i18n import tr as _t


@dataclass
class Fixture:
    block: tuple = (120.0, 80.0, 40.0)          # Klotz X, Y, Z
    face: tuple = (5.0, 5.0, 60.0, 70.0)         # Planfläche auf dem Klotz: x0, y0, Länge X, Breite Y
    depth: float = 0.2                          # Abfräsen um
    sphere_d: float = 25.0                      # Kugeldurchmesser (Kalibrierschein)
    sphere: tuple = (95.0, 40.0, 60.0)          # Kugelmitte relativ zur Klotzecke X−/Y−/Oberkante
    stem_d: float = 10.0                        # Stieldurchmesser
    corner: tuple | None = None                 # gemessene Klotzecke X−/Y−/Oberkante (Maschinenpunkt)
    face_z: float | None = None                 # Höhe der gefrästen Fläche (Maschinenpunkt)
    sphere_center: tuple | None = None          # gemessene Kugelmitte (Maschinenpunkt, B=0)
    cal_tool: int | None = None                 # Kalibrierfräser (Werkzeugnummer)
    history: list = field(default_factory=list)  # Protokoll

    @classmethod
    def load(cls, path):
        f = cls()
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                d = json.load(fh)
            for k, v in d.items():
                if hasattr(f, k):
                    setattr(f, k, tuple(v) if isinstance(v, list) and k not in ("history",) else v)
        return f

    def save(self, path):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(asdict(self), fh, indent=1, ensure_ascii=False)
        os.replace(path + ".tmp", path)

    def check(self) -> list[str]:
        """Plausibilität: Planfläche auf dem Klotz, Kugelstiel nicht in der Planfläche."""
        out = []
        bx, by, bz = self.block
        x0, y0, fw, fh = self.face
        if min(bx, by, bz, fw, fh, self.sphere_d, self.depth) <= 0:
            out.append(_t("Maße müssen größer 0 sein"))
        if x0 < 0 or y0 < 0 or x0 + fw > bx + 1e-9 or y0 + fh > by + 1e-9:
            out.append(_t("Die Planfläche liegt nicht ganz auf dem Klotz"))
        sx, sy, sz = self.sphere
        r = self.stem_d / 2 + 2.0
        if x0 - r < sx < x0 + fw + r and y0 - r < sy < y0 + fh + r:
            out.append(_t("Kugel bzw. Stiel steht in der Planfläche – Fräser würde ihn treffen"))
        if sz <= self.sphere_d / 2:
            out.append(_t("Kugelmitte liegt nicht über dem Klotz (Z zu klein)"))
        return out

    def sphere_machine(self):
        """Erwartete Kugelmitte (Maschinenpunkt) aus Ecke + Maßen, sonst None."""
        if self.sphere_center:
            return tuple(self.sphere_center)
        if not self.corner:
            return None
        return tuple(self.corner[i] + self.sphere[i] for i in range(3))


# ---------------------------------------------------------------- Planfräsprogramm
def face_program(fx: Fixture, tool: int, s: int, f: int, name="KALIBRIERUNG_PLANEN") -> str:
    """Planfräsen der Planfläche (Zyklus 233) im Bezugspunkt Klotzecke X−/Y−, Z0 = Oberkante."""
    bx, by, bz = fx.block
    x0, y0, fw, fh = fx.face
    d = fx.depth
    lines = [
        f"BEGIN PGM {name} MM",
        f"BLK FORM 0.1 Z X+0 Y+0 Z-{bz:g}",
        f"BLK FORM 0.2 X+{bx:g} Y+{by:g} Z+0",
        f"* - {_t('Kalibrieraufbau: Planfläche abfräsen')}",
        f"TOOL CALL {tool} Z S{s} F{f}",
        "L Z+100 R0 FMAX M3",
        "CYCL DEF 233 PLANEN MIT WAENDEN ~",
        "  Q215=+0 ;Umfang ~", "  Q389=+0 ;Strategie ~", "  Q350=+1 ;Fräsrichtung ~",
        f"  Q218=+{fw:g} ;Länge ~", f"  Q219=+{fh:g} ;Breite ~",
        "  Q227=+0 ;Start Z ~", f"  Q386=-{d:g} ;Ende Z ~", "  Q369=+0 ;Aufmaß Boden ~",
        f"  Q202=+{d:g} ;Zustellung ~", "  Q370=+1 ;Max. Überlappung ~",
        f"  Q207=+{f} ;Vorschub Fräsen ~", f"  Q385=+{f} ;Vorschub Schlichten ~",
        "  Q253=+1000 ;Vorschub Positionieren ~", "  Q357=+2 ;Seitenabstand ~", "  Q200=+2 ;Sicherheitsabstand ~",
        "  Q204=+50 ;2. Sicherheitsabstand ~", "  Q347=+0 ;Begrenzung 1 ~", "  Q348=+0 ;Begrenzung 2 ~",
        "  Q349=+0 ;Begrenzung 3 ~", "  Q220=+0 ;Eckenradius ~", "  Q368=+0 ;Aufmaß seitlich ~",
        "  Q338=+0 ;Zustellung Schlichten ~", "  Q367=+0 ;Flächenlage",
        f"L X+{x0:g} Y+{y0:g} R0 FMAX M99",
        "L Z+100 R0 FMAX M5",
        f"END PGM {name} MM",
    ]
    return "\n".join(f"{i} {ln}" if not ln.startswith("  ") else ln for i, ln in _numbered(lines))


def _numbered(lines):
    n = 0
    for ln in lines:
        if ln.startswith("  "):
            yield None, ln
        else:
            yield n, ln
            n += 1


# ---------------------------------------------------------------- Kugel
def fit_sphere(pts) -> tuple[tuple, float]:
    """Kugel durch ≥4 Punkte (Ausgleich): -> ((cx, cy, cz), r)."""
    import numpy as np

    P = np.asarray(pts, dtype=float)
    if len(P) < 4:
        raise ValueError(_t("Für eine Kugel sind mindestens 4 Punkte nötig"))
    A = np.c_[2 * P, np.ones(len(P))]
    b = (P ** 2).sum(axis=1)
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    c = sol[:3]
    r2 = sol[3] + (c ** 2).sum()
    if r2 <= 0 or np.linalg.matrix_rank(A) < 4:
        raise ValueError(_t("Punkte bestimmen keine Kugel"))
    return tuple(float(v) for v in c), float(math.sqrt(r2))


# ---------------------------------------------------------------- Kinematik (Schwenkkopf B um Y)
def solve_pivot(samples, L: float, b_direction: float = 1.0) -> dict:
    """Pivot-Länge- und B-Nullpunktfehler aus der Wanderung der Kugelmitte.

    samples: [(B in Grad, (dx, dz))] – gemessene Kugelmitte minus Mitte bei B=0, mit TCP gemessen.
    L: Pivot-Länge + Werkzeuglänge (wie in der Kinematik).
    Modell (linear): Spitze x = s·L·sin B, z = L·(1 − cos B). Ist die wahre Pivot-Länge um dP größer
    und der wahre Winkel um dB (rad) verdreht, wandert die gemessene Kugelmitte um
        dx = −s·(dP·sin B + L·cos B·dB) + s·L·dB,   dz = −(dP·(1 − cos B) + L·sin B·dB)
    (die Messung bei B=0 ist Bezug). Ergebnis: {"dP", "dB_deg", "rms"}.
    """
    import numpy as np

    s = -1.0 if b_direction < 0 else 1.0
    rows, rhs = [], []
    for b_deg, (dx, dz) in samples:
        b = math.radians(b_deg)
        rows.append([-s * math.sin(b), -s * L * (math.cos(b) - 1.0)])
        rhs.append(dx)
        rows.append([-(1.0 - math.cos(b)), -L * math.sin(b)])
        rhs.append(dz)
    A, y = np.array(rows), np.array(rhs)
    if len(samples) < 2 or np.linalg.matrix_rank(A) < 2:
        raise ValueError(_t("Zu wenige oder zu ähnliche B-Winkel"))
    sol, *_ = np.linalg.lstsq(A, y, rcond=None)
    res = A @ sol - y
    return {"dP": float(sol[0]), "dB_deg": float(math.degrees(sol[1])), "rms": float(np.sqrt((res ** 2).mean()))}
