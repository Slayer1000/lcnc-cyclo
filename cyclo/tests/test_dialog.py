import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo.dialog import translate  # noqa: E402
from cyclo.dialog.expr import translate_expr  # noqa: E402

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
    assert g.count("o<cyclo_cycl200> call") == 2
    assert r.stock["max"] == (100.0, 100.0, 0.0)


def test_subroutine_and_repeat():
    r = translate(open(os.path.join(HERE, "..", "examples", "BOHREN_200.h")).read())
    g = r.gcode_lines
    assert "o1001 repeat [3]" in g and "o1001 endrepeat" in g
    # Unterprogramm LBL 2 wird an der Aufrufstelle eingesetzt, Satzzuordnung zeigt in das LBL
    i = g.index("G0 Z150")
    src = r.program.source[r.source_line_for(i)]
    assert "L Z+150 FMAX" in src
    assert not any("o<lbl_2>" in x for x in g)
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


def test_plane_spatial_move_and_reset():
    g = gcode("""0 BEGIN PGM P MM
1 L Z+100 R0 FMAX
2 PLANE SPATIAL SPA+0 SPB+30 SPC+0 MOVE MB MAX SEQ- FMAX
3 L X+0 Y+0 FMAX
4 PLANE RESET TURN
5 END PGM P MM
""")
    i = g.index("G68.2 P1 Q123 I0 J30 K0")
    assert g[i - 2:i] == ["G53 G0 Z0 (MB MAX)", "M428"]
    assert g[i + 1] == "G53.6 P2"
    j = g.index("G69")
    assert g[j + 1:j + 3] == ["M429", "G0 B0"]


def test_plane_stay_sets_q120():
    g = gcode("""0 BEGIN PGM P MM
1 PLANE EULER EULPR+30 EULNU+20 EULROT+0 STAY
2 L B+Q121 FMAX
3 END PGM P MM
""")
    assert "G68.2 P0 Q313 I30 J20 K0" in g
    assert "G53.2" in g and "#<_q121> = #<_orient_b>" in g
    assert "G0 B#<_q121>" in g


def test_plane_axial_and_relativ():
    g = gcode("""0 BEGIN PGM P MM
1 PLANE AXIAL B+25 TURN
2 PLANE RELATIV SPC+90 TURN
3 PLANE RESET STAY
4 END PGM P MM
""")
    assert "G68.2 P1 Q123 I0 J[-25] K0" in g
    assert "G68.4 P1 Q123 I0 J0 K90" in g
    assert g.count("G53.1") == 2


def test_plane_vector_projects_base():
    g = gcode("""0 BEGIN PGM P MM
1 PLANE VECTOR BX+1 BY+0 BZ+1 NX+0 NY+0 NZ+1 TURN
2 END PGM P MM
""")
    assert "G68.2 P3 Q1 I1 J0 K0" in g


def test_format_cycle_block_fills_missing_and_groups():
    from cyclo.dialog.cycles import REGISTRY, param_group
    from cyclo.dialog.format import format_cycle_block

    c = REGISTRY[200]
    out = format_cycle_block("5 CYCL DEF 200 BOHREN", c, {201: "-15", 206: "150,5", 999: "3"})
    assert out[0] == "5 CYCL DEF 200 BOHREN ~"
    assert "  Q206=+150.5 ;Vorschub Tiefe ~" in out and out[-1] == "  Q999=+3"
    assert len(out) == 1 + len(c.params) + 1
    groups = {p.q: param_group(p) for p in c.params}
    assert groups[201] == "Geometrie" and groups[206] == "Standard" and groups[200] == "Sicherheit"
    assert groups[211] == "Erweitert"


def test_dialog_l_block_ent_defaults_and_end_in_contour():
    from cyclo.dialog import guided as kd

    d = kd.Draft("L")
    st = d.steps
    kd.apply(d, st[0], "x10 iy-5,5 z q3")
    kd.apply(d, st[1], "")  # ENT -> R0
    kd.apply(d, st[2], "")  # ENT -> FMAX
    kd.apply(d, st[3], "3 8")
    assert kd.format_draft(d) == "L X+10 IY-5.5 Z+Q3 R0 FMAX M3 M8"
    lines = ["0 BEGIN PGM T MM", "1 TOOL CALL 1 Z", "2 L X+0 Y+0 RL F600", "3 L Y+50"]
    assert kd.active_comp(lines, 4) == "RL"
    d = kd.Draft("L")
    kd.apply(d, d.steps[0], "X+20")
    kd.fill_defaults(d, kd.active_comp(lines, 4))  # END in der Kontur: R/F bleiben modal
    assert kd.format_draft(d) == "L X+20"
    kd.fill_defaults(d, None)
    assert kd.format_draft(d) == "L X+20 R0 FMAX"


def test_dialog_parse_and_rewrite_keeps_comment():
    from cyclo.dialog import guided as kd

    d = kd.parse_line("3 TOOL CALL 1 Z S3000 F200 ; Bohrer")
    assert d.kind == "TOOL CALL" and d.comment == "; Bohrer"
    kd.apply(d, d.steps[2], "4500")
    assert kd.format_draft(d) == "TOOL CALL 1 Z S4500 F200"
    assert kd.parse_line("5 CYCL DEF 200 BOHREN ~") is None
    d = kd.parse_line("7 CR X+5 IY-3 R-20 DR- RL F100")
    assert kd.format_draft(d) == "CR X+5 IY-3 R-20 DR- RL F100"
    import pytest
    with pytest.raises(kd.InputError):
        kd.apply(d, d.steps[3], "RX")


def test_mirror_and_scale_cycles():
    src = """0 BEGIN PGM T MM
1 TOOL CALL 2 Z S1000
2 CYCL DEF 8.0 SPIEGELUNG
3 CYCL DEF 8.1 X
4 CYCL DEF 11.0 MASSFAKTOR
5 CYCL DEF 11.1 SCL 0.5
6 L X+20 Y+10 Z-4 R0 FMAX
7 L X+40 RL F100
8 CC X+40 Y+30
9 C X+60 Y+30 DR+
10 CR X+80 Y+30 R+10 DR-
11 L IX+10 R0
12 CYCL DEF 26.0 MASSFAKTOR ACHSSPEZ.
13 CYCL DEF 26.1 X2 Y1 CCX+10 CCY+0
14 L X+20 Y+20 FMAX
15 END PGM T MM
"""
    g = gcode(src)
    assert "G0 X-10 Y5 Z-2" in g  # gespiegelt an Y, halbiert (auch Z)
    assert "G1 G42 X-20 F100" in g  # RL wird durch das Spiegeln zur rechten Seite
    assert "G2 X-30 Y15 I0 J10" in g  # DR+ wird G2, I/J skaliert und gespiegelt
    assert "G3 X-40 Y15 R5" in g
    assert "G1 G40 X-45" in g
    # Zyklus 26 ersetzt den Maßfaktor 11 nicht, beide wirken: X um CCX=10 mit Faktor 2*0.5
    assert any(x.startswith("G0 X-20 Y10") for x in g)  # X: -20 gespiegelt, um CCX 10 mit 1.0 -> -20


def test_tcp_off_at_program_start():
    from cyclo.dialog.translator import TranslatorConfig

    src = "0 BEGIN PGM T MM\n1 TOOL CALL 1 Z S1000\n2 END PGM T MM\n"
    on = translate(src, config=TranslatorConfig(m129="M429", tcp_off_at_start=True)).gcode
    off = translate(src, config=TranslatorConfig(m129="M429")).gcode
    assert "M429" in on and on.index("M429") < on.index("M6")
    assert "M429" not in off
