import argparse

from utilities.farming_factory import FarmingFactory
from utilities.surtr_farming_logic import States, SurtrFarmer
from utilities.surtr_fighter import SurtrEscanorFighter, SurtrFighter, SurtrGoddessFighter
from utilities.surtr_escanor_fighting_strategies import SurtrEscanorBattleStrategy
from utilities.surtr_fighting_strategies import SurtrBattleStrategy
from utilities.surtr_goddess_fighting_strategies import SurtrGoddessBattleStrategy

# --team: (card strategy, fighter)
TEAMS = {
    "joker": (SurtrBattleStrategy, SurtrFighter),  # Joker / Queen / Violet / The Other Ban
    "goddess": (SurtrGoddessBattleStrategy, SurtrGoddessFighter),  # Ellie / Margaret / Violet / Ellatte
    "escanor": (SurtrEscanorBattleStrategy, SurtrEscanorFighter),  # Mael/Escanor / Ellie / Margaret / Ellatte
}


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("--password", "-p", type=str, default=None, help="Account password")
    parser.add_argument("--clears", type=str, default="inf", help="Number of Floor 3 clears or 'inf'")
    parser.add_argument(
        "--team",
        type=str,
        choices=list(TEAMS),
        default="joker",
        help="joker = Joker/Queen/Violet/Other Ban, goddess = Ellie/Margaret/Violet/Ellatte, "
        "escanor = Mael-Escanor/Ellie/Margaret/Ellatte (default: joker)",
    )
    parser.add_argument("--do-dailies", action="store_true", default=False, help="Do dailies (default: False)")
    parser.add_argument(
        "--daily-pvp",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Do daily PVP when dailies run (default: True)",
    )
    args = parser.parse_args()

    battle_strategy, fighter_class = TEAMS[args.team]
    print(f"Surtr team: {args.team}")

    FarmingFactory.main_loop(
        farmer=SurtrFarmer,
        battle_strategy=battle_strategy,
        starting_state=States.GOING_TO_DB,
        max_stamina_pots="inf",
        max_floor_3_clears=args.clears,
        password=args.password,
        do_dailies=args.do_dailies,
        do_daily_pvp=args.daily_pvp,
        fighter_class=fighter_class,
    )


if __name__ == "__main__":

    main()
