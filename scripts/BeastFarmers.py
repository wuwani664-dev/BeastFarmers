# =============================================================================
# ╔══════════════════════════════════════════════════════════════════════════╗
# ║                           🆓 FREE SOFTWARE 🆓                           ║
# ║                                                                          ║
# ║  This program is FREE and open source. You should NOT have paid         ║
# ║  anything for it. If you paid money, you were scammed!                  ║
# ║                                                                          ║
# ║  This software is provided "as is" without warranty of any kind.        ║
# ║  Use at your own risk.                                                   ║
# ║                                                                          ║
# ║  License: MIT License                                                    ║
# ╚══════════════════════════════════════════════════════════════════════════╝
# =============================================================================

# AutoFarmers GUI (PyQt5)
# Dropdown + stacked pages for all farmer scripts, with argument fields, terminal output, and process control.

import ctypes
import ctypes.wintypes
import datetime
import hashlib
import json
import os
import re
import sys
import threading
import time
from dataclasses import dataclass

from PyQt5.QtCore import (
    QEvent,
    QObject,
    QProcess,
    QBuffer,
    QIODevice,
    QProcessEnvironment,
    Qt,
    QTimer,
    QUrl,
    pyqtSignal,
)
from PyQt5.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QIcon,
    QImage,
    QPainter,
    QPainterPath,
    QPixmap,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QTextImageFormat,
)
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QDoubleSpinBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from utilities.app_config import (
    APP_CONFIG_DEFAULTS,
    config,
    get_game_version,
    get_pause_flag_path,
    load_full_config_dict,
    save_config_updates,
    test_ntfy_connection,
)

from gui.bot_update_ui import BotUpdates
from gui.common import _LiveLog, _demon_rewards_text, _discord_log  # noqa: E402 (split out)
from gui import cyber_theme as _cyber  # noqa: E402 (cyberpunk look)
from gui.remote_web import _REMOTE_WEB_PAGE, _RemoteWeb  # noqa: E402 (split out)






# Free software message to display in GUI
FREE_SOFTWARE_MESSAGE = """Beast Farmers

"""

# Line of FREE_SOFTWARE_MESSAGE shown in a big bold font, in the middle of the terminal
FREE_SOFTWARE_BIG_LINE = "Beast Farmers"
FREE_SOFTWARE_BIG_LINE_PX = 72  # Font size of that line, in pixels
FREE_SOFTWARE_IMAGE = "terminal_banner.png"  # Picture shown under that line (in gui_images); skipped if missing
FREE_SOFTWARE_IMAGE_HEIGHT_PX = 220  # Height of that picture, in pixels

# Dark palette (zinc neutrals + violet accent)
C_DARK = {
    "bg": "#0c0c11",
    "panel": "#121219",
    "panel2": "#191922",
    "panel3": "#20202b",
    "border": "#23232e",
    "border2": "#2f2f3d",
    "accent": "#8b5cf6",
    "accent_light": "#b4a0ff",
    "accent_soft": "rgba(139, 92, 246, 0.16)",
    "running": "#10b981",
    "warning": "#f59e0b",
    "error": "#ef4444",
    "blue": "#3b82f6",
    "text": "#ececf1",
    "dim": "#a1a1aa",
    "muted": "#71717a",
    "dark": "#52525b",
    "darker": "#2a2a35",
    "term_bg": "#0e0e14",
    "term_text": "#c9cbe0",
    "tile_bg": "#14141c",
    "tile_hover": "#1a1a24",
    "btn_sec_bg": "#191922",
    "btn_sec_text": "#d4d4d8",
    "surface": "#0c0c11",
}

# Light palette
C_LIGHT = {
    "bg": "#f5f6f8",
    "panel": "#ffffff",
    "panel2": "#f0f1f4",
    "panel3": "#e9ebf0",
    "border": "#e4e6eb",
    "border2": "#d4d7df",
    "accent": "#7c3aed",
    "accent_light": "#6d28d9",
    "accent_soft": "rgba(124, 58, 237, 0.10)",
    "running": "#16a34a",
    "warning": "#d97706",
    "error": "#dc2626",
    "blue": "#2563eb",
    "text": "#18181b",
    "dim": "#52525b",
    "muted": "#71717a",
    "dark": "#a1a1aa",
    "darker": "#e4e4e7",
    "term_bg": "#111118",
    "term_text": "#d4d4e0",
    "tile_bg": "#ffffff",
    "tile_hover": "#faf8ff",
    "btn_sec_bg": "#ffffff",
    "btn_sec_text": "#3f3f46",
    "surface": "#f5f6f8",
}

# Fonts: Segoe UI Variable on Windows 11, Segoe UI on Windows 10; the terminal stays monospace
UI_FONT = '"Segoe UI Variable Text", "Segoe UI", "Inter", sans-serif'
MONO_FONT = '"Cascadia Mono", Consolas, monospace'

# Theme persistence
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_CONFIG_DIR = os.path.join(_BASE_DIR, "config")

os.makedirs(_CONFIG_DIR, exist_ok=True)

_THEME_FILE = os.path.join(_CONFIG_DIR, ".theme2")  # cyber / dark / light (the old ".theme" only had dark/light)
_THEMES = ("cyber", "dark", "light")


def _load_theme() -> str:
    try:
        with open(_THEME_FILE) as _f:
            name = _f.read().strip()
        return name if name in _THEMES else "cyber"
    except Exception:
        return "cyber"


def _save_theme(name: str):
    with open(_THEME_FILE, "w") as _f:
        _f.write(name)


def _restart_application() -> bool:
    if getattr(sys, "frozen", False):
        program = sys.executable
        args = sys.argv[1:]
    else:
        program = sys.executable
        entrypoint = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else os.path.abspath(__file__)
        args = [entrypoint] + sys.argv[1:]

    started = QProcess.startDetached(program, args, _BASE_DIR)
    if isinstance(started, tuple):
        return started[0]
    return bool(started)


# Written before "Update & restart" closes the app; read on the next start to resume the same farmer(s).
_RESUME_FILE = os.path.join(_BASE_DIR, "logs", "restart_resume.json")


def _relaunch_command() -> list:
    """How to start this app again (same as _restart_application)."""
    if getattr(sys, "frozen", False):
        return [sys.executable] + sys.argv[1:]
    entrypoint = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else os.path.abspath(__file__)
    return [sys.executable, entrypoint] + sys.argv[1:]


def _resume_after_restart(window) -> None:
    """After "Update & restart": start the farmer(s) that were running, with the same options, and report back."""
    try:
        with open(_RESUME_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return
    try:
        os.remove(_RESUME_FILE)
    except OSError:
        pass
    if time.time() - float(data.get("ts") or 0) > 20 * 60:
        return  # old leftover: don't start anything by surprise
    controllers = window._controllers
    started = []
    for i, item in enumerate(data.get("farmers") or []):
        name = item.get("name")
        c = controllers.get(name)
        if c is None or c.is_running:
            continue
        values = c.get_arg_values()
        values.update({k: v for k, v in (item.get("values") or {}).items() if k in values})
        QTimer.singleShot(i * 1500, lambda c=c, v=values: c.start(v))
        started.append(name)
    upd = data.get("update") or {}
    head = "✅ AutoFarmers is back up"
    if data.get("sync"):
        head += " after the update" if upd.get("ok") else ", but the update had a problem"
        if upd.get("summary"):
            head += f": {upd['summary']}"
    text = head + ("\n▶️ Resumed " + ", ".join(started) + "." if started else "\nNothing was running, so no farmer was started.")
    _discord_log("restart: " + text.replace("\n", " | "))
    dc = getattr(window, "_discord_control", None)
    if dc is not None and dc._token and dc._channel:
        dc._say(text, channel=str(data.get("reply_to") or "") or None)


_ACTIVE_THEME = _load_theme()
CYBER = _ACTIVE_THEME == "cyber"
C = C_LIGHT if _ACTIVE_THEME == "light" else (_cyber.make_palette() if CYBER else C_DARK)
if CYBER:
    UI_FONT = _cyber.UI_FONT
    MONO_FONT = _cyber.MONO_FONT
HEAD_FONT = _cyber.HEAD_FONT if CYBER else UI_FONT
TERM_FONT_FAMILY = "JetBrains Mono" if CYBER else "Consolas"


_BANNER_PX = 54 if CYBER else FREE_SOFTWARE_BIG_LINE_PX  # Orbitron is much wider than Segoe / Consolas


def _r(px: int) -> int:
    """Corner radius for inline styles: square in the cyber theme, rounded in Dark / Light."""
    return 0 if CYBER else px


# Cyber theme: a multi-pick option (e.g. Demons to Farm) as square chips; ticked = magenta
_CYBER_CHIP_STYLE = (
    (
        "QFrame { background: transparent; border: none; }"
        f"QCheckBox {{ background: transparent; border: 1px solid {C['border2']}; color: {C['muted']};"
        " padding: 6px 10px; font-size: 14px; font-weight: 700; letter-spacing: 1px; spacing: 0; }"
        f"QCheckBox:hover {{ color: {C['text']}; border-color: {C['dim']}; }}"
        f"QCheckBox:checked {{ color: #ff8cc8; border-color: {C['magenta']}; background: rgba(255, 63, 164, 0.12); }}"
        f"QCheckBox:disabled {{ color: {C['dark']}; border-color: {C['border']}; }}"
        "QCheckBox::indicator, QCheckBox::indicator:checked, QCheckBox::indicator:unchecked,"
        " QCheckBox::indicator:hover, QCheckBox::indicator:disabled { width: 0; height: 0; border: none; image: none; }"
    )
    if CYBER
    else ""
)


# Action Button Styles
def _action_btn(base: str, hover: str, pressed: str, color: str = "white") -> str:
    return (
        f"QPushButton {{ background-color: {base}; color: {color};"
        f" font-weight: 600; padding: 9px 6px; border: none; border-radius: 8px; }}"
        f"QPushButton:hover {{ background-color: {hover}; }}"
        f"QPushButton:pressed {{ background-color: {pressed}; }}"
        f"QPushButton:disabled {{ background-color: {C['panel2']}; color: {C['muted']}; }}"
    )


_START_HOVER = "#34d399" if _ACTIVE_THEME == "dark" else "#22c55e"
_START_PRESSED = "#059669" if _ACTIVE_THEME == "dark" else "#15803d"

BTN_START = _action_btn(C["running"], _START_HOVER, _START_PRESSED)
BTN_STOP = _action_btn(C["error"], "#f87171", "#dc2626")
BTN_PAUSE = _action_btn(C["warning"], "#fbbf24", "#d97706")
BTN_RESIZE = _action_btn(C["blue"], "#60a5fa", "#2563eb")
BTN_CLEAR = _action_btn(C["darker"], C["dark"], C["darker"], C["text"])
if CYBER:  # angled neon Start (green) / Stop (red), outlined Pause / Resize / Clear
    _cb = _cyber.button_styles(C)
    BTN_START, BTN_STOP, BTN_PAUSE, BTN_RESIZE, BTN_CLEAR = _cb["start"], _cb["stop"], _cb["pause"], _cb["resize"], _cb["clear"]
    BTN_ACCENT = _cb["accent"]
else:
    BTN_ACCENT = BTN_RESIZE

_NEON = None  # cyber theme: shared pulse for Start / Stop / Pause (made on first use, once Qt is running)


def _neon(button, color: str, lights: list | None = None) -> None:
    """Give a button the breathing neon glow (cyber theme only; can be switched off in the theme menu).
    `lights`: colour styles it cycles through (the Christmas lights on Start)."""
    global _NEON
    if not CYBER or button is None:
        return
    if _NEON is None:
        _NEON = _cyber.NeonPulse(QApplication.instance())
    _NEON.add(button, color, lights)

_GUI_IMAGES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gui_images")


def _make_stylesheet() -> str:
    if CYBER:
        return _cyber.make_stylesheet(C)
    check_icon = os.path.join(_GUI_IMAGES_DIR, "check.svg").replace("\\", "/")
    chevron_icon = os.path.join(_GUI_IMAGES_DIR, "chevron_down.svg").replace("\\", "/")
    return f"""
QWidget {{
    background-color: {C['bg']};
    color: {C['text']};
    font-family: {UI_FONT};
    font-size: 13px;
}}
QScrollArea, QAbstractScrollArea {{
    background-color: {C['bg']};
    border: none;
}}
QScrollArea > QWidget > QWidget {{
    background-color: {C['bg']};
}}
QLineEdit, QSpinBox {{
    background-color: {C['panel2']};
    border: 1px solid {C['border2']};
    border-radius: 8px;
    color: {C['text']};
    padding: 6px 10px;
    font-size: 13px;
    selection-background-color: {C['accent']};
}}
QLineEdit:hover, QSpinBox:hover {{ border-color: {C['dark']}; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}
QLineEdit:focus, QSpinBox:focus {{
    border-color: {C['accent']};
}}
QComboBox {{
    background-color: {C['panel2']};
    border: 1px solid {C['border2']};
    border-radius: 8px;
    color: {C['text']};
    padding: 6px 10px;
    font-size: 13px;
    selection-background-color: {C['accent']};
}}
QComboBox:hover {{ border-color: {C['dark']}; }}
QComboBox:focus, QComboBox:on {{ border-color: {C['accent']}; }}
QComboBox::drop-down {{ border: none; background: transparent; width: 26px; }}
QComboBox::down-arrow {{ image: url({chevron_icon}); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{
    background: {C['panel']};
    border: 1px solid {C['border2']};
    border-radius: 8px;
    color: {C['text']};
    padding: 4px;
    selection-background-color: {C['accent_soft']};
    selection-color: {C['text']};
    outline: none;
}}
QCheckBox {{
    color: {C['dim']};
    font-size: 13px;
    spacing: 8px;
    background: transparent;
}}
QCheckBox:hover {{ color: {C['text']}; }}
QCheckBox::indicator {{
    width: 16px; height: 16px;
    border: 1px solid {C['border2']};
    border-radius: 5px;
    background: {C['panel2']};
}}
QCheckBox::indicator:hover {{ border-color: {C['accent']}; }}
QCheckBox::indicator:checked {{
    background: {C['accent']};
    border-color: {C['accent']};
    image: url({check_icon});
}}
QListWidget {{
    background: {C['panel2']};
    border: 1px solid {C['border2']};
    border-radius: 8px;
    color: {C['dim']};
    font-size: 13px;
    outline: none;
}}
QListWidget::item {{ border-radius: 6px; padding: 3px 6px; }}
QListWidget::item:selected {{
    background: {C['accent_soft']};
    color: {C['text']};
}}
QListWidget::item:hover:!selected {{ background: {C['panel3']}; }}
QGroupBox {{
    background: {C['panel']};
    border: 1px solid {C['border']};
    border-radius: 12px;
    margin-top: 16px;
    font-size: 12px;
    font-weight: 600;
    color: {C['dim']};
    padding: 10px 8px 8px 8px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    top: 0px;
    padding: 0 4px;
    color: {C['dim']};
    background-color: transparent;
}}
QLabel {{ color: {C['text']}; background: transparent; }}
QGroupBox QLabel {{ color: {C['dim']}; font-weight: 400; font-size: 13px; }}
QPushButton {{
    border: 1px solid {C['border2']};
    border-radius: 8px;
    padding: 7px 14px;
    color: {C['btn_sec_text']};
    background: {C['btn_sec_bg']};
    font-size: 13px;
    font-weight: 500;
}}
QPushButton:hover {{ background: {C['panel3']}; border-color: {C['dark']}; color: {C['text']}; }}
QPushButton:pressed {{ background: {C['panel2']}; border-color: {C['accent']}; }}
QPushButton:disabled {{ color: {C['dark']}; border-color: {C['border']}; background: transparent; }}
QMenu {{
    background: {C['panel']};
    border: 1px solid {C['border2']};
    border-radius: 10px;
    padding: 5px;
}}
QMenu::item {{ padding: 7px 18px; border-radius: 6px; color: {C['text']}; background: transparent; }}
QMenu::item:selected {{ background: {C['accent_soft']}; }}
QToolTip {{
    background: {C['panel3']};
    color: {C['text']};
    border: 1px solid {C['border2']};
    border-radius: 6px;
    padding: 5px 8px;
}}
QProgressBar {{
    background: {C['panel3']};
    border: none;
    border-radius: 3px;
    max-height: 6px;
    text-align: center;
}}
QProgressBar::chunk {{ background: {C['accent']}; border-radius: 3px; }}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {C['border2']};
    border-radius: 3px;
    min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{ background: {C['dark']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    height: 0; background: none;
}}
QScrollBar:horizontal {{ height: 0; background: none; }}
QTextEdit {{
    background: {C['term_bg']};
    color: {C['term_text']};
    border: 1px solid {C['border']};
    border-radius: 10px;
    font-family: {MONO_FONT};
    font-size: 13px;
    selection-background-color: {C['accent']};
}}
"""


APP_STYLESHEET = _make_stylesheet()

# Farmer requirements displayed in the GUI.
REQUIREMENTS = {
    "Bird Floor 4": """
<p><strong>Requirements:</strong><br>
• Any team, but best: Thor, G Tyr, Xion, Merlin/Milim Hel</p>
    """,
    "Deer Farmer": """
<p><strong>Requirements:</strong><br>
• Green Jorm, Thor, Red Freyr, Green Tyr/Green Hel<br>
• NO SKULD</p>
    """,
    "Deer Floor 4": """
<p><strong>Requirements:</strong><br>
• Green Jorm, Thor, Red Freyr, Green Tyr/Green Hel<br>
• <strong>IMPORTANT</strong> (whale mode <strong>off</strong>): The bot is built around finishing <strong>Phase 1 in 3</strong> player turns.
Tune your gear so you can guarantee that.<br>
• NO SKULD</p>
    """,
    "Deer Floor 4 Whale": """
<p><strong>Requirements (Whale mode):</strong><br>
• Same team as normal Deer Floor 4 — <em>not</em> the removed floors 1-3 whale comp<br>
• Targets finishing <strong>Phase 1 in 1</strong> player turn<br>
• Tune your gear/CC to support the aggressive opener<br>
• <strong>IMPORTANT</strong>: NO SKULD</p>
    """,
    "Dogs Floor 4": """
<p><strong>Requirements:</strong><br>
• Escalin, Lillia/Cusack/Roxy(recommended), Nasiens, Thonar</p>
    """,
    "Dogs Floor 4 Freyja": """
<p><strong>Requirements (Team: freyja):</strong><br>
• Team, left to right: Green Tyr, Red Freyja, Red Freyr, Gawain<br>
• Links: Tyr > Mael, Freyja > Sabunak, Freyr > Sariel, Gawain > Roxy</p>
    """,
    "Dogs Floor 4 Whale": """
<p><strong>Whale mode</strong> (consider this a "beefy acc/units only"):<br>
• Team: Escalin, DK Meli + Relic, OG B Gowther + Relic, Nasiens<br>
• Links: Escalin > Roxy LR, DK Meli > Sabunak, OG B Gow > R Tarm, Nasi > NOT Esca UR<br>
• Esca/Meli ATK Crit<br>
• NB: Gowther MUST BE ATK DEF with a super set (14.5%+ all around)<br>
• NB2: Nasi MUST BE HP DEF with 15% DEF rolls AND Orb and Belt MUST NOT HAVE A SINGLE HP ROLL. Put UC pieces.
• NB3: Escalin must be on slot 3 or 4.
</p>
    """,
    "Dogs Farmer": """
<p><strong>Requirements:</strong><br>
• Any team works</p>
    """,
    "Surtr Farmer": """
<p><strong>Requirements:</strong><br>
• Team, left to right: Joker, Queen, Violet, The Other Ban<br>
• Links: Joker > Sabunak, Queen > Salos, Violet > Roxy, Ban > Tarmiel<br>
• Clears Hall of Genesis Floors 1-3, then resets, like the other Demonic Beasts<br>
• The party is locked for all 3 floors: set it before starting</p>
    """,
    "Surtr Farmer goddess": """
<p><strong>Requirements (Team: goddess):</strong><br>
• Team: Ellie, new Margaret, Violet, LR Ellatte (any order, cards are found by picture)<br>
• Ellie's talent (Blooming Sanctuary): phase 3 of floors 1-2, and whenever it's ready on floor 3<br>
• Every turn: a cleanse (Healing Mist / Celestial Blessing, alternating), Vorpal Blade, Ellie's hit, a 2nd hit<br>
• Shining Downpour goes first whenever Surtr's stance is up<br>
• Clears Hall of Genesis Floors 1-3, then resets, like the other Demonic Beasts<br>
• The party is locked for all 3 floors: set it before starting</p>
    """,
    "Surtr Farmer escanor": """
<p><strong>Requirements (Team: escanor):</strong><br>
• Team: LR Mael/Escanor, Ellie, new Margaret, LR Ellatte (any order, cards are found by picture)<br>
• <strong>Descent of the Sun</strong> (red talent) turns him into Escanor and removes Surtr's stance: used whenever it's ready<br>
• <strong>Descent of Heavenly Light</strong> (blue talent) turns him into Mael and cleanses: used when cards are disabled<br>
• Clears Hall of Genesis Floors 1-3, then resets, like the other Demonic Beasts<br>
• The party is locked for all 3 floors: set it before starting</p>
    """,
    "Demonic Beast Rotation": """
<p>Farms floors 1-3 of Bird, Deer and Dogs in turn, using each beast's own strategy.<br>
• <strong>Clears per beast</strong>: floor 3 clears before switching to the next beast ('inf' = never switch)<br>
• All selected beasts once = 1 full rotation, and that's what the <strong>Clears</strong> counter counts<br>
• <strong>Rotations</strong>: how many full rotations to do before going back to the tavern ('inf' = forever)<br>
• Save each beast's team in-game first (same teams as Bird / Deer / Dogs Farmer)</p>
    """,
    "Floor 4 Rotation": """
<p>Farms Floor 4 of Bird, Deer and Dogs in turn, using each beast's own Floor 4 strategy.<br>
• <strong>Clears per beast</strong>: Floor 4 clears before switching to the next beast ('inf' = never switch)<br>
• All selected beasts once = 1 full rotation, and that's what the <strong>Clears</strong> counter counts<br>
• <strong>Rotations</strong>: how many full rotations to do before going back to the tavern ('inf' = forever)<br>
• Save each beast's team in-game first (same teams as Bird / Deer / Dogs Floor 4)<br>
• <strong>Dogs team</strong>: auto = detect it · freyja = Tyr / Freyja / Freyr / Gawain · whale = Escalin / Meli3k / Gowther / Nasiens<br>
• Freyja team, left to right: Green Tyr (Mael link), Red Freyja (Sabunak link), Red Freyr (Sariel link), Gawain (Roxy link)</p>
    """,
    "Snake Farmer": """
<p><strong>Requirements:</strong><br>
• Old Mael/Tristan, LR Liz, Freyja with relic, Red Marg</p>
    """,
    "Rat Farmer": """
<p><strong>Requirements:</strong><br>
• Red Jorm, LR Liz, Blue Valenti, King-Diane/EscaMerlin<br>
• If using King-Diane, place them to the very right</p>
    """,
    "Rat Farmer Ellie": """
<p><strong>Requirements (Team: ellie):</strong><br>
• Team, left to right: Ellie, Violet, Mael, Ellatte<br>
• Ellie's talent (Blooming Sanctuary) is pressed whenever it's ready<br>
• <strong>Fight Floor 3</strong>: floors 1-3, then reset (off = reset after floor 2)</p>
""",
    "Snake Whale": """
<p><strong>Requirements:</strong><br>
• 16M+ CC • 6th Constellation (5th ok)<br>
• Atk/Crit gear 14.5%+ (HP/Def for Nasiens)<br>
• Team: Jinwoo, Nasiens, Cha Hae-In, Urek<br>
• Links: Roxy on Jinwoo, UR Escanor on Nasiens, Tarm on Cha, Sab on Urek<br>
• All relics + Cha must have lowest HP</p>
    """,
}

# Farmers whose picture follows the picked team: farmer -> {team: image in gui_images}. Other teams keep FARMER_IMAGES
TEAM_IMAGES = {
    "Surtr Farmer": {"goddess": "surtr_goddess_team.png", "escanor": "surtr_escanor_team.png"},
}

# Maps base farmer names to whale-mode display overrides.
# Farmers whose requirements box follows the picked team: farmer -> {team: requirements key}
TEAM_REQUIREMENTS = {
    "Rat Farmer": {"default": "Rat Farmer", "ellie": "Rat Farmer Ellie"},
    "Surtr Farmer": {"joker": "Surtr Farmer", "goddess": "Surtr Farmer goddess", "escanor": "Surtr Farmer escanor"},
}

WHALE_MODE_CONFIG = {
    "Deer Floor 4": {"requirements_key": "Deer Floor 4 Whale", "image": "deer_floor_4.png"},
    "Dogs Floor 4": {"requirements_key": "Dogs Floor 4 Whale", "image": "dogs_whale.png"},
    "Snake Farmer": {"requirements_key": "Snake Whale", "image": "snake_whale_farmer.png"},
}

FARMER_IMAGES = {
    "Bird Farmer": "bird_farmer.jpg",
    "Bird Floor 4": "bird_floor_4.jpeg",
    "Deer Farmer": "deer_farmer.png",
    "Deer Floor 4": "deer_floor_4.png",
    "Dogs Farmer": "dogs_farmer.jpeg",
    "Dogs Floor 4": "dogs_floor_4.jpeg",
    "Surtr Farmer": "surtr_farmer.png",
    "Demonic Beast Rotation": "db_rotation_farmer.jpg",
    "Floor 4 Rotation": "db_rotation_farmer.jpg",
    "Snake Farmer": "snake_farmer.png",
    "Rat Farmer": "rat_farmer.jpg",
}


# Team lines for the rotation farmers' requirements box. Only the ticked beasts (and the picked team) are shown.
_ROTATION_TEAM_TEXT = {
    "Demonic Beast Rotation": {
        "bird": "• <strong>Bird:</strong> any team",
        "deer": "• <strong>Deer:</strong> Green Jorm, Thor, Red Freyr, Green Tyr/Green Hel · NO SKULD",
        "dogs": "• <strong>Dogs:</strong> any team",
        "surtr": "• <strong>Surtr:</strong> left to right: Joker, Queen, Violet, The Other Ban<br>"
        "&nbsp;&nbsp;Links: Joker > Sabunak, Queen > Salos, Violet > Roxy, Ban > Tarmiel",
    },
    "Floor 4 Rotation": {
        "bird": "• <strong>Bird:</strong> any team, but best: Thor, G Tyr, Xion, Merlin/Milim Hel",
        "deer": "• <strong>Deer:</strong> Green Jorm, Thor, Red Freyr, Green Tyr/Green Hel · NO SKULD<br>"
        "&nbsp;&nbsp;Built around finishing <strong>Phase 1 in 3</strong> player turns: tune your gear for that",
        "deer_whale": "• <strong>Deer (whale mode):</strong> Green Jorm, Thor, Red Freyr, Green Tyr/Green Hel · NO SKULD<br>"
        "&nbsp;&nbsp;Targets finishing <strong>Phase 1 in 1</strong> player turn",
        "dogs_auto": "• <strong>Dogs:</strong> Escalin, Lillia/Cusack/Roxy(recommended), Nasiens, Thonar",
        "dogs_freyja": "• <strong>Dogs (freyja):</strong> left to right: Green Tyr, Red Freyja, Red Freyr, Gawain<br>"
        "&nbsp;&nbsp;Links: Tyr > Mael, Freyja > Sabunak, Freyr > Sariel, Gawain > Roxy",
        "dogs_whale": "• <strong>Dogs (whale):</strong> Escalin, DK Meli + Relic, OG B Gowther + Relic, Nasiens<br>"
        "&nbsp;&nbsp;Links: Escalin > Roxy LR, DK Meli > Sabunak, OG B Gow > R Tarm, Nasi > NOT Esca UR<br>"
        "&nbsp;&nbsp;Gowther ATK DEF super set, Nasi HP DEF (no HP rolls on Orb/Belt), Escalin on slot 3 or 4",
    },
}


def build_rotation_requirements(farmer_name: str, arg_values: dict) -> str | None:
    """Requirements text for a rotation farmer, listing only the teams that the current settings use."""
    team_text = _ROTATION_TEAM_TEXT.get(farmer_name)
    if team_text is None:
        return None

    beasts = [b for b in ("bird", "deer", "dogs", "surtr") if b in (arg_values.get("--beasts-to-farm") or [])]
    floor_text = "Floor 4" if farmer_name == "Floor 4 Rotation" else "floors 1-3"
    lines = []
    for beast in beasts:
        key = beast
        if farmer_name == "Floor 4 Rotation" and beast == "deer" and arg_values.get("--deer-whale"):
            key = "deer_whale"
        elif farmer_name == "Floor 4 Rotation" and beast == "dogs":
            key = f"dogs_{arg_values.get('--dogs-team') or 'auto'}"
        lines.append(team_text.get(key, team_text.get(beast, "")))
    if not lines:
        lines.append("• Tick at least one beast")

    notes = [f"• Save each beast's team in-game before starting"]
    notes.append("• One rotation = every ticked beast once · <strong>Rotations</strong> 'inf' = forever")

    return (
        f"<p><strong>Teams ({floor_text}):</strong><br>" + "<br>".join(lines) + "</p>"
        "<p><strong>Notes:</strong><br>" + "<br>".join(notes) + "</p>"
    )


def get_farmer_display_content(farmer_name: str, whale_enabled: bool = False) -> tuple[str, str]:
    """Return the requirements key and image filename for the current farmer display state."""
    requirements_key = farmer_name
    image_filename = FARMER_IMAGES.get(farmer_name)

    if whale_enabled:
        whale_config = WHALE_MODE_CONFIG.get(farmer_name)
        if whale_config:
            requirements_key = whale_config["requirements_key"]
            image_filename = whale_config["image"]

    return requirements_key, image_filename


def farmer_display_for(farmer_name: str, values: dict) -> tuple[str, str | None]:
    """(requirements HTML, image file) for a farmer and its option values (--names) without any widget.
    Same rules as FarmerTab._refresh_whale_mode, used by the phone app's farmer catalog."""
    rotation_text = build_rotation_requirements(farmer_name, values)
    if rotation_text is not None:
        return rotation_text, FARMER_IMAGES.get(farmer_name)
    if farmer_name == "Demon King Farmer":
        diff = values.get("--dk-diff") or "hard"
        if diff == "chaos":
            key = f"Demon King Farmer chaos {values.get('--dk-team') or 'ellie'}"
        elif diff == "hell":
            key = "Demon King Farmer hell"
        else:
            key = "Demon King Farmer"
        return REQUIREMENTS.get(key, ""), FARMER_IMAGES.get(farmer_name)
    team_keys = TEAM_REQUIREMENTS.get(farmer_name)
    if team_keys is not None:
        team = values.get("--team") or ""
        key = team_keys.get(team, next(iter(team_keys.values())))
        image = (TEAM_IMAGES.get(farmer_name) or {}).get(team) or FARMER_IMAGES.get(farmer_name)
        return REQUIREMENTS.get(key, ""), image
    if farmer_name not in WHALE_MODE_CONFIG:
        return REQUIREMENTS.get(farmer_name, ""), FARMER_IMAGES.get(farmer_name)
    whale = bool(values.get("--whale"))
    key, image = get_farmer_display_content(farmer_name, whale)
    if farmer_name == "Dogs Floor 4" and not whale and values.get("--team") == "freyja":
        key = "Dogs Floor 4 Freyja"
    return REQUIREMENTS.get(key, ""), image


def farmer_display_args(farmer_name: str) -> list[str]:
    """The options that change a farmer's requirements / picture (for sending every variant)."""
    if farmer_name in _ROTATION_TEAM_TEXT:
        return ["--beasts-to-farm", "--deer-whale", "--dogs-team"]
    if farmer_name == "Demon King Farmer":
        return ["--dk-diff", "--dk-team"]
    if farmer_name in TEAM_REQUIREMENTS:
        return ["--team"]
    if farmer_name in WHALE_MODE_CONFIG:
        return ["--whale", "--team"] if farmer_name == "Dogs Floor 4" else ["--whale"]
    return []


# Farmer script definitions (argument structure)
DAILY_PVP_ARG = {
    "name": "--daily-pvp",
    "false_name": "--no-daily-pvp",
    "label": "Daily PVP",
    "type": "checkbox",
    "default": False,
}


FARMERS = [
    {
        "name": "Bird Farmer",
        "script": "BirdFarmer.py",
        "args": [
            {"name": "--clears", "label": "Clears", "type": "text", "default": "inf"},
            {"name": "--do-dailies", "label": "Do Dailies (2am PST)", "type": "checkbox", "default": False},
            DAILY_PVP_ARG,
        ],
    },
    {
        "name": "Bird Floor 4",
        "script": "BirdFloor4Farmer.py",
        "args": [
            {"name": "--clears", "label": "Clears", "type": "text", "default": "inf"},
            {"name": "--extra-clears", "label": "Extra Clears", "type": "text", "default": "0"},
            {"name": "--do-dailies", "label": "Do Dailies (2am PST)", "type": "checkbox", "default": False},
            DAILY_PVP_ARG,
        ],
    },
    {
        "name": "Deer Farmer",
        "script": "DeerFarmer.py",
        "args": [
            {"name": "--clears", "label": "Clears", "type": "text", "default": "inf"},
            {"name": "--do-dailies", "label": "Do Dailies (2am PST)", "type": "checkbox", "default": False},
            DAILY_PVP_ARG,
        ],
    },
    {
        "name": "Deer Floor 4",
        "script": "DeerFloor4Farmer.py",
        "args": [
            {"name": "--clears", "label": "Clears", "type": "text", "default": "inf"},
            {"name": "--extra-clears", "label": "Extra Clears", "type": "text", "default": "0"},
            {"name": "--do-dailies", "label": "Do Dailies (2am PST)", "type": "checkbox", "default": False},
            DAILY_PVP_ARG,
            {"name": "--whale", "label": "Whale mode", "type": "checkbox", "default": False},
        ],
    },
    {
        "name": "Dogs Farmer",
        "script": "DogsFarmer.py",
        "args": [
            {"name": "--clears", "label": "Clears", "type": "text", "default": "inf"},
            {"name": "--do-dailies", "label": "Do Dailies (2am PST)", "type": "checkbox", "default": False},
            DAILY_PVP_ARG,
        ],
    },
    {
        "name": "Dogs Floor 4",
        "script": "DogsFloor4Farmer.py",
        "args": [
            {"name": "--clears", "label": "Clears", "type": "text", "default": "inf"},
            {"name": "--extra-clears", "label": "Extra Clears", "type": "text", "default": "0"},
            {"name": "--do-dailies", "label": "Do Dailies (2am PST)", "type": "checkbox", "default": False},
            DAILY_PVP_ARG,
            {"name": "--whale", "label": "Whale mode", "type": "checkbox", "default": False},
            {
                "name": "--team",
                "label": "Team (ignored in whale mode)",
                "type": "dropdown",
                "choices": ["auto", "freyja"],
                "default": "auto",
            },
        ],
    },
    {
        "name": "Demonic Beast Rotation",
        "script": "DemonicBeastRotationFarmer.py",
        "clear_marker": "[ROTATION]",
        "args": [
            {
                "name": "--beasts-to-farm",
                "label": "Beasts (in order)",
                "type": "multiselect",
                "choices": ["bird", "deer", "dogs", "surtr"],
                "labels": ["Bird", "Deer", "Dogs", "Surtr"],
                "default": ["bird", "deer", "dogs"],
            },
            {"name": "--clears-per-beast", "label": "Clears per beast", "type": "text", "default": "1"},
            {"name": "--rotations", "label": "Rotations", "type": "text", "default": "inf"},
            {"name": "--do-dailies", "label": "Do Dailies (2am PST)", "type": "checkbox", "default": False},
            DAILY_PVP_ARG,
        ],
    },
    {
        "name": "Floor 4 Rotation",
        "script": "Floor4RotationFarmer.py",
        "clear_marker": "[ROTATION]",
        "args": [
            {
                "name": "--beasts-to-farm",
                "label": "Beasts (in order)",
                "type": "multiselect",
                "choices": ["bird", "deer", "dogs"],
                "labels": ["Bird", "Deer", "Dogs"],
                "default": ["bird", "deer", "dogs"],
            },
            {"name": "--clears-per-beast", "label": "Clears per beast", "type": "text", "default": "1"},
            {"name": "--rotations", "label": "Rotations", "type": "text", "default": "inf"},
            {"name": "--extra-clears", "label": "Extra Clears (per beast)", "type": "text", "default": "0"},
            {"name": "--deer-whale", "label": "Deer whale mode", "type": "checkbox", "default": False},
            {
                "name": "--dogs-team",
                "label": "Dogs team",
                "type": "dropdown",
                "choices": ["auto", "freyja", "whale"],
                "default": "auto",
            },
            {"name": "--do-dailies", "label": "Do Dailies (2am PST)", "type": "checkbox", "default": False},
            DAILY_PVP_ARG,
        ],
    },
    {
        "name": "Surtr Farmer",
        "script": "SurtrFarmer.py",
        "args": [
            {"name": "--clears", "label": "Clears (Floor 3)", "type": "text", "default": "inf"},
            {
                "name": "--team",
                "label": "Team",
                "type": "dropdown",
                "choices": ["joker", "goddess", "escanor"],
                "default": "joker",
            },
            {"name": "--do-dailies", "label": "Do Dailies (2am PST)", "type": "checkbox", "default": False},
            DAILY_PVP_ARG,
        ],
    },
    {
        "name": "Snake Farmer",
        "script": "SnakeFarmer.py",
        "args": [
            {"name": "--clears", "label": "Clears", "type": "text", "default": "inf"},
            {"name": "--do-dailies", "label": "Do Dailies (2am PST)", "type": "checkbox", "default": False},
            DAILY_PVP_ARG,
            {"name": "--whale", "label": "Whale mode", "type": "checkbox", "default": False},
        ],
    },
    {
        "name": "Rat Farmer",
        "script": "RatFarmer.py",
        "args": [
            {"name": "--clears", "label": "Clears", "type": "text", "default": "inf"},
            {"name": "--do-dailies", "label": "Do Dailies (2am PST)", "type": "checkbox", "default": False},
            DAILY_PVP_ARG,
            {
                "name": "--team",
                "label": "Team",
                "type": "dropdown",
                "choices": ["default", "ellie"],
                "default": "default",
            },
            {"name": "--floor-3", "label": "Fight Floor 3 (ellie team)", "type": "checkbox", "default": False},
        ],
    },
]

_UPTIME_CYCLE_SECS = 12 * 3600  # Session uptime bar resets every 12 hours


@dataclass(frozen=True)
class FarmerStatusSnapshot:
    display_name: str
    is_running: bool
    is_paused: bool
    process_id: int
    session_clears: int
    session_pots: int
    session_losses: int
    session_max_clears: int | None
    session_start_time: float | None
    last_clear_time: datetime.datetime | None
    session_wins: int = 0  # Won fights; differs from session_clears only for rotation farmers


class FarmerController(QObject):
    last_started: str | None = None  # name of the farmer started most recently (for !restartfarmer)
    running_changed = pyqtSignal(bool, int)
    paused_changed = pyqtSignal(bool)
    output_appended = pyqtSignal(str)
    output_reset = pyqtSignal()
    session_progress_changed = pyqtSignal()
    status_snapshot_changed = pyqtSignal(object)
    arg_values_changed = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(self, farmer_def: dict, password_supplier=None, parent=None):
        super().__init__(parent)
        self.farmer = farmer_def
        self._password_supplier = password_supplier
        self.process = None
        self.output_lines: list[str] = []
        # Every line of the run (the console only keeps the last 1000): what "Copy log" copies
        self.full_log: list[str] = []
        self.paused = False
        self._session_clears = 0
        self._session_wins = 0
        self._session_pots = 0
        self._session_losses = 0
        self._session_max_clears = None
        self._session_start_time = None
        self._pause_start_time = None
        self._last_clear_time = None
        self._runs: list[dict] = []  # per fight: won/lost + duration (phone app's Activity log)
        self._run_mark = None  # when the current run started (monotonic, moved forward by paused time)
        self._process_exit_expected = False
        self._uptime_timer = QTimer(self)
        self._uptime_timer.timeout.connect(self._update_session_progress)
        self._output_timer = QTimer(self)
        self._output_timer.timeout.connect(self.check_output)
        self._arg_values = self._build_default_arg_values()

    @property
    def is_running(self) -> bool:
        return self.process is not None and self.process.state() == QProcess.Running

    @property
    def is_paused(self) -> bool:
        return self.paused

    @property
    def session_clears(self) -> int:
        return self._session_clears

    @property
    def session_max_clears(self) -> int | None:
        return self._session_max_clears

    @property
    def session_start_time(self) -> float | None:
        return self._session_start_time

    @property
    def last_clear_time(self) -> datetime.datetime | None:
        return self._last_clear_time

    @property
    def process_id(self) -> int:
        if self.process is None:
            return 0
        return int(self.process.processId())

    def get_status_snapshot(self) -> FarmerStatusSnapshot:
        return FarmerStatusSnapshot(
            display_name=self.farmer["name"],
            is_running=self.is_running,
            is_paused=self.is_paused,
            process_id=self.process_id,
            session_clears=self._session_clears,
            session_pots=self._session_pots,
            session_losses=self._session_losses,
            session_max_clears=self._session_max_clears,
            session_start_time=self._session_start_time,
            last_clear_time=self._last_clear_time,
            session_wins=self._session_wins,
        )

    def get_arg_values(self) -> dict[str, object]:
        values = {}
        for arg in self.farmer["args"]:
            value = self._arg_values.get(arg["name"])
            if isinstance(value, list):
                values[arg["name"]] = list(value)
            else:
                values[arg["name"]] = value
        return values

    def set_arg_value(self, arg_name: str, value):
        if isinstance(value, list):
            normalized = list(value)
        else:
            normalized = value
        current = self._arg_values.get(arg_name)
        if current == normalized:
            return
        self._arg_values[arg_name] = normalized
        self.arg_values_changed.emit(self.get_arg_values())

    def start(self, arg_values: dict[str, object]):
        if self.process is not None:
            return

        self._kill_home_process()
        for name, value in arg_values.items():
            self.set_arg_value(name, value)
        FarmerController.last_started = self.farmer["name"]

        self.resize_window()

        script_path = os.path.join(os.path.dirname(__file__), self.farmer["script"])
        args = self._build_cli_args()
        display_args = self._build_display_args(args)

        self.process = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        env.insert("PYTHONIOENCODING", "utf-8")
        self.process.setProcessEnvironment(env)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.handle_stdout)
        self.process.finished.connect(self.process_finished)

        self.output_lines = []
        self.full_log = []
        self.output_reset.emit()

        self._session_clears = 0
        self._session_wins = 0
        self._session_pots = 0
        self._session_losses = 0
        self._session_start_time = time.monotonic()
        self._last_clear_time = None
        self._runs = []
        self._run_mark = self._session_start_time
        self._pause_start_time = None
        self.paused = False
        self._session_max_clears = self._read_target_clears()
        self._process_exit_expected = False
        self._uptime_timer.start(1000)
        self.session_progress_changed.emit()

        self.process.start(sys.executable, ["-u", script_path] + args)
        self._cleanup_pause_flag()
        self._append_output(
            f"<color=#10b981>Started {self.farmer['name']} with:\n"
            f"{' '.join([sys.executable, '-u', script_path] + display_args)}\n</color>"
        )
        self._output_timer.start(100)
        self.running_changed.emit(True, self.process.processId())
        self.paused_changed.emit(False)
        self._emit_status_snapshot()

    def _kill_home_process(self):
        home = getattr(self, "_home_proc", None)
        if home is not None:
            try:
                home.kill()
            except Exception:
                pass
            self._home_proc = None

    def _go_home(self):
        """Run GoHome.py (Back / OK / Tavern presses until the main screen) after a manual stop."""
        try:
            if not config.get("go_home_on_stop", True):
                return
            import subprocess

            script = os.path.join(os.path.dirname(__file__), "GoHome.py")
            if not os.path.isfile(script):
                return
            self._kill_home_process()
            self._home_proc = subprocess.Popen(
                [sys.executable, "-u", script],
                cwd=os.path.dirname(__file__),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception as exc:
            self._append_output(f"[HOME] could not start GoHome.py: {exc!r}\n")

    def stop(self, go_home: bool = False):
        if self.process is not None:
            self._process_exit_expected = True
            self._cleanup_pause_flag()
            proc = self.process
            self.process = None
            try:
                self._output_timer.stop()
                proc.kill()
            except Exception:
                pass
            proc.deleteLater()
        self._after_stop()
        self._append_output("\nProcess stopped.\n")
        self.running_changed.emit(False, 0)
        self._emit_status_snapshot()
        if go_home:
            QTimer.singleShot(1500, self._go_home)

    def toggle_pause(self):
        if self.process is None or self.process.state() != QProcess.Running:
            return

        pid = self.process.processId()
        flag_path = get_pause_flag_path(pid)

        if not self.paused:
            try:
                with open(flag_path, "w") as f:
                    f.write("")
                self.paused = True
                self._pause_start_time = time.monotonic()
                self._uptime_timer.stop()
                self._append_output(f"<color=#f59e0b>[PAUSED] Created pause flag at {flag_path}\n</color>")
                self.paused_changed.emit(True)
                self._emit_status_snapshot()
            except Exception as e:
                self._append_output(f"[ERROR] Failed to create pause flag: {e}\n")
                self.error_occurred.emit(str(e))
        else:
            try:
                self.resize_window()
                if os.path.exists(flag_path):
                    os.remove(flag_path)
                self.paused = False
                if self._pause_start_time is not None and self._session_start_time is not None:
                    paused_for = time.monotonic() - self._pause_start_time
                    self._session_start_time += paused_for
                    if self._run_mark is not None:
                        self._run_mark += paused_for
                    self._pause_start_time = None
                self._uptime_timer.start(1000)
                self._append_output("<color=#10b981>[RESUMED] Removed pause flag\n</color>")
                self.paused_changed.emit(False)
                self.session_progress_changed.emit()
                self._emit_status_snapshot()
            except Exception as e:
                self._append_output(f"[ERROR] Failed to remove pause flag: {e}\n")
                self.error_occurred.emit(str(e))

    def clear_output(self):
        self.output_lines = []
        self.full_log = []
        self.output_reset.emit()
        if self._session_start_time is not None:
            self._session_start_time = time.monotonic()
            self.session_progress_changed.emit()
        self._append_output("\nOutput cleared.\n")

    def resize_window(self):
        from utilities.capture_window import capture_window, resize_7ds_window

        if resize_7ds_window(width=538, height=921):
            try:
                screenshot, _ = capture_window()
                screenshot_shape = screenshot.shape[:2]
                self._append_output(
                    f"[SUCCESS] 7DS window resized successfully! Screenshot shape: {screenshot_shape}\n"
                )
            except Exception as e:
                self._append_output(f"[SUCCESS] 7DS window resized successfully! (could not read shape: {e})\n")
        else:
            self._append_output("[WARNING] Failed to resize 7DS window. Continuing with current window size...\n")
        time.sleep(0.5)

    def handle_stdout(self):
        if self.process is None:
            return
        lines = []
        while self.process.canReadLine():
            lines.append(bytes(self.process.readLine()).decode("utf-8", errors="replace"))
        if lines:
            self._append_output("".join(lines))

    def process_finished(self):
        proc = self.sender()
        if proc is not None:
            proc.deleteLater()
        expected_stop = self._process_exit_expected
        self._process_exit_expected = False
        self._cleanup_pause_flag()
        self._output_timer.stop()
        self.process = None
        self._after_stop()
        if not expected_stop:
            self._append_output("\nProcess finished.\n")
            self.running_changed.emit(False, 0)
        self._emit_status_snapshot()

    def check_output(self):
        if self.process is None:
            return
        if self.process.bytesAvailable() > 0:
            self.handle_stdout()

    def _build_default_arg_values(self) -> dict[str, object]:
        values = {}
        for arg in self.farmer["args"]:
            default = arg.get("default")
            if arg["type"] == "multiselect":
                values[arg["name"]] = list(default or [])
            elif arg["type"] == "checkbox":
                values[arg["name"]] = bool(default)
            elif default is None:
                values[arg["name"]] = ""
            else:
                values[arg["name"]] = default
        return values

    def _read_target_clears(self) -> int | None:
        for arg in self.farmer["args"]:
            if arg["name"] in ("--clears", "--num-clears", "--rotations") and arg["type"] == "text":
                val = str(self._arg_values.get(arg["name"], "")).strip()
                if val and val.lower() != "inf":
                    try:
                        return int(val)
                    except ValueError:
                        return None
                return None
        return None

    def _build_cli_args(self) -> list[str]:
        args = []
        for arg in self.farmer["args"]:
            value = self._arg_values.get(arg["name"])
            if arg["type"] == "dropdown":
                if value:
                    args.extend([arg["name"], str(value)])
            elif arg["type"] == "checkbox":
                if value:
                    args.append(arg["name"])
                elif arg.get("false_name"):
                    args.append(arg["false_name"])
            elif arg["type"] == "multiselect":
                selected = [str(item) for item in (value or []) if str(item)]
                if selected:
                    args.extend([arg["name"]] + selected)
            elif value:
                args.extend([arg["name"], str(value)])
        if self.farmer["script"] in PASSWORD_CLI_SCRIPTS:
            pw = ""
            if self._password_supplier:
                try:
                    pw = self._password_supplier() or ""
                except Exception:
                    pw = ""
            pw = (pw or "").strip()
            if not pw:
                data = load_full_config_dict()
                raw = data.get("game_password", APP_CONFIG_DEFAULTS["game_password"])
                if raw is None or str(raw).strip() == "":
                    raw = data.get("default_game_password")
                pw = ("" if raw is None else str(raw)).strip()
            if pw:
                args.extend(["--password", pw])
        return args

    def _build_display_args(self, args: list[str]) -> list[str]:
        display_args = []
        skip_next = False
        for i, arg in enumerate(args):
            if skip_next:
                skip_next = False
                continue
            if arg.lower() in ("--password", "-p") and i + 1 < len(args):
                display_args.extend((arg, "*" * len(args[i + 1])))
                skip_next = True
            else:
                display_args.append(arg)
        return display_args

    def _append_output(self, text: str):
        if self._session_start_time is not None:
            # Rotation farmers count one clear per full rotation ("[ROTATION]"), the rest one per won fight
            clear_marker = self.farmer.get("clear_marker", "[CLEAR]")
            if "[CLEAR]" in text:
                self._session_wins += text.count("[CLEAR]")
                if clear_marker != "[CLEAR]":
                    self.session_progress_changed.emit()
            if clear_marker in text:
                self._on_clear_detected()
            if "[POT]" in text:
                self._session_pots += 1
                self.session_progress_changed.emit()
            if "[LOSS]" in text:
                self._session_losses += 1
                self.session_progress_changed.emit()
            # Per-run results in the order they were printed ([ROTATION] is a full rotation, not a fight)
            for line in text.splitlines():
                mark = line.strip()
                if mark in ("[CLEAR]", "[LOSS]"):
                    self._record_run(mark == "[CLEAR]")

        _HIDDEN_MARKERS = {"[CLEAR]", "[POT]", "[LOSS]", "[ROTATION]"}
        new_lines = [line for line in text.splitlines(True) if line.strip() not in _HIDDEN_MARKERS]
        # Phone logs first: the trim below returns early, and once the console held 1000 lines every new line went
        # that way, so the phone's Logs stopped after ~1000 lines (21-12-2026)
        if new_lines:
            try:
                _LiveLog.add(self.farmer.get("name", "bot"), "".join(new_lines))
            except Exception:
                pass
        self.output_lines.extend(new_lines)
        self.full_log.extend(new_lines)
        if len(self.full_log) > 50000:
            self.full_log = self.full_log[-50000:]
        if len(self.output_lines) > 1000:
            self.output_lines = self.output_lines[-1000:]
            self.output_reset.emit()
            return
        if new_lines:
            self.output_appended.emit("".join(new_lines))

    def _record_run(self, won: bool):
        now = time.monotonic()
        start = self._run_mark if self._run_mark is not None else self._session_start_time or now
        self._runs.append({
            "n": len(self._runs) + 1,
            "won": won,
            "seconds": max(0, int(now - start)),
            "at": datetime.datetime.now().strftime("%H:%M:%S"),
        })
        if len(self._runs) > 500:
            self._runs = self._runs[-500:]
        self._run_mark = now

    def get_runs(self) -> list[dict]:
        """Per-run results of this session (oldest first). Time = since the previous result or the start, without
        paused time (for demons it includes waiting for invites)."""
        return [dict(r) for r in self._runs]

    def _on_clear_detected(self):
        self._session_clears += 1
        self._last_clear_time = datetime.datetime.now()
        self.session_progress_changed.emit()
        self._emit_status_snapshot()

    def _update_session_progress(self):
        if self._session_start_time is None:
            return
        self.session_progress_changed.emit()
        self._emit_status_snapshot()

    def _cleanup_pause_flag(self):
        if self.process is None:
            return
        pid = self.process.processId()
        if pid <= 0:
            return
        flag_path = get_pause_flag_path(pid)
        if os.path.exists(flag_path):
            try:
                os.remove(flag_path)
            except OSError:
                pass

    def _after_stop(self):
        self._output_timer.stop()
        self._uptime_timer.stop()
        self.paused = False
        self._pause_start_time = None
        self.paused_changed.emit(False)
        self.session_progress_changed.emit()

    def _emit_status_snapshot(self):
        self.status_snapshot_changed.emit(self.get_status_snapshot())


# Farmer scripts that accept --password / -p (must match argparse in each script).
PASSWORD_CLI_SCRIPTS = frozenset(
    {
        "BirdFarmer.py",
        "BirdFloor4Farmer.py",
        "DeerFarmer.py",
        "DeerFloor4Farmer.py",
        "DogsFarmer.py",
        "DogsFloor4Farmer.py",
        "SurtrFarmer.py",
        "DemonicBeastRotationFarmer.py",
        "Floor4RotationFarmer.py",
        "RatFarmer.py",
        "SnakeFarmer.py",
    }
)


class AboutTab(QWidget):
    update_started = pyqtSignal()
    update_finished = pyqtSignal()
    _MAX_UPDATE_MESSAGE_CHARS = 1000
    _MAX_CHANGED_AREAS_SHOWN = 6
    _UPDATE_AREA_PATTERNS = (
        ("Floor 4 Rotation", ("floor4rotationfarmer.py", "floor_4_rotation")),
        ("Surtr Farmer", ("surtrfarmer.py", "surtr_", "/surtr/")),
        ("Kimara (Event Boss)", ("kimarafarmer.py", "kimara_", "/kimara/")),
        ("Demons Join", ("demonsjoinfarmer.py", "demons_join", "/demons/join/")),
        ("Demonic Beast Rotation", ("demonicbeastrotationfarmer.py", "demonic_beast_rotation")),
        ("Dogs Floor 4", ("dogsfloor4farmer.py", "dogs_floor4", "dogs_floor_4")),
        ("Bird Floor 4", ("birdfloor4farmer.py", "bird_floor4", "bird_floor_4")),
        ("Deer Floor 4", ("deerfloor4farmer.py", "deer_floor4", "deer_floor_4")),
        ("Demon King Farmer", ("demonkingfarmer.py", "demon_king", "dk_")),
        ("Guild Boss Farmer", ("guildbossfarmer.py", "guild_boss")),
        ("Final Boss Farmer", ("finalbossfarmer.py", "final_boss")),
        ("Legendary Boss Farmer", ("legendarybossfarmer.py", "legendary_boss")),
        ("Boss Battle Farmer", ("bossbattlefarmer.py", "boss_battle")),
        ("SA Coin Dungeon Farmer", ("sadungeonfarmer.py", "sa_dungeon", "sa_coin")),
        ("Tower Trials", ("towertrialsfarmer.py", "tower_trials")),
        ("Reroll Constellation", ("rerollconstellation.py", "reroll_constellation")),
        ("Accounts Farmer", ("accountsfarmer.py", "accounts_farming", "accounts.yaml")),
        ("Daily Quests Farmer", ("dailyquestsfarmer.py", "daily_farming", "/dailies/")),
        ("Equipment Farmer", ("equipmentfarmer.py", "equipment")),
        ("Demon Farmer", ("demonfarmer.py", "demon_farming", "demons/", "indura_")),
        ("Dogs Farmer", ("dogsfarmer.py", "dogs_farming", "dogs_fighter", "dogs_fighting", "/dogs/")),
        ("Deer Farmer", ("deerfarmer.py", "deer_farming", "deer_fighter", "deer_fighting", "/deer/")),
        ("Bird Farmer", ("birdfarmer.py", "bird_farming", "bird_fighter", "/bird")),
        (
            "Snake Farmer",
            ("snakefarmer.py", "snake_farming", "snake_fighter", "snake_fighting", "snake_whale", "/snake/"),
        ),
        ("Rat Farmer", ("ratfarmer.py", "rat_farming", "rat_fighter", "rat_fighting", "rat_utilities", "/rat/")),
        ("Gold Farmer", ("goldfarmer.py", "gold_farming", "gold_dungeon", "gold_card")),
        ("Vision Images", ("vision_images.py",)),
        ("Vision", ("vision.py", "pattern_match_strategies.py", "feature_extractors.py")),
        ("GUI", ("autofarmers.py", "gui_images/")),
        ("Configuration", ("scripts/config/", ".yaml")),
        ("Dependencies", ("requirements.txt",)),
        ("Utilities", ("scripts/utilities/",)),
        ("Images", ("scripts/images/",)),
        ("Documentation", ("readme", ".md")),
    )

    def __init__(self, restart_safe_supplier=None, parent=None):
        super().__init__(parent)
        self.update_process = None
        self.bot_updates = None  # set by the window
        self.updating = False
        self.repo_root = os.path.dirname(os.path.dirname(__file__))
        self.gui_file_path = os.path.abspath(__file__)
        self.requirements_file_path = os.path.join(self.repo_root, "requirements.txt")
        self._restart_safe_supplier = restart_safe_supplier or (lambda: True)
        self._pre_update_gui_hash = None
        self._pre_update_requirements_hash = None
        self._pending_gui_changed = False
        self._capture_process_output = False
        self._process_output = bytearray()
        self._last_process_output = ""
        self._pre_update_head = None
        self._post_update_head = None
        self._latest_update_message = ""
        self._update_count = 0
        self._changed_update_areas = []
        self.init_ui()

    def init_ui(self):
        if CYBER:
            self._init_ui_cyber()
            return
        self.setStyleSheet(f"background: {C['surface']};")
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(30, 20, 30, 20)

        # Title section
        title_layout = QVBoxLayout()
        title_layout.setSpacing(5)

        # Main title
        title = QLabel("🚀 BeastFarmers — 7DS Grand Cross")
        title.setFont(QFont("Orbitron", 16, QFont.Bold) if CYBER else QFont("Segoe UI", 18, QFont.DemiBold))
        if CYBER:
            title.setStyleSheet(f"font-family: {HEAD_FONT}; font-size: 20px; font-weight: 700; letter-spacing: 2px; color: {C['accent']};")
        title.setAlignment(Qt.AlignCenter)
        title_layout.addWidget(title)

        # Tagline
        tagline = QLabel("Automate the grind. Save your time.")
        tagline.setFont(QFont("Rajdhani", 13) if CYBER else QFont("Segoe UI", 12))
        tagline.setAlignment(Qt.AlignCenter)
        tagline.setStyleSheet(f"color: {C['muted']}; font-style: italic;")
        title_layout.addWidget(tagline)

        layout.addLayout(title_layout)

        # Hero image
        self.load_hero_image(layout)

        # Action buttons
        self.create_action_buttons(layout)

        # Description section
        self.create_description_section(layout)

        # Status line
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet(f"color: {C['muted']}; font-size: 15px;")
        layout.addWidget(self.status_label)

        layout.addStretch(1)

    def _init_ui_cyber(self):
        """Cyber theme About page: header, framed hero image, UPDATE / GITHUB / DISCORD, two info cards.
        Same widgets and handlers as the Dark / Light page (update_btn, status_label)."""
        self.setStyleSheet(f"background: {C['surface']};")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(30, 22, 30, 22)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        col = QWidget()
        col.setMaximumWidth(920)
        row.addStretch(1)
        row.addWidget(col, 100)
        row.addStretch(1)
        outer.addLayout(row)
        outer.addStretch(1)
        layout = QVBoxLayout(col)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        layout.addWidget(_cyber_page_head("// 7DS GRAND CROSS", "BEAST FARMERS", "Demonic beasts only. Save your time."))

        # hero image in a neon frame with a caption bar
        hero = QFrame()
        hero.setObjectName("aboutHero")
        hero.setStyleSheet(
            f"QFrame#aboutHero {{ background: {C['panel']}; border: 1px solid {C['accent']}; border-radius: 0; }}"
            f"QFrame#aboutHero QLabel {{ background: transparent; border: none; }}"
        )
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(1, 1, 1, 1)
        hl.setSpacing(0)
        img = QLabel()
        img.setAlignment(Qt.AlignCenter)
        path = os.path.join(_GUI_IMAGES_DIR, "main_gui.jpg")
        pix = QPixmap(path) if os.path.exists(path) else QPixmap()
        if not pix.isNull():
            img.setPixmap(pix.scaled(640, 360, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            img.setText("// NO SIGNAL")
            img.setFixedHeight(200)
            img.setStyleSheet(f"color: {C['dark']}; font-family: {MONO_FONT}; letter-spacing: 2px;")
        hl.addWidget(img)
        cap = QLabel("BEASTFARMERS // ONLINE")
        cap.setStyleSheet(
            f"color: {C['accent']}; font-family: {HEAD_FONT}; font-size: 11px; font-weight: 700; letter-spacing: 3px;"
            f" padding: 7px 12px; border-top: 1px solid {C['border2']};"
        )
        hl.addWidget(cap)
        hero_row = QHBoxLayout()
        hero_row.addStretch(1)
        hero_row.addWidget(hero)
        hero_row.addStretch(1)
        layout.addLayout(hero_row)

        # buttons: UPDATE (angled accent), GITHUB / DISCORD (outlined)
        btns = QHBoxLayout()
        btns.setSpacing(12)
        btns.addStretch(1)
        self.update_btn = QPushButton("UPDATE")
        self.update_btn.setStyleSheet(BTN_ACCENT)
        self.update_btn.setMinimumWidth(170)
        self.update_btn.clicked.connect(self.on_update_clicked)
        github_btn = QPushButton("GITHUB")
        github_btn.setStyleSheet(BTN_CLEAR)
        github_btn.clicked.connect(lambda: self.open_url("https://github.com/PhantomPilots/AutoFarming"))
        discord_btn = QPushButton("DISCORD")
        discord_btn.setStyleSheet(BTN_RESIZE)
        discord_btn.clicked.connect(lambda: self.open_url("https://discord.gg/En2Wm6a5RV"))
        for b in (self.update_btn, github_btn, discord_btn):
            b.setCursor(Qt.PointingHandCursor)
            btns.addWidget(b)
        btns.addStretch(1)
        layout.addLayout(btns)
        _neon(self.update_btn, C["accent"])

        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet(f"color: {C['muted']}; font-size: 15px;")
        layout.addWidget(self.status_label)

        # two info cards
        cards = QHBoxLayout()
        cards.setSpacing(12)
        for i, (title, lines) in enumerate(
            (
                (
                    "FARMERS",
                    (
                        "Bird, Deer, Dogs, Snake, Ratatoskr, Surtr",
                        "Floor 4: Bird, Deer, Dogs",
                        "Rotations: floors 1-3 and Floor 4",
                        "Optional dailies and daily PVP",
                    ),
                ),
                (
                    "REQUIREMENTS",
                    (
                        "Official 7DS PC Beta Client",
                        "Portrait mode (disable landscape)",
                        "Game set to English",
                        "Disable all game notifications",
                    ),
                ),
            )
        ):
            card = QFrame()
            card.setObjectName(f"aboutCard{i}")
            card.setStyleSheet(_card_style(f"aboutCard{i}"))
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 12, 16, 14)
            cl.setSpacing(6)
            cl.addWidget(_section_title(title))
            for line in lines:
                lbl = QLabel(f"<span style='color:{C['accent']}'>›</span>&nbsp; {line}")
                lbl.setStyleSheet(f"color: {C['dim']}; font-size: 15px;")
                cl.addWidget(lbl)
            cl.addStretch(1)
            cards.addWidget(card, 1)
        layout.addLayout(cards)

        cta = QLabel("Open a farmer to set it up and run it. Questions? The Discord community can help.")
        cta.setAlignment(Qt.AlignCenter)
        cta.setWordWrap(True)
        cta.setStyleSheet(f"color: {C['muted']}; font-family: {MONO_FONT}; font-size: 12px;")
        layout.addWidget(cta)

    def load_hero_image(self, layout):
        """Load and display the hero image"""
        img_label = QLabel()
        img_label.setAlignment(Qt.AlignCenter)
        img_label.setStyleSheet(f"border: 1px solid {C['border']}; background: {C['panel2']}; border-radius: {_r(8)}px;")

        # Try to load the GUI image from readme_images
        image_paths = [
            os.path.join(_GUI_IMAGES_DIR, "main_gui.jpg"),
        ]

        image_loaded = False
        for image_path in image_paths:
            if os.path.exists(image_path):
                pixmap = QPixmap(image_path)
                if not pixmap.isNull():
                    # Scale to match the widescreen aspect ratio of main_gui.jpg (16:9)
                    scaled_pixmap = pixmap.scaled(640, 360, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    img_label.setPixmap(scaled_pixmap)
                    img_label.setFixedSize(scaled_pixmap.size())
                    image_loaded = True
                    break

        if not image_loaded:
            img_label.setText("🖼️ AutoFarmers GUI\n(Image not found)")
            img_label.setFixedSize(640, 360)
            img_label.setStyleSheet(
                f"border: 1px solid {C['border']}; background: {C['panel2']}; color: {C['dark']}; border-radius: {_r(8)}px; font-size: 14px;"
            )

        # Center the image
        img_layout = QHBoxLayout()
        img_layout.addStretch(1)
        img_layout.addWidget(img_label)
        img_layout.addStretch(1)
        layout.addLayout(img_layout)

    def create_action_buttons(self, layout):
        """Create the action buttons row"""
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(15)

        # Center the buttons
        btn_layout.addStretch(1)

        # Update button (primary)
        self.update_btn = QPushButton("🔄 UPDATE")
        self.update_btn.setStyleSheet(
            f"background-color: {C['accent']}; color: white; font-weight: bold; padding: 8px 16px;"
        )
        self.update_btn.clicked.connect(self.on_update_clicked)
        btn_layout.addWidget(self.update_btn)

        # GitHub button
        github_btn = QPushButton("🐙 GitHub")
        github_btn.setStyleSheet(f"background-color: {C['dark']}; color: white; font-weight: bold; padding: 8px 16px;")
        github_btn.clicked.connect(lambda: self.open_url("https://github.com/PhantomPilots/AutoFarming"))
        btn_layout.addWidget(github_btn)

        # Discord button
        discord_btn = QPushButton("💬 Discord")
        discord_btn.setStyleSheet("background-color: #7289DA; color: white; font-weight: bold; padding: 8px 16px;")
        discord_btn.clicked.connect(lambda: self.open_url("https://discord.gg/En2Wm6a5RV"))
        btn_layout.addWidget(discord_btn)

        btn_layout.addStretch(1)
        layout.addLayout(btn_layout)

    def create_description_section(self, layout):
        """Create the description section"""
        # Main description
        desc_label = QLabel()
        desc_label.setWordWrap(True)
        desc_label.setAlignment(Qt.AlignLeft)
        desc_label.setText(
            """
<h3>🎮 BeastFarmers for 7DS Grand Cross</h3>
<p>Automate your farming in Seven Deadly Sins: Grand Cross with this collection of specialized bots.</p>
        """
        )
        desc_label.setStyleSheet(f"font-size: 13px; color: {C['dim']}; line-height: 1.4;")
        layout.addWidget(desc_label)

        # Available Farmers and Requirements in two columns
        farmers_req_layout = QHBoxLayout()

        # Left column - Available Farmers
        farmers_label = QLabel()
        farmers_label.setWordWrap(True)
        farmers_label.setAlignment(Qt.AlignTop)
        farmers_label.setText(
            """
<p><strong>Available Farmers:</strong><br>
• Bird, Deer, Dogs, Snake, Ratatoskr, Surtr<br>
• Floor 4: Bird, Deer, Dogs<br>
• Rotations: floors 1-3 and Floor 4<br>
• Optional dailies and daily PVP</p>
        """
        )
        farmers_label.setStyleSheet(f"font-size: 13px; color: {C['dim']}; line-height: 1.4;")
        farmers_req_layout.addWidget(farmers_label)

        # Right column - Requirements
        req_label = QLabel()
        req_label.setWordWrap(True)
        req_label.setAlignment(Qt.AlignTop)
        req_label.setText(
            """
<p><strong>⚙️ Requirements:</strong><br>
• Official 7DS PC Beta Client<br>
• Portrait mode (disable landscape)<br>
• Game set to English<br>
• Disable all game notifications</p>
        """
        )
        req_label.setStyleSheet(f"font-size: 13px; color: {C['dim']}; line-height: 1.4;")
        farmers_req_layout.addWidget(req_label)

        layout.addLayout(farmers_req_layout)

        # Call to action
        cta_label = QLabel()
        cta_label.setWordWrap(True)
        cta_label.setAlignment(Qt.AlignCenter)
        cta_label.setText(
            "<p><em>Open a farmer tab to set it up and run it. Questions? Our Discord community can help.</em></p>"
        )
        cta_label.setStyleSheet(f"font-size: 13px; color: {C['dim']}; line-height: 1.4; font-style: italic;")
        layout.addWidget(cta_label)

    def on_update_clicked(self):
        """Handle update button click"""
        if self.bot_updates is not None:
            self.bot_updates.clicked()
            return
        if self.updating:
            return  # Already updating

        # Start the update process
        self.updating = True
        self.update_btn.setEnabled(False)
        self.update_started.emit()
        self._reset_update_summary()
        self.status_label.setText("🔄 Checking which version you have...")

        self.run_process("git", ["rev-parse", "HEAD"], self.after_pre_update_head, capture_output=True)

    def open_url(self, url: str):
        """Open URL in default browser"""
        try:
            QDesktopServices.openUrl(QUrl(url))
            if "github" in url.lower():
                self.status_label.setText("🐙 Opening GitHub repository...")
            elif "discord" in url.lower():
                self.status_label.setText("💬 Opening Discord invite...")
            else:
                self.status_label.setText(f"🌐 Opening {url}...")

            # Clear status after 2 seconds
            QTimer.singleShot(2000, lambda: self.status_label.setText(""))
        except Exception as e:
            self.status_label.setText(f"❌ Failed to open URL: {e}")

    def after_pre_update_head(self, exit_code):
        """Capture the current revision before applying updates."""
        if exit_code == 0:
            self._pre_update_head = self._last_process_output.strip()

        self.status_label.setText("🔄 Running 'git stash'...")
        self.run_process("git", ["stash"], self.after_stash)

    def after_stash(self, exit_code):
        """Handle completion of git stash command"""
        if exit_code != 0:
            self.status_label.setText("❌ git stash failed")
            self._finish_update()
            return

        # Stash successful, now run git pull
        self._pre_update_gui_hash = self._compute_file_hash(self.gui_file_path)
        self._pre_update_requirements_hash = self._compute_file_hash(self.requirements_file_path)
        self.status_label.setText("🔄 Running 'git pull'...")
        self.run_process("git", ["pull"], self.after_pull)

    def after_pull(self, exit_code):
        """Handle completion of git pull command"""
        if exit_code != 0:
            self.status_label.setText("❌ git pull failed")
            self._finish_update()
            return

        self.status_label.setText("🔄 Summarizing what you just downloaded...")
        self.run_process("git", ["rev-parse", "HEAD"], self.after_post_update_head, capture_output=True)

    def after_post_update_head(self, exit_code):
        """Capture the updated revision and gather a short user-facing summary."""
        if exit_code != 0:
            self._handle_post_pull_completion()
            return

        self._post_update_head = self._last_process_output.strip()
        if not self._pre_update_head or self._pre_update_head == self._post_update_head:
            self._handle_post_pull_completion()
            return

        revision_range = f"{self._pre_update_head}..{self._post_update_head}"
        self.run_process("git", ["rev-list", "--count", revision_range], self.after_update_count, capture_output=True)

    def after_update_count(self, exit_code):
        """Capture how many updates were included."""
        if exit_code == 0:
            try:
                self._update_count = int(self._last_process_output.strip())
            except ValueError:
                self._update_count = 0

        if not self._pre_update_head or not self._post_update_head:
            self._handle_post_pull_completion()
            return

        revision_range = f"{self._pre_update_head}..{self._post_update_head}"
        self.run_process(
            "git",
            ["log", "-1", "--pretty=format:%B", revision_range],
            self.after_latest_update_message,
            capture_output=True,
        )

    def after_latest_update_message(self, exit_code):
        """Capture the latest update message, bounded for a compact popup."""
        if exit_code == 0:
            self._latest_update_message = self._truncate_update_message(self._last_process_output.strip())

        if not self._pre_update_head or not self._post_update_head:
            self._handle_post_pull_completion()
            return

        revision_range = f"{self._pre_update_head}..{self._post_update_head}"
        self.run_process(
            "git",
            ["diff", "--name-only", revision_range],
            self.after_changed_update_files,
            capture_output=True,
        )

    def after_changed_update_files(self, exit_code):
        """Capture the user-facing areas touched by this update."""
        if exit_code == 0:
            changed_paths = [path.strip() for path in self._last_process_output.splitlines() if path.strip()]
            self._changed_update_areas = self._classify_changed_update_areas(changed_paths)

        self._handle_post_pull_completion()

    def after_requirements_install(self, exit_code):
        """Handle completion of the requirements install step."""
        if exit_code != 0:
            self.status_label.setText(
                "❌ Requirements install failed; please run python -m pip install -r requirements.txt"
            )
            self._finish_update(clear_status=False)
            return

        self._complete_restart_decision()

    def run_process(self, program, args, on_finished, capture_output=False):
        """Run an external command in the repo root directory."""
        if self.update_process is not None:
            return  # Already running a command

        self._capture_process_output = capture_output
        self._process_output = bytearray()
        self._last_process_output = ""
        self.update_process = QProcess(self)
        self.update_process.setWorkingDirectory(self.repo_root)
        self.update_process.setProcessChannelMode(QProcess.MergedChannels)

        # Connect signals
        self.update_process.finished.connect(
            lambda exit_code, exit_status: self.on_git_finished(exit_code, on_finished)
        )
        self.update_process.readyReadStandardOutput.connect(self.on_git_output)

        # Start the command
        self.update_process.start(program, args)

        if not self.update_process.waitForStarted(3000):
            self.status_label.setText(f"❌ Failed to start {program}")
            self.update_process = None
            self._capture_process_output = False
            self._process_output = bytearray()
            self._finish_update()

    def on_git_output(self):
        """Handle command output, capturing only when a caller needs it."""
        if self.update_process is not None:
            output = self.update_process.readAllStandardOutput()
            if self._capture_process_output:
                self._process_output.extend(bytes(output))

    def on_git_finished(self, exit_code, callback):
        """Handle git command completion"""
        if self.update_process is not None and self._capture_process_output:
            self._process_output.extend(bytes(self.update_process.readAllStandardOutput()))
            self._last_process_output = self._process_output.decode(errors="replace")
        self.update_process = None
        self._capture_process_output = False
        self._process_output = bytearray()
        callback(exit_code)

    def _compute_file_hash(self, path):
        """Return a file hash, or None if the file can't be read."""
        try:
            hasher = hashlib.sha256()
            with open(path, "rb") as file_obj:
                for chunk in iter(lambda: file_obj.read(8192), b""):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except OSError:
            return None

    def _reset_update_summary(self):
        """Clear per-run update summary data."""
        self._pre_update_head = None
        self._post_update_head = None
        self._latest_update_message = ""
        self._update_count = 0
        self._changed_update_areas = []

    def _truncate_update_message(self, message):
        """Keep verbose update messages from creating oversized dialogs."""
        if len(message) <= self._MAX_UPDATE_MESSAGE_CHARS:
            return message
        return message[: self._MAX_UPDATE_MESSAGE_CHARS].rstrip() + "..."

    def _classify_changed_update_areas(self, changed_paths):
        """Group changed files into user-facing update areas."""
        areas = []
        seen = set()
        for path in changed_paths:
            area = self._classify_update_area(path)
            if area in seen:
                continue
            seen.add(area)
            areas.append(area)
        return areas

    def _classify_update_area(self, path):
        normalized_path = path.replace("\\", "/").lower()
        for area, patterns in self._UPDATE_AREA_PATTERNS:
            if any(pattern in normalized_path for pattern in patterns):
                return area
        return "Other"

    def _show_update_summary_dialog(self):
        """Show a compact summary for successful updates."""
        if not self._latest_update_message and self._update_count <= 0:
            return

        parts = ["What changed most recently:"]
        parts.append(self._latest_update_message or "No short description was available for this download.")

        if self._changed_update_areas:
            parts.append("")
            parts.append("Changed areas:")
            visible_areas = self._changed_update_areas[: self._MAX_CHANGED_AREAS_SHOWN]
            parts.extend(f"• {area}" for area in visible_areas)
            hidden_area_count = len(self._changed_update_areas) - len(visible_areas)
            if hidden_area_count > 0:
                plural = "" if hidden_area_count == 1 else "s"
                parts.append(f"• {hidden_area_count} more area{plural}")

        if self._update_count > 0:
            parts.append("")
            update_word = "update" if self._update_count == 1 else "updates"
            parts.append(f"This download contains {self._update_count} {update_word}.")

        QMessageBox.information(self, "You're up to date", "\n".join(parts))

    def _handle_post_pull_completion(self):
        """Handle post-pull decisions, including requirements install and restart."""
        post_update_gui_hash = self._compute_file_hash(self.gui_file_path)
        post_update_requirements_hash = self._compute_file_hash(self.requirements_file_path)
        self._pending_gui_changed = (
            self._pre_update_gui_hash is not None
            and post_update_gui_hash is not None
            and self._pre_update_gui_hash != post_update_gui_hash
        )
        requirements_changed = (
            self._pre_update_requirements_hash is not None
            and post_update_requirements_hash is not None
            and self._pre_update_requirements_hash != post_update_requirements_hash
        )

        if requirements_changed:
            self.status_label.setText("🔄 Installing updated add-ons (Python packages)...")
            self.run_process(
                sys.executable,
                ["-m", "pip", "install", "-r", self.requirements_file_path],
                self.after_requirements_install,
            )
            return

        self._complete_restart_decision()

    def _complete_restart_decision(self):
        """Decide whether the update should trigger a GUI restart."""
        self._show_update_summary_dialog()

        if not self._pending_gui_changed:
            self.status_label.setText("✅ Update complete")
            self._finish_update()
            return

        if not self._restart_safe_supplier():
            self.status_label.setText("✅ Update complete - restart required because AutoFarmers.py changed")
            self._finish_update(clear_status=False)
            return

        self.status_label.setText("✅ Update complete - restarting GUI...")
        self._finish_update(clear_status=False)
        if not _restart_application():
            self.status_label.setText("✅ Update complete - GUI restart failed; please reopen manually")
            return
        QApplication.instance().quit()

    def _finish_update(self, clear_status=True):
        """Reset update UI state and optionally clear the status after a delay."""
        self.updating = False
        self.update_btn.setEnabled(True)
        self._pre_update_gui_hash = None
        self._pre_update_requirements_hash = None
        self._pending_gui_changed = False
        self._reset_update_summary()
        self.update_finished.emit()
        if clear_status:
            QTimer.singleShot(5000, lambda: self.status_label.setText(""))


class SettingsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        self.reload_from_disk()

    def init_ui(self):
        self.setStyleSheet(f"background: {C['surface']};")
        # Scrollable: with the Advanced box the page is taller than a small window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)
        if CYBER:  # a centred column (fields don't stretch across a wide window) under a page header
            col = QWidget()
            col.setMaximumWidth(920)
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.addStretch(1)
            row.addWidget(col, 100)
            row.addStretch(1)
            layout.addLayout(row)
            layout.addStretch(1)
            layout = QVBoxLayout(col)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(18)
            layout.addWidget(
                _cyber_page_head(
                    "// SYSTEM CONFIG",
                    "BOT SETTINGS",
                    "Fill in what you need, then press SAVE. LOAD SAVED puts back whatever was last saved (drops unsaved edits).",
                )
            )
        else:
            intro = QLabel(
                "<strong>Settings</strong> — fill in what you need, then click <strong>Save</strong>. "
                "<strong>Load saved</strong> puts back whatever was last saved (drops unsaved edits)."
            )
            intro.setWordWrap(True)
            layout.addWidget(intro)

        ntfy_group = QGroupBox(_gt("Phone notifications"))
        ntfy_outer = QVBoxLayout()
        help_ntfy = QLabel(
            "Install the free ntfy app on your phone and create a topic. "
            "Type the <em>same</em> topic name here. Leave blank to turn phone alerts off. "
            "Pick something long and random so only you get the messages."
        )
        help_ntfy.setWordWrap(True)
        help_ntfy.setStyleSheet(f"color: {C['muted']};")
        ntfy_outer.addWidget(help_ntfy)

        topic_row = QHBoxLayout()
        topic_row.addWidget(QLabel("Topic:"))
        self.topic_edit = QLineEdit()
        self.topic_edit.setPlaceholderText("e.g. 7ds_farmer_myname_abc123")
        topic_row.addWidget(self.topic_edit)
        ntfy_outer.addLayout(topic_row)

        ntfy_btn_row = QHBoxLayout()
        ntfy_open_btn = QPushButton("OPEN NTFY (GET THE APP)" if CYBER else "Open ntfy (get the app)")
        ntfy_open_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://ntfy.sh/")))
        self.test_notif_btn = QPushButton("SEND TEST" if CYBER else "Send test notification")
        if CYBER:
            ntfy_open_btn.setStyleSheet(BTN_CLEAR)
            self.test_notif_btn.setStyleSheet(BTN_RESIZE)
            for _b in (ntfy_open_btn, self.test_notif_btn):
                _b.setCursor(Qt.PointingHandCursor)
        self.test_notif_btn.clicked.connect(self.on_test_notification)
        ntfy_btn_row.addWidget(ntfy_open_btn)
        ntfy_btn_row.addWidget(self.test_notif_btn)
        ntfy_btn_row.addStretch(1)
        ntfy_outer.addLayout(ntfy_btn_row)
        ntfy_group.setLayout(ntfy_outer)
        layout.addWidget(ntfy_group)

        stuck_group = QGroupBox(_gt("If the bot seems stuck"))
        stuck_form = QFormLayout()

        self.stuck_spin = QSpinBox()
        self.stuck_spin.setRange(0, 1440)
        self.stuck_spin.setSuffix(" min")
        stuck_form.addRow("How long before warning you:", self.stuck_spin)
        stuck_hint = QLabel("0 = off (no stuck warnings).")
        stuck_hint.setWordWrap(True)
        stuck_hint.setStyleSheet(f"color: {C['muted']}; font-size: 13px;")
        stuck_form.addRow("", stuck_hint)

        self.cooldown_spin = QSpinBox()
        self.cooldown_spin.setRange(0, 120)
        self.cooldown_spin.setSuffix(" min")
        stuck_form.addRow("Space between repeat warnings:", self.cooldown_spin)
        cd_hint = QLabel("Won't ping faster than about every 30 seconds.")
        cd_hint.setWordWrap(True)
        cd_hint.setStyleSheet(f"color: {C['muted']}; font-size: 13px;")
        stuck_form.addRow("", cd_hint)

        self.max_notif_spin = QSpinBox()
        self.max_notif_spin.setRange(0, 50)
        stuck_form.addRow("Max warnings per stuck episode:", self.max_notif_spin)
        max_hint = QLabel("0 = no warnings for that episode.")
        max_hint.setWordWrap(True)
        max_hint.setStyleSheet(f"color: {C['muted']}; font-size: 13px;")
        stuck_form.addRow("", max_hint)

        stuck_group.setLayout(stuck_form)
        layout.addWidget(stuck_group)

        pwd_group = QGroupBox(_gt("Game login"))
        pwd_outer = QVBoxLayout()
        pwd_help = QLabel(
            "If the game logs you out or lands on the 'sync data' page, the bot can sign back in "
            "using this password (and sync code). "
            "Leave the password blank if you don't want that. "
            "After a lost connection it logs in right away. If you log in on another device, "
            "it waits the number of minutes below first."
        )
        pwd_help.setWordWrap(True)
        pwd_help.setStyleSheet(f"color: {C['muted']};")
        pwd_outer.addWidget(pwd_help)
        pwd_row = QHBoxLayout()
        pwd_row.addWidget(QLabel("Password:"))
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.setPlaceholderText("Same as in the game (optional)")
        pwd_row.addWidget(self.password_edit)
        pwd_outer.addLayout(pwd_row)
        sync_row = QHBoxLayout()
        sync_row.addWidget(QLabel("Sync code:"))
        self.sync_code_edit = QLineEdit()
        self.sync_code_edit.setEchoMode(QLineEdit.Password)
        self.sync_code_edit.setPlaceholderText("Only needed if the game shows the 'sync data' page (optional)")
        sync_row.addWidget(self.sync_code_edit)
        pwd_outer.addLayout(sync_row)
        login_wait_form = QFormLayout()
        self.login_wait_spin = QSpinBox()
        self.login_wait_spin.setRange(0, 1440)
        self.login_wait_spin.setSpecialValueText("Immediately")  # 0 = type the password right away
        self.login_wait_spin.setSuffix(" min")
        login_wait_form.addRow("Minutes to wait after logout before login:", self.login_wait_spin)
        pwd_outer.addLayout(login_wait_form)
        pwd_group.setLayout(pwd_outer)
        layout.addWidget(pwd_group)

        # Advanced: settings that used to live only in config.yaml
        adv_group = QGroupBox(_gt("Advanced"))
        adv_form = QFormLayout()
        self.ram_spin = QDoubleSpinBox()
        self.ram_spin.setRange(0.0, 32.0)
        self.ram_spin.setSingleStep(0.5)
        self.ram_spin.setDecimals(1)
        self.ram_spin.setSuffix(" GB")
        self.ram_spin.setSpecialValueText("Off")
        adv_form.addRow("Restart 7DS above (RAM):", self.ram_spin)
        ram_hint = QLabel("The game leaks memory; the demon farmer restarts it while idle once it passes this. 0 = off.")
        ram_hint.setWordWrap(True)
        ram_hint.setStyleSheet(f"color: {C['muted']}; font-size: 13px;")
        adv_form.addRow("", ram_hint)
        self.status_pic_spin = QSpinBox()
        self.status_pic_spin.setRange(0, 1440)
        self.status_pic_spin.setSuffix(" min")
        self.status_pic_spin.setSpecialValueText("Off")
        adv_form.addRow("Status picture every:", self.status_pic_spin)
        self.no_rt_spin = QSpinBox(self)
        self.no_rt_spin.setRange(3, 120)
        self.no_rt_spin.setSuffix(" s")
        self.no_rt_spin.hide()  # demon farmer only
        self.ignore_daily_check = QCheckBox("", self)
        self.ignore_daily_check.hide()  # demon farmer only
        self.recheck_check = QCheckBox("Click again when a click didn't change the screen")
        adv_form.addRow("", self.recheck_check)
        adv_group.setLayout(adv_form)
        layout.addWidget(adv_group)

        actions = QHBoxLayout()
        self.save_btn = QPushButton("Save")
        self.save_btn.setStyleSheet(
            f"background-color: {C['running']}; color: white; font-weight: bold; padding: 7px 20px; border: none; border-radius: {_r(6)}px;"
        )
        self.save_btn.clicked.connect(self.on_save)
        self.reload_btn = QPushButton("Load saved")
        self.reload_btn.setStyleSheet(
            f"background-color: {C['darker']}; color: {C['text']}; font-weight: bold; padding: 7px 20px; border: none; border-radius: {_r(6)}px;"
        )
        self.reload_btn.clicked.connect(self.reload_from_disk)
        if CYBER:  # angled green SAVE, outlined LOAD SAVED
            self.save_btn.setText("SAVE")
            self.save_btn.setStyleSheet(BTN_START)
            self.save_btn.setMinimumWidth(150)
            self.reload_btn.setText("LOAD SAVED")
            self.reload_btn.setStyleSheet(BTN_CLEAR)
            self.reload_btn.setMinimumWidth(150)
            for _b in (self.save_btn, self.reload_btn):
                _b.setCursor(Qt.PointingHandCursor)
        actions.addWidget(self.save_btn)
        actions.addWidget(self.reload_btn)
        actions.addStretch(1)
        layout.addLayout(actions)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        footnote = QLabel("Already running a farmer? Stop it and press Start again so it picks up new settings.")
        footnote.setWordWrap(True)
        footnote.setStyleSheet(
            f"color: {C['muted']}; font-family: {MONO_FONT}; font-size: 12px;" if CYBER else f"color: {C['dark']}; font-size: 13px;"
        )
        layout.addWidget(footnote)
        layout.addStretch(1)

    @staticmethod
    def _int_from_data(data: dict, key: str) -> int:
        raw = data.get(key, APP_CONFIG_DEFAULTS[key])
        try:
            return int(raw)
        except (TypeError, ValueError):
            return int(APP_CONFIG_DEFAULTS[key])

    def reload_from_disk(self):
        config.reload()
        data = load_full_config_dict()
        topic = data.get("ntfy_private_channel")
        self.topic_edit.setText("" if topic is None else str(topic))
        self.stuck_spin.setValue(self._int_from_data(data, "stuck_timeout_minutes"))
        self.cooldown_spin.setValue(self._int_from_data(data, "notification_cooldown_minutes"))
        self.max_notif_spin.setValue(self._int_from_data(data, "max_notifications_per_incident"))
        pw = data.get("game_password", APP_CONFIG_DEFAULTS["game_password"])
        if pw is None or str(pw).strip() == "":
            legacy = data.get("default_game_password")
            if legacy is not None and str(legacy).strip() != "":
                pw = legacy
        self.password_edit.setText("" if pw is None else str(pw))
        sync = data.get("game_sync_code", APP_CONFIG_DEFAULTS["game_sync_code"])
        self.sync_code_edit.setText("" if sync is None else str(sync))
        self.login_wait_spin.setValue(self._int_from_data(data, "minutes_to_wait_before_login"))

        def _num(key, default):
            try:
                return float(data.get(key, default))
            except (TypeError, ValueError):
                return float(default)

        self.ram_spin.setValue(_num("game_ram_limit_gb", 4.0))
        self.status_pic_spin.setValue(int(_num("status_screenshot_minutes", 60)))
        self.no_rt_spin.setValue(int(_num("no_rt_seconds", 6)))
        self.ignore_daily_check.setChecked(bool(data.get("ignore_daily_demons", False)))
        self.recheck_check.setChecked(bool(data.get("click_recheck", True)))
        self.status_label.setText("Loaded saved settings.")
        self.status_label.setStyleSheet(f"color: {C['muted']};")

    def on_save(self):
        try:
            stripped_pwd = self.password_edit.text().strip()
            self.password_edit.setText(stripped_pwd)
            stripped_sync = self.sync_code_edit.text().strip()
            self.sync_code_edit.setText(stripped_sync)
            save_config_updates(
                {
                    "ntfy_private_channel": self.topic_edit.text().strip(),
                    "stuck_timeout_minutes": self.stuck_spin.value(),
                    "notification_cooldown_minutes": self.cooldown_spin.value(),
                    "max_notifications_per_incident": self.max_notif_spin.value(),
                    "game_password": stripped_pwd,
                    "game_sync_code": stripped_sync,
                    "minutes_to_wait_before_login": self.login_wait_spin.value(),
                    "game_ram_limit_gb": round(self.ram_spin.value(), 1),
                    "status_screenshot_minutes": self.status_pic_spin.value(),
                    "no_rt_seconds": self.no_rt_spin.value(),
                    "ignore_daily_demons": self.ignore_daily_check.isChecked(),
                    "click_recheck": self.recheck_check.isChecked(),
                }
            )
            config.reload()
            self.status_label.setText("Saved.")
            self.status_label.setStyleSheet(f"color: {_status_color(True)};")
            QTimer.singleShot(5000, lambda: self.status_label.setText(""))
        except Exception as e:
            self.status_label.setText(f"Save failed: {e}")
            self.status_label.setStyleSheet(f"color: {_status_color(False)};")

    def on_test_notification(self):
        config.reload()
        ok, msg = test_ntfy_connection()
        self.status_label.setText(msg)
        self.status_label.setStyleSheet(f"color: {_status_color(ok)};")


class _GameRamPoller(QObject):
    """Cyber HUD: reads 7DS's memory every 15 s in a background thread (same tasklist read as utilities/ram_watch).
    Display only: the restart above the limit is still done by the farmer itself."""

    changed = pyqtSignal(float, float)  # GB used (0 = game not running), limit GB (0 = off)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.gb = 0.0
        self.limit = 0.0
        self._busy = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(15 * 1000)
        QTimer.singleShot(500, self._poll)

    def _poll(self):
        if self._busy or os.name != "nt":
            return
        self._busy = True

        def _read():
            gb, limit = 0.0, 0.0
            try:
                from utilities import ram_watch

                gb, limit = float(ram_watch.game_ram_gb()), float(ram_watch.limit_gb())
            except Exception:
                pass
            finally:
                self._busy = False
            self.gb, self.limit = gb, limit
            self.changed.emit(gb, limit)  # queued to the GUI thread

        threading.Thread(target=_read, daemon=True, name="hud_ram").start()


_RAM_POLLER = None


def _game_ram_poller() -> _GameRamPoller:
    global _RAM_POLLER
    if _RAM_POLLER is None:
        _RAM_POLLER = _GameRamPoller(QApplication.instance())
    return _RAM_POLLER


class FarmerTab(QWidget):
    def _build_login_group(self) -> QGroupBox:
        """Saved game password, so the farmer can log back in after a lost connection and carry on."""
        group = QGroupBox("AUTO LOG-IN" if CYBER else "Auto log-in")
        box = QVBoxLayout(group)
        box.setContentsMargins(6, 12, 6, 6)
        box.setSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.login_pw_edit = QLineEdit()
        self.login_pw_edit.setEchoMode(QLineEdit.Password)
        self.login_pw_edit.setPlaceholderText("Game password")
        self.login_pw_edit.setMinimumHeight(36)
        self.login_pw_edit.returnPressed.connect(self._save_login_password)
        row.addWidget(self.login_pw_edit, 1)
        save = QPushButton("Save")
        save.setCursor(Qt.PointingHandCursor)
        save.setMinimumHeight(36)
        save.setToolTip("Save the game password on this PC (scripts/config/config.yaml). Save it empty to remove it.")
        save.clicked.connect(self._save_login_password)
        row.addWidget(save)
        box.addLayout(row)
        self.login_pw_note = QLabel()
        self.login_pw_note.setWordWrap(True)
        box.addWidget(self.login_pw_note)
        self._refresh_login_group()
        return group

    def _refresh_login_group(self, error: str = ""):
        saved = str(load_full_config_dict().get("game_password") or "").strip()
        if not self.login_pw_edit.hasFocus() or self.login_pw_edit.text().strip() == saved:
            self.login_pw_edit.setText(saved)
        if error:
            text, color = error, C["error"]
        elif saved:
            text, color = "Password saved. The farmer logs back in and continues.", C["running"]
        else:
            text, color = "No password saved: the farmer can reconnect, but not log in.", C["muted"]
        self.login_pw_note.setText(text)
        self.login_pw_note.setStyleSheet(f"font-size: 13px; color: {color}; border: none; background: transparent;")

    def _save_login_password(self):
        password = self.login_pw_edit.text().strip()
        try:
            save_config_updates({"game_password": password})
            config.reload()
        except Exception as e:
            self._refresh_login_group(f"Couldn't save it: {e}")
            return
        settings = getattr(self.window(), "_settings_tab", None)  # the Settings page has the same field
        if settings is not None:
            settings.password_edit.setText(password)
        self._refresh_login_group()

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, "login_pw_note"):
            self._refresh_login_group()

    _COLOR_TAG_RE = re.compile(r"<color=([^>]+)>(.*?)</color>", re.IGNORECASE | re.DOTALL)
    _LINE_COLOR_RULES = [
        (re.compile(r"error|failed|exception|traceback|critical", re.I), "#ef4444"),
        (re.compile(r"\bwarn(ing)?\b", re.I), "#f59e0b"),
        (re.compile(r"success|complet|finished|victory|cleared|✓|✅", re.I), "#10b981"),
        (re.compile(r"\b(info|start|launch|connect|running)\b", re.I), "#3b82f6"),
        (re.compile(r"^\s*[>=\-#]{3,}"), "#4b5563"),
    ]

    def __init__(self, farmer, controller, parent=None):
        super().__init__(parent)
        self.farmer = farmer
        self.controller = controller
        self._syncing_arg_widgets = False
        self.sa_chest_warning_label = None
        self._default_fmt = QTextCharFormat()
        self._default_fmt.setForeground(QColor("#c0caf5"))
        self.init_ui()
        self.controller.output_reset.connect(self._on_output_reset)
        self.controller.output_appended.connect(self.append_terminal)
        self.controller.running_changed.connect(self._on_running_changed)
        self.controller.paused_changed.connect(self._on_paused_changed)
        self.controller.session_progress_changed.connect(self._refresh_session_progress)
        self.controller.arg_values_changed.connect(self._sync_arg_widgets)
        self.controller.status_snapshot_changed.connect(self._on_status_snapshot_changed)
        self._sync_from_controller()
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._send_stats_to_discord)
        self._status_timer.start(5 * 1000)  # checks every 5s; sends when the interval below has passed
        self._last_stats_post = None

    def _send_stats_to_discord(self):
        """Post a picture of the session stats panel (Clears / Info) to the Discord webhook every
        `status_screenshot_minutes` (config.yaml, default 60, 0 = off) while this farmer is running."""
        try:
            url = str(config.get("discord_webhook_url") or "").strip()
            minutes = float(config.get("status_screenshot_minutes", 60) or 0)
            if minutes <= 0 or not self.controller.is_running:
                if self.controller.is_running and not getattr(self, "_logged_off", False):
                    # only worth a line when a running farmer has its status pictures turned off
                    _discord_log(f"status pictures off (status_screenshot_minutes={minutes})")
                    self._logged_off = True
                self._last_stats_post = None
                return
            now = time.monotonic()
            if self._last_stats_post is None:
                self._last_stats_post = now - minutes * 60 + 20  # first one ~20s after the bot starts
            if now - self._last_stats_post < minutes * 60:
                return
            self._last_stats_post = now
            pixmap = self._status_pixmap()
            buf = QBuffer()
            buf.open(QIODevice.WriteOnly)
            pixmap.save(buf, "PNG")
            png = bytes(buf.data())
            name = self.farmer["name"]
            content = f"{name} - status"
            if name == "Demon Farmer":  # Indura reward totals (written by utilities/demon_reward_totals.py after every win)
                content += _demon_rewards_text()
            try:  # phone app: hourly status picture
                from utilities.app_events import add_event

                add_event("status", content, png, "png")
            except Exception as exc:
                _discord_log(f"phone app status event failed: {exc!r}")
            if not url:
                return

            def _post():
                try:
                    import requests

                    resp = requests.post(
                        url,
                        data={"content": content},
                        files={"file": ("stats.png", png, "image/png")},
                        timeout=15,
                    )
                    _discord_log(f"stats post -> HTTP {resp.status_code} {resp.text[:200]}")
                except Exception as exc:
                    _discord_log(f"stats post FAILED: {exc!r}")

            threading.Thread(target=_post, daemon=True).start()
        except Exception as exc:
            _discord_log(f"stats timer error: {exc!r}")

    def init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(16)
        if CYBER:  # fixed setup column on the left, HUD + terminal take the rest
            left = QWidget()
            left.setFixedWidth(436)
            left.setLayout(self._build_left_panel())
            left.layout().setContentsMargins(0, 0, 0, 0)
            layout.addWidget(left)
            layout.addLayout(self._build_right_panel(), 1)
        else:
            layout.addLayout(self._build_left_panel(), 1)
            layout.addLayout(self._build_right_panel(), 2)
        self.setLayout(layout)
        self._append_terminal_centered(FREE_SOFTWARE_MESSAGE)

    def _build_left_panel(self):
        panel = QVBoxLayout()
        panel.setSpacing(12)
        # cyber: picture / setup / requirements scroll; the buttons below them stay put
        content = QVBoxLayout() if CYBER else panel
        if CYBER:
            content.setSpacing(12)
            content.setContentsMargins(0, 0, 8, 0)

        # Image
        self.image_size = (400, 225)
        self.image_label = QLabel(f"[Image Placeholder]\n{self.image_size[0]}x{self.image_size[1]}")
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet(
            f"border: 1px solid {C['border']}; background: {C['panel2']}; color: {C['muted']}; border-radius: {_r(12)}px;"
        )
        self.image_label.setFixedSize(*self.image_size)
        self.load_farmer_image()
        content.addWidget(self.image_label, 0, Qt.AlignHCenter)

        # Arguments
        if self.farmer["args"]:
            args_group = QGroupBox("SETUP" if CYBER else "Options")
            if CYBER:  # two-column grid, label above the field; switches and target chips span both columns
                args_layout = QGridLayout()
                args_layout.setContentsMargins(6, 12, 6, 6)
                args_layout.setHorizontalSpacing(10)
                args_layout.setVerticalSpacing(12)
                args_layout.setColumnStretch(0, 1)
                args_layout.setColumnStretch(1, 1)
                self._cy_grid_pos = [0, 0]
            else:
                args_layout = QFormLayout()
                args_layout.setContentsMargins(8, 10, 8, 6)
                args_layout.setHorizontalSpacing(16)
                args_layout.setVerticalSpacing(10)
                args_layout.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self.arg_widgets = {}
            for arg in self.farmer["args"]:
                if arg["type"] == "dropdown":
                    widget = QComboBox()
                    widget.addItems(arg["choices"])
                    widget.setCurrentText(arg["default"])
                elif arg["type"] == "checkbox":
                    widget = QCheckBox()
                    widget.setChecked(arg.get("default", False))
                elif arg["type"] == "multiselect":
                    widget = QFrame()
                    if CYBER:  # target chips (ticked = magenta), two per row
                        widget.setStyleSheet(_CYBER_CHIP_STYLE)
                        _vbox = QGridLayout(widget)
                        _vbox.setContentsMargins(0, 0, 0, 0)
                        _vbox.setHorizontalSpacing(6)
                        _vbox.setVerticalSpacing(6)
                    else:
                        widget.setStyleSheet(
                            f"QFrame {{ border: 1px solid {C['border2']}; border-radius: {_r(8)}px; background: {C['panel2']}; }}"
                        )
                        _vbox = QVBoxLayout(widget)
                        _vbox.setContentsMargins(8, 6, 8, 6)
                        _vbox.setSpacing(4)
                    widget._checkboxes = []
                    _labels = arg.get("labels") or []
                    for idx, choice in enumerate(arg["choices"]):
                        label = _labels[idx] if idx < len(_labels) else choice
                        cb = QCheckBox(label.upper() if CYBER else label)
                        cb.setProperty("value", choice)
                        cb.setChecked(choice in arg.get("default", []))
                        if CYBER:
                            cb.setCursor(Qt.PointingHandCursor)
                            _vbox.addWidget(cb, idx // 2, idx % 2)
                        else:
                            _vbox.addWidget(cb)
                        widget._checkboxes.append(cb)
                else:
                    widget = QLineEdit()
                    widget.setText(arg["default"])
                self.arg_widgets[arg["name"]] = widget
                if CYBER:
                    self._cy_add_arg(args_layout, arg, widget)
                else:
                    args_layout.addRow(arg["label"], widget)
                self._bind_arg_widget(arg, widget)

                if self.farmer["name"] == "SA Coin Dungeon Farmer" and arg["name"] == "--min-chest-type":
                    widget.currentTextChanged.connect(self.update_sa_chest_warning)
                if arg["name"] == "--whale":
                    widget.stateChanged.connect(self._refresh_whale_mode)
                if (self.farmer["name"] == "Dogs Floor 4" or self.farmer["name"] in TEAM_REQUIREMENTS) and arg[
                    "name"
                ] == "--team":
                    widget.currentTextChanged.connect(lambda _text: self._refresh_whale_mode())
                if self.farmer["name"] == "Demon King Farmer" and arg["name"] in ("--dk-diff", "--dk-team"):
                    widget.currentTextChanged.connect(lambda _text: self._refresh_whale_mode())
            args_group.setLayout(args_layout)
            content.addWidget(args_group)
            if self.farmer["script"] in PASSWORD_CLI_SCRIPTS:
                content.addWidget(self._build_login_group())

            if self.farmer["name"] == "SA Coin Dungeon Farmer":
                self.sa_chest_warning_label = QLabel()
                self.sa_chest_warning_label.setWordWrap(True)
                self.sa_chest_warning_label.setStyleSheet(
                    f"font-size: 13px; color: {C['error']}; border: 1px solid rgba(239,68,68,0.35);"
                    f" border-radius: {_r(10)}px; padding: 8px 10px; background: rgba(239,68,68,0.08);"
                )
                self.sa_chest_warning_label.hide()
                content.addWidget(self.sa_chest_warning_label)
                self.update_sa_chest_warning(self.arg_widgets["--min-chest-type"].currentText())
        else:
            self.arg_widgets = {}

        # Requirements text (dynamically updated for whale-capable farmers)
        self.req_label = None
        if (
            self.farmer["name"] in REQUIREMENTS
            or self.farmer["name"] in WHALE_MODE_CONFIG
            or self.farmer["name"] in TEAM_REQUIREMENTS
        ):
            self.req_label = QLabel()
            self.req_label.setWordWrap(True)
            self.req_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            self.req_label.setText(REQUIREMENTS.get(self.farmer["name"], ""))
            self.req_label.setStyleSheet(
                f"font-size: 13px; color: {C['dim']}; line-height: 1.4; background: {C['panel']}; border: none; padding: 0 2px;"
            )
            req_card = QFrame()
            req_card.setObjectName("reqCard")
            req_card.setStyleSheet(_card_style("reqCard"))
            req_lay = QVBoxLayout(req_card)
            req_lay.setContentsMargins(14, 12, 8, 10)
            req_lay.setSpacing(6)
            req_lay.addWidget(_section_title("Requirements"))
            req_scroll = QScrollArea()
            req_scroll.setWidget(self.req_label)
            req_scroll.setWidgetResizable(True)
            # Rat Farmer: taller, so the Ellie team's picture fits without scrolling
            req_scroll.setMaximumHeight(240 if self.farmer["name"] == "Rat Farmer" else 150)
            req_scroll.setStyleSheet(
                f"QScrollArea {{ background: {C['panel']}; border: none; }}"
                f" QScrollArea > QWidget > QWidget {{ background: {C['panel']}; }}"
            )
            req_lay.addWidget(req_scroll)
            content.addWidget(req_card)

        if CYBER:
            content.addStretch(1)
            holder = QWidget()
            holder.setLayout(content)
            left_scroll = QScrollArea()
            left_scroll.setWidgetResizable(True)
            left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            left_scroll.setFrameShape(QFrame.NoFrame)
            left_scroll.setWidget(holder)
            panel.addWidget(left_scroll, 1)

        # Action buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)
        self.start_btn = QPushButton("▶  Start")
        self.start_btn.setStyleSheet(BTN_START)
        self.start_btn.clicked.connect(self._on_start_clicked)
        self.stop_btn = QPushButton("■  Stop")
        self.stop_btn.setStyleSheet(BTN_STOP)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._on_stop_clicked)
        self.pause_btn = QPushButton("❚❚  Pause")
        self.pause_btn.setStyleSheet(BTN_PAUSE)
        self.pause_btn.setEnabled(False)
        self.pause_btn.clicked.connect(self._on_pause_clicked)
        _neon(self.start_btn, C["running"], _cyber.xmas_styles(C) if CYBER else None)
        _neon(self.stop_btn, C["error"])
        _neon(self.pause_btn, C["warning"])
        self.resize_btn = QPushButton("⤢  Resize game")
        self.resize_btn.setToolTip("Resize the game window to the size the bot expects")
        self.resize_btn.clicked.connect(self._on_resize_clicked)
        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setToolTip("Clear the console")
        self.clear_btn.clicked.connect(self._on_clear_clicked)
        self.copy_log_btn = QPushButton("Copy log")
        self.copy_log_btn.setToolTip("Copy the whole log of this run to the clipboard")
        self.copy_log_btn.clicked.connect(self._on_copy_log_clicked)
        for btn in (self.start_btn, self.pause_btn, self.stop_btn, self.resize_btn, self.clear_btn, self.copy_log_btn):
            btn.setCursor(Qt.PointingHandCursor)
        for btn in (self.start_btn, self.pause_btn, self.stop_btn):
            btn.setMinimumHeight(40)
        btn_layout.addWidget(self.start_btn, 2)
        btn_layout.addWidget(self.pause_btn, 1)
        btn_layout.addWidget(self.stop_btn, 1)
        if CYBER:  # own widget with room around the buttons: Qt clips the neon glow to the parent's edges
            btn_row = QWidget()
            btn_row.setStyleSheet("background: transparent;")
            btn_layout.setContentsMargins(16, 14, 16, 12)
            btn_row.setLayout(btn_layout)
            panel.addWidget(btn_row)
        else:
            panel.addLayout(btn_layout)

        tools_row = QHBoxLayout()
        tools_row.setSpacing(8)
        if CYBER:
            tools_row.setContentsMargins(16, 0, 16, 0)
        self.resize_btn.setMinimumHeight(32)
        tools_row.addWidget(self.resize_btn)
        hotkey_hint = QLabel(
            f'<span style="color:{C["muted"]};">Stop anytime with </span>'
            f'<span style="background-color:{C["panel3"]}; color:{C["text"]}; font-weight:600;">&nbsp;{STOP_HOTKEY_NAME}&nbsp;</span>'
        )
        hotkey_hint.setTextFormat(Qt.RichText)
        hotkey_hint.setToolTip(f"Press {STOP_HOTKEY_NAME} anywhere (even in the game) to stop the farmer.")
        hotkey_hint.setStyleSheet("font-size: 12px; background: transparent;")
        tools_row.addStretch(1)
        tools_row.addWidget(hotkey_hint)
        panel.addLayout(tools_row)
        if not CYBER:
            panel.addStretch(1)
        return panel

    def _cy_add_arg(self, grid, arg, widget):
        """Cyber setup grid: dropdowns / text fields two per row (label above), a switch is a full-width row
        (label left, ON/OFF pill right, the label toggles it too), target chips span both columns."""
        r, c = self._cy_grid_pos
        label = QLabel(arg["label"].upper())
        label.setWordWrap(True)
        label.setStyleSheet(
            f"color: {C['muted']}; font-size: 12px; font-weight: 700; letter-spacing: 2px; background: transparent;"
        )
        kind = arg["type"]
        if kind in ("checkbox", "multiselect"):
            if c:
                r, c = r + 1, 0
            if kind == "checkbox":
                row = QWidget()
                h = QHBoxLayout(row)
                h.setContentsMargins(0, 0, 0, 0)
                h.setSpacing(8)
                label.setStyleSheet(f"color: {C['text']}; font-size: 15px; font-weight: 600; background: transparent;")
                label.setCursor(Qt.PointingHandCursor)
                label.mousePressEvent = lambda _e, w=widget: w.isEnabled() and w.toggle()
                h.addWidget(label, 1)
                h.addWidget(widget, 0, Qt.AlignRight | Qt.AlignVCenter)
                grid.addWidget(row, r, 0, 1, 2)
            else:
                box = QWidget()
                v = QVBoxLayout(box)
                v.setContentsMargins(0, 0, 0, 0)
                v.setSpacing(6)
                v.addWidget(label)
                v.addWidget(widget)
                grid.addWidget(box, r, 0, 1, 2)
            r += 1
        else:
            cell = QWidget()
            v = QVBoxLayout(cell)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(5)
            v.addWidget(label)
            v.addWidget(widget)
            v.addStretch(1)
            grid.addWidget(cell, r, c)
            c += 1
            if c == 2:
                r, c = r + 1, 0
        self._cy_grid_pos = [r, c]

    def _build_right_panel(self):
        panel = QVBoxLayout()
        panel.setSpacing(12)
        if CYBER:
            self._hud_widget = QWidget()
            self._hud_widget.setStyleSheet("background: transparent;")
            self._hud_widget.setLayout(self._build_hud())
            self._hud_widget.layout().setContentsMargins(0, 0, 0, 0)
            panel.addWidget(self._hud_widget)

        # Follow: keep the console scrolled to the newest line (off = it stays where you scrolled to)
        self.follow_btn = QPushButton("Follow")
        self.follow_btn.setCheckable(True)
        self.follow_btn.setChecked(True)
        self.follow_btn.setCursor(Qt.PointingHandCursor)
        self.follow_btn.setToolTip("Keep the console scrolled to the newest line")
        self.follow_btn.toggled.connect(self._on_follow_toggled)

        term_card = QFrame()
        term_card.setObjectName("termCard")
        term_card.setStyleSheet(_card_style("termCard", C["term_bg"]))
        term_lay = QVBoxLayout(term_card)
        term_lay.setContentsMargins(1, 8, 1, 1)
        term_lay.setSpacing(0)
        term_head = QHBoxLayout()
        term_head.setContentsMargins(14, 0, 8, 4)
        if CYBER:  # TERMINAL // FARMER with a status light; Follow / Copy log / Clear as square outline buttons
            term_lay.setContentsMargins(1, 1, 1, 1)
            term_head.setContentsMargins(14, 8, 10, 8)
            term_head.setSpacing(8)
            self._term_light = QLabel()
            self._term_light.setFixedSize(8, 8)
            term_head.addWidget(self._term_light)
            term_title = QLabel(f"TERMINAL // {self.farmer['name'].upper()}")
            term_title.setStyleSheet(
                f"font-family: {HEAD_FONT}; font-size: 13px; font-weight: 700; letter-spacing: 3px;"
                f" color: {C['accent']}; background: transparent;"
            )
            term_head.addWidget(term_title)
            term_head.addStretch(1)
            _tb = (
                "QPushButton {{ background: transparent; border: 1px solid {b}; color: {t}; padding: 5px 12px;"
                " font-size: 13px; font-weight: 700; letter-spacing: 1px; border-radius: 0; }}"
                "QPushButton:hover {{ background: {soft}; color: {C_text}; }}"
                "QPushButton:checked {{ background: {soft}; border-color: {on}; color: {on}; }}"
                "QPushButton:pressed {{ background: {b}; color: #04121a; }}"
            )
            self.follow_btn.setStyleSheet(
                _tb.format(b=C["border2"], t=C["dim"], soft=C["accent_soft"], on=C["accent"], C_text=C["text"])
            )
            self.copy_log_btn.setStyleSheet(
                _tb.format(b=C["accent"], t=C["accent"], soft=C["accent_soft"], on=C["accent"], C_text=C["text"])
            )
            self.clear_btn.setStyleSheet(
                _tb.format(b=C["border2"], t=C["muted"], soft=C["panel3"], on=C["accent"], C_text=C["text"])
            )
            for b, t in ((self.follow_btn, "FOLLOW"), (self.copy_log_btn, "COPY LOG"), (self.clear_btn, "CLEAR")):
                b.setText(t)
            term_head.addWidget(self.follow_btn)
            term_head.addWidget(self.copy_log_btn)
            term_head.addWidget(self.clear_btn)
            sep = QFrame()
            sep.setFixedHeight(1)
            sep.setStyleSheet(f"background: {C['border']}; border: none;")
            term_lay.addLayout(term_head)
            term_lay.addWidget(sep)
            self._set_term_light()
        else:
            term_head.addWidget(_section_title("Console"))
            term_head.addStretch(1)
            self.clear_btn.setStyleSheet(
                f"QPushButton {{ background: transparent; border: none; color: {C['muted']}; padding: 3px 10px; font-size: 12px; }}"
                f"QPushButton:hover {{ color: {C['text']}; background: {C['panel3']}; border-radius: {_r(6)}px; }}"
                f"QPushButton:checked {{ color: {C['accent_light']}; }}"
            )
            self.copy_log_btn.setStyleSheet(self.clear_btn.styleSheet())
            self.follow_btn.setStyleSheet(self.clear_btn.styleSheet())
            term_head.addWidget(self.follow_btn)
            term_head.addWidget(self.copy_log_btn)
            term_head.addWidget(self.clear_btn)
            term_lay.addLayout(term_head)

        self.terminal = QTextEdit()
        self.terminal.setReadOnly(True)
        _term_font = QFont(TERM_FONT_FAMILY)
        _term_font.setPixelSize(13 if CYBER else 15)
        self.terminal.document().setDefaultFont(_term_font)
        self._default_fmt.setFont(_term_font)
        self.terminal.setStyleSheet(
            f"QTextEdit {{ background: {C['term_bg']}; color: {C['term_text']}; border: none; border-radius: {_r(12)}px;"
            f" padding: 2px 12px 10px 12px; font-family: {MONO_FONT}; font-size: {13 if CYBER else 15}px; }}"
        )
        # Keep the big welcome line vertically centered when the terminal is resized
        self._banner_block = None
        self.terminal.viewport().installEventFilter(self)
        term_lay.addWidget(self.terminal, 1)
        panel.addWidget(term_card, 1)
        panel.addWidget(self._build_session_progress())  # also the hourly Discord / phone status picture
        self._sp_reward_lbls = {}
        if self.farmer["name"] == "Demon Farmer":
            self._rewards_panel = self._build_rewards_panel()
            panel.addWidget(self._rewards_panel)
        return panel

    def _build_hud(self):
        """Cyber theme: UPTIME / WINS / LOSSES / 7DS RAM tiles with a bar, above the terminal."""
        row = QHBoxLayout()
        row.setSpacing(10)
        self._hud = {}
        tiles = (
            ("uptime", "UPTIME", C["accent"], "Time since Start (the bar fills every 12 hours)"),
            ("wins", "WINS", C["running"], "Won runs / total runs this session (bar = win rate)"),
            ("loss", "LOSSES", C["error"], "Lost runs this session (bar = loss rate)"),
            ("ram", "7DS RAM", C["warning"], "Memory used by the game (the bot restarts it above the limit in Settings)"),
        )
        for key, title, color, tip in tiles:
            tile = QFrame()
            tile.setObjectName(f"hud_{key}")
            tile.setStyleSheet(_card_style(f"hud_{key}"))
            tile.setToolTip(tip)
            v = QVBoxLayout(tile)
            v.setContentsMargins(14, 10, 14, 12)
            v.setSpacing(4)
            t = QLabel(title)
            t.setStyleSheet(f"color: {C['muted']}; font-size: 12px; font-weight: 700; letter-spacing: 3px;")
            val = QLabel("--")
            val.setStyleSheet(
                f"color: {color}; font-family: {HEAD_FONT}; font-size: 21px; font-weight: 800; letter-spacing: 1px;"
            )
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setFixedHeight(4)
            bar.setMaximum(100)
            bar.setValue(0)
            bar.setStyleSheet(
                f"QProgressBar {{ background: {C['panel3']}; border: none; border-radius: 0; }}"
                f"QProgressBar::chunk {{ background: {color}; border-radius: 0; }}"
            )
            v.addWidget(t)
            v.addWidget(val)
            v.addSpacing(2)
            v.addWidget(bar)
            row.addWidget(tile, 1)
            self._hud[key] = (val, bar, color)
        poller = _game_ram_poller()
        poller.changed.connect(self._on_game_ram)
        self._on_game_ram(poller.gb, poller.limit)
        return row

    def _on_game_ram(self, gb: float, limit: float):
        hud = getattr(self, "_hud", None)
        if not hud:
            return
        val, bar, color = hud["ram"]
        if gb <= 0:
            val.setText("--")
            bar.setValue(0)
            return
        over = limit > 0 and gb > limit
        val.setText(f"{gb:.1f} GB")
        bar.setMaximum(max(1, int(round((limit if limit > 0 else max(gb, 1.0)) * 10))))
        bar.setValue(min(bar.maximum(), int(round(gb * 10))))
        shown = C["error"] if over else color
        val.setStyleSheet(
            f"color: {shown}; font-family: {HEAD_FONT}; font-size: 21px; font-weight: 800; letter-spacing: 1px;"
        )
        bar.setStyleSheet(
            f"QProgressBar {{ background: {C['panel3']}; border: none; border-radius: 0; }}"
            f"QProgressBar::chunk {{ background: {shown}; border-radius: 0; }}"
        )
        val.parentWidget().setToolTip(
            f"7DS is using {gb:.1f} GB" + (f" (restart above {limit:g} GB, Settings › Advanced)" if limit > 0 else "")
        )

    def _refresh_hud(self, snapshot, wins: int, losses: int):
        hud = getattr(self, "_hud", None)
        if not hud:
            return
        total = wins + losses
        val, bar, _c = hud["uptime"]
        val.setText(self._sp_uptime_lbl.text())
        bar.setMaximum(self._sp_uptime_bar.maximum())
        bar.setValue(self._sp_uptime_bar.value())
        val, bar, _c = hud["wins"]
        val.setText(f"{wins} / {total}" if total else "0")
        bar.setValue(int(wins / total * 100) if total else 0)
        val, bar, _c = hud["loss"]
        val.setText(str(losses))
        bar.setValue(int(losses / total * 100) if total else 0)

    def _set_term_light(self):
        light = getattr(self, "_term_light", None)
        if light is None:
            return
        if self.controller.is_running:
            color = C["warning"] if self.controller.is_paused else C["running"]
            light.setStyleSheet(f"background: {color}; border: none;")
        else:
            light.setStyleSheet(f"background: {C['dark']}; border: none;")

    def _on_follow_toggled(self, on: bool):
        if on:
            sb = self.terminal.verticalScrollBar()
            sb.setValue(sb.maximum())

    # Demon Farmer reward tiles: key, name, icon file in images/demons/reward_icons (the bot's own reward templates)
    _REWARD_TILES = (
        ("anvil", "Anvils", "anvil.png"),
        ("sa_fragments", "Super Awakening Fragments", "sa_fragments.png"),
        ("chaos_fragments", "Chaos Fragments", "chaos_fragments.png"),
        ("costume_box", "Costume Boxes", "costume_box.png"),
    )

    def _build_rewards_panel(self):
        """Icon + count tiles for this session's Demon rewards (logs/reward_session.json, written after every win)."""
        from pathlib import Path as _Path

        container = QFrame()
        container.setObjectName("rewardsCard")
        container.setStyleSheet(_card_style("rewardsCard"))
        lay = QVBoxLayout(container)
        lay.setContentsMargins(16, 12, 16, 14)
        lay.setSpacing(8)

        head = QHBoxLayout()
        title = _section_title("Demon rewards")
        self._reward_status_lbl = QLabel("Waiting for the first clear")
        self._reward_status_lbl.setStyleSheet(
            f"color: {C['muted']}; font-family: {MONO_FONT}; font-size: 12px; background: transparent; border: none;"
            if CYBER
            else f"color: {C['dim']}; font-size: 13px; background: transparent; border: none;"
        )
        head.addWidget(title)
        head.addStretch()
        head.addWidget(self._reward_status_lbl)
        lay.addLayout(head)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        icon_dir = _Path(__file__).resolve().parent / "images" / "demons" / "reward_icons"
        self._reward_tiles = {}
        _short = {"anvil": "ANVILS", "sa_fragments": "SA FRAGS", "chaos_fragments": "CHAOS FRAGS", "costume_box": "COSTUMES"}
        for i, (key, name, icon) in enumerate(self._REWARD_TILES):
            tile = QFrame()
            if CYBER:  # square tile: icon in a framed slot, count in Orbitron, short caption under it
                tile.setObjectName(f"reward_{key}")
                tile.setStyleSheet(
                    f"QFrame#reward_{key} {{ background: {C['panel2']}; border: 1px solid {C['border']}; border-radius: 0; }}"
                    f"QFrame#reward_{key}:hover {{ border-color: {C['accent']}; }}"
                    f"QFrame#reward_{key} QLabel {{ background: transparent; border: none; }}"
                )
            else:
                tile.setStyleSheet(f"background: {C['panel2']}; border: none; border-radius: {_r(8)}px;")
            tl = QHBoxLayout(tile)
            tl.setContentsMargins(*((6, 6, 12, 6) if CYBER else (6, 4, 10, 4)))
            tl.setSpacing(10 if CYBER else 8)
            pic = QLabel()
            pic.setFixedSize(*((40, 40) if CYBER else (34, 34)))
            pix = QPixmap(str(icon_dir / icon))
            if not pix.isNull():
                pic.setPixmap(pix.scaled(34, 34, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            if CYBER:
                pic.setAlignment(Qt.AlignCenter)
                pic.setStyleSheet(f"background: {C['panel']}; border: 1px solid {C['border2']};")
            else:
                pic.setStyleSheet("background: transparent; border: none;")
            val = QLabel("0")
            tl.addWidget(pic)
            if CYBER:
                val.setStyleSheet(
                    f"color: {C['accent']}; font-family: {HEAD_FONT}; font-size: 17px; font-weight: 800; letter-spacing: 1px;"
                )
                cap = QLabel(_short.get(key, name.upper()))
                cap.setStyleSheet(f"color: {C['muted']}; font-size: 11px; font-weight: 700; letter-spacing: 2px;")
                col = QVBoxLayout()
                col.setSpacing(0)
                col.addWidget(val)
                col.addWidget(cap)
                tl.addLayout(col)
            else:
                val.setStyleSheet(f"color: {C['text']}; font-size: 15px; font-weight: 700; background: transparent; border: none;")
                tl.addWidget(val)
            tl.addStretch()
            tile.setToolTip(name)
            grid.addWidget(tile, i // 4, i % 4)
            self._sp_reward_lbls[key] = val
            self._reward_tiles[key] = (tile, name)
        lay.addLayout(grid)
        return container

    def _status_pixmap(self) -> QPixmap:
        """The hourly Discord / phone status picture. Dark / Light: the Clears / Info card.
        Cyber: the HUD tiles, the stats strip and (Demon Farmer) the reward tiles stacked in one picture."""
        if not CYBER or getattr(self, "_hud_widget", None) is None:
            return self._session_panel.grab()
        parts = [self._hud_widget.grab(), self._session_panel.grab()]
        rewards = getattr(self, "_rewards_panel", None)
        if rewards is not None:
            parts.append(rewards.grab())
        pad, gap = 12, 10
        width = max(p.width() for p in parts) + pad * 2
        height = sum(p.height() for p in parts) + gap * (len(parts) - 1) + pad * 2
        out = QPixmap(width, height)
        out.fill(QColor(C["bg"]))
        painter = QPainter(out)
        y = pad
        for part in parts:
            painter.drawPixmap(pad, y, part)
            y += part.height() + gap
        painter.end()
        return out

    def _build_session_progress(self):
        """Widget shown below the terminal with session stats."""
        if CYBER:
            return self._build_cyber_strip()
        container = QFrame()
        container.setObjectName("statsCard")
        container.setStyleSheet(_card_style("statsCard"))
        outer = QHBoxLayout(container)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(0)

        def section_label(text):
            return _section_title(text)

        def make_row(parent_lay, key_text, value_text="--"):
            row = QHBoxLayout()
            row.setSpacing(4)
            key = QLabel(key_text)
            key.setStyleSheet(f"color: {C['dim']}; font-size: 13px; background: transparent; border: none;")
            val = QLabel(value_text)
            val.setStyleSheet(
                f"color: {C['text']}; font-size: 13px; font-weight: 600;" " background: transparent; border: none;"
            )
            val.setAlignment(Qt.AlignRight)
            row.addWidget(key)
            row.addStretch()
            row.addWidget(val)
            parent_lay.addLayout(row)
            return val

        def make_bar_metric(parent_lay, key_text, value_text="--", bar_max=100, bar_color=None):
            val = make_row(parent_lay, key_text, value_text)
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setFixedHeight(5)
            bar.setMaximum(bar_max)
            bar.setValue(0)
            chunk_color = bar_color or C["accent"]
            bar.setStyleSheet(
                f"QProgressBar {{ background: {C['panel3']}; border: none; border-radius: {_r(2)}px; }}"
                f"QProgressBar::chunk {{ background: {chunk_color}; border-radius: {_r(2)}px; }}"
            )
            parent_lay.addWidget(bar)
            parent_lay.addSpacing(4)
            return val, bar

        # Left — Clears
        left_lay = QVBoxLayout()
        left_lay.setSpacing(0)
        left_lay.setContentsMargins(0, 0, 20, 0)
        left_lay.addWidget(section_label("CLEARS"))
        left_lay.addSpacing(4)
        left_lay.addStretch()
        self._sp_clears_lbl, self._sp_clears_bar = make_bar_metric(
            left_lay, "Clears", "0", bar_max=100, bar_color=C["accent"]
        )
        left_lay.addStretch()
        # Demon Farmer rewards are shown as icon tiles in their own panel below (see _build_rewards_panel)
        self._sp_pots_lbl, self._sp_pots_bar = make_bar_metric(left_lay, "Stamina Pots", "0", bar_color="#f59e0b")
        left_lay.addStretch()
        self._sp_uptime_lbl, self._sp_uptime_bar = make_bar_metric(
            left_lay, "Uptime", "00:00:00", bar_max=_UPTIME_CYCLE_SECS, bar_color=C["blue"]
        )
        left_lay.addStretch()

        # Vertical separator
        vline = QFrame()
        vline.setFrameShape(QFrame.VLine)
        vline.setFixedWidth(1)
        vline.setStyleSheet(f"background: {C['border']}; border: none;")

        # Right — Info
        right_lay = QVBoxLayout()
        right_lay.setSpacing(2)
        right_lay.setContentsMargins(20, 0, 0, 0)
        right_lay.addWidget(section_label("INFO"))
        right_lay.addSpacing(4)
        self._sp_last_clear_lbl = make_row(right_lay, "Last clear", "--")
        self._sp_farming_lbl = make_row(right_lay, "Farming", self.farmer["name"])
        right_lay.addSpacing(4)
        self._sp_wins_lbl = make_row(right_lay, "Wins", "0")
        self._sp_wins_lbl.setStyleSheet(
            f"color: {C['running']}; font-size: 13px; font-weight: 600; background: transparent; border: none;"
        )
        self._sp_loss_lbl = make_row(right_lay, "Loss", "0")
        self._sp_loss_lbl.setStyleSheet(
            f"color: {C['error']}; font-size: 13px; font-weight: 600; background: transparent; border: none;"
        )
        self._sp_total_lbl = make_row(right_lay, "Total Runs", "0")
        self._sp_winrate_lbl, self._sp_winrate_bar = make_bar_metric(
            right_lay, "Win Rate", "0%", bar_max=100, bar_color="#10b981"
        )
        right_lay.addStretch()

        outer.addLayout(left_lay, 2)
        outer.addWidget(vline)
        outer.addLayout(right_lay, 1)
        self._session_panel = container
        return container

    def _build_cyber_strip(self):
        """Cyber theme: one compact row under the terminal (Clears / Pots / Last clear / Runs / Win rate).
        Uptime, wins and losses live in the HUD tiles; their labels exist here (hidden) so the refresh code
        and the HUD keep reading them as before."""
        container = QFrame()
        container.setObjectName("statsCard")
        container.setStyleSheet(_card_style("statsCard"))
        container.setFixedHeight(66)
        row = QHBoxLayout(container)
        row.setContentsMargins(16, 8, 16, 10)
        row.setSpacing(0)

        def cell(title, value, color=None, bar_color=None, bar_max=100, stretch=1):
            box = QVBoxLayout()
            box.setSpacing(3)
            box.setContentsMargins(0, 0, 0, 0)
            t = QLabel(title)
            t.setStyleSheet(f"color: {C['muted']}; font-size: 11px; font-weight: 700; letter-spacing: 3px;")
            v = QLabel(value)
            v.setStyleSheet(
                f"color: {color or C['text']}; font-family: {HEAD_FONT}; font-size: 15px; font-weight: 700; letter-spacing: 1px;"
            )
            box.addWidget(t)
            box.addWidget(v)
            bar = None
            if bar_color:
                bar = QProgressBar()
                bar.setTextVisible(False)
                bar.setFixedHeight(3)
                bar.setMaximum(bar_max)
                bar.setValue(0)
                bar.setStyleSheet(
                    f"QProgressBar {{ background: {C['panel3']}; border: none; border-radius: 0; }}"
                    f"QProgressBar::chunk {{ background: {bar_color}; border-radius: 0; }}"
                )
                box.addWidget(bar)
            else:  # same height as a bar so every column lines up
                ph = QWidget()
                ph.setFixedHeight(3)
                box.addWidget(ph)
            if row.count():
                sep = QFrame()
                sep.setFixedWidth(1)
                sep.setStyleSheet(f"background: {C['border']}; border: none;")
                row.addSpacing(16)
                row.addWidget(sep)
                row.addSpacing(16)
            row.addLayout(box, stretch)
            return v, bar

        self._sp_clears_lbl, self._sp_clears_bar = cell("CLEARS", "0", C["accent"], C["accent"], stretch=2)
        self._sp_pots_lbl, self._sp_pots_bar = cell("STAMINA POTS", "0", C["warning"], C["warning"], stretch=2)
        self._sp_last_clear_lbl, _ = cell("LAST CLEAR", "--")
        self._sp_total_lbl, _ = cell("RUNS", "0")
        self._sp_winrate_lbl, self._sp_winrate_bar = cell("WIN RATE", "0%", C["running"], C["running"], stretch=2)

        # kept for the refresh code / HUD / status picture, not shown in the strip
        self._sp_farming_lbl = QLabel(self.farmer["name"], container)
        self._sp_wins_lbl = QLabel("0", container)
        self._sp_loss_lbl = QLabel("0", container)
        self._sp_uptime_lbl = QLabel("00:00:00", container)
        self._sp_uptime_bar = QProgressBar(container)
        self._sp_uptime_bar.setMaximum(_UPTIME_CYCLE_SECS)
        for w in (self._sp_farming_lbl, self._sp_wins_lbl, self._sp_loss_lbl, self._sp_uptime_lbl, self._sp_uptime_bar):
            w.hide()
        self._session_panel = container
        return container

    def update_sa_chest_warning(self, chest_type):
        if self.sa_chest_warning_label is None:
            return

        normalized_type = (chest_type or "").strip().lower()

        if normalized_type == "silver":
            self.sa_chest_warning_label.setText(
                "Warning: Selecting silver minimum can take a long time.\n"
                "5% silver + 2% gold: ~15 retries per chest on average.\n"
                "Estimated ~12-13 minutes per chest."
            )
            self.sa_chest_warning_label.show()
            return

        if normalized_type == "gold":
            self.sa_chest_warning_label.setText(
                "Warning: Selecting gold minimum is extremely time-consuming.\n"
                "2% gold: ~50 retries per chest on average.\n"
                "Estimated ~40 minutes per chest."
            )
            self.sa_chest_warning_label.show()
            return

        self.sa_chest_warning_label.hide()

    def get_arg_values(self):
        values = {}
        for arg in self.farmer["args"]:
            widget = self.arg_widgets[arg["name"]]
            if arg["type"] == "dropdown":
                values[arg["name"]] = widget.currentText()
            elif arg["type"] == "checkbox":
                values[arg["name"]] = widget.isChecked()
            elif arg["type"] == "multiselect":
                values[arg["name"]] = [cb.property("value") for cb in widget._checkboxes if cb.isChecked()]
            else:
                values[arg["name"]] = widget.text()
        return values

    def _on_start_clicked(self):
        self.controller.start(self.get_arg_values())

    def _on_stop_clicked(self):
        self.controller.stop(go_home=True)

    def _on_pause_clicked(self):
        self.controller.toggle_pause()

    def _on_resize_clicked(self):
        self.controller.resize_window()

    def _on_clear_clicked(self):
        self.controller.clear_output()

    def _on_copy_log_clicked(self):
        """Put every line of the run on the clipboard (not only the last 1000 the console keeps)"""
        lines = getattr(self.controller, "full_log", None) or self.controller.output_lines
        QApplication.clipboard().setText("".join(lines))
        self.copy_log_btn.setText(f"COPIED {len(lines)}" if CYBER else f"Copied {len(lines)} lines")
        QTimer.singleShot(2000, lambda: self.copy_log_btn.setText("COPY LOG" if CYBER else "Copy log"))

    def _bind_arg_widget(self, arg, widget):
        name = arg["name"]
        if arg["type"] == "dropdown":
            widget.currentTextChanged.connect(lambda value, n=name: self.controller.set_arg_value(n, value))
        elif arg["type"] == "checkbox":
            widget.toggled.connect(lambda value, n=name: self.controller.set_arg_value(n, value))
        elif arg["type"] == "multiselect":
            for checkbox in widget._checkboxes:
                checkbox.toggled.connect(
                    lambda _checked, n=name, frame=widget: self.controller.set_arg_value(
                        n, [cb.property("value") for cb in frame._checkboxes if cb.isChecked()]
                    )
                )
                if name == "--demons-to-farm" and checkbox.property("value") == "indura_demon":
                    checkbox.toggled.connect(
                        lambda checked, cb=checkbox: checked and not getattr(self, "_syncing_arg_widgets", False)
                        and self._show_indura_meme(cb)
                    )
        else:
            widget.textChanged.connect(lambda value, n=name: self.controller.set_arg_value(n, value))

    def _show_indura_meme(self, anchor):
        """INDURA? - the confused-Travolta GIF plays in place of the terminal's banner picture for a few seconds
        when Indura is ticked, then the picture comes back."""
        del anchor
        from PyQt5.QtGui import QMovie

        path = os.path.join(_GUI_IMAGES_DIR, "indura.gif")
        if not os.path.isfile(path) or os.path.getsize(path) < 1024:  # missing, or a Git LFS placeholder
            return
        banner = getattr(self, "_banner_res", None)
        doc = self.terminal.document()
        if banner is None or doc.resource(QTextDocument.ImageResource, banner[0]) is None:
            return  # no banner picture in the terminal right now (cleared, or no picture file)
        self._stop_indura_meme()
        movie = QMovie(path, parent=self)
        if not movie.isValid():
            return
        url, picture = banner
        w, h = picture.width(), picture.height()

        def _frame(_n):
            frame = movie.currentImage()
            if frame.isNull():
                return
            frame = frame.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            canvas = QImage(w, h, QImage.Format_ARGB32)
            canvas.fill(QColor(C["term_bg"]))
            painter = QPainter(canvas)
            painter.drawImage((w - frame.width()) // 2, (h - frame.height()) // 2, frame)
            painter.end()
            doc.addResource(QTextDocument.ImageResource, url, canvas)
            doc.markContentsDirty(0, doc.characterCount())

        movie.frameChanged.connect(_frame)
        self._indura_movie = movie
        movie.start()
        QTimer.singleShot(4500, lambda: self._stop_indura_meme(movie))

    def _stop_indura_meme(self, movie=None):
        """Stop the INDURA? GIF (only `movie`, when given) and put the banner picture back."""
        current = getattr(self, "_indura_movie", None)
        if current is None or (movie is not None and movie is not current):
            return
        self._indura_movie = None
        current.stop()
        current.deleteLater()
        banner = getattr(self, "_banner_res", None)
        doc = self.terminal.document()
        if banner is not None and doc.resource(QTextDocument.ImageResource, banner[0]) is not None:
            doc.addResource(QTextDocument.ImageResource, banner[0], banner[1])
            doc.markContentsDirty(0, doc.characterCount())

    def _sync_arg_widgets(self, values):
        self._syncing_arg_widgets = True
        try:
            for arg in self.farmer["args"]:
                name = arg["name"]
                widget = self.arg_widgets.get(name)
                if widget is None:
                    continue
                value = values.get(name)
                if arg["type"] == "dropdown":
                    widget.blockSignals(True)
                    widget.setCurrentText("" if value is None else str(value))
                    widget.blockSignals(False)
                elif arg["type"] == "checkbox":
                    widget.blockSignals(True)
                    widget.setChecked(bool(value))
                    widget.blockSignals(False)
                elif arg["type"] == "multiselect":
                    selected = set(value or [])
                    for checkbox in widget._checkboxes:
                        checkbox.blockSignals(True)
                        checkbox.setChecked(checkbox.property("value") in selected)
                        checkbox.blockSignals(False)
                else:
                    widget.blockSignals(True)
                    widget.setText("" if value is None else str(value))
                    widget.blockSignals(False)
        finally:
            self._syncing_arg_widgets = False
        if self.farmer["name"] == "SA Coin Dungeon Farmer" and "--min-chest-type" in self.arg_widgets:
            self.update_sa_chest_warning(self.arg_widgets["--min-chest-type"].currentText())
        self._refresh_whale_mode()

    def _append_terminal_centered(self, text):
        """Insert text centered in the terminal (used for the initial welcome message)."""
        cursor = self.terminal.textCursor()
        cursor.movePosition(QTextCursor.End)
        block_fmt = QTextBlockFormat()
        block_fmt.setAlignment(Qt.AlignCenter)
        first = True
        for line in text.splitlines():
            if first:
                cursor.setBlockFormat(block_fmt)
                first = False
            else:
                cursor.insertBlock(block_fmt)
            fmt = self._default_fmt
            if line.strip() == FREE_SOFTWARE_BIG_LINE:
                fmt = QTextCharFormat(self._default_fmt)
                big_font = QFont(fmt.font())
                big_font.setPixelSize(_BANNER_PX)
                big_font.setBold(True)
                if CYBER:  # neon headline: Orbitron, the last word in magenta (like AUTO//FARMERS)
                    big_font.setFamily("Orbitron")
                    big_font.setLetterSpacing(QFont.AbsoluteSpacing, 4)
                    fmt.setForeground(QColor(C["accent"]))
                fmt.setFont(big_font)
                self._banner_block = cursor.block()
            if CYBER and fmt is not self._default_fmt and " " in line.strip():
                head, last = line.strip().rsplit(" ", 1)
                cursor.insertText(head.upper() + " ", fmt)
                tail_fmt = QTextCharFormat(fmt)
                tail_fmt.setForeground(QColor(C["magenta"]))
                cursor.insertText(last.upper(), tail_fmt)
            elif CYBER and fmt is not self._default_fmt:
                cursor.insertText(line.strip().upper(), fmt)
            else:
                cursor.insertText(line.strip(), fmt)
            if line.strip() == FREE_SOFTWARE_BIG_LINE:
                self._insert_banner_image(cursor, block_fmt)
        self.terminal.setTextCursor(cursor)
        self._center_banner()

    def _banner_image_height(self) -> int:
        """Height the banner picture is shown at (0 when the picture file is missing)."""
        image_path = os.path.join(_GUI_IMAGES_DIR, FREE_SOFTWARE_IMAGE)
        return FREE_SOFTWARE_IMAGE_HEIGHT_PX if os.path.isfile(image_path) else 0

    def _insert_banner_image(self, cursor, block_fmt):
        """Insert the banner picture on its own centered line, under the big line."""
        image_path = os.path.join(_GUI_IMAGES_DIR, FREE_SOFTWARE_IMAGE)
        image = QImage(image_path) if os.path.isfile(image_path) else QImage()
        if image.isNull():
            return
        image = image.scaledToHeight(FREE_SOFTWARE_IMAGE_HEIGHT_PX, Qt.SmoothTransformation)
        resource_url = QUrl("banner://" + FREE_SOFTWARE_IMAGE)
        self.terminal.document().addResource(QTextDocument.ImageResource, resource_url, image)
        image_fmt = QTextImageFormat()
        image_fmt.setName(resource_url.toString())
        image_fmt.setWidth(image.width())
        image_fmt.setHeight(image.height())
        cursor.insertBlock(block_fmt)
        cursor.insertImage(image_fmt)
        self._banner_res = (resource_url, image)  # the INDURA? GIF plays in this picture's place for a moment

    def _center_banner(self):
        """Push the big welcome line down so it sits in the vertical middle of the terminal."""
        block = getattr(self, "_banner_block", None)
        if block is None or not block.isValid():
            return
        if self.terminal.document().blockCount() > 4:
            # Farmer output came in after the welcome line: stop centering, so we never fight the log's scrolling
            self._banner_block = None
            return
        viewport_height = self.terminal.viewport().height()
        line_height = int(_BANNER_PX * 1.4) + self._banner_image_height()
        doc_margin = int(self.terminal.document().documentMargin())
        top_margin = max(0, (viewport_height - line_height) // 2 - doc_margin)
        block_fmt = block.blockFormat()
        if int(block_fmt.topMargin()) == top_margin:
            return
        block_fmt.setTopMargin(top_margin)
        QTextCursor(block).setBlockFormat(block_fmt)
        self.terminal.verticalScrollBar().setValue(0)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize and obj is self.terminal.viewport():
            self._center_banner()
        return super().eventFilter(obj, event)

    def append_terminal(self, text):
        self._render_lines(text.splitlines(True))

    def _auto_line_color(self, line):
        """Return a QColor for the line based on keyword rules, or None for default."""
        for pattern, hex_color in self._LINE_COLOR_RULES:
            if pattern.search(line):
                return QColor(hex_color)
        return None

    def _render_lines(self, lines):
        """Render the given lines at the end of the terminal widget."""
        follow_btn = getattr(self, "follow_btn", None)
        follow = follow_btn is None or follow_btn.isChecked()
        scroll_bar = self.terminal.verticalScrollBar()
        keep_pos = scroll_bar.value()
        # Follow off: write with a cursor of our own, so the view (and any selection) stays where it is
        cursor = self.terminal.textCursor() if follow else QTextCursor(self.terminal.document())
        cursor.movePosition(QTextCursor.End)

        block_fmt = QTextBlockFormat()
        block_fmt.setBottomMargin(1)

        # Join first so multi-line <color=...> tags are parsed correctly
        full_text = "".join(lines)

        for segment_text, segment_color in self._parse_color_segments(full_text):
            sub_lines = segment_text.split("\n")
            for i, sub_line in enumerate(sub_lines):
                fmt = QTextCharFormat(self._default_fmt)
                if segment_color is not None:
                    fmt.setForeground(segment_color)
                else:
                    auto_color = self._auto_line_color(sub_line)
                    if auto_color is not None:
                        fmt.setForeground(auto_color)
                cursor.insertText(sub_line, fmt)
                if i < len(sub_lines) - 1:
                    cursor.insertBlock(block_fmt)

        if follow:
            self.terminal.setTextCursor(cursor)
            self.terminal.ensureCursorVisible()
        else:
            scroll_bar.setValue(keep_pos)

    def _parse_color_segments(self, text):
        """Parse <color=...>...</color> tags into (text, QColor|None) segments."""
        if "<color=" not in text.lower():
            return [(text, None)]

        segments = []
        cursor = 0

        for match in self._COLOR_TAG_RE.finditer(text):
            start, end = match.span()
            if start > cursor:
                segments.append((text[cursor:start], None))

            color_value = match.group(1).strip()
            colored_text = match.group(2)
            color = QColor(color_value)
            if not color.isValid():
                color = None

            segments.append((colored_text, color))
            cursor = end

        if cursor < len(text):
            segments.append((text[cursor:], None))

        return segments

    def _on_output_reset(self):
        self._banner_block = None
        self.terminal.clear()
        if self.controller.output_lines:
            self._render_lines(self.controller.output_lines)

    def _on_running_changed(self, running: bool, pid: int):
        del pid
        self.start_btn.setEnabled(not running)
        self.stop_btn.setEnabled(running)
        self.pause_btn.setEnabled(running)
        if not running:
            self.pause_btn.setText("❚❚  Pause")
        self._set_term_light()

    def _on_paused_changed(self, paused: bool):
        self.pause_btn.setText("▶  Resume" if paused else "❚❚  Pause")
        self._set_term_light()

    def _refresh_reward_totals(self):
        """Update the reward rows under Clears (Demon Farmer). The totals file is only re-read when it changed."""
        if not getattr(self, "_sp_reward_lbls", None):
            return
        try:
            import json as _json
            from pathlib import Path as _Path

            tf = _Path(__file__).resolve().parent / "logs" / "reward_session.json"
            mtime = tf.stat().st_mtime if tf.is_file() else None
            if mtime == getattr(self, "_reward_totals_mtime", "unset"):
                return
            self._reward_totals_mtime = mtime
            totals = _json.loads(tf.read_text(encoding="utf-8")) if mtime is not None else {}
            for key, lbl in self._sp_reward_lbls.items():
                lbl.setText(str(int(totals.get(key, 0))))
            wins = int(totals.get("wins_read", 0))
            if getattr(self, "_reward_status_lbl", None) is not None:
                self._reward_status_lbl.setText(
                    "Waiting for the first clear" if not wins else f"{wins} win{'s' if wins != 1 else ''} read this session"
                )
            af = _Path(__file__).resolve().parent / "logs" / "reward_totals.json"
            all_time = _json.loads(af.read_text(encoding="utf-8")) if af.is_file() else {}
            for key, (tile, name) in getattr(self, "_reward_tiles", {}).items():
                tile.setToolTip(f"{name}\nThis session: {int(totals.get(key, 0))}\nAll time: {int(all_time.get(key, 0))}")
        except Exception:
            pass

    def _refresh_session_progress(self):
        snapshot = self.controller.get_status_snapshot()
        self._refresh_reward_totals()
        self._sp_clears_lbl.setText(str(snapshot.session_clears))
        self._sp_farming_lbl.setText(self.farmer["name"])
        if snapshot.last_clear_time is None:
            self._sp_last_clear_lbl.setText("--")
        else:
            self._sp_last_clear_lbl.setText(snapshot.last_clear_time.strftime("%H:%M:%S"))

        if snapshot.session_start_time is None:
            self._sp_uptime_lbl.setText("00:00:00")
            self._sp_uptime_bar.setMaximum(_UPTIME_CYCLE_SECS)
            self._sp_uptime_bar.setValue(0)
        else:
            elapsed = int(time.monotonic() - snapshot.session_start_time)
            h, rem = divmod(elapsed, 3600)
            m, s = divmod(rem, 60)
            self._sp_uptime_lbl.setText(f"{h:02d}:{m:02d}:{s:02d}")
            self._sp_uptime_bar.setMaximum(_UPTIME_CYCLE_SECS)
            self._sp_uptime_bar.setValue(elapsed % _UPTIME_CYCLE_SECS)

        if snapshot.session_max_clears is not None:
            self._sp_clears_bar.setMaximum(snapshot.session_max_clears)
            self._sp_clears_bar.setValue(min(snapshot.session_clears, snapshot.session_max_clears))
        elif snapshot.is_running:
            self._sp_clears_bar.setMaximum(0)
            self._sp_clears_bar.setValue(0)
        else:
            self._sp_clears_bar.setMaximum(100)
            self._sp_clears_bar.setValue(0)

        # Wins / Loss / Total / Win Rate
        wins = snapshot.session_wins
        losses = snapshot.session_losses
        total = wins + losses
        rate = int(wins / total * 100) if total > 0 else 0
        self._sp_wins_lbl.setText(str(wins))
        self._sp_loss_lbl.setText(str(losses))
        self._sp_total_lbl.setText(str(total))
        self._sp_winrate_lbl.setText(f"{rate}%")
        self._sp_winrate_bar.setValue(rate)
        self._refresh_hud(snapshot, wins, losses)

        # Stamina Pots
        pots = snapshot.session_pots
        self._sp_pots_lbl.setText(str(pots))
        max_pots_raw = self.controller.get_arg_values().get("max_stamina_pots")
        try:
            max_pots = int(float(str(max_pots_raw)))
            self._sp_pots_bar.setMaximum(max_pots)
            self._sp_pots_bar.setValue(min(pots, max_pots))
        except (TypeError, ValueError):
            self._sp_pots_bar.setMaximum(max(pots, 1))
            self._sp_pots_bar.setValue(pots)

    def _on_status_snapshot_changed(self, _snapshot):
        if not self._syncing_arg_widgets:
            self._refresh_session_progress()

    def _sync_from_controller(self):
        self._sync_arg_widgets(self.controller.get_arg_values())
        self._on_output_reset()
        if not self.controller.output_lines and self.controller.process is None:
            self._append_terminal_centered(FREE_SOFTWARE_MESSAGE)
        self._on_running_changed(self.controller.is_running, self.controller.process_id)
        self._on_paused_changed(self.controller.is_paused)
        self._refresh_session_progress()

    def load_farmer_image(self, image_filename=None):
        """Load and display a farmer image into self.image_label."""
        if image_filename is None:
            image_filename = FARMER_IMAGES.get(self.farmer["name"])
        if image_filename is None:
            return

        image_path = os.path.join(_GUI_IMAGES_DIR, image_filename)
        if os.path.exists(image_path):
            pixmap = QPixmap(image_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(*self.image_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.image_label.setPixmap(scaled if CYBER else _rounded_all(scaled, 12))
                self.image_label.setStyleSheet("border: none; background: transparent;")
            else:
                self.image_label.setText(f"Failed to load image:\n{image_filename}")
        else:
            self.image_label.setText(f"Image not found:\n{image_filename}")

    def _refresh_whale_mode(self):
        """Update image and requirements when whale-mode checkbox changes."""
        farmer_name = self.farmer["name"]

        # Rotation farmers: only show the teams for the ticked beasts and the picked Dogs team
        rotation_text = build_rotation_requirements(farmer_name, self.controller.get_arg_values())
        if rotation_text is not None:
            if self.req_label is not None:
                self.req_label.setText(rotation_text)
                self.req_label.adjustSize()
            return

        # Demon King: the requirements follow the picked difficulty (and the Chaos team)
        if farmer_name == "Demon King Farmer":
            diff_widget = self.arg_widgets.get("--dk-diff")
            team_widget = self.arg_widgets.get("--dk-team")
            diff = diff_widget.currentText() if diff_widget is not None else "hard"
            if diff == "chaos":
                team = team_widget.currentText() if team_widget is not None else "ellie"
                key = f"Demon King Farmer chaos {team}"
            elif diff == "hell":
                key = "Demon King Farmer hell"
            else:
                key = "Demon King Farmer"
            if self.req_label is not None:
                self.req_label.setText(REQUIREMENTS.get(key, ""))
                self.req_label.adjustSize()
            return

        # Rat Farmer, Supreme Deity: the requirements follow the picked team
        team_keys = TEAM_REQUIREMENTS.get(farmer_name)
        if team_keys is not None:
            team_widget = self.arg_widgets.get("--team")
            team = team_widget.currentText() if team_widget is not None else ""
            key = team_keys.get(team, next(iter(team_keys.values())))
            if self.req_label is not None:
                self.req_label.setText(REQUIREMENTS.get(key, ""))
                self.req_label.adjustSize()
            if farmer_name in TEAM_IMAGES:
                self.load_farmer_image(TEAM_IMAGES[farmer_name].get(team) or FARMER_IMAGES.get(farmer_name))
            return

        if farmer_name not in WHALE_MODE_CONFIG:
            return

        whale_enabled = "--whale" in self.arg_widgets and self.arg_widgets["--whale"].isChecked()
        requirements_key, image_filename = get_farmer_display_content(farmer_name, whale_enabled)

        # Dogs Floor 4 with the Freyja team picked (whale mode has its own team, so it wins)
        team_widget = self.arg_widgets.get("--team")
        if farmer_name == "Dogs Floor 4" and not whale_enabled and team_widget is not None:
            if team_widget.currentText() == "freyja":
                requirements_key = "Dogs Floor 4 Freyja"

        if self.req_label is not None:
            self.req_label.setText(REQUIREMENTS.get(requirements_key, ""))
            self.req_label.adjustSize()

        self.load_farmer_image(image_filename)


# Tile Widget
def _rounded_pixmap(pixmap: QPixmap, radius: int) -> QPixmap:
    """Return a copy of pixmap with only the top corners rounded."""
    w, h = pixmap.width(), pixmap.height()
    image = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.moveTo(radius, 0)
    path.lineTo(w - radius, 0)
    path.quadTo(w, 0, w, radius)  # top-right
    path.lineTo(w, h)
    path.lineTo(0, h)
    path.lineTo(0, radius)
    path.quadTo(0, 0, radius, 0)  # top-left
    path.closeSubpath()
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, pixmap)
    painter.end()
    return QPixmap.fromImage(image)


def _rounded_all(pixmap: QPixmap, radius: int) -> QPixmap:
    """Return a copy of pixmap with all four corners rounded."""
    image = QImage(pixmap.width(), pixmap.height(), QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, pixmap.width(), pixmap.height(), radius, radius)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, pixmap)
    painter.end()
    return QPixmap.fromImage(image)


def _card_style(name: str, bg: str | None = None) -> str:
    """Rounded card look for a QFrame with the given objectName (children are not affected)."""
    if CYBER:
        return _cyber.card_style(C, name, bg)
    return (
        f"QFrame#{name} {{ background: {bg or C['panel']}; border: 1px solid {C['border']}; border-radius: 12px; }}"
        f" QFrame#{name} QLabel {{ background: transparent; border: none; }}"
    )


def _section_title(text: str) -> QLabel:
    lbl = QLabel(text.upper())
    if CYBER:
        lbl.setStyleSheet(
            f"font-family: {HEAD_FONT}; font-size: 11px; font-weight: 700; color: {C['accent']}; letter-spacing: 3px;"
            " background: transparent; border: none;"
        )
        return lbl
    lbl.setStyleSheet(
        f"font-size: 11px; font-weight: 700; color: {C['muted']}; letter-spacing: 1.5px;"
        " background: transparent; border: none;"
    )
    return lbl


def _gt(text: str) -> str:
    """Group box title: upper case in the cyber theme."""
    return text.upper() if CYBER else text


def _cyber_page_head(kicker: str, title: str, sub: str = "") -> QWidget:
    """Cyber theme page header: small kicker line, Orbitron title with a magenta last word, muted sub line."""
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 6)
    lay.setSpacing(2)
    k = QLabel(kicker)
    k.setStyleSheet(f"color: {C['muted']}; font-family: {MONO_FONT}; font-size: 12px; letter-spacing: 2px;")
    head, _, last = title.rpartition(" ")
    t = QLabel(
        f"<span style='color:{C['accent']}'>{head} </span><span style='color:{C['magenta']}'>{last}</span>"
        if head
        else f"<span style='color:{C['accent']}'>{title}</span>"
    )
    t.setStyleSheet(f"font-family: {HEAD_FONT}; font-size: 24px; font-weight: 800; letter-spacing: 3px;")
    lay.addWidget(k)
    lay.addWidget(t)
    if sub:
        d = QLabel(sub)
        d.setWordWrap(True)
        d.setStyleSheet(f"color: {C['dim']}; font-size: 15px;")
        lay.addWidget(d)
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background: {C['border2']}; border: none;")
    lay.addSpacing(8)
    lay.addWidget(line)
    return box


def _status_color(ok: bool) -> str:
    if CYBER:
        return C["running"] if ok else C["error"]
    return "#10b981" if ok else "#ef4444"


class FarmerTile(QFrame):
    clicked = pyqtSignal(str)

    _TILE_W = 212
    _IMG_H = 119  # 16:9

    def __init__(self, farmer, parent=None):
        super().__init__(parent)
        self.farmer_name = farmer["name"]
        self.setFixedWidth(self._TILE_W)
        self.setCursor(Qt.PointingHandCursor)
        self._set_style(running=False)
        self._init_ui(farmer)

    def _set_style(self, running: bool):
        border = C["running"] if running else C["border"]
        hover_border = C["running"] if running else C["accent"]
        if CYBER:  # square tile; a neon edge on hover, green when running
            self.setStyleSheet(
                f"FarmerTile {{ background: {C['tile_bg']}; border: 1px solid {border}; border-radius: 0; }}"
                f"FarmerTile:hover {{ border-color: {hover_border}; background: {C['tile_hover']}; }}"
            )
            return
        self.setStyleSheet(
            f"""
            FarmerTile {{
                background: {C['tile_bg']};
                border: 1px solid {border};
                border-radius: {_r(14)}px;
            }}
            FarmerTile:hover {{
                border-color: {hover_border};
                background: {C['tile_hover']};
            }}
        """
        )

    def _init_ui(self, farmer):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Image wrapper
        img_wrapper = QWidget()
        img_wrapper.setFixedHeight(self._IMG_H)
        img_wrapper.setStyleSheet(f"background: {C['panel2']}; border-top-left-radius: {_r(13)}px; border-top-right-radius: {_r(13)}px;")
        img_wr_lay = QVBoxLayout(img_wrapper)
        img_wr_lay.setContentsMargins(0, 0, 0, 0)

        _img_w = self._TILE_W - 2  # tile border is 1px on each side
        self.img_label = QLabel()
        self.img_label.setAlignment(Qt.AlignCenter)
        self.img_label.setFixedSize(_img_w, self._IMG_H)
        self.img_label.setStyleSheet("background: transparent;")
        img_wr_lay.addWidget(self.img_label, 0, Qt.AlignCenter)
        layout.addWidget(img_wrapper)

        # Load image
        image_filename = FARMER_IMAGES.get(farmer["name"])
        if image_filename:
            image_path = os.path.join(_GUI_IMAGES_DIR, image_filename)
            if os.path.exists(image_path):
                pixmap = QPixmap(image_path)
                if not pixmap.isNull():
                    scaled = pixmap.scaled(_img_w, self._IMG_H, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                    x = max(0, (scaled.width() - _img_w) // 2)
                    y = max(0, (scaled.height() - self._IMG_H) // 2)
                    cropped = scaled.copy(x, y, _img_w, self._IMG_H)
                    self.img_label.setPixmap(cropped if CYBER else _rounded_pixmap(cropped, 13))
        if CYBER:
            if self.img_label.pixmap() is None or self.img_label.pixmap().isNull():
                self.img_label.setText("// NO SIGNAL")
                self.img_label.setStyleSheet(
                    f"background: transparent; color: {C['dark']}; font-family: {MONO_FONT}; font-size: 12px; letter-spacing: 2px;"
                )
            img_wrapper.setStyleSheet(f"background: {C['panel2']}; border: none; border-bottom: 1px solid {C['border2']};")

        # Body
        body = QWidget()
        body.setStyleSheet("background: transparent;")
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(12, 12, 12, 12)
        body_lay.setSpacing(4)

        name_label = QLabel(farmer["name"].upper() if CYBER else farmer["name"])
        name_label.setStyleSheet(
            f"font-family: {HEAD_FONT}; font-size: 11px; font-weight: 700; letter-spacing: 2px; color: {C['text']}; background: transparent;"
            if CYBER
            else f"font-size: 14px; font-weight: 600; color: {C['text']}; background: transparent;"
        )
        name_label.setWordWrap(True)
        name_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        body_lay.addWidget(name_label)

        status_row = QHBoxLayout()
        status_row.setSpacing(4)
        status_row.setContentsMargins(0, 0, 0, 0)
        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("color: #252535; font-size: 8px;")
        self.status_dot.hide()
        self.status_text = QLabel("")
        self.status_text.setStyleSheet(f"font-size: 11px; color: {C['muted']}; background: transparent;")
        self.status_text.setText("Idle")
        if CYBER:
            self.set_running(False)
        status_row.addWidget(self.status_dot)
        status_row.addWidget(self.status_text)
        status_row.addStretch(1)
        body_lay.addLayout(status_row)

        layout.addWidget(body)

    def set_running(self, running: bool):
        self._set_style(running)
        if CYBER:  # ● RUNNING / ● IDLE, letter-spaced
            color = C["running"] if running else C["dark"]
            self.status_dot.setStyleSheet(f"color: {color}; font-size: 9px; background: transparent;")
            self.status_dot.show()
            self.status_text.setStyleSheet(
                f"font-size: 11px; font-weight: 700; letter-spacing: 2px; color: {C['running'] if running else C['muted']};"
                " background: transparent;"
            )
            self.status_text.setText("RUNNING" if running else "IDLE")
            return
        if running:
            self.status_dot.setStyleSheet(f"color: {C['running']}; font-size: 9px; background: transparent;")
            self.status_dot.show()
            self.status_text.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {C['running']}; background: transparent;")
            self.status_text.setText("Running")
        else:
            self.status_dot.hide()
            self.status_text.setStyleSheet(f"font-size: 11px; color: {C['muted']}; background: transparent;")
            self.status_text.setText("Idle")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.farmer_name)
        super().mousePressEvent(event)


# Grid View


# ── Sidebar / grid sections ──
FARMER_GROUPS = [
    (
        "Demonic Beasts",
        ["Bird Farmer", "Deer Farmer", "Dogs Farmer", "Snake Farmer", "Rat Farmer", "Surtr Farmer", "Demonic Beast Rotation"],
    ),
    ("Floor 4", ["Bird Floor 4", "Deer Floor 4", "Dogs Floor 4", "Floor 4 Rotation"]),
]
_SIDEBAR_FILE = os.path.join(_CONFIG_DIR, "sidebar.json")
_DEFAULT_FAVORITES = ["Demonic Beast Rotation"]


def grouped_farmers(farmers) -> list[tuple[str, list[dict]]]:
    """FARMERS split into FARMER_GROUPS; anything not listed lands in "Other"."""
    by_name = {f["name"]: f for f in farmers}
    used, out = set(), []
    for title, names in FARMER_GROUPS:
        members = [by_name[n] for n in names if n in by_name]
        used.update(f["name"] for f in members)
        out.append((title, members))
    rest = [f for f in farmers if f["name"] not in used]
    if rest:
        for i, (title, members) in enumerate(out):
            if title == "Other":
                out[i] = (title, members + rest)
                break
        else:
            out.append(("Other", rest))
    return [(t, m) for t, m in out if m]


def load_sidebar_prefs() -> dict:
    try:
        with open(_SIDEBAR_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            data.setdefault("favorites", list(_DEFAULT_FAVORITES))
            data.setdefault("collapsed", [])
            return data
    except Exception:
        pass
    return {"favorites": list(_DEFAULT_FAVORITES), "collapsed": []}


def save_sidebar_prefs(prefs: dict) -> None:
    try:
        with open(_SIDEBAR_FILE, "w", encoding="utf-8") as fh:
            json.dump(prefs, fh, indent=2)
    except Exception:
        pass


class GridView(QWidget):
    farmer_selected = pyqtSignal(str)

    _COLS = 5

    def __init__(self, farmers, parent=None):
        super().__init__(parent)
        self._tiles: dict = {}
        self._init_ui(farmers)

    def _init_ui(self, farmers):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(f"QScrollArea {{ border: none; background: {C['surface']}; }}")
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        # Build rows of tiles, each row centered with stretches
        container = QWidget()
        container.setStyleSheet(f"background: {C['surface']};")
        v_lay = QVBoxLayout(container)
        v_lay.setContentsMargins(0, 20, 0, 28)
        v_lay.setSpacing(12)

        self._section_labels: list = []  # (label, [farmer names])
        prefs = load_sidebar_prefs()
        by_name = {f["name"]: f for f in farmers}
        favorites = [by_name[n] for n in prefs.get("favorites", []) if n in by_name]
        sections = ([("★  Favorites", favorites)] if favorites else []) + grouped_farmers(farmers)
        for title, members in sections:
            header = QLabel(title.upper())
            header.setStyleSheet(
                f"color: {C['accent']}; font-family: {HEAD_FONT}; font-size: 11px; font-weight: 700; letter-spacing: 3px;"
                f" padding: 14px 0 4px 0; margin: 0 32px; border-bottom: 1px solid {C['border']};"
                if CYBER
                else f"color: {C['muted']}; font-size: 11px; font-weight: 700; letter-spacing: 1.5px; padding: 14px 0 0 32px;"
            )
            v_lay.addWidget(header)
            self._section_labels.append((header, [f["name"] for f in members]))
            rows = [members[i : i + self._COLS] for i in range(0, len(members), self._COLS)]
            for row_farmers in rows:
                row = QHBoxLayout()
                row.setSpacing(12)
                row.addStretch(1)
                for farmer in row_farmers:
                    tile = FarmerTile(farmer)
                    tile.clicked.connect(self.farmer_selected)
                    self._tiles.setdefault(farmer["name"], []).append(tile)
                    row.addWidget(tile)
                row.addStretch(1)
                v_lay.addLayout(row)

        v_lay.addStretch(1)

        scroll.setWidget(container)
        outer.addWidget(scroll)

    def filter(self, text: str):
        lower = text.strip().lower()
        for name, tiles in self._tiles.items():
            for tile in tiles:
                tile.setVisible(not lower or lower in name.lower())
        for header, names in self._section_labels:
            header.setVisible(not lower or any(lower in n.lower() for n in names))

    def set_running(self, farmer_name: str, running: bool):
        for tile in self._tiles.get(farmer_name, []):
            tile.set_running(running)


# Detail View


class DetailView(QWidget):
    """Wraps a FarmerTab with the detail bar (← Back + name + running status)."""

    def __init__(self, farmer, controller, back_callback, parent=None):
        super().__init__(parent)
        self.controller = controller

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── Detail bar ──
        detail_bar = QWidget()
        detail_bar.setFixedHeight(48)
        detail_bar.setObjectName("detailBar")
        detail_bar.setStyleSheet(f"QWidget#detailBar {{ background: {C['surface']}; border-bottom: 1px solid {C['border']}; }}")
        bar_lay = QHBoxLayout(detail_bar)
        bar_lay.setContentsMargins(16, 0, 20, 0)
        bar_lay.setSpacing(12)

        back_btn = QPushButton("←  Back")
        back_btn.setCursor(Qt.PointingHandCursor)
        back_btn.setStyleSheet(_BTN_BACK_STYLE)
        back_btn.clicked.connect(back_callback)
        bar_lay.addWidget(back_btn)

        name_lbl = QLabel(farmer["name"].upper() if CYBER else farmer["name"])
        name_lbl.setStyleSheet(
            f"font-family: {HEAD_FONT}; font-size: 15px; font-weight: 700; letter-spacing: 2px; color: {C['accent']}; border: none;"
            if CYBER
            else f"font-size: 16px; font-weight: 600; color: {C['text']}; border: none;"
        )
        bar_lay.addWidget(name_lbl)

        bar_lay.addStretch(1)

        self.running_lbl = QLabel("")
        self.running_lbl.setStyleSheet(
            f"font-size: 12px; font-weight: 600; color: {C['running']}; background: rgba(16, 185, 129, 0.12);"
            f" border: none; border-radius: {_r(10)}px; padding: 3px 10px;"
        )
        self.running_lbl.hide()
        bar_lay.addWidget(self.running_lbl)

        layout.addWidget(detail_bar)

        # ── FarmerTab ──
        self.farmer_tab = FarmerTab(farmer, controller)
        layout.addWidget(self.farmer_tab, 1)
        self.controller.running_changed.connect(self._on_running_changed)
        self._on_running_changed(self.controller.is_running, self.controller.process_id)

    def _on_running_changed(self, running: bool, pid: int):
        del pid
        self.running_lbl.setText("●  Running" if running else "")
        self.running_lbl.setVisible(running)


# List View


class ListView(QWidget):
    """Sidebar list (Favorites + collapsible sections) + right content panel (alternative to grid)."""

    def __init__(self, farmers, controllers, about_tab_factory=None, parent=None):
        super().__init__(parent)
        self._farmers = farmers
        self._controllers = controllers
        self._about_tab_factory = about_tab_factory or AboutTab
        self._farmer_tabs: dict = {}
        self._stack_index = {f["name"]: i + 1 for i, f in enumerate(farmers)}  # farmer → stack index (0 = About)
        self._slot_built: list[bool] = []  # parallel to self._stack indices; False = placeholder
        self._row_to_farmer: dict = {}  # stack index → farmer name (1+ only)
        for name, idx in self._stack_index.items():
            self._row_to_farmer[idx] = name
        self._list_rows: dict = {}  # farmer name → [list rows] (a favourite shows twice)
        self._row_stack: dict = {}  # list row → stack index
        self._header_rows: dict = {}  # list row → section title
        self._prefs = load_sidebar_prefs()
        self._about_tab: AboutTab | None = None
        # Text of the farmer search box: only the farmers whose name contains it are listed (sections open)
        self._search = ""
        self._init_ui()

    def _init_ui(self):
        if CYBER:  # farmer groups as tabs across the top + a farmer picker; the sidebar list stays (hidden) underneath
            outer = QVBoxLayout(self)
            outer.setContentsMargins(0, 0, 0, 0)
            outer.setSpacing(0)
            outer.addWidget(self._build_cyber_bar())
            layout = QHBoxLayout()
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(0)
            outer.addLayout(layout, 1)
        else:
            layout = QHBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(0)

        # ── Left sidebar ──
        sidebar = QWidget()
        sidebar.setFixedWidth(248)
        sidebar.setObjectName("sidebar")
        sidebar.setStyleSheet(
            f"QWidget#sidebar {{ background: {C['panel']}; border-right: 1px solid {C['border']}; }}"
            f" QWidget#sidebar QLabel, QWidget#sidebar QListWidget {{ background: {C['panel']}; }}"
        )
        sidebar_lay = QVBoxLayout(sidebar)
        sidebar_lay.setContentsMargins(0, 10, 0, 10)
        sidebar_lay.setSpacing(0)

        self._list = QListWidget()
        self._list.setStyleSheet(
            "QListWidget { background: transparent; border: none; outline: none; font-size: 13px; }"
            f"QListWidget::item {{ color: {C['dim']}; padding: 7px 10px; margin: 1px 10px; border-radius: {_r(8)}px; border: none; }}"
            f"QListWidget::item:selected {{ background: {C['accent_soft']}; color: {C['text']}; }}"
            f"QListWidget::item:hover:!selected {{ background: {C['panel2']}; color: {C['text']}; }}"
        )
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._list.setContextMenuPolicy(Qt.CustomContextMenu)
        self._list.customContextMenuRequested.connect(self._on_context_menu)
        self._list.itemClicked.connect(self._on_item_clicked)
        self._populate_list()

        self._list.currentRowChanged.connect(self._on_row_changed)
        sidebar_lay.addWidget(self._list)
        hint = QLabel("Right-click a farmer to add it to Favorites")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {C['muted']}; font-size: 11px; padding: 8px 20px 0 20px; border: none;")
        sidebar_lay.addWidget(hint)
        layout.addWidget(sidebar)
        if CYBER:
            sidebar.hide()

        # ── Right content stack ──
        self._stack = QStackedWidget()
        self._stack.setStyleSheet(f"background: {C['surface']};")

        # Empty placeholder per farmer (index 0 = About, indices 1+ = farmers in FARMERS order).
        # Real widgets are injected lazily on first selection.
        for _ in range(1 + len(self._farmers)):
            self._stack.addWidget(self._make_slot())
            self._slot_built.append(False)

        # Sidebar dot indicator must update for every farmer, even before its
        # tab is built — so the running_changed wiring stays eager.
        for farmer in self._farmers:
            controller = self._controllers[farmer["name"]]
            controller.running_changed.connect(
                lambda running, pid, n=farmer["name"]: self._on_running_changed(n, running)
            )
            self._on_running_changed(farmer["name"], controller.is_running)

        layout.addWidget(self._stack, 1)

        # Visually select row 0 (About) without triggering the lazy build now;
        # defer the actual AboutTab construction to the next event-loop tick so
        # the window paints first, then the About content fills in.
        self._list.blockSignals(True)
        self._list.setCurrentRow(0)
        self._list.blockSignals(False)
        QTimer.singleShot(0, lambda: self._on_row_changed(0))
        self._cy_sync()

    # ── cyber: top tabs + farmer picker (they drive the hidden sidebar list, so everything else works as before) ──
    _CY_TAB_STYLE = (
        "QPushButton {{ background: transparent; border: 1px solid transparent; border-radius: 0; color: {dim};"
        " padding: 0 11px; min-height: 36px; font-size: 14px; font-weight: 700; letter-spacing: 1px; }}"
        "QPushButton:hover:!checked {{ color: {text}; border-color: {border2}; background: {panel3}; }}"
        "QPushButton:checked {{ background: {accent}; color: {ink}; border-color: {accent}; }}"
    )

    def _build_cyber_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("cyberTabs")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bar.setStyleSheet(
            f"QWidget#cyberTabs {{ background: {C['panel']}; border-bottom: 1px solid {C['border']}; }}"
        )
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(16, 8, 16, 8)
        lay.setSpacing(4)
        self._cy_tabs_lay = QHBoxLayout()
        self._cy_tabs_lay.setSpacing(4)
        lay.addLayout(self._cy_tabs_lay)
        lay.addStretch(1)
        pick_lbl = QLabel("ACTIVE FARMER")
        pick_lbl.setStyleSheet(f"color: {C['muted']}; font-size: 12px; font-weight: 700; letter-spacing: 3px;")
        lay.addWidget(pick_lbl)
        lay.addSpacing(8)
        self._cy_combo = QComboBox()
        self._cy_combo.setMinimumWidth(250)
        self._cy_combo.setMinimumHeight(38)
        self._cy_combo.setCursor(Qt.PointingHandCursor)
        self._cy_combo.setStyleSheet(
            f"QComboBox {{ border: 1px solid {C['accent']}; background: {C['panel2']}; color: {C['text']};"
            f" font-family: {HEAD_FONT}; font-size: 13px; font-weight: 700; letter-spacing: 1px; padding: 0 12px; }}"
            f"QComboBox:disabled {{ border-color: {C['border2']}; color: {C['dark']}; }}"
        )
        self._cy_combo.activated.connect(self._cy_on_pick)
        lay.addWidget(self._cy_combo)
        self._cy_fav = QPushButton("☆")
        self._cy_fav.setFixedSize(38, 38)
        self._cy_fav.setCursor(Qt.PointingHandCursor)
        self._cy_fav.setToolTip("Add this farmer to Favorites / remove it")
        self._cy_fav.setStyleSheet(
            f"QPushButton {{ background: transparent; border: 1px solid {C['border2']}; border-radius: 0;"
            f" color: {C['dim']}; font-size: 18px; padding: 0; }}"
            f"QPushButton:hover {{ border-color: {C['accent']}; color: {C['accent']}; }}"
            f"QPushButton:disabled {{ color: {C['dark']}; border-color: {C['border']}; }}"
        )
        self._cy_fav.clicked.connect(self._cy_toggle_fav)
        lay.addWidget(self._cy_fav)
        self._cy_section = "About"
        self._cy_last: dict = {}  # tab → farmer last picked there
        self._cy_tab_btns: dict = {}
        return bar

    def _cy_sections(self) -> list:
        out = [("About", [])]
        for title, members in self._sections():
            if self._search:
                members = [f for f in members if self._search in f["name"].lower()]
            if members:
                out.append((title, members))
        return out

    def _cy_current_farmer(self) -> str | None:
        if not hasattr(self, "_stack"):
            return None
        return self._row_to_farmer.get(self._stack.currentIndex())

    def _cy_sync_soon(self):
        """Many running / list changes come in a burst: rebuild the tabs once, on the next event-loop turn."""
        if not CYBER or not hasattr(self, "_cy_combo") or getattr(self, "_cy_pending", False):
            return
        self._cy_pending = True

        def _run():
            self._cy_pending = False
            self._cy_sync()

        QTimer.singleShot(0, _run)

    def _cy_sync(self):
        """Rebuild the tabs (running dot, search) and the picker for the open tab."""
        if not CYBER or not hasattr(self, "_cy_combo"):
            return
        sections = self._cy_sections()
        titles = [t for t, _m in sections]
        if self._cy_section not in titles:
            self._cy_section = titles[1] if (self._search and len(titles) > 1) else "About"
        current = self._cy_current_farmer()
        by_title = {t: [f["name"] for f in m] for t, m in sections}
        if current and current not in by_title.get(self._cy_section, []):
            # e.g. the farmer was just taken out of Favorites: show the tab it lives in
            homes = [t for t, names in by_title.items() if current in names]
            if homes:
                self._cy_section = next((t for t in homes if t != "Favorites"), homes[0])
        while self._cy_tabs_lay.count():
            w = self._cy_tabs_lay.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self._cy_tab_btns = {}
        style = self._CY_TAB_STYLE.format(
            dim=C["dim"], text=C["text"], border2=C["border2"], panel3=C["panel3"], accent=C["accent"], ink=C["accent_ink"]
        )
        for title, members in sections:
            running = any(self._controllers[f["name"]].is_running for f in members)
            text = "★ FAVORITES" if title == "Favorites" else title.upper()
            btn = QPushButton(text + ("  ●" if running else ""))
            btn.setCheckable(True)
            btn.setChecked(title == self._cy_section)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(style)
            if running:
                btn.setToolTip("A farmer in here is running")
            btn.clicked.connect(lambda _c=False, t=title: self._cy_on_tab(t))
            self._cy_tabs_lay.addWidget(btn)
            self._cy_tab_btns[title] = btn
        self._cy_fill_combo(dict(sections).get(self._cy_section, []))

    def _cy_fill_combo(self, members: list):
        combo = self._cy_combo
        current = self._cy_current_farmer()
        combo.blockSignals(True)
        combo.clear()
        for f in members:
            name = f["name"]
            running = self._controllers[name].is_running
            combo.addItem(("●  " if running else "") + name.upper(), name)
            if running:
                combo.setItemData(combo.count() - 1, QColor(C["running"]), Qt.ForegroundRole)
        if not members:
            combo.addItem("—  PICK A TAB", None)
        names = [f["name"] for f in members]
        if current in names:
            combo.setCurrentIndex(names.index(current))
        elif self._cy_last.get(self._cy_section) in names:
            combo.setCurrentIndex(names.index(self._cy_last[self._cy_section]))
        combo.setEnabled(bool(members))
        combo.blockSignals(False)
        fav = current if current in names else None
        favorites = self._prefs.get("favorites", [])
        self._cy_fav.setEnabled(fav is not None)
        self._cy_fav.setText("★" if fav in favorites else "☆")

    def _cy_on_tab(self, title: str):
        self._cy_section = title
        if title == "About":
            self._list.setCurrentRow(0)
            self._on_row_changed(0)
            return
        members = [f["name"] for f in dict(self._cy_sections()).get(title, [])]
        if not members:
            self._cy_sync()
            return
        current = self._cy_current_farmer()
        if current in members:
            name = current
        elif self._cy_last.get(title) in members:
            name = self._cy_last[title]
        else:
            name = members[0]
        self._cy_show(name)

    def _cy_on_pick(self, index: int):
        name = self._cy_combo.itemData(index)
        if name:
            self._cy_show(name)

    def _cy_show(self, name: str):
        rows = self._list_rows.get(name)
        if not rows:
            return
        self._cy_last[self._cy_section] = name
        self._list.setCurrentRow(rows[0])
        self._on_row_changed(rows[0])  # also when the row is hidden in a collapsed section

    def _cy_follow(self, idx: int):
        """A page was shown (picker, search, the About button): keep the tabs and the picker in step."""
        if not hasattr(self, "_cy_combo"):
            return
        name = self._row_to_farmer.get(idx)
        if name is None:
            self._cy_section = "About"
        else:
            sections = dict(self._cy_sections())
            if name not in [f["name"] for f in sections.get(self._cy_section, [])]:
                self._cy_section = next(
                    (t for t, m in sections.items() if t != "Favorites" and name in [f["name"] for f in m]),
                    next((t for t, m in sections.items() if name in [f["name"] for f in m]), "About"),
                )
            self._cy_last[self._cy_section] = name
        self._cy_sync()

    def _cy_toggle_fav(self):
        name = self._cy_current_farmer()
        if not name:
            return
        favorites = list(self._prefs.get("favorites", []))
        if name in favorites:
            favorites.remove(name)
        else:
            favorites.append(name)
        self._prefs["favorites"] = favorites
        save_sidebar_prefs(self._prefs)
        self._populate_list()

    # ── sidebar rows ──
    def _sections(self):
        by_name = {f["name"]: f for f in self._farmers}
        favorites = [by_name[n] for n in self._prefs.get("favorites", []) if n in by_name]
        return [("Favorites", favorites)] + grouped_farmers(self._farmers)

    def _header_text(self, title: str, members: list, collapsed: bool) -> str:
        arrow = "▸" if collapsed else "▾"
        star = "★  " if title == "Favorites" else ""
        running = any(self._controllers[f["name"]].is_running for f in members)
        dot = "   ●" if (collapsed and running) else ""
        return f"{arrow}  {star}{title.upper()}  ·  {len(members)}{dot}"

    def _populate_list(self):
        """(Re)build the sidebar rows. The content stack is untouched, so open tabs survive."""
        current = self._row_stack.get(self._list.currentRow(), 0) if self._list.count() else 0
        self._list.blockSignals(True)
        self._list.clear()
        self._list_rows, self._row_stack, self._header_rows = {}, {}, {}
        self._list.addItem(QListWidgetItem("  About"))
        self._row_stack[0] = 0
        collapsed = set(self._prefs.get("collapsed", []))
        header_font = QFont()
        header_font.setBold(True)
        header_font.setPointSize(8)
        header_font.setLetterSpacing(QFont.AbsoluteSpacing, 1.2)
        search = self._search
        for title, members in self._sections():
            if search:
                members = [f for f in members if search in f["name"].lower()]
                if not members:
                    continue
            is_collapsed = title in collapsed and not search
            header = QListWidgetItem(self._header_text(title, members, is_collapsed))
            header.setFlags(Qt.ItemIsEnabled)  # clickable (toggles), not selectable
            header.setFont(header_font)
            header.setForeground(QColor(C["accent_light"] if title == "Favorites" else C["muted"]))
            self._list.addItem(header)
            self._header_rows[self._list.count() - 1] = title
            for farmer in members:
                name = farmer["name"]
                item = QListWidgetItem("  " + name)
                self._list.addItem(item)
                row = self._list.count() - 1
                self._row_stack[row] = self._stack_index[name]
                self._list_rows.setdefault(name, []).append(row)
                item.setHidden(is_collapsed)
        # Restore the selection (first row that shows the same page)
        target = next((r for r, idx in self._row_stack.items() if idx == current and not self._list.item(r).isHidden()), 0)
        if search and target == 0:
            # Searching: the first farmer found
            target = next((r for r, idx in sorted(self._row_stack.items()) if idx), 0)
        self._list.setCurrentRow(target)
        self._list.blockSignals(False)
        if hasattr(self, "_stack"):
            for farmer in self._farmers:
                self._on_running_changed(farmer["name"], self._controllers[farmer["name"]].is_running)
        self._cy_sync_soon()

    def filter(self, text: str):
        """Only list the farmers whose name contains the text (empty: everything, as before)"""
        self._search = text.strip().lower()
        self._populate_list()
        if self._search:
            row = self._list.currentRow()
            if self._row_stack.get(row, 0):
                self._on_row_changed(row)

    def _on_item_clicked(self, item):
        row = self._list.row(item)
        title = self._header_rows.get(row)
        if title is None:
            return
        collapsed = set(self._prefs.get("collapsed", []))
        collapsed.symmetric_difference_update({title})
        self._prefs["collapsed"] = sorted(collapsed)
        save_sidebar_prefs(self._prefs)
        self._populate_list()

    def _on_context_menu(self, pos):
        item = self._list.itemAt(pos)
        if item is None:
            return
        row = self._list.row(item)
        idx = self._row_stack.get(row, 0)
        if idx == 0:
            return
        name = self._row_to_farmer[idx]
        favorites = list(self._prefs.get("favorites", []))
        menu = QMenu(self)
        if name in favorites:
            action = menu.addAction("☆  Remove from Favorites")
        else:
            action = menu.addAction("★  Add to Favorites")
        if menu.exec_(self._list.mapToGlobal(pos)) is action:
            if name in favorites:
                favorites.remove(name)
            else:
                favorites.append(name)
            self._prefs["favorites"] = favorites
            save_sidebar_prefs(self._prefs)
            self._populate_list()

    @staticmethod
    def _make_slot() -> QWidget:
        slot = QWidget()
        lay = QVBoxLayout(slot)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        return slot

    def _on_row_changed(self, row):
        if row < 0 or row in self._header_rows:
            return
        idx = self._row_stack.get(row, 0)
        if not self._slot_built[idx]:
            self._build_slot(idx)
            self._slot_built[idx] = True
        self._stack.setCurrentIndex(idx)
        if CYBER:
            self._cy_follow(idx)

    def _build_slot(self, row: int) -> None:
        slot = self._stack.widget(row)
        if row == 0:
            self._about_tab = self._about_tab_factory()
            about_scroll = QScrollArea()
            about_scroll.setWidgetResizable(True)
            about_scroll.setStyleSheet(f"QScrollArea {{ border: none; background: {C['surface']}; }}")
            about_scroll.setWidget(self._about_tab)
            slot.layout().addWidget(about_scroll)
            return

        farmer_name = self._row_to_farmer[row]
        farmer = next(f for f in self._farmers if f["name"] == farmer_name)
        tab = FarmerTab(farmer, self._controllers[farmer_name])
        self._farmer_tabs[farmer_name] = tab
        slot.layout().addWidget(tab)

    def _on_running_changed(self, name: str, running: bool):
        if running:
            # Farmer pages are built when first opened; one started from the phone / Discord never was, so its hourly
            # status picture timer didn't exist (21-12-2026). Build it now, without switching the view.
            for row in self._list_rows.get(name, []):
                idx = self._row_stack.get(row)
                if idx is not None and not self._slot_built[idx]:
                    try:
                        self._build_slot(idx)
                        self._slot_built[idx] = True
                    except Exception as exc:
                        _discord_log(f"couldn't build the farmer page for {name}: {exc!r}")
                    break
        for row in self._list_rows.get(name, []):
            item = self._list.item(row)
            if item is None:
                continue
            if running:
                item.setText("●  " + name)
                item.setForeground(QColor(C["running"]))
            else:
                item.setText("  " + name)
                item.setData(Qt.ForegroundRole, None)  # let the stylesheet colour it (normal / hover / selected)
        # Collapsed sections show a dot when something inside is running
        collapsed = set(self._prefs.get("collapsed", []))
        sections = dict(self._sections())
        for row, title in self._header_rows.items():
            item = self._list.item(row)
            if item is not None and title in sections:
                members = sections[title]
                if self._search:
                    members = [f for f in members if self._search in f["name"].lower()]
                item.setText(self._header_text(title, members, title in collapsed and not self._search))
        self._cy_sync_soon()

    def show_about(self):
        self._list.setCurrentRow(0)


# Main Window

_BTN_BACK_STYLE = f"""
    QPushButton {{
        background: transparent;
        border: none;
        border-radius: 8px;
        color: {C['dim']};
        padding: 6px 12px;
        font-size: 13px;
        font-weight: 500;
    }}
    QPushButton:hover {{ background: {C['panel2']}; color: {C['text']}; }}
    QPushButton:pressed {{ background: {C['panel3']}; }}
"""

_BTN_TOP_STYLE = f"""
    QPushButton {{
        background: transparent;
        border: none;
        border-radius: 8px;
        color: {C['dim']};
        padding: 7px 14px;
        font-size: 13px;
        font-weight: 500;
    }}
    QPushButton:hover {{ background: {C['panel2']}; color: {C['text']}; }}
    QPushButton:pressed {{ background: {C['panel3']}; }}
"""
if CYBER:
    _BTN_BACK_STYLE = _cyber.flat_btn_style(C, "6px 12px")
    _BTN_TOP_STYLE = _cyber.flat_btn_style(C)



class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BeastFarmers - 7DS Grand Cross")
        self.setGeometry(100, 100, 1200, 700)
        _icon_path = os.path.join(os.path.dirname(__file__), "..", "gui_images", "main.ico")
        self.setWindowIcon(QIcon(_icon_path))

        self._detail_views: dict = {}
        self._farmer_by_name = {f["name"]: f for f in FARMERS}
        self._active_main_view: str = "list"  # "grid" or "list"

        self._settings_tab: SettingsTab | None = None
        self._about_tab: AboutTab | None = None
        self._settings_wrapper: QWidget | None = None
        self._about_wrapper: QWidget | None = None
        self._repo_root = os.path.dirname(os.path.dirname(__file__))
        self._update_check_process: QProcess | None = None
        self._update_check_output = bytearray()
        self._update_check_timed_out = False
        self._manual_update_running = False
        self._update_check_timeout_timer = QTimer(self)
        self._update_check_timeout_timer.setSingleShot(True)
        self._update_check_timeout_timer.timeout.connect(self._on_update_check_timeout)

        self._controllers = {
            farmer["name"]: FarmerController(
                farmer,
                password_supplier=lambda: self.settings_tab.password_edit.text(),
                parent=self,
            )
            for farmer in FARMERS
        }

        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Top bar ──
        top_bar = QWidget()
        top_bar.setFixedHeight(58)
        top_bar.setObjectName("topBar")
        top_bar.setStyleSheet(
            f"QWidget#topBar {{ background: {C['panel']}; border-bottom: 1px solid {C['border']}; }}"
            " QWidget#topBar QLabel { background: transparent; }"
        )
        top_lay = QHBoxLayout(top_bar)
        top_lay.setContentsMargins(18, 0, 14, 0)
        top_lay.setSpacing(6)

        logo_mark = QLabel("BF")
        logo_mark.setFixedSize(30, 30)
        logo_mark.setAlignment(Qt.AlignCenter)
        logo_mark.setStyleSheet(
            f"QLabel {{ background: transparent; color: {C['accent']}; border: 1px solid {C['accent']}; border-radius: 0;"
            f" font-family: {HEAD_FONT}; font-size: 12px; font-weight: 800; }}"
            if CYBER
            else "QLabel { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8b5cf6, stop:1 #6366f1);"
            " color: white; border-radius: 9px; font-size: 12px; font-weight: 800; }"
        )
        top_lay.addWidget(logo_mark)
        top_lay.addSpacing(6)

        logo = QLabel()
        logo.setText(
            (
                f'<span style="font-family:Orbitron;font-size:17px;font-weight:800;color:{C["accent"]};">BEAST</span>'
                f'<span style="font-family:Orbitron;font-size:17px;font-weight:800;color:{C["magenta"]};">//</span>'
                f'<span style="font-family:Orbitron;font-size:17px;font-weight:800;color:{C["accent"]};">FARMERS</span>'
                f'<span style="font-size:13px;color:{C["muted"]};">&nbsp;&nbsp;7DS GRAND CROSS</span>'
            )
            if CYBER
            else f'<span style="font-size:17px;font-weight:700;color:{C["text"]};">Beast</span>'
            f'<span style="font-size:17px;font-weight:700;color:{C["accent_light"]};">Farmers</span>'
            f'<span style="font-size:12px;color:{C["muted"]};">&nbsp;&nbsp;7DS Grand Cross</span>'
        )
        logo.setTextFormat(Qt.RichText)
        top_lay.addWidget(logo)
        top_lay.addSpacing(10)

        self._update_available_label = QLabel("●  Update available")
        self._update_available_label.setStyleSheet(
            f"QLabel {{ color: {C['running']}; font-size: 11px; font-weight: 600;"
            f" background: rgba(16, 185, 129, 0.12); border-radius: {_r(10)}px; padding: 3px 10px; }}"
        )
        self._update_available_label.setVisible(False)
        top_lay.addWidget(self._update_available_label)
        self._bot_updates = BotUpdates(self, BTN_START, _RESUME_FILE, _restart_application)
        top_lay.addWidget(self._bot_updates.button)

        top_lay.addStretch(1)

        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("🔍  Search farmers...")
        self._search_edit.setClearButtonEnabled(True)
        self._search_edit.setFixedWidth(220)
        self._search_edit.setStyleSheet(
            f"QLineEdit {{ background: {C['panel2']}; color: {C['text']}; border: 1px solid {C['border']};"
            f" border-radius: {_r(8)}px; padding: 5px 10px; font-size: 13px; }}"
        )
        self._search_edit.textChanged.connect(self._on_search)
        top_lay.addWidget(self._search_edit)
        top_lay.addSpacing(8)

        self._view_toggle_btn = QPushButton("⊞  Grid")
        self._view_toggle_btn.setCursor(Qt.PointingHandCursor)
        self._view_toggle_btn.setStyleSheet(_BTN_TOP_STYLE)
        self._view_toggle_btn.clicked.connect(self._toggle_view)
        top_lay.addWidget(self._view_toggle_btn)

        self._theme_btn = QPushButton("◆  Theme")
        self._theme_btn.setStyleSheet(_BTN_TOP_STYLE + " QPushButton::menu-indicator { width: 0; }")
        self._theme_btn.setMenu(self._build_theme_menu())
        top_lay.addWidget(self._theme_btn)

        self._theme_btn.setCursor(Qt.PointingHandCursor)
        self._game_version_btn = QPushButton()
        self._game_version_btn.setCursor(Qt.PointingHandCursor)
        self._game_version_btn.setStyleSheet(_BTN_TOP_STYLE)
        self._game_version_btn.setToolTip("Game Version: which game client the bot plays (Global = English, Japan = Japanese)")
        self._game_version_btn.clicked.connect(self._toggle_game_version)
        self._set_game_version_label()
        top_lay.addWidget(self._game_version_btn)
        settings_btn = QPushButton("⚙  Settings")
        settings_btn.setCursor(Qt.PointingHandCursor)
        settings_btn.setStyleSheet(_BTN_TOP_STYLE)
        settings_btn.clicked.connect(lambda: self._show_page("settings"))
        top_lay.addWidget(settings_btn)

        about_btn = QPushButton("ⓘ  About")
        about_btn.setCursor(Qt.PointingHandCursor)
        about_btn.setStyleSheet(_BTN_TOP_STYLE)
        about_btn.clicked.connect(lambda: self._show_page("about"))
        top_lay.addWidget(about_btn)

        root.addWidget(top_bar)

        # ── Stacked views ──
        self.stack = QStackedWidget()
        self.stack.setStyleSheet(f"QStackedWidget {{ background: {C['surface']}; }}")

        self.grid_view = GridView(FARMERS)
        self.grid_view.farmer_selected.connect(self._on_farmer_selected)
        for name, controller in self._controllers.items():
            controller.running_changed.connect(lambda running, pid, n=name: self.grid_view.set_running(n, running))
            self.grid_view.set_running(name, controller.is_running)

        self.list_view = ListView(FARMERS, self._controllers, about_tab_factory=self._make_about_tab)

        self.stack.addWidget(self.grid_view)
        self.stack.addWidget(self.list_view)

        root.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self.stack.setCurrentWidget(self.list_view)

    def _on_search(self, text: str):
        """The search box filters both views (list: the sidebar, grid: the tiles)"""
        self.grid_view.filter(text)
        self.list_view.filter(text)

    @property
    def settings_tab(self) -> "SettingsTab":
        if self._settings_tab is None:
            self._settings_tab = SettingsTab()
        return self._settings_tab

    @property
    def about_tab(self) -> "AboutTab":
        if self._about_tab is None:
            self._about_tab = self._make_about_tab()
        return self._about_tab

    def _make_about_tab(self) -> "AboutTab":
        about_tab = AboutTab(restart_safe_supplier=lambda: not self._any_farmer_running())
        about_tab.bot_updates = self._bot_updates
        self._bot_updates.message.connect(about_tab.status_label.setText)
        about_tab.update_started.connect(self._on_manual_update_started)
        about_tab.update_finished.connect(self._on_manual_update_finished)
        return about_tab

    @property
    def settings_wrapper(self) -> QWidget:
        if self._settings_wrapper is None:
            self._settings_wrapper = self._wrap_with_back_bar(self.settings_tab, "Settings")
            self.stack.addWidget(self._settings_wrapper)
        return self._settings_wrapper

    @property
    def about_wrapper(self) -> QWidget:
        if self._about_wrapper is None:
            self._about_wrapper = self._wrap_with_back_bar(self.about_tab, "About")
            self.stack.addWidget(self._about_wrapper)
        return self._about_wrapper

    def _wrap_with_back_bar(self, page_widget: QWidget, title: str = "") -> QWidget:
        wrapper = QWidget()
        lay = QVBoxLayout(wrapper)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        back_bar = QWidget()
        back_bar.setFixedHeight(48)
        back_bar.setObjectName("backBar")
        back_bar.setStyleSheet(f"QWidget#backBar {{ background: {C['surface']}; border-bottom: 1px solid {C['border']}; }}")
        bar_lay = QHBoxLayout(back_bar)
        bar_lay.setContentsMargins(16, 0, 20, 0)
        bar_lay.setSpacing(12)

        back_btn = QPushButton("←  Back")
        back_btn.setCursor(Qt.PointingHandCursor)
        back_btn.setStyleSheet(_BTN_BACK_STYLE)
        back_btn.clicked.connect(self._show_grid)
        bar_lay.addWidget(back_btn)
        if title:
            title_lbl = QLabel(title.upper() if CYBER else title)
            title_lbl.setStyleSheet(
            f"font-family: {HEAD_FONT}; font-size: 15px; font-weight: 700; letter-spacing: 2px; color: {C['accent']}; border: none;"
            if CYBER
            else f"font-size: 16px; font-weight: 600; color: {C['text']}; border: none;"
        )
            bar_lay.addWidget(title_lbl)
        bar_lay.addStretch(1)

        lay.addWidget(back_bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(f"QScrollArea {{ border: none; background: {C['surface']}; }}")
        scroll.setWidget(page_widget)
        lay.addWidget(scroll, 1)

        return wrapper

    def _on_farmer_selected(self, name: str):
        view = self._ensure_detail_view(name)
        self.stack.setCurrentWidget(view)

    def _show_page(self, page_id: str):
        if page_id == "about":
            self.stack.setCurrentWidget(self.about_wrapper)
        elif page_id == "settings":
            self.stack.setCurrentWidget(self.settings_wrapper)
        else:
            self._show_grid()

    def _set_update_available(self, available: bool) -> None:
        self._update_available_label.setVisible(available)

    def _on_manual_update_started(self) -> None:
        self._manual_update_running = True
        self._set_update_available(False)

    def _on_manual_update_finished(self) -> None:
        self._manual_update_running = False
        self._check_for_update_available()

    def _check_for_update_available(self) -> None:
        """Quietly check GitHub for a newer version, now and every 10 minutes."""
        if self._bot_updates is not None:
            self._bot_updates.start()
            return
        self._set_update_available(False)
        if self._manual_update_running or self._update_check_process is not None:
            return
        self._run_update_check_command("git", ["fetch", "--quiet"], self._after_update_fetch)

    def _after_update_fetch(self, exit_code: int, output: str) -> None:
        del output
        if self._manual_update_running:
            self._set_update_available(False)
            return
        if exit_code != 0:
            self._set_update_available(False)
            return
        self._run_update_check_command("git", ["rev-list", "--count", "HEAD..@{u}"], self._after_update_count)

    def _after_update_count(self, exit_code: int, output: str) -> None:
        if self._manual_update_running:
            self._set_update_available(False)
            return
        if exit_code != 0:
            self._set_update_available(False)
            return
        try:
            commits_behind_upstream = int(output.strip())
        except ValueError:
            self._set_update_available(False)
            return
        self._set_update_available(commits_behind_upstream > 0)

    def _run_update_check_command(self, program: str, args: list[str], on_finished) -> None:
        if self._update_check_process is not None:
            return

        self._update_check_output = bytearray()
        self._update_check_timed_out = False
        self._update_check_process = QProcess(self)
        self._update_check_process.setWorkingDirectory(self._repo_root)
        self._update_check_process.setProcessChannelMode(QProcess.MergedChannels)
        self._update_check_process.readyReadStandardOutput.connect(self._on_update_check_output)
        self._update_check_process.finished.connect(
            lambda exit_code, exit_status: self._on_update_check_finished(exit_code, on_finished)
        )
        self._update_check_process.start(program, args)

        if not self._update_check_process.waitForStarted(3000):
            self._update_check_process = None
            self._set_update_available(False)
            return

        self._update_check_timeout_timer.start(15000)

    def _on_update_check_output(self) -> None:
        if self._update_check_process is not None:
            self._update_check_output.extend(bytes(self._update_check_process.readAllStandardOutput()))

    def _on_update_check_finished(self, exit_code: int, on_finished) -> None:
        if self._update_check_process is not None:
            self._update_check_output.extend(bytes(self._update_check_process.readAllStandardOutput()))
        output = self._update_check_output.decode(errors="replace")
        self._update_check_process = None
        self._update_check_output = bytearray()
        self._update_check_timeout_timer.stop()

        if self._update_check_timed_out:
            self._update_check_timed_out = False
            return

        on_finished(exit_code, output)

    def _on_update_check_timeout(self) -> None:
        if self._update_check_process is None:
            return
        self._update_check_timed_out = True
        self._update_check_process.kill()
        self._set_update_available(False)

    def _build_theme_menu(self) -> QMenu:
        """Theme button menu: Cyber / Dark / Light, and in Cyber the button colour and the neon pulse."""
        menu = QMenu(self)
        names = {"cyber": "Cyber (neon)", "dark": "Dark", "light": "Light"}
        for key in _THEMES:
            act = menu.addAction(names[key])
            act.setCheckable(True)
            act.setChecked(key == _ACTIVE_THEME)
            act.triggered.connect(lambda _c=False, k=key: self._toggle_theme(k))
        if CYBER:
            menu.addSeparator()
            colours = menu.addMenu("Button colour")
            current = _cyber.SETTINGS["accent"].lower()
            for label, hex_color in _cyber.ACCENT_PRESETS.items():
                pm = QPixmap(14, 14)
                pm.fill(QColor(hex_color))
                act = colours.addAction(QIcon(pm), label)
                act.setCheckable(True)
                act.setChecked(hex_color.lower() == current)
                act.triggered.connect(lambda _c=False, h=hex_color: self._set_button_colour(h))
            colours.addSeparator()
            custom = colours.addAction("Custom colour…")
            custom.triggered.connect(self._pick_custom_button_colour)
            pulse = menu.addAction("Neon pulse on Start / Stop / Pause")
            pulse.setCheckable(True)
            pulse.setChecked(bool(_cyber.SETTINGS.get("pulse", True)))
            pulse.toggled.connect(self._set_neon_pulse)
            xmas = menu.addAction("Christmas lights on Start")
            xmas.setCheckable(True)
            xmas.setChecked(bool(_cyber.SETTINGS.get("xmas", True)))
            xmas.toggled.connect(self._set_xmas_lights)
        return menu

    def _set_xmas_lights(self, on: bool):
        _cyber.SETTINGS["xmas"] = bool(on)
        _cyber.save_settings(_cyber.SETTINGS)
        if _NEON is not None:
            _NEON.set_xmas(on)

    def _set_neon_pulse(self, on: bool):
        _cyber.SETTINGS["pulse"] = bool(on)
        _cyber.save_settings(_cyber.SETTINGS)
        if _NEON is not None:
            _NEON.set_enabled(on)

    def _pick_custom_button_colour(self):
        from PyQt5.QtWidgets import QColorDialog

        col = QColorDialog.getColor(QColor(_cyber.SETTINGS["accent"]), self, "Button colour")
        if col.isValid():
            self._set_button_colour(col.name())

    def _set_button_colour(self, hex_color: str):
        """Save the colour; the window is rebuilt (restart) so every part picks it up, unless a farmer runs."""
        _cyber.SETTINGS["accent"] = QColor(hex_color).name()
        _cyber.save_settings(_cyber.SETTINGS)
        if self._any_farmer_running():
            QMessageBox.information(
                self, "Button colour", "Saved. It will show the next time AutoFarmers starts (a farmer is running now)."
            )
            return
        if _restart_application():
            QApplication.instance().quit()

    def _toggle_theme(self, name: str | None = None):
        name = name or ("light" if _ACTIVE_THEME != "light" else "cyber")
        if name == _ACTIVE_THEME:
            return
        if self._any_farmer_running():
            QMessageBox.information(
                self,
                "Theme Change Blocked",
                "Stop all running farmers before changing the theme.",
            )
            return
        _save_theme(name)
        if not _restart_application():
            QMessageBox.critical(
                self,
                "Theme Change Failed",
                "The theme was saved, but the GUI could not be reopened automatically.",
            )
            return
        QApplication.instance().quit()

    def _set_game_version_label(self):
        self._game_version_btn.setText("🌐  Japan" if get_game_version() == "japan" else "🌐  Global")

    def _toggle_game_version(self):
        if self._any_farmer_running():
            QMessageBox.information(
                self,
                "Game Version Change Blocked",
                "Stop all running farmers before changing the game version.",
            )
            return
        new = "global" if get_game_version() == "japan" else "japan"
        try:
            save_config_updates({"game_version": new})
        except OSError as e:
            QMessageBox.critical(self, "Game Version", f"Couldn't save config.yaml: {e}")
            return
        config.reload()
        self._set_game_version_label()

    def _toggle_view(self):
        if self._active_main_view == "list":
            self._active_main_view = "grid"
            self._view_toggle_btn.setText("☰  List")
            self.stack.setCurrentWidget(self.grid_view)
        else:
            self._active_main_view = "list"
            self._view_toggle_btn.setText("⊞  Grid")
            self.list_view.show_about()
            self.stack.setCurrentWidget(self.list_view)

    def _show_grid(self):
        """Return to whichever main view (grid or list) the user had selected."""
        if self._active_main_view == "list":
            self._view_toggle_btn.setText("⊞  Grid")
            self.stack.setCurrentWidget(self.list_view)
        else:
            self._view_toggle_btn.setText("☰  List")
            self.stack.setCurrentWidget(self.grid_view)

    def _ensure_detail_view(self, name: str) -> "DetailView":
        if name in self._detail_views:
            return self._detail_views[name]
        farmer_def = self._farmer_by_name[name]
        view = DetailView(farmer_def, self._controllers[name], back_callback=self._show_grid)
        self.stack.addWidget(view)
        self._detail_views[name] = view
        return view

    def _any_farmer_running(self) -> bool:
        return any(controller.is_running for controller in self._controllers.values())


def _apply_dark_title_bar(hwnd: int, dark: bool) -> None:
    """Tell Windows to use a dark (or light) title bar for the given window handle."""
    DWMWA_USE_IMMERSIVE_DARK_MODE = 20
    value = ctypes.c_int(1 if dark else 0)
    try:
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd,
            DWMWA_USE_IMMERSIVE_DARK_MODE,
            ctypes.byref(value),
            ctypes.sizeof(value),
        )
    except (AttributeError, OSError):
        pass  # Not supported on older Windows versions
    # Windows 11: paint the title bar in the app's own panel colour, so it blends into the top bar
    try:
        hex_color = C["panel"].lstrip("#")
        r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
        colorref = ctypes.c_int(r | (g << 8) | (b << 16))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(colorref), ctypes.sizeof(colorref))
    except (AttributeError, OSError):
        pass


# Global hotkey that stops every running farmer, even while the game window has the focus
STOP_HOTKEY_NAME = "F12"


class _StopHotkey(QObject):
    """Listens for STOP_HOTKEY_NAME anywhere in Windows (pynput) and stops all the running farmers"""

    pressed = pyqtSignal()

    def __init__(self, controllers: dict, parent=None):
        super().__init__(parent)
        self._controllers = controllers
        self._listener = None
        self.pressed.connect(self._stop_all)
        try:
            from pynput import keyboard

            target = getattr(keyboard.Key, STOP_HOTKEY_NAME.lower())

            def on_press(key):
                if key == target:
                    # pynput calls this from its own thread: hand it to the Qt thread
                    self.pressed.emit()

            self._listener = keyboard.Listener(on_press=on_press)
            self._listener.daemon = True
            self._listener.start()
            print(f"Press {STOP_HOTKEY_NAME} anywhere to stop the running farmers.")
        except Exception as e:
            print(f"[WARN] Stop hotkey {STOP_HOTKEY_NAME} unavailable: {e}")

    def _stop_all(self):
        stopped = [name for name, controller in self._controllers.items() if controller.is_running]
        for name in stopped:
            self._controllers[name].stop(go_home=True)
        if stopped:
            print(f"{STOP_HOTKEY_NAME} pressed: stopped {', '.join(stopped)}.")

class _DiscordControl(QObject):
    """Remote control from a Discord channel (config.yaml: discord_bot_token, discord_channel_id, discord_allowed_user_ids).

    Polls the channel over Discord's REST API every few seconds (no discord.py needed), so it only needs `requests`.
    Commands: !help !status !list !stop !start <farmer> !demons <a,b> !pause !resume !restartfarmer !update
    Screen commands: !live !screenshot !grid !buttons [word] !find <button> !click <button> !tap <x> <y>
    """

    command_received = pyqtSignal(str, str)  # text, author id
    slash_received = pyqtSignal(str, str, object)  # text, user id, queue for the reply (from /commands)
    qt_call = pyqtSignal(object, object)  # function, queue: run something on the GUI thread (for /panel)
    # Replies go to the author's DMs, so only the person who typed the command sees them.

    DEMON_ALIASES = {
        "indura": "indura_demon", "og": "og_demon", "bell": "bell_demon",
        "red": "red_demon", "gray": "gray_demon", "grey": "gray_demon", "crimson": "crimson_demon",
    }

    def __init__(self, controllers: dict, parent=None):
        super().__init__(parent)
        self._controllers = controllers
        self._token = str(config.get("discord_bot_token") or "").strip()
        self._channel = str(config.get("discord_channel_id") or "").strip()
        allowed = config.get("discord_allowed_user_ids") or []
        if not isinstance(allowed, (list, tuple)):
            allowed = [allowed]
        self._allowed = {str(a).strip() for a in allowed if str(a).strip()}
        self._last_id = None
        self._bot_id = ""
        self._stop = False
        self._wiz = None  # guided "!start" conversation state
        self._wiz_active = False
        self._dm = {}  # user id -> DM channel id
        self._last_ids = {}  # channel id -> last message id seen
        self._reply_to = ""  # where replies to the current command go (Qt thread)
        self._tl = threading.local()  # same, for worker threads (screen commands, !live)
        self.command_received.connect(self._on_command)
        self.slash_received.connect(self._on_slash)
        self.qt_call.connect(self._on_qt_call)
        if not (self._token and self._channel):
            return  # not configured: the feature stays off
        if not self._allowed:
            _discord_log("remote control: discord_allowed_user_ids is empty, so commands are ignored (safety)")
        threading.Thread(target=self._poll_loop, daemon=True).start()
        threading.Thread(target=self._slash_loop, daemon=True).start()
        _discord_log("remote control: listening for commands")

    # ── network (worker thread) ──
    def _api(self, method: str, path: str, **kw):
        import requests

        headers = {"Authorization": f"Bot {self._token}", "User-Agent": "AutoFarmers (remote, 1.0)"}
        return requests.request(method, "https://discord.com/api/v10" + path, headers=headers, timeout=15, **kw)

    def _target(self, channel: str | None = None) -> str:
        return channel or getattr(self._tl, "ch", None) or self._reply_to or self._channel

    def _say(self, text: str, channel: str | None = None):
        ch = self._target(channel)

        def _go():
            try:
                for i in range(0, len(text), 1900):
                    self._api("POST", f"/channels/{ch}/messages", json={"content": text[i : i + 1900]})
            except Exception as exc:
                _discord_log(f"remote control: reply failed: {exc!r}")

        threading.Thread(target=_go, daemon=True).start()

    def say_private(self, text: str):
        """Send something only the allowed users should see (e.g. the phone link) to their DMs."""
        if len(self._dm) < len(self._allowed):
            self._open_dms()  # may run before the poll thread opened them
        targets = [ch for ch in self._dm.values() if ch] or [self._channel]
        for ch in targets:
            self._say(text, ch)

    def _open_dms(self):
        for uid in self._allowed:
            if uid in self._dm:
                continue
            try:
                r = self._api("POST", "/users/@me/channels", json={"recipient_id": uid})
                if r.status_code == 200:
                    self._dm[uid] = str(r.json()["id"])
                else:
                    _discord_log(f"remote control: can't open DM with {uid} (HTTP {r.status_code}) - replies stay in the channel")
                    self._dm[uid] = ""
            except Exception as exc:
                _discord_log(f"remote control: DM open failed: {exc!r}")

    def _poll_loop(self):
        try:
            me = self._api("GET", "/users/@me")
            if me.status_code == 200:
                self._bot_id = str(me.json().get("id", ""))
            else:
                _discord_log(f"remote control: token rejected (HTTP {me.status_code})")
                return
        except Exception as exc:
            _discord_log(f"remote control: cannot reach Discord: {exc!r}")
        self._open_dms()
        fails = 0  # polls in a row that failed (internet down): log once, wait longer, log when it's back
        while not self._stop:
            round_failed = False
            channels = [self._channel] + [ch for ch in self._dm.values() if ch]
            for ch in channels:
                try:
                    last = self._last_ids.get(ch)
                    if last is None:
                        r = self._api("GET", f"/channels/{ch}/messages", params={"limit": 1})
                        if r.status_code == 200:
                            msgs = r.json()
                            self._last_ids[ch] = msgs[0]["id"] if msgs else "0"  # ignore everything said before we started
                        else:
                            _discord_log(f"remote control: channel {ch} read HTTP {r.status_code} {r.text[:150]}")
                        continue
                    r = self._api("GET", f"/channels/{ch}/messages", params={"after": last, "limit": 20})
                    if r.status_code == 429:
                        time.sleep(float(r.json().get("retry_after", 5)) + 0.5)
                    elif r.status_code == 200:
                        for m in sorted(r.json(), key=lambda m: int(m["id"])):
                            self._last_ids[ch] = m["id"]
                            author = m.get("author", {})
                            if author.get("bot") or str(author.get("id")) == self._bot_id:
                                continue
                            text = (m.get("content") or "").strip()
                            if text.startswith("<@"):  # "@bot !status" also works
                                text = text.split(">", 1)[-1].strip()
                            if text.startswith("!") or (text and self._wiz_active):
                                self.command_received.emit(text, str(author.get("id", "")))
                    else:
                        _discord_log(f"remote control: poll {ch} HTTP {r.status_code} {r.text[:150]}")
                except Exception as exc:
                    round_failed = True
                    if fails == 0:
                        _discord_log(f"remote control: connection lost ({exc!r}) - retrying quietly")
            if round_failed:
                fails += 1
                time.sleep(min(60, 3 * 2 ** min(fails, 5)))  # 6 s, 12 s, ... up to 60 s between tries
                continue
            if fails:
                _discord_log(f"remote control: connection back after {fails} failed tries")
                fails = 0
            time.sleep(3)


    # ── /slash commands (needs `pip install discord.py`; ! commands keep working without it) ──
    def _on_slash(self, text: str, user: str, q):
        """Qt thread: run a /command the same way as the ! version and hand the reply back to the slash thread."""
        try:
            if user not in self._allowed:
                q.put("You're not allowed to control this bot.")
                return
            self._reply_to = self._dm.get(user) or self._channel  # pictures etc. go to DMs
            if text.startswith("/start "):
                parts = text.split(" ", 2)
                farmer = parts[1]
                answers = parts[2] if len(parts) > 2 else ""
                self._wizard_begin()
                reply = self._wizard_step(farmer)
                if answers and self._wiz is not None:
                    reply = self._wizard_step(answers)
                elif self._wiz is not None:
                    reply += "\n\nAnswer here in DMs (just the numbers), or run `/start` again with `answers`."
                q.put(reply)
                return
            parts = text.lstrip("!/").split(None, 1)
            cmd = parts[0].lower() if parts else ""
            arg = parts[1].strip() if len(parts) > 1 else ""
            reply = self._run_command(cmd, arg)
            q.put(reply or "📩 Sent to your DMs.")
        except Exception as exc:
            q.put(f"Error: {exc!r}")

    def _on_qt_call(self, fn, q):
        try:
            q.put((True, fn()))
        except Exception as exc:
            q.put((False, exc))

    def _qt(self, fn):
        """Run fn on the GUI thread and return its result (call from a worker thread)."""
        import queue

        q = queue.Queue()
        self.qt_call.emit(fn, q)
        ok, value = q.get(timeout=15)
        if not ok:
            raise value
        return value

    def _slash_run(self, text: str, user: str) -> str:
        import queue

        q = queue.Queue()
        self.slash_received.emit(text, user, q)
        try:
            return q.get(timeout=25)
        except queue.Empty:
            return "No answer from the bot (busy?)."

    def _slash_loop(self):
        try:
            import discord
            from discord import app_commands
        except ImportError:
            _discord_log("slash commands: discord.py not installed (pip install discord.py), only ! commands work")
            return
        import asyncio

        ctl = self
        client = discord.Client(intents=discord.Intents.default())
        tree = app_commands.CommandTree(client)

        async def answer(inter: "discord.Interaction", text: str):
            reply = await asyncio.to_thread(ctl._slash_run, text, str(inter.user.id))
            chunks = [reply[i : i + 1900] for i in range(0, len(reply), 1900)] or ["Done."]
            await inter.followup.send(chunks[0], ephemeral=True)
            for c in chunks[1:]:
                await inter.followup.send(c, ephemeral=True)

        async def farmer_names(inter, current: str):
            cur = current.lower()
            return [app_commands.Choice(name=n, value=n) for n in ctl._controllers if cur in n.lower()][:25]

        def simple(name: str, desc: str, cmd: str):
            @tree.command(name=name, description=desc)
            async def _cmd(inter: discord.Interaction):
                await inter.response.defer(ephemeral=True, thinking=True)
                await answer(inter, cmd)

        simple("status", "What is running, clears and losses", "!status")
        simple("stop", "Stop every farmer", "!stop")
        simple("help", "Short list of commands", "!help")
        simple("restartfarmer", "Restart the running farmer with the same options", "!restartfarmer")

        @tree.command(name="start", description="Start a farmer: pick it, then give all answers in one line")
        @app_commands.describe(farmer="Which farmer", answers="Numbers in order, e.g. 3 1 1 1 9.3 2 2 (leave empty to see the questions)")
        @app_commands.autocomplete(farmer=farmer_names)
        async def _start(inter: discord.Interaction, farmer: str, answers: str = ""):
            await inter.response.defer(ephemeral=True, thinking=True)
            await answer(inter, f"/start {farmer.replace(' ', '')} {answers}".strip())

        @tree.command(name="live", description="Game picture that refreshes every few seconds, in your DMs")
        @app_commands.describe(minutes="How long (default 15, max 60); 0 stops it")
        async def _live(inter: discord.Interaction, minutes: int = 15):
            await inter.response.defer(ephemeral=True, thinking=True)
            await answer(inter, "!live stop" if minutes <= 0 else f"!live {minutes}")

        @tree.command(name="screen", description="Look at or touch the game (pictures go to your DMs)")
        @app_commands.describe(
            action="What to do",
            button="Button name for click / find / buttons (e.g. battle_menu, or a word to filter)",
            x="x from the grid picture (tap)",
            y="y from the grid picture (tap)",
        )
        @app_commands.choices(
            action=[
                app_commands.Choice(name="screenshot", value="screenshot"),
                app_commands.Choice(name="grid (pixel numbers)", value="grid"),
                app_commands.Choice(name="click a button", value="click"),
                app_commands.Choice(name="find a button (no click)", value="find"),
                app_commands.Choice(name="tap x y", value="tap"),
                app_commands.Choice(name="list buttons", value="buttons"),
            ]
        )
        async def _screen(inter: discord.Interaction, action: str, button: str = "", x: int = -1, y: int = -1):
            await inter.response.defer(ephemeral=True, thinking=True)
            if action == "tap":
                cmd = f"!tap {x} {y}" if x >= 0 and y >= 0 else "!tap"
            elif action in ("click", "find", "buttons"):
                cmd = f"!{action} {button}".strip()
            else:
                cmd = f"!{action}"
            await answer(inter, cmd)

        # ── /panel: the AutoFarmers window, as Discord dropdowns and buttons ──
        PER_PAGE = 2  # option dropdowns per page (Discord allows 5 rows: section + farmer + 2 options + buttons)

        def sections():
            return ctl._farmer_sections()

        def section_of(name, prefer_favorites=True):
            for title, names in sections():
                if name in names and (prefer_favorites or not title.startswith("★")):
                    return title
            return sections()[0][0]
        TYPE_VALUE = "__type__"

        def label_of(a):
            return (a.get("label") or a["name"].lstrip("-"))[:100]

        def state_of(name):  # GUI thread
            c = ctl._controllers[name]
            snap = c.get_status_snapshot()
            return {
                "args": c.farmer["args"],
                "values": c.get_arg_values(),
                "running": c.is_running,
                "paused": c.is_paused,
                "clears": snap.session_clears,
                "losses": snap.session_losses,
                "start": snap.session_start_time,
                "others": [n for n in ctl._running() if n != name],
            }

        def image_file(name):
            fn = FARMER_IMAGES.get(name)
            path = os.path.join(_GUI_IMAGES_DIR, fn) if fn else ""
            if path and os.path.exists(path):
                return discord.File(path, filename="farmer" + os.path.splitext(fn)[1].lower())
            return None

        def make_embed(name, st, img):
            if st["running"]:
                up = ""
                if st["start"] is not None:
                    secs = int(time.monotonic() - st["start"])
                    up = f" · up {secs // 3600}h{(secs % 3600) // 60:02d}m"
                head = "⏸️ **Paused**" if st["paused"] else "🟢 **Running**"
                desc = f"{head} · {st['clears']} clears · {st['losses']} losses{up}"
                color = 0xF0B232 if st["paused"] else 0x23A55A
            else:
                desc, color = "⚪ **Not running**", 0x5865F2
            if st["others"]:
                desc += "\nAlso running: " + ", ".join(st["others"])
            e = discord.Embed(title=f"🎮 {name}", description=desc, color=color)
            for a in st["args"]:
                e.add_field(name=label_of(a), value=f"`{ctl._fmt_value(st['values'].get(a['name']))}`"[:1024], inline=True)
            if img is not None:
                e.set_image(url=f"attachment://{img.filename}")
            e.set_footer(text="AutoFarmers · changes here also change the app · only you can see this")
            return e

        class TextModal(discord.ui.Modal):
            def __init__(self, panel, arg):
                super().__init__(title=label_of(arg)[:45])
                self.panel, self.arg = panel, arg
                self.box = discord.ui.TextInput(label=label_of(arg)[:45], required=True, max_length=100)
                self.add_item(self.box)

            async def on_submit(self, inter):
                c = ctl._controllers[self.panel.farmer]
                value = str(self.box.value).strip()
                await asyncio.to_thread(ctl._qt, lambda: c.set_arg_value(self.arg["name"], value))
                await self.panel.render(inter)

        class ArgSelect(discord.ui.Select):
            def __init__(self, panel, arg, current, row):
                self.panel, self.arg = panel, arg
                kind = arg["type"]
                opts, max_v = [], 1
                if kind == "dropdown":
                    opts = [discord.SelectOption(label=str(ch)[:100], value=str(ch)[:100], default=ch == current) for ch in arg["choices"][:25]]
                elif kind == "checkbox":
                    opts = [
                        discord.SelectOption(label="On", value="1", emoji="✅", default=bool(current)),
                        discord.SelectOption(label="Off", value="0", emoji="❌", default=not current),
                    ]
                elif kind == "multiselect":
                    labels = arg.get("labels") or arg["choices"]
                    cur = current or []
                    opts = [
                        discord.SelectOption(label=str(lab)[:100], value=str(ch)[:100], default=ch in cur)
                        for ch, lab in list(zip(arg["choices"], labels))[:25]
                    ]
                    max_v = len(opts)
                else:  # text: current value, the default, or type one
                    seen = []
                    for v in (current, arg.get("default")):
                        if v not in (None, "") and str(v) not in seen:
                            seen.append(str(v))
                    opts = [discord.SelectOption(label=v[:100], value=v[:100], default=(v == str(current))) for v in seen]
                    opts.append(discord.SelectOption(label="Type a value…", value=TYPE_VALUE, emoji="✏️"))
                super().__init__(placeholder=label_of(arg)[:150], options=opts, min_values=1, max_values=max_v, row=row)

            async def callback(self, inter):
                kind, name = self.arg["type"], self.arg["name"]
                if kind == "text" and self.values[0] == TYPE_VALUE:
                    await inter.response.send_modal(TextModal(self.panel, self.arg))
                    return
                if kind == "checkbox":
                    value = self.values[0] == "1"
                elif kind == "multiselect":
                    value = [ch for ch in self.arg["choices"] if ch in self.values]
                else:
                    value = self.values[0]
                c = ctl._controllers[self.panel.farmer]
                await asyncio.to_thread(ctl._qt, lambda: c.set_arg_value(name, value))
                await self.panel.render(inter)

        class SectionSelect(discord.ui.Select):
            def __init__(self, panel):
                self.panel = panel
                opts = []
                for title, names in sections()[:25]:
                    running = any(ctl._controllers[n].is_running for n in names)
                    opts.append(discord.SelectOption(
                        label=title.replace("★ ", "")[:100], value=title[:100], default=title == panel.section,
                        emoji="⭐" if title.startswith("★") else ("🟢" if running else None),
                        description=", ".join(names)[:100],
                    ))
                super().__init__(placeholder="Section", options=opts, row=0)

            async def callback(self, inter):
                self.panel.section = self.values[0]
                names = dict(sections()).get(self.panel.section, [])
                if names and self.panel.farmer not in names:
                    self.panel.farmer, self.panel.page = names[0], 0
                    await self.panel.render(inter, new_image=True)
                else:
                    await self.panel.render(inter)

        class FarmerSelect(discord.ui.Select):
            def __init__(self, panel):
                self.panel = panel
                names = dict(sections()).get(panel.section) or list(ctl._controllers)
                opts = [
                    discord.SelectOption(label=n[:100], value=n[:100], default=n == panel.farmer,
                                         emoji="🟢" if ctl._controllers[n].is_running else None)
                    for n in names[:25]
                ]
                super().__init__(placeholder="Farmer", options=opts, row=1)

            async def callback(self, inter):
                self.panel.farmer, self.panel.page = self.values[0], 0
                await self.panel.render(inter, new_image=True)

        class Panel(discord.ui.View):
            def __init__(self, farmer):
                super().__init__(timeout=None)
                self.farmer, self.page = farmer, 0
                self.section = section_of(farmer)

            async def interaction_check(self, inter) -> bool:
                if str(inter.user.id) in ctl._allowed:
                    return True
                await inter.response.send_message("You're not allowed to control this bot.", ephemeral=True)
                return False

            def build(self, st):
                self.clear_items()
                self.add_item(SectionSelect(self))
                self.add_item(FarmerSelect(self))
                args = st["args"]
                pages = max(1, -(-len(args) // PER_PAGE))
                self.page %= pages
                for i, a in enumerate(args[self.page * PER_PAGE : (self.page + 1) * PER_PAGE]):
                    self.add_item(ArgSelect(self, a, st["values"].get(a["name"]), row=2 + i))
                if pages > 1:
                    b = discord.ui.Button(label=f"Options {self.page + 1}/{pages}", emoji="▶️", style=discord.ButtonStyle.secondary, row=4)
                    b.callback = self.next_page
                    self.add_item(b)
                specs = [
                    ("Start", "▶️", discord.ButtonStyle.success, self.start, st["running"]),
                    ("Stop", "⏹️", discord.ButtonStyle.danger, self.stop, not (st["running"] or st["others"])),
                    ("Resume" if st["paused"] else "Pause", "⏯️", discord.ButtonStyle.primary, self.pause, not st["running"]),
                    ("Live", "📺", discord.ButtonStyle.secondary, self.live, False),
                ]
                for label, emoji, style, cb, disabled in specs:
                    b = discord.ui.Button(label=label, emoji=emoji, style=style, disabled=disabled, row=4)
                    b.callback = cb
                    self.add_item(b)

            async def snapshot(self):
                return await asyncio.to_thread(ctl._qt, lambda: state_of(self.farmer))

            async def render(self, inter, new_image=False):
                st = await self.snapshot()
                self.build(st)
                img = image_file(self.farmer) if new_image else None
                embed = make_embed(self.farmer, st, img if new_image else self._img_ref())
                if new_image:
                    self.img_name = img.filename if img else None
                    await inter.response.edit_message(embed=embed, view=self, attachments=[img] if img else [])
                else:
                    await inter.response.edit_message(embed=embed, view=self)

            def _img_ref(self):
                class _Ref:  # reuse the picture already on the message
                    filename = getattr(self, "img_name", None)
                return _Ref if _Ref.filename else None

            async def rerender_later(self, inter, delay=3.0):
                await asyncio.sleep(delay)
                try:
                    st = await self.snapshot()
                    self.build(st)
                    await inter.edit_original_response(embed=make_embed(self.farmer, st, self._img_ref()), view=self)
                except Exception:
                    pass

            async def next_page(self, inter):
                self.page += 1
                await self.render(inter)

            async def start(self, inter):
                name = self.farmer

                def go():
                    ctl._stop_all()
                    QTimer.singleShot(2000, lambda n=name: ctl._start(n))

                await asyncio.to_thread(ctl._qt, go)
                await self.render(inter)
                asyncio.create_task(self.rerender_later(inter, 3.5))

            async def stop(self, inter):
                await asyncio.to_thread(ctl._qt, lambda: ctl._stop_all(go_home=True))
                await self.render(inter)
                asyncio.create_task(self.rerender_later(inter, 2.0))

            async def pause(self, inter):
                c = ctl._controllers[self.farmer]
                await asyncio.to_thread(ctl._qt, c.toggle_pause)
                await self.render(inter)

            async def live(self, inter):
                await inter.response.send_message("📺 Live view is coming to your DMs (15 min, `/live 0` stops it).", ephemeral=True)
                await asyncio.to_thread(ctl._slash_run, "!live", str(inter.user.id))

        @tree.command(name="panel", description="Control panel: the AutoFarmers window with dropdowns and buttons (only you see it)")
        @app_commands.autocomplete(farmer=farmer_names)
        async def _panel(inter: discord.Interaction, farmer: str = ""):
            if str(inter.user.id) not in ctl._allowed:
                await inter.response.send_message("You're not allowed to control this bot.", ephemeral=True)
                return
            await inter.response.defer(ephemeral=True, thinking=True)
            names = list(ctl._controllers)
            running = await asyncio.to_thread(ctl._qt, ctl._running)
            pick = farmer if farmer in names else (running[0] if running else names[0])
            view = Panel(pick)
            st = await view.snapshot()
            view.build(st)
            img = image_file(pick)
            view.img_name = img.filename if img else None
            kwargs = {"embed": make_embed(pick, st, img), "view": view, "ephemeral": True}
            if img:
                kwargs["file"] = img
            await inter.followup.send(**kwargs)

            async def keep_fresh():  # status line updates by itself for ~14 min
                for _ in range(28):
                    await asyncio.sleep(30)
                    try:
                        st2 = await view.snapshot()
                        view.build(st2)
                        await inter.edit_original_response(embed=make_embed(view.farmer, st2, view._img_ref()), view=view)
                    except Exception:
                        return

            asyncio.create_task(keep_fresh())

        @client.event
        async def on_ready():
            try:
                # Global commands work in the server AND in DMs with the bot.
                synced = await tree.sync()
                _discord_log(f"slash commands: {len(synced)} ready (server + DMs)")
            except Exception as exc:
                _discord_log(f"slash commands: sync failed {exc!r} (re-invite the bot with the applications.commands scope)")

        try:
            asyncio.run(client.start(self._token))
        except Exception as exc:
            _discord_log(f"slash commands: stopped {exc!r}")

    # ── commands (Qt thread) ──
    def _find_farmer(self, query: str):
        q = re.sub(r"[^a-z0-9]", "", query.lower())
        names = list(self._controllers)
        for n in names:
            if re.sub(r"[^a-z0-9]", "", n.lower()) == q:
                return n
        for n in names:  # "demon" -> Demon Farmer, "bird" -> Bird Farmer
            if re.sub(r"[^a-z0-9]", "", n.lower()) == q + "farmer":
                return n
        if q == "indura":
            return "Demon Farmer" if "Demon Farmer" in names else None
        hits = [n for n in names if q and q in re.sub(r"[^a-z0-9]", "", n.lower())]
        return hits[0] if len(hits) == 1 else (hits if hits else None)

    def _running(self):
        return [n for n, c in self._controllers.items() if c.is_running]

    def _stop_all(self, go_home: bool = False):
        stopped = self._running()
        for n in stopped:
            self._controllers[n].stop(go_home=go_home)
        return stopped

    def _start(self, name: str, overrides: dict | None = None):
        c = self._controllers[name]
        values = c.get_arg_values()
        if overrides:
            values.update(overrides)
        c.start(values)

    # ── restart / update ──
    def _restart_farmer(self) -> str:
        """Stop the running farmer(s) and start them again with the same options."""
        names = self._running()
        if not names:
            last = FarmerController.last_started
            if not last or last not in self._controllers:
                return "Nothing is running and no farmer was started yet, so there's nothing to restart."
            names = [last]
        for n in names:
            if self._controllers[n].is_running:
                self._controllers[n].stop()
        for i, n in enumerate(names):
            QTimer.singleShot(2000 + i * 1500, lambda n=n: self._start(n))
        return f"↻ Restarting {', '.join(names)} in 2 s with the same options."

    def _update_and_restart(self) -> str:
        """Stop farmers, close the app, run sync.bat (unattended), reopen the app and resume the same farmer(s)."""
        import subprocess

        if getattr(self, "_updating", False):
            return "Already updating, hang on."
        helper = os.path.join(_BASE_DIR, "update_restart.py")
        sync_bat = os.path.join(os.path.dirname(_BASE_DIR), "sync.bat")
        if not os.path.isfile(helper):
            return "Can't update: scripts\\update_restart.py is missing."
        if not os.path.isfile(sync_bat):
            return "Can't update: sync.bat is missing next to the scripts folder."
        running = self._running()
        data = {
            "ts": time.time(),
            "sync": True,
            "farmers": [{"name": n, "values": self._controllers[n].get_arg_values()} for n in running],
            "reply_to": self._reply_to or self._channel,
        }
        try:
            os.makedirs(os.path.dirname(_RESUME_FILE), exist_ok=True)
            with open(_RESUME_FILE, "w", encoding="utf-8") as fh:
                json.dump(data, fh, default=str)
        except OSError as exc:
            return f"Can't update: couldn't save what to resume ({exc!r})."
        for n in running:
            self._controllers[n].stop()
        self._updating = True

        def launch():
            python = "py" if getattr(sys, "frozen", False) else sys.executable
            args = [python, "-u", helper, "--pid", str(os.getpid()), "--sync-bat", sync_bat,
                    "--relaunch", json.dumps(_relaunch_command()), "--cwd", _BASE_DIR]
            base = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            try:
                try:  # break away from the app's job so closing the app doesn't close the updater
                    subprocess.Popen(args, cwd=_BASE_DIR, close_fds=True,
                                     creationflags=base | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0))
                except OSError:
                    subprocess.Popen(args, cwd=_BASE_DIR, close_fds=True, creationflags=base)
            except Exception as exc:
                self._updating = False
                try:
                    os.remove(_RESUME_FILE)
                except OSError:
                    pass
                _discord_log(f"update: couldn't start the updater: {exc!r}")
                self._say(f"❌ Couldn't start the updater ({exc!r}). Restarting {', '.join(running)} as it was." if running
                          else f"❌ Couldn't start the updater ({exc!r}).")
                for i, n in enumerate(running):
                    QTimer.singleShot(1000 + i * 1500, lambda n=n: self._start(n))
                return
            _discord_log("update: updater started, closing the app")
            QApplication.instance().quit()

        QTimer.singleShot(4000, launch)  # time for this reply to reach Discord / the phone first
        what = f"Stopped {', '.join(running)}. " if running else ""
        back = f"then resumes {', '.join(running)}" if running else "nothing was running, so no farmer is started after"
        return (f"🔄 {what}Updating: AutoFarmers closes in 4 s, runs sync, reopens and {back}. "
                "I'll message you when it's back (usually under a minute).")

    _OPTION_ALIASES = {
        "dailies": "--do-dailies", "diff": "--indura-diff", "difficulty": "--indura-diff",
        "variant": "--indura-variant", "sleep": "--time-to-sleep", "wait": "--time-to-sleep",
        "pvp": "--daily-pvp", "dailypvp": "--daily-pvp", "demons": "--demons-to-farm",
    }

    def _find_arg(self, controller, key: str):
        key = key.lower().lstrip("-")
        args = controller.farmer["args"]
        wanted = self._OPTION_ALIASES.get(key)
        if wanted:
            for a in args:
                if a["name"] == wanted:
                    return a
        for a in args:  # exact name, then "...-key"
            n = a["name"].lstrip("-").lower()
            if n == key:
                return a
        for a in args:
            n = a["name"].lstrip("-").lower()
            if n.endswith("-" + key) or key in n.split("-"):
                return a
        return None

    def _parse_value(self, arg: dict, raw: str):
        raw = raw.strip()
        kind = arg["type"]
        if kind == "checkbox":
            low = raw.lower()
            if low in ("on", "true", "yes", "y", "1", "enable", "enabled"):
                return True, None
            if low in ("off", "false", "no", "n", "0", "disable", "disabled"):
                return False, None
            return None, f"{arg['name']}: use on or off"
        if kind == "dropdown":
            for c in arg["choices"]:
                if c.lower() == raw.lower():
                    return c, None
            return None, f"{arg['name']}: choose one of " + ", ".join(arg["choices"])
        if kind == "multiselect":
            labels = arg.get("labels") or arg["choices"]
            out = []
            for w in re.split(r"[,\s]+", raw.lower()):
                if not w:
                    continue
                hit = None
                for c, lab in zip(arg["choices"], labels):
                    cl = c.lower()
                    if w in (cl, lab.lower(), cl.replace("_demon", "").replace("_", "-"), cl.replace("_demon", "")):
                        hit = c
                        break
                if hit is None:
                    nice = ", ".join(c.replace("_demon", "") for c in arg["choices"])
                    return None, f"{arg['name']}: '{w}' is not valid; use {nice}"
                if hit not in out:
                    out.append(hit)
            if not out:
                return None, f"{arg['name']}: give at least one value"
            return out, None
        return raw, None  # text

    def _split_options(self, text: str):
        """'bird farmer dailies=off clears=50' -> ('bird farmer', {'dailies': 'off', 'clears': '50'})"""
        pat = re.compile(r"([A-Za-z][\w-]*)\s*=\s*(.*?)(?=\s+[A-Za-z][\w-]*\s*=|$)")
        opts = {m.group(1): m.group(2) for m in pat.finditer(text)}
        name = pat.sub("", text).strip()
        return name, opts

    def _resolve_options(self, controller, opts: dict):
        values, errors = {}, []
        for key, raw in opts.items():
            a = self._find_arg(controller, key)
            if a is None:
                errors.append(f"'{key}' is not an option here (see `!options {controller.farmer['name']}`)")
                continue
            v, err = self._parse_value(a, raw)
            if err:
                errors.append(err)
            else:
                values[a["name"]] = v
        return values, errors

    def _options_text(self, controller) -> str:
        cur = controller.get_arg_values()
        lines = [f"**{controller.farmer['name']}** options (current value in brackets):"]
        for a in controller.farmer["args"]:
            key = a["name"].lstrip("-")
            v = cur.get(a["name"])
            if isinstance(v, list):
                v = ", ".join(x.replace("_demon", "") for x in v)
            extra = ""
            if a["type"] == "dropdown":
                extra = " - " + " / ".join(a["choices"])
            elif a["type"] == "checkbox":
                extra = " - on / off"
            elif a["type"] == "multiselect":
                extra = " - " + ", ".join(c.replace("_demon", "") for c in a["choices"])
            lines.append(f"`{key}` [{v}]{extra}")
        lines.append("Example: `!start " + controller.farmer["name"].lower() + " " + (controller.farmer["args"][0]["name"].lstrip("-") + "=...") + "`")
        return "\n".join(lines)

    def _on_command(self, text: str, author: str):
        try:
            if author not in self._allowed:
                if text.startswith("!"):
                    _discord_log(f"remote control: ignored command from user {author}")
                return
            self._reply_to = self._dm.get(author) or self._channel  # private reply in DMs
            if self._wiz is not None and time.time() - self._wiz["ts"] > 300:
                self._wiz, self._wiz_active = None, False
            if self._wiz is not None and not text.startswith("!"):
                self._say(self._wizard_step(text))
                return
            if not text.startswith("!"):
                return
            if self._wiz is not None:  # a new command replaces the unfinished guided start
                self._wiz, self._wiz_active = None, False
            parts = text[1:].split(None, 1)
            cmd = parts[0].lower() if parts else ""
            arg = parts[1].strip() if len(parts) > 1 else ""
            reply = self._run_command(cmd, arg)
            if reply:  # screen commands reply on their own (with a picture) and return None
                self._say(reply)
        except Exception as exc:
            self._say(f"Error: {exc!r}")

    # ── screen commands: look at the game and click where you tell it ──
    def _send_pictures(self, text: str, pictures: list, channel: str | None = None):
        """Post a message with PNG pictures: pictures = [(filename, BGR image), ...]."""
        import json as _json

        import cv2

        files = {}
        for i, (fname, img) in enumerate(pictures):
            ok, buf = cv2.imencode(".png", img)
            if ok:
                files[f"files[{i}]"] = (fname, buf.tobytes(), "image/png")
        try:
            r = self._api(
                "POST",
                f"/channels/{self._target(channel)}/messages",
                data={"payload_json": _json.dumps({"content": text[:1900]})},
                files=files,
            )
            if r.status_code >= 300:
                _discord_log(f"remote control: picture post HTTP {r.status_code} {r.text[:150]}")
        except Exception as exc:
            _discord_log(f"remote control: picture post failed: {exc!r}")

    def _screen_job(self, fn):
        """Run a screen command off the GUI thread; any error is sent back to Discord."""

        target = self._target()

        def _go():
            self._tl.ch = target
            try:
                fn()
            except Exception as exc:
                self._say(f"Screen command failed: {exc!r}")

        threading.Thread(target=_go, daemon=True).start()

    @staticmethod
    def _norm(text: str) -> str:
        return re.sub(r"[^a-z0-9]", "", text.lower())

    def _all_buttons(self) -> dict:
        """Every picture the farmers already know, by variable name, from utilities/vision_images.py."""
        if getattr(self, "_buttons", None) is None:
            import utilities.vision_images as vio
            from utilities.vision import Vision

            self._buttons = {n: v for n, v in vars(vio).items() if isinstance(v, Vision) and not n.startswith("_")}
        return self._buttons

    def _lookup_button(self, query: str):
        """Returns (name, Vision) or (None, message)."""
        buttons = self._all_buttons()
        q = self._norm(query)
        if not q:
            return None, "Say which button, e.g. `!click battle_menu`. See `!buttons`."
        for n, v in buttons.items():
            if self._norm(n) == q or self._norm(v.image_name) == q:
                return n, v
        hits = sorted(n for n, v in buttons.items() if q in self._norm(n) or q in self._norm(v.image_name))
        if len(hits) == 1:
            return hits[0], buttons[hits[0]]
        if hits:
            shown = ", ".join(f"`{h}`" for h in hits[:25])
            more = f" (+{len(hits) - 25} more)" if len(hits) > 25 else ""
            return None, f"'{query}' matches several: {shown}{more}. Use the exact name."
        return None, f"No button called '{query}'. Try `!buttons {query[:4]}`."

    @staticmethod
    def _draw_box(img, rect, label: str, color=(0, 0, 255)):
        import cv2

        out = img.copy()
        x, y, w, h = [int(v) for v in rect]
        cv2.rectangle(out, (x, y), (x + w, y + h), color, 3)
        cx, cy = x + w // 2, y + h // 2
        cv2.drawMarker(out, (cx, cy), color, cv2.MARKER_CROSS, 24, 3)
        ty = y - 8 if y > 24 else y + h + 22
        cv2.putText(out, label, (x, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(out, label, (x, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2, cv2.LINE_AA)
        return out

    @staticmethod
    def _draw_grid(img, step: int = 100):
        import cv2

        out = img.copy()
        h, w = out.shape[:2]
        for x in range(0, w, step):
            cv2.line(out, (x, 0), (x, h), (0, 255, 255), 1)
            cv2.putText(out, str(x), (x + 3, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
        for y in range(0, h, step):
            cv2.line(out, (0, y), (w, y), (0, 255, 255), 1)
            cv2.putText(out, str(y), (3, y + 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
        return out

    def _match(self, vision, screenshot, threshold: float):
        """Returns (rect or None, best score or None)."""
        rect, score = vision.find_with_confidence(screenshot, threshold=threshold)
        if rect is not None and len(rect):
            return rect, score
        _, best = vision.find_with_confidence(screenshot, threshold=0.0)  # how close it got, for the reply
        return None, best

    def _screen_busy(self) -> str | None:
        running = self._running()
        if running:
            return f"{', '.join(running)} is running, so I won't click and get in its way. `!stop` it first."
        return None

    @staticmethod
    def _parse_name_and_threshold(arg: str, default: float = 0.7):
        parts = arg.split()
        if len(parts) > 1:
            try:
                t = float(parts[-1])
                if 0 < t <= 1:
                    return " ".join(parts[:-1]), t
            except ValueError:
                pass
        return arg, default

    def _cmd_screenshot(self, grid: bool):
        from utilities.capture_window import capture_window

        shot, _ = capture_window()
        if shot is None:
            self._say("I can't see the game window.")
            return
        if grid:
            self._send_pictures(
                "Game with a grid (numbers are pixels). Click a spot with `!tap x y`.",
                [("grid.png", self._draw_grid(shot))],
            )
        else:
            self._send_pictures("Here's the game right now.", [("game.png", shot)])

    def _cmd_find(self, arg: str, do_click: bool):
        from utilities.capture_window import capture_window
        from utilities.utilities import click_im

        query, threshold = self._parse_name_and_threshold(arg)
        name, vision = self._lookup_button(query)
        if name is None:
            self._say(vision)
            return
        if do_click:
            busy = self._screen_busy()
            if busy:
                self._say(busy)
                return
        shot, window_location = capture_window()
        if shot is None:
            self._say("I can't see the game window.")
            return
        rect, score = self._match(vision, shot, threshold)
        if rect is None:
            best = f"best match only {score:.0%}" if score is not None else "no match"
            self._send_pictures(
                f"❌ Can't see `{name}` on screen ({best}, need {threshold:.0%}). "
                f"If it IS there, try `!{'click' if do_click else 'find'} {name} 0.6`.",
                [("not_found.png", shot)],
            )
            return
        pct = f"{score:.0%}" if score is not None else "match"
        marked = self._draw_box(shot, rect, f"{name} {pct}")
        if not do_click:
            self._send_pictures(f"🔍 Found `{name}` ({pct}). Nothing clicked.", [("found.png", marked)])
            return
        click_im(rect, window_location)
        time.sleep(1.5)  # let the game react before the second picture
        after, _ = capture_window()
        pics = [("1_clicked_here.png", marked)]
        if after is not None:
            pics.append(("2_after.png", after))
        self._send_pictures(f"✅ Clicked `{name}` ({pct}). First picture: where I clicked. Second: what it looks like now.", pics)

    def _cmd_tap(self, arg: str):
        from utilities.capture_window import capture_window
        from utilities.utilities import click_im

        nums = re.findall(r"-?\d+", arg)
        if len(nums) != 2:
            self._say("Use `!tap x y` with numbers from `!grid`, e.g. `!tap 270 800`.")
            return
        busy = self._screen_busy()
        if busy:
            self._say(busy)
            return
        x, y = int(nums[0]), int(nums[1])
        shot, window_location = capture_window()
        if shot is None:
            self._say("I can't see the game window.")
            return
        h, w = shot.shape[:2]
        if not (0 <= x < w and 0 <= y < h):
            self._say(f"({x}, {y}) is outside the game window ({w} x {h}).")
            return
        marked = self._draw_box(shot, (x - 15, y - 15, 30, 30), f"tap {x},{y}")
        click_im((x, y), window_location)
        time.sleep(1.5)
        after, _ = capture_window()
        pics = [("1_tapped_here.png", marked)]
        if after is not None:
            pics.append(("2_after.png", after))
        self._send_pictures(f"✅ Tapped ({x}, {y}).", pics)

    # ── !live: one Discord message whose picture keeps refreshing ──
    LIVE_INTERVAL_SECONDS = 4
    LIVE_MAX_MINUTES = 15

    def _cmd_live(self, arg: str) -> str | None:
        a = arg.strip().lower()
        live = getattr(self, "_live", None)
        if a in ("stop", "off", "end"):
            if live is None:
                return "Live view isn't on."
            live.set()
            return None  # the live loop posts its own goodbye
        if live is not None and not live.is_set():
            return "Live view is already on. `!live stop` to end it."
        minutes = self.LIVE_MAX_MINUTES
        if a.isdigit():
            minutes = max(1, min(60, int(a)))
        stop = threading.Event()
        self._live = stop
        threading.Thread(target=self._live_loop, args=(stop, minutes, self._target()), daemon=True).start()
        return None

    def _live_loop(self, stop, minutes: int, ch: str):
        self._tl.ch = ch
        import json as _json

        import cv2

        from utilities.capture_window import capture_window

        def _jpg(img):
            h, w = img.shape[:2]
            if w > 540:  # keep uploads small so refreshes stay quick
                img = cv2.resize(img, (540, int(h * 540 / w)))
            ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 70])
            return buf.tobytes() if ok else None

        def _caption(extra: str = ""):
            running = self._running()
            doing = ", ".join(running) if running else "nothing running"
            return f"🔴 **LIVE** ({doing}) - updated {datetime.datetime.now():%H:%M:%S}{extra}\n`!live stop` to end"

        msg_id = None
        end_at = time.time() + minutes * 60
        try:
            while not stop.is_set() and time.time() < end_at:
                t0 = time.time()
                try:
                    shot, _ = capture_window()
                except Exception:
                    shot = None
                data = _jpg(shot) if shot is not None else None
                if data is None:
                    if msg_id is None:
                        self._say("Live view: I can't see the game window.")
                        return
                    stop.wait(self.LIVE_INTERVAL_SECONDS)
                    continue
                files = {"files[0]": ("live.jpg", data, "image/jpeg")}
                if msg_id is None:
                    payload = {"content": _caption(f", stops by itself after {minutes} min")}
                    r = self._api("POST", f"/channels/{ch}/messages",
                                  data={"payload_json": _json.dumps(payload)}, files=files)
                    if r.status_code >= 300:
                        _discord_log(f"live: start HTTP {r.status_code} {r.text[:150]}")
                        self._say(f"Live view couldn't start (HTTP {r.status_code}).")
                        return
                    msg_id = r.json().get("id")
                else:
                    # attachments=[] drops the old picture, files[0] is the new one
                    payload = {"content": _caption(), "attachments": []}
                    r = self._api("PATCH", f"/channels/{ch}/messages/{msg_id}",
                                  data={"payload_json": _json.dumps(payload)}, files=files)
                    if r.status_code == 429:
                        stop.wait(float(r.json().get("retry_after", 5)) + 0.5)
                        continue
                    if r.status_code == 404:  # someone deleted the live message
                        return
                    if r.status_code >= 300:
                        _discord_log(f"live: update HTTP {r.status_code} {r.text[:150]}")
                stop.wait(max(0.5, self.LIVE_INTERVAL_SECONDS - (time.time() - t0)))
        except Exception as exc:
            _discord_log(f"live: error {exc!r}")
            self._say(f"Live view stopped: {exc!r}")
        finally:
            stop.set()
            if msg_id is not None:
                try:
                    self._api("PATCH", f"/channels/{ch}/messages/{msg_id}",
                              json={"content": f"⚫ Live view ended {datetime.datetime.now():%H:%M:%S} (last picture below)."})
                except Exception:
                    pass

    def _cmd_buttons(self, arg: str) -> str:
        names = sorted(self._all_buttons())
        q = self._norm(arg)
        if q:
            names = [n for n in names if q in self._norm(n)]
            if not names:
                return f"No buttons with '{arg}' in the name."
        if len(names) > 120:
            return (
                f"I know {len(names)} buttons, too many to list. Narrow it down: `!buttons battle`, "
                "`!buttons ok`, `!buttons tavern`..."
            )
        return f"**Buttons{' with ' + arg if arg else ''}** ({len(names)}):\n" + ", ".join(f"`{n}`" for n in names)

    # ── guided "!start" ──
    def _wiz_touch(self):
        self._wiz["ts"] = time.time()
        self._wiz_active = True

    def _wizard_begin(self, preset: str = "") -> str:
        # numbered in the same order as the sections, so the numbers read 1, 2, 3... down the list
        names = [n for _, members in self._farmer_sections(favorites=False) for n in members]
        self._wiz = {"stage": "farmer", "names": names, "ts": time.time()}
        self._wiz_active = True
        if preset:  # "!start 3" skips the farmer list
            return self._wizard_step(preset)
        lines = ["**Which farmer?** Reply with a number (`cancel` to stop)"]
        number = {n: i for i, n in enumerate(names, 1)}
        for title, members in self._farmer_sections(favorites=False):
            lines.append(f"__{title}__  " + "  ".join(f"`{number[n]}` {n}" for n in members))
        return "\n".join(lines)

    def _farmer_sections(self, favorites: bool = True) -> list:
        """[(section title, [farmer names])], same sections as the app's sidebar."""
        out = []
        if favorites:
            favs = [n for n in load_sidebar_prefs().get("favorites", []) if n in self._controllers]
            if favs:
                out.append(("★ Favorites", favs))
        farmers = [c.farmer for c in self._controllers.values()]
        out += [(title, [f["name"] for f in members]) for title, members in grouped_farmers(farmers)]
        return out

    @staticmethod
    def _fmt_value(v) -> str:
        if isinstance(v, bool):
            return "on" if v else "off"
        if isinstance(v, list):
            return ",".join(x.replace("_demon", "") for x in v) or "-"
        return str(v)

    def _wiz_all_prompt(self) -> str:
        """Every option of the chosen farmer in one message; the reply is one answer per option, in order."""
        c = self._controllers[self._wiz["farmer"]]
        cur = c.get_arg_values()
        lines = [f"**{self._wiz['farmer']}** - answer every question in ONE message, in order, separated by spaces."]
        example = []
        for q, a in enumerate(c.farmer["args"], 1):
            label = a.get("label") or a["name"].lstrip("-")
            now = self._fmt_value(cur.get(a["name"]))
            if a["type"] == "dropdown":
                opts = "  ".join(f"`{i}` {ch}" for i, ch in enumerate(a["choices"], 1))
                example.append("1")
            elif a["type"] == "checkbox":
                opts = "`1` on  `2` off"
                example.append("2")
            elif a["type"] == "multiselect":
                labels = a.get("labels") or a["choices"]
                opts = "  ".join(f"`{i}` {lab}" for i, lab in enumerate(labels, 1)) + "  (several: `1,3`)"
                example.append("1,3")
            else:
                opts = "type a value (no spaces)"
                example.append("inf" if "inf" in str(a.get("default", "")) else str(a.get("default", "x")) or "x")
            lines.append(f"**Q{q}. {label}** (now: {now})\n{opts}")
        lines.append(
            f"Reply like: `{' '.join(example)}`\n`.` keeps the current value for that question; "
            "answers you leave off at the end keep their current value. `cancel` to stop."
        )
        return "\n".join(lines)

    def _parse_all_answers(self, text: str):
        """Returns (values dict, error or None)."""
        c = self._controllers[self._wiz["farmer"]]
        args = c.farmer["args"]
        tokens = text.split()
        if len(tokens) > len(args):
            return None, f"You gave {len(tokens)} answers but there are only {len(args)} questions."
        values = {}
        for q, (a, tok) in enumerate(zip(args, tokens), 1):
            label = a.get("label") or a["name"].lstrip("-")
            low = tok.lower()
            if low in (".", "-", "keep", "skip"):
                continue
            if a["type"] == "dropdown":
                if low.isdigit() and 1 <= int(low) <= len(a["choices"]):
                    values[a["name"]] = a["choices"][int(low) - 1]
                    continue
                v, err = self._parse_value(a, tok)
            elif a["type"] == "checkbox":
                if low in ("1", "2"):
                    values[a["name"]] = low == "1"
                    continue
                v, err = self._parse_value(a, tok)
            elif a["type"] == "multiselect":
                picked, err = [], None
                for x in [x for x in low.split(",") if x]:
                    if x.isdigit() and 1 <= int(x) <= len(a["choices"]):
                        ch = a["choices"][int(x) - 1]
                        if ch not in picked:
                            picked.append(ch)
                    else:
                        v1, err = self._parse_value(a, x)
                        if err:
                            break
                        picked += [p for p in v1 if p not in picked]
                v = picked if picked and not err else None
                if v is None and not err:
                    err = "pick at least one"
            else:
                v, err = tok, None
            if err or v is None:
                return None, f"Q{q} ({label}): {err or 'not valid'}"
            values[a["name"]] = v
        return values, None

    def _wizard_step(self, text: str) -> str:
        w = self._wiz
        t = text.strip()
        low = t.lower()
        if low in ("cancel", "stop", "exit", "quit", "no"):
            self._wiz, self._wiz_active = None, False
            return "Okay, nothing changed."
        self._wiz_touch()
        if w["stage"] == "farmer":
            found = None
            if low.isdigit() and 1 <= int(low) <= len(w["names"]):
                found = w["names"][int(low) - 1]
            else:
                f = self._find_farmer(t)
                found = f if isinstance(f, str) else None
            if not found:
                return "I didn't get that. Reply with one of the numbers (or `cancel`)."
            w["farmer"] = found
            if not self._controllers[found].farmer["args"]:
                w["stage"] = "all"
                return self._wizard_step("go")
            w["stage"] = "all"
            return self._wiz_all_prompt()
        if w["stage"] == "all":
            values, err = ({}, None) if low in ("go", "start", "ok", "yes") else self._parse_all_answers(t)
            if err:
                return f"❌ {err}\nNothing started, send the answers again (or `cancel`)."
            name = w["farmer"]
            self._wiz, self._wiz_active = None, False
            c = self._controllers[name]
            final = c.get_arg_values()
            final.update(values)
            stopped = self._stop_all()
            QTimer.singleShot(2000, lambda n=name, v=dict(values): self._start(n, v))
            summary = "\n".join(
                f"{a.get('label') or a['name'].lstrip('-')}: {self._fmt_value(final.get(a['name']))}" for a in c.farmer["args"]
            )
            return (f"Stopped {', '.join(stopped)}. " if stopped else "") + f"✅ Starting **{name}** in 2 s with:\n{summary}"
        self._wiz, self._wiz_active = None, False
        return "Okay."

    def _run_command(self, cmd: str, arg: str) -> str:
        if cmd in ("help", "commands"):
            topic = arg.strip().lower()
            if topic.startswith("start"):
                return (
                    "**Starting a farmer**\n"
                    "`!start` pick a farmer, then answer all its options in one message: numbers in order, e.g. `2 2 1 1,3`\n"
                    "`!start 3` skip the list, go straight to farmer 3's questions\n"
                    "`!start <farmer> option=value ...` one line, e.g. `!start bird floor 4 clears=10`\n"
                    "`!options <farmer>` its options and current values"
                )
            if topic.startswith("screen"):
                return (
                    "**Screen** (pictures go to your DMs)\n"
                    "`!live [minutes]` refreshing picture, `!live stop` ends it\n"
                    "`!screenshot` · `!grid` (pixel numbers)\n"
                    "`!click <button>` · `!find <button>` (no click) · `!tap x y` · `!buttons [word]`\n"
                    "Add `0.6` after a button name to match less strictly."
                )
            return (
                "**Easiest:** `/panel` (the app, with buttons)\n"
                "**Farming:** `!start` `!stop` `!pause` `!resume` `!status` `!list`\n"
                "**Restart:** `!restartfarmer` same farmer, same options\n"
                "**Screen:** `!live` `!screenshot` `!click <button>` `!tap x y`\n"
                "More: `!help start` · `!help screen`"
            )
        if cmd == "list":
            lines = []
            for title, names in self._farmer_sections():
                shown = [("🟢 " if self._controllers[n].is_running else "") + n for n in names]
                lines.append(f"**{title}:** " + ", ".join(shown))
            return "\n".join(lines)
        if cmd == "status":
            running = self._running()
            if not running:
                return "Nothing is running."
            lines = []
            for n in running:
                c = self._controllers[n]
                snap = c.get_status_snapshot()
                up = ""
                if snap.session_start_time is not None:
                    secs = int(time.monotonic() - snap.session_start_time)
                    up = f", up {secs // 3600}h{(secs % 3600) // 60:02d}m"
                line = f"**{n}**{' (paused)' if snap.is_paused else ''}: {snap.session_clears} clears, {snap.session_losses} losses{up}"
                if n == "Demon Farmer":
                    line += _demon_rewards_text()
                    line += "\nDemons: " + ", ".join(c.get_arg_values().get("--demons-to-farm") or [])
                lines.append(line)
            return "\n".join(lines)
        if cmd == "stop":
            stopped = self._stop_all(go_home=True)
            return "Stopped " + ", ".join(stopped) + "." if stopped else "Nothing was running."
        if cmd == "pause" or cmd == "resume":
            done = []
            for n in self._running():
                c = self._controllers[n]
                if (cmd == "pause") != c.is_paused:
                    c.toggle_pause()
                    done.append(n)
            return (("Paused " if cmd == "pause" else "Resumed ") + ", ".join(done) + ".") if done else f"Nothing to {cmd}."
        if cmd == "options":
            found = self._find_farmer(arg) if arg else "Demonic Beast Rotation"
            if found is None or isinstance(found, list):
                return "Say which farmer: `!options bird farmer`. See `!list`."
            return self._options_text(self._controllers[found])
        if cmd == "menu" or (cmd == "start" and not arg):
            return self._wizard_begin()
        if cmd == "start" and arg.isdigit():
            return self._wizard_begin(arg)
        if cmd == "start":
            name_text, opts = self._split_options(arg)
            found = self._find_farmer(name_text)
            if found is None:
                return f"No farmer matches '{name_text}'. See `!list`."
            if isinstance(found, list):
                return "That matches several: " + ", ".join(found) + ". Be more specific."
            values, errors = self._resolve_options(self._controllers[found], opts)
            if errors:
                return "Not started:\n" + "\n".join(errors)
            stopped = self._stop_all()
            # give the game a moment after the old bot is killed, then start the new one
            QTimer.singleShot(2000, lambda n=found, v=values: self._start(n, v))
            shown = ", ".join(f"{k.lstrip('-')}={v if not isinstance(v, list) else ','.join(v)}" for k, v in values.items())
            return (f"Stopped {', '.join(stopped)}. " if stopped else "") + f"Starting {found} in 2 s" + (f" ({shown})." if shown else ".")
        if cmd in ("restartfarmer", "restart-farmer", "rf"):
            return self._restart_farmer()
        if cmd in ("update", "updaterestart", "update-restart"):
            return self._update_and_restart()
        if cmd in ("screenshot", "ss", "screen", "grid"):
            self._screen_job(lambda: self._cmd_screenshot(grid=cmd == "grid"))
            return None
        if cmd in ("find", "where"):
            self._screen_job(lambda: self._cmd_find(arg, do_click=False))
            return None
        if cmd in ("click", "go"):
            self._screen_job(lambda: self._cmd_find(arg, do_click=True))
            return None
        if cmd == "tap":
            self._screen_job(lambda: self._cmd_tap(arg))
            return None
        if cmd == "buttons":
            return self._cmd_buttons(arg)
        if cmd == "live":
            return self._cmd_live(arg)
        return "Unknown command. Try `!help`."





def _relaunch_as_admin_if_needed() -> bool:
    """The official 7DS PC game runs as administrator, and Windows then blocks a normal program from resizing its
    window or clicking in it ("Access denied"). If the GUI isn't admin, reopen it as admin (Windows asks once).
    True if the admin copy was started and this one should close; False to keep going as we are."""
    if os.name != "nt" or getattr(sys, "frozen", False):
        return False
    try:
        if ctypes.windll.shell32.IsUserAnAdmin():
            return False
        import subprocess

        entrypoint = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else os.path.abspath(__file__)
        params = subprocess.list2cmdline([entrypoint] + sys.argv[1:])
        # Run from the scripts folder, which the farmers need (they load images\ and models\ from there)
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, params, os.path.dirname(entrypoint), 1
        )
        if result > 32:
            return True
        print("Not running as administrator (the admin prompt was declined). Resizing and clicking in the game may fail.")
    except Exception as e:
        print(f"Could not restart as administrator: {e}")
    return False


def main():
    if _relaunch_as_admin_if_needed():
        sys.exit(0)
    app = QApplication(sys.argv)
    if CYBER:
        _cyber.load_fonts()
        _ui_font = QFont("Rajdhani")
        _ui_font.setPixelSize(15)
        app._cyber_polisher = _cyber.Polisher(C, app)
        app.installEventFilter(app._cyber_polisher)
    else:
        _ui_font = QFont("Segoe UI Variable Text")
        if not _ui_font.exactMatch():
            _ui_font = QFont("Segoe UI")
        _ui_font.setPixelSize(13)
    _ui_font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(_ui_font)
    app.setStyleSheet(APP_STYLESHEET)
    window = MainWindow()
    window._stop_hotkey = _StopHotkey(window._controllers, parent=window)
    window._discord_control = _DiscordControl(window._controllers, parent=window)
    window._remote_web = _RemoteWeb(window._discord_control, parent=window)
    window.show()
    QTimer.singleShot(3000, window._check_for_update_available)  # and every 10 minutes after that
    QTimer.singleShot(5000, lambda: _resume_after_restart(window))  # after "Update & restart"

    _apply_dark_title_bar(int(window.winId()), _ACTIVE_THEME != "light")
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
