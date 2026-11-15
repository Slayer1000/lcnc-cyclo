"""Vorschau mit dem Original-Interpreter von LinuxCNC (Modul ``gcode``, wie Axis).

Ist LinuxCNC installiert, wird die Werkzeugbahn für Simulation, Abtrag und Prüfungen
mit demselben Interpreter berechnet, der die Maschine steuert (inkl. Radiuskorrektur,
Remaps, Unterprogrammen aus dem SUBROUTINE_PATH). Ohne LinuxCNC übernimmt
``tracer.py``; beide werden in den Tests gegeneinander geprüft.

Genutzt wird die Renderer-Schnittstelle ``gcode.RendererCanon`` (LinuxCNC master): der
Interpreter baut die Bahn in C++ und übergibt sie als Ganzes (Vertices mit Zeile, Art,
Werkzeug und Achspositionen). Positionen kommen in Zoll (intern) und werden hier in mm
umgerechnet.

STAND (experimentell, in der Oberfläche noch nicht aktiv):
  * funktioniert für Programme ohne Werkzeugwechsel (mit gesetzter LinuxCNC-Umgebung,
    INI_FILE_NAME und Arbeitsverzeichnis = Konfigurationsordner)
  * ``M6``/``G43`` führt mit LinuxCNC master (11/2026) zu einem Absturz im C++-Teil von
    gcode.parse – Ursache noch offen. Der Abgleich mit dem Original-Interpreter läuft
    deshalb über das Programm ``rs274`` (tests/test_against_linuxcnc.py, test_cycles.py).
"""

from __future__ import annotations

from ..i18n import _t

import os
import tempfile

from .tracer import Move, TraceResult

try:  # nur mit installiertem LinuxCNC verfügbar
    import gcode
    from rs274.glcanon_bake import ProgramGeometry

    AVAILABLE = hasattr(gcode, "RendererCanon")
except Exception:  # pragma: no cover
    AVAILABLE = False

KIND_TRAVERSE, KIND_FEED, KIND_ARC = 0, 1, 2
KIND_MASK, TOOL_SHIFT, TOOL_MASK = 0xFF, 8, 0xFFFF


if AVAILABLE:

    class _Canon(gcode.RendererCanon):
        arcdivision = 32

        def __init__(self, tools: dict, axes="XYZ"):
            self.program_geometry = ProgramGeometry(geometry="XYZ", want_axis_positions=True)
            self.program = None
            self.tools = tools
            self.messages = []
            fd, self.parameter_file = tempfile.mkstemp(suffix=".var")
            os.close(fd)

        def adopt_geometry(self, program):
            self.program = program

        # gewöhnliches Canon-Protokoll -------------------------------------------
        def next_line(self, st):
            pass

        def comment(self, text):
            if text.lower().startswith(("msg,", "debug,")):
                self.messages.append(text.split(",", 1)[1])

        def message(self, text):
            self.messages.append(text)

        def change_tool(self, pocket):
            pass

        def check_abort(self):
            return False

        def get_external_angular_units(self):
            return 1.0

        def get_external_length_units(self):
            return 1.0

        def get_axis_mask(self):
            return 0x1FF

        def get_block_delete(self):
            return False

        def get_tool(self, pocket):
            d = self.tools.get(pocket, {})
            return (pocket, 0.0, 0.0, float(d.get("L", 0.0)), 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                    2 * float(d.get("R", 0.0)), 0.0, 0.0, 0, pocket)


def trace_lcnc(path: str, tools: dict | None = None, initcode: str = "") -> TraceResult:
    """G-Code-Datei mit dem LinuxCNC-Interpreter in Bewegungen zerlegen."""
    if not AVAILABLE:
        raise RuntimeError(_t("LinuxCNC-Modul gcode nicht verfügbar"))
    import numpy as np

    canon = _Canon(tools or {})
    try:
        result, line = gcode.parse(path, canon, "G21", initcode or "")
    finally:
        try:
            os.unlink(canon.parameter_file)
        except OSError:
            pass
    res = TraceResult()
    if result > gcode.MIN_ERROR:
        res.errors.append(_t('Zeile {0}: {1}').format(line, gcode.strerror(result)))
    prog = canon.program
    if prog is None or prog.n_vertices == 0:
        return res
    pos = np.asarray(prog.positions(0), dtype=float).reshape(-1, 3)
    attrs = np.asarray(prog.attrs(), dtype=np.uint32).reshape(-1, 2)
    try:
        ax = np.asarray(prog.axis_positions(), dtype=float).reshape(pos.shape[0], -1)
        letters = prog.axes
    except Exception:
        ax, letters = pos, "XYZ"
    full = np.zeros((pos.shape[0], 6))
    for k, a in enumerate(letters):
        i = "XYZABC".find(a.upper())
        if 0 <= i < 6:
            full[:, i] = ax[:, k]
    if "X" not in letters.upper():
        full[:, :3] = pos
    kinds = attrs[:, 1] & KIND_MASK
    toolno = (attrs[:, 1] >> TOOL_SHIFT) & TOOL_MASK
    for i in range(1, pos.shape[0]):
        k = int(kinds[i])
        if k not in (KIND_TRAVERSE, KIND_FEED, KIND_ARC):
            continue
        kind = "rapid" if k == KIND_TRAVERSE else ("arc" if k == KIND_ARC else "feed")
        line = int(attrs[i, 0]) - 1  # 0-basiert wie der Tracer
        mm = np.array([25.4, 25.4, 25.4, 1, 1, 1])  # Vorschau rechnet intern in Zoll
        p0, p1 = tuple(full[i - 1] * mm), tuple(full[i] * mm)
        if res.moves and res.moves[-1].line == line and res.moves[-1].kind == kind and res.moves[-1].points[-1] == p0:
            res.moves[-1].points.append(p1)
        else:
            res.moves.append(Move(kind, line, [p0, p1], 0.0, int(toolno[i])))
    res.messages = canon.messages
    pts = [p for m in res.moves if m.kind != "rapid" for p in m.points] or [p for m in res.moves for p in m.points]
    if pts:
        res.bounds = (tuple(min(p[i] for p in pts) for i in range(3)), tuple(max(p[i] for p in pts) for i in range(3)))
    return res
