"""PID-Einrichtung (cyclo/tools/pid_einrichten.py) am eingebauten Achsmodell."""

import os
import sys
import types

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import pid_einrichten as pe  # noqa: E402

INI = {"P": 10, "I": 0.016, "D": 0.013, "FF0": 0, "FF1": 0, "FF2": 0, "BIAS": 0,
       "DEADBAND": 0.0005, "MAX_OUTPUT": 7.5}


def cfg(**kw):
    c = dict(toleranz=0.002, vmax=30.0, v_anteil=1.0, weg=10.0, ruhezeit=0.6, p_faktor_max=8.0, grenze=None)
    c.update(kw)
    return types.SimpleNamespace(**c)


def einrichten(werte=INI, vmax=30.0, **modell):
    achse = pe.SimAchse(werte, vmax, 250.0, **modell)
    achse.wache(10.0)
    ein = pe.Einrichter(achse, cfg(vmax=vmax), ausgabe=lambda *_: None)
    best = ein.lauf()
    return ein, best


def test_ausgleich_findet_parameter():
    zeilen = [[x, x * x, 1.0] for x in range(-5, 6)]
    y = [0.3 * z[0] - 0.02 * z[1] + 1.5 for z in zeilen]
    p = pe.ausgleich(zeilen, y)
    assert p == pytest.approx([0.3, -0.02, 1.5], abs=1e-9)


def test_wechsel_mit_hysterese():
    assert pe.zaehle_wechsel([0.001, -0.001, 0.001], 0.002) == 0
    assert pe.zaehle_wechsel([0.01, -0.01, 0.01, -0.01], 0.002) == 3


def test_mikron_modell_wird_deutlich_besser():
    ein, best = einrichten()
    # Vorsteuerung aus der Streckenmessung: 1 / 4 (°/s je V)
    assert best["FF1"] == pytest.approx(0.25, rel=0.1)
    assert best["BIAS"] == pytest.approx(-0.06, abs=0.02)
    assert ein.k_neu["max_fahrt"] < 0.2 * ein.k_alt["max_fahrt"]
    assert not pe.schlecht_gedaempft(ein.k_neu, 0.002)


@pytest.mark.parametrize("modell", [
    dict(k_v=8.0, f_n=60.0, totzeit=1),     # schneller, steifer Antrieb
    dict(k_v=2.5, f_n=20.0, zeta=0.4),      # träger, schwach gedämpfter Antrieb
])
def test_andere_antriebe(modell):
    ein, best = einrichten(vmax=15.0, **modell)
    assert best["FF1"] == pytest.approx(1 / modell["k_v"], rel=0.15)
    assert ein.k_neu["max_fahrt"] < ein.k_alt["max_fahrt"]
    assert not pe.schlecht_gedaempft(ein.k_neu, 0.002)


def test_zu_hohes_p_wird_zurueckgenommen():
    werte = dict(INI, P=120.0, I=0.0, D=0.0)
    ein, best = einrichten(werte)
    assert best["P"] < 120.0
    assert not pe.schlecht_gedaempft(ein.k_neu, 0.002)


def test_ini_schreiben_behaelt_kommentare(tmp_path):
    ini = tmp_path / "m.ini"
    ini.write_text("[JOINT_2]\nP = 1\n[JOINT_3]\n#P = 3\nP = 10\nI = 0.016   \nFF1 = 0\n\n[SPINDLE_0]\nP = 5\n",
                   encoding="utf-8")
    sicherung = pe.ini_schreiben(str(ini), "JOINT_3", {"P": 12.5, "I": 0.0, "FF1": 0.25, "FF2": 0.001})
    text = ini.read_text(encoding="utf-8")
    assert "#P = 3\nP = 12.5\nI = 0\nFF1 = 0.25\n" in text
    assert text.index("FF2 = 0.001") < text.index("[SPINDLE_0]")  # fehlender Schlüssel im Abschnitt ergänzt
    assert "[JOINT_2]\nP = 1\n" in text and "[SPINDLE_0]\nP = 5\n" in text
    assert os.path.exists(sicherung)
    cp = pe.ini_lesen(str(ini))
    assert cp.get("JOINT_3", "FF2") == "0.001"
