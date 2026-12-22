import os
import sys
import threading
import time
from collections import defaultdict
from enum import Enum

import pyautogui as pyautogui
import tqdm

# Import all images
import utilities.vision_images as vio
from utilities.bird_fighter import BirdFighter, IFighter
from utilities.deer_fighter import DeerFighter
from utilities.dogs_floor4_fighter import DogsFloor4Fighter
from utilities.dogs_floor4_fighter_whale import DogsFloor4FighterWhale
from utilities.dogs_floor4_blue_thonar_fighting_strategies import DogsFloor4BlueThonarBattleStrategy
from utilities.dogs_floor4_fighting_strategies import DogsFloor4BattleStrategy
from utilities.dogs_floor4_freyja_fighting_strategies import DogsFloor4FreyjaBattleStrategy
from utilities.fighting_strategies import IBattleStrategy
from utilities.floor_4_farming_logic import IFloor4Farmer, States
from utilities.utilities import find


class BirdFloor4Farmer(IFloor4Farmer):

    def __init__(
        self,
        battle_strategy: IBattleStrategy,
        starting_state: States,
        max_runs="inf",
        do_dailies=False,
        do_daily_pvp=True,
        password: str | None = None,
        extra_clears: int = 0,
    ):

        super().__init__(
            battle_strategy=battle_strategy,
            starting_state=starting_state,
            max_runs=max_runs,
            demonic_beast_image=vio.hraesvelgr,
            do_dailies=do_dailies,
            do_daily_pvp=do_daily_pvp,
            password=password,
            extra_clears=extra_clears,
        )

        # Using composition to decouple the main farmer logic from the actual fight.
        # Pass in the callback to call after the fight is complete
        self.fighter: IFighter = BirdFighter(
            battle_strategy=battle_strategy,
            callback=self.fight_complete_callback,
        )


class DeerFloor4Farmer(IFloor4Farmer):

    def __init__(
        self,
        battle_strategy: IBattleStrategy,
        starting_state: States,
        max_runs="inf",
        do_dailies=False,
        do_daily_pvp=True,
        password: str | None = None,
        *,
        whale: bool = False,
        extra_clears: int = 0,
    ):

        super().__init__(
            battle_strategy=battle_strategy,
            starting_state=starting_state,
            max_runs=max_runs,
            demonic_beast_image=vio.eikthyrnir,
            do_dailies=do_dailies,
            do_daily_pvp=do_daily_pvp,
            password=password,
            extra_clears=extra_clears,
        )

        # Using composition to decouple the main farmer logic from the actual fight.
        # Pass in the callback to call after the fight is complete
        self.fighter: IFighter = DeerFighter(
            battle_strategy=battle_strategy,
            callback=self.fight_complete_callback,
            whale=whale,
        )


class DogsFloor4Farmer(IFloor4Farmer):

    whale = False
    lillia_in_team = False
    roxy_in_team = False
    blue_thonar_in_team = False
    freyja_team_in_team = False
    meli3k_in_team = False
    bluegow_in_team = False

    def __init__(
        self,
        battle_strategy: type[DogsFloor4BattleStrategy],
        starting_state: States,
        max_runs="inf",
        do_dailies=False,
        do_daily_pvp=True,
        password: str | None = None,
        *,
        whale: bool = False,
        team: str = "auto",
        extra_clears: int = 0,
    ):

        super().__init__(
            battle_strategy=battle_strategy,
            starting_state=starting_state,
            max_runs=max_runs,
            demonic_beast_image=vio.skollandhati,
            do_dailies=do_dailies,
            do_daily_pvp=do_daily_pvp,
            password=password,
            extra_clears=extra_clears,
        )

        self.whale = whale
        # "auto" detects the team on the preparation screen; "freyja" always uses the Tyr / Freyja / Freyr / Gawain
        # strategy. Whale mode has its own team, so it ignores this.
        self.team = team
        if team == "freyja" and not whale:
            print("Dogs team picked: Tyr / Freyja / Freyr / Gawain.")
            battle_strategy = DogsFloor4FreyjaBattleStrategy

        fighter_cls = DogsFloor4FighterWhale if whale else DogsFloor4Fighter
        self.fighter: IFighter = fighter_cls(
            battle_strategy=battle_strategy,
            callback=self.fight_complete_callback,
        )

    def on_ready_to_fight_before_start(self, screenshot):
        if self.whale:
            DogsFloor4Farmer.meli3k_in_team = find(vio.meli3k_in_team, screenshot) or type(self).meli3k_in_team
            DogsFloor4Farmer.bluegow_in_team = find(vio.bluegow_in_team, screenshot) or type(self).bluegow_in_team
            if DogsFloor4Farmer.meli3k_in_team:
                print("Meli3k is in the team!")
            if DogsFloor4Farmer.bluegow_in_team:
                print("Blue Gowther is in the team!")
            if not (DogsFloor4Farmer.meli3k_in_team and DogsFloor4Farmer.bluegow_in_team):
                print("Please make sure both OG Blue Gowther and Meliodas 3k are in the team before starting.")
                self.current_state = States.EXIT_FARMER
                return False
            return True

        # Team picked in the GUI: skip detection, the fighter already has the Freyja strategy
        if getattr(self, "team", "auto") == "freyja":
            DogsFloor4Farmer.freyja_team_in_team = True
            if not isinstance(self.fighter.battle_strategy, DogsFloor4FreyjaBattleStrategy):
                self.fighter.battle_strategy = DogsFloor4FreyjaBattleStrategy()
            return True

        # Tyr / Freyja / Freyr / Gawain team. Ignored until the `freyja_in_team` portrait image exists.
        freyja_team_portrait = getattr(vio, "freyja_in_team", None)
        if (
            freyja_team_portrait is not None
            and getattr(freyja_team_portrait, "needle_img", None) is not None
            and find(freyja_team_portrait, screenshot)
        ):
            print("The Tyr / Freyja / Freyr / Gawain team is in! Using its own strategy.")
            DogsFloor4Farmer.freyja_team_in_team = True
            if not isinstance(self.fighter.battle_strategy, DogsFloor4FreyjaBattleStrategy):
                self.fighter.battle_strategy = DogsFloor4FreyjaBattleStrategy()
            return True

        if find(vio.blue_thonar_in_team, screenshot):
            print("Blue Thonar is in the team! Using the Blue Thonar / Enjin strategy.")
            DogsFloor4Farmer.blue_thonar_in_team = True
            # Swap the fighter's strategy to the separate Blue-Thonar subclass.
            if not isinstance(self.fighter.battle_strategy, DogsFloor4BlueThonarBattleStrategy):
                self.fighter.battle_strategy = DogsFloor4BlueThonarBattleStrategy()
        elif find(vio.lillia_in_team, screenshot):
            print("Lillia is in the team!")
            DogsFloor4Farmer.lillia_in_team = True
        elif find(vio.roxy_in_team, screenshot):
            print("Roxy is in the team!")
            DogsFloor4Farmer.roxy_in_team = True
        return True

    def get_fighter_run_kwargs(self) -> dict:
        if self.whale:
            return {
                "meli3k_in_team": DogsFloor4Farmer.meli3k_in_team,
                "bluegow_in_team": DogsFloor4Farmer.bluegow_in_team,
            }
        return {
            "lillia_in_team": DogsFloor4Farmer.lillia_in_team,
            "roxy_in_team": DogsFloor4Farmer.roxy_in_team,
        }
