"""Demonic Beast rotation (floors 1-3): farms Bird, Deer and Dogs floors 1-3 in turn, inside one running farmer.

Each beast uses the same fighter and battle strategy as its own farmer (BirdFarmer.py, DeerFarmer.py,
DogsFarmer.py). When a beast reaches its number of floor 3 clears, the farmer goes back to the beast selection
screen, swipes to the next beast and carries on.

One full rotation = every selected beast, once.
"""

from dataclasses import dataclass
from enum import Enum

import utilities.vision_images as vio
from utilities.bird_fighter import BirdFighter
from utilities.deer_fighter import DeerFighter
from utilities.deer_fighting_strategies import DeerBattleStrategy
from utilities.demonic_beast_farming_logic import DemonicBeastFarmer, States
from utilities.dogs_fighter import DogsFighter
from utilities.dogs_fighting_strategies import DogsBattleStrategy
from utilities.fighting_strategies import SmarterBattleStrategy
from utilities.general_farmer_interface import IFarmer
from utilities.logging_utils import LoggerWrapper
from utilities.surtr_fighter import SurtrFighter
from utilities.surtr_fighting_strategies import SurtrBattleStrategy
from utilities.utilities import capture_window, find, find_and_click

logger = LoggerWrapper("DBRotationLogger", log_file="demonic_beast_rotation_logger.log")


class RotationStates(Enum):
    SWITCHING_BEAST = 100
    RETURNING_TO_TAVERN = 101


@dataclass(frozen=True)
class BeastConfig:
    key: str
    display_name: str
    db_image: vio.Vision
    fighter_cls: type
    battle_strategy: type
    reset_after_defeat: bool  # Same as each beast's own farmer script


class DemonicBeastRotationFarmer(DemonicBeastFarmer):
    BEAST_ORDER = ("bird", "deer", "dogs", "surtr")
    BEASTS = {
        "bird": BeastConfig("bird", "Bird", vio.hraesvelgr, BirdFighter, SmarterBattleStrategy, False),
        "deer": BeastConfig("deer", "Deer", vio.eikthyrnir, DeerFighter, DeerBattleStrategy, True),
        "dogs": BeastConfig("dogs", "Dogs", vio.skollandhati, DogsFighter, DogsBattleStrategy, True),
        "surtr": BeastConfig("surtr", "Surtr", vio.surtr, SurtrFighter, SurtrBattleStrategy, False),
    }

    # Rotation progress. Class-level, so it survives the farmer being re-created after a crash.
    _selected_beast_keys: tuple[str, ...] = BEAST_ORDER
    _active_beast_index = 0
    _rotations_completed = 0
    _beast_clear_goal: float | None = None  # Total floor 3 clears at which the active beast is done

    def __init__(
        self,
        battle_strategy=None,
        starting_state=States.GOING_TO_DB,
        beasts_to_farm: list[str] | tuple[str, ...] | None = None,
        clears: float = 1,
        rotations: float | str = float("inf"),
        password: str | None = None,
        do_dailies=False,
        do_daily_pvp=True,
    ):
        """
        clears: floor 3 clears per beast, per rotation (a number, or float('inf') to never leave that beast).
        rotations: how many full rotations to do ('inf' = forever). One rotation = every selected beast, once.
        """
        del battle_strategy  # Every beast brings its own strategy

        type(self)._set_selected_beasts(self.normalize_beast_keys(beasts_to_farm))
        self.clears = float(clears)
        self.rotations = float(rotations)
        if self.rotations < 1:
            raise ValueError("Rotations must be at least 1 (or 'inf').")

        super().__init__(
            starting_state=starting_state,
            max_stamina_pots="inf",
            max_floor_3_clears="inf",  # Replaced per beast in `_apply_current_beast`
            demonic_beast_image=self.current_beast_config.db_image,
            reset_after_defeat=self.current_beast_config.reset_after_defeat,
            password=password,
            do_dailies=do_dailies,
            do_daily_pvp=do_daily_pvp,
            logger=logger,
        )

        # Resume the current beast's progress if we're being re-created after a crash, otherwise start it fresh
        self._apply_current_beast(new_goal=type(self)._beast_clear_goal is None)

        total = "forever" if self.rotations == float("inf") else f"{int(self.rotations)} time(s)"
        print(f"We'll rotate Demonic Beast floors 1-3 through {self.selected_beast_names}, {total}.")

    # ------------------------------------------------------------------ rotation bookkeeping

    @classmethod
    def normalize_beast_keys(cls, beast_keys) -> tuple[str, ...]:
        if not beast_keys:
            return cls.BEAST_ORDER
        selected = set(beast_keys)
        if unknown := selected - set(cls.BEAST_ORDER):
            raise ValueError(f"Unknown demonic beast(s): {', '.join(sorted(unknown))}")
        return tuple(key for key in cls.BEAST_ORDER if key in selected)

    @classmethod
    def _set_selected_beasts(cls, beast_keys: tuple[str, ...]) -> None:
        if cls._selected_beast_keys != beast_keys or cls._active_beast_index >= len(beast_keys):
            cls._selected_beast_keys = beast_keys
            cls._active_beast_index = 0
            cls._beast_clear_goal = None
            cls._rotations_completed = 0

    @property
    def active_beast_key(self) -> str:
        return type(self)._selected_beast_keys[type(self)._active_beast_index]

    @property
    def current_beast_config(self) -> BeastConfig:
        return self.BEASTS[self.active_beast_key]

    @property
    def selected_beast_names(self) -> list[str]:
        return [self.BEASTS[key].display_name for key in type(self)._selected_beast_keys]

    def _apply_current_beast(self, new_goal: bool) -> None:
        """Point the farmer at the active beast: its image, its fighter, and how many clears it needs."""
        config = self.current_beast_config

        self.db_image = config.db_image
        self.reset_after_defeat = config.reset_after_defeat
        # Surtr's start screen says "Hall of Genesis Floor N": fall back to the floor we counted
        self.floor_from_counter = config.key == "surtr"
        self.fighter = config.fighter_cls(battle_strategy=config.battle_strategy, callback=self.fight_complete_callback)
        self.fight_thread = None

        if new_goal:
            # The floor 3 counter is shared by all beasts, so the goal is "clears so far + this beast's clears"
            type(self)._beast_clear_goal = DemonicBeastFarmer.num_floor_3_victories + self.clears
        # The base class exits (EXIT_FARMER) when this is reached
        self.max_floor_3_clears = type(self)._beast_clear_goal

        clears_text = "unlimited" if self.clears == float("inf") else int(self.clears)
        print(f"Now farming {config.display_name} floors 1-3 ({clears_text} floor 3 clear(s)).")

    def _advance_to_next_beast(self) -> bool:
        """Move on to the next beast. Returns False when every rotation is done."""
        cls = type(self)
        next_index = cls._active_beast_index + 1
        if next_index >= len(cls._selected_beast_keys):
            cls._rotations_completed += 1
            print(f"=== Rotation {cls._rotations_completed} complete ===")
            print("[ROTATION]")
            if cls._rotations_completed >= self.rotations:
                return False
            next_index = 0

        cls._active_beast_index = next_index
        self._apply_current_beast(new_goal=True)
        return True

    # ------------------------------------------------------------------ fight results

    def fight_complete_callback(self, victory=True, phase="unknown"):
        """Tally the fight like a normal Demonic Beast farmer. When the active beast has its clears, switch."""
        super().fight_complete_callback(victory=victory, phase=phase)

        if self.current_state != States.EXIT_FARMER:
            return  # This beast still has clears left

        # The base class says "exit" once the active beast reached its clears: that's our cue to switch.
        # The beast we leave has floor 3 cleared; `going_to_db_state` resets it when we come back to it.
        with IFarmer._lock:
            if self._advance_to_next_beast():
                self.current_state = RotationStates.SWITCHING_BEAST
            else:
                print("Finished all rotations, returning to the tavern.")
                self.current_state = RotationStates.RETURNING_TO_TAVERN

    def exit_message(self):
        super().exit_message()
        print(f"Full rotations completed: {type(self)._rotations_completed}.")

    # ------------------------------------------------------------------ extra states

    def switching_beast_state(self):
        """Go back to the beast selection screen, then let GOING_TO_DB swipe to the next beast."""
        screenshot, window_location = capture_window()

        # At beast selection: GOING_TO_DB already swipes until it finds our (new) beast
        if find(vio.demonic_beast_battle, screenshot):
            DemonicBeastFarmer._swipe_attempts = 0
            print(f"Back at beast selection, looking for {self.current_beast_config.display_name}.")
            self.current_state = States.GOING_TO_DB
            return

        find_and_click(vio.ok_main_button, screenshot, window_location)
        find_and_click(vio.back, screenshot, window_location)

    def returning_to_tavern_state(self):
        screenshot, window_location = capture_window()

        if find(vio.tavern, screenshot) and find_and_click(
            vio.tavern,
            screenshot,
            window_location,
            threshold=0.8,
            sleep_time=1,
        ):
            self.current_state = States.EXIT_FARMER
            return

        find_and_click(vio.ok_main_button, screenshot, window_location)
        find_and_click(vio.back, screenshot, window_location)

    def run(self):
        print(f"Demonic Beast rotation (floors 1-3), starting in state {self.current_state}.")

        self.run_state_loop(
            {
                States.GOING_TO_DB: self.going_to_db_state,
                States.SET_PARTY: self.set_party_state,
                States.READY_TO_FIGHT: self.proceed_to_floor_state,
                States.FIGHTING_FLOOR: self.fighting_floor,
                States.RESETTING_DB: self.resetting_db_state,
                States.EXIT_FARMER: self.exit_farmer_state,
                RotationStates.SWITCHING_BEAST: self.switching_beast_state,
                RotationStates.RETURNING_TO_TAVERN: self.returning_to_tavern_state,
            },
            login_return_state=States.GOING_TO_DB,
            sleep_seconds=0.6,
        )
