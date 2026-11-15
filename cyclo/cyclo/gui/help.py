"""Hilfe-Fenster: zeigt die Markdown-Hilfe aus ``doc/hilfe`` (Bilder, Querverweise, Zyklus-Anker)."""

from __future__ import annotations

from ..i18n import _t

import os
import re

from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import QDialog, QHBoxLayout, QPushButton, QTextBrowser, QVBoxLayout

from .. import CYCLO_ROOT

HELP_DIR = os.path.join(CYCLO_ROOT, "doc", "hilfe")

# Betriebsart -> Kapitel (F1 / ?)
CHAPTER = {"start": "README.md", "files": "01_oberflaeche.md", "tables": "06_tabellen.md",
           "program": "02_programmieren.md", "manual": "04_manuell.md", "run": "05_programmlauf.md"}

_CSS = """
body { font-family: 'DejaVu Sans'; font-size: 11pt; }
h1 { font-size: 20pt; } h2 { font-size: 15pt; margin-top: 18px; } h3 { font-size: 13pt; margin-top: 14px; }
table { border-collapse: collapse; } th, td { border: 1px solid #b9bec5; padding: 3px 6px; }
th { background: #eceef1; } code, pre { font-family: 'DejaVu Sans Mono'; background: #f3f4f6; }
blockquote { color: #6b737b; }
"""


def to_html(md_text: str, img_width: int = 0) -> str | None:
    """Markdown -> HTML mit python-markdown (falls installiert), sonst None (Qt rendert selbst)."""
    try:
        import markdown
    except ImportError:
        return None
    body = markdown.markdown(md_text, extensions=["tables", "fenced_code", "toc"])
    # Anker für QTextBrowser (kennt name=, nicht id=)
    body = re.sub(r'<a id="([^"]+)"></a>', r'<a name="\1"></a>', body)
    body = re.sub(r'<(h[1-6]) id="([^"]+)">', r'<\1><a name="\2"></a>', body)
    if img_width:  # Bildschirmfotos auf Fensterbreite verkleinern (QTextBrowser kennt keine %-Breiten)
        body = re.sub(r'<img ([^>]*src="[^"]+\.png")', rf'<img width="{img_width}" \1', body)
    return f"<html><head><style>{_CSS}</style></head><body>{body}</body></html>"


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_t("Hilfe – LCNC-Cyclo"))
        self.resize(1100, 820)
        lay = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.btn_back = QPushButton(_t("◀ Zurück"))
        self.btn_fwd = QPushButton(_t("Vor ▶"))
        home = QPushButton(_t("Inhalt"))
        for b in (self.btn_back, self.btn_fwd, home):
            bar.addWidget(b)
        bar.addStretch(1)
        lay.addLayout(bar)
        self.view = QTextBrowser()
        self.view.setOpenLinks(False)
        self.view.anchorClicked.connect(self._link)
        lay.addWidget(self.view, 1)
        self.history: list[tuple[str, str]] = []
        self.pos = -1
        self.btn_back.clicked.connect(lambda: self._step(-1))
        self.btn_fwd.clicked.connect(lambda: self._step(1))
        home.clicked.connect(lambda: self.show_page("README.md"))
        self.current = ""

    # ------------------------------------------------------------------
    def show_page(self, page: str, anchor: str = "", record=True):
        path = os.path.join(HELP_DIR, page)
        if not os.path.exists(path):
            self.view.setPlainText(_t('Hilfe nicht gefunden: {0}').format(path))
            return
        if page != self.current:
            with open(path, encoding="utf-8") as f:
                md = f.read()
            html = to_html(md, max(1000, min(1400, self.view.viewport().width() - 30)))
            self.view.document().setBaseUrl(QUrl.fromLocalFile(path))
            self.view.setSearchPaths([HELP_DIR])
            if html is None:  # ohne python-markdown: Qt wandelt, Bildschirmfotos trotzdem verkleinern
                from PyQt5.QtGui import QTextDocument

                tmp = QTextDocument()
                tmp.setMarkdown(md)
                w = max(1000, min(1400, self.view.viewport().width() - 30))
                html = re.sub(r'<img src="([^"]+\.png)"', rf'<img width="{w}" src="\1"', tmp.toHtml())
            self.view.setHtml(html)
            self.current = page
        if anchor:
            self.view.scrollToAnchor(anchor)
        else:
            self.view.verticalScrollBar().setValue(0)
        if record:
            self.history = self.history[: self.pos + 1] + [(page, anchor)]
            self.pos = len(self.history) - 1
        self.btn_back.setEnabled(self.pos > 0)
        self.btn_fwd.setEnabled(self.pos < len(self.history) - 1)

    def _step(self, d):
        p = self.pos + d
        if 0 <= p < len(self.history):
            self.pos = p
            self.show_page(*self.history[p], record=False)

    def _link(self, url: QUrl):
        if url.scheme() in ("http", "https"):
            QDesktopServices.openUrl(url)
            return
        target = url.toString()
        page, _, anchor = target.partition("#")
        page = os.path.basename(page) if page else self.current
        if not page.endswith(".md"):
            QDesktopServices.openUrl(url)
            return
        self.show_page(page, anchor)


_dialog: HelpDialog | None = None


def show_help(parent, page="README.md", anchor=""):
    global _dialog
    if _dialog is None:
        _dialog = HelpDialog(parent)
    _dialog.show()
    _dialog.show_page(page, anchor)
    _dialog.raise_()
    _dialog.activateWindow()
    return _dialog
