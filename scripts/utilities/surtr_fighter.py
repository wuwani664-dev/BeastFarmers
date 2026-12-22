"""Surtr fighters: the generic Demonic Beast fighter, plus the team's talent (before the cards).

- SurtrFighter (Joker team): Joker's talent whenever it's ready.
- SurtrGoddessFighter (Ellie / Margaret / Violet / Ellatte): Ellie's talent (Blooming Sanctuary) in phase 3 of
  floors 1-2, and whenever it's ready on floor 3. Floor 3 phases 2-3: an orange slot on the far right is never filled.
"""

import time

import utilities.vision_images as vio
from utilities.bird_fighter import BirdFighter
from utilities.general_fighter_interface import IFighter
from utilities.surtr_fighting_strategies import SPECIAL_SLOT_THRESHOLD, special_slots
from utilities.utilities import capture_window, click_im


class SurtrFighter(BirdFighter):

    # The team's talent button (its picture in vision_images.py) and the unit's name for the logs
    TALENT_VISION_NAME = "surtr_joker_talent"
    TALENT_UNIT = "Joker"

    # Only the ready (coloured) talent button should match; on cooldown it looks different
    TALENT_THRESHOLD = 0.8
    TALENT_ANIMATION_SECONDS = 3.0

    # The game misses a very quick tap: hold the press a little, check it took, and press again if not
    TALENT_PRESS_SECONDS = 0.12
    TALENT_CHECK_SECONDS = 0.7
    TALENT_PRESS_TRIES = 3

    def _talent_allowed(self) -> bool:
        """Whether the talent may be used now (Joker: always, whenever it's ready)."""
        return True

    def _on_talent_used(self) -> None:
        """Hook: the talent just went off."""

    def _use_talent(self) -> None:
        if not self._talent_allowed():
            return
        talent = getattr(vio, self.TALENT_VISION_NAME, None)
        if talent is None or talent.needle_img is None:
            return
        screenshot, window_location = capture_window()
        rectangle = talent.find(screenshot, threshold=self.TALENT_THRESHOLD)
        if not rectangle.size:
            return
        name = self.TALENT_UNIT
        print(f"{name}'s talent is ready, using it!")
        for attempt in range(1, self.TALENT_PRESS_TRIES + 1):
            click_im(rectangle, window_location, sleep_after_click=self.TALENT_PRESS_SECONDS)
            time.sleep(self.TALENT_CHECK_SECONDS)
            screenshot, window_location = capture_window()
            again = talent.find(screenshot, threshold=self.TALENT_THRESHOLD)
            if not again.size:
                # The ready button is gone: the talent went off
                time.sleep(max(0.0, self.TALENT_ANIMATION_SECONDS - self.TALENT_CHECK_SECONDS))
                self._on_talent_used()
                return
            rectangle = again
            print(f"{name}'s talent didn't take (try {attempt}), pressing it again.")
        print(f"[WARN] {name}'s talent still shows as ready after {self.TALENT_PRESS_TRIES} presses: going on with the cards.")
        self._on_talent_failed()

    def _on_talent_failed(self) -> None:
        """Hook: the talent button still showed as ready after every press."""

    # Kept for anything that still calls the old name
    def _use_joker_talent(self) -> None:
        self._use_talent()

    # Floor 3 phase 3 shows some action slots as cards: green (a heal), orange (any card), red with a sword (an
    # attack). They're still empty slots: without counting them, the bot thinks the turn is full and stops early
    SPECIAL_SLOT_THRESHOLD = SPECIAL_SLOT_THRESHOLD

    @staticmethod
    def count_empty_card_slots(screenshot, threshold=0.7):
        empty = BirdFighter.count_empty_card_slots(screenshot, threshold=threshold)
        return min(4, empty + len(special_slots(screenshot)))

    def _check_disabled_hand(self):
        """Never restart the fight on Surtr because the whole hand is disabled: just play the turn out."""
        return False

    def my_turn_state(self):
        """Use the talent first whenever it's ready (and allowed), then play the cards as usual.

        `my_turn_state` runs once per card, so the talent is checked before every card of the turn.
        """
        self._use_talent()
        super().my_turn_state()


class SurtrGoddessFighter(SurtrFighter):
    """Ellie / Margaret / Violet / Ellatte: Ellie's talent, and the floor 3 'empty orange slot on the right' rule."""

    TALENT_VISION_NAME = "sd_talent_blooming_sanctuary"  # same button as in Supreme Deity
    TALENT_UNIT = "Ellie"

    TALENT_PHASE = 3  # floors 1-2: the talent goes off in phase 3 (as in the video)
    TALENT_ANY_TIME_FLOOR = 3  # floor 3: whenever it's ready

    # Floor 3 phases 2-3: the far-right slot is an orange slot the video never fills (the turn runs with 3 cards).
    # Slots fill left to right, so an orange slot that is the rightmost open slot is the far-right one.
    UNFILLED_ORANGE_FLOOR = 3
    UNFILLED_ORANGE_PHASES = (2, 3)
    # Safety: if the game still waits on that slot this long (the turn didn't end with 3 cards), fill it after all
    ORANGE_GIVE_UP_SECONDS = 15.0
    _orange_only_since: float | None = None

    # One talent try per turn (if the button looks the same on cooldown, don't keep tapping it)
    _talent_tried_this_turn = False

    def _talent_allowed(self) -> bool:
        if SurtrGoddessFighter._talent_tried_this_turn:
            return False
        if IFighter.current_floor == self.TALENT_ANY_TIME_FLOOR:
            return True
        return IFighter.current_phase == self.TALENT_PHASE

    def _use_talent(self) -> None:
        allowed = self._talent_allowed()
        super()._use_talent()
        if allowed and SurtrGoddessFighter._talent_used_or_failed:
            SurtrGoddessFighter._talent_tried_this_turn = True
            SurtrGoddessFighter._talent_used_or_failed = False

    _talent_used_or_failed = False

    def _on_talent_used(self) -> None:
        SurtrGoddessFighter._talent_used_or_failed = True
        # Tell the strategy: on floors 1-2 this turn goes to Ellie's cards first
        from utilities.surtr_goddess_fighting_strategies import SurtrGoddessBattleStrategy

        SurtrGoddessBattleStrategy.talent_this_turn = True

    def _on_talent_failed(self) -> None:
        SurtrGoddessFighter._talent_used_or_failed = True

    def finish_turn(self):
        SurtrGoddessFighter._talent_tried_this_turn = False
        from utilities.surtr_goddess_fighting_strategies import SurtrGoddessBattleStrategy

        SurtrGoddessBattleStrategy.talent_this_turn = False
        return super().finish_turn()

    @staticmethod
    def _open_slots(screenshot, threshold=0.7) -> list[tuple[float, str | None]]:
        """Every open slot on screen: (x, kind), kind None for a normal empty slot."""
        slots: list[tuple[float, str | None]] = []
        for vision, thr in ((vio.empty_card_slot, threshold), (vio.empty_card_slot_2, 0.6)):
            rectangles, _ = vision.find_all_rectangles(screenshot, threshold=thr)
            slots.extend((float(rect[0]), None) for rect in rectangles)
        slots.extend(special_slots(screenshot))
        return sorted(slots)

    def count_empty_card_slots(self, screenshot, threshold=0.7):
        count = SurtrFighter.count_empty_card_slots(screenshot, threshold=threshold)
        if (
            count < 1
            or IFighter.current_floor != self.UNFILLED_ORANGE_FLOOR
            or IFighter.current_phase not in self.UNFILLED_ORANGE_PHASES
            or find_skill_locked(screenshot)
        ):
            SurtrGoddessFighter._orange_only_since = None
            return count

        slots = self._open_slots(screenshot, threshold)
        if not slots or slots[-1][1] != "any":
            SurtrGoddessFighter._orange_only_since = None
            return count

        if count == 1:
            # Only the far-right orange slot is left: the turn should be over
            now = time.time()
            since = SurtrGoddessFighter._orange_only_since
            if since is None:
                SurtrGoddessFighter._orange_only_since = now
            elif now - since > self.ORANGE_GIVE_UP_SECONDS:
                print("[WARN] The turn didn't end with the far-right orange slot empty: filling it after all.")
                return count
        else:
            SurtrGoddessFighter._orange_only_since = None
        return max(0, count - 1)


def find_skill_locked(screenshot) -> bool:
    """Whole hand skill-locked: BirdFighter counts 4 slots then, so leave that count alone."""
    from utilities.utilities import find

    return bool(find(vio.skill_locked, screenshot, threshold=0.6))
