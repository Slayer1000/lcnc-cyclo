"""Schnittdaten: Werkstoffe, Schneidstoffe, allgemeine Schnittdatentabelle und Werkzeug-Presets.

Zwei Quellen werden vereint:

* **Werkzeug-Presets** (wie die „Cutting data“ einer Fusion-Werkzeugbibliothek): am Werkzeug
  hängen beliebig viele Einträge ``PRESETS`` mit Werkstoff, Bearbeitung und vc/fz (bzw. n/F).
* **Allgemeine Schnittdatentabelle** (wie die Schnittdatentabellen der Klartext-Steuerungen):
  je Werkstoff × Schneidstoff vc und Vorschub für Schruppen (VC1/F1) und Schlichten (VC2/F2).
  F ist bei Fräsern der Zahnvorschub fz, bei Bohrwerkzeugen der Vorschub je Umdrehung f.

Das Programm nennt den Werkstoff mit ``WMAT "AlMg3"``. Beim Programmieren rechnet
:func:`suggest` daraus Drehzahl S und Vorschub F für ``TOOL CALL``: zuerst das passende Preset
des Werkzeugs, sonst die Tabelle; gesucht wird über Name, Aliasnamen, Werkstoffgruppe (z. B. N1)
und Hauptgruppe (N).

Werkstoffgruppen nach der Einteilung P/M/K/N/S/H mit Untergruppen (P1 … H4).
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil

from .i18n import N_
from .i18n import tr as _t

# Werkstoffgruppen: Kennung -> (Beschreibung, Zugfestigkeit Rm N/mm², Härte HRC)
GROUPS = {
    "P1": (N_("Stahl, kohlenstoffarm, leicht zerspanbar (C < 0,25 %)"), "< 530", ""),
    "P2": (N_("Stahl, mittlerer bis hoher Kohlenstoffgehalt (C > 0,25 %)"), "> 530", "< 25"),
    "P3": (N_("Werkzeugstahl / legierter Stahl"), "600–850", "< 35"),
    "P4": (N_("Werkzeugstahl / legierter Stahl, höherfest"), "850–1400", "35–48"),
    "P5": (N_("Ferritischer, martensitischer und PH-Stahl"), "600–900", "< 35"),
    "P6": (N_("Hochfester ferritischer, martensitischer und PH-Edelstahl"), "900–1350", "35–48"),
    "M1": (N_("Austenitischer nichtrostender Stahl"), "< 600", ""),
    "M2": (N_("Hochfester austenitischer Stahl, Edelstahlguss"), "600–800", "< 25"),
    "M3": (N_("Duplex-Edelstahl"), "< 800", "< 30"),
    "K1": (N_("Grauguss"), "125–500", "< 32"),
    "K2": (N_("Sphäroguss niedriger Festigkeit, Vermikularguss"), "< 600", "< 28"),
    "K3": (N_("Hochfester Guss, ADI"), "> 600", "< 43"),
    "N1": (N_("Aluminium-Knetlegierung"), "", ""),
    "N2": (N_("Aluminiumguss Si < 12 %, Magnesiumlegierung"), "", ""),
    "N3": (N_("Aluminiumguss Si > 12 %"), "", ""),
    "N4": (N_("Kupfer, Messing, Zink"), "", ""),
    "N5": (N_("Kunststoff"), "", ""),
    "N6": (N_("Faserverbund (CFK, GFK), Graphit"), "", ""),
    "N7": (N_("Metall-Matrix-Verbund (MMC)"), "", ""),
    "S1": (N_("Warmfeste Legierung, Eisenbasis"), "500–1200", "25–48"),
    "S2": (N_("Warmfeste Legierung, Kobaltbasis"), "1000–1450", "25–48"),
    "S3": (N_("Warmfeste Legierung, Nickelbasis"), "600–1700", "< 48"),
    "S4": (N_("Titan und Titanlegierungen"), "900–1600", "33–48"),
    "H1": (N_("Gehärtet 44–48 HRC"), "", "44–48"),
    "H2": (N_("Gehärtet 48–55 HRC"), "", "48–55"),
    "H3": (N_("Gehärtet 56–60 HRC"), "", "56–60"),
    "H4": (N_("Gehärtet > 60 HRC"), "", "> 60"),
}
MAIN_GROUPS = {"P": N_("Stahl"), "M": N_("Nichtrostender Stahl"), "K": N_("Gusseisen"), "N": N_("NE-Metalle, Kunststoffe"),
               "S": N_("Warmfeste Legierungen, Titan"), "H": N_("Gehärtete Werkstoffe")}

# Startliste Werkstoffe: Name -> (Gruppe, Aliasnamen)
DEFAULT_MATERIALS = [
    ("S235JR", "P1", "St37"), ("C15", "P1", ""), ("11SMnPb30", "P1", "9SMnPb28, Automatenstahl"),
    ("S355JR", "P2", "St52"), ("C35", "P2", ""),
    ("C45", "P3", "Ck45, 1.0503"), ("16MnCr5", "P3", "1.7131"),
    ("42CrMo4", "P4", "1.7225"), ("100Cr6", "P4", "1.3505"), ("1.2312", "P4", "40CrMnMoS8-6"),
    ("1.4301", "M1", "X5CrNi18-10, V2A"), ("1.4404", "M1", "X2CrNiMo17-12-2, V4A"), ("1.4462", "M3", "Duplex"),
    ("GG25", "K1", "EN-GJL-250"), ("GGG40", "K2", "EN-GJS-400"),
    ("AlMg3", "N1", "EN AW-5754"), ("AlMgSi1", "N1", "EN AW-6082"), ("AlZnMgCu1,5", "N1", "EN AW-7075, Ergal"),
    ("G-AlSi12", "N3", ""), ("CuZn39Pb3", "N4", "Ms58, Messing"), ("POM", "N5", "Delrin"),
    ("TiAl6V4", "S4", "Grade 5"), ("Inconel 625", "S3", ""), ("Hardox 400", "H1", ""),
]
# Allgemeine Namen (z. B. Preset-Namen aus Fusion) -> Gruppe
GENERIC_NAMES = {"STAHL": "P2", "BAUSTAHL": "P1", "WERKZEUGSTAHL": "P3", "EDELSTAHL": "M1", "VA": "M1",
                 "GUSS": "K1", "GRAUGUSS": "K1", "ALU": "N1", "ALUMINIUM": "N1", "ALUGUSS": "N2", "MESSING": "N4",
                 "KUPFER": "N4", "BRONZE": "N4", "KUNSTSTOFF": "N5", "TITAN": "S4", "GEHÄRTET": "H1",
                 "STEEL": "P2", "STAINLESS": "M1", "ALUMINUM": "N1", "BRASS": "N4", "PLASTIC": "N5", "CAST IRON": "K1"}

DEFAULT_TMAT = ["HSS", "HSS-E", "HSS-E beschichtet", "HM", "HM beschichtet", "Cermet", "Keramik", "CBN", "PKD"]

OPS = {"": N_("alle"), "rough": N_("Schruppen"), "finish": N_("Schlichten"), "drill": N_("Bohren")}

# Werkzeugtypen, bei denen F der Vorschub je Umdrehung ist (sonst Zahnvorschub)
PER_REV = {"drill", "center", "reamer", "boring", "chamfer_drill"}

PRESET_FIELDS = ("NAME", "WMAT", "OP", "VC", "FZ", "FN", "N", "VF", "VF_PLUNGE", "AP", "AE", "COOLANT")


class CutDataError(Exception):
    pass


def _f(v):
    if v in (None, ""):
        return None
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        return None


def _key(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().upper()


class CutData:
    """Werkstoffe, Schneidstoffe und allgemeine Schnittdatentabelle (``schnittdaten.json``)."""

    def __init__(self, path: str | None = None):
        self.path = path
        self.materials: list[dict] = [{"NAME": n, "GROUP": g, "ALIASES": a, "DOC": ""} for n, g, a in DEFAULT_MATERIALS]
        self.tmats: list[str] = list(DEFAULT_TMAT)
        self.table: list[dict] = []   # {"WMAT", "TMAT", "TYPE", "VC1", "F1", "VC2", "F2", "DOC"}

    @classmethod
    def open(cls, path):
        cd = cls(path)
        if path and os.path.exists(path):
            cd.load()
        return cd

    def load(self):
        with open(self.path, encoding="utf-8") as f:
            d = json.load(f)
        self.materials = d.get("materials", self.materials)
        self.tmats = d.get("tmats", self.tmats)
        self.table = d.get("table", [])

    def save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        if os.path.exists(self.path):
            shutil.copy2(self.path, self.path + ".bak")
        with open(self.path + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"version": 1, "materials": self.materials, "tmats": self.tmats, "table": self.table},
                      f, indent=1, ensure_ascii=False)
        os.replace(self.path + ".tmp", self.path)

    # -- Werkstoffe
    def material(self, name):
        k = _key(name)
        for m in self.materials:
            if _key(m["NAME"]) == k or k in [_key(a) for a in str(m.get("ALIASES", "")).split(",") if a.strip()]:
                return m
        return None

    def group_of(self, name) -> str | None:
        """Werkstoffgruppe zu Name, Aliasname, allgemeinem Namen oder Gruppenkennung."""
        if not name:
            return None
        m = self.material(name)
        if m:
            return m.get("GROUP")
        k = _key(name)
        if k in GROUPS or (len(k) == 1 and k in MAIN_GROUPS):
            return k
        return GENERIC_NAMES.get(k)

    def match_keys(self, wmat) -> list[tuple[str, int]]:
        """Suchbegriffe mit Rang: Name/Alias 3, Gruppe 2, Hauptgruppe 1."""
        out = []
        if not wmat:
            return out
        m = self.material(wmat)
        if m:
            out.append((_key(m["NAME"]), 3))
            out += [(_key(a), 3) for a in str(m.get("ALIASES", "")).split(",") if a.strip()]
        else:
            out.append((_key(wmat), 3))
        g = self.group_of(wmat)
        if g:
            out.append((g, 2))
            out += [(n, 2) for n, gg in GENERIC_NAMES.items() if gg == g]
            out.append((g[0], 1))
            out += [(n, 1) for n, gg in GENERIC_NAMES.items() if gg[0] == g[0] and gg != g]
        return out

    def _rank(self, text, keys):
        k = _key(text)
        return max([r for kk, r in keys if kk == k] + [0]) if k else 0


def _kind(tool):
    t = tool.get("TYPE", "")
    if t in PER_REV:
        return "rev"
    if t == "tap":
        return "tap"
    return "tooth"


# Höchstdrehzahl der Maschine (1/min), gesetzt beim Start aus der INI – None = keine Grenze
MACHINE_NMAX: float | None = None


def calc(tool: dict, vc=None, fz=None, fn=None, n=None, vf=None) -> dict:
    """Drehzahl und Vorschub aus vc und fz/fn (oder direkt n, F) für dieses Werkzeug.
    Die Drehzahl wird auf NMAX des Werkzeugs und die Höchstdrehzahl der Maschine begrenzt;
    der Vorschub folgt dabei (gleicher Zahnvorschub)."""
    r = (_f(tool.get("R")) or 0) + (_f(tool.get("DR")) or 0)
    d = 2 * r
    z = int(_f(tool.get("CUT")) or 0)
    notes = []
    if n is None and vc:
        if d <= 0:
            raise CutDataError(_t("Werkzeug ohne Durchmesser – Drehzahl nicht berechenbar"))
        n = vc * 1000.0 / (math.pi * d)
    if n is None:
        raise CutDataError(_t("Keine Schnittgeschwindigkeit/Drehzahl"))
    nmax = _f(tool.get("NMAX"))
    mmax = MACHINE_NMAX if MACHINE_NMAX and MACHINE_NMAX > 0 else None
    limit, why = None, ""
    if nmax and (not mmax or nmax <= mmax):
        limit, why = nmax, _t("Drehzahl auf NMAX {0:g} begrenzt").format(nmax)
    elif mmax:
        limit, why = mmax, _t("Drehzahl auf Maschinenhöchstdrehzahl {0:g} begrenzt").format(mmax)
    if limit and n > limit:
        notes.append(why)
        if vf:
            vf = vf * limit / n
        n = limit
    n = float(round(n))   # mit der programmierten Drehzahl weiterrechnen (Gewinde: F = S · P)
    kind = _kind(tool)
    if kind == "tap":
        p = _f(tool.get("PITCH"))
        if not p:
            raise CutDataError(_t("Gewindebohrer ohne Steigung PITCH"))
        vf = n * p
    elif vf is None:
        if kind == "rev":
            fn = fn if fn is not None else (fz * z if fz and z else fz)
            if not fn:
                raise CutDataError(_t("Kein Vorschub je Umdrehung"))
            vf = n * fn
        else:
            if fz is None and fn is not None and z:
                fz = fn / z
            if not fz:
                raise CutDataError(_t("Kein Zahnvorschub fz"))
            if not z:
                notes.append(_t("Schneidenzahl CUT fehlt – mit 1 gerechnet"))
                z = 1
            vf = n * fz * z
    return {"S": int(round(n)), "F": int(round(vf)), "VC": round(math.pi * d * n / 1000.0, 1) if d else None,
            "notes": notes}


def candidates(cd: CutData, tool: dict, wmat: str | None, op: str = "") -> list[dict]:
    """Passende Schnittdaten, beste zuerst: {"source", "label", "rank", "values"}."""
    keys = cd.match_keys(wmat) if wmat else []
    out = []
    for i, p in enumerate(tool.get("PRESETS") or []):
        if op and p.get("OP") and p["OP"] != op:
            continue
        rank = max(cd._rank(p.get("WMAT"), keys), cd._rank(p.get("NAME"), keys))
        if not rank:
            if not wmat or (not p.get("WMAT") or _key(p.get("WMAT")) in ("ALL", "ALLE", "*")):
                rank = 0.5 if not wmat else 0.1   # allgemeines Preset
            else:
                continue
        out.append({"source": "preset", "index": i, "rank": rank + 10,
                    "label": _t("Preset „{0}“").format(p.get("NAME") or p.get("WMAT") or i + 1), "values": p})
    tm = _key(tool.get("TMAT"))
    if wmat and tm:
        kind = "drill" if _kind(tool) != "tooth" else "mill"
        for i, row in enumerate(cd.table):
            if _key(row.get("TMAT")) != tm:
                continue
            if row.get("TYPE") and row["TYPE"] != kind:
                continue
            rank = cd._rank(row.get("WMAT"), keys)
            if not rank:
                continue
            for j, opk in ((1, "rough"), (2, "finish")):
                if op and op not in (opk, "drill"):
                    continue
                vc, f = _f(row.get(f"VC{j}")), _f(row.get(f"F{j}"))
                if not vc or not f:
                    continue
                v = {"VC": vc, ("FN" if kind == "drill" else "FZ"): f, "OP": opk}
                out.append({"source": "table", "index": i, "rank": rank + (0.05 if j == 1 else 0),
                            "label": _t("Tabelle {0}/{1} {2}").format(row.get("WMAT"), row.get("TMAT"),
                                                                     _t(OPS[opk])), "values": v})
    out.sort(key=lambda c: -c["rank"])
    return out


def suggest(cd: CutData, tool: dict, wmat: str | None, op: str = "", choice: int = 0):
    """-> (S, F, Beschreibung, Hinweise) oder None."""
    cands = candidates(cd, tool, wmat, op)
    if not cands or choice >= len(cands):
        return None
    c = cands[choice]
    v = c["values"]
    vc, fz, fn = _f(v.get("VC")), _f(v.get("FZ")), _f(v.get("FN"))
    n = _f(v.get("N")) if not vc else None
    vf = None
    if not (fz or fn):
        vf = _f(v.get("VF")) if _kind(tool) == "tooth" else (_f(v.get("VF_PLUNGE")) or _f(v.get("VF")))
        if vf and not n and vc:
            n0 = _f(v.get("N"))
            if n0:   # Vorschub passend zur vorgegebenen Drehzahl umrechnen
                fn = vf / n0
                vf = None
    r = calc(tool, vc=vc, fz=fz, fn=fn, n=n, vf=vf)
    txt = c["label"]
    parts = []
    if vc:
        parts.append(f"vc {vc:g}")
    if fz:
        parts.append(f"fz {fz:g}")
    if fn:
        parts.append(f"f {fn:.3g}")
    if c["rank"] < 11:
        txt += " " + _t("(allgemein)")
    return r["S"], r["F"], txt + (": " + " ".join(parts) if parts else ""), r["notes"]


# ---------------------------------------------------------------- Programm
_WMAT_RX = re.compile(r'^\s*\d*\s*WMAT\s+"([^"]*)"', re.I)


def program_wmat(lines, upto: int | None = None) -> str | None:
    """Werkstoff des Programms: letzter ``WMAT "…"``-Satz vor Zeile ``upto``."""
    found = None
    for i, ln in enumerate(lines):
        if upto is not None and i > upto:
            break
        m = _WMAT_RX.match(ln)
        if m:
            found = m.group(1)
    return found


def apply_to_tool_call(line: str, s: int | None, f: int | None, comment: str | None = None) -> str:
    """S und F in einem TOOL-CALL-Satz setzen (vorhandene ersetzen)."""
    code, sep, com = line.partition(";")
    toks = code.rstrip().split(" ")
    toks = [t for t in toks if not re.fullmatch(r"[SF][-+]?\d*\.?\d+", t, re.I)]
    out = " ".join(toks).rstrip()
    if s:
        out += f" S{s}"
    if f:
        out += f" F{f}"
    if comment:
        out += " ; " + comment
    elif sep:
        out += " ;" + com
    return out


# ---------------------------------------------------------------- Tabellen der Klartext-Steuerungen
def read_tnc_table(path) -> tuple[str, list[dict]]:
    """Feste Spaltenbreiten: ``BEGIN NAME.TAB MM`` / Kopfzeile / Zeilen / ``[END]``. -> (Name, Zeilen)"""
    with open(path, encoding="latin-1", errors="replace") as f:
        lines = [ln.rstrip("\r\n") for ln in f]
    lines = [ln for ln in lines if ln.strip()]
    if not lines or not lines[0].upper().startswith("BEGIN"):
        raise CutDataError(_t("Keine Tabelle (erste Zeile BEGIN …)"))
    name = lines[0].split()[1] if len(lines[0].split()) > 1 else ""
    if len(lines) < 2:
        return name, []
    head = lines[1]
    cols = [(m.group(0), m.start()) for m in re.finditer(r"\S+", head)]
    rows = []
    for ln in lines[2:]:
        if ln.strip().upper().startswith("[END]"):
            break
        row = {}
        for i, (c, start) in enumerate(cols):
            end = cols[i + 1][1] if i + 1 < len(cols) else None
            row[c.upper()] = ln[start:end].strip() if start < len(ln) else ""
        rows.append(row)
    return name, rows


def write_tnc_table(path, name, cols: list[tuple[str, int]], rows: list[dict]):
    with open(path, "w", encoding="latin-1", errors="replace", newline="\r\n") as f:
        f.write(f"BEGIN {name} MM\n")
        f.write("".join(c.ljust(w) for c, w in cols).rstrip() + "\n")
        for r in rows:
            f.write("".join(str(r.get(c, "")).ljust(w)[:w] if i + 1 < len(cols) else str(r.get(c, ""))
                            for i, (c, w) in enumerate(cols)).rstrip() + "\n")
        f.write("[END]\n")


def import_tnc_cutdata(cd: CutData, path) -> int:
    """Schnittdatentabelle (.TAB / .CDT, Spalten WMAT TMAT VC1 F1 VC2 F2 …) übernehmen."""
    _n, rows = read_tnc_table(path)
    added = 0
    for r in rows:
        wm, tm = r.get("WMAT", ""), r.get("TMAT", "")
        if not wm or not tm:
            continue
        new = {"WMAT": wm, "TMAT": tm, "TYPE": "", "DOC": ""}
        for j in (1, 2):
            new[f"VC{j}"] = _f(r.get(f"VC{j}"))
            new[f"F{j}"] = _f(r.get(f"F{j}"))
        old = next((x for x in cd.table if _key(x["WMAT"]) == _key(wm) and _key(x["TMAT"]) == _key(tm)), None)
        if old:
            old.update(new)
        else:
            cd.table.append(new)
        if tm not in cd.tmats:
            cd.tmats.append(tm)
        added += 1
    return added


def export_tnc_cutdata(cd: CutData, path):
    rows = [{"NR": i, "WMAT": r.get("WMAT", ""), "TMAT": r.get("TMAT", ""),
             "VC1": f"{_f(r.get('VC1')):g}" if _f(r.get("VC1")) else "",
             "F1": f"{_f(r.get('F1')):g}" if _f(r.get("F1")) else "",
             "VC2": f"{_f(r.get('VC2')):g}" if _f(r.get("VC2")) else "",
             "F2": f"{_f(r.get('F2')):g}" if _f(r.get("F2")) else ""} for i, r in enumerate(cd.table)]
    write_tnc_table(path, os.path.basename(path).upper(),
                    [("NR", 6), ("WMAT", 33), ("TMAT", 17), ("VC1", 9), ("F1", 9), ("VC2", 9), ("F2", 9)], rows)


def import_tnc_wmat(cd: CutData, path) -> int:
    """Werkstofftabelle (WMAT.TAB): Spalte NAME bzw. WMAT, optional DOC/GROUP."""
    _n, rows = read_tnc_table(path)
    n = 0
    for r in rows:
        name = r.get("NAME") or r.get("WMAT") or r.get("MAT")
        if not name:
            continue
        if cd.material(name) is None:
            cd.materials.append({"NAME": name, "GROUP": (r.get("GROUP") or "").upper(), "ALIASES": "",
                                 "DOC": r.get("DOC", "")})
            n += 1
    return n


def export_tnc_wmat(cd: CutData, path):
    rows = [{"NR": i, "NAME": m["NAME"], "DOC": (m.get("GROUP", "") + " " + m.get("DOC", "")).strip()}
            for i, m in enumerate(cd.materials)]
    write_tnc_table(path, "WMAT.TAB", [("NR", 6), ("NAME", 33), ("DOC", 33)], rows)


# ---------------------------------------------------------------- Fusion-Werkzeugbibliothek
FUSION_TYPES = {
    "flat end mill": "endmill", "bull nose end mill": "torus", "ball end mill": "ball", "face mill": "face",
    "slot mill": "disc", "chamfer mill": "chamfer", "counter sink": "chamfer", "dovetail mill": "other",
    "lollipop mill": "ball", "tapered mill": "endmill", "radius mill": "other", "drill": "drill",
    "spot drill": "center", "center drill": "center", "reamer": "reamer", "boring bar": "boring",
    "counter bore": "endmill", "tap right hand": "tap", "tap left hand": "tap", "thread mill": "threadmill",
    "probe": "probe", "engrave": "engrave",
}
FUSION_BMC = {"carbide": "HM", "hss": "HSS", "ceramics": "Keramik", "cobalt": "HSS-E", "ti coated": "HSS beschichtet",
              "cbn": "CBN", "pcd": "PKD"}


def _fusion_presets(tool_json) -> list[dict]:
    out = []
    for p in (tool_json.get("start-values") or {}).get("presets") or []:
        mat = (p.get("material") or {}).get("category") or ""
        name = (p.get("name") or "").strip()
        out.append({
            "NAME": name, "WMAT": "" if mat in ("", "all") else mat, "OP": "",
            "VC": _f(p.get("v_c")), "FZ": _f(p.get("f_z")), "FN": _f(p.get("f_n")) if p.get("use-feed-per-revolution")
            else None, "N": _f(p.get("n")), "VF": _f(p.get("v_f")), "VF_PLUNGE": _f(p.get("v_f_plunge")),
            "AP": _f(p.get("stepdown")) if p.get("use-stepdown") else None,
            "AE": _f(p.get("stepover")) if p.get("use-stepover") else None,
            "COOLANT": p.get("tool-coolant") or "",
        })
    return out


def import_fusion(db, path_or_data, first: int | None = None) -> list[tuple[int, str, list]]:
    """Fusion-Werkzeugbibliothek (JSON) übernehmen: Geometrie, Schneidstoff, Presets.
    Werkzeugnummer = Fusion-Nummer (post-process number), wenn frei; gleiche GUID -> aktualisieren."""
    from .tooldb import new_tool

    if isinstance(path_or_data, (str, os.PathLike)):
        try:
            with open(path_or_data, encoding="utf-8-sig") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            raise CutDataError(_t("Fusion-Bibliothek nicht lesbar: {0}").format(e)) from e
    else:
        data = path_or_data
    tools = data.get("data") if isinstance(data, dict) else None
    if not isinstance(tools, list):
        raise CutDataError(_t("Keine Fusion-Werkzeugbibliothek (Eintrag \"data\" fehlt)"))
    done = []
    nxt = first
    for tj in tools:
        if tj.get("type") in ("holder", "shaft"):
            continue
        notes = []
        g = tj.get("geometry") or {}
        unit = tj.get("unit", "millimeters")
        k = 25.4 if unit.startswith("inch") else 1.0
        typ = FUSION_TYPES.get(tj.get("type", ""), "other")
        if typ == "other":
            notes.append(_t("Fusion-Typ „{0}“ als Sonstiges übernommen").format(tj.get("type")))
        d = {"TYPE": typ, "DOC": (tj.get("description") or "").strip(), "MFR": tj.get("vendor") or "",
             "ORDER": tj.get("product-id") or "", "TMAT": FUSION_BMC.get((tj.get("BMC") or "").lower(), tj.get("BMC") or ""),
             "FUSION_GUID": tj.get("guid")}
        dc = _f(g.get("DC"))
        if dc:
            d["R"] = round(dc * k / 2, 4)
        if _f(g.get("RE")):
            d["R2"] = round(_f(g["RE"]) * k, 4)
        if _f(g.get("NOF")):
            d["CUT"] = int(_f(g["NOF"]))
        if _f(g.get("LCF")):
            d["LCUTS"] = round(_f(g["LCF"]) * k, 4)
        if _f(g.get("LB")):
            d["LU"] = round(_f(g["LB"]) * k, 4)
        if _f(g.get("SIG")):
            d["T_ANGLE"] = _f(g["SIG"])
        if _f(g.get("TA")) and typ == "chamfer":
            d["T_ANGLE"] = 2 * _f(g["TA"])
        if _f(g.get("TP")):
            d["PITCH"] = round(_f(g["TP"]) * k, 4)
        gl = _f(g.get("assemblyGaugeLength"))
        if gl:
            d["L"] = round(gl * k, 4)
            notes.append(_t("Länge L aus Fusion (mit Halter) – messen empfohlen"))
        else:
            notes.append(_t("Länge L messen (nicht in den Fusion-Daten)"))
        d["PRESETS"] = _fusion_presets(tj)
        if (tj.get("holder") or {}).get("description"):
            d["HOLDER"] = tj["holder"]["description"]
        name = re.sub(r"\s+", "_", d["DOC"])[:40] or f"FUSION_{len(done) + 1}"
        match = [t for t, x in db.tools.items() if tj.get("guid") and x.get("FUSION_GUID") == tj.get("guid")]
        if match:
            t = match[0]
            keep = {k2: db.tools[t][k2] for k2 in ("NAME", "L", "DL", "DR", "DR2", "TIME1", "CUR_TIME", "TL", "RT")
                    if k2 in db.tools[t]}
            db.tools[t].update(d)
            db.tools[t].update(keep)
            done.append((t, "aktualisiert", [n for n in notes if "Länge L" not in n]))
            continue
        num = int(_f((tj.get("post-process") or {}).get("number")) or 0)
        if num and num not in db.tools and first is None:
            t = num
        else:
            t = db.free_number(nxt or (num or None) or 1)
            if num and num != t:
                notes.append(_t("Fusion-Nummer {0} schon vergeben – als {1} angelegt").format(num, t))
        if name in db.names():
            name = f"{name}_{t}"
        d["NAME"] = name
        db.add(new_tool(t, **d))
        if nxt:
            nxt = t + 1
        done.append((t, "neu", notes))
    return done
