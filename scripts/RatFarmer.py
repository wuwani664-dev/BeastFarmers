import argparse

from utilities.farming_factory import FarmingFactory
from utilities.rat_ellie_fighting_strategies import RatEllieFightingStrategy
from utilities.rat_farming_logic import RatFarmer, States
from utilities.rat_fighting_strategies import RatFightingStrategy


def main():

    # Extract the password if given
    parser = argparse.ArgumentParser()
    parser.add_argument("--password", "-p", type=str, default=None, help="Account password")
    parser.add_argument("--clears", type=str, default="inf", help="Number of clears or 'inf'")
    parser.add_argument("--do-dailies", action="store_true", default=False, help="Do dailies (default: False)")
    parser.add_argument(
        "--daily-pvp",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Do daily PVP when dailies run (default: True)",
    )
    parser.add_argument(
        "--team",
        choices=["default", "ellie"],
        default="default",
        help="'default' = Jorm / LR Liz / Valenti / King-Diane; 'ellie' = Ellie / Violet / Mael / Ellatte.",
    )
    parser.add_argument(
        "--floor-3",
        action="store_true",
        default=False,
        help="Fight floors 1-3 before resetting (default: reset after floor 2). Made for the 'ellie' team.",
    )
    args = parser.parse_args()

    FarmingFactory.main_loop(
        farmer=RatFarmer,
        # The AI that will pick the cards
        battle_strategy=RatEllieFightingStrategy if args.team == "ellie" else RatFightingStrategy,
        starting_state=States.GOING_TO_DB,  # Should be 'GOING_TO_BIRD'
        num_floor_3_clears=args.clears,  # A number or "inf"
        password=args.password,  # Account password
        do_dailies=args.do_dailies,  # Should we do our dailies?
        do_daily_pvp=args.daily_pvp,
        floor_3=args.floor_3,
    )


if __name__ == "__main__":

    main()
