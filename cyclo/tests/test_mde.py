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
