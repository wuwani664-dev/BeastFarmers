"""Cyberpunk ("Neon Purgatory") theme for the AutoFarmers GUI: palette, fonts, the app stylesheet, the angled
Start/Stop buttons, ON/OFF pill checkboxes, a pickable button colour and an optional neon pulse.

Look only: nothing in here changes what a farmer does.
"""
import json
import math
import os

from PyQt5.QtCore import QEvent, QObject, QPointF, Qt, QTimer
from PyQt5.QtGui import QColor, QFontDatabase, QPainter, QPainterPath, QPolygonF
from PyQt5.QtWidgets import (
    QAbstractButton,
    QComboBox,
    QGraphicsDropShadowEffect,
    QStyledItemDelegate,
    QWidget,
)

SCRIPTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # .../AutoFarming/scripts
_ROOT_DIR = os.path.dirname(SCRIPTS_DIR)
_FONTS_DIR = os.path.join(SCRIPTS_DIR, "gui", "fonts")
_GRID_PNG = os.path.join(_ROOT_DIR, "gui_images", "cyber", "grid.png").replace("\\", "/")
_SETTINGS_FILE = os.path.join(SCRIPTS_DIR, "config", "cyber_theme.json")
_ASSET_DIR = os.path.join(SCRIPTS_DIR, "config", "cyber_assets")  # generated from the chosen colours

# Fixed neon colours
CYAN = "#22e3ff"
MAGENTA = "#ff3fa4"  # log text only (no pink buttons)
YELLOW = "#f5e663"
GREEN = "#39ff9e"
RED = "#ff3b5c"

# Button colour presets (Start stays green and Stop red, so they are never confused)
ACCENT_PRESETS = {
    "Cyan": "#22e3ff",
    "Blue": "#3d8bff",
    "Green": "#39ff9e",
    "Red": "#ff3b5c",
    "Yellow": "#f5e663",
    "Orange": "#ff9f1c",
    "Purple": "#a66bff",
}

HEAD_FONT = '"Orbitron", "Segoe UI", sans-serif'
UI_FONT = '"Rajdhani", "Segoe UI", sans-serif'
MONO_FONT = '"JetBrains Mono", "Cascadia Mono", Consolas, monospace'


# ── settings ──────────────────────────────────────────────────────────────

def load_settings() -> dict:
    data = {"accent": ACCENT_PRESETS["Cyan"], "pulse": True, "xmas": True}
    try:
        with open(_SETTINGS_FILE, encoding="utf-8") as fh:
            saved = json.load(fh)
        if QColor(str(saved.get("accent", ""))).isValid():
            data["accent"] = QColor(saved["accent"]).name()
        data["pulse"] = bool(saved.get("pulse", True))
        data["xmas"] = bool(saved.get("xmas", True))
    except (OSError, ValueError, AttributeError):
        pass
    return data


def save_settings(data: dict) -> None:
    os.makedirs(os.path.dirname(_SETTINGS_FILE), exist_ok=True)
    with open(_SETTINGS_FILE, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "accent": data.get("accent", CYAN),
                "pulse": bool(data.get("pulse", True)),
                "xmas": bool(data.get("xmas", True)),
            },
            fh,
            indent=2,
        )


SETTINGS = load_settings()


def _shade(hex_color: str, factor: int) -> str:
    """factor > 100 lighter, < 100 darker (QColor.lighter / darker)."""
    c = QColor(hex_color)
    return (c.lighter(factor) if factor >= 100 else c.darker(int(10000 / factor))).name()


def _ink(hex_color: str) -> str:
    """Dark text on a light neon fill, white on a dark one."""
    c = QColor(hex_color)
    lum = 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()
    return "#04121a" if lum > 0.35 else "#ffffff"


def _rgba(hex_color: str, alpha: float) -> str:
    c = QColor(hex_color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha})"


def make_palette(accent: str | None = None) -> dict:
    """Same keys as C_DARK / C_LIGHT in AutoFarmers.py, plus a few cyber-only ones."""
    accent = accent or SETTINGS["accent"]
    return {
        "bg": "#06070c",
        "surface": "transparent",  # big areas let the grid show through
        "panel": "#08101a",
        "panel2": "#0a1622",
        "panel3": "#0f2233",
        "border": "#16324a",
        "border2": "#1f4a66",
        "accent": accent,
        "accent_light": _shade(accent, 135),
        "accent_soft": _rgba(accent, 0.14),
        "accent_ink": _ink(accent),
        "running": GREEN,
        "warning": YELLOW,
        "error": RED,
        "blue": "#3d8bff",
        "cyan": CYAN,
        "magenta": MAGENTA,
        "text": "#d9e6f2",
        "dim": "#a9c4da",
        "muted": "#6f8aa3",
        "dark": "#2a4157",
        "darker": "#0f2233",
        "term_bg": "#050a10",
        "term_text": "#ff8cc8",  # log text is pink
        "tile_bg": "#08101a",
        "tile_hover": "#0c1826",
        "btn_sec_bg": "#0a1622",
        "btn_sec_text": accent,
    }


# ── fonts ─────────────────────────────────────────────────────────────────

_fonts_loaded = False


def load_fonts() -> bool:
    """Register the bundled Orbitron / Rajdhani / JetBrains Mono (needs a QApplication). True if all loaded."""
    global _fonts_loaded
    if _fonts_loaded:
        return True
    ok = True
    try:
        for name in sorted(os.listdir(_FONTS_DIR)):
            if name.lower().endswith(".ttf"):
                ok = QFontDatabase.addApplicationFont(os.path.join(_FONTS_DIR, name)) != -1 and ok
    except OSError:
        ok = False
    _fonts_loaded = True
    return ok


# ── generated images (depend on the chosen button colour) ────────────────

def _write(name: str, svg: str) -> str:
    os.makedirs(_ASSET_DIR, exist_ok=True)
    path = os.path.join(_ASSET_DIR, name)
    try:
        with open(path, encoding="utf-8") as fh:
            if fh.read() == svg:
                return path.replace("\\", "/")
    except OSError:
        pass
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(svg)
    return path.replace("\\", "/")


def _angled(name: str, fill: str, stroke: str | None = None) -> str:
    s = f' stroke="{stroke}" stroke-width="2"' if stroke else ""
    return _write(
        name,
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 52" preserveAspectRatio="none">'
        f'<polygon points="0,0 200,0 200,34 186,52 0,52" fill="{fill}"{s}/></svg>',
    )


def _pill(name: str, text: str, color: str, bg: str, border: str) -> str:
    return _write(
        name,
        '<svg xmlns="http://www.w3.org/2000/svg" width="46" height="22" viewBox="0 0 46 22">'
        f'<rect x="0.5" y="0.5" width="45" height="21" fill="{bg}" stroke="{border}"/>'
        f'<text x="23" y="15.5" text-anchor="middle" font-family="JetBrains Mono, Consolas, monospace"'
        f' font-size="11" font-weight="bold" fill="{color}">{text}</text></svg>',
    )


def _assets(p: dict) -> dict:
    a = p["accent"]
    return {
        "start": _angled("btn_start.svg", GREEN),
        "start_hover": _angled("btn_start_hover.svg", _shade(GREEN, 125)),
        "start_pressed": _angled("btn_start_pressed.svg", _shade(GREEN, 80)),
        "stop": _angled("btn_stop.svg", RED),
        "stop_hover": _angled("btn_stop_hover.svg", _shade(RED, 125)),
        "stop_pressed": _angled("btn_stop_pressed.svg", _shade(RED, 80)),
        "accent": _angled("btn_accent.svg", a),
        "accent_hover": _angled("btn_accent_hover.svg", _shade(a, 125)),
        "accent_pressed": _angled("btn_accent_pressed.svg", _shade(a, 80)),
        "disabled": _angled("btn_disabled.svg", "#0f2233", "#1f4a66"),
        "pill_on": _pill("pill_on.svg", "ON", GREEN, "#0b2a1f", GREEN),
        "pill_off": _pill("pill_off.svg", "OFF", "#6f8aa3", "#08101a", "#2a4157"),
        "pill_off_hover": _pill("pill_off_hover.svg", "OFF", "#a9c4da", "#08101a", a),
        "pill_on_dis": _pill("pill_on_dis.svg", "ON", "#2a4157", "#08101a", "#1f4a66"),
        "pill_off_dis": _pill("pill_off_dis.svg", "OFF", "#2a4157", "#08101a", "#16324a"),
        "chevron": _write(
            "chevron.svg",
            '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 12 12">'
            f'<path d="M2 4 L6 8 L10 4" fill="none" stroke="{a}" stroke-width="1.8"/></svg>',
        ),
        "check": _write(
            "check.svg",
            '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 12 12">'
            f'<path d="M2 6.5 L5 9 L10 3" fill="none" stroke="{p["accent_ink"]}" stroke-width="2"/></svg>',
        ),
        "radio": _write(
            "radio.svg",
            '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'
            f'<rect x="4" y="4" width="8" height="8" fill="{a}"/></svg>',
        ),
    }


# ── button styles ─────────────────────────────────────────────────────────

def _angled_btn(normal: str, hover: str, pressed: str, disabled: str, ink: str) -> str:
    return (
        f"QPushButton {{ border-image: url({normal}) 0 0 0 0 stretch stretch; border: 0; background: transparent;"
        f" color: {ink}; font-family: {HEAD_FONT}; font-weight: 700; font-size: 13px; letter-spacing: 2px;"
        f" padding: 10px 14px; min-height: 22px; }}"
        f"QPushButton:hover {{ border-image: url({hover}) 0 0 0 0 stretch stretch; }}"
        f"QPushButton:pressed {{ border-image: url({pressed}) 0 0 0 0 stretch stretch; }}"
        f"QPushButton:disabled {{ border-image: url({disabled}) 0 0 0 0 stretch stretch; color: #4d6a82; }}"
    )


def button_styles(p: dict) -> dict:
    """BTN_START / BTN_STOP / BTN_PAUSE / BTN_RESIZE / BTN_CLEAR for the cyber theme."""
    a = _assets(p)
    def outline(c: str, soft: str, text: str | None = None) -> str:
        return (
            f"QPushButton {{ background: transparent; border: 1px solid {c}; border-radius: 0; color: {text or c};"
            f" font-family: {HEAD_FONT}; font-weight: 700; font-size: 12px; letter-spacing: 2px; padding: 9px 10px; }}"
            f"QPushButton:hover {{ background: {soft}; }}"
            f"QPushButton:pressed {{ background: {c}; color: #04121a; }}"
            f"QPushButton:disabled {{ border-color: {p['border']}; color: {p['dark']}; background: transparent; }}"
        )

    return {
        "start": _angled_btn(a["start"], a["start_hover"], a["start_pressed"], a["disabled"], "#04121a"),
        "stop": _angled_btn(a["stop"], a["stop_hover"], a["stop_pressed"], a["disabled"], "#ffffff"),
        "accent": _angled_btn(a["accent"], a["accent_hover"], a["accent_pressed"], a["disabled"], p["accent_ink"]),
        "pause": outline(YELLOW, _rgba(YELLOW, 0.12)),
        "resize": outline(p["accent"], p["accent_soft"]),
        "clear": outline(p["border2"], p["panel3"], p["dim"]),
    }


# Christmas lights on Start: red, green, gold, blue (fill, text colour)
XMAS_LIGHTS = (("#ff3b5c", "#ffffff"), (GREEN, "#04121a"), ("#f5c542", "#04121a"), ("#3d8bff", "#ffffff"))


def xmas_styles(p: dict) -> list:
    """[(stylesheet, glow colour)] for each Christmas-light colour of the Start button."""
    a = _assets(p)
    out = []
    for i, (fill, ink) in enumerate(XMAS_LIGHTS):
        style = _angled_btn(
            _angled(f"btn_xmas{i}.svg", fill),
            _angled(f"btn_xmas{i}_hover.svg", _shade(fill, 125)),
            _angled(f"btn_xmas{i}_pressed.svg", _shade(fill, 80)),
            a["disabled"],
            ink,
        )
        out.append((style, QColor(fill)))
    return out


def card_style(p: dict, name: str, bg: str | None = None) -> str:
    return (
        f"QFrame#{name} {{ background: {bg or p['panel']}; border: 1px solid {p['border']}; border-radius: 0; }}"
        f" QFrame#{name} QLabel {{ background: transparent; border: none; }}"
    )


def flat_btn_style(p: dict, pad: str = "7px 14px") -> str:
    """Top-bar / back buttons: text only until hovered."""
    return f"""
    QPushButton {{
        background: transparent; border: 1px solid transparent; border-radius: 0;
        color: {p['dim']}; padding: {pad}; font-family: {UI_FONT}; font-size: 14px; font-weight: 600; letter-spacing: 1px;
    }}
    QPushButton:hover {{ color: {p['accent']}; border-color: {p['border2']}; background: {p['accent_soft']}; }}
    QPushButton:pressed {{ background: {p['panel3']}; }}
"""


# ── the app stylesheet ────────────────────────────────────────────────────

def make_stylesheet(p: dict) -> str:
    a = _assets(p)
    acc = p["accent"]
    grid = f"background-color: {p['bg']}; background-image: url({_GRID_PNG});"
    return f"""
QWidget {{
    background-color: transparent;
    color: {p['text']};
    font-family: {UI_FONT};
    font-size: 15px;
    font-weight: 500;
}}
QMainWindow, QDialog, QMessageBox, QInputDialog, QFileDialog, QProgressDialog, QColorDialog {{ {grid} }}
QAbstractScrollArea, QAbstractScrollArea > QWidget {{ background: transparent; border: none; }}
QFrame {{ border-radius: 0; }}

QLabel {{ background: transparent; color: {p['text']}; }}
QLabel[role="heading"] {{ font-family: {HEAD_FONT}; font-weight: 700; letter-spacing: 2px; color: {acc}; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QDateTimeEdit, QTimeEdit {{
    background-color: {p['panel2']};
    border: 1px solid {p['border2']};
    border-radius: 0;
    color: {p['text']};
    padding: 6px 10px;
    font-size: 15px;
    selection-background-color: {acc};
    selection-color: {p['accent_ink']};
}}
QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QPlainTextEdit:hover {{ border-color: {p['dim']}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus {{ border-color: {acc}; }}
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{ color: {p['dark']}; border-color: {p['border']}; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; border: none; }}

QComboBox {{
    background-color: {p['panel2']};
    border: 1px solid {p['border2']};
    border-radius: 0;
    color: {p['text']};
    padding: 6px 10px;
    font-size: 15px;
    font-weight: 600;
    min-height: 20px;
}}
QComboBox:hover {{ border-color: {p['dim']}; }}
QComboBox:focus, QComboBox:on {{ border-color: {acc}; color: {p['accent_light']}; }}
QComboBox:disabled {{ color: {p['dark']}; border-color: {p['border']}; }}
QComboBox::drop-down {{ border: none; background: transparent; width: 26px; }}
QComboBox::down-arrow {{ image: url({a['chevron']}); width: 12px; height: 12px; }}
QComboBoxPrivateContainer {{ background-color: {p['panel']}; border: 1px solid {acc}; border-radius: 0; padding: 0; }}
QComboBox QAbstractItemView {{
    background-color: {p['panel']};
    border: none;
    color: {p['text']};
    padding: 2px;
    outline: none;
    selection-background-color: {p['accent_soft']};
    selection-color: {p['accent_light']};
}}
QComboBox QAbstractItemView::item {{ min-height: 28px; padding: 2px 10px; border: none; }}
QComboBox QAbstractItemView::item:hover {{ background: {p['panel3']}; color: {p['text']}; }}
QComboBox QAbstractItemView::item:selected {{ background: {p['accent_soft']}; color: {p['accent_light']}; }}

QCheckBox {{ color: {p['dim']}; font-size: 15px; spacing: 10px; background: transparent; }}
QCheckBox:hover {{ color: {p['text']}; }}
QCheckBox:disabled {{ color: {p['dark']}; }}
QCheckBox::indicator {{ width: 46px; height: 22px; border: none; background: transparent; image: url({a['pill_off']}); }}
QCheckBox::indicator:hover {{ image: url({a['pill_off_hover']}); }}
QCheckBox::indicator:checked {{ image: url({a['pill_on']}); }}
QCheckBox::indicator:disabled {{ image: url({a['pill_off_dis']}); }}
QCheckBox::indicator:checked:disabled {{ image: url({a['pill_on_dis']}); }}

QRadioButton {{ color: {p['dim']}; spacing: 8px; background: transparent; }}
QRadioButton:hover {{ color: {p['text']}; }}
QRadioButton::indicator {{ width: 14px; height: 14px; border: 1px solid {p['border2']}; background: {p['panel2']}; border-radius: 0; }}
QRadioButton::indicator:hover {{ border-color: {acc}; }}
QRadioButton::indicator:checked {{ border-color: {acc}; image: url({a['radio']}); }}

QListWidget, QListView, QTreeView, QTableView, QTableWidget {{
    background: {p['panel']};
    border: 1px solid {p['border']};
    border-radius: 0;
    color: {p['dim']};
    font-size: 15px;
    outline: none;
    gridline-color: {p['border']};
}}
QListWidget::item, QListView::item {{ border-radius: 0; padding: 4px 8px; border-left: 2px solid transparent; }}
QListWidget::item:selected, QListView::item:selected {{ background: {p['accent_soft']}; color: {p['accent_light']}; border-left: 2px solid {acc}; }}
QListWidget::item:hover:!selected, QListView::item:hover:!selected {{ background: {p['panel3']}; color: {p['text']}; }}
QHeaderView::section {{
    background: {p['panel2']}; color: {p['muted']}; border: none; border-bottom: 1px solid {p['border2']};
    padding: 5px 8px; font-size: 12px; font-weight: 700; letter-spacing: 2px;
}}

QGroupBox {{
    background: {p['panel']};
    border: 1px solid {p['border']};
    border-radius: 0;
    margin-top: 18px;
    font-family: {HEAD_FONT};
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2px;
    color: {acc};
    padding: 12px 8px 8px 8px;
}}
QGroupBox::title {{
    subcontrol-origin: margin; subcontrol-position: top left; left: 10px; top: 0px; padding: 0 6px;
    color: {acc}; background-color: transparent;
}}
QGroupBox QLabel {{ color: {p['dim']}; font-weight: 500; font-size: 15px; }}

QPushButton {{
    border: 1px solid {p['border2']};
    border-radius: 0;
    padding: 7px 14px;
    color: {acc};
    background: {p['btn_sec_bg']};
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QPushButton:hover {{ background: {p['accent_soft']}; border-color: {acc}; color: {p['accent_light']}; }}
QPushButton:pressed {{ background: {acc}; border-color: {acc}; color: {p['accent_ink']}; }}
QPushButton:checked {{ background: {acc}; border-color: {acc}; color: {p['accent_ink']}; }}
QPushButton:disabled {{ color: {p['dark']}; border-color: {p['border']}; background: transparent; }}
QPushButton:focus {{ outline: none; }}
QToolButton {{ background: transparent; border: 1px solid transparent; color: {p['dim']}; padding: 4px; border-radius: 0; }}
QToolButton:hover {{ border-color: {p['border2']}; color: {acc}; background: {p['accent_soft']}; }}

QTabWidget::pane {{ border: 1px solid {p['border']}; background: transparent; top: -1px; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{
    background: transparent; color: {p['muted']}; border: none; padding: 9px 16px; margin-right: 2px;
    font-size: 14px; font-weight: 700; letter-spacing: 2px;
}}
QTabBar::tab:hover {{ color: {p['text']}; background: {p['panel3']}; }}
QTabBar::tab:selected {{ background: {acc}; color: {p['accent_ink']}; }}

QMenuBar {{ background: {p['panel']}; border-bottom: 1px solid {p['border']}; }}
QMenuBar::item {{ background: transparent; padding: 6px 12px; color: {p['dim']}; }}
QMenuBar::item:selected {{ background: {p['accent_soft']}; color: {acc}; }}
QMenu {{
    background-color: {p['panel']};
    border: 1px solid {acc};
    border-radius: 0;
    padding: 4px;
}}
QMenu::item {{ padding: 7px 22px 7px 14px; border-radius: 0; color: {p['text']}; background: transparent; }}
QMenu::item:selected {{ background: {p['accent_soft']}; color: {p['accent_light']}; }}
QMenu::item:disabled {{ color: {p['dark']}; }}
QMenu::separator {{ height: 1px; background: {p['border']}; margin: 4px 6px; }}
QMenu::indicator {{ width: 12px; height: 12px; }}
QMenu::indicator:checked {{ image: url({a['radio']}); }}

QToolTip {{
    background-color: {p['panel']};
    color: {p['text']};
    border: 1px solid {acc};
    border-radius: 0;
    padding: 5px 8px;
    font-family: {UI_FONT};
    font-size: 14px;
}}

QProgressBar {{
    background: {p['panel3']};
    border: none;
    border-radius: 0;
    max-height: 4px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{ background: {acc}; border-radius: 0; }}

QSlider::groove:horizontal {{ height: 4px; background: {p['panel3']}; }}
QSlider::sub-page:horizontal {{ background: {acc}; }}
QSlider::handle:horizontal {{ width: 10px; margin: -6px 0; background: {acc}; }}

QScrollBar:vertical {{ background: {p['bg']}; width: 10px; margin: 0; border-left: 1px solid {p['border']}; }}
QScrollBar::handle:vertical {{ background: {p['border2']}; min-height: 28px; margin: 2px; border-radius: 0; }}
QScrollBar::handle:vertical:hover {{ background: {acc}; }}
QScrollBar:horizontal {{ background: {p['bg']}; height: 10px; margin: 0; border-top: 1px solid {p['border']}; }}
QScrollBar::handle:horizontal {{ background: {p['border2']}; min-width: 28px; margin: 2px; border-radius: 0; }}
QScrollBar::handle:horizontal:hover {{ background: {acc}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    width: 0; height: 0; background: none; border: none;
}}
QAbstractScrollArea::corner {{ background: {p['bg']}; }}

QSplitter::handle {{ background: {p['border']}; }}
QSplitter::handle:hover {{ background: {acc}; }}
QStatusBar {{ background: {p['panel']}; color: {p['muted']}; border-top: 1px solid {p['border']}; }}

QTextEdit, QTextBrowser {{
    background: {p['term_bg']};
    color: {p['term_text']};
    border: 1px solid {p['border']};
    border-radius: 0;
    font-family: {MONO_FONT};
    font-size: 13px;
    selection-background-color: {acc};
    selection-color: {p['accent_ink']};
}}
"""


# ── Qt hooks: square combo pop-ups, solid stray windows, neon pulse ───────

class Polisher(QObject):
    """App-wide event filter. Gives combo boxes a delegate that honours the item styles above and a square
    pop-up without a drop shadow, and gives any extra top-level window a solid grid background (the app
    stylesheet makes plain widgets transparent so the main window's grid shows through)."""

    _WINDOW_TYPES = ("QMainWindow", "QDialog", "QMessageBox", "QInputDialog", "QFileDialog", "QProgressDialog",
                     "QColorDialog", "QMenu", "QComboBoxPrivateContainer", "QToolTip", "QTipLabel")

    def __init__(self, palette: dict, parent=None):
        super().__init__(parent)
        self._p = palette

    def eventFilter(self, obj, ev):  # noqa: N802 (Qt name)
        try:
            if ev.type() == QEvent.Polish:
                if isinstance(obj, QComboBox) and not obj.property("_cyberDone"):
                    obj.setProperty("_cyberDone", True)
                    if type(obj.itemDelegate()).__name__ != "QStyledItemDelegate":
                        obj.setItemDelegate(QStyledItemDelegate(obj))
                    popup = obj.view().window()
                    popup.setWindowFlags(popup.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
                    # the open list: solid panel + accent frame (the app sheet makes plain widgets transparent)
                    p = self._p
                    popup.setObjectName("cyberComboPopup")
                    popup.setAttribute(Qt.WA_StyledBackground, True)
                    popup.setStyleSheet(
                        f"QWidget#cyberComboPopup {{ background-color: {p['panel']}; border: 1px solid {p['accent']}; }}"
                    )
                    view = obj.view()
                    view.setStyleSheet(
                        f"QAbstractItemView {{ background-color: {p['panel']}; color: {p['text']}; border: none; outline: none; }}"
                        f"QAbstractItemView::item {{ min-height: 28px; padding: 2px 10px; color: {p['text']}; }}"
                        f"QAbstractItemView::item:hover {{ background-color: {p['panel3']}; }}"
                        f"QAbstractItemView::item:selected {{ background-color: {p['panel3']}; color: {p['accent']};"
                        f" border-left: 2px solid {p['accent']}; }}"
                    )
                    view.viewport().setAutoFillBackground(False)
            elif ev.type() == QEvent.Show and obj.isWidgetType() and obj.isWindow() and not obj.property("_cyberWin"):
                obj.setProperty("_cyberWin", True)
                if not any(obj.inherits(t) for t in self._WINDOW_TYPES) and not (obj.windowFlags() & Qt.Popup) == Qt.Popup:
                    if not obj.objectName():
                        obj.setObjectName("cyberWindow")
                    name = obj.objectName()
                    obj.setAttribute(Qt.WA_StyledBackground, True)
                    obj.setStyleSheet(
                        (obj.styleSheet() or "")
                        + f"\nQWidget#{name} {{ background-color: {self._p['bg']}; background-image: url({_GRID_PNG}); }}"
                    )
        except Exception:
            pass
        return False


class XmasOverlay(QWidget):
    """Drawn on top of the Start button while the Christmas lights are on: a light streak sweeping across it.
    Clicks go through."""

    SWEEP_S = 2.0  # one streak across the button

    def __init__(self, button: QAbstractButton):
        super().__init__(button)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.t = 0.0
        self.setGeometry(button.rect())
        button.installEventFilter(self)
        self.hide()

    def eventFilter(self, obj, ev):  # noqa: N802 (Qt name)
        if ev.type() == QEvent.Resize:
            self.setGeometry(obj.rect())
        return False

    def _shape(self) -> QPainterPath:
        # same outline as the angled button SVG (200 x 52, cut corner from (200,34) to (186,52))
        w, h = self.width() - 1.0, self.height() - 1.0
        poly = QPolygonF([QPointF(1, 1), QPointF(w, 1), QPointF(w, h * 34 / 52), QPointF(w * 186 / 200, h), QPointF(1, h)])
        path = QPainterPath()
        path.addPolygon(poly)
        path.closeSubpath()
        return path

    def paintEvent(self, _ev):  # noqa: N802 (Qt name)
        shape = self._shape()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # the streak: a slanted white band crossing the button every SWEEP_S seconds
        p.save()
        p.setClipPath(shape)
        w, h = self.width(), self.height()
        band = max(18.0, w * 0.16)
        x = -band * 2 + (w + band * 3) * ((self.t % self.SWEEP_S) / self.SWEEP_S)
        streak = QPolygonF([QPointF(x + h * 0.4, 0), QPointF(x + h * 0.4 + band, 0), QPointF(x + band, h), QPointF(x, h)])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 120))
        p.drawPolygon(streak)
        p.restore()
        p.end()


class NeonPulse(QObject):
    """Slow breathing glow on the buttons it is given (Start / Stop / Pause). One shared 20 fps timer; a
    button that is hidden or disabled gets no glow. Turned off in the theme menu."""

    PERIOD_S = 1.8
    LIGHT_S = 0.9  # Christmas lights: next colour every half pulse

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []  # (button, colour)
        self._lights = {}  # button -> (normal stylesheet, [(stylesheet, colour)], shown index)
        self._overlays = {}  # button -> XmasOverlay (light streak on Start)
        self.xmas = bool(SETTINGS.get("xmas", True))
        self._t = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._tick)
        self.enabled = bool(SETTINGS.get("pulse", True))

    def add(self, button: QAbstractButton, color: str, lights: list | None = None) -> None:
        if button is None:
            return
        if lights:
            self._lights[button] = (button.styleSheet(), lights, -1)
            self._overlays[button] = XmasOverlay(button)
        eff = QGraphicsDropShadowEffect(button)
        eff.setOffset(0, 0)
        eff.setBlurRadius(0)
        eff.setColor(QColor(0, 0, 0, 0))
        button.setGraphicsEffect(eff)
        self._items.append((button, QColor(color)))
        button.destroyed.connect(lambda *_a, b=button: self._forget(b))
        self._apply_state()

    def _forget(self, button) -> None:
        self._items = [(b, c) for b, c in self._items if b is not button]
        self._lights.pop(button, None)
        self._overlays.pop(button, None)

    def set_xmas(self, on: bool) -> None:
        self.xmas = bool(on)
        if not on:
            self._restore_lights()
        self._apply_state()

    def _colour_for(self, button, color: QColor) -> QColor:
        """The glow colour: the current Christmas light while the lights are on (and change the fill with it)."""
        entry = self._lights.get(button)
        if not entry or not self.xmas or not self.enabled:
            return color
        normal, lights, shown = entry
        i = int(self._t / self.LIGHT_S) % len(lights)
        if i != shown:
            button.setStyleSheet(lights[i][0])
            self._lights[button] = (normal, lights, i)
        ov = self._overlays.get(button)
        if ov is not None:
            if button.isEnabled():
                ov.t = self._t
                if not ov.isVisible():
                    ov.setGeometry(button.rect())
                    ov.show()
                    ov.raise_()
                ov.update()
            elif ov.isVisible():
                ov.hide()
        return lights[i][1]

    def set_enabled(self, on: bool) -> None:
        self.enabled = bool(on)
        if not on:  # pulse off: Start goes back to its normal green
            self._restore_lights()
        self._apply_state()

    def _restore_lights(self) -> None:
        for ov in list(self._overlays.values()):
            try:
                ov.hide()
            except RuntimeError:
                continue
        for b, (normal, lights, _i) in list(self._lights.items()):
            try:
                b.setStyleSheet(normal)
            except RuntimeError:
                continue
            self._lights[b] = (normal, lights, -1)

    def _apply_state(self) -> None:
        if self.enabled and self._items:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
            for b, c in self._items:
                self._set(b, c, 0.65 if self.enabled else 0.0)

    @staticmethod
    def _set(button, color: QColor, level: float) -> None:
        try:
            eff = button.graphicsEffect()
        except RuntimeError:
            return
        if not isinstance(eff, QGraphicsDropShadowEffect):
            return
        if not button.isEnabled():
            level = 0.0
        c = QColor(color)
        # a tight, bright halo: a smaller blur keeps the colour dense (a wide blur spreads it too thin to see)
        c.setAlpha(int(70 + 185 * level) if level > 0 else 0)
        eff.setColor(c)
        eff.setBlurRadius(8 + 24 * level if level > 0 else 0)

    def _tick(self) -> None:
        self._t += self._timer.interval() / 1000.0
        level = 0.55 + 0.45 * math.sin(2 * math.pi * self._t / self.PERIOD_S)  # breathes: faint 0.1 -> bright 1.0
        for b, c in list(self._items):
            try:
                if b.isVisible():
                    self._set(b, self._colour_for(b, c), level)
            except RuntimeError:
                self._forget(b)
