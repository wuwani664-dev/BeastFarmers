"""Dogs Floor 4 fighter: first MY_TURN waits for talent_escalin (no empty-slot shortcut until then)."""

import time
from collections.abc import Callable

import cv2
import numpy as np

import utilities.vision_images as vio
from utilities.card_data import Card
from utilities.dogs_fighter import DogsFighter
from utilities.dogs_floor4_fighting_strategies import DogsFloor4BattleStrategy
from utilities.general_fighter_interface import FightingStates, IFighter
from utilities.utilities import capture_window, find


class DogsFloor4Fighter(DogsFighter):
    battle_strategy: DogsFloor4BattleStrategy

    activate_phase3_escalin_talent = False
    _f4_first_my_turn_pending = True

    # Before EVERY pick the hand must have stopped moving. The hand re-flows after the deal at the start of a turn
    # and after every card played or moved (about 0.5 s each time), and a click during that slide lands on the
    # wrong card. We compare the strip of the window where the hand sits between two frames, 0.1 s apart.
    HAND_STRIP_ROWS = (0.83, 0.99)  # top and bottom of the hand, as fractions of the window height
    HAND_STILL_MAX_DIFF = 2.0  # mean grey-level change between frames that still counts as "not moving"
    HAND_STILL_READS = 3  # this many calm comparisons in a row (0.3 s) before we pick
    HAND_STILL_POLL_SECONDS = 0.1
    HAND_STILL_TIMEOUT_SECONDS = 1.5  # never wait longer than this, in case something in the strip keeps moving

    def __init(self, battle_strategy: type[DogsFloor4BattleStrategy], callback: Callable | None = None):
        super().__init__(battle_strategy=battle_strategy, callback=callback)

    def _try_enter_my_turn(self, screenshot) -> bool:
        # Teams without Escalin (e.g. Tyr / Freyja / Freyr / Gawain) never show the Escalin talent button,
        # so they must not wait for it: they go straight to the normal empty-slot detection below.
        waits_for_talent = getattr(self.battle_strategy, "waits_for_escalin_talent", True)
        if DogsFloor4Fighter._f4_first_my_turn_pending and waits_for_talent:
            if not find(vio.talent_escalin, screenshot, threshold=0.7):
                # Do not use empty-slot detection yet; wait until the talent button is visible.
                return False
            available = DogsFighter.count_empty_card_slots(screenshot, threshold=0.8)
            if available <= 0:
                available = 4
            if available >= 3 and self._check_disabled_hand():
                print("Our hand is fully disabled, let's restart the fight!")
                self.current_state = FightingStates.EXIT_FIGHT
                return True
            self.available_card_slots = available
            print(f"MY TURN (Floor 4 first turn: talent_escalin), selecting {available} cards...")
            self.current_state = FightingStates.MY_TURN
            DogsFloor4Fighter._f4_first_my_turn_pending = False
            return True

        entered = super()._try_enter_my_turn(screenshot)
        if entered:
            DogsFloor4Fighter._f4_first_my_turn_pending = False
        return entered

    def _maybe_increment_phase_turn_at_turn_start(self):
        """Floor 4: count turns at turn start using talent visibility first, slots second.

        Runs every MY_TURN loop tick before ``play_cards``; mid-turn ticks are skipped via ``picked_cards[0]``.
        The shared fighter helper keeps ``phase_turn`` 1-based and started-turn scoped, while Floor 4
        decides which signal is strong enough to start the turn. If Escalin talent is visible, that is
        treated as a definitive turn-start signal. Otherwise we fall back to the normal 3+/4-slot
        opening rule. If units die and neither signal is observed cleanly, the counter remains
        best-effort and cleanup turns may not be counted.

        Opening slot count may be nudged up from vision when it exceeds ``available_card_slots``
        (same idea as ``play_cards``).
        """
        if self.picked_cards[0].card_image is not None:
            return

        screenshot, _ = capture_window()
        empty = DogsFighter.count_empty_card_slots(screenshot, threshold=0.8)
        self._try_increment_phase_turn_from_start_signals(
            screenshot,
            empty_card_slots=empty,
            talent_log="Turn start detected from talent_escalin visibility.",
            slots_log_prefix="Turn start detected from empty card slots",
        )

    def my_turn_state(self):
        self._identify_current_phase()
        self._maybe_increment_phase_turn_at_turn_start()
        if self._should_exit_before_play_cards():
            return
        self.play_cards()

    def play_cards(self, **kwargs):
        """Re-check the turn-limit cutoff after the late slot-detection fallback.

        Floor 4 can discover a normal 3+/4-slot opening only inside ``play_cards``.
        When that path bumps ``phase_turn`` to 10, we must still forfeit before the
        first card pick rather than letting one card slip through.
        """
        screenshot, window_location = capture_window()
        empty_card_slots = self.count_empty_card_slots(screenshot)

        self._before_pick_cards(
            screenshot=screenshot, window_location=window_location, empty_card_slots=empty_card_slots
        )

        if empty_card_slots > self.available_card_slots:
            self.available_card_slots = empty_card_slots

        if empty_card_slots > 0:
            # Only pick from a hand that has stopped moving (deal at turn start, or the last card played/moved)
            screenshot, window_location, empty_card_slots = self._wait_for_hand_to_stop_moving(empty_card_slots)
            if empty_card_slots > self.available_card_slots:
                self.available_card_slots = empty_card_slots

        if self._should_exit_before_play_cards():
            return

        result = super().play_cards(**kwargs)
        if getattr(self.battle_strategy, "restart_fight_requested", False):
            self.battle_strategy.restart_fight_requested = False
            print("No stance cancel and Gawain is locked, let's restart the fight!")
            self.current_state = FightingStates.EXIT_FIGHT
        return result

    def _hand_strip(self, screenshot: np.ndarray) -> np.ndarray:
        """Small grey copy of the strip of the window where the hand of cards sits."""
        height = screenshot.shape[0]
        top, bottom = self.HAND_STRIP_ROWS
        strip = screenshot[int(height * top) : int(height * bottom)]
        if strip.ndim == 3:
            strip = cv2.cvtColor(strip, cv2.COLOR_BGRA2GRAY if strip.shape[2] == 4 else cv2.COLOR_BGR2GRAY)
        small = cv2.resize(strip, (max(1, strip.shape[1] // 4), max(1, strip.shape[0] // 4)), interpolation=cv2.INTER_AREA)
        return small.astype(np.float32)

    def _wait_for_hand_to_stop_moving(self, empty_card_slots: int):
        """Hold the pick until the hand of cards has stopped moving.

        Compares the hand strip between consecutive frames and goes on after ``HAND_STILL_READS`` calm
        comparisons in a row, or after ``HAND_STILL_TIMEOUT_SECONDS``. The empty slots don't move while the hand
        slides, so counting them can't tell when it's safe to click.

        Returns the fresh ``(screenshot, window_location, empty_card_slots)``.
        """
        started = time.monotonic()
        deadline = started + self.HAND_STILL_TIMEOUT_SECONDS
        screenshot, window_location = capture_window()
        if screenshot is None:
            return screenshot, window_location, empty_card_slots

        previous = self._hand_strip(screenshot)
        calm_reads = 0
        moved = False
        while time.monotonic() < deadline:
            time.sleep(self.HAND_STILL_POLL_SECONDS)
            frame, location = capture_window()
            if frame is None:
                continue
            screenshot, window_location = frame, location
            current = self._hand_strip(screenshot)
            change = float(np.abs(current - previous).mean())
            previous = current
            if change <= self.HAND_STILL_MAX_DIFF:
                calm_reads += 1
                if calm_reads >= self.HAND_STILL_READS:
                    break
            else:
                calm_reads = 0
                moved = True
        else:
            print(f"[Hand] Still moving after {self.HAND_STILL_TIMEOUT_SECONDS} s, picking anyway.")

        if moved:
            print(f"[Hand] Waited {time.monotonic() - started:.1f} s for the hand to stop moving.")
        return screenshot, window_location, self.count_empty_card_slots(screenshot)

    def _set_phase(self, new_phase: int) -> bool:
        """Keep the turn count when phase 1 is only detected late.

        DogsFighter starts every fight at phase -1 until the phase is read, which can take a turn or two. Every
        fight starts in phase 1, so the turns already counted belong to phase 1: resetting the count now would
        make a later turn replay the turn 1 script.
        """
        if new_phase == 1 and IFighter.current_phase in (None, -1) and self.battle_strategy.phase_turn >= 1:
            print("MOVING TO PHASE 1! (detected late, keeping the turn count)")
            IFighter.current_phase = 1
            return True
        return super()._set_phase(new_phase)

    def _press_reset(self, window_location, screenshot=None) -> bool:
        """Find the in-game Reset button and click it. Returns False if it can't be found/clicked.

        TODO: ``vio.reset_button`` must exist in vision_images.py (crop of the Reset button), and the click
        below must use the same click helper as the other fighters.
        """
        template = getattr(vio, "reset_button", None)
        if template is None or getattr(template, "needle_img", None) is None:
            print("[Reset] vio.reset_button is not set up, can't press Reset.")
            return False
        if screenshot is None:
            screenshot, window_location = capture_window()
        position = find(template, screenshot, threshold=0.7)
        if not position:
            print("[Reset] Reset button not found.")
            return False
        try:
            from utilities.utilities import click_im  # TODO: replace with your project's click helper

            click_im(position, window_location)
        except Exception as e:  # noqa: BLE001
            print(f"[Reset] Couldn't click the Reset button: {e}")
            return False
        print("[Reset] Pressed Reset, waiting for the hand to redeal.")
        time.sleep(0.8)
        return True

    def _play_card(self, list_of_cards, index, window_location, screenshot=None):
        """Skip the click when the strategy says its planned card isn't visible yet.

        The strategy sets ``hold_pick_requested`` when the first planned card of turn 1 (e.g. the Freyr stance
        cancel) can't be found in the hand. Returning a blank card leaves the pick unused, so the next loop
        reads the hand again instead of burning a filler card and breaking the rotation.
        """
        if getattr(self.battle_strategy, "reset_hand_requested", False):
            self.battle_strategy.reset_hand_requested = False
            self.battle_strategy.hold_pick_requested = False
            if not self._press_reset(window_location, screenshot):
                # No button to press, fall back to restarting the fight
                self.battle_strategy.restart_fight_requested = True
            return Card()
        if getattr(self.battle_strategy, "hold_pick_requested", False):
            self.battle_strategy.hold_pick_requested = False
            print("Planned first card isn't visible yet; not clicking anything, reading the hand again.")
            time.sleep(0.4)
            return Card()
        return super()._play_card(list_of_cards, index, window_location, screenshot=screenshot)

    def _should_exit_before_play_cards(self) -> bool:
        is_turn_start = self.picked_cards[0].card_image is None
        phase_turn = self.battle_strategy.phase_turn
        if IFighter.current_phase == 3:
            print(f"Phase 3 turn {phase_turn}")
        if IFighter.current_phase != 3 or not is_turn_start or phase_turn < 10:
            return False

        print(
            "Phase 3 reached the turn limit; manually forfeiting before playing cards.",
            f"phase_turn={phase_turn}",
        )
        self.current_state = FightingStates.EXIT_FIGHT
        return True

    def _before_pick_cards(self, *, screenshot, window_location, empty_card_slots: int) -> None:
        """Floor 4 fallback: count a turn late if talent or slot detection stabilizes inside ``play_cards``.

        Race we are handling:
        - ``_try_enter_my_turn`` and the early turn-start check may still see only 1 empty slot
        - the shared ``play_cards`` flow may then see 3+ empty slots moments later on the first pick
          of the same turn

        In that case, count this as a normal Floor 4 turn here using the same slot-count observation
        that will drive slot-index calculation and card selection.
        """
        if self.picked_cards[0].card_image is not None:
            return
        self._try_increment_phase_turn_from_start_signals(
            screenshot,
            empty_card_slots=empty_card_slots,
            talent_log="Late turn-start detection from talent_escalin visibility.",
            slots_log_prefix="Late turn-start detection from empty card slots",
        )

    def _try_increment_phase_turn_from_start_signals(
        self,
        screenshot,
        *,
        empty_card_slots: int,
        talent_log: str,
        slots_log_prefix: str,
    ) -> bool:
        """Increment once from Floor 4 turn-start signals.

        Talent visibility is treated as definitive. When talent is absent, we
        fall back to the normal 3+/4-slot opening rule.
        """
        if find(vio.talent_escalin, screenshot, threshold=0.7):
            return self._start_phase_turn_if_needed(reason=talent_log)

        if empty_card_slots > self.available_card_slots:
            self.available_card_slots = empty_card_slots

        if self.available_card_slots < 3:
            return False

        return self._start_phase_turn_if_needed(
            reason=f"{slots_log_prefix}: available_card_slots={self.available_card_slots}"
        )

    def _check_disabled_hand(self) -> bool:
        """If we have a disabled hand (same criteria as BirdFighter)."""
        screenshot, _ = capture_window()
        return find(vio.skill_locked, screenshot, threshold=0.6)

    def run(self, floor=4, lillia_in_team=False, roxy_in_team=False, b_thonar_in_team=False):
        self.battle_strategy.reset_run_state(
            lillia_in_team=lillia_in_team,
            roxy_in_team=roxy_in_team,
            b_thonar_in_team=b_thonar_in_team,
        )
        DogsFloor4Fighter._f4_first_my_turn_pending = True

        super().run(floor=floor)
