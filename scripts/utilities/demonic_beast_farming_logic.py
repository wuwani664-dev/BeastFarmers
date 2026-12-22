import abc
import threading
import time
from enum import Enum

import cv2
import numpy as np
import pyautogui as pyautogui
import utilities.vision_images as vio
from utilities.coordinates import Coordinates
from utilities.general_farmer_interface import (
    CHECK_IN_HOUR,
    IFarmer,
)
from utilities.general_farmer_interface import States as GlobalStates
from utilities.logging_utils import LoggerWrapper
from utilities.app_config import get_minutes_to_wait_before_login
from utilities.general_fighter_interface import FightingStates
from utilities.utilities import (
    click_battle_menu,
    click_in_weekly_tab,
    capture_window,
    get_window_size,
    click_im,
    crop_region,
    drag_im,
    find,
    find_and_click,
    find_reward_screen,
    find_floor_coordinates,
    score_template,
    screenshot_testing,
)

logger = LoggerWrapper("DBLogger", log_file="demonic_beast_logger.log")


class States(Enum):
    GOING_TO_DB = 0
    SET_PARTY = 1
    READY_TO_FIGHT = 2
    FIGHTING_FLOOR = 3
    RESETTING_DB = 4
    EXIT_FARMER = 5


class DemonicBeastFarmer(IFarmer):

    current_floor = 1

    # True once we know `current_floor` matches the game (we read a floor, reset the beast, or won a floor).
    # Then an unreadable floor number falls back to the counted floor instead of resetting the beast.
    _floor_counter_trusted = False

    # Keep track of how many times we've defeated floor 3
    num_floor_3_victories = 0
    num_victories = 0
    num_losses = 0

    # Beast search swipe counter; class-level to survive FarmingFactory crash recovery (same pattern as num_victories).
    _swipe_attempts = 0

    def __init__(
        self,
        starting_state=States.GOING_TO_DB,
        max_stamina_pots="inf",
        max_floor_3_clears="inf",
        demonic_beast_image: vio.Vision | None = None,
        reset_after_defeat=False,
        password: str | None = None,
        do_dailies=False,
        do_daily_pvp=True,
        logger=logger,
    ):
        super().__init__(do_daily_pvp=do_daily_pvp)

        # NOTE: In derived classes, make sure to initialize a `self.fighter` instance with the desired fighter and battle strategy

        # Store the account password in this instance if given
        if password:
            IFarmer.password = password
            print("Stored the account password locally in case we need to log in again.")
            print(f"We'll wait {get_minutes_to_wait_before_login()} mins. before attempting a log in.")

        # In case we want to do dailies at the specified hour
        IFarmer.do_dailies = do_dailies
        if do_dailies:
            print(f"We'll stop farming DemonicBeast at {CHECK_IN_HOUR} PT to do our dailies!")

        # Save the image we want
        self.db_image = demonic_beast_image

        # Save the logger
        self.logger = logger

        # After we lose, should we reset the Demonic Beast?
        self.reset_after_defeat = reset_after_defeat
        if reset_after_defeat:
            print("We're gonna reset the DB if we lose.")

        # Initialize the current state
        self.current_state = starting_state

        # Placeholder for the fight thread
        self.fight_thread = None

        # Ending conditions:
        # * One will just stop using stamina pots and wait till enough stamina is available.
        # * The other will exit the farmer when enough floor 3 clears have been reached (especially useful for floor 4's)
        self.max_stamina_pots = float(max_stamina_pots)
        if self.max_stamina_pots < float("inf"):
            print(f"We're gonna use at most {self.max_stamina_pots} stamina pots.")

        self.max_floor_3_clears = float(max_floor_3_clears)
        if self.max_floor_3_clears < float("inf"):
            print(f"We're gonna clear floor 3 at most {int(self.max_floor_3_clears)} times.")

        # For the login/dailies
        IFarmer.daily_farmer.add_complete_callback(self.dailies_complete_callback)

    def exit_message(self):
        self.logger.info(
            f"We beat {DemonicBeastFarmer.num_victories} floors, {DemonicBeastFarmer.num_floor_3_victories} times floor 3, and lost {DemonicBeastFarmer.num_losses} times."
        )
        self.logger.info(f"We used {IFarmer.stamina_pots} stamina pots.")

        self.print_defeats()

    def going_to_db_state(self):
        """This should be the original state. Let's go to the Demonic Beast menu"""
        screenshot, window_location = capture_window()

        if (
            DemonicBeastFarmer.current_floor == 1
            and find(vio.floor_3_cleared_db, screenshot)
            and not self._open_floors(screenshot)[0]
        ):
            print("Detected floor cleared image, moving to RESETTING_DB...")
            self.current_state = States.RESETTING_DB
            return

        # First of all, check whether it's time to do our dailies!
        if self.check_for_dailies():
            return
        self.maybe_reset_daily_checkin_flag()

        # When coming from 'resetting DB'
        find_and_click(vio.ok_main_button, screenshot, window_location)

        # If we're back in the tavern, click on the battle menu.
        click_battle_menu(screenshot, window_location)

        # In the battle menu: Demonic Beast Battle is in the Weekly tab
        click_in_weekly_tab(vio.demonic_beast_battle_entry, screenshot, window_location, threshold=0.75)

        # Older layout of the battle menu: click on Demonic Beast
        find_and_click(vio.demonic_beast, screenshot, window_location)

        # If we see we're inside the DB selection screen but don't see our DemonicBeast,
        # swipe right (up to 8 times, enough to reach the last beast, Surtr, from the first),
        # then left (up to 8 times), then start over
        if find(vio.demonic_beast_battle, screenshot) and not find(self.db_image, screenshot):
            DemonicBeastFarmer._swipe_attempts += 1
            if DemonicBeastFarmer._swipe_attempts > 16:
                DemonicBeastFarmer._swipe_attempts = 1
            if DemonicBeastFarmer._swipe_attempts > 8:
                print(f"Wrong demonic beast, attempt {DemonicBeastFarmer._swipe_attempts}, swiping left...")
                drag_im(
                    Coordinates.get_coordinates("left_swipe"),
                    Coordinates.get_coordinates("right_swipe"),
                    window_location,
                )
            else:
                print(f"Wrong demonic beast, attempt {DemonicBeastFarmer._swipe_attempts}, swiping right...")
                drag_im(
                    Coordinates.get_coordinates("right_swipe"),
                    Coordinates.get_coordinates("left_swipe"),
                    window_location,
                )
            time.sleep(0.5)
            return

        # Reset swipe counter once the beast is found
        DemonicBeastFarmer._swipe_attempts = 0

        # Go into the 'Demonic Beast' section
        find_and_click(self.db_image, screenshot, window_location)

        if find(vio.empty_party, screenshot) or find(vio.save_party, screenshot):
            # We have to set the party.
            print("Moving to state SET_PARTY")
            self.current_state = States.SET_PARTY

        elif find(vio.available_floor, screenshot, threshold=0.8):
            # We're in the Bird screen, but assuming the party is set. Go to READY FIGHT FLOOR 1 state!
            print("Moving to state READY_TO_FIGHT")
            self.current_state = States.READY_TO_FIGHT

    def set_party_state(self):

        screenshot, window_location = capture_window()

        if find_and_click(vio.ok_main_button, screenshot, window_location):
            # We're ready to start fighting floor 1!
            print("Moving to state READY_TO_FIGHT")
            self.current_state = States.READY_TO_FIGHT
            return

        # The party turned out to be set already (e.g. a popup fooled GOING_TO_DB): carry on
        if not find(vio.empty_party, screenshot) and not find(vio.save_party, screenshot):
            if DemonicBeastFarmer.current_floor == 1 and find(vio.floor_3_cleared_db, screenshot):
                print("Party is set, but this beast's floor 3 is cleared: moving to RESETTING_DB")
                self.current_state = States.RESETTING_DB
                return
            if find(vio.available_floor, screenshot, threshold=0.8):
                print("Party is already set, moving to state READY_TO_FIGHT")
                self.current_state = States.READY_TO_FIGHT
                return
            # Nothing recognisable for a while: start over from the beast screen
            self._set_party_misses = getattr(self, "_set_party_misses", 0) + 1
            if self._set_party_misses >= 10:
                self._set_party_misses = 0
                print("Can't find the party buttons, moving back to GOING_TO_DB")
                self.current_state = States.GOING_TO_DB
                return
        else:
            self._set_party_misses = 0

        # Click on "set party"
        find_and_click(vio.empty_party, screenshot, window_location)

        # Save the party
        find_and_click(vio.save_party, screenshot, window_location)

    def _resolve_unread_floor(self, floor_img_region: np.ndarray, db_floor: int, floors=(1, 2, 3)) -> int:
        """When the strict floor read failed: try a looser read, then the floor we counted ourselves.
        Also marks the floor counter as trusted once we know the floor."""
        # Strict read failed: take whichever floor image matches best, if it's still a decent match
        if db_floor == -1:
            scores = {}
            for floor, image in ((1, vio.floor1), (2, vio.floor2), (3, vio.floor3)):
                if floor not in floors:
                    continue
                try:
                    # Also a bit smaller: some PCs draw the texts at about 92%
                    needle = image.needle_img
                    scores[floor] = max(
                        score_template(
                            floor_img_region,
                            needle if scale == 1 else cv2.resize(needle, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA),
                        )[0]
                        for scale in (1, 0.95, 0.92, 0.89)
                    )
                except Exception:
                    scores[floor] = 0.0
            best_floor = max(scores, key=scores.get)
            print(f"Floor scores: {', '.join(f'{f}={s:.2f}' for f, s in scores.items())}")
            # Floor 4's number looks a bit like a 1 (0.73): be stricter for the beasts that have a floor 4
            if scores[best_floor] >= (0.85 if self._beast_has_floor_4() else 0.75):
                db_floor = best_floor
                print(f"Floor number read loosely as floor {db_floor}.")

        # Still unreadable: trust the floor we counted ourselves instead of resetting the beast
        # (always for Surtr, whose start screen says "Hall of Genesis Floor N"; for the others once the counter is known)
        counted = DemonicBeastFarmer.current_floor
        if db_floor in floors:
            self._unread_tries = 0
            DemonicBeastFarmer._floor_number_works = True
        elif self._beast_has_floor_4():
            # An unreadable number is most likely floor 4: go back and look again before trusting our own count,
            # and never trust it on a PC where the numbers can be read
            self._unread_tries += 1
            if self._unread_tries <= 4 or DemonicBeastFarmer._floor_number_works:
                return -1
            self._unread_tries = 0
        if db_floor == -1 and getattr(self, "floor_from_counter", False):
            db_floor = counted if counted in floors else 1
            print("Couldn't read the floor number, using the floor we counted.")
        elif db_floor == -1 and DemonicBeastFarmer._floor_counter_trusted and counted in floors:
            db_floor = counted
            print("Couldn't read the floor number, using the floor we counted.")

        if db_floor in floors:
            DemonicBeastFarmer._floor_counter_trusted = True

        return db_floor

    def determine_db_floor(self, screenshot: np.ndarray, threshold=0.9) -> int:
        """Determine the Demonic Beast floor"""
        # sourcery skip: assign-if-exp, reintroduce-else
        floor_img_region = crop_region(screenshot, Coordinates.get_coordinates("floor_region"))

        # display_image(floor_img_region)
        # screenshot_testing(floor_img_region, vio.floor2, threshold=threshold)

        # Default
        db_floor = -1

        if find(vio.floor2, floor_img_region, threshold=threshold):
            db_floor = 2
        elif find(vio.floor3, floor_img_region, threshold=threshold):
            db_floor = 3
        elif find(vio.floor1, floor_img_region, threshold=threshold):
            db_floor = 1

        db_floor = self._resolve_unread_floor(floor_img_region, db_floor)

        print(f"We're gonna fight floor {db_floor}.")

        return db_floor

    # Finding the way around floor 4, which stays open after a reset
    _floor_scrolls = 0
    _unread_tries = 0
    _floor_number_works = False  # a floor number was read clearly in this session

    def _beast_has_floor_4(self) -> bool:
        return any(self.db_image is image for image in (vio.hraesvelgr, vio.eikthyrnir, vio.skollandhati))

    @staticmethod
    def _open_floors(screenshot) -> tuple[list, bool]:
        """The arrows of the open floors 1-3 (lowest on the screen first), and whether floor 4's arrow is there too."""
        arrows, _ = vio.available_floor.find_all_rectangles(screenshot, threshold=0.8)
        floor_4 = vio.floor_3_cleared_db.find(screenshot, threshold=0.7)
        normal, floor_4_open = [], False
        for x, y, w, h in arrows:
            if floor_4 is not None and floor_4.size and floor_4[1] - 10 <= y + h / 2 <= floor_4[1] + floor_4[3] + 25:
                floor_4_open = True
            else:
                normal.append((int(x), int(y), int(w), int(h)))
        return sorted(normal, key=lambda rect: -rect[1]), floor_4_open

    @staticmethod
    def _scroll_floors(window_location, down=True):
        """Floors 1-3 are below floor 4"""
        start, end = ((530, 530), (530, 430)) if down else ((530, 430), (530, 530))
        drag_im(start, end, window_location, sleep_after_click=0.1, drag_duration=0.4)
        time.sleep(0.6)

    def _pick_floor(self, screenshot, window_location) -> bool:
        """On the floor list: open the floor to fight, never floor 4. True if this step is used up."""
        normal, floor_4_open = self._open_floors(screenshot)
        if normal:
            self._floor_scrolls = 0
            print("Opening the available floor...")
            click_im((get_window_size()[0] // 2, normal[0][1]), window_location)
            return False
        if not floor_4_open and not self._floor_scrolls:
            return False

        # Only floor 4's arrow in sight (or nothing, once we started scrolling): look below it, then above it
        self._floor_scrolls += 1
        if self._floor_scrolls <= 8:
            print(f"No open floor 1-3 in sight, scrolling ({self._floor_scrolls})...")
            self._scroll_floors(window_location, down=self._floor_scrolls <= 4)
            return True
        print("Floors 1-3 are cleared (only floor 4 is open), moving to RESETTING_DB...")
        self._floor_scrolls = 0
        with IFarmer._lock:
            DemonicBeastFarmer.current_floor = 1
        self.current_state = States.RESETTING_DB
        return True

    def proceed_to_floor_state(self):
        """Start the floor fight!"""

        screenshot, window_location = capture_window()

        # In case we didn't properly click it
        find_and_click(vio.ok_main_button, screenshot, window_location)

        # Open the available floor (1-3)
        if not find(vio.startbutton, screenshot) and self._pick_floor(screenshot, window_location):
            return

        # We may need to restore stamina
        if IFarmer.stamina_pots < self.max_stamina_pots and find_and_click(
            vio.restore_stamina, screenshot, window_location
        ):
            # Keep track of how many stamina pots we used
            IFarmer.stamina_pots += 1
            return
        elif find(vio.restore_stamina, screenshot):
            print(f"We reached the max number of {self.max_stamina_pots} stamina pots, not restoring stamina.")

        if find(vio.startbutton, screenshot):
            # We can determine the floor number!
            floor = self.determine_db_floor(screenshot)

            # We need to reset the DB fighter if we entered the wrong floor.
            # Keep the old floor number meanwhile, so a fight never starts as "floor -1".
            if floor == -1 and self._beast_has_floor_4() and self._unread_tries <= 4:
                print("This isn't floor 1-3 (probably floor 4), going back to the floor list...")
                if find_and_click(vio.back, screenshot, window_location):
                    time.sleep(1.5)
                    self._floor_scrolls = max(1, self._floor_scrolls)  # keep looking if nothing is in sight
                    self._scroll_floors(window_location, down=self._unread_tries <= 3)
                return
            if floor == -1:
                self._unread_tries = 0
                print("We entered the wrong floor! Resetting DB...")
                if find_and_click(vio.back, screenshot, window_location):
                    self.current_state = States.RESETTING_DB
                return

            with IFarmer._lock:
                DemonicBeastFarmer.current_floor = floor

        # Click on start
        find_and_click(vio.startbutton, screenshot, window_location)

        if find(vio.db_loading_screen, screenshot):
            # The 'Start' button went through, fight starting!
            print("Moving to state FIGHTING_FLOOR")
            self.current_state = States.FIGHTING_FLOOR

    def fighting_floor(self):
        """This state contains the entire fight."""

        screenshot, window_location = capture_window()

        # Skip the Demonic Beast screen
        find_and_click(vio.skip_bird, screenshot, window_location, threshold=0.6)

        # In case we see a 'Close' pop-up
        find_and_click(vio.close, screenshot, window_location, threshold=0.8)

        # If first reward
        if not find_and_click(vio.first_reward, screenshot, window_location) and find_reward_screen(screenshot):
            # Its other look: the fighter closes it. A reward also means we won, even if we missed the victory screen
            if self.fight_thread is not None and self.fighter.current_state == FightingStates.FIGHTING:
                self.fighter.current_state = FightingStates.FIGHTING_COMPLETE

        # Set the fight thread ONLY if we haven't changed the current state (due to a callback, for instance!)
        if (self.fight_thread is None or not self.fight_thread.is_alive()) and (
            self.current_state == States.FIGHTING_FLOOR
        ):
            self.fighter.prepare_for_new_fight()
            self.fight_thread = threading.Thread(
                target=self.fighter.run, daemon=True, args=(DemonicBeastFarmer.current_floor,)
            )
            self.fight_thread.start()
            print("DemonicBeast fighter started!")

        # We may have finished the fight already, let's check if we need to go back to the main screen
        if find(vio.available_floor, screenshot, threshold=0.9):
            # We finished the fight, let's go back to the main screen
            # The fighter waits for the loading screen, which is easy to miss: count its result here then,
            # or the floor count falls behind and we'd walk into floor 4 after floor 3
            result = self.fighter.current_state if self.fight_thread is not None else None
            print("We finished the fight but are still fighting? Get outta here!")
            self.stop_fighter_thread()
            if self.current_state != States.FIGHTING_FLOOR:
                return  # the fighter reported it itself in the meantime
            if result in (FightingStates.FIGHTING_COMPLETE, FightingStates.DEFEAT):
                self.fight_complete_callback(victory=result == FightingStates.FIGHTING_COMPLETE)
            else:
                self.current_state = States.READY_TO_FIGHT

    def fight_complete_callback(self, victory=True, phase="unknown"):
        """Called when the fight logic completes."""

        with IFarmer._lock:
            if victory:
                DemonicBeastFarmer.num_victories += 1

                print(f"Floor {DemonicBeastFarmer.current_floor} complete!")

                # Update the floor number
                DemonicBeastFarmer.current_floor = (DemonicBeastFarmer.current_floor % 3) + 1

                # Transition to another state or perform clean-up actions
                if DemonicBeastFarmer.current_floor == 1:  # Since we updated it already beforehand!
                    DemonicBeastFarmer.num_floor_3_victories += 1
                    print("[CLEAR]")

                    # Check if we need to exit the farmer due to reaching the max number of desired floor 3 clears
                    if DemonicBeastFarmer.num_floor_3_victories >= self.max_floor_3_clears:
                        print("We've reached the desired number of floor 3 clears, closing the farmer.")
                        self.current_state = States.EXIT_FARMER
                    else:
                        # Just reset the team
                        print("We defeated all 3 floors, gotta reset the DB.")
                        self.current_state = States.RESETTING_DB

                else:
                    # Go straight to the original states
                    print("Moving to GOING_TO_DB")
                    self.current_state = States.GOING_TO_DB

            else:
                print("The Demonic Beast fighter told me we lost... :/")
                print("[LOSS]")
                # print("Resetting the team in case the saved team has very little health")
                DemonicBeastFarmer.num_losses += 1
                IFarmer.dict_of_defeats[f"Floor {DemonicBeastFarmer.current_floor} Phase {phase}"] += 1

                if self.reset_after_defeat:
                    self.current_state = States.RESETTING_DB
                else:
                    self.current_state = States.GOING_TO_DB

            self.exit_message()

    def resetting_db_state(self):
        """If we've finished floor 3, we need to reset the Demonic Beast"""

        screenshot, window_location = capture_window()

        # Click on the confirmation window...
        if find_and_click(vio.ok_main_button, screenshot, window_location) or find(vio.set_db_party, screenshot):
            # Scroll down slightly to floor 1. The list needs a moment first: an early drag gets lost, and then only
            # floor 4 (which stays open) is in sight
            time.sleep(1.5)
            self._scroll_floors(window_location)
            # A freshly reset beast is always on floor 1
            with IFarmer._lock:
                DemonicBeastFarmer.current_floor = 1
                DemonicBeastFarmer._floor_counter_trusted = True
            print("Moving to the original state, GOING_TO_DB")
            self.current_state = States.GOING_TO_DB
            return

        # Click on the 'reset' button
        find_and_click(vio.reset_demonic_beast, screenshot, window_location, threshold=0.6)

    def dailies_complete_callback(self):
        """The dailies thread told us we're done with all the dailies, go back to regular farming"""
        with IFarmer._lock:
            print("All dailies complete! Going back to farming DemoncBeast.")
            IFarmer.dailies_thread = None
            self.current_state = States.GOING_TO_DB

    def run(self):

        self.run_state_loop(
            {
                States.GOING_TO_DB: self.going_to_db_state,
                States.SET_PARTY: self.set_party_state,
                States.READY_TO_FIGHT: self.proceed_to_floor_state,
                States.FIGHTING_FLOOR: self.fighting_floor,
                States.RESETTING_DB: self.resetting_db_state,
                States.EXIT_FARMER: self.exit_farmer_state,
            },
            login_return_state=States.GOING_TO_DB,
            sleep_seconds=0.6,
        )
