"""Presses Cancel / Back / OK / Close / the Tavern button until the game is back on the main (tavern) screen, then exits.

Started by AutoFarmers after you press Stop (Settings > Advanced "Go back to the tavern when I press Stop",
or `go_home_on_stop` in config.yaml). The Tavern press is re-checked: after it we wait, look again, and press again if
a popup or menu is still open.
26-12-2026: does nothing when 7DS isn't running or the tavern is already showing, and stops after a few presses.
"""
import subprocess
import time

import utilities.vision_images as vio
from utilities.utilities import capture_window, find, find_and_click

MAX_ROUNDS = 40
GIVE_UP_AFTER_IDLE = 8  # rounds in a row where nothing clickable was found
MAX_TAVERN_CLICKS = 4
TAVERN_SETTLE = 1.0  # wait before pressing Tavern (popups / animations still closing)
TAVERN_RECHECK = 2.0  # wait after pressing Tavern before looking again
CALM_ROUNDS_TO_FINISH = 2  # after a Tavern press: this many looks in a row with nothing to press = done
MAX_BLOCKER_PRESSES = 12  # Back / OK / Close presses in all: more means it's pressing something that isn't a popup


def _game_running() -> bool:
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq 7dsgc.exe", "/NH"], capture_output=True, text=True,
                             timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return "7dsgc.exe" in out.lower()
    except Exception:
        return True  # can't tell: keep the old behaviour


def _in_tavern(screenshot) -> bool:
    """The tavern's own Battle button only shows on the main screen."""
    return bool(find(vio.battle_menu, screenshot, threshold=0.7) or find(vio.battle_menu_button, screenshot, threshold=0.8))


def _press_blockers(screenshot, window_location) -> bool:
    """Cancel / OK / Back / Close buttons. True if one was pressed."""
    return bool(
        find_and_click(vio.cancel_realtime, screenshot, window_location, threshold=0.8, sleep_time=0.5)
        or find_and_click(vio.cancel_preparation, screenshot, window_location, threshold=0.8, sleep_time=0.5)
        or find_and_click(vio.ok_main_button, screenshot, window_location)
        or find_and_click(vio.back, screenshot, window_location)
        or find_and_click(vio.close, screenshot, window_location)
        or find_and_click(vio.exit_cross, screenshot, window_location)
    )


def main():
    idle = 0
    tavern_clicks = 0
    calm = 0
    blockers = 0
    tavern_pending = True  # need to (re)press Tavern: true at the start and after every dismissed popup
    if not _game_running():
        print("[HOME] 7DS isn't running - nothing to do")
        return
    print("[HOME] heading back to the main screen")
    for _ in range(MAX_ROUNDS):
        if not _game_running():
            print("[HOME] 7DS closed - stopping")
            return
        try:
            screenshot, window_location = capture_window()
        except Exception as exc:
            print(f"[HOME] cannot see the game window: {exc!r}")
            return
        if screenshot is None:
            print("[HOME] cannot see the game window - stopping")
            return

        if _in_tavern(screenshot):
            print("[HOME] already in the tavern, done")
            return

        if _press_blockers(screenshot, window_location):
            blockers += 1
            if blockers >= MAX_BLOCKER_PRESSES:
                print("[HOME] pressed Back/OK/Close too often - stopping")
                return
            idle = 0
            calm = 0
            tavern_pending = True
            time.sleep(0.6)
            continue

        # clean screen: nothing to dismiss
        if tavern_pending:
            if find(vio.tavern, screenshot, threshold=0.8):
                if tavern_clicks >= MAX_TAVERN_CLICKS:
                    print("[HOME] pressed Tavern several times, done")
                    return
                time.sleep(TAVERN_SETTLE)  # popups / animations may still be closing
                screenshot, window_location = capture_window()
                if _press_blockers(screenshot, window_location):
                    calm = 0
                    continue
                if find_and_click(vio.tavern, screenshot, window_location, threshold=0.8, sleep_time=0.5):
                    tavern_clicks += 1
                    tavern_pending = False
                    calm = 0
                    idle = 0
                    print(f"[HOME] pressed Tavern ({tavern_clicks}), checking again")
                    time.sleep(TAVERN_RECHECK)
                continue
            idle += 1
            if idle >= GIVE_UP_AFTER_IDLE:
                print("[HOME] nothing to press, stopping")
                return
            time.sleep(0.6)
            continue

        # Tavern was pressed and nothing is left to dismiss: make sure it stays that way for a moment
        calm += 1
        if calm >= CALM_ROUNDS_TO_FINISH:
            print("[HOME] on the main screen, done")
            return
        time.sleep(1.0)
    print("[HOME] gave up after too many rounds")


if __name__ == "__main__":
    main()
