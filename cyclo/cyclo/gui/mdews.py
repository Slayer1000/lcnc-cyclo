"""Tabellen → MDE / Projekte: Laufzeiten der Maschine ansehen, auf Projekte buchen, Strompreis pflegen.

Die Daten schreibt der Dienst ``cyclo-mde`` (siehe ``cyclo/mde``) in ``mde.sqlite``; diese Seite liest
und bucht nur. Ohne laufenden Dienst bleibt die Liste einfach leer.
"""

from __future__ import annotations

import os
import time

from PyQt5.QtCore import QDate, Qt, QTimer
from PyQt5.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QSpinBox, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from ..i18n import _t
from ..mde.store import Store
from .frame import Workspace

KIND_TEXT = {"program": _t("Programm"), "manual": _t("Hand/MDI"), "idle": _t("Leerlauf"), "off": _t("Aus/Not-Aus"),
             "gap": _t("LinuxCNC aus")}
RESULT_TEXT = {"done": _t("fertig"), "aborted": _t("abgebrochen"), "error": _t("Fehler"), "": ""}
STATUS_TEXT = {"open": _t("offen"), "done": _t("abgeschlossen")}
PROJECT_FORM = [("number", _t("Projektnummer")), ("title", _t("Bezeichnung")), ("customer", _t("Auftraggeber")),
                ("customer_no", _t("Kundennummer")), ("supplier", _t("Lieferant")),
                ("order_no", _t("Bestellnummer")), ("contact", _t("Ansprechpartner")),
                ("part_no", _t("Teil-/Zeichnungsnummer")), ("quantity", _t("Stückzahl")),
                ("due", _t("Liefertermin"))]
PROJECT_COLS = [("number", _t("Projekt")), ("title", _t("Bezeichnung")), ("customer", _t("Auftraggeber")),
                ("customer_no", _t("Kundennr.")), ("supplier", _t("Lieferant")), ("order_no", _t("Bestellnr.")),
                ("status", _t("Status"))]


# Übersicht Stromversorgung: (Name, [Offset L1, L2, L3], Offset Summe/N, Einheit, Nachkommastellen)
POWER_ROWS = [
    (_t("Spannung L-N"), [1, 3, 5], None, "V", 1),
    (_t("Spannung L-L"), [7, 9, 11], None, "V", 1),
    (_t("Strom"), [13, 15, 17], 37, "A", 2),
    (_t("Scheinleistung"), [19, 21, 23], 47, "VA", 0),
    (_t("Wirkleistung"), [25, 27, 29], 49, "W", 0),
    (_t("Blindleistung"), [31, 33, 35], 51, "var", 0),
    (_t("Leistungsfaktor"), [None, None, None], 53, "", 3),
    (_t("Frequenz"), [None, None, None], 39, "Hz", 2),
]
LIVE_STALE_S = 20


def mde_db_path(ini_path, work_dir):
    """Pfad der MDE-Datenbank wie im Dienst: [MDE] DB relativ zur INI, Vorgabe mde.sqlite."""
    from ..mde.service import db_path, read_ini

    if not ini_path:
        return os.path.join(work_dir, "mde.sqlite")
    return db_path(read_ini(ini_path), ini_path)


def _dur(s):
    s = int(s or 0)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def _num(v, fmt="{:.3f}"):
    return fmt.format(v or 0).replace(".", ",")


def _item(text, right=False, data=None):
    it = QTableWidgetItem(str(text))
    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
    if right:
        it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
    if data is not None:
        it.setData(Qt.UserRole, data)
    return it


def _table(headers):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().hide()
    t.setAlternatingRowColors(True)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    t.horizontalHeader().setStretchLastSection(True)
    return t


class ProjectDialog(QDialog):
    def __init__(self, project=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_t("Projekt"))
        form = QFormLayout(self)
        self.edits = {}
        for k, label in PROJECT_FORM:
            e = QLineEdit(str((project or {}).get(k) or ""))
            form.addRow(label, e)
            self.edits[k] = e
        self.status = QComboBox()
        for k, txt in STATUS_TEXT.items():
            self.status.addItem(txt, k)
        self.status.setCurrentIndex(max(0, self.status.findData((project or {}).get("status") or "open")))
        form.addRow(_t("Status"), self.status)
        self.note = QPlainTextEdit((project or {}).get("note") or "")
        self.note.setMaximumHeight(90)
        form.addRow(_t("Bemerkung"), self.note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def values(self):
        v = {k: e.text().strip() for k, e in self.edits.items()}
        q = v.get("quantity", "")
        v["quantity"] = int(q) if q.isdigit() else None
        v["status"] = self.status.currentData()
        v["note"] = self.note.toPlainText().strip()
        return v


class BookDialog(QDialog):
    def __init__(self, projects, suggested=None, n_runs=1, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_t("Auf Projekt buchen"))
        form = QFormLayout(self)
        form.addRow(QLabel(_t("{0} Laufzeit(en) buchen").format(n_runs)))
        self.project = QComboBox()
        for p in projects:
            self.project.addItem(" · ".join(x for x in (p["number"], p["title"], p["customer"]) if x) or "?", p["uuid"])
        if suggested:
            self.project.setCurrentIndex(max(0, self.project.findData(suggested)))
        form.addRow(_t("Projekt"), self.project)
        self.share = QSpinBox()
        self.share.setRange(1, 100)
        self.share.setValue(100)
        self.share.setSuffix(" %")
        form.addRow(_t("Anteil"), self.share)
        self.step = QLineEdit()
        self.step.setPlaceholderText(_t("z. B. Schruppen, 1. Aufspannung"))
        form.addRow(_t("Arbeitsschritt"), self.step)
        self.comment = QLineEdit()
        form.addRow(_t("Bemerkung"), self.comment)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)


class TariffDialog(QDialog):
    def __init__(self, current, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_t("Strompreis ändern"))
        form = QFormLayout(self)
        self.since = QDateEdit(QDate.currentDate())
        self.since.setCalendarPopup(True)
        form.addRow(_t("Gültig ab"), self.since)
        self.kwh = QDoubleSpinBox()
        self.kwh.setDecimals(4)
        self.kwh.setRange(0, 10)
        self.kwh.setSuffix(" €/kWh")
        self.kwh.setValue(current.get("eur_per_kwh") or 0.28)
        form.addRow(_t("Strompreis"), self.kwh)
        self.hour = QDoubleSpinBox()
        self.hour.setDecimals(2)
        self.hour.setRange(0, 1000)
        self.hour.setSuffix(" €/h")
        self.hour.setValue(current.get("eur_per_hour") or 0.0)
        form.addRow(_t("Maschinenstundensatz"), self.hour)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def valid_from(self):
        d = self.since.date()
        return time.mktime((d.year(), d.month(), d.day(), 0, 0, 0, 0, 0, -1))


class MdeWS(Workspace):
    title = _t("MDE / Projekte")
    key = "mde"

    def __init__(self, ctrl, db_path=None):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.db_path = db_path or mde_db_path(getattr(ctrl, "ini_path", ""), getattr(ctrl, "work_dir", os.getcwd()))
        self._store = None
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(4, 4, 4, 4)
        self.summary = QLabel()
        lay.addWidget(self.summary)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs, 1)
        # Laufzeiten
        w = QVBoxLayout()
        row = QHBoxLayout()
        self.only_unbooked = QCheckBox(_t("nur ungebuchte"))
        self.only_unbooked.setChecked(True)
        self.only_programs = QCheckBox(_t("nur Programme und Hand/MDI"))
        self.only_programs.setChecked(True)
        self.days = QSpinBox()
        self.days.setRange(1, 3650)
        self.days.setValue(30)
        self.days.setPrefix(_t("letzte "))
        self.days.setSuffix(_t(" Tage"))
        for x in (self.only_unbooked, self.only_programs, self.days):
            row.addWidget(x)
            (x.toggled if isinstance(x, QCheckBox) else x.valueChanged).connect(self.fill_runs)
        row.addStretch(1)
        w.addLayout(row)
        self.runs = _table([_t("Beginn"), _t("Art"), _t("Programm"), _t("Ergebnis"), _t("Dauer"), "kWh", "€",
                            _t("Gebucht")])
        self.runs.setSelectionMode(QAbstractItemView.ExtendedSelection)
        w.addWidget(self.runs, 1)
        page = QWidget()
        page.setLayout(w)
        self.tabs.addTab(page, _t("Laufzeiten"))
        # Projekte
        self.projects = _table([n for _k, n in PROJECT_COLS] + [_t("Stunden"), "kWh", "€"])
        self.projects.setSelectionMode(QAbstractItemView.SingleSelection)
        self.projects.itemDoubleClicked.connect(lambda _it: self.edit_project())
        self.tabs.addTab(self.projects, _t("Projekte"))
        # Strompreis
        self.tariffs = _table([_t("Gültig ab"), "€/kWh", "€/h"])
        self.tabs.addTab(self.tariffs, _t("Strompreis"))
        # Stromversorgung (reine Anzeige der PAC-Werte, die der Dienst in mde_live.json schreibt)
        from ..mde.service import live_path

        self.live_file = live_path(self.db_path)
        pw = QWidget()
        pl = QVBoxLayout(pw)
        pl.setContentsMargins(0, 0, 0, 0)
        self.live_info = QLabel()
        pl.addWidget(self.live_info)
        self.power = _table([_t("Größe"), "L1", "L2", "L3", _t("Summe / N"), _t("Einheit")])
        hh = self.power.horizontalHeader()
        hh.setStretchLastSection(False)
        for c in range(1, 5):
            hh.setSectionResizeMode(c, QHeaderView.Stretch)
        pl.addWidget(self.power, 1)
        self.power_tab = self.tabs.addTab(pw, _t("Stromversorgung"))
        self.live_timer = QTimer(self)
        self.live_timer.setInterval(2000)
        self.live_timer.timeout.connect(self.fill_power)
        self.tabs.currentChanged.connect(self._tab_changed)
        self.refresh()

    # -- Datenbank
    @property
    def store(self):
        if self._store is None:
            self._store = Store(self.db_path)
        return self._store

    def refresh(self):
        try:
            self.fill_runs()
            self.fill_projects()
            self.fill_tariffs()
        except Exception as e:  # z. B. Datenbank gesperrt
            self.summary.setText(_t("MDE-Datenbank nicht lesbar: {0}").format(e))

    def fill_runs(self):
        since = time.time() - self.days.value() * 86400
        kinds = ["program", "manual"] if self.only_programs.isChecked() else None
        rows = self.store.runs(since=since, kinds=kinds, unbooked=self.only_unbooked.isChecked())
        self.runs.setRowCount(len(rows))
        for r, d in enumerate(rows):
            vals = [(time.strftime("%d.%m.%Y %H:%M", time.localtime(d["start"])), False),
                    (KIND_TEXT.get(d["kind"], d["kind"]), False), (d["program"] or "", False),
                    (RESULT_TEXT.get(d["result"] or "", d["result"]), False), (_dur(d["duration_s"]), True),
                    (_num(d["kwh"]), True), (_num(d["eur"], "{:.2f}"), True),
                    (f"{d['booked'] * 100:.0f} %" if d["booked"] else "", True)]
            for c, (v, right) in enumerate(vals):
                self.runs.setItem(r, c, _item(v, right, d if c == 0 else None))
        last = self.store.last_reading()
        tar = self.store.tariff_at(time.time())
        txt = _t("Strompreis {0} €/kWh").format(_num(tar["eur_per_kwh"], "{:.4f}"))
        if last is not None:
            txt = _t("Zählerstand {0} kWh · Leistung {1} kW · {2}").format(
                _num(last["kwh_import"]), _num((last["p_w"] or 0) / 1000, "{:.2f}"), txt)
        self.summary.setText(txt)

    def fill_projects(self):
        rows = self.store.projects()
        self.projects.setRowCount(len(rows))
        for r, p in enumerate(rows):
            rep = self.store.project_report(p["uuid"])
            vals = [(STATUS_TEXT.get(p[k], p[k]) if k == "status" else (p[k] or ""), False) for k, _n in PROJECT_COLS]
            vals += [(_num(rep["hours"], "{:.2f}"), True), (_num(rep["kwh"]), True), (_num(rep["eur"], "{:.2f}"), True)]
            for c, (v, right) in enumerate(vals):
                self.projects.setItem(r, c, _item(v, right, p["uuid"] if c == 0 else None))

    def fill_tariffs(self):
        rows = self.store.tariffs()
        self.tariffs.setRowCount(len(rows))
        for r, t in enumerate(rows):
            since = time.strftime("%d.%m.%Y", time.localtime(t["valid_from"])) if t["valid_from"] else _t("immer")
            for c, (v, right) in enumerate([(since, False), (_num(t["eur_per_kwh"], "{:.4f}"), True),
                                            (_num(t["eur_per_hour"], "{:.2f}"), True)]):
                self.tariffs.setItem(r, c, _item(v, right))

    def _tab_changed(self, idx):
        if idx == self.power_tab:
            self.fill_power()
            self.live_timer.start()
        else:
            self.live_timer.stop()

    def fill_power(self, now=None):
        from ..mde.service import read_live

        t, v = read_live(self.live_file)
        now = time.time() if now is None else now
        if t is None:
            self.live_info.setText(_t("Noch keine Werte vom Energiezähler – läuft der Dienst cyclo-mde?"))
        else:
            age = now - t
            txt = _t("Stand {0}").format(time.strftime("%H:%M:%S", time.localtime(t)))
            if age > LIVE_STALE_S:
                txt += " – " + _t("veraltet, Dienst oder Zähler antwortet nicht")
                self.live_info.setStyleSheet("color: #c0392b")
            else:
                self.live_info.setStyleSheet("")
            if 801 in v:
                txt += " · " + _t("Wirkenergie {0} kWh · Blindenergie {1} kvarh").format(
                    _num(v[801] / 1000), _num(v.get(805, 0) / 1000))
            self.live_info.setText(txt)

        def cell(off, dec, ofs=0):
            if off is None or off + ofs not in v:
                return ""
            return _num(v[off + ofs], "{:.%df}" % dec)

        sections = [("", 0), (_t("Maximalwerte"), 54), (_t("Minimalwerte"), 108)]
        rows = []
        for head, ofs in sections:
            if head:
                rows.append((head, None))
            for name, phases, total, unit, dec in POWER_ROWS:
                rows.append(((("Max. " if ofs == 54 else "Min. " if ofs == 108 else "") + name),
                             [cell(o, dec, ofs) for o in phases] + [cell(total, dec, ofs), unit]))
        rows.append((_t("Aktuelle Messperiode"), None))
        for off, label in ((501, _t("Kum. Wirkleistung Bezug")), (509, _t("Max. Wirkleistung")),
                           (511, _t("Min. Wirkleistung"))):
            rows.append((label, ["", "", "", cell(off, 0), "W"]))
        self.power.setRowCount(len(rows))
        for r, (name, vals) in enumerate(rows):
            it = _item(name)
            if vals is None:
                f = it.font()
                f.setBold(True)
                it.setFont(f)
                vals = [""] * 5
            self.power.setItem(r, 0, it)
            for c, val in enumerate(vals, start=1):
                self.power.setItem(r, c, _item(val, right=c < 5))

    # -- Auswahl
    def selected_runs(self):
        rows = sorted({i.row() for i in self.runs.selectedIndexes()})
        return [self.runs.item(r, 0).data(Qt.UserRole) for r in rows]

    def selected_project(self):
        rows = {i.row() for i in self.projects.selectedIndexes()}
        return self.projects.item(rows.pop(), 0).data(Qt.UserRole) if rows else None

    def _msg(self, text):
        if self.ctrl is not None and hasattr(self.ctrl, "notify"):
            self.ctrl.notify("error", text)
        else:
            QMessageBox.warning(self, self.title, text)

    # -- Aktionen (Funktionsleiste)
    def book_selected(self, dialog=None):
        runs = self.selected_runs()
        if not runs:
            return self._msg(_t("Erst Laufzeiten markieren."))
        projects = self.store.projects(status="open")
        if not projects:
            return self._msg(_t("Erst ein Projekt anlegen."))
        sug = next((self.store.suggest_project(r["program_path"]) for r in runs if r.get("program_path")), None)
        dlg = dialog or BookDialog(projects, sug, len(runs), self)
        if dialog is None and dlg.exec_() != QDialog.Accepted:
            return
        try:
            self.store.book([r["uuid"] for r in runs], dlg.project.currentData(), dlg.share.value() / 100.0,
                            dlg.comment.text().strip(), dlg.step.text().strip())
        except ValueError as e:
            return self._msg(str(e))
        self.refresh()

    def unbook_selected(self):
        for r in self.selected_runs():
            self.store.unbook(r["uuid"])
        self.refresh()

    def new_project(self, dialog=None):
        dlg = dialog or ProjectDialog(parent=self)
        if dialog is None and dlg.exec_() != QDialog.Accepted:
            return None
        u = self.store.save_project(**dlg.values())
        self.fill_projects()
        return u

    def edit_project(self, dialog=None):
        u = self.selected_project()
        if not u:
            return self._msg(_t("Erst ein Projekt markieren."))
        dlg = dialog or ProjectDialog(self.store.project(u), self)
        if dialog is None and dlg.exec_() != QDialog.Accepted:
            return
        self.store.save_project(uuid=u, **dlg.values())
        self.fill_projects()

    def export_project(self, path=None):
        u = self.selected_project()
        if not u:
            return self._msg(_t("Erst ein Projekt markieren."))
        p = self.store.project(u)
        if path is None:
            name = (p["number"] or "projekt").replace("/", "_") + ".csv"
            path, _f = QFileDialog.getSaveFileName(self, _t("Projekt exportieren"), name, "CSV (*.csv)")
            if not path:
                return
        n = self.store.export_csv(path, project_uuid=u)
        rep = self.store.project_report(u)
        if self.ctrl is not None and hasattr(self.ctrl, "notify"):
            self.ctrl.notify("info", _t("{0} Laufzeiten exportiert: {1} h, {2} kWh, {3} €").format(
                n, _num(rep["hours"], "{:.2f}"), _num(rep["kwh"]), _num(rep["eur"], "{:.2f}")))
        return path

    def change_tariff(self, dialog=None):
        dlg = dialog or TariffDialog(self.store.tariff_at(time.time()), self)
        if dialog is None and dlg.exec_() != QDialog.Accepted:
            return
        self.store.set_tariff(dlg.valid_from(), dlg.kwh.value(), dlg.hour.value())
        self.refresh()
