import abc
import copy
import logging
import threading
import time
from enum import Enum
from numbers import Integral
from typing import Callable

import numpy as np
import utilities.vision_images as vio
from utilities.card_data import Card
from utilities.coordinates import Coordinates
from utilities.fighting_strategies import IBattleStrategy
from utilities.logging_utils import LoggerWrapper
from utilities.utilities import (
    capture_hand_image,
    capture_window,
    click_im,
    display_image,
    drag_im,
    find,
    find_and_click,
    find_reward_screen,
    get_click_point_from_rectangle,
    get_hand_cards,
    is_ground_region,
)

logger = LoggerWrapper("FighterLogger", "fighter.log", level=logging.DEBUG)


class FightingStates(Enum):
    # Ideally they should be the same states for ANY Fighter subclass
    FIGHTING = 0
    FIGHTING_COMPLETE = 1
    MY_TURN = 2
    DEFEAT = 3
    EXIT_FIGHT = 4


class IFighter(abc.ABC):
    """Interface that will encompass all different types of fights (Demonic beasts, KH boss, FB boss...)"""

    # Every battle has a floor and a phase, so this should be generalized here
    initial_phase = 1
    current_phase = 1
    current_floor = 1
    _phase_turn_started_for_current_turn = False
    # Closing the reward screens after a fight
    _reward_wait_since: float | None = None
    _last_reward_tap = 0.0
    _reward_taps = 0

    def __init__(self, battle_strategy: IBattleStrategy, callback: Callable | None = None):
        """Initialize the fighter instance with a (optional) callback to call when the fight has finished,
        and a battle strategy.
        The 'battle strategy' corresponds to the logic that picks the cards to use based on
        the current state of the fight, and should be independent of the type of fight.
        """

        self._lock = threading.Lock()
        with self._lock:
            self.exit_thread = False

        self.battle_strategy: IBattleStrategy = battle_strategy()
        self.complete_callback = callback or (lambda: None)

        self._reset_instance_variables()

    def _reset_instance_variables(self):
        with self._lock:
            self.exit_thread = False
            self.current_state = FightingStates.FIGHTING
            self._reward_wait_since = None
            self.available_card_slots = 0
            # The hand will be a tuple of: the list of original cards in hand, and the list of indices to play
            self.current_hand: tuple[list[Card], list[int]] = None
            # Reset the list of picked cards
            self.picked_cards: list[Card] = [Card() for _ in range(6)]  # 6 as a buffer, should be at most 4

    def stop_fighter(self):
        with self._lock:
            print("Manually stopping the fighter thread.")
            self.exit_thread = True

    def prepare_for_new_fight(self):
        """Reset per-fight phase tracking right before a brand-new fight starts."""
        self._reset_phase_tracking()

    def _reset_phase_tracking(self):
        """Reset shared phase-tracking state for this fighter instance."""
        IFighter.current_phase = self.initial_phase
        IFighter._phase_turn_started_for_current_turn = False
        self.battle_strategy.reset_phase_turn()

    def _identify_phase(self, screenshot: np.ndarray) -> int | None:
        """Return a positively identified phase, or ``None`` if the frame is unreadable."""
        return None

    def _apply_detected_phase(self, detected_phase: int | None) -> bool:
        """Apply only confirmed, monotonic phase transitions."""
        if detected_phase is None:
            print(f"Phase unreadable; keeping confirmed phase {IFighter.current_phase}.")
            return False

        current_phase = IFighter.current_phase
        if current_phase is None or current_phase < 0:
            return self._set_phase(detected_phase)

        if detected_phase == current_phase:
            return False

        if detected_phase < current_phase:
            print(
                "Ignoring backward phase detection:",
                f"detected={detected_phase}",
                f"current={current_phase}",
            )
            return False

        return self._set_phase(detected_phase)

    def _set_phase(self, new_phase: int) -> bool:
        """Apply an active-fight phase transition and reset shared per-phase turn state."""
        if new_phase == IFighter.current_phase:
            return False

        print(f"MOVING TO PHASE {new_phase}!")
        IFighter.current_phase = new_phase
        self.battle_strategy.reset_phase_turn()
        IFighter._phase_turn_started_for_current_turn = False
        return True

    def _start_phase_turn_if_needed(self, *, reason: str | None = None) -> bool:
        """Start the current phase turn once, using a shared 1-based started-turn contract."""
        if IFighter._phase_turn_started_for_current_turn:
            return False

        if reason:
            print(reason)

        self.battle_strategy.increment_phase_turn()
        IFighter._phase_turn_started_for_current_turn = True
        return True

    def tap_through_rewards(self, screenshot, window_location) -> None:
        """After a fight: close reward screens, which have no OK button ("tap to continue").
        A screen the bot doesn't know, with nothing else to press, gets a tap too, or it would wait there forever."""
        if screenshot is None:
            return
        now = time.time()
        if any(
            find(image, screenshot)
            for image in (
                vio.ok_main_button,
                vio.daily_quest_info,
                vio.db_loading_screen,
                vio.tavern_loading_screen,
                vio.back,
                vio.reconnect,
            )
        ):
            self._reward_wait_since = None
            return  # something else takes care of this screen
        if self._reward_wait_since is None:
            self._reward_wait_since = now
            self._reward_taps = 0
        title = find_reward_screen(screenshot)
        if now - self._last_reward_tap < 2 or (title is None and now - self._reward_wait_since < 6):
            return
        self._last_reward_tap = now
        self._reward_taps += 1
        # The title first; if that doesn't close it, the empty space below
        point = title if title and self._reward_taps % 2 else (270, 640)
        print("[REWARD] Reward screen, tapping it away..." if title else "[REWARD] Unknown screen after the fight, tapping to continue...")
        click_im(point, window_location)

    def _run_manual_forfeit_flow(self) -> None:
        """Standard pause/forfeit flow shared by beast fighters."""
        screenshot, window_location = capture_window()

        if find(vio.ok_main_button, screenshot):
            self.current_state = FightingStates.DEFEAT
            return

        if find_and_click(vio.forfeit, screenshot, window_location):
            return

        find_and_click(vio.pause, screenshot, window_location)

    def _before_pick_cards(self, *, screenshot, window_location, empty_card_slots: int) -> None:
        """Hook for subclasses to react to the slot-count observation before card selection.

        ``play_cards`` owns the shared flow and reads the screenshot / empty-slot count once. Subclasses
        may use this hook to update internal state from that exact observation before slot-index
        calculation and ``battle_strategy.pick_cards()`` run. The hook must not play cards or change
        the control flow of ``play_cards`` directly.
        """

    # Beast fighters switch this on: after every card click, wait until the card shows up in its battle slot
    # before reading the hand again. Reading mid-animation made the bot pick the same slot twice (the 2nd
    # click was often lost while the log still counted it) and mistake a flying card for an empty slot.
    WAIT_FOR_CARD_TO_LAND = False
    # Every card sealed ("Move a skill or lock the slot."): lock the slots. The other beasts restart the fight instead.
    LOCK_SLOTS_WHEN_SEALED = False
    _sealed_tries = 0
    CARD_LAND_TIMEOUT = 2.0  # seconds to wait for the empty slot count to drop after a click
    CARD_SETTLE_DELAY = 0.3  # minimum wait after a card lands, then we wait for the hand to stop moving

    def play_cards(self, **kwargs):
        """Play one card; for beast fighters, then wait for it to actually land before the next read."""
        if not self.WAIT_FOR_CARD_TO_LAND:
            return self._play_one_card(**kwargs)

        screenshot, _ = capture_window()
        empty_before = self.count_empty_card_slots(screenshot)
        slot_index = max(0, max(self.available_card_slots, empty_before) - empty_before)

        self._last_play_was_click = None
        result = self._play_one_card(**kwargs)

        if empty_before == 0 or self._last_play_was_click is None:
            return result  # Turn finished, or nothing was clicked/moved (unreadable hand, held pick)

        if self._last_play_was_click:
            deadline = time.time() + self.CARD_LAND_TIMEOUT
            landed = False
            while time.time() < deadline:
                time.sleep(0.2)
                screenshot, _ = capture_window()
                if self.count_empty_card_slots(screenshot) < empty_before:
                    landed = True
                    break
            if not landed:
                # The click didn't go through (or the slot counter missed it). Next loop reads the same slot
                # again, and whatever is played there replaces this pick in `picked_cards`.
                print(f"Card for slot {slot_index} didn't land yet, reading that slot again.")
                return result

        self._wait_for_hand_to_settle()
        return result

    # Hand strip (fractions of the window height) watched while merges finish after a card play
    SETTLE_STRIP_ROWS = (0.83, 0.99)
    SETTLE_MAX_DIFF = 2.0  # mean grey-level change between frames that still counts as "not moving"
    SETTLE_CALM_READS = 2  # calm comparisons in a row before we read the hand again
    SETTLE_TIMEOUT = 1.8  # chain merges can take a while, but never wait longer than this

    def _settle_strip(self, screenshot):
        import cv2

        height = screenshot.shape[0]
        top, bottom = self.SETTLE_STRIP_ROWS
        strip = screenshot[int(height * top) : int(height * bottom)]
        if strip.ndim == 3:
            strip = cv2.cvtColor(strip, cv2.COLOR_BGRA2GRAY if strip.shape[2] == 4 else cv2.COLOR_BGR2GRAY)
        small = cv2.resize(strip, (max(1, strip.shape[1] // 4), max(1, strip.shape[0] // 4)), interpolation=cv2.INTER_AREA)
        return small.astype(np.float32)

    def _wait_for_hand_to_settle(self):
        """After a card play, wait until merges (incl. chain merges) are done and the hand stops moving."""
        time.sleep(self.CARD_SETTLE_DELAY)
        try:
            screenshot, _ = capture_window()
            if screenshot is None:
                return
            previous = self._settle_strip(screenshot)
            calm = 0
            deadline = time.time() + self.SETTLE_TIMEOUT
            while time.time() < deadline:
                time.sleep(0.1)
                screenshot, _ = capture_window()
                if screenshot is None:
                    continue
                current = self._settle_strip(screenshot)
                change = float(np.abs(current - previous).mean())
                previous = current
                if change <= self.SETTLE_MAX_DIFF:
                    calm += 1
                    if calm >= self.SETTLE_CALM_READS:
                        return
                else:
                    calm = 0
        except Exception as e:  # never let the settle check break a fight
            print(f"Hand settle check failed ({e}), carrying on.")

    def _lock_sealed_slots(self, window_location) -> None:
        """Tap the four slots once each: the game locks them and the turn goes on without cards."""
        print("Every card is sealed, locking the card slots...")
        self._start_phase_turn_if_needed()  # still counts as a turn for the strategy
        x0, y0, x1, y1 = Coordinates.get_coordinates("card_slots_region")
        width = (x1 - x0) / 4
        for slot in range(4):
            click_im((int(x0 + width * (slot + 0.5)), int((y0 + y1) / 2)), window_location)
            time.sleep(0.6)
        time.sleep(1)

    def _play_one_card(self, **kwargs):
        """Read the current hand of cards, and play them based on the available card slots."""

        screenshot, window_location = capture_window()
        if self.LOCK_SLOTS_WHEN_SEALED:
            if not find(vio.skill_locked, screenshot, threshold=0.6):
                self._sealed_tries = 0
            else:
                self._sealed_tries += 1
                if self._sealed_tries % 2:  # still sealed after locking: try a card in between
                    return self._lock_sealed_slots(window_location)
        empty_card_slots = self.count_empty_card_slots(screenshot)

        self._before_pick_cards(
            screenshot=screenshot, window_location=window_location, empty_card_slots=empty_card_slots
        )

        # if empty_card_slots == 1:
        #     index_to_play = selected_cards[1][self.available_card_slots - 1]
        #     raise RuntimeError(f"Debugging. Now we should be playing slot index {index_to_play}")

        if empty_card_slots > self.available_card_slots:
            # A patch in case we read the available card slots wrongly earlier
            self.available_card_slots = empty_card_slots

        slot_index = max(0, self.available_card_slots - empty_card_slots)

        if empty_card_slots > 0:
            self._start_phase_turn_if_needed()

            # KEY: Read the hand of cards here
            current_hand = self.battle_strategy.pick_cards(
                picked_cards=self.picked_cards,
                card_turn=slot_index,
                phase=IFighter.current_phase,
                floor=IFighter.current_floor,
                **kwargs,
            )

            # Read the card index based on how many empty slots we had at the beginning, and how many we have now
            # TODO: In DOGS, "count_empty_card_slots" doesn't work as well as we want, fixed this somehow.
            print(
                f"Selecting card for slot index {slot_index}, with {empty_card_slots} empty slots.",
            )
            if not current_hand[1] or current_hand[1][0] is None:
                # The strategy couldn't pick a card (hand hidden by an animation or a Stigmata):
                # skip this read, the fight loop will come back with a fresh screenshot
                print("Unreadable hand, reading it again on the next loop...")
                return

            # What is the index in the hand we have to play? It can be an `int` or a `tuple[int, int]`
            try:
                # Always play the first card, since we update the hand after each card play!
                index_to_play = current_hand[1][0]
            except IndexError as e:
                print("slot index:", slot_index, "len indices:", len(current_hand[1]))
                raise e

            # Return the card played to use this in the corresponding fighting strategy
            card_played = self._play_card(
                current_hand[0], index=index_to_play, window_location=window_location, screenshot=screenshot
            )

            # Only card clicks fill a battle slot. A hand drag (card move) returns an empty Card and must not
            # overwrite a card already queued in this slot (e.g. when the slot count hasn't updated yet).
            if isinstance(index_to_play, Integral):
                self.picked_cards[slot_index] = card_played

        elif empty_card_slots == 0:
            return self.finish_turn()

    def finish_turn(self):
        """May need to re-implement (like on Rat Fighter)"""
        print("Finished my turn!")
        IFighter._phase_turn_started_for_current_turn = False
        # Reset variables
        self._reset_instance_variables()
        return 1

    def _play_card(
        self,
        list_of_cards: list[Card],
        index: int | tuple[int, int],
        window_location: np.ndarray,
        screenshot: np.ndarray = None,
    ):
        """Decide whether we're clicking or moving a card"""
        self._last_play_was_click = isinstance(index, Integral)
        if isinstance(index, Integral):
            # print(f"Trying to click on the card with index: {index}...")

            card_to_play = list_of_cards[index]
            if screenshot is not None:
                # If we're provided a screenshot, try to determine if we're clicking on a ground slot
                prev_card: Card = list_of_cards[index - 1]
                while (
                    index != -1
                    and is_ground_region(screenshot, card_to_play.rectangle)
                    and is_ground_region(  # Double check that we have 2 grounds before assuming it's a ground
                        screenshot, prev_card.rectangle
                    )
                ) or (index == 0 and is_ground_region(screenshot, card_to_play.rectangle)):
                    # print("We're clicking on a ground region! We should click on the next card.")
                    index += 1
                    if index >= len(list_of_cards) - 1:
                        # print("Gotta play the rightmost card")
                        card_to_play = list_of_cards[-1]
                        break
                    card_to_play = list_of_cards[index]
                    prev_card: Card = list_of_cards[index - 1]
                    # And retake the screenshot, just in case
                    screenshot, _ = capture_window()

            # Just click on the card
            print("Playing card:", card_to_play.card_type.name, card_to_play.card_rank.name)
            self._click_card(card_to_play, window_location)
            return copy.deepcopy(card_to_play)  # Return the played card, to keep track of it

        else:
            # We have to MOVE the card!
            self._move_card(list_of_cards[index[0]], list_of_cards[index[1]], window_location)
            # Return empty Card
            return Card()

    def _click_card(self, card_to_play: Card, window_location: np.ndarray):
        """Picks the corresponding card from the list, and EATS IT!"""
        rectangle = card_to_play.rectangle
        click_im(rectangle, window_location, sleep_after_click=0.1)

    def _move_card(self, origin_card: Card, target_card: Card, window_location: np.ndarray):
        """Move one card to the other"""
        origin_point = get_click_point_from_rectangle(origin_card.rectangle)
        target_point = get_click_point_from_rectangle(target_card.rectangle)
        drag_im(origin_point, target_point, window_location=window_location, sleep_after_click=0.1, drag_duration=0.2)
        time.sleep(0.2)

    @staticmethod
    def run_wrapper(func: Callable):
        """Wrapper to the `run` function to ensure proper clean-up of attributes,
        no matter the subclass implementation of `run`.
        NOTE: This decorator should be used on the `run()` method of all subclasses.
        """

        def wrapper_func(self: IFighter, *args, **kwargs):
            try:
                func(self, *args, **kwargs)
            finally:
                print("Resetting fighter...")
                self._reset_instance_variables()

        return wrapper_func

    @abc.abstractmethod
    def my_turn_state(self):
        """State in which the 4 cards will be picked and clicked.
        Needs to be implemented by subclasses.
        """

    @staticmethod
    @abc.abstractmethod
    def count_empty_card_slots(screenshot, threshold=0.7):
        """Count how many card slots are there. Needs to be overriden, because it's very fight-specific!"""

    @abc.abstractmethod
    def run(self, **kwargs):
        """Main fighter state machine.
        Needs to be implemented by subclasses.
        """
