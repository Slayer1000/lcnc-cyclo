"""Maschinenansicht mit OpenGL (Tiefenpuffer, weiche Normalen, Kanten) – gezeichnet in ein Bild.

Die Projektion macht weiter ``SimView`` (dieselbe wie für Bahnen und Beschriftung); hier werden nur
die fertig projizierten Dreiecke mit Tiefenpuffer gerastert. Gibt es kein OpenGL (z. B. ohne
Grafik im Test), liefert ``available()`` False und die Ansicht zeichnet wie bisher mit QPainter.
"""

from __future__ import annotations

import numpy as np

CREASE = np.cos(np.radians(32.0))    # flacher als 32° zwischen Flächen: weich schattieren, sonst Kante
_PREP: dict = {}


def prepare(tris: np.ndarray):
    """Je Netz einmal: Dreiecke nach außen ausrichten, Normalen je Ecke (weich bis zur Kantengrenze),
    Kanten (Linienstücke) an scharfen Knicken und Rändern.  -> (tris, normals (N,3,3), edges (M,2,3))"""
    key = (tris.shape, hash(tris[:64].tobytes()), float(tris.sum()))
    if key in _PREP:
        return _PREP[key]
    t = np.ascontiguousarray(tris, dtype=np.float64).reshape(-1, 3, 3)
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    # Umlaufsinn: geschlossene Körper mit negativem Volumen sind innen-orientiert -> umdrehen
    vol = float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum())
    if vol < 0:
        t = t[:, ::-1].copy()
        fn = -fn
    ln = np.linalg.norm(fn, axis=1)
    ln[ln == 0] = 1.0
    fn = fn / ln[:, None]
    V, inv = np.unique(np.round(t.reshape(-1, 3), 3), axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    F = inv.reshape(-1, 3)
    # Normale je Ecke: Mittel der Nachbarflächen am selben Punkt, die weniger als CREASE abknicken
    # (flächengewichtet) – runde Flächen weich, Kanten bleiben scharf
    fw = fn * ln[:, None]
    corner_face = np.repeat(np.arange(len(F)), 3)
    order = np.argsort(inv, kind="stable")
    vs = inv[order]
    bounds = np.flatnonzero(np.diff(vs)) + 1
    cn = np.repeat(fn, 3, axis=0).copy()
    for grp in np.split(order, bounds):
        if len(grp) < 2:
            continue
        f = corner_face[grp]
        nn = fn[f]
        close = (nn @ nn.T) >= CREASE
        acc = close.astype(float) @ fw[f]
        cn[grp] = acc / np.maximum(np.linalg.norm(acc, axis=1), 1e-12)[:, None]
    cn = cn.reshape(-1, 3, 3)
    # Kanten: Nachbarflächen mit großem Knick oder offene Ränder
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    fi = np.tile(np.arange(len(F)), 3)
    es = np.sort(e, axis=1)
    order = np.lexsort((es[:, 1], es[:, 0]))
    es, fi = es[order], fi[order]
    same = np.all(es[1:] == es[:-1], axis=1)
    edges = []
    i = 0
    n = len(es)
    while i < n:
        if i + 1 < n and same[i]:
            if float(fn[fi[i]] @ fn[fi[i + 1]]) < CREASE:
                edges.append(es[i])
            i += 2
        else:
            edges.append(es[i])                           # Rand
            i += 1
    E = V[np.asarray(edges, dtype=np.int64)] if edges else np.zeros((0, 2, 3))
    out = (t, cn, E)
    _PREP[key] = out
    return out


class GLRenderer:
    """Offscreen-OpenGL: projizierte Dreiecke (Bildschirm-x/y + Tiefe) mit Farben je Ecke -> QImage."""

    def __init__(self):
        self.ctx = None
        self.surface = None
        self.fbo = None
        self.ok = None

    def available(self) -> bool:
        if self.ok is None:
            try:
                from OpenGL import GL  # noqa: F401
                from PyQt5.QtGui import QOffscreenSurface, QOpenGLContext, QSurfaceFormat

                fmt = QSurfaceFormat()
                fmt.setDepthBufferSize(24)
                ctx = QOpenGLContext()
                ctx.setFormat(fmt)
                if not ctx.create():
                    raise RuntimeError("kein OpenGL-Kontext")
                surf = QOffscreenSurface()
                surf.setFormat(ctx.format())
                surf.create()
                if not surf.isValid() or not ctx.makeCurrent(surf):
                    raise RuntimeError("Offscreen-Fläche geht nicht")
                self.ctx, self.surface, self.ok = ctx, surf, True
            except Exception:                                # noqa: BLE001 – dann eben QPainter
                self.ok = False
        return bool(self.ok)

    def render(self, w: int, h: int, pos: np.ndarray, col: np.ndarray, lines: np.ndarray | None,
               bg, line_rgba=(0.0, 0.0, 0.0, 0.55)):
        """pos: (N,3) NDC je Ecke (x, y, z ∈ −1…1, z klein = vorn), col: (N,3) 0…1, lines: (M,3) NDC."""
        from OpenGL import GL
        from PyQt5.QtGui import QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat

        if not self.ctx.makeCurrent(self.surface):
            self.ok = False
            return None
        if self.fbo is None or self.fbo.width() != w or self.fbo.height() != h:
            fmt = QOpenGLFramebufferObjectFormat()
            fmt.setAttachment(QOpenGLFramebufferObject.Depth)
            fmt.setSamples(4)
            self.fbo = QOpenGLFramebufferObject(max(w, 1), max(h, 1), fmt)
        self.fbo.bind()
        GL.glViewport(0, 0, w, h)
        GL.glClearColor(bg.redF(), bg.greenF(), bg.blueF(), 1.0)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glDepthFunc(GL.GL_LEQUAL)
        GL.glDisable(GL.GL_CULL_FACE)
        GL.glDisable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_POLYGON_OFFSET_FILL)
        GL.glPolygonOffset(1.0, 1.0)
        GL.glEnableClientState(GL.GL_VERTEX_ARRAY)
        GL.glEnableClientState(GL.GL_COLOR_ARRAY)
        p = np.ascontiguousarray(pos, dtype=np.float32)
        c = np.ascontiguousarray(col, dtype=np.float32)
        GL.glVertexPointer(3, GL.GL_FLOAT, 0, p)
        GL.glColorPointer(3, GL.GL_FLOAT, 0, c)
        GL.glDrawArrays(GL.GL_TRIANGLES, 0, len(p))
        GL.glDisableClientState(GL.GL_COLOR_ARRAY)
        GL.glDisable(GL.GL_POLYGON_OFFSET_FILL)
        if lines is not None and len(lines):
            GL.glEnable(GL.GL_BLEND)
            GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
            GL.glEnable(GL.GL_LINE_SMOOTH)
            GL.glLineWidth(1.0)
            GL.glColor4f(*line_rgba)
            ln = np.ascontiguousarray(lines, dtype=np.float32)
            GL.glVertexPointer(3, GL.GL_FLOAT, 0, ln)
            GL.glDrawArrays(GL.GL_LINES, 0, len(ln))
            GL.glDisable(GL.GL_BLEND)
        GL.glDisableClientState(GL.GL_VERTEX_ARRAY)
        GL.glFinish()
        self.fbo.release()
        img = self.fbo.toImage()
        self.ctx.doneCurrent()
        return img
