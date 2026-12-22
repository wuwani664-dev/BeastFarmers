import time

import numpy as np
import utilities.vision_images as vio
from utilities.card_data import Card
from utilities.coordinates import Coordinates
from utilities.general_fighter_interface import FightingStates, IFighter
from utilities.utilities import capture_window, find, find_and_click


class BirdFighter(IFighter):

    # Wait for each clicked card to land in its slot before reading the hand again (see IFighter)
    WAIT_FOR_CARD_TO_LAND = True

    current_floor = 1

    # Phase detection uses a tiny digit template that the matcher can miss on a single
    # frame (especially right after a transition, while the UI animates in). At the start
    # of each turn we give it a few extra fresh-capture attempts before committing — this
    # is crucial for floor 4, whose phase-2 silver gimmick is keyed off the phase turn.
    PHASE_DETECT_RETRIES = 3
    PHASE_DETECT_DELAY = 0.3

    def _confirm_phase_with_retries(self, screenshot: np.ndarray) -> None:
        """Re-attempt the existing phase detection a few times before the turn is played.

        Stops as soon as the digit reads cleanly (``_identify_phase`` returns a value —
        whether that confirms the current phase or a forward transition). Only an
        *unreadable* frame triggers a wait-and-recapture, so settled phases 2-4 cost
        nothing, while a missed/animating marker gets extra chances. Monotonic via
        ``_apply_detected_phase``, so a stray read can never regress the phase.
        """
        detected = self._identify_phase(screenshot)
        self._apply_detected_phase(detected)
        if detected is not None:
            return
        for attempt in range(1, self.PHASE_DETECT_RETRIES):
            time.sleep(self.PHASE_DETECT_DELAY)
            screenshot, _ = capture_window()
            detected = self._identify_phase(screenshot)
            if detected is not None:
                print(f"Phase marker read on retry {attempt}.")
                self._apply_detected_phase(detected)
                return
        # Still nothing — normal during phase 1 (which has no on-screen marker).

    def fighting_state(self):

        screenshot, window_location = capture_window()

        # In case we've been lazy and it's the first time we're doing Demonic Beast this week...
        find_and_click(
            vio.weekly_mission,
            screenshot,
            window_location,
            point_coordinates=Coordinates.get_coordinates("lazy_weekly_bird_mission"),
        )
        find_and_click(vio.daily_quest_info, screenshot, window_location)

        # To skip quickly to the rewards when the fight is done
        find_and_click(vio.creature_destroyed, screenshot, window_location, threshold=0.6)

        if find(vio.defeat, screenshot):
            # I may have lost though...
            print("I lost! :(")
            self.current_state = FightingStates.DEFEAT

        elif find(vio.db_victory, screenshot, threshold=0.7):
            # Fight is complete
            print("Fighting complete! Is it true? Double check...")
            self.current_state = FightingStates.FIGHTING_COMPLETE

        elif (available_card_slots := self.count_empty_card_slots(screenshot)) > 0:
            # First, identify if we are fully disabled... If so, restart the fight
            if available_card_slots >= 3 and self._check_disabled_hand():
                # We're fully disabled, we need to exit and restart the fight...
                print("Our hand is fully disabled, let's restart the fight!")
                self.current_state = FightingStates.EXIT_FIGHT
                return

            # We see empty card slots, it means its our turn
            self.available_card_slots = available_card_slots
            # Update the current phase, retrying the (flaky) marker read a few times
            self._confirm_phase_with_retries(screenshot)

            # Finally, move to the next state
            print(f"MY TURN, selecting {available_card_slots} cards...")
            self.current_state = FightingStates.MY_TURN

    def _identify_phase(self, screenshot: np.ndarray):
        """Read the screenshot and identify the phase we're currently in"""
        if find(vio.phase_4, screenshot, threshold=0.8):
            # Phase 4 first, because it can be misread as a 1
            return 4
        elif find(vio.phase_2, screenshot, threshold=0.8):
            return 2
        elif find(vio.phase_3, screenshot, threshold=0.8):
            return 3

        return None

    def my_turn_state(self):
        """State in which the 4 cards will be picked and clicked. Overrides the parent method."""
        screenshot, _ = capture_window()

        # First, update the current phase
        self._apply_detected_phase(self._identify_phase(screenshot))

        # Then, play the cards
        self.play_cards()

    def _check_disabled_hand(self):
        """If we have a disabled hand"""
        screenshot, _ = capture_window()
        return find(vio.skill_locked, screenshot, threshold=0.6)

    @staticmethod
    def count_empty_card_slots(screenshot, threshold=0.7):
        """Ideally used within a fight, count how many empty card slots we have available"""
        rectangles, _ = vio.empty_card_slot.find_all_rectangles(screenshot, threshold=threshold)
        # The second one is in case we cannot play ANY card. Then, the empty card slots look different
        rectangles_2, _ = vio.empty_card_slot_2.find_all_rectangles(screenshot, threshold=0.6)

        return 4 if find(vio.skill_locked, screenshot, threshold=0.6) else rectangles.shape[0] + rectangles_2.shape[0]

    def exit_fight_state(self):
        """We have to manually finish the fight because we've been fully disabled."""
        self._run_manual_forfeit_flow()

    def defeat_state(self):  # sourcery skip: class-extract-method
        """We've lost the battle..."""
        screenshot, window_location = capture_window()

        find_and_click(vio.daily_quest_info, screenshot, window_location)

        # Click on the OK button to end the fight
        find_and_click(vio.ok_main_button, screenshot, window_location)

        if find(vio.db_loading_screen, screenshot) or find(vio.tavern_loading_screen, screenshot):
            # We're going back to the main bird menu, let's end this thread
            self.complete_callback(victory=False, phase=IFighter.current_phase)
            with self._lock:
                self.exit_thread = True

    def fight_complete_state(self):
        """We've completed the battle successfully!"""

        screenshot, window_location = capture_window()

        find_and_click(vio.daily_quest_info, screenshot, window_location)

        # Click on the OK button to end the fight
        find_and_click(vio.ok_main_button, screenshot, window_location)
        self.tap_through_rewards(screenshot, window_location)

        # Only consider the fight complete if we see the loading screen, in case we need to click OK multiple times
        if find(vio.db_loading_screen, screenshot):
            self.complete_callback(victory=True)
            with self._lock:
                self.exit_thread = True

    @IFighter.run_wrapper
    def run(self, floor_num=1):

        # First, set the floor number
        IFighter.current_floor = floor_num

        print(f"Fighting very hard on floor {IFighter.current_floor}...")

        while True:

            if self.current_state == FightingStates.FIGHTING:
                self.fighting_state()

            elif self.current_state == FightingStates.MY_TURN:
                self.my_turn_state()

            elif self.current_state == FightingStates.FIGHTING_COMPLETE:
                self.fight_complete_state()

            elif self.current_state == FightingStates.DEFEAT:
                self.defeat_state()

            elif self.current_state == FightingStates.EXIT_FIGHT:
                self.exit_fight_state()

            if self.exit_thread:
                print("Closing Fighter thread!")
                return

            time.sleep(0.5)
