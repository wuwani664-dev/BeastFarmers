"""7DS memory watch: the game leaks (about 2 GB -> 5 GB over time). A background thread reads its RAM once a minute;
when it is over the limit, the farmer restarts the game at its next idle moment (demon farmer: while waiting for
invites, never with an invite on screen, in a room or in a fight; Knighthood Boss: between two runs). The check runs
in its own thread, so it never slows the invite loop down.

config.yaml: game_ram_limit_gb (default 4.0, 0 = off), set on the farmer's page. Read fresh every time, so changing it
works while the farmer is running.
"""
from __future__ import annotations

import re
import subprocess
import threading
import time

from utilities.app_config import get_config_yaml_path, load_yaml_config

_CHECK_EVERY = 60.0
_GAME_EXE = "7dsgc.exe"
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

restart_due = threading.Event()
last_gb = 0.0
_started = False


def limit_gb() -> float:
    try:
        return max(0.0, float(load_yaml_config(get_config_yaml_path()).get("game_ram_limit_gb", 4.0)))
    except Exception:  # no file yet, or it is being written right now
        return 4.0


def game_ram_gb() -> float:
    """Working set of 7dsgc.exe in GB (0 when it isn't running)."""
    try:
        out = subprocess.run(["tasklist", "/fi", f"imagename eq {_GAME_EXE}", "/fo", "csv", "/nh"],
                             capture_output=True, text=True, timeout=10, creationflags=_NO_WINDOW).stdout
    except Exception:
        return 0.0
    total_kb = 0
    for line in out.splitlines():
        if _GAME_EXE.lower() not in line.lower():
            continue
        last = line.rsplit('","', 1)[-1]  # "2.123.456 K" (separators depend on the Windows language)
        digits = re.sub(r"\D", "", last)
        if digits:
            total_kb += int(digits)
    return total_kb / (1024 * 1024)


def _loop():
    global last_gb
    while True:
        time.sleep(_CHECK_EVERY)
        lim = limit_gb()
        if lim <= 0:
            restart_due.clear()
            continue
        last_gb = game_ram_gb()
        if last_gb <= lim:
            restart_due.clear()
        if last_gb > lim and not restart_due.is_set():
            print(f"[RAM] 7DS is using {last_gb:.1f} GB (limit {lim:g} GB) - restarting the game at the next idle moment.")
            restart_due.set()


def start() -> None:
    global _started
    if not _started:
        _started = True
        threading.Thread(target=_loop, daemon=True, name="ram_watch").start()


def restart_game() -> None:
    """Kill 7DS and open it again; the login logic then takes over and the farmer resumes its route."""
    from utilities.capture_window import is_7ds_window_open
    from utilities.general_farmer_interface import IFarmer
    from utilities.utilities import re_open_7ds_window

    restart_due.clear()
    print(f"[RAM] 7DS at {last_gb:.1f} GB - restarting the game.")
    try:
        subprocess.run(["taskkill", "/im", _GAME_EXE, "/f"], capture_output=True, timeout=20, creationflags=_NO_WINDOW)
    except Exception:
        pass
    for _ in range(10):
        time.sleep(1)
        if not is_7ds_window_open():
            break
    re_open_7ds_window()
    IFarmer.first_login = True  # log straight back in (no "wait before login"), then the farmer's normal route
