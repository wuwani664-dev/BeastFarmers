"""Closes info popups the farmers have no state for (e.g. "Challenge restrictions removed!").

Called from IFarmer.run_state_loop every few seconds. The popup is recognised by its title (multi-scale template
match, images/challenge_restrictions_removed.png) and closed by tapping an empty spot near the bottom of the window.
"""
from __future__ import annotations

import os
import time

import cv2

from utilities.utilities import click_im

_POPUPS = {
    "challenge_restrictions_removed": "challenge_restrictions_removed.png",
    "new_hero_added": "new_hero_added.png",  # the tap at the bottom lands on its OK button
    "attendance_result": "attendance_result.png",  # daily check-in rewards after the reset / a login
}
_THRESHOLD = 0.72
_SCALES = (0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.45)
_CHECK_EVERY = 4.0
_templates: dict[str, object] = {}
_last_check = 0.0


def _load(name: str, file: str):
    if name not in _templates:
        path = os.path.join("images", file)
        _templates[name] = cv2.imread(path) if os.path.isfile(path) else None
    return _templates[name]


# Speed: these checks run in the farmers' main loop, and full-size colour matching of ~8 pictures at 8 scales took
# around a second every 4 s (menus felt sluggish, 16-12-2026). Matching is now done on a 3/4-size grey copy, with the
# scaled templates prepared once: same results (tested), roughly 10x less work.
_DOWN = 0.75
_small_cache: dict = {}
_last_shot = {"id": None, "small": None}


def _small_shot(screenshot):
    if _last_shot["id"] is not id(screenshot):
        g = screenshot if screenshot.ndim == 2 else cv2.cvtColor(screenshot[:, :, :3], cv2.COLOR_BGR2GRAY)
        _last_shot["small"] = cv2.resize(g, None, fx=_DOWN, fy=_DOWN, interpolation=cv2.INTER_AREA)
        _last_shot["id"] = id(screenshot)
    return _last_shot["small"]


def _small_templates(tmpl):
    key = id(tmpl)
    if key not in _small_cache:
        g = tmpl if tmpl.ndim == 2 else cv2.cvtColor(tmpl[:, :, :3], cv2.COLOR_BGR2GRAY)
        out = []
        for sc in _SCALES:
            f = sc * _DOWN
            t = cv2.resize(g, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
            if t.shape[0] >= 4 and t.shape[1] >= 4:
                out.append((sc, t))
        _small_cache[key] = out
    return _small_cache[key]


def _match(screenshot, tmpl, stop_at: float = 0.97):
    """Best match on the 3/4-size grey copy: (score, x, y, scale) in full-size pixels."""
    small = _small_shot(screenshot)
    sh, sw = small.shape[:2]
    best = (0.0, 0, 0, 1.0)
    for sc, t in _small_templates(tmpl):
        if t.shape[0] >= sh or t.shape[1] >= sw:
            continue
        res = cv2.matchTemplate(small, t, cv2.TM_CCOEFF_NORMED)
        _, mx, _, loc = cv2.minMaxLoc(res)
        if mx > best[0]:
            best = (float(mx), int(loc[0] / _DOWN), int(loc[1] / _DOWN), sc)
        if best[0] >= stop_at:
            break
    return best


def _score(screenshot, tmpl) -> float:
    return _match(screenshot, tmpl, stop_at=0.9)[0]


_MEMBERSHIP = ("membership_perk_new.png", "dailies/membership_perk.png")


def is_membership_perk(screenshot) -> bool:
    """The "Membership Perk" popup after the daily reset (closed by tapping outside it)."""
    if screenshot is None:
        return False
    for file in _MEMBERSHIP:
        tmpl = _load("membership:" + file, file)
        if tmpl is not None and _score(screenshot, tmpl) >= _THRESHOLD:
            return True
    return False


def tap_outside(screenshot, window_location) -> None:
    """Tap an empty spot near the bottom of the window (closes result screens and info popups)."""
    h, w = screenshot.shape[:2]
    click_im((int(w * 0.5), int(h * 0.93)), window_location, sleep_after_click=0.3)


def due() -> bool:
    return time.time() - _last_check >= _CHECK_EVERY


_INVENTORY = "inventory_full.png"
_last_inventory_alert = 0.0
inventory_full_at = 0.0  # when the popup last showed (the Knighthood Boss farmer can sell red stones then)


def _find(screenshot, tmpl):
    """Best match: (score, top-left x, y, scale)."""
    return _match(screenshot, tmpl)


def _close_inventory_full(screenshot, window_location) -> bool:
    """"Cannot acquire any more. Please sell any unneeded items." - nothing the bot can do about it: close it with
    the red X (top right of the box) and alert the phone at most once an hour so the inventory gets cleared."""
    global _last_inventory_alert, inventory_full_at
    tmpl = _load("inventory_full", _INVENTORY)
    if tmpl is None:
        return False
    score, x, y, sc = _find(screenshot, tmpl)
    if score < 0.8:
        return False
    # the X sits ~1.13 text-widths right of the text's left edge and ~0.7 text-heights above its top
    tw, th = tmpl.shape[1] * sc, tmpl.shape[0] * sc
    cx, cy = int(x + tw * 1.135), int(y - th * 1.2)
    h, w = screenshot.shape[:2]
    cx, cy = max(0, min(w - 1, cx)), max(0, min(h - 1, cy))
    print(f"[POPUP] 'inventory full' ({score:.2f}) - closing it with the X")
    inventory_full_at = time.time()
    click_im((cx, cy), window_location, sleep_after_click=0.3)
    time.sleep(0.8)
    if time.time() - _last_inventory_alert > 3600:
        _last_inventory_alert = time.time()
        try:
            from utilities.utilities import send_push_notification

            send_push_notification("Inventory is full - sell or salvage items (the bot closed the popup and kept going)",
                                   screenshot)
        except Exception as exc:
            print(f"inventory alert failed: {exc}")
    return True


def _skip_checkin_event(screenshot, window_location) -> bool:
    """Login check-in event screen ("Check-In Info" box, "Special Login Event!", SKIP top right): press SKIP.
    The bot got stuck on it after the daily reset (16-12-2026, Grand Cross 7.5th Anniversary Eve check-in)."""
    tmpl = _load("checkin_event_info", "checkin_event_info.png")
    if tmpl is None:
        return False
    score, x, y, sc = _find(screenshot, tmpl)
    if score < 0.8:
        return False
    h, w = screenshot.shape[:2]
    skip = _load("checkin_event_skip", "checkin_event_skip.png")
    target = None
    if skip is not None:  # look for SKIP in the top-right corner
        top = screenshot[: h // 6, w // 2 :]
        s2, sx, sy, ssc = _find(top, skip)
        if s2 >= 0.7:
            target = (w // 2 + sx + int(skip.shape[1] * ssc / 2), sy + int(skip.shape[0] * ssc / 2))
    if target is None:  # SKIP sits ~395 px right / ~345 px above the "Check-In Info" label (at 1x)
        target = (min(w - 10, int(x + 395 * sc)), max(10, int(y - 345 * sc)))
    print(f"[POPUP] check-in event screen ({score:.2f}) - pressing SKIP")
    click_im(target, window_location, sleep_after_click=0.3)
    time.sleep(1.0)
    return True


def dismiss_known_popups(screenshot, window_location, force: bool = False) -> bool:
    """True if a popup was found and a tap was sent to close it."""
    global _last_check
    now = time.time()
    if not force and now - _last_check < _CHECK_EVERY:
        return False
    _last_check = now
    if screenshot is None:
        return False
    if _close_inventory_full(screenshot, window_location):
        return True
    if _skip_checkin_event(screenshot, window_location):
        return True
    for name, file in _POPUPS.items():
        tmpl = _load(name, file)
        if tmpl is None:
            continue
        score = _score(screenshot, tmpl)
        if score >= _THRESHOLD:
            h, w = screenshot.shape[:2]
            print(f"[POPUP] '{name}' ({score:.2f}) - tapping to close it")
            click_im((int(w * 0.5), int(h * 0.93)), window_location, sleep_after_click=0.3)
            time.sleep(0.8)
            return True
    return False
