"""Surtr & the Primordial Flame: Hall of Genesis floors 1-3, then reset, like the other Demonic Beasts.

Battle menu -> Weekly -> Demonic Beast -> swipe to Surtr, all handled by `DemonicBeastFarmer`.
"""

import utilities.vision_images as vio
from utilities.demonic_beast_farming_logic import DemonicBeastFarmer, States
from utilities.fighting_strategies import IBattleStrategy
from utilities.general_fighter_interface import IFighter
from utilities.logging_utils import LoggerWrapper
from utilities.surtr_fighter import SurtrFighter

logger = LoggerWrapper("SurtrLogger", log_file="surtr_logger.log")


class SurtrFarmer(DemonicBeastFarmer):

    # Surtr's start screen says "Hall of Genesis Floor N", which the usual floor pictures may not read
    floor_from_counter = True

    def __init__(
        self,
        battle_strategy: IBattleStrategy,
        starting_state=States.GOING_TO_DB,
        max_stamina_pots="inf",
        max_floor_3_clears="inf",
        reset_after_defeat=False,
        logger=logger,
        password: str | None = None,
        do_dailies=False,
        do_daily_pvp=True,
        fighter_class=SurtrFighter,
    ):
        super().__init__(
            starting_state=starting_state,
            max_stamina_pots=max_stamina_pots,
            max_floor_3_clears=max_floor_3_clears,
            reset_after_defeat=reset_after_defeat,
            demonic_beast_image=vio.surtr,
            logger=logger,
            password=password,
            do_dailies=do_dailies,
            do_daily_pvp=do_daily_pvp,
        )

        # The generic Demonic Beast fighter + the team's talent, with the team's Surtr card strategy
        # (SurtrFighter: Joker team; SurtrGoddessFighter: Ellie / Margaret / Violet / Ellatte)
        self.fighter: IFighter = fighter_class(
            battle_strategy=battle_strategy,
            callback=self.fight_complete_callback,
        )
