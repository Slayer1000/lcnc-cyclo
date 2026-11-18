"""Farben und Stylesheet im Stil einer Werkstatt-Bedienoberfläche (Hell-/Dunkelmodus).

Eigene Gestaltung - keine Original-Grafiken oder Logos des Steuerungsherstellers.
"""

from __future__ import annotations


from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    name: str
    bg: str  # Fensterhintergrund
    panel: str  # Arbeitsbereich
    panel_head: str  # Kopfzeile Arbeitsbereich
    bar: str  # Steuerungsleiste / Herstellerleiste
    bar_fg: str
    bar_active: str
    text: str
    text_dim: str
    border: str
    accent: str  # Blau: Auswahl, aktive Reiter
    accent_fg: str
    ok: str  # Grün: aktiv / bereit
    warn: str
    error: str
    button: str
    button_hover: str
    button_pressed: str
    editor_bg: str
    editor_line: str
    syn_keyword: str
    syn_number: str
    syn_param: str
    syn_comment: str
    syn_blocknr: str
    syn_cycle: str


LIGHT = Palette(
    name="hell",
    bg="#d9dce0", panel="#ffffff", panel_head="#eceef1", bar="#2f3439", bar_fg="#e8eaed",
    bar_active="#4a90d9", text="#1d2125", text_dim="#6b737b", border="#b9bec5",
    accent="#1f6fc5", accent_fg="#ffffff", ok="#2e9a47", warn="#e8a317", error="#d23b2f",
    button="#f4f5f7", button_hover="#e3e7ec", button_pressed="#c9d6e6",
    editor_bg="#ffffff", editor_line="#e8f1fb",
    syn_keyword="#1f5fa8", syn_number="#1d2125", syn_param="#8a3fb3", syn_comment="#2e7d32",
    syn_blocknr="#8a9199", syn_cycle="#b25b00",
)

DARK = Palette(
    name="dunkel",
    bg="#16191c", panel="#22262a", panel_head="#2b3035", bar="#0f1113", bar_fg="#d5d9de",
    bar_active="#4a90d9", text="#e4e7ea", text_dim="#8e969e", border="#3a4047",
    accent="#3b8be0", accent_fg="#ffffff", ok="#3fbf62", warn="#f0b43c", error="#ef5a4c",
    button="#2d3237", button_hover="#363c42", button_pressed="#28466a",
    editor_bg="#1b1e21", editor_line="#26313d",
    syn_keyword="#6fb0ff", syn_number="#e4e7ea", syn_param="#d39cf5", syn_comment="#7cc47f",
    syn_blocknr="#6f777f", syn_cycle="#ffad5c",
)


def stylesheet(p: Palette, font_pt: int = 11) -> str:
    return f"""
* {{ font-family: "DejaVu Sans", "Noto Sans", sans-serif; font-size: {font_pt}pt; color: {p.text}; }}
QMainWindow, #Central {{ background: {p.bg}; }}

/* Steuerungsleiste und Herstellerleiste */
#ModeBar, #OemBar {{ background: {p.bar}; }}
#ModeBar QToolButton, #OemBar QToolButton {{
    background: transparent; border: none; border-radius: 6px; color: {p.bar_fg};
    padding: 4px; font-size: {font_pt - 3}pt;
}}
#ModeBar QToolButton:hover, #OemBar QToolButton:hover {{ background: rgba(255,255,255,0.08); }}
#ModeBar QToolButton:checked, #OemBar QToolButton:checked {{ background: {p.bar_active}; color: white; }}
#ModeBar #Clock {{ color: {p.bar_fg}; font-size: {font_pt - 2}pt; }}
#OemBar QToolButton#NcStart {{ background: {p.ok}; color: white; font-weight: bold; }}
#OemBar QToolButton#NcStop {{ background: {p.error}; color: white; font-weight: bold; }}
#OemBar QToolButton#NcStart:disabled, #OemBar QToolButton#NcStop:disabled {{ background: #555; color: #999; }}
#OemBar QLabel {{ color: {p.bar_fg}; font-size: {font_pt - 3}pt; }}
#OemBar QSlider::groove:vertical {{ background: #555; width: 8px; border-radius: 4px; }}
#OemBar QSlider::handle:vertical {{ background: {p.bar_fg}; height: 18px; margin: 0 -6px; border-radius: 4px; }}
#OemBar QSlider::add-page:vertical {{ background: {p.accent}; border-radius: 4px; }}

/* Informationsleiste */
#InfoBar {{ background: {p.panel}; border-bottom: 1px solid {p.border}; }}
#InfoBar #ModeTitle {{ font-size: {font_pt + 4}pt; font-weight: bold; }}
#InfoBar .StatusChip, #InfoBar QLabel[chip="true"] {{
    background: {p.panel_head}; border: 1px solid {p.border}; border-radius: 4px; padding: 2px 8px;
}}
#InfoBar QLabel[state="ok"] {{ background: {p.ok}; color: white; border-color: {p.ok}; }}
#InfoBar QLabel[state="warn"] {{ background: {p.warn}; color: black; border-color: {p.warn}; }}
#InfoBar QLabel[state="error"] {{ background: {p.error}; color: white; border-color: {p.error}; }}
#InfoBar QToolButton {{ border: none; padding: 4px; border-radius: 4px; }}
#InfoBar QToolButton:hover {{ background: {p.button_hover}; }}

/* Anwendungsleiste */
#AppBar {{ background: {p.bg}; }}
#AppBar QTabBar::tab {{
    background: {p.panel_head}; border: 1px solid {p.border}; border-bottom: none;
    padding: 6px 18px; margin-right: 2px; border-top-left-radius: 6px; border-top-right-radius: 6px;
    min-width: 90px;
}}
#AppBar QTabBar::tab:selected {{ background: {p.panel}; border-top: 3px solid {p.accent}; color: {p.accent}; }}
#AppBar QToolButton {{ background: {p.button}; border: 1px solid {p.border}; border-radius: 4px; padding: 4px 10px; }}

/* Arbeitsbereiche */
#Workspace {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 4px; }}
#WorkspaceHead {{ background: {p.panel_head}; border-bottom: 1px solid {p.border};
    border-top-left-radius: 4px; border-top-right-radius: 4px; }}
#WorkspaceHead QLabel {{ font-weight: bold; }}
#WorkspaceHead QToolButton {{ border: none; padding: 2px; }}
#WorkspaceHead QToolButton:hover {{ background: {p.button_hover}; border-radius: 3px; }}
QSplitter::handle {{ background: {p.bg}; }}

/* Funktionsleiste */
#FunctionBar {{ background: {p.bg}; border-top: 1px solid {p.border}; }}
#FunctionBar QPushButton {{
    background: {p.button}; border: 1px solid {p.border}; border-radius: 5px;
    padding: 8px 10px; min-height: 34px; min-width: 48px;
}}
#FunctionBar QPushButton:hover {{ background: {p.button_hover}; }}
#FunctionBar QPushButton:pressed, #FunctionBar QPushButton:checked {{ background: {p.button_pressed}; border-color: {p.accent}; }}
#FunctionBar QPushButton:disabled {{ color: {p.text_dim}; }}

/* Allgemein */
QPushButton {{ background: {p.button}; border: 1px solid {p.border}; border-radius: 4px; padding: 5px 12px; }}
QPushButton:hover {{ background: {p.button_hover}; }}
QPushButton:checked {{ background: {p.button_pressed}; border-color: {p.accent}; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {p.editor_bg}; border: 1px solid {p.border}; border-radius: 3px; padding: 4px;
}}
/* Eingabefelder in Tabellen/Formularen: ohne Innenabstand, sonst schneidet die Zeile die Zahl ab */
QAbstractItemView QLineEdit, QAbstractItemView QComboBox, QAbstractItemView QSpinBox,
QAbstractItemView QDoubleSpinBox {{
    padding: 0px 3px; margin: 0px; border: 2px solid {p.accent}; border-radius: 0px;
}}
QTreeView::item, QTableView::item {{ padding: 3px 2px; }}
QPlainTextEdit, QTextEdit {{ background: {p.editor_bg}; border: none; selection-background-color: {p.accent}; }}
QTableView, QTreeView, QListView {{
    background: {p.editor_bg}; alternate-background-color: {p.panel_head}; gridline-color: {p.border};
    border: none; selection-background-color: {p.accent}; selection-color: {p.accent_fg};
}}
QHeaderView::section {{ background: {p.panel_head}; border: none; border-right: 1px solid {p.border};
    border-bottom: 1px solid {p.border}; padding: 4px; font-weight: bold; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: {p.panel_head}; padding: 5px 12px; border: 1px solid {p.border}; border-bottom: none; }}
QTabBar::tab:selected {{ background: {p.panel}; color: {p.accent}; }}
QMenu {{ background: {p.panel}; border: 1px solid {p.border}; }}
QMenu::item:selected {{ background: {p.accent}; color: {p.accent_fg}; }}
QScrollBar:vertical {{ background: {p.panel_head}; width: 14px; }}
QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 6px; min-height: 30px; margin: 2px; }}
QScrollBar:horizontal {{ background: {p.panel_head}; height: 14px; }}
QScrollBar::handle:horizontal {{ background: {p.border}; border-radius: 6px; min-width: 30px; margin: 2px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
"""


def qpalette(p: Palette):
    """Vollständige Qt-Farbpalette aus dem Farbschema – nichts wird vom Desktop-Thema übernommen
    (sonst landen z. B. bei einem dunklen KDE-Thema helle Schrift auf heller Markierung)."""
    from PyQt5.QtGui import QColor, QPalette

    qp = QPalette()
    roles = {
        QPalette.Window: p.bg, QPalette.WindowText: p.text, QPalette.Base: p.editor_bg,
        QPalette.AlternateBase: p.panel_head, QPalette.Text: p.text, QPalette.Button: p.button,
        QPalette.ButtonText: p.text, QPalette.BrightText: p.error, QPalette.Highlight: p.accent,
        QPalette.HighlightedText: p.accent_fg, QPalette.ToolTipBase: p.panel, QPalette.ToolTipText: p.text,
        QPalette.Link: p.accent, QPalette.Light: p.panel, QPalette.Midlight: p.panel_head,
        QPalette.Mid: p.border, QPalette.Dark: p.border, QPalette.Shadow: p.bar,
    }
    for group in (QPalette.Active, QPalette.Inactive):
        for role, col in roles.items():
            qp.setColor(group, role, QColor(col))
        qp.setColor(group, QPalette.PlaceholderText, QColor(p.text_dim))
    for role, col in roles.items():
        qp.setColor(QPalette.Disabled, role, QColor(col))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        qp.setColor(QPalette.Disabled, role, QColor(p.text_dim))
    return qp


def apply(app, p: Palette, font_pt: int = 11):
    """Farbschema auf die ganze Anwendung anwenden (Stil Fusion, eigene Palette, Stylesheet)."""
    app.setStyle("Fusion")
    app.setPalette(qpalette(p))
    app.setStyleSheet(stylesheet(p, font_pt))
