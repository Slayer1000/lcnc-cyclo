"""Manuell → AMC (Automated Machine Calibration): Kalibrieraufbau, Tasterlänge über gefräste Fläche, Taster an der Kugel,
Kinematik (Schwenkkopf B) an der Messkugel."""

from __future__ import annotations

import os

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QComboBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QStackedWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .. import kincalib as K
from ..i18n import N_, _t
from .frame import Workspace

STEPS = [
    ("setup", N_("1  Aufbau beschreiben")),
    ("locate", N_("2  Aufbau einmessen")),
    ("face", N_("3  Planfläche fräsen")),
    ("length", N_("4  Tasterlänge")),
    ("sphere", N_("5  Taster an der Kugel")),
    ("kin", N_("6  Kinematik (B-Achse)")),
]


def _num(ed, default=None):
    t = ed.text().strip().replace(",", ".")
    if not t:
        return default
    return float(t)


class CalibWS(Workspace):
    title = "AMC – Automated Machine Calibration"
    key = "calib"

    def __init__(self, ctrl):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.fx = ctrl.fixture
        self._pending = None
        self.samples: list = []      # Kinematik: (B, Kugelmitte x, y, z)
        lay = QHBoxLayout(self.body)
        lay.setContentsMargins(8, 8, 8, 8)
        self.steps = QListWidget()
        self.steps.setFixedWidth(250)
        f = self.steps.font()
        f.setPointSize(11)
        self.steps.setFont(f)
        for _k, name in STEPS:
            self.steps.addItem(_t(name))
        lay.addWidget(self.steps)
        right = QVBoxLayout()
        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.RichText)
        right.addWidget(self.status)
        lay.addLayout(right, 1)
        for k, _n in STEPS:
            self.stack.addWidget(getattr(self, f"_page_{k}")())
        self.steps.currentRowChanged.connect(self._show)
        self.steps.setCurrentRow(0)
        ctrl.probeFinished.connect(self._probe_done)
        self._refresh()

    # ------------------------------------------------------------ Seiten
    def _page(self, text):
        w = QWidget()
        v = QVBoxLayout(w)
        lab = QLabel(text)
        lab.setWordWrap(True)
        lab.setTextFormat(Qt.RichText)
        v.addWidget(lab)
        return w, v

    def _btn(self, v, text, fn, primary=False):
        b = QPushButton(text)
        b.setMinimumHeight(38)
        if primary:
            b.setStyleSheet("QPushButton { background: #2f7d32; color: white; font-weight: bold; }")
        b.clicked.connect(fn)
        v.addWidget(b)
        return b

    def _page_setup(self):
        w, v = self._page(_t("Maße des Kalibrieraufbaus: Alu-Klotz mit Planfläche und Messkugel auf Stiel. Alle "
                             "Lagen beziehen sich auf die Klotzecke X−/Y− an der Oberkante."))
        g = QGridLayout()
        self.ed = {}
        rows = [("block", _t("Klotz X / Y / Z"), 3), ("face", _t("Planfläche X0 / Y0 / Länge / Breite"), 4),
                ("depth", _t("Abfräsen um"), 1), ("sphere_d", _t("Kugeldurchmesser"), 1),
                ("sphere", _t("Kugelmitte X / Y / Z über Oberkante"), 3), ("stem_d", _t("Stieldurchmesser"), 1)]
        for r, (k, lab, n) in enumerate(rows):
            g.addWidget(QLabel(lab), r, 0)
            eds = []
            for i in range(n):
                e = QLineEdit()
                e.setAlignment(Qt.AlignRight)
                e.setMaximumWidth(100)
                e.textEdited.connect(lambda _t_: self._preview())
                g.addWidget(e, r, 1 + i)
                eds.append(e)
            self.ed[k] = eds
        v.addLayout(g)
        self.setup_sketch = FixtureSketch(self.fx, "setup")
        v.addWidget(self.setup_sketch, 1)
        self.setup_warn = QLabel("")
        self.setup_warn.setWordWrap(True)
        self.setup_warn.setStyleSheet("color: #c0392b")
        v.addWidget(self.setup_warn)
        self._btn(v, _t("Übernehmen und speichern"), self.save_setup, True)
        return w

    def _page_locate(self):
        w, v = self._page(_t("Tastsystem einwechseln. <b>Ecke:</b> Taster diagonal vor die Klotzecke X−/Y− fahren, "
                             "etwa 10 mm Abstand, unter die Oberkante. <b>Oberkante:</b> Taster über die Planfläche "
                             "fahren. Danach den Bezugspunkt auf die Klotzecke setzen – das Planfräsprogramm "
                             "arbeitet darin."))
        self.locate_sketch = FixtureSketch(self.fx, "locate")
        v.addWidget(self.locate_sketch, 1)
        self._btn(v, _t("Ecke X−/Y− antasten"), lambda: self._probe("corner", {"corner": "--", "offset": 10.0,
                                                                                 "inside": False}), True)
        self._btn(v, _t("Oberkante antasten (Z−)"), lambda: self._probe("top", {"dir": "Z-"}), True)
        self._btn(v, _t("Bezugspunkt auf Klotzecke setzen (X0 Y0 Z0)"), self.set_datum_corner)
        self.locate_lbl = QLabel("")
        v.addWidget(self.locate_lbl)
        return w

    def _page_face(self):
        w, v = self._page(_t("Mit einem vermessenen Kalibrierfräser wird die Planfläche abgefräst. Das Programm "
                             "arbeitet im Bezugspunkt Klotzecke (Schritt 2). Nach dem Fräsen hier bestätigen – die "
                             "Höhe der Fläche ist dann genau bekannt."))
        fl = QFormLayout()
        self.tool_box = QComboBox()
        fl.addRow(_t("Kalibrierfräser"), self.tool_box)
        self.ed_s, self.ed_f = QLineEdit(), QLineEdit()
        fl.addRow(_t("Drehzahl S"), self.ed_s)
        fl.addRow(_t("Vorschub F"), self.ed_f)
        v.addLayout(fl)
        self.tool_box.currentIndexChanged.connect(lambda _i: self._suggest_sf())
        self._btn(v, _t("Planfräsprogramm erzeugen und im Programmlauf wählen"), self.make_face_program, True)
        self._btn(v, _t("Fläche ist gefräst – Höhe übernehmen"), self.face_done)
        self.face_lbl = QLabel("")
        v.addWidget(self.face_lbl)
        v.addStretch(1)
        return w

    def _page_length(self):
        w, v = self._page(_t("Tastsystem einwechseln und über die gefräste Fläche fahren (wenige mm). Gemessen wird "
                             "die Abweichung der Tasterlänge; „Kalibrierung speichern“ trägt die neue Länge L in die "
                             "Werkzeugverwaltung ein."))
        self._btn(v, _t("Länge messen"), self.measure_length, True)
        self._btn(v, _t("Kalibrierung speichern"), self.save_probe_cal)
        self.len_lbl = QLabel("")
        v.addWidget(self.len_lbl)
        v.addStretch(1)
        return w

    def _page_sphere(self):
        w, v = self._page(_t("Taster mittig über die Kugel fahren, etwa 10 mm über die Oberkante. Gemessen wird oben "
                             "und rundum am Äquator. Ergebnis: Kugelmitte und wirksamer Tasterradius. Nach dem "
                             "Speichern einmal wiederholen – die Mitte stimmt dann genau."))
        self._btn(v, _t("Kugel antasten"), lambda: self._probe("sphere", {"d": self.fx.sphere_d, "safety": 5.0,
                                                                          "points": 4}), True)
        self._btn(v, _t("Tasterradius speichern"), self.save_probe_cal)
        self.sph_lbl = QLabel("")
        v.addWidget(self.sph_lbl)
        v.addStretch(1)
        return w

    def _page_kin(self):
        w, v = self._page(_t("Die Kugel wird bei mehreren B-Winkeln mit TCP gemessen. Ist die Kinematik richtig, "
                             "bleibt die Kugelmitte stehen; aus ihrer Wanderung folgen Pivot-Länge und B-Nullpunkt. "
                             "<b>Automatisch:</b> Taster über die Kugel fahren, Start – je Winkel wird hochgefahren, "
                             "geschwenkt, über die Kugel positioniert, abgesenkt und angetastet (Schritt 5 muss "
                             "erledigt sein). <b>Von Hand:</b> TCP ein (M128), B schwenken, Taster über die Kugel, "
                             "„Kugel bei aktuellem B messen“."))
        fl = QFormLayout()
        self.ed_angles = QLineEdit("0, -45, -20, 20, 45")
        self.ed_clear = QLineEdit("60")
        self.ed_appr = QLineEdit("10")
        fl.addRow(_t("B-Winkel (°)"), self.ed_angles)
        fl.addRow(_t("Sicherheitsabstand zum Schwenken über der Kugel"), self.ed_clear)
        fl.addRow(_t("Anfahrhöhe über der Kugel"), self.ed_appr)
        v.addLayout(fl)
        self._btn(v, _t("Automatisch messen (alle Winkel)"), self.measure_kin_auto, True)
        self._btn(v, _t("Kugel bei aktuellem B messen"), lambda: self._probe(
            "kin", {"d": self.fx.sphere_d, "safety": 5.0, "points": 4}))
        self.kin_tbl = QTableWidget(0, 4)
        self.kin_tbl.setHorizontalHeaderLabels(["B", "X", "Y", "Z"])
        self.kin_tbl.verticalHeader().hide()
        v.addWidget(self.kin_tbl, 1)
        row = QHBoxLayout()
        b1 = QPushButton(_t("Auswerten"))
        b1.clicked.connect(self.evaluate)
        b2 = QPushButton(_t("Messungen löschen"))
        b2.clicked.connect(self.clear_samples)
        row.addWidget(b1)
        row.addWidget(b2)
        v.addLayout(row)
        self.kin_lbl = QLabel("")
        self.kin_lbl.setWordWrap(True)
        self.kin_lbl.setTextFormat(Qt.RichText)
        big = QFont()
        big.setPointSize(12)
        self.kin_lbl.setFont(big)
        v.addWidget(self.kin_lbl)
        return w

    # ------------------------------------------------------------ Anzeige
    def _show(self, i):
        self.stack.setCurrentIndex(i)
        if STEPS[i][0] == "face":
            self._fill_tools()

    def _refresh(self):
        fx = self.fx
        for k, eds in self.ed.items():
            val = getattr(fx, k)
            vals = val if isinstance(val, (tuple, list)) else (val,)
            for e, x in zip(eds, vals):
                e.setText(f"{x:g}")
        self.setup_warn.setText("\n".join(fx.check()))
        self.setup_sketch.update()
        self.locate_sketch.update()
        done = {"setup": not fx.check(), "locate": fx.corner is not None, "face": fx.face_z is not None,
                "sphere": fx.sphere_center is not None, "kin": len(self.samples) >= 3}
        for i, (k, name) in enumerate(STEPS):
            self.steps.item(i).setText(("✓ " if done.get(k) else "    ") + _t(name))
        c = fx.corner
        self.locate_lbl.setText(_t("Klotzecke (Maschine): X{0:.3f} Y{1:.3f} Z{2:.3f}").format(*c) if c and None not in c
                                else _t("Noch nicht eingemessen"))
        self.face_lbl.setText(_t("Gefräste Fläche bei Z{0:.4f} (Maschine)").format(fx.face_z) if fx.face_z is not None
                              else "")
        sc = fx.sphere_center
        self.sph_lbl.setText(_t("Kugelmitte (Maschine): X{0:.4f} Y{1:.4f} Z{2:.4f}").format(*sc) if sc else "")
        self.kin_tbl.setRowCount(len(self.samples))
        for r, smp in enumerate(self.samples):
            for c_, val in enumerate(smp):
                it = QTableWidgetItem(f"{val:+.4f}" if c_ else f"{val:+.3f}")
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.kin_tbl.setItem(r, c_, it)

    def _say(self, text, error=False):
        self.status.setText(("<b style='color:#c0392b'>" if error else "<b>") + text + "</b>")

    # ------------------------------------------------------------ Aktionen
    def _preview(self):
        """Skizze beim Tippen mitführen (gespeichert wird erst mit „Übernehmen“)."""
        import copy

        tmp = copy.copy(self.fx)
        try:
            tmp.block = tuple(_num(e) for e in self.ed["block"])
            tmp.face = tuple(_num(e) for e in self.ed["face"])
            tmp.depth = _num(self.ed["depth"][0])
            tmp.sphere_d = _num(self.ed["sphere_d"][0])
            tmp.sphere = tuple(_num(e) for e in self.ed["sphere"])
            tmp.stem_d = _num(self.ed["stem_d"][0])
            if min(tmp.block + (tmp.sphere_d, tmp.stem_d)) <= 0:
                return
        except (TypeError, ValueError):
            return
        self.setup_sketch.fx = tmp
        self.setup_sketch.update()

    def save_setup(self):
        try:
            fx = self.fx
            fx.block = tuple(_num(e) for e in self.ed["block"])
            fx.face = tuple(_num(e) for e in self.ed["face"])
            fx.depth = _num(self.ed["depth"][0])
            fx.sphere_d = _num(self.ed["sphere_d"][0])
            fx.sphere = tuple(_num(e) for e in self.ed["sphere"])
            fx.stem_d = _num(self.ed["stem_d"][0])
        except (TypeError, ValueError):
            self._say(_t("Bitte alle Maße als Zahl eingeben"), True)
            return False
        self.ctrl.save_fixture()
        self.setup_sketch.fx = fx
        self._refresh()
        warn = fx.check()
        self._say("; ".join(warn) if warn else _t("Aufbau gespeichert"), bool(warn))
        return not warn

    def _machine_point(self, wcs, st=None):
        st = st or self.ctrl.backend.poll()
        return tuple(wcs[i] + st.g5x_offset[i] for i in range(3))

    def _probe(self, what, params):
        key = {"top": "edge", "kin": "sphere", "length": "calib", "kinauto": "kinematics"}.get(what, what)
        if self.ctrl.start_probe(key, params):
            self._pending = what
            self._say(_t("Antasten läuft …"))
            return True
        return False

    def _probe_done(self, result, error):
        what, self._pending = self._pending, None
        if what is None:
            return
        if error:
            self._say(error, True)
            return
        st = self.ctrl.backend.poll()
        v = result.values
        fx = self.fx
        self.last = result
        if what == "corner":
            mp = self._machine_point((v["X"], v["Y"], 0.0), st)
            z = fx.corner[2] if fx.corner else None
            fx.corner = (mp[0], mp[1], z)
        elif what == "top":
            z = self._machine_point((0, 0, v["Z"]), st)[2]
            fx.corner = (fx.corner[0], fx.corner[1], z) if fx.corner else (None, None, z)
        elif what == "length":
            self.len_lbl.setText(_t("Längenabweichung {0:+.4f} mm – „Kalibrierung speichern“ übernimmt sie").format(
                v["DL"]))
        elif what == "sphere":
            fx.sphere_center = self._machine_point((v["X"], v["Y"], v["Z"]), st)
        elif what == "kinauto":
            self.samples = [tuple(x) for x in result.points]
            self._refresh()
            self.evaluate()
            return
        elif what == "kin":
            b = st.actual["XYZABCUVW".index("B")] if "B" in self.ctrl.axes else 0.0
            self.samples.append((b, v["X"], v["Y"], v["Z"]))
        self.ctrl.save_fixture()
        self._refresh()
        self._say(result.text)

    def set_datum_corner(self):
        c = self.fx.corner
        if not c or None in c:
            self._say(_t("Erst Ecke und Oberkante antasten"), True)
            return False
        st = self.ctrl.backend.poll()
        vals = {a: st.actual[i] - (c[i] - st.g5x_offset[i]) for i, a in enumerate("XYZ")}
        return self.ctrl.set_datum(vals)

    def _fill_tools(self):
        cur = self.tool_box.currentData()
        self.tool_box.blockSignals(True)
        self.tool_box.clear()
        db = self.ctrl.tooldb
        for t, d in sorted(db.tools.items()):
            if d.get("TYPE") in ("endmill", "torus", "face"):
                self.tool_box.addItem(f"T{t} {d.get('NAME', '')}  Ø{2 * float(d.get('R') or 0):g}", t)
        i = self.tool_box.findData(self.fx.cal_tool if cur is None else cur)
        self.tool_box.setCurrentIndex(max(0, i))
        self.tool_box.blockSignals(False)
        self._suggest_sf()

    def _suggest_sf(self):
        from ..cutdata import CutDataError, suggest

        t = self.tool_box.currentData()
        d = self.ctrl.tooldb.tools.get(t) if t is not None else None
        s, f = 3000, 600
        if d is not None:
            try:
                r = suggest(self.ctrl.cutdata, d, "AlMg3")
                if r:
                    s, f = r[0], r[1]
            except CutDataError:
                pass
        self.ed_s.setText(str(s))
        self.ed_f.setText(str(f))

    def make_face_program(self):
        t = self.tool_box.currentData()
        if t is None:
            self._say(_t("Keinen Kalibrierfräser gewählt (Fräser in der Werkzeugverwaltung anlegen)"), True)
            return None
        if self.fx.check():
            self._say("; ".join(self.fx.check()), True)
            return None
        if self.ctrl.tooldb.pocket_of(t) is None and self.ctrl.tooldb.tools:
            self._say(_t("Werkzeug {0} steht auf keinem Platz").format(t), True)
            return None
        try:
            s, f = int(_num(self.ed_s, 3000)), int(_num(self.ed_f, 600))
        except ValueError:
            self._say(_t("S und F als Zahl eingeben"), True)
            return None
        self.fx.cal_tool = t
        self.ctrl.save_fixture()
        path = os.path.join(self.ctrl.program_dir, "KALIBRIERUNG_PLANEN.h")
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(K.face_program(self.fx, t, s, f) + "\n")
        except OSError as e:
            self._say(str(e), True)
            return None
        self.ctrl.select_run_doc(path)
        self._say(_t("Programm {0} erzeugt und gewählt – im Bezugspunkt Klotzecke starten").format(
            os.path.basename(path)))
        return path

    def face_done(self):
        c = self.fx.corner
        if not c or c[2] is None:
            self._say(_t("Erst die Oberkante antasten (Schritt 2)"), True)
            return False
        self.fx.face_z = c[2] - self.fx.depth
        self.ctrl.save_fixture()
        self._refresh()
        self._say(_t("Gefräste Fläche bei Z{0:.4f} (Maschine) übernommen").format(self.fx.face_z))
        return True

    def measure_length(self):
        if self.fx.face_z is None:
            self._say(_t("Erst die Planfläche fräsen (Schritt 3)"), True)
            return False
        st = self.ctrl.backend.poll()
        return self._probe("length", {"kind": "length", "zref": self.fx.face_z - st.g5x_offset[2]})

    def save_probe_cal(self):
        r = getattr(self, "last", None)
        if r is None or not ({"DL", "RB"} & set(r.values)):
            self._say(_t("Erst messen"), True)
            return False
        return self.ctrl.apply_probe_calibration(r)

    def measure_kin_auto(self):
        sc = self.fx.sphere_center
        if not sc:
            self._say(_t("Erst die Kugel antasten (Schritt 5)"), True)
            return False
        if "B" not in self.ctrl.axes:
            self._say(_t("Die Maschine hat keine B-Achse"), True)
            return False
        try:
            angles = [float(x) for x in self.ed_angles.text().replace(";", ",").split(",") if x.strip()]
            clear, appr = _num(self.ed_clear), _num(self.ed_appr)
        except (TypeError, ValueError):
            self._say(_t("Winkel und Abstände als Zahlen eingeben"), True)
            return False
        if 0.0 not in angles:
            angles.insert(0, 0.0)
        m = self.ctrl.machine
        lo, hi = (m.limits.get("B", (-360.0, 360.0)) if m is not None else (-360.0, 360.0))
        bad = [a for a in angles if not lo <= a <= hi]
        if bad:
            self._say(_t("Winkel außerhalb des Verfahrbereichs: {0}").format(", ".join(f"{a:g}" for a in bad)), True)
            return False
        st = self.ctrl.backend.poll()
        center = tuple(sc[i] - st.g5x_offset[i] for i in range(3))
        cfg = self.ctrl.cfg
        self.samples = []
        return self._probe("kinauto", {"center": center, "d": self.fx.sphere_d, "angles": angles, "axis": "B",
                                       "clear": clear, "approach": appr, "safety": 5.0, "points": 4,
                                       "tcp_on": cfg.m128, "tcp_off": cfg.m129})

    def clear_samples(self):
        self.samples.clear()
        self.kin_lbl.setText("")
        self._refresh()

    def evaluate(self):
        m = self.ctrl.machine
        zero = [s for s in self.samples if abs(s[0]) < 1e-3]
        if not zero or len(self.samples) < 3:
            self._say(_t("Mindestens 3 Messungen, eine davon bei B=0"), True)
            return None
        _t_, d = self.ctrl.probe_tool()
        piv = m.pivot_length if m is not None else 0.0
        L = piv + float((d or {}).get("L") or 0.0)
        z0 = zero[-1]
        smp = [(b, (x - z0[1], z - z0[3])) for b, x, _y, z in self.samples]
        try:
            r = K.solve_pivot(smp, L, getattr(m, "b_direction", 1.0))
        except ValueError as e:
            self._say(str(e), True)
            return None
        dy = max(abs(s[2] - z0[2]) for s in self.samples)
        self.kin_lbl.setText(
            _t("Pivot-Länge: {0:.4f} → <b>{1:.4f}</b> mm (Fehler {2:+.4f})<br>B-Nullpunkt: Fehler <b>{3:+.4f}°</b>"
               "<br>Restfehler {4:.4f} mm · Wanderung in Y {5:.4f} mm").format(piv, piv + r["dP"], r["dP"],
                                                                              r["dB_deg"], r["rms"], dy))
        self.fx.history.append({"pivot": piv, "dP": r["dP"], "dB": r["dB_deg"], "rms": r["rms"],
                                "samples": self.samples[:]})
        self.ctrl.save_fixture()
        self._refresh()
        self._say(_t("Ausgewertet – Werte in HAL/INI eintragen (automatisches Übernehmen folgt)"))
        return r


# ---------------------------------------------------------------- Skizzen
class FixtureSketch(QWidget):
    """Skizze des Kalibrieraufbaus: Draufsicht (links) und Seitenansicht (rechts).
    mode "setup": Maße beschriften; mode "locate": Antastpunkte, Bezugspunkt."""

    def __init__(self, fx, mode="setup"):
        super().__init__()
        self.fx, self.mode = fx, mode
        self.setMinimumHeight(230)

    def paintEvent(self, _ev):
        from PyQt5.QtCore import QPointF, QRectF
        from PyQt5.QtGui import QColor, QPainter, QPen, QPolygonF

        fx = self.fx
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        bx, by, bz = fx.block
        sx, sy, sz = fx.sphere
        rs = fx.sphere_d / 2
        x0, y0, fw, fh = fx.face
        part, edge, face_c = QColor("#c9ced6"), QColor("#4a5160"), QColor("#7fb3e0")
        ball, red, blue, dim = QColor("#eeeeee"), QColor("#d13a2f"), QColor("#1f6fd1"), QColor("#555")
        font = p.font()
        font.setPointSize(9)
        p.setFont(font)

        def arrow(a, b, col, w=2.0):
            import math
            p.setPen(QPen(col, w))
            p.drawLine(a, b)
            ang = math.atan2(b.y() - a.y(), b.x() - a.x())
            s = 8
            pts = [b, QPointF(b.x() - s * math.cos(ang - 0.4), b.y() - s * math.sin(ang - 0.4)),
                   QPointF(b.x() - s * math.cos(ang + 0.4), b.y() - s * math.sin(ang + 0.4))]
            p.setBrush(col)
            p.setPen(Qt.NoPen)
            p.drawPolygon(QPolygonF(pts))
            p.setBrush(Qt.NoBrush)

        def dim_line(a, b, text, off=(0, 0), align=Qt.AlignCenter):
            p.setPen(QPen(dim, 1, Qt.DashLine))
            p.drawLine(a, b)
            p.setPen(dim)
            m = QPointF((a.x() + b.x()) / 2 + off[0], (a.y() + b.y()) / 2 + off[1])
            if align == Qt.AlignRight:
                p.drawText(QRectF(m.x() - 80, m.y() - 9, 80, 18), Qt.AlignRight | Qt.AlignVCenter, text)
            elif align == Qt.AlignLeft:
                p.drawText(QRectF(m.x(), m.y() - 9, 80, 18), Qt.AlignLeft | Qt.AlignVCenter, text)
            else:
                p.drawText(QRectF(m.x() - 60, m.y() - 9, 120, 18), Qt.AlignCenter, text)

        # --- Draufsicht (links): Y nach oben
        half = W * 0.52
        ext_x = max(bx, sx + rs) + 30
        ext_y = max(by, sy + rs) + 30
        bot = 35 if self.mode == "setup" else 62
        sc = min((half - 90) / ext_x, (H - 40 - bot) / ext_y)
        ox, oy = 70, H - bot

        def T(x, y):
            return QPointF(ox + x * sc, oy - y * sc)

        p.setPen(dim)
        p.drawText(QRectF(0, 2, half, 16), Qt.AlignCenter, _t("Draufsicht"))
        p.setPen(QPen(edge, 1.5))
        p.setBrush(part)
        p.drawRect(QRectF(T(0, by), T(bx, 0)))
        p.setBrush(face_c)
        p.setPen(QPen(edge, 1, Qt.DashLine))
        p.drawRect(QRectF(T(x0, y0 + fh), T(x0 + fw, y0)))
        p.setPen(QPen(edge, 1.2))
        p.setBrush(ball)
        p.drawEllipse(T(sx, sy), rs * sc, rs * sc)
        p.setBrush(Qt.NoBrush)
        if self.mode == "setup":
            dim_line(T(0, -10), T(bx, -10), f"X {bx:g}", (0, 10))
            dim_line(T(-10, 0), T(-10, by), f"Y {by:g}", (-6, 0), Qt.AlignRight)
            p.setPen(QColor("#1f4e8c"))
            fr = QRectF(T(x0, y0 + fh), T(x0 + fw, y0))
            p.drawText(QRectF(fr.x(), fr.y() + 4, fr.width(), 18), Qt.AlignCenter, _t("Planfläche"))
            dim_line(T(0, sy), T(sx - rs, sy), f"X {sx:g}", (0, -10))
            dim_line(T(sx, 0), T(sx, sy - rs), f"Y {sy:g}", (4, 0), Qt.AlignLeft)
            p.setPen(dim)
            p.drawText(QRectF(T(sx + rs, sy + rs).x() + 2, T(sx, sy + rs).y() - 16, 90, 16), Qt.AlignLeft,
                       f"Ø {fx.sphere_d:g}")
        else:
            o0 = T(0, 0)               # Taster diagonal vor der Ecke (Abstände in Pixeln, nicht maßstäblich)
            c = QPointF(o0.x() - 30, o0.y() + 30)
            p.setPen(QPen(blue, 1))
            p.setBrush(blue)
            p.drawEllipse(c, 5, 5)
            p.setBrush(Qt.NoBrush)
            a1 = QPointF(c.x(), o0.y() - 25)      # in Y auf die X-Fläche versetzen, dann +X antasten
            a2 = QPointF(o0.x() + 25, c.y())      # in X versetzen, dann +Y antasten
            p.setPen(QPen(blue, 1, Qt.DotLine))
            p.drawLine(c, a1)
            p.drawLine(c, a2)
            arrow(a1, QPointF(o0.x() - 3, a1.y()), red)
            arrow(a2, QPointF(a2.x(), o0.y() + 3), red)
            p.setPen(red)
            p.drawText(QRectF(c.x() - 10, c.y() + 6, 120, 16), Qt.AlignLeft, _t("Ecke X−/Y−"))
            q = T(x0 + fw / 2, y0 + fh / 2)
            p.setPen(QPen(blue, 1))
            p.setBrush(blue)
            p.drawEllipse(q, 5, 5)
            p.setBrush(Qt.NoBrush)
            p.setPen(red)
            p.drawText(QRectF(q.x() + 8, q.y() - 8, 90, 16), Qt.AlignLeft, _t("Oberkante Z−"))
        # Bezugspunkt
        o = T(0, 0)
        p.setPen(QPen(QColor("#2f7d32"), 2))
        p.drawEllipse(o, 6, 6)
        p.drawLine(QPointF(o.x() - 9, o.y()), QPointF(o.x() + 9, o.y()))
        p.drawLine(QPointF(o.x(), o.y() - 9), QPointF(o.x(), o.y() + 9))
        if self.mode == "setup":
            p.drawText(QRectF(o.x() + 8, o.y() + 2, 70, 16), Qt.AlignLeft, "X0 Y0")
        else:
            p.drawText(QRectF(o.x() + 8, o.y() - 22, 70, 16), Qt.AlignLeft, "X0 Y0")

        # --- Seitenansicht (rechts): Blick von vorn (X nach rechts, Z nach oben)
        ext_z = bz + sz + rs + 20
        sc2 = min((W - half - 70) / ext_x, (H - 60) / ext_z)
        ox2, oy2 = half + 60, H - 30

        def S(x, z):          # z relativ zur Oberkante
            return QPointF(ox2 + x * sc2, oy2 - (z + bz) * sc2)

        p.setPen(dim)
        p.drawText(QRectF(half, 2, W - half, 16), Qt.AlignCenter, _t("Ansicht von vorn"))
        p.setPen(QPen(edge, 1.5))
        p.setBrush(part)
        p.drawRect(QRectF(S(0, 0), S(bx, -bz)))
        p.setBrush(face_c)
        p.drawRect(QRectF(S(x0, 0), S(x0 + fw, -min(fx.depth * 10, bz * 0.15))))
        p.setBrush(QColor("#888"))
        sw = fx.stem_d / 2
        p.drawRect(QRectF(S(sx - sw, sz - rs * 0.6), S(sx + sw, 0)))
        p.setBrush(ball)
        p.drawEllipse(S(sx, sz), rs * sc2, rs * sc2)
        p.setBrush(Qt.NoBrush)
        if self.mode == "setup":
            dim_line(S(bx + 8, 0), S(bx + 8, -bz), f"Z {bz:g}", (22, 0))
            dim_line(S(sx + rs + 8, 0), S(sx + rs + 8, sz), f"{sz:g}", (18, 0))
            p.setPen(QPen(dim, 1, Qt.DotLine))
            p.drawLine(S(0, 0), S(bx + 15, 0))
            p.drawLine(S(sx, sz), S(sx + rs + 15, sz))
            p.setPen(dim)
            p.drawText(QRectF(S(x0, 0).x(), S(0, 0).y() - 18, 140, 16), Qt.AlignLeft,
                       _t("abfräsen {0:g}").format(fx.depth))
        else:
            e0 = S(0, 0)
            c = QPointF(e0.x() - 30, S(0, -bz * 0.4).y())
            p.setPen(QPen(blue, 1))
            p.setBrush(blue)
            p.drawEllipse(c, 5, 5)
            p.setBrush(Qt.NoBrush)
            arrow(QPointF(c.x() + 6, c.y()), QPointF(e0.x() - 3, c.y()), red)
            p.setPen(red)
            p.drawText(QRectF(c.x() - 30, c.y() + 8, 120, 16), Qt.AlignLeft, _t("unter Oberkante"))
            q = S(x0 + fw / 2, 12)
            p.setPen(QPen(blue, 1))
            p.setBrush(blue)
            p.drawEllipse(q, 5, 5)
            p.setBrush(Qt.NoBrush)
            arrow(QPointF(q.x(), q.y() + 6), QPointF(q.x(), S(0, 1).y()), red)
        o2 = S(0, 0)
        p.setPen(QPen(QColor("#2f7d32"), 2))
        p.drawEllipse(o2, 6, 6)
        p.drawText(QRectF(o2.x() - 34, o2.y() - 22, 40, 16), Qt.AlignLeft, "Z0")
        p.end()
