"""MDE: Modbus/PAC3100, Datenbank, Laufzeit-Erkennung, Buchen auf Projekte."""

import pytest

from cyclo.mde import modbus
from cyclo.mde.logger import Recorder, classify
from cyclo.mde.pac import Pac3100, Reading, SimPort
from cyclo.mde.store import Store


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


def test_crc_known_value():
    # Beispiel aus der Modbus-Spezifikation: 01 03 00 00 00 01 -> CRC 0x0A84 (Bytes 84 0A)
    assert modbus.frame(1, 3, 0, 1)[-2:] == bytes([0x84, 0x0A])


def test_parse_rejects_bad_crc_and_exception():
    good = bytes([126, 3, 2, 0x12, 0x34])
    good += modbus.struct.pack("<H", modbus.crc16(good))
    assert modbus.parse_response(126, 3, 1, good) == [0x1234]
    with pytest.raises(modbus.ModbusError):
        modbus.parse_response(126, 3, 1, good[:-1] + b"\x00")
    exc = bytes([126, 0x83, 2])
    exc += modbus.struct.pack("<H", modbus.crc16(exc))
    with pytest.raises(modbus.ModbusError, match="Ausnahme"):
        modbus.parse_response(126, 3, 1, exc)


def test_pac_reads_sim_and_integrates_energy():
    clk = Clock()
    port = SimPort(power_w=3600.0, start_wh=10000.0, clock=clk)
    pac = Pac3100(modbus.ModbusRtu(port), clock=clk)
    r1 = pac.read(full=True)
    assert r1.kwh_import == pytest.approx(10.0)
    assert r1.p_w == pytest.approx(3600.0)
    assert r1.extra["u1"] == pytest.approx(230.1, abs=0.01)
    clk.t += 3600  # eine Stunde mit 3,6 kW
    assert pac.read().kwh_import == pytest.approx(13.6, rel=1e-4)


def test_partial_value_rejected_like_real_pac():
    # Der echte PAC3100 antwortet mit Ausnahme 2, wenn man nur 2 der 4 Register eines Doubles liest
    bus = modbus.ModbusRtu(SimPort(), retries=0)
    with pytest.raises(modbus.ModbusError, match="Ausnahme 2"):
        bus.read_float(801)
    assert bus.read_double(801) > 0


def test_energy_mode():
    pac = Pac3100(modbus.ModbusRtu(SimPort()))
    assert pac.energy_mode() == ("Bezug", "Saldo")


def test_wrong_address_times_out():
    port = SimPort(addr=5)
    port.read = lambda n, _r=port.read: _r(n)
    with pytest.raises(modbus.ModbusError):
        modbus.ModbusRtu(port, addr=126, retries=0).read_float(801)


def test_classify():
    on = {"machine_on": True}
    assert classify({"estop": True}) == "off"
    assert classify(on) == "idle"
    assert classify({**on, "mode": "auto", "interp": "reading"}) == "program"
    assert classify({**on, "mode": "mdi", "interp": "reading"}) == "manual"
    assert classify({**on, "spindle_on": True}) == "manual"


def _rd(t, kwh, p=1000.0):
    return Reading(t=t, kwh_import=kwh, p_w=p)


def _run_program(rec, t0, kwh0, file, lines_done, finish=True):
    on = {"machine_on": True, "mode": "manual", "interp": "idle"}
    prog = {"machine_on": True, "mode": "auto", "interp": "reading", "file": file, "tool": 3, "line": 0}
    t, kwh = t0, kwh0
    rec.step(t, on, _rd(t, kwh))
    for i in range(10):
        t += 60
        kwh += 0.1
        rec.step(t, {**prog, "line": lines_done * (i + 1) // 10, "tool": 3 if i < 5 else 7}, _rd(t, kwh, 6000))
    t += 60
    kwh += 0.01
    rec.step(t, on if finish else {"estop": True}, _rd(t, kwh))
    return t, kwh


@pytest.fixture
def prog(tmp_path):
    f = tmp_path / "teil.ngc"
    f.write_text("".join(f"G1 X{i}\n" for i in range(100)))
    return str(f)


def test_program_run_recorded(prog):
    st = Store(":memory:")
    st.set_tariff(0, 0.30, 60.0)
    rec = Recorder(st, fileinfo=lambda p: ("abc", 100))
    t, kwh = _run_program(rec, 1000.0, 50.0, prog, 99)
    rec.stop(t + 10, _rd(t + 10, kwh))
    runs = st.runs(kinds=["program"])
    assert len(runs) == 1
    r = runs[0]
    assert r["program"] == "teil.ngc" and r["sha1"] == "abc"
    assert r["result"] == "done"
    # Grenzen liegen auf den Abtastzeitpunkten: 9 Minuten à 0,1 kWh + letzte Minute 0,01 kWh
    assert r["kwh"] == pytest.approx(0.91)
    assert r["duration_s"] == pytest.approx(600)
    assert r["tools"] == [3, 7] and r["tool_changes"] == 1
    assert r["p_max_w"] == pytest.approx(6000)
    assert r["eur_energy"] == pytest.approx(0.91 * 0.30)
    assert r["eur_machine"] == pytest.approx(10.0)  # 10 min à 60 €/h


def test_program_aborted_by_estop(prog):
    st = Store(":memory:")
    rec = Recorder(st, fileinfo=lambda p: ("x", 100))
    t, kwh = _run_program(rec, 1000.0, 50.0, prog, 40, finish=False)
    rec.stop(t, _rd(t, kwh))
    assert st.runs(kinds=["program"])[0]["result"] == "aborted"
    assert st.runs(kinds=["off"])


def test_program_stopped_early_is_aborted(prog):
    st = Store(":memory:")
    rec = Recorder(st, fileinfo=lambda p: ("x", 100))
    t, kwh = _run_program(rec, 1000.0, 50.0, prog, 40)
    rec.stop(t, _rd(t, kwh))
    assert st.runs(kinds=["program"])[0]["result"] == "aborted"


def test_gap_between_sessions_and_energy_is_complete(prog):
    st = Store(":memory:")
    rec = Recorder(st, fileinfo=lambda p: ("x", 100))
    t, kwh = _run_program(rec, 1000.0, 50.0, prog, 99)
    rec.stop(t, _rd(t, kwh))
    # LinuxCNC aus, 2 kWh später neu gestartet
    rec2 = Recorder(st, fileinfo=lambda p: ("x", 100))
    t2 = t + 3600
    rec2.step(t2, {"machine_on": True}, _rd(t2, kwh + 2.0))
    rec2.stop(t2 + 100, _rd(t2 + 100, kwh + 2.05))
    gap = st.runs(kinds=["gap"])
    assert len(gap) == 1 and gap[0]["kwh"] == pytest.approx(2.0)
    total = sum(r["kwh"] for r in st.runs())
    assert total == pytest.approx(kwh + 2.05 - 50.0)


def test_meter_offline_keeps_logging(prog):
    st = Store(":memory:")
    rec = Recorder(st, fileinfo=lambda p: ("x", 100))
    rec.step(0, {"machine_on": True}, None)
    rec.step(100, {"machine_on": True, "mode": "auto", "interp": "reading", "file": prog}, None)
    rec.stop(200)
    r = st.runs(kinds=["program"])[0]
    assert r["kwh"] == 0 and r["duration_s"] == 100


def test_booking_and_report(prog, tmp_path):
    st = Store(str(tmp_path / "mde.sqlite"))
    st.set_tariff(0, 0.25)
    rec = Recorder(st, fileinfo=lambda p: ("x", 100))
    t, kwh = _run_program(rec, 1000.0, 50.0, prog, 99)
    t, kwh = _run_program(rec, t, kwh, prog, 99)
    rec.stop(t, _rd(t, kwh))
    runs = st.runs(kinds=["program"], unbooked=True)
    assert len(runs) == 2
    a = st.save_project(number="P-2026-001", order_no="4500123", customer="Muster GmbH", title="Halter")
    b = st.save_project(number="P-2026-002", customer="Beispiel AG")
    st.book([runs[0]["uuid"]], a)
    st.book([runs[1]["uuid"]], a, share=0.5)
    st.book([runs[1]["uuid"]], b, share=0.5)
    with pytest.raises(ValueError):
        st.book([runs[1]["uuid"]], st.save_project(number="P3"), share=0.5)
    assert not st.runs(kinds=["program"], unbooked=True)
    rep = st.project_report(a)
    assert rep["kwh"] == pytest.approx(0.91 * 1.5)
    assert rep["eur"] == pytest.approx(0.91 * 1.5 * 0.25)
    assert rep["programs"] == ["teil.ngc"]
    assert st.suggest_project(prog) in (a, b)
    n = st.export_csv(str(tmp_path / "p.csv"), project_uuid=a)
    assert n == 2 and "teil.ngc" in (tmp_path / "p.csv").read_text(encoding="utf-8")


def test_tariff_history():
    st = Store(":memory:")
    st.set_tariff(0, 0.30)
    st.set_tariff(2000, 0.40)
    assert st.tariff_at(1999)["eur_per_kwh"] == 0.30
    assert st.tariff_at(2000)["eur_per_kwh"] == 0.40


def test_unknown_project_field_rejected():
    with pytest.raises(ValueError):
        Store(":memory:").save_project(foo="x")


def test_old_database_gets_new_columns(tmp_path):
    import sqlite3

    p = str(tmp_path / "alt.sqlite")
    db = sqlite3.connect(p)
    db.executescript("CREATE TABLE project (uuid TEXT PRIMARY KEY, number TEXT, created REAL, status TEXT, "
                     "synced INTEGER DEFAULT 0);"
                     "CREATE TABLE booking (uuid TEXT PRIMARY KEY, run_uuid TEXT, project_uuid TEXT, share REAL, "
                     "comment TEXT, t REAL, synced INTEGER DEFAULT 0);")
    db.close()
    st = Store(p)
    u = st.save_project(number="P1", customer_no="K-100", supplier="Stahl AG")
    assert st.project(u)["customer_no"] == "K-100"


def test_work_step_on_booking():
    st = Store(":memory:")
    st.save_run({"uuid": "r1", "kind": "program", "start": 0, "end": 3600, "kwh_start": 1, "kwh_end": 3,
                 "program": "a.ngc"})
    p = st.save_project(number="P1", order_no="B-7", customer_no="K-1", supplier="Lieferant X", note="eilig")
    st.book(["r1"], p, work_step="Schruppen", comment="1. Aufspannung")
    row = st.project_report(p)["runs"][0]
    assert row["work_step"] == "Schruppen" and row["comment"] == "1. Aufspannung"


def test_mde_page(tmp_path):
    pytest.importorskip("PyQt5")
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication

    from cyclo.gui import mdews

    app = QApplication.instance() or QApplication([])  # noqa: F841
    db = str(tmp_path / "mde.sqlite")
    st = Store(db)
    st.set_tariff(0, 0.28)
    import time as _t

    now = _t.time()
    st.save_run({"uuid": "r1", "kind": "program", "start": now - 600, "end": now, "kwh_start": 10, "kwh_end": 11,
                 "program": "teil.ngc", "program_path": "/x/teil.ngc", "result": "done"})
    st.close()

    class Ctrl:
        msgs = []

        def notify(self, kind, text):
            self.msgs.append((kind, text))

    ws = mdews.MdeWS(Ctrl(), db_path=db)
    assert ws.runs.rowCount() == 1
    dlg = mdews.ProjectDialog()
    dlg.edits["number"].setText("P-1")
    dlg.edits["customer_no"].setText("K-9")
    u = ws.new_project(dialog=dlg)
    assert ws.projects.rowCount() == 1
    ws.runs.selectRow(0)
    book = mdews.BookDialog(ws.store.projects(), None, 1)
    book.step.setText("Schlichten")
    ws.book_selected(dialog=book)
    assert ws.runs.rowCount() == 0  # nur ungebuchte
    assert ws.store.project_report(u)["eur"] == pytest.approx(0.28)
    ws.projects.selectRow(0)
    out = ws.export_project(path=str(tmp_path / "p.csv"))
    assert "Schlichten" in open(out, encoding="utf-8").read()
    tar = mdews.TariffDialog({"eur_per_kwh": 0.28})
    tar.kwh.setValue(0.31)
    ws.change_tariff(dialog=tar)
    assert ws.tariffs.rowCount() == 2


def test_pac_dump_and_set(tmp_path, capsys):
    from cyclo.mde import service

    bus = modbus.ModbusRtu(SimPort())
    d = service.dump_all(bus)
    assert d["einstellungen"]["energiezaehlung"]["wert"] == "kWh Bezug, kvarh Saldo"
    assert d["einstellungen"]["baudrate"]["wert"].startswith("19200")
    assert d["messwerte"]["Frequenz"]["wert"] == pytest.approx(50.0)
    assert "fehler" not in d["energie"]["Wirkenergie"]
    # kvarh auf Bezug, kWh bleibt
    assert service.set_setting(bus, "energiezaehlung", "bezug,bezug", confirm=False, backup_dir=str(tmp_path)) == 0
    assert bus.read_ulong(50025) == 0
    assert service.set_setting(bus, "kontrast", "8", confirm=False, backup_dir=str(tmp_path)) == 0
    assert bus.read_ulong(50059) == 8
    assert service.set_setting(bus, "kontrast", "11", confirm=False, backup_dir=str(tmp_path)) == 2
    assert service.set_setting(bus, "passwortschutz", "1", confirm=False, backup_dir=str(tmp_path)) == 2
    assert service.set_setting(bus, "sprache", "Englisch", confirm=True, ask=lambda _q: "n",
                               backup_dir=str(tmp_path)) == 1
    assert bus.read_ulong(50053) == 0
    assert list(tmp_path.glob("pac_*.json"))


def test_live_values_and_power_tab(tmp_path):
    pytest.importorskip("PyQt5")
    import os
    import time as _t

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication

    from cyclo.gui import mdews
    from cyclo.mde import service

    app = QApplication.instance() or QApplication([])  # noqa: F841
    db = str(tmp_path / "mde.sqlite")
    Store(db).close()
    pac = Pac3100(modbus.ModbusRtu(SimPort(power_w=851.0)))
    vals = pac.read_all()
    assert vals[49] == pytest.approx(851.0) and 801 in vals and 103 in vals
    service.write_live(service.live_path(db), {**vals, 501: float("nan")})
    t, back = service.read_live(service.live_path(db))
    assert back[49] == pytest.approx(851.0) and 501 not in back
    ws = mdews.MdeWS(None, db_path=db)
    ws.tabs.setCurrentIndex(ws.power_tab)
    texts = [ws.power.item(r, 4).text() for r in range(ws.power.rowCount())]
    assert "851" in texts
    assert "Wirkenergie" in ws.live_info.text()
    ws.fill_power(now=_t.time() + 60)
    assert "veraltet" in ws.live_info.text()
    ws.tabs.setCurrentIndex(0)
    assert not ws.live_timer.isActive()


def test_reset_pac_and_data(tmp_path):
    from cyclo.mde import service

    port = SimPort()
    bus = modbus.ModbusRtu(port)
    assert service.reset_pac(bus, "energie", ask=lambda _q: "n") == 1
    assert bus.read_double(801) > 0
    assert service.reset_pac(bus, "alles", confirm=False) == 0
    assert bus.read_double(801) < 5   # Wh; der Sim-Zähler läuft mit 850 W weiter

    db = str(tmp_path / "mde.sqlite")
    st = Store(db)
    st.set_tariff(0, 0.28)
    p = st.save_project(number="P1")
    st.save_run({"uuid": "r1", "kind": "program", "start": 0, "end": 10, "kwh_start": 1, "kwh_end": 2})
    st.book(["r1"], p)
    st.add_reading(Reading(t=0, kwh_import=1))
    st.close()
    assert service.reset_data(db, ask=lambda _q: "j") == 0
    st = Store(db)
    assert not st.runs() and st.last_reading() is None and not st.bookings(p)
    assert st.projects() and st.tariffs()
    assert list(tmp_path.glob("mde.sqlite.*.bak"))
