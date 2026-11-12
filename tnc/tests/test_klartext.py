import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from tnc7.klartext import translate  # noqa: E402
from tnc7.klartext.expr import translate_expr  # noqa: E402

HERE = os.path.dirname(__file__)


def gcode(text):
    r = translate(text)
    assert not r.errors, [str(e) for e in r.errors]
    return [l for l in r.gcode_lines if not l.startswith("(")]


def test_expr_basic():
    txt, val = translate_expr("Q2 + 3 * SIN(30)")
    assert txt == "#<_q2> + 3 * SIN[30]"
    assert val is None
    assert translate_expr("+5 * (2 + 1)")[1] == 15
    assert translate_expr("SQ(QL5)")[0] == "[[#<ql5>]**2]"


def test_linear_and_feed():
    g = gcode("0 BEGIN PGM T MM\n1 L X+10 Y-5 R0 FMAX\n2 L Z-3 F200\n3 L IX+5\n4 END PGM T MM")
    assert "G0 X10 Y-5" in g
    assert "G1 Z-3 F200" in g
    assert "G1 X15" in g  # inkrementell statisch ausgerechnet


def test_incremental_unknown_uses_position_param():
    g = gcode("0 BEGIN PGM T MM\n1 L IX+5 FMAX\n2 END PGM T MM")
    assert "G0 X[#5420+5]" in g


def test_q_parameters():
    g = gcode("0 BEGIN PGM T MM\n1 FN 0: Q1 = +12\n2 Q2 = Q1 * 2\n3 L X+Q1 Y-Q2 FMAX\n4 END PGM T MM")
    assert "#<_q1> = [12]" in g
    assert "#<_q2> = [#<_q1> * 2]" in g
    assert "G0 X#<_q1> Y[-#<_q2>]" in g


def test_circle_cc():
    g = gcode("0 BEGIN PGM T MM\n1 L X+50 Y+0 FMAX\n2 CC X+25 Y+0\n3 C X+0 Y+0 DR+ F300\n4 END PGM T MM")
    assert "G3 X0 Y0 I-25 J0 F300" in g


def test_radius_comp_and_rnd():
    g = gcode(
        "0 BEGIN PGM T MM\n1 L X+0 Y+0 R0 FMAX\n2 L X+0 Y+50 RL F100\n3 RND R5\n"
        "4 L X+50\n5 L X+60 R0\n6 END PGM T MM"
    )
    assert "G1 G41 X0 Y45 F100" in g
    assert "G2 X5 Y50 R5" in g
    assert "G1 G40 X60" in g


def test_cycle_200_def_and_call():
    r = translate(open(os.path.join(HERE, "..", "examples", "BOHREN_200.h")).read())
    assert not r.errors, [str(e) for e in r.errors]
    g = r.gcode_lines
    assert "#<_q201> = -15" in g
    assert g.count("o<tnc_cycl200> call") == 2
    assert r.stock["max"] == (100.0, 100.0, 0.0)


def test_subroutine_and_repeat():
    r = translate(open(os.path.join(HERE, "..", "examples", "BOHREN_200.h")).read())
    g = r.gcode_lines
    assert g.index("o<lbl_2> sub") < g.index("G17 G21 G40 G49 G80 G90 G94 G64")
    assert "o1001 repeat [3]" in g and "o1001 endrepeat" in g
    assert "o<lbl_2> call" in g
    assert g[-1] == "M2"


def test_blockmap_points_to_source():
    r = translate("0 BEGIN PGM T MM\n1 L X+10 FMAX\n2 END PGM T MM")
    i = r.gcode_lines.index("G0 X10")
    assert r.source_line_for(i) == 1


def test_errors_are_reported_not_raised():
    r = translate("0 BEGIN PGM T MM\n1 FOO BAR\n2 CYCL CALL\n3 END PGM T MM")
    lines = {e.line for e in r.errors}
    assert 1 in lines and 2 in lines


def test_sl_cycle_without_contour_reports_error():
    r = translate(
        "0 BEGIN PGM T MM\n1 CYCL DEF 14.0 KONTUR\n2 CYCL DEF 14.1 KONTURLABEL 1\n"
        "3 CYCL DEF 22 AUSRAEUMEN ~\n Q10=-5 ;ZUSTELL-TIEFE ~\n Q11=+150 ;VORSCHUB TIEFENZ. ~\n"
        " Q12=+500 ;VORSCHUB RAEUMEN ~\n Q18=+0 ;VORRAEUM-WERKZEUG ~\n Q19=+200 ;VORSCHUB PENDELN ~\n"
        " Q208=+99999 ;VORSCHUB RUECKZUG ~\n Q401=+100 ;VORSCHUBFAKTOR ~\n Q404=+0 ;NACHRAEUMSTRATEGIE\n"
        "4 CYCL CALL\n5 END PGM T MM"
    )
    assert any("LBL 1 nicht gefunden" in e.text or "Zyklus 20" in e.text for e in r.errors)
    assert "#<_q404> = 0" in r.gcode_lines
