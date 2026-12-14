"""Seite "Spindel": Zustand des Spindelumrichters (Siemens MIDI MASTER) per USS.

Die Werte kommen von der HAL-Komponente ``cyclo-uss`` (cyclo/bin/cyclo_uss.py); verbunden werden
die Pins ``cyclo.spindel.*`` in ``cyclo_spindel.hal`` (POSTGUI_HALFILE in Mikron.ini).
Spindel MAKA 454026: 4-polig, 11 kW, 31 A; an der Mikron auf 12000 1/min (400 Hz) begrenzt.
"""

from collections import deque

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

TITLE = "Spindel"

RED = "#d23b2f"
ORANGE = "#e08a1e"
GREEN = "#2e9a47"
BLUE = "#2f6fb5"
GRAY = "#9aa1a8"

FAULTS = {
    0: "keine Störung", 1: "F001 Überspannung", 2: "F002 Überstrom", 3: "F003 Überlast",
    4: "F004 Motorübertemperatur (PTC)", 5: "F005 Übertemperatur Umrichter / I²t", 6: "F006 Netzphase fehlt",
    8: "F008 USS-Zeitüberwachung", 9: "F009 Unterspannung", 10: "F010 Initialisierungsfehler",
    11: "F011 interne Schnittstelle", 13: "F013 Programmfehler", 15: "F015 Fangschaltung",
    106: "F106 Parametrierung P006", 112: "F112 P012 ≥ P013", 188: "F188 Autokalibrierung",
}
WARNINGS = {0: "keine", 2: "Strombegrenzung aktiv", 3: "Spannungsbegrenzung aktiv",
            4: "Schlupfgrenze überschritten", 5: "Motorübertemperatur"}
FAULT_HELP = {
    2: "Hochlaufzeit P002 verlängern, Boost P078/P079 verringern, Motorleitung prüfen.",
    1: "Rücklaufzeit P003 verlängern, Bremswiderstand prüfen.",
    3: "Spindel überlastet: Schnittwerte prüfen.",
    4: "Kühlung der Spindel und PTC-Leitung prüfen.",
    8: "USS-Verbindung unterbrochen (P093).",
}
PULSE = {0: "16 kHz", 1: "16 kHz", 2: "8 kHz", 3: "8 kHz", 4: "4 kHz", 5: "4 kHz", 6: "2,4 kHz", 7: "2,4 kHz",
         8: "8–16 kHz", 9: "4–8 kHz", 10: "2,4–4 kHz"}
CONTROL = {0: "U/f linear", 1: "FCC", 2: "U/f quadratisch"}
REMOTE = {0: "Vor Ort", 1: "Fern (USS)", 2: "Vor Ort, Frequenz per USS", 3: "Fern, Frequenz vor Ort",
          4: "Vor Ort, USS liest/schreibt"}


def _de(v, nd=1):
    return f"{v:.{nd}f}".replace(".", ",")


class BigValue(QWidget):
    """Große Zahl mit Einheit und kleiner Zeile darunter."""

    def __init__(self, title, unit):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 0, 6, 0)
        lay.setSpacing(0)
        t = QLabel(title)
        t.setStyleSheet("color: gray")
        lay.addWidget(t)
        row = QHBoxLayout()
        self.val = QLabel("–")
        f = QFont("DejaVu Sans Mono", 30)
        f.setBold(True)
        self.val.setFont(f)
        self.val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(self.val, 1)
        u = QLabel(unit)
        u.setStyleSheet("color: gray; margin-left: 4px")
        u.setMinimumWidth(44)
        row.addWidget(u)
        lay.addLayout(row)
        self.sub = QLabel("")
        self.sub.setStyleSheet("color: gray")
        self.sub.setAlignment(Qt.AlignRight)
        lay.addWidget(self.sub)


class LoadBar(QWidget):
    """Waagerechter Balken mit Farbzonen (grün/orange/rot) und Grenzmarke."""

    def __init__(self, title, unit, maximum, warn=0.8, alarm=1.0, nd=1, color=None):
        super().__init__()
        self.color = color
        self.title, self.unit, self.max, self.warn, self.alarm, self.nd = title, unit, maximum, warn, alarm, nd
        self.value, self.mark, self.peak, self.ref = 0.0, None, 0.0, None
        self.setMinimumHeight(54)

    def set(self, value, maximum=None, mark=None, ref=None):
        """``ref``: Bezug für die Prozentangabe (Vorgabe: Balkenende)."""
        if maximum:
            self.max = maximum
        self.ref = ref
        self.mark = mark
        self.value = max(0.0, value)
        self.peak = max(self.peak * 0.995, self.value)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(self.palette().windowText().color())
        f = p.font()
        p.drawText(QRectF(0, 0, w, 20), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        f.setBold(True)
        p.setFont(f)
        txt = f"{_de(self.value, self.nd)} {self.unit}"
        ref = self.ref or self.max
        if ref:
            txt += f"   ({self.value / ref * 100:.0f} %)"
        p.drawText(QRectF(0, 0, w, 20), Qt.AlignRight | Qt.AlignVCenter, txt)
        r = QRectF(0, 24, w - 1, h - 26)
        p.setPen(QPen(QColor(GRAY), 1))
        p.setBrush(QColor(0, 0, 0, 25))
        p.drawRoundedRect(r, 4, 4)
        if self.max > 0:
            frac = min(1.0, self.value / self.max)
            col = self.color or (RED if frac >= self.alarm else ORANGE if frac >= self.warn else GREEN)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(r.x() + 1, r.y() + 1, (r.width() - 2) * frac, r.height() - 2), 3, 3)
            # Spitzenwert (fällt langsam ab)
            x = r.x() + r.width() * min(1.0, self.peak / self.max)
            p.setPen(QPen(QColor(col).darker(130), 2))
            p.drawLine(int(x), int(r.top() + 2), int(x), int(r.bottom() - 2))
            if self.mark:
                x = r.x() + r.width() * min(1.0, self.mark / self.max)
                p.setPen(QPen(QColor(RED), 2, Qt.DashLine))
                p.drawLine(int(x), int(r.top() - 2), int(x), int(r.bottom() + 2))


class Trend(QWidget):
    """Verlauf der letzten 60 s: Drehzahl (blau) und Leistung (orange)."""

    SECONDS = 60

    def __init__(self, interval_ms):
        super().__init__()
        n = int(self.SECONDS * 1000 / interval_ms)
        self.rpm, self.kw = deque([0.0] * n, maxlen=n), deque([0.0] * n, maxlen=n)
        self.rpm_max, self.kw_max = 12000.0, 11.0
        self.setMinimumHeight(150)

    def add(self, rpm, kw, rpm_max=None, kw_max=None):
        self.rpm.append(rpm)
        self.kw.append(kw)
        self.rpm_max = rpm_max or self.rpm_max
        self.kw_max = kw_max or self.kw_max
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        r = QRectF(44, 6, w - 90, h - 24)
        p.setPen(QPen(QColor(GRAY), 1))
        p.drawRect(r)
        p.setPen(QPen(QColor(GRAY), 1, Qt.DotLine))
        for k in (0.25, 0.5, 0.75):
            y = r.bottom() - r.height() * k
            p.drawLine(int(r.left()), int(y), int(r.right()), int(y))
        f = p.font()
        f.setPointSize(max(7, f.pointSize() - 2))
        p.setFont(f)
        p.setPen(QColor(BLUE))
        p.drawText(QRectF(0, r.top() - 6, 40, 14), Qt.AlignRight, f"{self.rpm_max:.0f}")
        p.drawText(QRectF(0, r.bottom() - 8, 40, 14), Qt.AlignRight, "0")
        p.setPen(QColor(ORANGE))
        p.drawText(QRectF(r.right() + 4, r.top() - 6, 44, 14), Qt.AlignLeft, f"{_de(self.kw_max, 0)} kW")
        p.setPen(QColor(GRAY))
        p.drawText(QRectF(r.left(), r.bottom() + 2, r.width(), 14), Qt.AlignLeft, f"−{self.SECONDS} s")
        p.drawText(QRectF(r.left(), r.bottom() + 2, r.width(), 14), Qt.AlignRight, "jetzt")
        for data, top, col in ((self.rpm, self.rpm_max, BLUE), (self.kw, self.kw_max, ORANGE)):
            n = len(data)
            if n < 2 or top <= 0:
                continue
            p.setPen(QPen(QColor(col), 2))
            prev = None
            for i, v in enumerate(data):
                x = r.left() + r.width() * i / (n - 1)
                y = r.bottom() - r.height() * min(1.0, max(0.0, v / top))
                if prev:
                    p.drawLine(int(prev[0]), int(prev[1]), int(x), int(y))
                prev = (x, y)


def build(page):
    pin = {}
    for name in ("freq-hz", "speed-rpm", "speed-inv-rpm", "current-a", "torque-pct", "dcbus-v", "power-kw",
                 "load-pct", "p-rated-current-a", "p-rated-power-kw", "p-current-limit-pct", "p-fmax-hz",
                 "p-ramp-up-s", "p-ramp-down-s", "p-rated-freq-hz", "p-rated-voltage-v", "p-inverter-kw",
                 "p-boost-pct", "p-boost-start-pct"):
        pin[name] = page.pin(name, "float", "in")
    for name in ("p-pulse-mode", "p-control-mode", "p-remote-mode"):
        pin[name] = page.pin(name, "float", "in")
    for name in ("fault-code", "warning-code", "comm-errors"):
        pin[name] = page.pin(name, "s32", "in")
    fault = page.pin("fault", "bit", "in")
    pole_pairs = 2

    # --- Kopf: Drehzahl, Frequenz, Leistung groß
    top = page.row()
    big_rpm = top.widget(BigValue("Drehzahl", "1/min"), 1)
    big_kw = top.widget(BigValue("Leistung (geschätzt)", "kW"), 1)
    big_a = top.widget(BigValue("Motorstrom", "A"), 1)

    # --- Balken
    bars = page.group("Auslastung")
    b_power = bars.widget(LoadBar("Leistung", "kW", 11.0, nd=1))
    b_load = bars.widget(LoadBar("Strom (% vom Nennstrom, rot gestrichelt: Stromgrenze P086)", "A", 37.2, warn=0.7, alarm=0.83, nd=1))
    b_rpm = bars.widget(LoadBar("Drehzahl", "1/min", 12000.0, nd=0, color=BLUE))

    # --- Verlauf
    tr = page.group("Verlauf (blau Drehzahl, orange Leistung)")
    interval = 250
    trend = tr.widget(Trend(interval))

    mid = page.row()
    # --- Zustand
    st = mid.group("Zustand")
    st.led("comm-ok", "Verbindung zum Umrichter (USS)", off_color=RED)
    st.led("control", "Spindel wird per USS gesteuert", on_color=BLUE)
    st.led("ready", "Betriebsbereit")
    st.led("running", "Läuft", on_color=BLUE)
    st.led("at-speed", "Auf Drehzahl")
    st.led("warning", "Warnung", on_color=ORANGE)
    st.led("fault", "Störung", on_color=RED)
    lbl_fault = st.label("", bold=True)
    lbl_help = st.label("", color="gray")
    lbl_warn = st.label("")
    st.button("fault-reset", "Störung quittieren")
    lbl_comm = st.label("", color="gray")

    # --- Antrieb
    an = mid.group("Antrieb")
    an.number("freq-cmd-hz", "Sollfrequenz (an den Umrichter)", fmt="{:.2f}", unit="Hz")
    an.number("freq-hz", "Ausgangsfrequenz", fmt="{:.2f}", unit="Hz")
    an.number("speed-inv-rpm", "Drehzahl laut Umrichter (P135)", fmt="{:.0f}", unit="1/min")
    an.number("torque-pct", "Moment", fmt="{:.0f}", unit="%")
    an.number("dcbus-v", "Zwischenkreis", fmt="{:.0f}", unit="V")
    an.number("load-pct", "Strom / Nennstrom", fmt="{:.0f}", unit="%")
    lbl_soll = an.label("", color="gray")

    # --- Parameter
    pa = page.group("Umrichter-Parameter (gelesen)", columns=2)
    pa.number("p-ramp-up-s", "P002 Hochlauf", fmt="{:.1f}", unit="s")
    pa.number("p-ramp-down-s", "P003 Rücklauf", fmt="{:.1f}", unit="s")
    pa.number("p-fmax-hz", "P013 Max. Frequenz", fmt="{:.2f}", unit="Hz")
    pa.number("p-rated-freq-hz", "P081 Nennfrequenz", fmt="{:.2f}", unit="Hz")
    pa.number("p-rated-voltage-v", "P084 Nennspannung", fmt="{:.0f}", unit="V")
    pa.number("p-rated-current-a", "P083 Nennstrom", fmt="{:.1f}", unit="A")
    pa.number("p-current-limit-pct", "P086 Stromgrenze", fmt="{:.0f}", unit="%")
    pa.number("p-rated-power-kw", "P085 Nennleistung", fmt="{:.2f}", unit="kW")
    pa.number("p-boost-pct", "P078 Boost", fmt="{:.0f}", unit="%")
    pa.number("p-boost-start-pct", "P079 Anlauf-Boost", fmt="{:.0f}", unit="%")
    lbl_modes = pa.label("", color="gray")
    pa.number("p-inverter-kw", "P111 Umrichter", fmt="{:.2f}", unit="kW")
    page.stretch()

    def v(name):
        return float(pin[name].value or 0)

    def update():
        rpm, kw, amp = v("speed-rpm"), v("power-kw"), v("current-a")
        rated_i = v("p-rated-current-a") or 31.0
        rated_p = v("p-rated-power-kw") or 11.0
        fmax = v("p-fmax-hz") or 400.0
        rpm_max = fmax * 60 / pole_pairs
        limit_a = rated_i * v("p-current-limit-pct") / 100 if v("p-current-limit-pct") else None

        big_rpm.val.setText(f"{rpm:.0f}")
        big_rpm.sub.setText(f"{_de(v('freq-hz'), 2)} Hz")
        big_kw.val.setText(_de(kw, 2))
        big_kw.sub.setText(f"Moment {v('torque-pct'):.0f} %")
        big_a.val.setText(_de(amp, 1))
        big_a.sub.setText(f"Nenn {_de(rated_i, 1)} A")

        b_power.set(kw, rated_p)
        b_load.set(amp, rated_i * 1.2, mark=limit_a, ref=rated_i)
        b_rpm.set(rpm, rpm_max)
        trend.add(rpm, kw, rpm_max, rated_p)

        code = int(pin["fault-code"].value or 0)
        faulted = bool(fault.value)
        if faulted:
            lbl_fault.setText(f"Störung: {FAULTS.get(code, f'F{code:03d}')}")
            lbl_fault.setStyleSheet(f"color: {RED}")
            lbl_help.setText(FAULT_HELP.get(code, ""))
        else:
            lbl_fault.setText(f"Letzte Störung: {FAULTS.get(code, f'F{code:03d}')}" if code else "")
            lbl_fault.setStyleSheet("")
            lbl_help.setText("")
        w = int(pin["warning-code"].value or 0)
        lbl_warn.setText(f"Letzte Warnung: {WARNINGS.get(w, w)}" if w else "")
        lbl_comm.setText(f"Übertragungsfehler seit Start: {int(pin['comm-errors'].value or 0)}")

        s = page.state_now
        if s is not None:
            lbl_soll.setText(f"Soll aus LinuxCNC: {getattr(s, 'spindle_speed', 0):.0f} 1/min")
        lbl_modes.setText(f"P076 Pulsfrequenz {PULSE.get(int(v('p-pulse-mode')), '?')} · "
                          f"P077 {CONTROL.get(int(v('p-control-mode')), '?')} · "
                          f"P910 {REMOTE.get(int(v('p-remote-mode')), '?')}")

    page.every(interval, update)
