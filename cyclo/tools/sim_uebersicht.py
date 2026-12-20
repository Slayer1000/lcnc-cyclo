#!/usr/bin/env python3
"""Übersicht aller Simulationsmaschinen als PDF (Deutsch und Englisch).

    python3 tools/sim_uebersicht.py               # beide Sprachen
    python3 tools/sim_uebersicht.py --lang en     # nur Englisch

Für jede Konfiguration in ``configs/sim/cyclo`` wird die Maschine (Maschinenansicht von LCNC-Cyclo,
offscreen) und das fertige Beispielteil (Abtragssimulation) gerendert. Die deutschen Texte kommen aus den
README.md der Konfigurationen, die englischen aus ``tools/sim_uebersicht_en.json`` (fehlt dort eine
Maschine, steht der deutsche Text). Ergebnis: ``configs/sim/cyclo/Simulationsmaschinen_DE.pdf`` und
``…_ENG.pdf``. Braucht PyQt5, Pillow und reportlab.
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPO = os.path.dirname(ROOT)
CFG = os.path.join(REPO, "configs", "sim", "cyclo")
sys.path.insert(0, ROOT)

# ------------------------------------------------------------------ Daten
GROUPS = [("cyclo_MikronSIM", "Eigene Maschinen", "The author's machines"),
          ("cyclo_F3", "3- und 4-Achs-Fräsen", "3- and 4-axis mills"),
          ("F5-", "5-Achs-Fräsen", "5-axis mills"),
          ("FD5-", "Fräs-Drehen (FD5)", "Mill-turn (FD5)"),
          ("D4-", "Drehmaschinen (D4)", "Lathes (D4)"),
          ("F6-", "6-Achs-Fräsen (redundant)", "6-axis mills (redundant)")]
FIRST = ["cyclo_MikronSIM", "cyclo_4achs_xyzb", "cyclo_F3", "cyclo_F4-T-C", "cyclo_F4-T-A", "cyclo_F4-K-A"]
SPECIAL_DE = {
    "cyclo_MikronSIM": ("Simulation der eigenen Mikron VCE 1000: Fahrständer-Fräse mit B-Schwenkkopf (Drehachse ∥ Y), "
                        "X 0…1025, Y 0…524, Z −580…0, B ±120°, Pivotlänge 103,757 mm. 3D-Modell aus dem CAD "
                        "(4achs.step), Tischlage an der Maschine gemessen.", ""),
    "cyclo_4achs_xyzb": ("Erstes Modell der eigenen Fräse: Fahrständer-Bauweise, Tisch X 1000, Sattel Y 500, Z 700, "
                         "Schwenkkopf B ±180° (Drehachse ∥ Y), Pivotlänge 150 mm. Dazu eine Axis-Konfiguration zum "
                         "Vergleich.", "4ACHS_SCHWENKEN.h: Schwenkbeispiel für den B-Kopf."),
}


def configs() -> list[dict]:
    out = []
    for d in sorted(os.listdir(CFG)):
        p = os.path.join(CFG, d)
        if not os.path.isdir(p) or not d.startswith("cyclo_"):
            continue
        inis = [f for f in os.listdir(p) if f.endswith(".ini") and not f.endswith("_axis.ini")]
        if not inis:
            continue
        ini = open(os.path.join(p, inis[0]), encoding="utf-8").read()

        def g(k):
            m = re.search(rf"^{k}\s*=\s*(.+)$", ini, re.M)
            return m.group(1).strip() if m else ""

        rd = open(os.path.join(p, "README.md"), encoding="utf-8").read() if os.path.isfile(
            os.path.join(p, "README.md")) else ""
        out.append(dict(dir=d, path=p, machine=g("MACHINE").replace(" (Sim)", ""), model=g("MACHINE_MODEL"),
                        kins=g("KINEMATICS"), coords=g("COORDINATES"), open=g("OPEN_FILE"), readme=rd))
    rest = [e["dir"] for e in out if e["dir"] not in FIRST]
    key = {"F5-": 1, "FD5-": 2, "D4-": 3, "F6-": 4}
    rest.sort(key=lambda d: (next((v for k, v in key.items() if d[6:].startswith(k)), 0), d))
    order = [d for d in FIRST if any(e["dir"] == d for e in out)] + rest
    by = {e["dir"]: e for e in out}
    return [by[d] for d in order]


def readme_parts(rd: str):
    lines = rd.splitlines()
    desc, part, i = [], "", 1
    while i < len(lines) and not lines[i].startswith(("Kinematik", "| Datei", "**Kinematik", "#", "    ")):
        if lines[i].strip() and not lines[i].startswith("**Deutsch** · [English]"):  # Sprachumschalter
            desc.append(lines[i].strip())
        i += 1
    m = re.search(r"\*\*Beispielteil\*\*[^\n]*\n(.+?)\n\n", rd, re.S)
    if m:
        part = " ".join(m.group(1).split())
    desc = " ".join(desc)
    # Wiederholungen der Hinweise (stehen unter Bedingungen und Einschränkungen)
    for cut in (" Sechs Achsen für fünf", " In der LinuxCNC-Simulation dreht", " Werkzeuglängen sind 0: der Bezugspunkt"):
        if cut in desc:
            desc = desc[:desc.index(cut)]
    return desc, part


def short(d: str) -> str:
    return d.replace("cyclo_", "")


def start_cmd(d: str) -> str:
    n = short(d)
    return "cyclo-" + (n[:-len("_xyzb")] if n.endswith("_xyzb") else n)


# ------------------------------------------------------------------ Bilder
def render_images(entries, cache: str):
    os.environ.setdefault("CYCLO_NO_GL", "1")
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    import numpy as np
    from PIL import Image
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from cyclo import NGC_DIR
    from cyclo.dialog.translator import Translator, TranslatorConfig
    from cyclo.gui import theme
    from cyclo.gui.simulation import SimView
    from cyclo.machines import MACHINES
    from cyclo.sim.dexel import ToolShape, render, zmap_for
    from cyclo.sim.machinecheck import default_datum
    from cyclo.sim.tracer import Tracer

    def tools_from(tbl):
        out = {}
        for ln in open(tbl, encoding="utf-8"):
            m = re.match(r"T(\d+)\s+P\d+\s+D([-+\d.]+)\s+Z([-+\d.]+)\s*;(\S+)(.*)", ln)
            if not m:
                continue
            d = {"R": float(m.group(2)) / 2, "L": float(m.group(3)), "NAME": m.group(4)}
            for k, v in re.findall(r"(\w+)=(\S+)", m.group(5)):
                d[{"TANGLE": "T_ANGLE"}.get(k, k)] = v if k == "TYPE" else float(v)
            out[int(m.group(1))] = d
        return out

    pal = theme.LIGHT if hasattr(theme, "LIGHT") else theme.palette(False)
    for e in entries:
        d = e["dir"]
        m = MACHINES[e["model"]]()
        stock = {"min": (-30, -30, 0), "max": (30, 30, 40)}
        L = 0.0 if m.tool_bent else 60.0
        if e["open"]:
            prog = os.path.normpath(os.path.join(e["path"], e["open"]))
            tools = tools_from(os.path.join(e["path"], "tool.tbl.vorlage"))
            rot = "".join(a for a in e["coords"] if a in "ABC") or "B"
            res = Translator(TranslatorConfig(rotary_axes=rot, tools=tools)).translate_text(
                open(prog, encoding="utf-8").read(), os.path.basename(prog))
            stock = res.stock
            datum = default_datum(m, stock)
            tr = Tracer([NGC_DIR], tool_lengths={t: v["L"] for t, v in tools.items()},
                        tool_radii={t: v["R"] for t, v in tools.items()}, orient=m.orient,
                        work_offset=datum).trace_text(res.gcode, "x.ngc")
            zm = zmap_for(stock, (m, datum, {t: v["L"] for t, v in tools.items()}))
            zm.run(tr.moves, {t: ToolShape.from_table(v) for t, v in tools.items()})
            mn, mx = stock["min"], stock["max"]
            c = tuple((a + b) / 2 for a, b in zip(mn, mx))
            if zm.frame is not None:
                c = tuple(zm.frame @ np.array(c))
                w = zm.frame @ (np.array(mx) - np.array(mn))
                mn, mx = (0, 0, 0), np.abs(w)
            img = render(zm, 700, 520, -35, 35, 520 / (max(mx[0] - mn[0], mx[1] - mn[1]) * 1.6), c)
            Image.fromarray(img).save(os.path.join(cache, f"p_{d}.png"))
        # Maschine: Schwenkmaschinen 30° angestellt
        j = {"X": 0.0, "Y": 0.0, "Z": -100.0}
        try:
            if m.head_axes or (m.rotates and not m.turn_axis):
                o = m.orient((0.5, 0.0, math.sqrt(3) / 2))
                j = m.joints_for([0, 0, 120, o.get("A", 0), o.get("B", 0), o.get("C", 0)],
                                 default_datum(m, stock), L, tcp=True)
            elif m.head_b:
                j = {"X": m.table_center[0], "Y": m.table_center[1], "Z": -200.0, "B": 30.0}
        except ValueError:
            pass
        v = SimView(pal)
        v.resize(900, 700)
        v.machine = m
        v.mode = "machine"
        v.stock = stock
        jj = {"X": 0, "Y": 0, "Z": -100, "A": 0, "B": 0, "C": 0}
        jj.update(j)
        v.joints = jj
        v.tool_len = L
        v.tool_radius = 5
        v.grab().save(os.path.join(cache, f"m_{d}.png"))
        print("  Bild", d, flush=True)


# ------------------------------------------------------------------ Texte
T = {
    "de": dict(
        title="LCNC-Cyclo<br/>Simulationsmaschinen",
        intro="Alle {n} Simulationsmaschinen aus <c>configs/sim/cyclo</c> mit Bild, Kinematik, Beispielteil und den "
              "Bedingungen und Einschränkungen, die man beim Arbeiten damit kennen sollte. Stand: {date}.",
        footer="LCNC-Cyclo – Simulationsmaschinen · Stand {date}",
        page="Seite", basics="Starten und Grundsätzliches", overview="Übersicht",
        cols=("Kurzname", "Aufbau", "Kinematik", "Achsen", "Beispielteil"),
        axes="Achsen", start="Start", part="Beispielteil", notes="Bedingungen und Einschränkungen",
        nopart="(kein Beispielteil)",
        gen=[
            "Start je Maschine mit <c>cyclo-&lt;Kurzname&gt;</c>, z. B. <c>cyclo-F5-TT-AC</c> (nach "
            "<c>cyclo-update</c>), oder <c>linuxcnc configs/sim/cyclo/cyclo_&lt;Kurzname&gt;/cyclo_&lt;Kurzname&gt;.ini</c>.",
            "Beim Start öffnet sich das Beispielteil im Programmieren (Vorlage aus <c>cyclo/examples/sim</c>, beim "
            "ersten Start nach <c>~/.lcnc-cyclo/beispiele</c> kopiert). Nullpunkt G54 und Werkzeugtabelle kommen "
            "aus den Vorlagen der Konfiguration.",
            "Reine Software-Simulation (<c>basic_sim.tcl</c>), keine Hardware nötig.",
            "Die 3D-Modelle sind einfache Quader und Zylinder. Sie dienen der Maschinenansicht, der Endschalter- und "
            "der Kollisionsprüfung. Schräg liegende Gehäuse (45°-Achsen) sind nur Ansicht und werden nicht auf "
            "Kollision geprüft.",
            "Die Maschinen sind Muster für die Kinematik, keine echten Maschinen eines Herstellers. Maße und "
            "Verfahrwege sind so gewählt, dass die Beispielteile ohne Endschalter- und Kollisionsmeldung laufen.",
            "Schwenken mit TCP: M128 / FUNCTION TCPM → M428, M129 / FUNCTION RESET TCPM → M429 (bei maxkins immer "
            "TCP).",
            "Die Kurznamen folgen dem Kinematik-Katalog: F/D/FD = Fräsen/Drehen/Fräs-Drehen, Zahl = Achsen, K/T = "
            "Drehachse im Kopf/Tisch, G/E = Gabel-/einseitiger Kopf, B45/C45 = Nutationsachse, H = Spindel liegend, "
            "L = Drehspindel liegend, R = Revolver, ZH = Z und Spindel waagerecht.",
        ],
        n=dict(
            mikron=["Nachbau der echten Mikron: Endschalter aus der INI, die Spindelnase kommt bei Z −580 nur bis "
                    "119 mm über den Tisch – Teile deshalb auf ein Spannmittel (Spannmitteltabelle) legen.",
                    "Kein Beispielteil, das beim Start aufgeht.",
                    "Kinematik <c>xyzbh-kins</c> (TCP mit M428/M429)."],
            triv="Keine Schwenk-Kinematik: X Y Z und die Drehachse fahren direkt, TCPM hat keine Wirkung.",
            trt="TCP über M428/M429 (FUNCTION TCPM). Der Nullpunkt G54 muss im Drehpunkt der Tischachsen liegen, "
                "sonst stimmen Abtrag und Maschinenansicht ohne TCP nicht.",
            maxk="maxkins rechnet immer mit TCP; FUNCTION TCPM und M128/M129 ändern nichts. Gelenk A ist nur "
                 "Platzhalter.",
            five="5axiskins braucht die Hilfsachse W (nur für die Kinematik, nicht programmieren).",
            xyzbh="xyzbh-kins (umschaltbar: M428 TCP, M429 Achsen direkt).",
            cyk="cyclokins ist die eigene Kinematik von LCNC-Cyclo (nicht in Standard-LinuxCNC). Sie wird mit dem "
                "LinuxCNC-Quellbaum von lcnc-cyclo gebaut (cyclo-update). TCP über M428/M429 (FUNCTION TCPM).",
            fd5="Drehen nur mit Drehmeißeln (Werkzeugtyp „Drehmeißel außen/innen“). In der LinuxCNC-Simulation "
                "dreht sich die Drehachse nicht mit; nur die Abtragssimulation von LCNC-Cyclo rechnet das Teil als "
                "drehend.",
            d4="Radiusprogrammierung (G8). Werkzeuglängen 0 (Spitze = Bezugspunkt im Revolver).",
            lie="Liegende Spindel: im Abtragsbild ist nur die obere Hälfte des Teils zu sehen, Ausdrehen wird dort "
                "nicht gezeigt.",
            bent="Werkzeug liegt bei Kopfachsen 0 waagerecht: Werkzeuglängen sind 0, der Bezugspunkt liegt 60 mm "
                 "vor der Spindelnase (G43 wirkt ohne TCP nur in Z). Bearbeitung nur mit TCPM.",
            horiz="Waagerechte Spindel/Z-Achse: Ansicht gedreht (Y nach oben). Spindel und Fahrständer fahren, das "
                  "Werkstück steht.",
            letters="Achsbuchstaben: Rundtisch bleibt C, Kopfachsen heißen B (außen) und A (innen).",
            letters_ca="Achsbuchstaben: Rundtisch bleibt C, Kopfachsen heißen B (außen) und A (innen) – die "
                       "Kopf-C-Achse heißt hier B.",
            red="Redundanz: beim Anstellen (PLANE/TCPM) bleibt der Rundtisch auf 0, der Kopf stellt an; nur wenn der "
                "Kopf die Lage nicht erreicht, dreht der Tisch in 15°-Schritten so wenig wie möglich. Tisch bewusst "
                "drehen = C direkt programmieren.",
            head="Kopfbauform (Lage der 45°- bzw. 90°-Achsen) ist eine Annahme, noch nicht abgestimmt.",
            new="Neu mit PR 5–7 (Drehen, liegende Spindel, 6-Achs): mit der Testsuite und der Simulation in "
                "LCNC-Cyclo geprüft, ein Start in echtem LinuxCNC steht noch aus.",
        ),
    ),
    "en": dict(
        title="LCNC-Cyclo<br/>Simulation machines",
        intro="All {n} simulation machines in <c>configs/sim/cyclo</c> with picture, kinematics, example part and "
              "the conditions and limitations worth knowing when working with them. As of {date}.",
        footer="LCNC-Cyclo – simulation machines · as of {date}",
        page="Page", basics="Starting and basics", overview="Overview",
        cols=("Short name", "Layout", "Kinematics", "Axes", "Example part"),
        axes="Axes", start="Start", part="Example part", notes="Conditions and limitations",
        nopart="(no example part)",
        gen=[
            "Start each machine with <c>cyclo-&lt;short name&gt;</c>, e.g. <c>cyclo-F5-TT-AC</c> (after "
            "<c>cyclo-update</c>), or <c>linuxcnc configs/sim/cyclo/cyclo_&lt;name&gt;/cyclo_&lt;name&gt;.ini</c>.",
            "On start the example part opens in Programming (template from <c>cyclo/examples/sim</c>, copied to "
            "<c>~/.lcnc-cyclo/beispiele</c> on first start). Work offset G54 and tool table come from the templates "
            "of the configuration.",
            "Pure software simulation (<c>basic_sim.tcl</c>), no hardware needed.",
            "The 3D models are simple boxes and cylinders. They are used for the machine view, the limit check and "
            "the collision check. Inclined housings (45° axes) are display only and are not checked for collisions.",
            "The machines are patterns for the kinematics, not real machines of any manufacturer. Dimensions and "
            "travels are chosen so that the example parts run without limit or collision messages.",
            "Tilting with TCP: M128 / FUNCTION TCPM → M428, M129 / FUNCTION RESET TCPM → M429 (maxkins is always "
            "TCP).",
            "The short names follow the kinematics catalogue: F/D/FD = milling/turning/mill-turn, number = axes, "
            "K/T = rotary axis in head/table, G/E = fork/offset head, B45/C45 = nutating axis, H = horizontal "
            "spindle, L = horizontal turning spindle, R = turret, ZH = Z and spindle horizontal.",
        ],
        n=dict(
            mikron=["Replica of the real Mikron: limits from the INI; at Z −580 the spindle nose only comes down to "
                    "119 mm above the table – put parts on a fixture (fixture table).",
                    "No example part opens on start.",
                    "Kinematics <c>xyzbh-kins</c> (TCP with M428/M429)."],
            triv="No tilting kinematics: X Y Z and the rotary axis move directly, TCPM has no effect.",
            trt="TCP via M428/M429 (FUNCTION TCPM). Work offset G54 must be at the pivot of the table axes, "
                "otherwise material removal and machine view are wrong without TCP.",
            maxk="maxkins always works with TCP; FUNCTION TCPM and M128/M129 change nothing. Joint A is only a "
                 "placeholder.",
            five="5axiskins needs the auxiliary axis W (kinematics only, do not program it).",
            xyzbh="xyzbh-kins (switchable: M428 TCP, M429 joints direct).",
            cyk="cyclokins is LCNC-Cyclo's own kinematics module (not in stock LinuxCNC). It is built with the "
                "LinuxCNC source tree of lcnc-cyclo (cyclo-update). TCP via M428/M429 (FUNCTION TCPM).",
            fd5="Turning only with turning tools (tool type “turning tool outside/inside”). In the LinuxCNC "
                "simulation the turning axis does not spin; only LCNC-Cyclo's material removal treats the part as "
                "rotating.",
            d4="Radius programming (G8). Tool lengths 0 (tip = reference point in the turret).",
            lie="Horizontal spindle: the removal view shows only the upper half of the part, boring is not shown "
                "there.",
            bent="At head axes 0 the tool lies horizontal: tool lengths are 0, the reference point is 60 mm in front "
                 "of the spindle nose (without TCP G43 only acts in Z). Machine only with TCPM.",
            horiz="Horizontal spindle/Z axis: view rotated (Y up). Spindle and travelling column move, the workpiece "
                  "stands still.",
            letters="Axis letters: the rotary table stays C, the head axes are called B (outer) and A (inner).",
            letters_ca="Axis letters: the rotary table stays C, the head axes are called B (outer) and A (inner) – "
                       "the head C axis is called B here.",
            red="Redundancy: when tilting (PLANE/TCPM) the rotary table stays at 0 and the head does the tilting; "
                "only if the head cannot reach the orientation does the table turn, in 15° steps and as little as "
                "possible. To turn the table on purpose, program C directly.",
            head="Head design (position of the 45° and 90° axes) is an assumption, not yet confirmed.",
            new="New with PR 5–7 (turning, horizontal spindle, 6-axis): checked with the test suite and the "
                "LCNC-Cyclo simulation, a start in real LinuxCNC is still pending.",
        ),
    ),
}


PART_EN = {"Deckel": "Cover", "Flansch": "Flange", "Welle": "Shaft", "Fasenblock": "Chamfer block",
           "Fasenwuerfel": "Chamfer cube", "Drehteil": "Turned part", "Schwenken": "Tilting"}


def notes(d: str, e: dict, N: dict) -> list:
    k = e["kins"].split()[0] if e["kins"] else ""
    kd = short(d)
    if d == "cyclo_MikronSIM":
        return list(N["mikron"])
    n = []
    if k == "trivkins":
        n.append(N["triv"])
    if k.endswith("trt-kins"):
        n.append(N["trt"])
    if k == "maxkins":
        n.append(N["maxk"])
    if k == "5axiskins":
        n.append(N["five"])
    if k == "xyzbh-kins":
        n.append(N["xyzbh"])
    if k == "cyclokins":
        n.append(N["cyk"])
    if kd.startswith("FD5"):
        n.append(N["fd5"])
    if kd.startswith("D4"):
        n.append(N["d4"])
    if kd.startswith(("D4", "FD5-KT-BC-L")):
        n.append(N["lie"])
    if kd in ("FD5-KT-BC-L", "F6-KKT-BC-C-H", "F6-KKT-BC-C-ZH"):
        n.append(N["bent"])
    if kd.endswith(("-H", "-ZH")) and kd.startswith(("F5", "FD5", "F6")):
        n.append(N["horiz"])
    if kd.startswith("F6"):
        n += [N["letters_ca"] if kd == "F6-KKT-CA-C" else N["letters"], N["red"], N["head"]]
    if kd.startswith(("FD5", "D4", "F5-TT-AB-H", "F6")):
        n.append(N["new"])
    return n


# ------------------------------------------------------------------ PDF
def build_pdf(entries, lang: str, cache: str, out: str, date: str):
    from PIL import Image as PImage
    from PIL import ImageChops
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.pdfmetrics import registerFontFamily
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, PageBreak, PageTemplate, Paragraph,
                                    Spacer, Table, TableStyle)

    F = "/usr/share/fonts/truetype/dejavu/"
    pdfmetrics.registerFont(TTFont("DV", F + "DejaVuSans.ttf"))
    pdfmetrics.registerFont(TTFont("DVB", F + "DejaVuSans-Bold.ttf"))
    pdfmetrics.registerFont(TTFont("DVM", F + "DejaVuSansMono.ttf"))
    registerFontFamily("DV", normal="DV", bold="DVB", italic="DV", boldItalic="DVB")
    L = T[lang]
    en = json.load(open(os.path.join(HERE, "sim_uebersicht_en.json"), encoding="utf-8")) if lang == "en" else {}
    ACC = colors.HexColor("#2f5d8a")
    st = {
        "h0": ParagraphStyle("h0", fontName="DVB", fontSize=24, leading=30, textColor=ACC, spaceAfter=6 * mm),
        "h1": ParagraphStyle("h1", fontName="DVB", fontSize=15, leading=19, textColor=ACC, spaceBefore=2 * mm,
                             spaceAfter=2.5 * mm),
        "h2": ParagraphStyle("h2", fontName="DVB", fontSize=11, leading=14, spaceBefore=2.5 * mm,
                             spaceAfter=1 * mm),
        "p": ParagraphStyle("p", fontName="DV", fontSize=9.2, leading=12.6, spaceAfter=1.6 * mm),
        "li": ParagraphStyle("li", fontName="DV", fontSize=9.2, leading=12.4, leftIndent=4 * mm,
                             bulletIndent=0.5 * mm, spaceAfter=0.8 * mm),
        "small": ParagraphStyle("s", fontName="DV", fontSize=7.6, leading=9.6, textColor=colors.HexColor("#555555")),
        "cell": ParagraphStyle("c", fontName="DV", fontSize=7.8, leading=9.6),
        "cellb": ParagraphStyle("cb", fontName="DVB", fontSize=7.8, leading=9.6),
    }

    def code(t):     # <c>…</c> -> Schreibmaschinenschrift
        return t.replace("<c>", "<font name='DVM' size='8.4'>").replace("</c>", "</font>")

    def md(t):
        t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
        return re.sub(r"`([^`]+)`", r"<font name='DVM' size='8.4'>\1</font>", t)

    def img(path, w, h, crop_bottom=0):
        if not os.path.exists(path):
            return Paragraph(L["nopart"], st["small"])
        im = PImage.open(path).convert("RGB")
        if crop_bottom:
            im = im.crop((0, 0, im.width, im.height - crop_bottom))
        bb = ImageChops.difference(im, PImage.new("RGB", im.size, im.getpixel((2, 2)))).getbbox()
        if bb:
            im = im.crop((max(0, bb[0] - 10), max(0, bb[1] - 10), min(im.width, bb[2] + 10),
                          min(im.height, bb[3] + 10)))
        tmp = path[:-4] + "_c.jpg"
        im.save(tmp, quality=88)
        r = min(w / im.width, h / im.height)
        return Image(tmp, im.width * r, im.height * r)

    def footer(c, doc):
        c.saveState()
        c.setFont("DV", 7.5)
        c.setFillColor(colors.HexColor("#777777"))
        c.drawString(18 * mm, 10 * mm, L["footer"].format(date=date))
        c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"{L['page']} {doc.page}")
        c.restoreState()

    title = "LCNC-Cyclo – " + ("Simulationsmaschinen" if lang == "de" else "simulation machines")
    doc = BaseDocTemplate(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                          bottomMargin=17 * mm, title=title, author="LCNC-Cyclo")
    doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width,
                                                             doc.height)], onPage=footer)])
    W = doc.width
    S = [Spacer(1, 30 * mm), Paragraph(L["title"], st["h0"]),
         Paragraph(code(L["intro"].format(n=len(entries), date=date)), st["p"]), Spacer(1, 4 * mm)]
    cov = [img(os.path.join(cache, f"m_{d}.png"), W / 3 - 3 * mm, 52 * mm, 30) for d in (
        "cyclo_F3", "cyclo_F5-TT-AC", "cyclo_F5-KK-CB-G", "cyclo_FD5-KT-BC-L", "cyclo_F5-TT-AB-H",
        "cyclo_F6-KKT-B45C45-C")]
    t = Table([cov[:3], cov[3:]], colWidths=[W / 3] * 3)
    t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    S += [t, PageBreak(), Paragraph(L["basics"], st["h1"])]
    S += [Paragraph(code(x), st["li"], bulletText="•") for x in L["gen"]]

    def texts(e):
        d = e["dir"]
        if lang == "en" and d in en:
            x = en[d]
            return x["title"], x["desc"], x["part"]
        mach = re.sub(r"^LCNC-Cyclo \S+ – ", "", e["machine"])
        desc, part = SPECIAL_DE.get(d) or readme_parts(e["readme"])
        return mach, desc, part

    S.append(Paragraph(L["overview"], st["h1"]))
    rows = [[Paragraph(x, st["cellb"]) for x in L["cols"]]]
    for e in entries:
        mach, _desc, _part = texts(e)
        prog = os.path.basename(e["open"])[:-2] if e["open"] else "–"
        prog = prog.split("_", 1)[-1].title() if "_" in prog else prog
        if lang == "en":
            prog = PART_EN.get(prog, prog)
        rows.append([Paragraph(short(e["dir"]), st["cellb"]), Paragraph(md(mach), st["cell"]),
                     Paragraph(e["kins"].split()[0], st["cell"]), Paragraph(e["coords"], st["cell"]),
                     Paragraph(prog, st["cell"])])
    t = Table(rows, colWidths=[33 * mm, 72 * mm, 26 * mm, 17 * mm, W - 148 * mm], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dfe8f1")),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f7fa")]),
                           ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c8d0d8")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    S.append(t)

    started = set()
    for e in entries:
        d = e["dir"]
        for i, (key, de, eng) in enumerate(GROUPS):
            if i not in started and (d == key or (key.endswith("-") and short(d).startswith(key))):
                started.add(i)
                S += [PageBreak(), Paragraph(de if lang == "de" else eng, st["h1"])]
        mach, desc, part = texts(e)
        name = "Mikron VCE 1000 (MikronSIM)" if d == "cyclo_MikronSIM" else short(d)
        pics = Table([[img(os.path.join(cache, f"m_{d}.png"), W * 0.58 - 4 * mm, 70 * mm, 30),
                       img(os.path.join(cache, f"p_{d}.png"), W * 0.42 - 4 * mm, 58 * mm)]],
                     colWidths=[W * 0.58, W * 0.42])
        pics.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
        block = [Paragraph(md(name), st["h2"]),
                 Paragraph(f"<font color='#555555'>{md(mach)} · {md(e['kins'].split()[0])} · {L['axes']} "
                           f"{e['coords']} · {L['start']} <font name='DVM' size='8.4'>{start_cmd(d)}</font></font>",
                           st["small"]),
                 Spacer(1, 1.5 * mm), pics, Spacer(1, 1.5 * mm), Paragraph(md(desc), st["p"])]
        if part:
            block.append(Paragraph(f"<b>{L['part']}:</b> " + md(part), st["p"]))
        ns = notes(d, e, L["n"])
        if ns:
            block.append(Paragraph(f"<b>{L['notes']}</b>", st["p"]))
            block += [Paragraph(code(x), st["li"], bulletText="•") for x in ns]
        block.append(Spacer(1, 4 * mm))
        S.append(KeepTogether(block))
    doc.build(S)
    print("PDF", out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lang", choices=("de", "en", "all"), default="all")
    ap.add_argument("--out", default=CFG, help="Zielordner (Standard: configs/sim/cyclo)")
    ap.add_argument("--images", help="Ordner für die Bilder (Standard: temporär); vorhandene Bilder werden genutzt")
    a = ap.parse_args()
    entries = configs()
    cache = a.images or tempfile.mkdtemp(prefix="sim_uebersicht_")
    os.makedirs(cache, exist_ok=True)
    todo = [e for e in entries if not os.path.exists(os.path.join(cache, f"m_{e['dir']}.png"))]
    if todo:
        render_images(todo, cache)
    date = datetime.date.today().strftime("%d.%m.%Y")
    for lang in (("de", "en") if a.lang == "all" else (a.lang,)):
        build_pdf(entries, lang, cache, os.path.join(a.out, f"Simulationsmaschinen_{'DE' if lang == 'de' else 'ENG'}"
                                                             ".pdf"), date)


if __name__ == "__main__":
    main()
