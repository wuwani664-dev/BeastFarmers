"""Floor 4 rotation: farms Floor 4 of Bird, Deer and Dogs in turn, inside one running farmer.

Modelled on `demonic_beast_rotation_farming_logic.py` (the floors 1-3 rotation). Each beast keeps using its own
fighter and battle strategy, exactly as in `floor_4_farmers.py`. When a beast reaches its number of clears, the
farmer goes back to the beast selection screen, swipes to the next beast and carries on.

One full rotation = every selected beast, once.
"""

from dataclasses import dataclass
from enum import Enum

import utilities.vision_images as vio
from utilities.bird_fighter import BirdFighter
from utilities.bird_floor4_fighting_strategies import BirdFloor4BattleStrategy
from utilities.deer_fighter import DeerFighter
from utilities.deer_floor4_fighting_strategies import DeerFloor4BattleStrategy
from utilities.dogs_floor4_fighter import DogsFloor4Fighter
from utilities.dogs_floor4_fighter_whale import DogsFloor4FighterWhale
from utilities.dogs_floor4_fighting_strategies import DogsFloor4BattleStrategy
from utilities.dogs_floor4_fighting_strategies_whale import DogsFloor4WhaleBattleStrategy
from utilities.dogs_floor4_freyja_fighting_strategies import DogsFloor4FreyjaBattleStrategy
from utilities.floor_4_farmers import DogsFloor4Farmer
from utilities.floor_4_farming_logic import IFloor4Farmer, States
from utilities.general_farmer_interface import IFarmer
from utilities.utilities import capture_window, find, find_and_click


class RotationStates(Enum):
    SWITCHING_BEAST = 0
    RETURNING_TO_TAVERN = 1


@dataclass(frozen=True)
class BeastConfig:
    key: str
    display_name: str
    db_image: vio.Vision
    # Class whose "before start" / "fighter kwargs" hooks this beast uses. Dogs reads which units are in the team.
    hooks_cls: type


class Floor4RotationFarmer(IFloor4Farmer):
    BEAST_ORDER = ("bird", "deer", "dogs")
    DOGS_TEAMS = ("auto", "freyja", "whale")
    BEASTS = {
        "bird": BeastConfig("bird", "Bird", vio.hraesvelgr, IFloor4Farmer),
        "deer": BeastConfig("deer", "Deer", vio.eikthyrnir, IFloor4Farmer),
        "dogs": BeastConfig("dogs", "Dogs", vio.skollandhati, DogsFloor4Farmer),
    }

    # `DogsFloor4Farmer.on_ready_to_fight_before_start` reads these through `type(self)`, so they must exist here too.
    lillia_in_team = False
    roxy_in_team = False
    blue_thonar_in_team = False
    freyja_team_in_team = False
    meli3k_in_team = False
    bluegow_in_team = False

    # Rotation progress. Class-level, so it survives the farmer being re-created after a crash.
    _selected_beast_keys: tuple[str, ...] = BEAST_ORDER
    _active_beast_index = 0
    _switch_from_beast_key: str | None = None
    _rotations_completed = 0
    _beast_clear_goal: float | None = None  # Total `success_count` at which the active beast is done

    def __init__(
        self,
        battle_strategy=None,
        starting_state=States.GOING_TO_DB,
        beasts_to_farm: list[str] | tuple[str, ...] | None = None,
        clears: float = 1,
        beast_clears: dict[str, float] | None = None,
        rotations: float | str = float("inf"),
        extra_clears: int = 0,
        whale_deer: bool = False,
        dogs_team: str = "auto",
        password: str | None = None,
        do_dailies=False,
        do_daily_pvp=True,
    ):
        """
        clears: clears per beast, per rotation (a number, or float('inf') to never leave that beast).
        beast_clears: optional per-beast override of `clears`, e.g. {"deer": 7}.
        rotations: how many full rotations to do ('inf' = forever). One rotation = every selected beast, once.
        dogs_team: "auto" (detect the team on the preparation screen), "freyja" (Tyr / Freyja / Freyr / Gawain)
            or "whale" (Escalin / Meli3k / Gowther / Nasiens).
        """
        del battle_strategy  # Every beast brings its own strategy

        type(self)._set_selected_beasts(self.normalize_beast_keys(beasts_to_farm))
        self.clears = float(clears)
        self.beast_clears = beast_clears or {}
        if dogs_team not in self.DOGS_TEAMS:
            raise ValueError(f"Unknown Dogs team '{dogs_team}', pick one of: {', '.join(self.DOGS_TEAMS)}")
        self.rotations = float(rotations)
        if self.rotations < 1:
            raise ValueError("Rotations must be at least 1 (or 'inf').")
        self.extra_clears = extra_clears
        self.whale_deer = whale_deer
        self.dogs_team = dogs_team
        # What `DogsFloor4Farmer`'s hooks read, for the ACTIVE beast
        self.whale = False
        self.team = "auto"

        super().__init__(
            battle_strategy=None,
            starting_state=starting_state,
            max_runs="inf",  # Replaced per beast in `_apply_current_beast`
            demonic_beast_image=self.current_beast_config.db_image,
            do_dailies=do_dailies,
            do_daily_pvp=do_daily_pvp,
            password=password,
            extra_clears=extra_clears,
        )

        # Resume the current beast's progress if we're being re-created after a crash, otherwise start it fresh
        self._apply_current_beast(new_goal=type(self)._beast_clear_goal is None)

        total = "forever" if self.rotations == float("inf") else f"{int(self.rotations)} time(s)"
        print(f"We'll rotate Floor 4 through {self.selected_beast_names}, {total}.")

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
            cls._switch_from_beast_key = None
            cls._beast_clear_goal = None
            cls._rotations_completed = 0

    @classmethod
    def reset_rotation_state(cls) -> None:
        cls._selected_beast_keys = cls.BEAST_ORDER
        cls._active_beast_index = 0
        cls._switch_from_beast_key = None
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

    def _build_fighter(self, key: str):
        """Same fighter + strategy combinations as in `floor_4_farmers.py`."""
        callback = self.fight_complete_callback
        if key == "bird":
            return BirdFighter(battle_strategy=BirdFloor4BattleStrategy, callback=callback)
        if key == "deer":
            return DeerFighter(battle_strategy=DeerFloor4BattleStrategy, callback=callback, whale=self.whale_deer)
        if self.dogs_team == "whale":
            return DogsFloor4FighterWhale(battle_strategy=DogsFloor4WhaleBattleStrategy, callback=callback)
        if self.dogs_team == "freyja":
            return DogsFloor4Fighter(battle_strategy=DogsFloor4FreyjaBattleStrategy, callback=callback)
        return DogsFloor4Fighter(battle_strategy=DogsFloor4BattleStrategy, callback=callback)

    def _apply_current_beast(self, new_goal: bool) -> None:
        """Point the farmer at the active beast: its image, its fighter, and how many clears it needs."""
        config = self.current_beast_config
        clears = self.beast_clears.get(config.key, self.clears)

        self.db_image = config.db_image
        self.whale = config.key == "dogs" and self.dogs_team == "whale"
        self.team = self.dogs_team if config.key == "dogs" else "auto"
        self.fighter = self._build_fighter(config.key)
        self.fight_thread = None

        if new_goal:
            # `success_count` is shared by all beasts, so the goal is "wins so far + this beast's clears"
            type(self)._beast_clear_goal = IFloor4Farmer.success_count + clears
            IFloor4Farmer.extra_clears_done = 0
        self.max_runs = type(self)._beast_clear_goal  # The base class exits (EXIT_FARMER) when this is reached
        self.extra_clear_limit = min(max(0, int(self.extra_clears)), clears)

        clears_text = "unlimited" if clears == float("inf") else int(clears)
        print(f"Now farming {config.display_name} Floor 4 ({clears_text} clear(s)).")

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

    # ------------------------------------------------------------------ hooks that depend on the active beast

    def on_ready_to_fight_before_start(self, screenshot):
        return self.current_beast_config.hooks_cls.on_ready_to_fight_before_start(self, screenshot)

    def get_fighter_run_kwargs(self) -> dict:
        return self.current_beast_config.hooks_cls.get_fighter_run_kwargs(self)

    # ------------------------------------------------------------------ fight results

    def fight_complete_callback(self, victory=True, **kwargs):
        """Tally the fight like a normal Floor 4 farmer. When the active beast has its clears, switch to the next."""
        super().fight_complete_callback(victory, **kwargs)

        if kwargs.get("stop_farmer", False):
            return  # A fighter asked to stop the whole farmer
        if self.current_state != States.EXIT_FARMER:
            return  # This beast still has clears left

        # The base class says "exit" once the active beast reached its clears: that's our cue to switch
        with IFarmer._lock:
            completed_beast_key = self.active_beast_key
            if self._advance_to_next_beast():
                type(self)._switch_from_beast_key = completed_beast_key
                self.current_state = RotationStates.SWITCHING_BEAST
            else:
                type(self)._switch_from_beast_key = None
                print("Finished all rotations, returning to the tavern.")
                self.current_state = RotationStates.RETURNING_TO_TAVERN
            self.exit_message()

    def exit_message(self):
        super().exit_message()
        print(f"Full rotations completed: {type(self)._rotations_completed}.")

    # ------------------------------------------------------------------ extra states

    def switching_beast_state(self):
        """Go back to the beast selection screen and swipe to the next beast."""
        screenshot, window_location = capture_window()

        if type(self)._switch_from_beast_key is None:
            print(f"No completed beast recorded; looking for {self.current_beast_config.display_name}.")
            self.current_state = States.GOING_TO_DB
            return

        # Resume farming only once the next beast is visible
        if find(self.db_image, screenshot):
            type(self)._switch_from_beast_key = None
            self.current_state = States.GOING_TO_DB
            return

        # At beast selection: swipe until the next beast shows up
        if find(vio.demonic_beast_battle, screenshot):
            self._search_for_target_demonic_beast(screenshot, window_location)
            return

        print("Returning to beast selection...")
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
        print(f"Floor 4 rotation, starting in state {self.current_state}.")

        self.run_state_loop(
            {
                States.GOING_TO_DB: self.going_to_db_state,
                States.PROCEED_TO_FLOOR: self.proceed_to_floor_state,
                States.READY_TO_FIGHT: self.ready_to_fight_state,
                States.FIGHTING: self.fighting_state,
                States.EXIT_FARMER: self.exit_farmer_state,
                RotationStates.SWITCHING_BEAST: self.switching_beast_state,
                RotationStates.RETURNING_TO_TAVERN: self.returning_to_tavern_state,
            },
            login_return_state=States.GOING_TO_DB,
            sleep_seconds=0.6,
        )
