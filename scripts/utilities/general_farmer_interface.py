import abc
import threading
import time
from collections import defaultdict
from datetime import datetime
from enum import Enum

import pyautogui
import utilities.vision_images as vio
from utilities.capture_window import capture_window
from utilities.constants import *
from utilities.coordinates import Coordinates
from utilities.daily_farming_logic import DailyFarmer
from utilities.daily_farming_logic import States as DailyFarmerStates
from utilities.general_fighter_interface import IFighter
from utilities.app_config import config, get_game_sync_code, get_minutes_to_wait_before_login, wait_if_paused
from utilities.utilities import (
    check_for_reconnect,
    close_game,
    drag_im,
    find,
    find_and_click,
    press_key,
    print_setup_check,
    warn_wrong_game_version,
    seconds_since_reconnect,
    send_push_notification,
    type_word,
)


class States(Enum):
    LOGIN_SCREEN = 0
    DAILY_RESET = 1
    CHECK_IN = 2
    DAILIES_STATE = 6
    FORTUNE_CARD = 7


class IFarmerMeta(abc.ABCMeta):
    """Metaclass that auto-prints [POT] whenever stamina_pots is incremented."""

    @property
    def stamina_pots(cls):
        return cls._stamina_pots

    @stamina_pots.setter
    def stamina_pots(cls, value):
        old = getattr(cls, "_stamina_pots", 0)
        cls._stamina_pots = value
        if value > old:
            print("[POT]")


class IFarmer(metaclass=IFarmerMeta):
    """Generic farmer interface."""

    # For thread-safe variables
    _lock = threading.Lock()

    # For type helping
    current_state: int
    fighter: IFighter
    _stamina_pots: int = 0  # managed by IFarmerMeta — use IFarmer.stamina_pots

    # Keep track of the defeats in an organized manner
    dict_of_defeats = defaultdict(int)

    # Store the account password in this instance
    password: str | None = None

    # The thread for doing dailies
    dailies_thread: threading.Thread | None = None
    # Keep track if we've done the daily check in
    daily_checkin = False

    # After a daily reset with dailies off: clear the reset popups, then go back to this state (no check-in)
    _reset_resume_state = None
    _membership_taps = 0
    # More dailies stuff
    logged_out_time: float = time.time()
    # Login retries since the last successful login, for backing off when logins keep failing (e.g. maintenance)
    login_tries: int = 0
    last_login_try: float = 0.0
    LOGIN_BACKOFF = (0, 60, 120, 300, 600, 900, 1800)  # seconds before retry 1, 2, 3, ...
    first_login: bool = False
    # Typing the password: a wrong one must not be typed forever
    PASSWORD_TRIES = 4
    PASSWORD_RETRY_SECONDS = 20
    password_tries: int = 0
    last_password_try: float = 0.0
    _last_password_load: float = 0.0
    _password_warned: bool = False

    # To allow every farmer instance to do dailies
    daily_farmer = None

    # Whether we want to do dailies
    do_dailies: bool = False

    # To keep track of whether we're doing dailies
    doing_dailies = False

    # Manual keepalive support for long-running operations with no state/click changes
    _keepalive_until: float = 0.0
    _keepalive_reason: str | None = None

    def __init__(self, *, do_daily_pvp: bool = False):
        """Just to initialize the Daily Farmer"""
        self._keepalive_until = 0.0
        self._keepalive_reason = None
        IFarmer.daily_farmer = DailyFarmer(
            starting_state=DailyFarmerStates.IN_TAVERN_STATE,
            do_daily_pvp=do_daily_pvp,
            complete_callback=None,
        )

    def keep_alive(self, duration_seconds: float = 120, reason: str | None = None):
        """Emit a manual keepalive to temporarily suppress runtime stuck alerts.

        Use this in farmer logic for known long-running phases where state and click activity
        are legitimately quiet (for example, long animation, loading, or battle waits).
        """
        keepalive_seconds = max(0.0, float(duration_seconds))
        keepalive_until = time.time() + keepalive_seconds

        with IFarmer._lock:
            self._keepalive_until = max(self._keepalive_until, keepalive_until)
            if reason is not None:
                self._keepalive_reason = reason

    def get_keepalive_deadline(self) -> float:
        """Return the keepalive deadline timestamp (epoch seconds)."""
        with IFarmer._lock:
            return self._keepalive_until

    def before_state_loop_iteration(self) -> None:
        """Hook called at the beginning of each shared state-loop iteration."""

    def on_unknown_state(self) -> None:
        """Raise a clear error when a farmer reaches a state it cannot dispatch."""
        raise RuntimeError(f"Unknown farmer state: {self.current_state}")

    def handle_global_state(self, login_return_state: States) -> bool:
        """Handle global farmer states shared by multiple farming loops."""
        if self.current_state == States.DAILY_RESET:
            self.daily_reset_state()
            return True

        if self.current_state == States.CHECK_IN:
            self.check_in_state()
            return True

        if self.current_state == States.DAILIES_STATE:
            self.dailies_state()
            return True

        if self.current_state == States.FORTUNE_CARD:
            self.fortune_card_state()
            return True

        if self.current_state == States.LOGIN_SCREEN:
            self.login_screen_state(initial_state=login_return_state)
            return True

        return False

    def run_state_loop(
        self,
        state_handlers: dict,
        *,
        login_return_state,
        sleep_seconds=0.6,
        check_reconnect=True,
        login_check=True,
    ):
        """Run a farmer's local state machine with shared reconnect/login/global-state handling."""
        self._route_state = login_return_state  # where the failsafe / daily reset restart the farmer from the tavern
        # Pause between two looks at the screen (menus): at most `loop_sleep_seconds` (config.yaml, default 0.35)
        try:
            from utilities.app_config import config as _cfg

            sleep_seconds = min(float(sleep_seconds), float(_cfg.get("loop_sleep_seconds", 0.35)))
        except Exception:
            pass
        # Faster menus: the reconnect / login-screen checks (each its own screenshot + several searches) run every
        # 2 s instead of on every step, and the pause between steps is shorter. NOT while waiting for a demon invite:
        # the invite accept timing depends on the exact old loop, so LOOKING_FOR_DEMON keeps it unchanged.
        menu_sleep = min(sleep_seconds, 0.15)
        slow_checks_every = 2.0
        print_setup_check()
        last_slow_checks = 0.0
        while True:
            keep_old_timing = getattr(self.current_state, "name", "") == "LOOKING_FOR_DEMON"
            do_slow_checks = keep_old_timing or time.time() - last_slow_checks >= slow_checks_every
            if do_slow_checks:
                last_slow_checks = time.time()
            step_sleep = sleep_seconds if keep_old_timing else menu_sleep
            if check_reconnect and do_slow_checks and not check_for_reconnect():
                print("Let's try to log back in immediately...")
                IFarmer.first_login = True
            elif check_reconnect and not do_slow_checks:
                wait_if_paused()  # check_for_reconnect did this on every step

            if do_slow_checks:
                self.resume_route_after_reconnect(login_return_state)
                if not keep_old_timing:  # never while waiting for an invite
                    warn_wrong_game_version()

            self.before_state_loop_iteration()

            try:  # info popups no state handles (e.g. "Challenge restrictions removed!")
                from utilities import popup_guard as _pg

                if _pg.due():
                    _shot, _loc = capture_window()
                    if _pg.dismiss_known_popups(_shot, _loc):
                        continue
                    # Daily reset popups (login rewards are followed by Membership Perk / the fortune card):
                    # clear them in any farmer, dailies on or off, then restart the farmer's route from the tavern
                    if self.current_state not in (
                        States.DAILY_RESET,
                        States.FORTUNE_CARD,
                        States.CHECK_IN,
                        States.DAILIES_STATE,
                        States.LOGIN_SCREEN,
                    ) and (_pg.is_membership_perk(_shot) or find(vio.fortune_card, _shot, threshold=0.8)):
                        print("[RESET] Daily reset screens - clearing them, then back to farming.")
                        if not self.do_dailies:
                            IFarmer._reset_resume_state = login_return_state  # the farmer's route from the tavern
                        IFarmer._membership_taps = 0
                        self.current_state = States.DAILY_RESET
                        continue
            except Exception as _exc:
                pass

            if login_check and do_slow_checks:
                self.check_for_login_state()

            if self.handle_global_state(login_return_state):
                time.sleep(step_sleep)
                continue

            state_handler = state_handlers.get(self.current_state)
            if state_handler is None:
                self.on_unknown_state()

            state_handler()
            time.sleep(step_sleep)

    def resume_route_after_reconnect(self, route_state):
        """Reconnect can drop us in the tavern in the middle of a step: start the farmer's route again from there."""
        if seconds_since_reconnect() > 90 or self.current_state in (
            route_state,
            States.LOGIN_SCREEN,
            States.DAILY_RESET,
            States.CHECK_IN,
            States.DAILIES_STATE,
            States.FORTUNE_CARD,
            *getattr(self, "failsafe_quiet_states", ()),  # demon search / room / fight handle this themselves
        ):
            return
        screenshot, _ = capture_window()
        if find(vio.reconnect, screenshot):
            return  # the popup is still up
        if find(vio.battle_menu, screenshot, threshold=0.6) or find(vio.battle_menu_button, screenshot, threshold=0.75):
            print("[RECONNECT] Back in the tavern, continuing the farmer from there.")
            self.stop_fighter_thread()
            self.current_state = route_state

    @staticmethod
    def load_saved_password():
        """No password given at the start: use the saved one. Re-read now and then, so saving it in the
        window also helps a farmer that is already running."""
        if IFarmer.password or time.time() - IFarmer._last_password_load < 10:
            return
        IFarmer._last_password_load = time.time()
        config.reload()
        saved = str(config.get("game_password") or "").strip()
        if saved:
            IFarmer.password = saved

    def _password_ready(self) -> bool:
        """Whether to type the password now (says why not, once)."""
        self.load_saved_password()
        problem = None
        if not IFarmer.password:
            problem = "The game asks for the password, but none is saved. Save it in the farmer's Setup, or log in yourself."
        elif IFarmer.password_tries >= IFarmer.PASSWORD_TRIES:
            problem = (
                f"Logging in failed {IFarmer.password_tries} times, so I stopped typing the password. "
                "Check the saved password, then restart the farmer (or log in yourself)."
            )
        if problem:
            if not IFarmer._password_warned:
                IFarmer._password_warned = True
                print(f"[LOGIN] {problem}")
                send_push_notification(problem)
            time.sleep(1)
            return False
        if time.time() - IFarmer.last_password_try < IFarmer.PASSWORD_RETRY_SECONDS:
            time.sleep(1)  # the last try may still be loading
            return False
        IFarmer._password_warned = False
        IFarmer.password_tries += 1
        IFarmer.last_password_try = time.time()
        return True

    @staticmethod
    def _type_password():
        """Empty the selected field (a failed try leaves its text there), then type the password."""
        pyautogui.press("end")
        pyautogui.press("backspace", presses=40, interval=0.01)
        type_word(IFarmer.password)
        press_key("enter")

    def stop_fighter_thread(self):
        """Send a STOP signal to the IFighter thread"""
        if hasattr(self, "fighter") and isinstance(self.fighter, IFighter):
            print("STOPPING FIGHTER!")
            self.fighter.stop_fighter()

    def exit_message(self):
        """Final message to display on the screen when CTRL+C happens"""
        print(f"We used {IFarmer.stamina_pots} stamina pots.")

    def print_defeats(self):
        """Print on-screen the defeats"""
        if len(IFarmer.dict_of_defeats):
            print("Defeats:")
            for key, val in IFarmer.dict_of_defeats.items():
                print(f"* {key} -> Lost {val} times")

    def fight_complete_callback(self, **kwargs):
        """Callback used for the fighter to notify the farmer when the fight has ended.
        Not abstract since not all farmers use a fighter, and therefore a 'fight complete callback'.
        """

    def exit_farmer_state(self, msg: str | None = None):
        """Exit the farming!"""
        if msg is None:
            msg = "Terminating process: farming cycle completed."
        raise KeyboardInterrupt(msg)

    def check_for_dailies(self) -> bool:
        """Return whether we have to do our dailies"""
        now = datetime.now(PACIFIC_TIMEZONE)
        if self.do_dailies and (not IFarmer.daily_checkin and now.hour == CHECK_IN_HOUR):
            print("Let's do all the dailies!")
            self.current_state = States.DAILY_RESET
            return True
        return False

    def maybe_reset_daily_checkin_flag(self):
        """Reset the flag for the next day"""
        now = datetime.now(PACIFIC_TIMEZONE)
        if now.hour > CHECK_IN_HOUR and IFarmer.daily_checkin:
            print("Resetting daily checkin")
            IFarmer.daily_checkin = False

    def login_screen_state(self, initial_state: States):
        """We're at the login screen, need to login!"""
        screenshot, window_location = capture_window()

        # First of all, if we have a 'cancel', click that first!
        if find_and_click(vio.cancel, screenshot, window_location):
            return

        # After logging in, the daily screens (Membership Perk, check-in events, inventory full...) come up while we're
        # still in this state, which only knew Ok/Skip - it sat on Membership Perk (17-12-2026). Close them here too.
        try:
            from utilities import popup_guard as _pg

            if _pg.dismiss_known_popups(screenshot, window_location, force=True):
                return
            if _pg.is_membership_perk(screenshot):
                IFarmer._membership_taps = getattr(IFarmer, "_membership_taps", 0) + 1
                if IFarmer._membership_taps % 3:
                    print("[LOGIN] Closing Membership Perk (tap outside).")
                    _pg.tap_outside(screenshot, window_location)
                else:
                    press_key("esc")
                time.sleep(1.0)
                return
        except Exception as exc:
            print(f"[LOGIN] popup check failed: {exc}")

        # Flag to indicate if a successful login branch was detected
        login_attempted = False

        if find(vio.tavern, screenshot):
            IFarmer.login_tries = 0
            IFarmer.password_tries = 0
            IFarmer._password_warned = False
            print("Logged in successfully! Going back to the previous state...")
            self.current_state = States.DAILY_RESET if IFarmer.doing_dailies else initial_state
            login_attempted = True
            # Reset the 'doing_dailies' flag
            IFarmer.doing_dailies = False
        elif find(vio.connection_confrm_expired, screenshot):
            print("Connection confirmation expired!")
            close_game()
            return

        # Only try to log in if enough time has passed since the last logout
        if (
            not login_attempted
            and not IFarmer.first_login
            and time.time() - IFarmer.logged_out_time < get_minutes_to_wait_before_login() * 60
        ):
            time.sleep(1)
            return

        # Logins keep failing (server maintenance, ...): wait longer before each new try instead of spamming them.
        # Applies with "log back in immediately" too, and after a game restart.
        # Only the login taps wait: popups (Skip, OK, updates) keep being handled meanwhile.
        backing_off = False
        if not login_attempted and IFarmer.login_tries:
            backoff = IFarmer.LOGIN_BACKOFF[min(IFarmer.login_tries, len(IFarmer.LOGIN_BACKOFF) - 1)]
            backing_off = time.time() - IFarmer.last_login_try < backoff

        # In case we have an update
        find_and_click(vio.ok_main_button, screenshot, window_location)

        if find_and_click(vio.skip, screenshot, window_location, threshold=0.6) or find(
            vio.fortune_card, screenshot, threshold=0.8
        ):
            if IFarmer.do_dailies:
                print("We're seeing a daily reset!")
                self.current_state = States.DAILY_RESET
            login_attempted = True

        # In case the game needs to update
        elif find_and_click(vio.yes, screenshot, window_location):
            print("Downloading update...")

        # The password pages come before the back-off: that one only spaces out the taps on the title screen
        elif find(vio.sync_code, screenshot):
            # The 'sync data' page: type the sync code, then the password
            sync_code = get_game_sync_code()
            if sync_code is None:
                print("We're on the 'sync data' page, but there's no sync code in Settings. Can't log in!")
                time.sleep(5)
                return
            if self._password_ready():
                print("We're on the 'sync data' page, logging in with the sync code...")
                find_and_click(
                    vio.sync_code,
                    screenshot,
                    window_location,
                    point_coordinates=Coordinates.get_coordinates("sync_code"),
                    sleep_time=0.5,
                )
                type_word(sync_code)
                find_and_click(vio.password, screenshot, window_location, sleep_time=0.5)
                self._type_password()
                time.sleep(3)  # Wait for proper login

        elif find(vio.password, screenshot):
            if self._password_ready():
                print(f"[LOGIN] Typing the password (try {IFarmer.password_tries} of {IFarmer.PASSWORD_TRIES})...")
                find_and_click(vio.password, screenshot, window_location, sleep_time=0.5)
                self._type_password()
                time.sleep(3)  # Wait for proper login

        elif backing_off:
            time.sleep(1)  # waiting before the next login try

        elif find_and_click(
            vio.global_server,
            screenshot,
            window_location,
            threshold=0.6,
            point_coordinates=Coordinates.get_coordinates("center_screen"),
        ):
            IFarmer.login_tries += 1
            IFarmer.last_login_try = time.time()
            nxt = IFarmer.LOGIN_BACKOFF[min(IFarmer.login_tries, len(IFarmer.LOGIN_BACKOFF) - 1)]
            print(f"Trying to log back in... (try {IFarmer.login_tries}; if it fails, next try in {nxt // 60 or nxt} "
                  f"{'min' if nxt >= 60 else 's'})")

        # Update first_login flag only once if a successful login/reset was detected
        if login_attempted and IFarmer.first_login:
            print("First login attempt was successful!")
            IFarmer.first_login = False

    def check_for_login_state(self):
        """Check whether we need to switch to the login state"""
        self.load_saved_password()
        # The bot lost the connection a moment ago: whatever login page shows up now comes from that,
        # so log back in right away (the waiting time in Settings is for when someone else logged in)
        after_reconnect = seconds_since_reconnect() < 300
        if not IFarmer.password and not after_reconnect and getattr(self.current_state, "name", "") == "LOOKING_FOR_DEMON":
            return  # as before: no extra work while waiting for an invite

        screenshot, window_location = capture_window()

        # Check if duplicate connection, if so click on 'ok_main_button'
        if IFarmer.password and find(vio.duplicate_connection, screenshot):
            find_and_click(vio.ok_main_button, screenshot, window_location)

            # And close the fighter thread if open
            self.stop_fighter_thread()

        elif self.current_state != States.LOGIN_SCREEN and (
            find(vio.password, screenshot)
            or find(vio.sync_code, screenshot)
            # After re-opening the game or a lost connection, it may land on the title screen instead
            or ((IFarmer.first_login or after_reconnect) and find(vio.global_server, screenshot))
        ):
            self.current_state = States.LOGIN_SCREEN
            IFarmer.logged_out_time = time.time()
            if after_reconnect and not IFarmer.first_login:
                IFarmer.first_login = True
                print("[RECONNECT] Back on the login screen. Logging in right away...")
            elif IFarmer.first_login:
                print("We're on the login screen after re-opening the game. Logging in right away...")
            else:
                print(f"We've been logged out! Waiting {get_minutes_to_wait_before_login()} mins to log back in...")

            # And close the fighter thread if open
            self.stop_fighter_thread()

            # Kill the dailies thread if it's running!
            if IFarmer.dailies_thread is not None and IFarmer.dailies_thread.is_alive():
                print("We were doing dailies! Let's continue when we log back in...")
                IFarmer.doing_dailies = True
                IFarmer.daily_farmer.kill_farmer()

    def fortune_card_state(self):
        """Open the fortune card"""
        screenshot, window_location = capture_window()

        if find(vio.ok_main_button, screenshot, threshold=0.8):
            print("Got a good fortune? Going back to daily reset state")
            self.current_state = States.DAILY_RESET
            return

        drag_im(
            Coordinates.get_coordinates("daily_fortune_bottom"),
            Coordinates.get_coordinates("daily_fortune_top"),
            window_location,
        )

    def daily_reset_state(self):
        """Click on skip as much as needed, check in, then go back to doing whatever we were doing"""
        screenshot, window_location = capture_window()

        if find(vio.fortune_card, screenshot, threshold=0.8):
            print("We're seeing a fortune card!")
            self.current_state = States.FORTUNE_CARD
            return

        # If we see a "cross", click it before clicking the OK button
        if find_and_click(vio.cross, screenshot, window_location, sleep_time=1):
            screenshot, window_location = capture_window()

        # Cancel the demon search
        find_and_click(vio.cancel_realtime, screenshot, window_location, sleep_time=1)

        # We may be receiving the daily rewards now
        find_and_click(vio.skip, screenshot, window_location, threshold=0.6, sleep_time=1)

        # We may be receiving the monthly subscription too: tap outside it (Esc if a tap didn't close it)
        from utilities import popup_guard as _pg

        if _pg.is_membership_perk(screenshot):
            IFarmer._membership_taps += 1
            if IFarmer._membership_taps % 3:
                print("[RESET] Closing Membership Perk (tap outside).")
                _pg.tap_outside(screenshot, window_location)
            else:
                press_key("esc")
            time.sleep(1.0)
            return

        # In case we're in the knighthood or something!
        if find_and_click(vio.ok_main_button, screenshot, window_location):
            return

        # Dailies off: no check-in - once the tavern's Battle button shows, go back to farming
        if IFarmer._reset_resume_state is not None and (
            find(vio.battle_menu, screenshot, threshold=0.6) or find(vio.battle_menu_button, screenshot, threshold=0.75)
        ):
            print(f"[RESET] Reset screens cleared - back to {IFarmer._reset_resume_state}.")
            self.current_state = IFarmer._reset_resume_state
            IFarmer._reset_resume_state = None
            IFarmer._membership_taps = 0
            return

        # Go to CHECK IN state
        if find(vio.knighthood, screenshot) or find(vio.search_for_a_kh, screenshot):
            print("Going to CHECK IN state")
            self.current_state = States.CHECK_IN
            return

        # Click on "Knighthood"
        if find_and_click(
            vio.battle_menu,
            screenshot,
            window_location,
            threshold=0.6,
            point_coordinates=Coordinates.get_coordinates("knighthood"),
            sleep_time=1,
        ):
            return

        # In case we have a "Start" mission
        find_and_click(vio.start_quest, screenshot, window_location)

        # In case an OK pop-up shows up
        find_and_click(vio.ok_main_button, screenshot, window_location, threshold=0.6)

        # Go to tavern
        if not find_and_click(vio.tavern, screenshot, window_location):
            # If we don't see the tavern button, just click on "back" till we get there
            find_and_click(vio.back, screenshot, window_location)

    def check_in_state(self):
        """Check in, and go back to"""
        screenshot, window_location = capture_window()

        # In case some random GW popup appears
        find_and_click(vio.cross, screenshot, window_location)

        if find(vio.search_for_a_kh, screenshot):
            print("We're not in any KH, we cannot check in...")
            press_key("esc")
            self.current_state = States.DAILIES_STATE
            # And reset daily checking
            IFarmer.daily_checkin = True
            return

        # Check in
        if find_and_click(vio.check_in, screenshot, window_location, sleep_time=2):
            print("Checked in successfully!")

        # Click on the reward
        find_and_click(vio.check_in_reward, screenshot, window_location, sleep_time=1)

        # Exit the knighthood after checking in...
        if find(vio.check_in_complete, screenshot):
            press_key("esc")

        if find(vio.battle_menu, screenshot, threshold=0.6):
            IFarmer.daily_checkin = True
            print("Going to do all dailies!")
            self.current_state = States.DAILIES_STATE

    def dailies_state(self):
        """Run the thread to do all dailies"""
        with IFarmer._lock:
            if (
                IFarmer.dailies_thread is None or not IFarmer.dailies_thread.is_alive()
            ) and self.current_state == States.DAILIES_STATE:
                IFarmer.dailies_thread = threading.Thread(target=self.daily_farmer.run, daemon=True)
                IFarmer.dailies_thread.start()
                print("Dailies farmer started!")

    @abc.abstractmethod
    def run(self):
        """Needs to be implemented by a subclass"""
