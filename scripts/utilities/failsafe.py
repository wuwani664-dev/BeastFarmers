"""Failsafe for screens no farmer recognises (an unknown popup, a new game screen...).

Runs from the stuck watcher (farming_factory) every few seconds, for every farmer. It only acts when the game picture
hasn't changed AND the bot hasn't clicked anything for `failsafe_seconds` (config.yaml, default 90), and never while
the farmer is in a step where waiting is normal (demon search / room / fight: `failsafe_quiet_states`) or on the
login screen (logged out / maintenance: the login logic waits and retries by itself).

What it does, one step every few seconds, as long as the screen stays unknown:
  1. tap outside (bottom of the window) - closes result screens and info popups
  2-4. Esc / Back
  5-7. Tavern or Back button
  Once the tavern's Battle button shows: the farmer restarts its normal route (its `login_return_state`).
  Still lost after 5 minutes: restart the game (at most 2 times an hour), else pause the bot and message you.
Every time it saves the screen as logs/unknown_screen_<n>.png and sends a Discord/ntfy note.
Turn it off with `failsafe_enabled: false` in config.yaml.
"""
from __future__ import annotations

import os
import subprocess
import time

import cv2
import numpy as np

import utilities.vision_images as vio
from utilities.app_config import click_tracker, config, get_pause_flag_path
from utilities.capture_window import capture_window, is_7ds_window_open
from utilities.utilities import click_im, find, press_key, re_open_7ds_window, send_push_notification

_STEP_EVERY = 8.0  # seconds between two failsafe steps while still lost
_LOST_BEFORE_RESTART = 5 * 60
_MAX_RESTARTS_PER_HOUR = 2


class _S:
    last_small = None
    static_since = time.time()
    step = 0
    lost_since = 0.0
    last_action = 0.0
    restarts: list = []
    gave_up = False
    login_noted = False
    pictures = 0
    started_at = time.time()  # stands in for "last click" until the bot has clicked something


def _setting(name, default):
    try:
        value = config.get(name, default)
        return default if value is None else value
    except Exception:
        return default


def _small(shot):
    gray = cv2.cvtColor(shot[:, :, :3], cv2.COLOR_BGR2GRAY)
    return cv2.resize(gray, (60, 104), interpolation=cv2.INTER_AREA).astype(np.int16)


def _save(shot, prefix="unknown_screen"):
    if shot is None or _S.pictures >= 30:
        return
    _S.pictures += 1
    try:
        os.makedirs("logs", exist_ok=True)
        cv2.imwrite(os.path.join("logs", f"{prefix}_{_S.pictures}.png"), shot)
    except Exception:
        pass


def _say(message, shot=None):
    print(f"[FAILSAFE] {message}")
    try:
        send_push_notification(f"Failsafe: {message}", screenshot=shot)
    except Exception:
        pass


def _reset(now):
    _S.step = 0
    _S.lost_since = 0.0
    _S.last_action = 0.0
    _S.static_since = now


def _restart_game(farmer) -> bool:
    now = time.time()
    _S.restarts = [t for t in _S.restarts if now - t < 3600]
    if len(_S.restarts) >= _MAX_RESTARTS_PER_HOUR:
        return False
    _S.restarts.append(now)
    _say("still lost after 5 minutes - restarting the game.")
    try:
        subprocess.run(["taskkill", "/im", "7dsgc.exe", "/f"], capture_output=True, timeout=20)
    except Exception:
        pass
    for _ in range(10):
        time.sleep(1)
        if not is_7ds_window_open():
            break
    re_open_7ds_window()
    from utilities.general_farmer_interface import IFarmer

    IFarmer.first_login = True  # the login logic takes over on the title screen, then the farmer's route
    return True


_SIZE = (538, 921)  # game client size the bot's pictures are made for (same as AutoFarmers' Start)
_last_size_check = 0.0
_last_resize = 0.0


def keep_window_size() -> None:
    """Every 20 s: if the game window isn't the bot's size (e.g. after the game re-opened from the login screen),
    resize it back. Runs for every farmer, even with the failsafe turned off."""
    global _last_size_check, _last_resize
    now = time.time()
    if now - _last_size_check < 20:
        return
    _last_size_check = now
    try:
        import win32gui

        from utilities.capture_window import resize_7ds_window

        hwnd = win32gui.FindWindow(None, "7DS")
        if not hwnd:
            return
        left, top, right, bottom = win32gui.GetClientRect(hwnd)
        width, height = right - left, bottom - top
        if width < 100 or height < 100:  # minimised
            return
        if (abs(width - _SIZE[0]) > 8 or abs(height - _SIZE[1]) > 8) and now - _last_resize > 120:
            _last_resize = now
            print(f"[WINDOW] Game window is {width}x{height} - resizing it back to {_SIZE[0]}x{_SIZE[1]}.")
            resize_7ds_window(width=_SIZE[0], height=_SIZE[1])
    except Exception as exc:
        print(f"[WINDOW] size check failed: {exc!r}")


def tick(farmer) -> None:
    """Called every few seconds by the stuck watcher."""
    if farmer is None or not _setting("failsafe_enabled", True):
        return
    now = time.time()
    from utilities.general_farmer_interface import States as Shared

    state = getattr(farmer, "current_state", None)

    # Logged out / login screen (also what server maintenance looks like): the login logic waits and retries
    if state == Shared.LOGIN_SCREEN:
        if not _S.login_noted:
            _S.login_noted = True
            try:
                shot, _ = capture_window()
            except Exception:
                shot = None
            _save(shot, "login_screen")
            _say("logged out or on the login screen (maybe maintenance) - the bot waits and logs back in by itself.", shot)
        _reset(now)
        return
    if _S.login_noted and state is not None:
        _S.login_noted = False
        _say(f"logged back in - continuing ({state}).")

    if os.path.exists(get_pause_flag_path()):  # paused by you (or by the failsafe)
        _reset(now)
        return
    if _S.gave_up:
        _S.gave_up = False
        _reset(now)

    if state in getattr(farmer, "failsafe_quiet_states", ()):
        _reset(now)
        return

    try:
        shot, window_location = capture_window()
    except Exception:
        return
    if shot is None or not getattr(shot, "size", 0):
        return

    small = _small(shot)
    if _S.last_small is None or small.shape != _S.last_small.shape or np.abs(small - _S.last_small).mean() > 2.5:
        _S.last_small = small
        _S.static_since = now
    last_click = click_tracker.get_state()[0]

    # The farmer clicked something itself after our last step: it knows where it is again
    if _S.step and last_click is not None and last_click > _S.last_action + 1.0:
        print("[FAILSAFE] The farmer recognises the screen again.")
        _reset(now)
        return

    limit = float(_setting("failsafe_seconds", 90))
    # Animated screens (fire, a breathing demon...) never look still, so they'd never trip the check above. Also count
    # as lost when the bot hasn't clicked anything for `failsafe_animated_seconds` (default 180), however the screen moves.
    # Only for farmers that opt in (`failsafe_animated_ok = True`): others may sit in long Auto fights without clicking.
    animated_limit = float(_setting("failsafe_animated_seconds", 180))
    if not getattr(farmer, "failsafe_animated_ok", False):
        animated_limit = float("inf")
    quiet_since = max(_S.static_since, last_click or 0.0)
    no_click_for = now - (last_click or _S.started_at)
    if _S.step == 0:
        if now - quiet_since < limit and no_click_for < animated_limit:
            return
    elif now - _S.last_action < _STEP_EVERY or _S.static_since > _S.last_action + 0.5 and now - _S.static_since < 3:
        return

    # Back in the tavern: restart the farmer's normal route
    if _S.step and (find(vio.battle_menu, shot, threshold=0.6) or find(vio.battle_menu_button, shot, threshold=0.75)):
        route = getattr(farmer, "_route_state", None)
        if route is not None:
            farmer.current_state = route
        _say(f"back in the tavern - restarting the route ({route}).")
        _reset(now)
        return

    if _S.step == 0:
        _S.lost_since = now
        _save(shot)
        if now - quiet_since >= limit:
            _say(f"screen not recognised for {int(limit)} s (state {state}) - tapping outside.", shot)
        else:
            _say(f"no clicks for {int(no_click_for)} s on a moving screen (state {state}) - tapping outside.", shot)

    if _S.step == 0:
        h, w = shot.shape[:2]
        click_im((int(w * 0.5), int(h * 0.93)), window_location)
    elif _S.step <= 3:
        print("[FAILSAFE] Esc / Back")
        press_key("esc")
    elif _S.step <= 6:
        rect = vio.tavern.find(shot, threshold=0.7)
        if rect is not None and len(rect):
            print("[FAILSAFE] Tavern button")
            click_im(rect, window_location)
        else:
            rect = vio.back.find(shot, threshold=0.7)
            if rect is not None and len(rect):
                print("[FAILSAFE] Back button")
                click_im(rect, window_location)
            else:
                press_key("esc")
    else:
        if now - _S.lost_since < _LOST_BEFORE_RESTART:
            _S.step = 1  # keep cycling Esc / Tavern until it's time to restart
        elif _restart_game(farmer):
            _reset(time.time())
            return
        else:
            _save(shot)
            _say("still lost and already restarted twice this hour - pausing the bot. Resume it when it's fixed.", shot)
            try:
                open(get_pause_flag_path(), "w").close()
            except Exception:
                pass
            _S.gave_up = True
            _reset(now)
            return

    _S.step += 1
    _S.last_action = time.time()
