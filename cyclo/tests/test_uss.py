"""USS-Protokoll (cyclo.uss) und Konsolentool gegen den simulierten Umrichter."""

import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from cyclo import uss  # noqa: E402

TOOL = os.path.join(os.path.dirname(__file__), "..", "tools", "uss_test.py")


def test_frame_layout():
    f = uss.build_frame(1, uss.AK_READ, 13)
    assert len(f) == uss.FRAME_LEN == 14
    assert f[:3] == bytes([0x02, 12, 0x01])
    assert f[3:5] == bytes([0x10, 0x0D])  # AK 1, PNU 13
    x = 0
    for b in f[:-1]:
        x ^= b
    assert f[-1] == x


def test_parse_rejects_bad_checksum():
    f = bytearray(uss.build_frame(1))
    f[-1] ^= 0xFF
    with pytest.raises(uss.UssError, match="Prüfsumme"):
        uss.parse_frame(bytes(f))


def test_read_write_roundtrip():
    sim = uss.SimulatedInverter(addr=3, params={13: 5000, 922: 7})
    m = uss.UssMaster(sim, addr=3)
    assert m.read_param(13) == 5000
    assert m.write_param(13, 40000, eeprom=True) == 40000
    assert sim.params[13] == 40000 and sim.eeprom[13] == 40000
    with pytest.raises(uss.UssParameterError, match="nur lesbar"):
        m.write_param(922, 1)
    with pytest.raises(uss.UssParameterError, match="nicht vorhanden"):
        m.read_param(500)


def test_wrong_address_gives_no_answer():
    m = uss.UssMaster(uss.SimulatedInverter(addr=1, params={13: 1}), addr=2, retries=1)
    with pytest.raises(uss.UssError, match="Keine Antwort"):
        m.read_param(13)


def test_read_only_access_leaves_drive_alone():
    sim = uss.SimulatedInverter(addr=1, params={13: 1})
    uss.UssMaster(sim, addr=1).read_param(13)
    stw = int.from_bytes(sim.frames[-1][9:11], "big")
    assert not stw & uss.STW_CONTROL_VALID


def test_run_and_ack():
    sim = uss.SimulatedInverter(addr=1)
    m = uss.UssMaster(sim, addr=1)
    r = m.set_command(uss.STW_RUN_RIGHT, 40000)
    assert r.hiw == 40000
    sim.zsw |= 1 << 3
    assert not m.acknowledge().fault
    assert m.set_command(uss.STW_STOP, 0).hiw == 0


def run_tool(*args):
    return subprocess.run([sys.executable, TOOL, "--sim", "--yes", *args], capture_output=True,
                          text=True, check=False)


def test_tool_dump_and_load(tmp_path):
    out = tmp_path / "p.json"
    r = run_tool("dump", "--file", str(out))
    assert r.returncode == 0, r.stderr
    data = json.loads(out.read_text())
    assert data["parameter"]["P013"] == 5000
    data["parameter"]["P013"] = 40000
    out.write_text(json.dumps(data))
    r = run_tool("load", str(out))
    assert "P013" in r.stdout and "--apply" in r.stdout


def test_tool_run_needs_flag():
    r = run_tool("run", "100")
    assert r.returncode != 0 and "--allow-run" in r.stderr
