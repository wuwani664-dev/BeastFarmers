import contextlib
import glob
import os
import random
import threading
import time
from ctypes import windll
from enum import Enum
from numbers import Integral
from typing import Callable, Union

import cv2
import dill as pickle
import numpy as np
import pyautogui
import requests
import utilities.vision_images as vio
import win32api
import win32con
import win32gui
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from utilities.app_config import (
    APP_CONFIG_DEFAULTS,
    click_tracker,
    config,
    wait_if_paused,
)
from utilities.capture_window import (
    capture_screen,
    capture_window,
    get_window_size,
    is_7ds_window_open,
)
from utilities.card_data import Card, CardColors, CardRanks, CardTypes
from utilities.coordinates import Coordinates
from utilities.models import (
    AmplifyCardPredictor,
    CardMergePredictor,
    CardTypePredictor,
    GroundCardPredictor,
    HAMCardPredictor,
    ThorCardPredictor,
    UnitTypePredictor,
)
from utilities.vision import Vision

# Click speed. pyautogui waits PAUSE seconds after every call (default 0.1 s, i.e. before every click); lower it to click
# faster. POST_CLICK_WAIT is the wait after a click on a found image before the bot looks again - keep it long enough
# for the screen to change, or the same button can get clicked twice.
pyautogui.PAUSE = 0.02
POST_CLICK_WAIT = 0.08  # pause after each menu click; `click_post_wait` in config.yaml overrides it
try:
    POST_CLICK_WAIT = float(config.get("click_post_wait", POST_CLICK_WAIT))
except Exception:
    pass


class Color(str, Enum):
    RED = "red"
    GREEN = "green"
    BLUE = "blue"
    YELLOW = "yellow"
    ORANGE = "orange"
    PURPLE = "purple"
    CYAN = "cyan"
    WHITE = "white"
    GRAY = "gray"


def draw_rectangles(
    haystack_img, rectangles: np.ndarray, line_color: tuple = (0, 255, 0), line_type=cv2.LINE_4
) -> np.ndarray:
    """Given a list of [x, y, w, h] rectangles and a canvas image to draw on, return an image with
    all of those rectangles drawn"""

    # these colors are actually BGR
    line_type = cv2.LINE_4

    # Expand to 2D if 1-dimensional
    rectangles = rectangles[None, ...] if rectangles.ndim == 1 else rectangles

    for x, y, w, h in rectangles:
        # determine the box positions
        top_left = (x, y)
        bottom_right = (x + w, y + h)
        # draw the box
        cv2.rectangle(haystack_img, top_left, bottom_right, line_color, lineType=line_type)

    return haystack_img


def draw_regions(image: np.ndarray, *regions: tuple[int, int, int, int], line_color=(0, 255, 0)) -> np.ndarray:
    """Draw one or more (x1, y1, x2, y2) region bounding boxes on a copy of the image."""
    rects = np.array([[x1, y1, x2 - x1, y2 - y1] for x1, y1, x2, y2 in regions])
    return draw_rectangles(image.copy(), rects, line_color=line_color)


def screenshot_testing(
    screenshot: np.ndarray,
    vision_image: Vision,
    threshold=0.7,
    cv_method=cv2.TM_CCOEFF_NORMED,
    best_only: bool = False,
):
    """Debugging function that displays a screenshot and the patterns matched for a specific `Vision` image"""

    # cv2.imshow("screenshot", screenshot)

    if best_only:
        rectangle = vision_image.find(screenshot, threshold=threshold, method=cv_method)
        if rectangle is None or not rectangle.size:
            print("No rectangles found!")
            return
        new_image = draw_rectangles(screenshot, rectangle)
        cv2.imshow("Rectangles", new_image)
        cv2.waitKey(0)
        return

    rectangles, _ = vision_image.find_all_rectangles(screenshot, threshold=threshold, method=cv_method)
    if rectangles.size:
        new_image = draw_rectangles(screenshot, rectangles)
        cv2.imshow("Rectangles", new_image)
        cv2.waitKey(0)

    else:
        print("No rectangles found!")

    # Simply to stop the execution of the rest of the code
    # raise ValueError("This function should only be used for testing, killing program execution.")


def count_needle_image(vio_image: Vision, screenshot: np.ndarray, threshold=0.7) -> int:
    """Count how many times a `Vision` image is found in the screenshot"""
    rectangles, _ = vio_image.find_all_rectangles(screenshot, threshold=threshold)
    return rectangles.shape[0]


def count_immortality_buffs(screenshot: np.ndarray, threshold=0.7) -> int:
    """Count how many immortaility buffs the bird has"""
    return count_needle_image(vio.immortality_buff, screenshot, threshold)


_RECONNECT_EVERY = 4.0  # seconds between two presses of Reconnect
_RECONNECT_TRIES = 45  # about 3 minutes of failed presses, then Restart
_reconnect = {"tries": 0, "last": 0.0}


def seconds_since_reconnect() -> float:
    """Seconds since the bot last pressed Reconnect (infinity if it never did)."""
    return time.time() - _reconnect["last"] if _reconnect["last"] else float("inf")


def check_for_reconnect() -> bool:
    """Return True if we can keep running, False if restart is needed."""
    wait_if_paused()
    screenshot, window_location = capture_window()

    if find(vio.reconnect, screenshot):
        since = seconds_since_reconnect()
        if since < _RECONNECT_EVERY:
            return True  # just pressed it: give the game a moment
        _reconnect["tries"] = 1 if since > 60 else _reconnect["tries"] + 1
        tries = _reconnect["tries"]
        if tries > _RECONNECT_TRIES and find_and_click(vio.restart, screenshot, window_location):
            print("[RECONNECT] Still no connection, pressing Restart instead...")
            _reconnect["tries"] = 0
            return False
        if find_and_click(vio.reconnect, screenshot, window_location):
            _reconnect["last"] = time.time()
            if tries == 1 or tries % 5 == 0:
                print(f"[RECONNECT] Lost the connection, pressing Reconnect... (try {tries})")
        return True

    if find_and_click(vio.restart, screenshot, window_location):
        print("No reconnection possible, restarting the game...")
        return False

    # No reconnect/restart buttons found → assume connection is fine
    return True


def check_for_window_size():
    screenshot, window_location = capture_window()


def click_event(event, x, y, flags, params):
    if event == cv2.EVENT_LBUTTONDOWN:
        # Print the local coordinates relative to the window
        print(f"Local coordinates in window: ({x}, {y})")


def determine_relative_coordinates(img: np.ndarray):
    """Gets a screenshot, and prints to the screen the local coordinates of clicked events"""

    # Display the screenshot
    cv2.imshow("Window Screenshot", img)

    # Set the mouse callback function to capture clicks
    cv2.setMouseCallback("Window Screenshot", click_event)

    # Wait for a key press indefinitely or for a specific amount of time
    cv2.waitKey(0)

    # Close the image window
    cv2.destroyAllWindows()


def clear_console():
    os.system("cls")


def print_clr(
    *values, color: Color | str = Color.WHITE, sep: str = " ", end: str = "\n", file=None, flush: bool = False
):
    """Print text wrapped in a GUI color tag: <color=...>...</color>."""
    text = sep.join(str(v) for v in values)

    color_value = color.value if isinstance(color, Color) else str(color).strip()
    color_value = color_value.replace(">", "")  # Prevent malformed tags
    if not color_value:
        print(text, end=end, file=file, flush=flush)
        return

    print(f"<color={color_value}>{text}</color>", end=end, file=file, flush=flush)


def get_click_point_from_rectangle(rectangle):
    """Return the middle point of the rectangle to click on"""

    x, y, w, h = rectangle
    # Determine the center position of the rectangle
    center_x = x + int(w / 2)
    center_y = y + int(h / 2)
    return [center_x, center_y]


def click_im(rectangle_or_point: Union[np.ndarray, tuple], window_location: list[float], sleep_after_click=0.01):
    """Clicks on an image using the mouse event.

    Args:
        rectangle_point (Union[list, tuple]):  Can be a list of lists containing rectangle (x,y,w,h), or a tuple of (x, y) coordinates to click on.
                                                If the first, click on the center of the rectangle.
        window_location (list[float]):          Coordinates of the top-left corner of the window; acts as an offset.
    """
    if isinstance(rectangle_or_point, (list, np.ndarray, tuple)) and len(rectangle_or_point) == 4:
        # It's a list of rectangle, get it's center point to click on
        (x, y) = get_click_point_from_rectangle(rectangle_or_point)
    else:
        # It's a hardcoded point, provided in the form of (x, y) coordinates
        (x, y) = rectangle_or_point

    (x, y) = (x + window_location[0], y + window_location[1])
    click(x, y, sleep_after_click)


def move_to_location(point: np.ndarray | tuple, window_location: list[float]):
    """Move the cursor to a location without clicking on it"""
    (x, y) = (point[0] + window_location[0], point[1] + window_location[1])
    pyautogui.moveTo(x, y)
    time.sleep(0.1)


def find(vision_image: Vision, screenshot: np.ndarray | None, threshold=0.7, method=cv2.TM_CCOEFF_NORMED) -> bool:
    """Simply return if a match is found"""
    if screenshot is None:
        return False
    rectangle = vision_image.find(screenshot, threshold=threshold, method=method)
    return bool(rectangle.size) if rectangle is not None else False


def find_rect(
    vision_image: Vision,
    screenshot: np.ndarray | None,
    threshold=0.7,
    method=cv2.TM_CCOEFF_NORMED,
) -> np.ndarray | None:
    """Return matched rectangle [x, y, w, h], or None if not found."""
    if screenshot is None:
        return None

    rectangle = vision_image.find(screenshot, threshold=threshold, method=method)
    if rectangle is None:
        return None

    return rectangle if rectangle.size else None


def score_template(haystack_bgr: np.ndarray, needle_bgr: np.ndarray) -> tuple[float, tuple[int, int]]:
    res = cv2.matchTemplate(haystack_bgr, needle_bgr, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(res)
    return float(max_val), max_loc


def find_reward_screen(screenshot: np.ndarray | None, threshold=0.6):
    """Middle (x, y) of the 'First Reward' title, or None. The game shows it in different sizes."""
    title = vio.first_reward.needle_img
    if screenshot is None or title is None:
        return None
    height = screenshot.shape[0]
    top = int(height * 0.2)
    area = screenshot[top : int(height * 0.5), :, :3]
    best, point = threshold, None
    for scale in np.arange(0.8, 1.13, 0.04):
        needle = cv2.resize(title, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        if needle.shape[0] > area.shape[0] or needle.shape[1] > area.shape[1]:
            continue
        score, (x, y) = score_template(area, needle)
        if score > best:
            best, point = score, (x + needle.shape[1] // 2, top + y + needle.shape[0] // 2)
    return point


def crop_roi_from_rect(screenshot_bgr: np.ndarray, rect: np.ndarray) -> np.ndarray | None:
    if rect is None or len(rect) < 4:
        return None

    x, y, w, h = [int(v) for v in rect[:4]]

    x1 = max(0, x - 6)
    y1 = max(0, y - 6)
    x2 = min(screenshot_bgr.shape[1], x + w + 6)
    y2 = min(screenshot_bgr.shape[0], y + h + 6)

    roi = screenshot_bgr[y1:y2, x1:x2]
    return roi if roi.size else None


def find_and_click(
    vision_image: Vision,
    screenshot: np.ndarray,
    window_location: list[float] = (0, 0),
    *,
    threshold=0.7,
    point_coordinates: tuple[float, float] | None = None,
    sleep_time=0,
    recheck: bool = True,
) -> bool:
    """Tries to find the given `vision_image` on the screenshot; if it is found, clicks on it.
    `recheck`: verify the click changed the screen, and click once more if it did not (see _recheck_click).
    `point_coordinates` can be a tuple with the hardcoded coordinates to click on. TODO: This should be improved
    """
    rectangle = vision_image.find(screenshot, threshold=threshold)
    if rectangle.size:
        if point_coordinates:
            click_im(point_coordinates, window_location)
        else:
            # If point coordinates not provided, click on the rectangle center
            click_im(rectangle, window_location)

        print(f"Clicked on '{vision_image.image_name}'")
        click_tracker.record_image_click(vision_image.image_name)

        time.sleep(POST_CLICK_WAIT + max(0, sleep_time))

        if recheck:
            _recheck_click(vision_image, screenshot, window_location, rectangle, point_coordinates)

        return True

    return False


def _frame_diff(a: np.ndarray, b: np.ndarray, region=None) -> float:
    """Mean absolute difference between two window screenshots (optionally only inside region = x, y, w, h)."""
    if a is None or b is None or a.shape != b.shape:
        return 99.0  # different size: treat as changed
    if region is not None:
        x, y, w, h = region
        x0, y0 = max(0, int(x)), max(0, int(y))
        a, b = a[y0 : int(y + h), x0 : int(x + w)], b[y0 : int(y + h), x0 : int(x + w)]
        if a.size == 0:
            return 99.0
    return float(cv2.absdiff(a[:, :, :3], b[:, :, :3]).mean())


def _recheck_click(vision_image, before, window_location, rectangle, point_coordinates) -> None:
    """Make sure a click did something. If the screen looks exactly like before the click (also after waiting a bit
    longer), the click was probably swallowed (popup still animating, window not focused...): click once more.
    Turn off with `click_recheck: false` in config.yaml. Only one retry, and only when nothing at all changed."""
    try:
        if not config.get("click_recheck", True):
            return
        try:
            x, y, w, h = [float(v) for v in rectangle]
            region = (x - 15, y - 15, w + 30, h + 30)
        except Exception:
            region = None
        for attempt in range(2):
            after, _ = capture_window()
            whole = _frame_diff(before, after)
            near = _frame_diff(before, after, region) if region else 0.0
            if whole >= 1.0 or near >= 4.0:
                return  # the screen reacted
            if attempt == 0:
                time.sleep(0.3)  # slow transition? give it a moment before deciding
        print(f"[CLICK] no reaction after clicking '{vision_image.image_name}' - clicking again")
        if point_coordinates:
            click_im(point_coordinates, window_location)
        else:
            click_im(rectangle, window_location)
        time.sleep(POST_CLICK_WAIT + 0.2)
    except Exception as exc:  # never let the check break a click
        print(f"[CLICK] recheck skipped: {exc!r}")


def find_floor_coordinates(screenshot: np.ndarray):
    """Given a screenshot of the DB screen, find the coordinates of the available floor"""
    rectangle = vio.available_floor.find(screenshot, threshold=0.8)
    if rectangle.size:
        w, _ = get_window_size()

        x = w // 2  # Click on the middle with of the image...
        y = rectangle[1]  # At the same height as the arrow

        return (x, y)

    return None


AUTO_FOCUS_GAME = True  # bring the game window to the front before clicking (set False to disable)
_GAME_WINDOW_TITLE = "7DS"
_last_focus_attempt = 0.0


def is_game_window_focused() -> bool:
    """True if the game window is in front and not minimized (e.g. you aren't using the PC right now)."""
    try:
        hwnd = win32gui.FindWindow(None, _GAME_WINDOW_TITLE)
        return bool(hwnd and hwnd == win32gui.GetForegroundWindow() and not win32gui.IsIconic(hwnd))
    except Exception:
        return False


def ensure_game_focused() -> None:
    """Make sure the game window is in front before sending a click.

    The bot reads the game through a screenshot of its window and then clicks SCREEN coordinates, so if another
    window (browser, terminal, ...) is on top the click lands on that window instead of the game: the log says
    "Clicked on 'battle_menu'" but nothing happens in the game.
    """
    global _last_focus_attempt
    if not AUTO_FOCUS_GAME:
        return
    now = time.time()
    if now - _last_focus_attempt < 0.5:  # cheap rate limit: at most twice a second
        return
    _last_focus_attempt = now
    try:
        hwnd = win32gui.FindWindow(None, _GAME_WINDOW_TITLE)
        if not hwnd or win32gui.GetForegroundWindow() == hwnd:
            return
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        # Windows only lets the process that has the focus hand it over; tapping ALT lifts that restriction.
        win32api.keybd_event(win32con.VK_MENU, 0, 0, 0)
        win32api.keybd_event(win32con.VK_MENU, 0, win32con.KEYEVENTF_KEYUP, 0)
        win32gui.SetForegroundWindow(hwnd)
        print("[FOCUS] The game was not in front - brought it to the foreground.")
        time.sleep(0.2)
    except Exception as exc:  # never let a focus problem crash the bot
        print(f"[FOCUS] could not focus the game window: {exc}")


def click(x, y, sleep_after_click=0.01):
    wait_if_paused()
    ensure_game_focused()
    pyautogui.moveTo(x, y)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0)
    time.sleep(sleep_after_click)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0)
    click_tracker.record_click()


def rclick(x, y, sleep_after_click=0.01):
    wait_if_paused()
    ensure_game_focused()
    pyautogui.moveTo(x, y)
    win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTDOWN, 0, 0)
    time.sleep(sleep_after_click)
    win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTUP, 0, 0)


def click_and_drag(start_x, start_y, end_x, end_y, *, sleep_after_click=0.02, drag_duration=0.5, hold_at_end=0.0):
    """
    Smooth, duration-accurate drag from (start_x, start_y) to (end_x, end_y).
    - Uses elapsed time (perf_counter) so the drag takes ~drag_duration regardless of timer granularity.
    - Includes a real press-and-hold before moving (sleep_after_click).
    - Requests 1 ms timer resolution only during the drag for smoother motion.
    - Slightly bumps thread priority (best-effort) to reduce scheduling hiccups.
    """
    ensure_game_focused()

    # --- Best-effort: give this thread a little priority boost
    with contextlib.suppress(Exception):
        import win32api as wapi
        import win32process

        win32process.SetThreadPriority(wapi.GetCurrentThread(), win32process.THREAD_PRIORITY_ABOVE_NORMAL)

    # --- Best-effort: request 1 ms timer resolution while we drag
    winmm = getattr(windll, "winmm", None)
    if winmm:
        with contextlib.suppress(Exception):
            winmm.timeBeginPeriod(1)

    try:
        # Go to start and press down
        win32api.SetCursorPos((int(start_x), int(start_y)))
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0)

        # Guaranteed press-and-hold before moving (visible pause)
        try:
            hold_s = float(sleep_after_click)
        except Exception:
            hold_s = 0.0
        if hold_s > 0:
            hold_until = time.perf_counter() + hold_s
            while time.perf_counter() < hold_until:
                # Cooperative yield (don’t assume precise sleep length)
                time.sleep(0)

        # Duration-accurate drag driven by elapsed time
        try:
            total_s = float(drag_duration)
        except Exception:
            total_s = 0.0

        if total_s > 0:
            t0 = time.perf_counter()
            dx, dy = int(end_x) - int(start_x), int(end_y) - int(start_y)

            while True:
                now = time.perf_counter()
                a = (now - t0) / total_s  # progress (0..1+)
                if a >= 1.0:
                    break
                x = int(start_x + dx * a)
                y = int(start_y + dy * a)
                win32api.SetCursorPos((x, y))
                # Yield without adding fixed latency; keeps CPU reasonable
                time.sleep(0)

        # Edge case: no duration -> jump directly
        win32api.SetCursorPos((int(end_x), int(end_y)))
        if hold_at_end > 0:
            # Rest on the drop point before releasing: the game must see the card over its target
            time.sleep(hold_at_end)
        # Release mouse
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0)

    finally:
        if winmm:
            with contextlib.suppress(Exception):
                winmm.timeEndPeriod(1)


def drag_im(
    start_point, end_point, window_location, sleep_after_click=0.15, drag_duration=0.35, *, join=True, hold_at_end=0.0
):
    global_start = (start_point[0] + window_location[0], start_point[1] + window_location[1])
    global_end = (end_point[0] + window_location[0], end_point[1] + window_location[1])

    t = threading.Thread(
        target=click_and_drag,
        args=(global_start[0], global_start[1], global_end[0], global_end[1]),
        kwargs=dict(sleep_after_click=sleep_after_click, drag_duration=drag_duration, hold_at_end=hold_at_end),
        daemon=True,
    )
    t.start()
    if join:
        t.join()


def press_key(key: str):
    wait_if_paused()
    print(f"Pressing key '{key}'")
    pyautogui.press(key)


def close_game():
    # Find the window by title
    hwnd = win32gui.FindWindow(None, "7DS")
    if hwnd == 0:
        print("[WARN] '7DS' window not found.")
        return

    # Bring the window to the foreground
    win32gui.SetForegroundWindow(hwnd)

    # Optional: give a moment for the window to become active
    time.sleep(1.0)

    # Send the hotkey
    pyautogui.hotkey("alt", "f4")


def close_game_if_not_in_login_screen():
    # Find the window by title
    hwnd = win32gui.FindWindow(None, "7DS")
    if hwnd == 0:
        print("[WARN] '7DS' window not found.")
        return

    # Bring the window to the foreground
    win32gui.SetForegroundWindow(hwnd)

    # Optional: give a moment for the window to become active
    time.sleep(0.5)

    screenshot, _ = capture_window()
    if not find(vio.sync_code, screenshot):
        print("Trying to close the game...")
        # Send the hotkey
        pyautogui.hotkey("alt", "f4")


def format_duration(seconds):
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return "{:02}:{:02}:{:02}".format(int(hours), int(minutes), int(seconds))


def crop_image(image: np.ndarray, top_left: tuple, bottom_right: tuple) -> np.ndarray:
    """Crop an image given the top-right and bottom-left coordinates"""
    # Extract the coordinates
    x1, y1 = top_left
    x2, y2 = bottom_right

    return image[y1:y2, x1:x2]


def crop_region(image: np.ndarray, region: tuple[int, int, int, int]) -> np.ndarray:
    """Crop an image given a region tuple (x1, y1, x2, y2)"""
    return crop_image(image, (region[0], region[1]), (region[2], region[3]))


def increment_if_condition(value: Integral | list[Integral], thresh: Integral, condition: Callable, operator=1):
    """Increments a value if it meets the given condition.

    Args:
        value (int | list[int]): The value we're trying to increment.
        thresh (int): The value that will serve as thershold to determine if we increase `value` or not.
        condition (Callable): Collable function (probably `lambda`) that specifies how to compare `value` and `thresh`.
    """
    if isinstance(value, Integral):
        return value + operator if condition(value, thresh) else value
    elif isinstance(value, list):
        return [increment_if_condition(item, thresh, condition, operator=operator) for item in value]


def increment_in_place(lst: list[Integral], thresh: Integral, condition: Callable, operator=1):
    """Increments the list in place based on the given callable condition.

    Args:
        value (int | list[int]): The value we're trying to increment.
        thresh (int): The value that will serve as thershold to determine if we increase `value` or not.
        condition (Callable): Collable function (probably `lambda`) that specifies how to compare `value` and `thresh`.
    """
    for i in range(len(lst)):
        if isinstance(lst[i], Integral) and condition(lst[i], thresh):
            lst[i] += operator
        elif isinstance(lst[i], list):
            lst[i] = increment_if_condition(lst[i], thresh, condition, operator=operator)


def capture_hand_image() -> np.ndarray:
    """Capture the hand image"""
    screenshot, _ = capture_window()
    return crop_region(screenshot, Coordinates.get_coordinates("4_cards_region"))


def capture_hand_image_3_cards() -> np.ndarray:
    """Capture the hand image"""
    screenshot, _ = capture_window()
    return crop_region(screenshot, Coordinates.get_coordinates("3_cards_region"))


def get_card_type_image(card: np.ndarray, num_units=4) -> np.ndarray:
    """Extract the card type image from the card"""
    if num_units not in [3, 4]:
        raise ValueError(f"Invalid number of units: {num_units}. Expected 3 or 4.")

    if num_units == 3:
        return get_card_type_image_3_cards(card)
    w = card.shape[-2]
    return crop_image(card, (40, 0), (w, 20))


def get_card_type_image_3_cards(card: np.ndarray) -> np.ndarray:
    """Extract the card type image from the card, when we can only use 3 cards"""
    w = card.shape[-2]
    return crop_image(card, (50, 0), (w, 18))


def get_card_interior_image(card_image: np.ndarray, num_units=4) -> np.ndarray:
    """Get the inside of the card, without the border."""
    if num_units == 4:
        border = 8
        return crop_image(
            card_image,
            (border, border + 4),
            (card_image.shape[1] - border, card_image.shape[0] - border - 12),
        )
    elif num_units == 3:
        border = 8
        return crop_image(
            card_image,
            (border, border + 4),
            (card_image.shape[1] - border - 9, card_image.shape[0] - border - 12),
        )
    else:
        raise ValueError(f"Invalid number of units: {num_units}. Expected 3 or 4.")


def get_hand_cards(num_units=4) -> list[Card]:
    """Retrieve the current cards in the hand.

    Returns:
        list[Card]:   The hand of cards. It's a list of tuples; each tuple contains the card type,
                      the `np.ndarray` card, as an image, and a tuple with the top-left coordinates of the card.
    """
    if num_units == 3:
        return get_hand_cards_3_cards()

    hand_cards = capture_hand_image()

    # Determine the width of each column
    height, width = hand_cards.shape[:2]
    column_width = int(width / 8)  # Calculate the width of each column

    # Split the image into 8 equal columns -- TODO: Not the best way to do it, doesn't work well
    house_of_cards = [
        ([61 + i * column_width, 822, column_width, height], hand_cards[:, i * column_width : (i + 1) * column_width])
        for i in range(8)
    ]

    return [Card(determine_card_type(card[-1]), *card, determine_card_rank(card[-1])) for card in house_of_cards]


def get_hand_cards_3_cards() -> list[Card]:
    """Retrieve the current cards in the hand, when we can only use 3 cards.
    TODO: Implement specific pixel coordinates/values.

    Returns:
        list[Card]:   The hand of cards. It's a list of tuples; each tuple contains the card type,
                      the `np.ndarray` card, as an image, and a tuple with the top-left coordinates of the card.
    """
    hand_cards = capture_hand_image_3_cards()

    # Determine the width of each column
    height, width = hand_cards.shape[:2]
    column_width = int(width / 7)  # Calculate the width of each column

    # Split the image into 8 equal columns -- TODO: Not the best way to do it, doesn't work well
    house_of_cards = [
        ([52 + i * column_width, 822, column_width, height], hand_cards[:, i * column_width : (i + 1) * column_width])
        for i in range(7)
    ]

    return [
        Card(determine_card_type(card[-1], three_cards=True), *card, determine_card_rank(card[-1], three_cards=True))
        for card in house_of_cards
    ]


def set_card_colors(hand_of_cards: list[Card], list_of_colors: list[CardColors] = None) -> None:
    """Sets the color attribute of a hand of cards in-place"""

    if list_of_colors is None:
        print("[WARN] No list of colors provided, cannot set any card color")
        return

    for idx in len(hand_of_cards):
        color = CardColors(list_of_colors[idx // 2])
        print(f"Setting color: {color.name}")
        hand_of_cards[idx].card_color = color

    print("Card colors set successfully!")


def get_card_slot_region_image(screenshot: np.ndarray) -> np.ndarray:
    """Get the sub-image where the card slots are"""
    return crop_region(screenshot, Coordinates.get_coordinates("card_slots_region"))


def extract_units_types() -> list[np.ndarray]:
    """Get a of images corresponding to the unit types, in order"""
    screenshot, _ = capture_window()

    units_window = crop_region(screenshot, Coordinates.get_coordinates("4_units_region"))

    # Determine the width of each column
    _, width = units_window.shape[:2]
    column_width = int(width / 4)

    # For each on
    units = [units_window[:, column_width * i : column_width * (i + 1)] for i in range(4)]
    units_types = []
    for unit in units:
        unit_type = crop_image(unit, (84, 5), (97, 15))
        units_types.append(unit_type)

    return units_types


def determine_unit_types() -> list[CardColors]:
    """Directly return a list of unit colors (types)"""
    unit_colors_im = extract_units_types()
    unit_types = []
    for color_im in unit_colors_im:
        u_type = UnitTypePredictor.predict_unit_type(color_im)
        unit_types.append(u_type)
    return unit_types


def determine_card_type(card: np.ndarray | None, three_cards: bool = False) -> CardTypes:
    """Predict the card type"""

    # First, use the ground predictor. If it returns GROUND, no need to explore further
    if card is None or GroundCardPredictor.is_ground_card(
        get_card_interior_image(card, num_units=3 if three_cards else 4)
    ):
        return CardTypes.GROUND

    # If the above didn't return GROUND, explore it further. This logic allows for backwards compatibility (with Bird, for instance)
    card_type_image = get_card_type_image_3_cards(card) if three_cards else get_card_type_image(card)
    card_type = CardTypePredictor.predict_card_type(card_type_image)
    # If we predict GROUND, assume it's an ULTIMATE, therefore relying entirely on the GroundCardPredictor
    if card_type == CardTypes.GROUND:
        # print("Detecting GROUND, but setting ULTIMATE instead. Is this correct?")
        card_type = CardTypes.ULTIMATE
    return card_type


def determine_card_merge(card_1: Card | None, card_2: Card | None) -> bool:
    """Predict whether two cards are going to merge"""

    if card_1.card_type in [CardTypes.NONE, CardTypes.GROUND] or card_2.card_type in [CardTypes.NONE, CardTypes.GROUND]:
        return 0

    card_1_interior = get_card_interior_image(card_1.card_image)
    card_2_interior = get_card_interior_image(card_2.card_image)

    return (
        CardMergePredictor.predict_card_merge(card_1_interior, card_2_interior)
        and card_1.card_rank == card_2.card_rank
        and card_1.card_rank.value in {0, 1}  # Only merge if both cards are BRONZE or SILVER
    )


def determine_card_rank(card: np.ndarray, three_cards: bool = False) -> CardRanks:
    """Predict the card rank"""
    if find(vio.bronze_card, card, threshold=0.7):
        return CardRanks.BRONZE

    if find(vio.silver_card, card, threshold=0.7):
        return CardRanks.SILVER

    return (
        CardRanks.GOLD
        if find(vio.gold_card, card, threshold=0.7)
        else (
            CardRanks.ULTIMATE
            if determine_card_type(card, three_cards=three_cards) == CardTypes.ULTIMATE
            else CardRanks.NONE
        )
    )


def is_amplify_card(card: Card) -> bool:
    """Identify if a card is amplify or Thor"""
    if card.card_image is None:
        return 0

    card_interior = get_card_interior_image(card.card_image)
    return AmplifyCardPredictor.is_amplify_card(card_interior)


def is_hard_hitting_card(card: Card) -> bool:
    """Identify if a card is a card-hitting card"""
    if card.card_image is None:
        return 0

    card_interior = get_card_interior_image(card.card_image)
    return HAMCardPredictor.is_HAM_card(card_interior)


def is_Thor_card(card: Card) -> bool:
    """Identify Thor cards"""
    if card.card_image is None:
        return 0
    card_interior = get_card_interior_image(card.card_image)
    return ThorCardPredictor.is_Thor_card(card_interior)


def is_Meli_card(card: Card) -> bool:
    """Identify a Traitor Meli card"""
    return not is_ground_card(card) and (
        find(vio.meli_ult, card.card_image)
        or find(vio.meli_aoe, card.card_image)
        or find(vio.meli_ampli, card.card_image)
    )


def is_ground_card(card: Card) -> bool:
    """Return whether a card is of type GROUND"""
    return card.card_type in [CardTypes.GROUND, CardTypes.NONE]


def is_ground_region(screenshot: np.ndarray, rectangle: tuple[float, float, float, float], plot: bool = False) -> bool:
    """Given an entire screenshot and a rectangle of a region with [x,y,w,h], return whether the region is ground"""
    region_image = crop_image(
        screenshot, (rectangle[0], rectangle[1]), (rectangle[0] + rectangle[2], rectangle[1] + rectangle[3])
    )

    is_ground = GroundCardPredictor.is_ground_card(region_image)
    if plot and is_ground:
        print("IS GROUND!")
        display_image(region_image, "Region to check if ground")
    return is_ground


def is_stance_cancel_card(card: Card) -> bool:
    """Return whether the card is Stance Cancel"""
    if card.card_image is None:
        return False
    return find(vio.freyja_st, card.card_image) or find(vio.margaret_st, card.card_image)


def is_hard_hitting_snake_card(card: Card) -> bool:
    """Return whether a card can be used as hard-hitting on Snake (excluding ultimates)"""
    if card.card_image is None:
        return False
    card_image = card.card_image
    return (
        find(vio.mael_aoe, card_image)
        or find(vio.mael_st, card_image)
        or find(vio.freyja_st, card_image)
        or find(vio.freyja_aoe, card_image)
    )


def display_image(image: np.ndarray, title: str = "Image"):
    cv2.imshow(title, image)
    cv2.waitKey(0)
    cv2.destroyAllWindows()


def load_dataset(glob_pattern: str) -> tuple[list | np.ndarray, np.ndarray]:
    """Return all the data and labels together, based on the specified file pattern"""
    dataset = []
    all_labels = []

    for filepath in glob.iglob(glob_pattern):
        print(f"Loading {filepath}...")
        local_data = pickle.load(open(filepath, "rb"))
        data, labels = local_data["data"], local_data["labels"]

        dataset.append(data)
        all_labels.append(labels)

    try:
        dataset = np.concatenate(dataset, axis=0)
    except ValueError:
        print("Error concatenating dataset, returning list instead")

    all_labels = np.concatenate(all_labels, axis=0)

    return dataset, all_labels


def save_model(model: KNeighborsClassifier | LogisticRegression, filename: str):
    """Save the model in file"""
    model_path = os.path.join("models", f"{filename}")
    with open(model_path, "wb") as pfile:
        pickle.dump(model, pfile)

    print(f"Model saved in '{model_path}'")


def type_word(word: str):
    """Types a word to the screen; useful to re-introduce the password if needed"""
    # To simulate human typing, just for fun
    delays = [random.uniform(0.1, 0.2) for _ in word]
    for char, delay in zip(word, delays):
        pyautogui.write(char)
        pyautogui.sleep(delay)  # Sleep for the given delay before typing the next character


_LAUNCHER_SPOT_FILE = "launcher_button_spot.txt"  # screen x,y of the launcher's Run Game / Update Game button
_UPDATE_MAX_WAIT = 30 * 60  # seconds to wait for a launcher update to finish


def _save_launcher_spot(rectangle):
    try:
        x, y = get_click_point_from_rectangle(rectangle)
        with open(_LAUNCHER_SPOT_FILE, "w") as f:
            f.write(f"{int(x)},{int(y)}")
    except Exception:
        pass


def _load_launcher_spot():
    try:
        with open(_LAUNCHER_SPOT_FILE) as f:
            x, y = f.read().strip().split(",")
            return int(x), int(y)
    except Exception:
        return None


_LAUNCHER_TITLE = "Netmarble Launcher"


def _show_launcher() -> bool:
    """Restore the Netmarble Launcher if it's minimized and bring it to the front, so its button can be seen."""
    try:
        hwnd = win32gui.FindWindow(None, _LAUNCHER_TITLE)
        if not hwnd:
            return False
        if win32gui.IsIconic(hwnd):
            print("Launcher is minimized - restoring it...")
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        else:
            win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
        try:
            pyautogui.press("alt")  # lets SetForegroundWindow work from a background process
            win32gui.SetForegroundWindow(hwnd)
        except Exception:
            pass
        time.sleep(2)
        return True
    except Exception as e:
        print(f"Couldn't bring the launcher up: {e}")
        return False


def re_open_7ds_window() -> bool:
    """Re-open the 7DS window"""
    # Maybe the 7DS window is closed, so we need to re-open it
    if not is_7ds_window_open():
        entire_screen = capture_screen()
        print("7DS window has been closed!")
        if find_and_click(vio.server_cancel, entire_screen) or find_and_click(vio.update_game_ok, entire_screen):
            print("We cannot open the game...")
        time.sleep(5)  # Let's sleep to allow the game to be closed properly...
        _show_launcher()  # the launcher is often minimized; then its Run Game / Update Game button isn't on screen
        entire_screen = capture_screen()  # Let's re-capture it to avoid clicking on a stale image
        rectangle = vio.run_game.find(entire_screen, threshold=0.7)
        if rectangle.size:
            _save_launcher_spot(rectangle)  # remember the button's spot for when it says Update Game
            click_im(rectangle, (0, 0))
            print("Trying to re-open the game...")
            time.sleep(5)  # Let's wait for a while
            return True
        # No Run Game: the launcher shows Update Game in the same spot, so click there and wait for the update
        spot = _load_launcher_spot()
        if spot:
            print("No Run Game in the launcher - clicking the button's spot (Update Game)...")
            click_im(spot, (0, 0))
            return _wait_for_update_then_run(spot)
        print("No Run Game in the launcher, and its spot isn't known yet.")
    print("Failed to re-open the game.")
    return False


def _wait_for_update_then_run(spot) -> bool:
    """After clicking Update Game: wait until the game opens or the button says Run Game again, then click it."""
    start = time.time()
    while time.time() - start < _UPDATE_MAX_WAIT:
        time.sleep(10)
        if is_7ds_window_open():  # the click started the game, or the launcher ran it after the update
            print("Game opened.")
            return True
        _show_launcher()  # keep the launcher visible, or nothing below can be found or clicked
        entire_screen = capture_screen()
        find_and_click(vio.update_game_ok, entire_screen)  # confirmation popups during the update
        rectangle = vio.run_game.find(entire_screen, threshold=0.7)
        if rectangle.size:
            click_im(rectangle, (0, 0))
            print("Update done - running the game...")
            time.sleep(5)
            return True
    print("The game update did not finish in time.")
    return False


import collections as _collections
import sys as _sys


class _ConsoleTee:
    """Wraps stdout/stderr: output still goes to the console, and the last few hundred lines are kept so alerts can
    attach them (send_push_notification)."""

    _lines = _collections.deque(maxlen=400)
    _partial = {"": ""}

    def __init__(self, stream):
        self._stream = stream

    def write(self, text):
        try:
            if isinstance(text, str) and text:
                buf = _ConsoleTee._partial[""] + text
                *done, rest = buf.split("\n")
                _ConsoleTee._partial[""] = rest
                for line in done:
                    _ConsoleTee._lines.append(line.rstrip("\r"))
        except Exception:
            pass
        return self._stream.write(text)

    def flush(self):
        return self._stream.flush()

    def __getattr__(self, name):
        return getattr(self._stream, name)

    @classmethod
    def recent(cls, max_lines: int = 150, max_chars: int = 15000) -> str:
        lines = list(cls._lines)[-max_lines:]
        if cls._partial[""]:
            lines.append(cls._partial[""])
        return "\n".join(lines)[-max_chars:]


def _install_console_tee():
    for name in ("stdout", "stderr"):
        stream = getattr(_sys, name, None)
        if stream is not None and not isinstance(stream, _ConsoleTee):
            setattr(_sys, name, _ConsoleTee(stream))


_install_console_tee()


def send_push_notification(message: str, screenshot: np.ndarray | None = None):
    """Send a stuck/recovery alert to ntfy.sh and/or a Discord webhook, optionally with a screenshot attachment.

    Config (scripts/config/config.yaml): ntfy_private_channel and/or discord_webhook_url. Either, both or neither."""
    try:  # phone app: keep every alert (with its picture) for the app's notifications
        from utilities.app_events import add_event

        _app_jpg = None
        if screenshot is not None:
            _ok, _buf = cv2.imencode(".jpg", screenshot, [cv2.IMWRITE_JPEG_QUALITY, 80])
            _app_jpg = _buf.tobytes() if _ok else None
        add_event("alert", message, _app_jpg, "jpg")
    except Exception as e:
        print(f"Failed to save the alert for the phone app: {e}")
    channel = config.get("ntfy_private_channel")
    discord_url = (config.get("discord_webhook_url") or "").strip()
    if not channel and not discord_url:
        return

    def _send():
        jpg = None
        if screenshot is not None:
            try:
                _, buf = cv2.imencode(".jpg", screenshot, [cv2.IMWRITE_JPEG_QUALITY, 80])
                jpg = buf.tobytes()
            except Exception as e:
                print(f"Failed to encode screenshot for notification: {e}")
        if channel:
            try:
                url = f"https://ntfy.sh/{channel}"
                if jpg is not None:
                    requests.post(
                        url, data=jpg, headers={"Filename": "stuck_screenshot.jpg", "Title": message}, timeout=10
                    )
                else:
                    requests.post(url, data=message.encode("utf-8"), timeout=10)
            except requests.RequestException as e:
                print(f"Failed to send push notification: {e}")
        if discord_url:
            try:
                content = message[:1900]
                files = {}
                if jpg is not None:
                    files["file1"] = ("stuck_screenshot.jpg", jpg, "image/jpeg")
                console_text = _ConsoleTee.recent()
                if console_text:
                    files["file2"] = ("console.txt", console_text.encode("utf-8", "replace"), "text/plain")
                if files:
                    requests.post(discord_url, data={"content": content}, files=files, timeout=15)
                else:
                    requests.post(discord_url, json={"content": content}, timeout=15)
            except requests.RequestException as e:
                print(f"Failed to send Discord notification: {e}")

    threading.Thread(target=_send, daemon=True).start()


def click_battle_menu(screenshot: np.ndarray, window_location) -> bool:
    """In the tavern, click the Battle button (its old or its new look)"""
    if find_and_click(vio.battle_menu, screenshot, window_location, threshold=0.6) or find_and_click(
        vio.battle_menu_button, screenshot, window_location, threshold=0.75
    ):
        return True

    # Not found: another language or tavern decoration, or a window of the wrong size. Look for the swords alone.
    global _last_battle_icon_search, _battle_icon_noted
    if screenshot is None or time.time() - _last_battle_icon_search < 1.5:
        return False
    _last_battle_icon_search = time.time()
    point, scale = find_battle_icon(screenshot)
    if point is None:
        return False
    if not _battle_icon_noted:
        _battle_icon_noted = True
        print(f"[CHECK] Found Battle by its swords only (size {scale:.0%} of normal).")
        print_setup_check()
    click_im(point, window_location)
    time.sleep(POST_CLICK_WAIT)
    return True


_last_battle_icon_search = 0.0
_battle_icon_noted = False


def find_battle_icon(screenshot: np.ndarray, threshold=0.75):
    """The swords of the tavern's Battle button at any window size: ((x, y), scale), or (None, 0)."""
    icon = vio.battle_icon.needle_img
    if icon is None:
        return None, 0
    height, width = screenshot.shape[:2]
    top, left = int(height * 0.5), int(width * 0.6)  # it sits at the lower right
    area = screenshot[top : int(height * 0.95), left:, :3]
    best, point, best_scale = threshold, None, 0
    for scale in np.arange(0.65, 1.5, 0.04):
        needle = cv2.resize(
            icon, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
        )
        if needle.shape[0] > area.shape[0] or needle.shape[1] > area.shape[1]:
            continue
        score, (x, y) = score_template(area, needle)
        if score > best:
            best, best_scale = score, scale
            point = (left + x + needle.shape[1] // 2, top + y + needle.shape[0] // 2)
    return point, best_scale


def print_setup_check() -> None:
    """Say in the log what usually makes the bot blind or its clicks useless: window size and administrator rights."""
    if str(config.get("game_version", "")).strip().lower() == "japan":
        print("[CHECK] Game version: Japan (only for the Japanese game; for the English one switch it to Global).")
    want_w, want_h = 538, 921  # game window size the bot's pictures are made for
    try:
        hwnd = win32gui.FindWindow(None, "7DS")
        if not hwnd:
            print("[CHECK] The 7DS window isn't open. The bot needs the official PC client.")
            return
        left, top, right, bottom = win32gui.GetClientRect(hwnd)
        width, height = right - left, bottom - top
        screen_w = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
        screen_h = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)
        admin = bool(windll.shell32.IsUserAnAdmin())
        print(
            f"[CHECK] Game window {width}x{height} (needs {want_w}x{want_h}), screen {screen_w}x{screen_h}, "
            f"administrator: {'yes' if admin else 'NO'}"
        )
        if abs(width - want_w) > 15 or abs(height - want_h) > 25:
            print("[CHECK] WARNING: wrong window size, so the bot can't recognise most buttons. Press 'Resize game'.")
            if screen_h < want_h + 60:
                print(f"[CHECK] WARNING: this screen is only {screen_h} pixels high; the game window needs about 960.")
        if not admin:
            print("[CHECK] WARNING: not running as administrator, so Windows can ignore the bot's clicks in the game. "
                  "Close the bot, open it again and say yes to the administrator question.")
    except Exception as exc:
        print(f"[CHECK] setup check failed: {exc!r}")


_language_checked = False


def warn_wrong_game_version() -> None:
    """The bot is on Game Version = Japan but the game is in English: say so once. With the Japanese pictures it can't
    see the English buttons and just stands in the tavern. Does nothing on Global."""
    global _language_checked
    if _language_checked:
        return
    try:
        from utilities.app_config import get_game_version

        if get_game_version() != "japan":
            _language_checked = True
            return
        screenshot, _ = capture_window()
        english = cv2.imread(os.path.join("images", "battle_menu.jpg"))  # the tavern's "Battle" in both languages
        japanese = cv2.imread(os.path.join("images", "japan", "battle_menu.jpg"))
        if screenshot is None or english is None or japanese is None:
            return
        area = screenshot[600:800, 380:, :3]  # lower right, where the Battle button is
        score_en, score_jp = score_template(area, english)[0], score_template(area, japanese)[0]
        if score_jp >= 0.7 and score_jp > score_en:
            _language_checked = True  # really the Japanese game
        elif score_en >= 0.7 and score_en > score_jp + 0.15:
            _language_checked = True
            text = (
                "The bot is set to Japan, but the game is in English, so it can't see the buttons. "
                "Press Stop, click 'Japan' in the bar at the top so it says 'Global', then press Start."
            )
            print_clr(f"[CHECK] WARNING: {text}", color="#ef4444")
            send_push_notification(text, screenshot)
    except Exception as exc:
        _language_checked = True
        print(f"[CHECK] game version check failed: {exc!r}")


def click_in_weekly_tab(entry: Vision, screenshot: np.ndarray, window_location, threshold=0.7) -> bool:
    """Battle menu entries that moved to the Weekly tab (Demonic Beast Battle, Knighthood Boss): click the entry if it
    shows, else open the Weekly tab (the entry is clicked on the next screenshot). True if the entry was clicked"""
    if find_and_click(entry, screenshot, window_location, threshold=threshold):
        return True
    find_and_click(vio.weekly_tab, screenshot, window_location, threshold=0.75) or find_and_click(
        vio.weekly, screenshot, window_location, threshold=0.8
    )
    return False


def click_in_daily_tab(entry: Vision, screenshot: np.ndarray, window_location, threshold=0.7) -> bool:
    """Battle menu entries in the Daily tab (Gold / Evolution / Enhancement dungeons): click the entry if it shows,
    else open the Daily tab by its button. True if the entry was clicked"""
    if find_and_click(entry, screenshot, window_location, threshold=threshold):
        return True
    find_and_click(vio.daily, screenshot, window_location, threshold=0.8)
    return False
