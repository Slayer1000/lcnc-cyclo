#!/usr/bin/env python3
"""Bedienungshilfe als PDF (Deutsch und Englisch), zum Verlinken und Herunterladen.

    python3 tools/hilfe_pdf.py               # beide Sprachen
    python3 tools/hilfe_pdf.py --lang en     # nur Englisch

Setzt ``doc/hilfe`` bzw. ``doc/help/en`` (README + Kapitel 01…11, mit Bildern) zu einer Datei zusammen:
pandoc macht aus jedem Kapitel HTML, Verweise zwischen den Kapiteln werden zu Sprüngen innerhalb der Datei,
ein Chromium ohne Fenster druckt das Ganze als A4-PDF (mit Lesezeichen je Überschrift).
Ergebnis: ``doc/LCNC-Cyclo_Hilfe_DE.pdf`` und ``doc/LCNC-Cyclo_Help_ENG.pdf``.

Braucht ``pandoc`` und Chromium/Chrome (Debian: ``apt install pandoc chromium``; anderer Pfad über die
Umgebungsvariable ``CHROME``). Nach Änderungen an der Hilfe neu erzeugen und mit committen.
"""

from __future__ import annotations

import argparse
import datetime
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOC = os.path.join(ROOT, "doc")
REPO_URL = "https://github.com/Slayer1000/lcnc-cyclo/blob/master/cyclo/doc/"

LANGS = {
    "de": dict(src="hilfe", out="LCNC-Cyclo_Hilfe_DE.pdf", title="LCNC-Cyclo – Bedienungshilfe",
               sub="Dialogbedienung für LinuxCNC", stand="Stand", contents="Inhalt", html_lang="de"),
    "en": dict(src="help/en", out="LCNC-Cyclo_Help_ENG.pdf", title="LCNC-Cyclo – User help",
               sub="Dialog operation for LinuxCNC", stand="As of", contents="Contents", html_lang="en"),
}

CSS = """
@page { size: A4; margin: 16mm 15mm 16mm 15mm; }
body { font-family: "DejaVu Sans", "Liberation Sans", Arial, sans-serif; font-size: 9.5pt; line-height: 1.4;
       color: #1d2125; }
h1 { font-size: 19pt; color: #1f5fa8; border-bottom: 2px solid #3b8be0; padding-bottom: 3pt; margin-top: 0; }
h2 { font-size: 13.5pt; color: #1f5fa8; margin-top: 16pt; break-after: avoid; }
h3 { font-size: 11pt; margin-top: 12pt; break-after: avoid; }
h4 { font-size: 10pt; break-after: avoid; }
section.chapter { break-before: page; }
img { max-width: 100%; max-height: 225mm; display: block; margin: 6pt auto; break-inside: avoid; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0; font-size: 8.5pt; }
th, td { border: 1px solid #c4cad1; padding: 2.5pt 4pt; vertical-align: top; text-align: left; }
th { background: #e8eef5; }
tr { break-inside: avoid; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8.5pt; background: #f1f3f5; padding: 0 2pt; }
pre { background: #f1f3f5; border: 1px solid #dde2e6; padding: 5pt; white-space: pre-wrap; font-size: 8pt;
      break-inside: avoid; }
pre code { background: none; padding: 0; }
blockquote { border-left: 3px solid #ffad5c; margin: 6pt 0; padding: 2pt 8pt; color: #444; background: #fff7ee; }
a { color: #1f5fa8; text-decoration: none; }
.title { height: 250mm; display: flex; flex-direction: column; justify-content: center; align-items: center;
         text-align: center; }
.title img { width: 150mm; max-height: none; }
.title h1 { border: none; font-size: 26pt; margin: 18pt 0 4pt 0; }
.title p { font-size: 12pt; color: #555; margin: 2pt; }
"""


def chapters(src: str) -> list[str]:
    files = sorted(f for f in os.listdir(src) if re.match(r"\d\d_.*\.md$", f))
    return ["README.md"] + files


def find_chrome() -> str:
    cands = [os.environ.get("CHROME", "")] + [shutil.which(n) or "" for n in (
        "chromium", "chromium-browser", "google-chrome", "google-chrome-stable")] + ["/opt/pw-browsers/chromium"]
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    sys.exit("Chromium/Chrome nicht gefunden (apt install chromium, oder CHROME=/pfad/zu/chrome)")


def chapter_html(src: str, name: str, files: list[str]) -> str:
    out = subprocess.run(["pandoc", "-f", "gfm", "-t", "html5", os.path.join(src, name)],
                         check=True, capture_output=True, text=True).stdout
    sid = "chap-" + name[:-3]

    def href(m):
        u = html.unescape(m.group(1))
        if re.match(r"[a-z]+:", u):
            return m.group(0)
        path, _, anc = u.partition("#")
        if path == "":
            return m.group(0)
        base = os.path.basename(path)
        if os.path.normpath(os.path.join(src, path)) == os.path.join(src, base) and base in files:
            return f'href="#{anc or "chap-" + base[:-3]}"'
        # außerhalb der Hilfe (andere Sprache, Repo-Dateien): Link auf GitHub
        rel = os.path.relpath(os.path.normpath(os.path.join(src, path)), DOC)
        return f'href="{REPO_URL}{rel}{"#" + anc if anc else ""}"'

    def img(m):
        u = html.unescape(m.group(1))
        if re.match(r"[a-z]+:", u):
            return m.group(0)
        return f'src="file://{os.path.abspath(os.path.join(src, u))}"'

    out = re.sub(r'href="([^"]*)"', href, out)
    out = re.sub(r'src="([^"]*)"', img, out)
    return f'<section class="chapter" id="{sid}">\n{out}\n</section>\n'


def build(lang: str, date: str, chrome: str) -> str:
    cfg = LANGS[lang]
    src = os.path.join(DOC, cfg["src"])
    files = chapters(src)
    logo = os.path.join(DOC, "logo", "lcnc-cyclo_banner.svg")
    body = [f'<div class="title"><img src="file://{logo}" alt="LCNC-Cyclo">'
            f'<h1>{html.escape(cfg["title"])}</h1><p>{html.escape(cfg["sub"])}</p>'
            f'<p>{cfg["stand"]}: {date}</p></div>']
    body += [chapter_html(src, f, files) for f in files]
    doc = (f'<!DOCTYPE html><html lang="{cfg["html_lang"]}"><head><meta charset="utf-8">'
           f'<title>{html.escape(cfg["title"])}</title><style>{CSS}</style></head><body>'
           + "\n".join(body) + "</body></html>")
    out = os.path.join(DOC, cfg["out"])
    with tempfile.TemporaryDirectory() as tmp:
        page = os.path.join(tmp, "hilfe.html")
        with open(page, "w", encoding="utf-8") as f:
            f.write(doc)
        subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--allow-file-access-from-files",
                        "--no-pdf-header-footer", "--generate-pdf-document-outline", "--no-first-run",
                        "--disable-background-networking", "--disable-component-update",
                        f"--user-data-dir={os.path.join(tmp, 'profil')}",
                        f"--print-to-pdf={out}", "file://" + page],
                       check=True, capture_output=True)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lang", choices=sorted(LANGS), help="nur diese Sprache (Vorgabe: beide)")
    ap.add_argument("--date", default=datetime.date.today().strftime("%d.%m.%Y"))
    a = ap.parse_args()
    if not shutil.which("pandoc"):
        sys.exit("pandoc fehlt (apt install pandoc)")
    chrome = find_chrome()
    for lang in ([a.lang] if a.lang else ["de", "en"]):
        out = build(lang, a.date, chrome)
        print(f"{out}: {os.path.getsize(out) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
