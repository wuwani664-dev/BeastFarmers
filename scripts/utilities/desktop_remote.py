"""Whole-laptop remote control for the NaniBot app (used by phone_helper.py, works while AutoFarmers is closed).

Screen: MJPEG stream of the main screen (with the mouse pointer drawn in), as fast as it can capture.
Mouse: positions are fractions (0..1) of the main screen. Keyboard: Unicode text, or keys with Ctrl/Alt/Shift/Win.
"""
import ctypes
import threading
import time
from ctypes import wintypes

import cv2
import numpy as np

user32 = ctypes.windll.user32
try:  # real pixels, so clicks land where the picture shows
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

try:
    import mss  # fastest, if installed (pip install mss)
except ImportError:
    mss = None
from PIL import ImageGrab

_lock = threading.Lock()  # one input at a time


def screen_size() -> tuple[int, int]:
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


# ── screen ──
class _Grabber:
    def __init__(self):
        self._sct = mss.mss() if mss else None

    def grab(self) -> np.ndarray:
        if self._sct is not None:
            mon = self._sct.monitors[1]
            img = np.asarray(self._sct.grab(mon))[:, :, :3]  # BGRA -> BGR
            return np.ascontiguousarray(img)
        img = ImageGrab.grab()
        return cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)


def stream(wfile, width: int = 1280, quality: int = 60, fps: int = 60) -> None:
    """Writes multipart JPEG frames until the phone disconnects."""
    g = _Grabber()
    frame_time = 1.0 / max(1, min(60, fps))
    pt = wintypes.POINT()
    while True:
        t0 = time.time()
        shot = g.grab()
        h, w = shot.shape[:2]
        if user32.GetCursorPos(ctypes.byref(pt)):  # draw the pointer (screenshots don't include it)
            x, y = pt.x, pt.y
            cv2.circle(shot, (x, y), max(6, w // 220), (0, 0, 0), -1, cv2.LINE_AA)
            cv2.circle(shot, (x, y), max(4, w // 300), (255, 255, 255), -1, cv2.LINE_AA)
        if w > width:
            shot = cv2.resize(shot, (width, int(h * width / w)), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", shot, [cv2.IMWRITE_JPEG_QUALITY, quality])
        if ok:
            data = buf.tobytes()
            wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(data)).encode()
                        + b"\r\n\r\n" + data + b"\r\n")
            wfile.flush()
        time.sleep(max(0.0, frame_time - (time.time() - t0)))


# ── input (SendInput) ──
class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("pad", ctypes.c_byte * 32)]

    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


def _send(*inputs):
    arr = (_INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(_INPUT))


def _mouse(flags, data=0):
    i = _INPUT(type=0)
    i.mi = _MOUSEINPUT(0, 0, data & 0xFFFFFFFF, flags, 0, 0)
    return i


def _key(vk=0, scan=0, flags=0):
    i = _INPUT(type=1)
    i.ki = _KEYBDINPUT(vk, scan, flags, 0, 0)
    return i


_LEFTDOWN, _LEFTUP, _RIGHTDOWN, _RIGHTUP, _WHEEL, _HWHEEL = 0x2, 0x4, 0x8, 0x10, 0x800, 0x1000
_KEYUP, _UNICODE, _EXTENDED = 0x2, 0x4, 0x1


def _is_elevated(pid: int | None = None) -> bool:
    """True if the process (None = this one) runs as administrator."""
    k32, adv = ctypes.windll.kernel32, ctypes.windll.advapi32
    h = k32.GetCurrentProcess() if pid is None else k32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
    if not h:
        return False
    tok = wintypes.HANDLE()
    try:
        if not adv.OpenProcessToken(h, 0x0008, ctypes.byref(tok)):  # TOKEN_QUERY
            return False
        elev, size = wintypes.DWORD(), wintypes.DWORD()
        ok = adv.GetTokenInformation(tok, 20, ctypes.byref(elev), 4, ctypes.byref(size))  # TokenElevation
        k32.CloseHandle(tok)
        return bool(ok and elev.value)
    finally:
        if pid is not None:
            k32.CloseHandle(h)


def _blocked_by_admin(x: int, y: int) -> str:
    """Windows ignores clicks from a normal program into a window that runs as administrator (UIPI). Name it."""
    try:
        if _is_elevated():
            return ""
        hwnd = user32.WindowFromPoint(wintypes.POINT(x, y))
        if not hwnd:
            return ""
        root = user32.GetAncestor(hwnd, 2) or hwnd  # GA_ROOT
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(root, ctypes.byref(pid))
        if pid.value and _is_elevated(pid.value):
            buf = ctypes.create_unicode_buffer(120)
            user32.GetWindowTextW(root, buf, 120)
            title = buf.value or "that window"
            return (f"Windows blocks taps into '{title}': it runs as administrator and the NaniBot helper doesn't. "
                    "Start it normally (not 'Run as administrator'), or run the helper as admin.")
    except Exception:
        return ""
    return ""


def mouse(data: dict) -> str:
    action = str(data.get("action", ""))
    w, h = screen_size()
    with _lock:
        if "fx" in data:
            x = int(max(0.0, min(1.0, float(data["fx"]))) * (w - 1))
            y = int(max(0.0, min(1.0, float(data["fy"]))) * (h - 1))
            user32.SetCursorPos(x, y)
        if action == "move":
            pass
        elif action == "click":
            _send(_mouse(_LEFTDOWN), _mouse(_LEFTUP))
        elif action == "doubleclick":
            _send(_mouse(_LEFTDOWN), _mouse(_LEFTUP))
            time.sleep(0.05)
            _send(_mouse(_LEFTDOWN), _mouse(_LEFTUP))
        elif action == "rightclick":
            _send(_mouse(_RIGHTDOWN), _mouse(_RIGHTUP))
        elif action == "down":
            _send(_mouse(_LEFTDOWN))
        elif action == "up":
            _send(_mouse(_LEFTUP))
        elif action == "scroll":  # dy > 0 = scroll down; one notch = 120
            dy, dx = int(data.get("dy", 0)), int(data.get("dx", 0))
            if dy:
                _send(_mouse(_WHEEL, -dy))
            if dx:
                _send(_mouse(_HWHEEL, dx))
        else:
            return "Unknown mouse action."
        if action in ("click", "doubleclick", "rightclick", "down"):
            pt = wintypes.POINT()
            if user32.GetCursorPos(ctypes.byref(pt)):
                why = _blocked_by_admin(pt.x, pt.y)
                if why:
                    return why
    return "ok"


_VK = {
    "enter": 0x0D, "backspace": 0x08, "tab": 0x09, "esc": 0x1B, "space": 0x20, "delete": 0x2E, "insert": 0x2D,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B, "printscreen": 0x2C,
    **{f"f{n}": 0x6F + n for n in range(1, 13)},
}
_EXT = {0x2E, 0x2D, 0x24, 0x23, 0x21, 0x22, 0x25, 0x26, 0x27, 0x28, 0x5B}


def _vk_for(name: str) -> int | None:
    name = name.lower()
    if name in _VK:
        return _VK[name]
    if len(name) == 1 and name.isalnum():
        return ord(name.upper())
    return None


def key(data: dict) -> str:
    """{"text": "..."} types it; {"key": "c", "mods": ["ctrl"]} presses Ctrl+C."""
    text = str(data.get("text", ""))
    with _lock:
        if text:
            for ch in text:
                if ch == "\n":
                    _send(_key(0x0D), _key(0x0D, flags=_KEYUP))
                    continue
                raw = ch.encode("utf-16-le")
                for i in range(0, len(raw), 2):  # characters outside the BMP are 2 units
                    unit = int.from_bytes(raw[i:i + 2], "little")
                    _send(_key(0, unit, _UNICODE), _key(0, unit, _UNICODE | _KEYUP))
            return "Typed."
        name = str(data.get("key", ""))
        vk = _vk_for(name)
        if vk is None:
            return "Unknown key."
        mods = [m for m in (_vk_for(str(x)) for x in data.get("mods", [])) if m]
        seq = [_key(m, flags=_EXTENDED if m in _EXT else 0) for m in mods]
        ext = _EXTENDED if vk in _EXT else 0
        seq += [_key(vk, flags=ext), _key(vk, flags=ext | _KEYUP)]
        seq += [_key(m, flags=(_EXTENDED if m in _EXT else 0) | _KEYUP) for m in reversed(mods)]
        _send(*seq)
    return "ok"
