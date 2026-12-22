import argparse

from utilities.demonic_beast_farming_logic import States
from utilities.demonic_beast_rotation_farming_logic import DemonicBeastRotationFarmer
from utilities.farming_factory import FarmingFactory


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--password", "-p", type=str, default=None, help="Account password")
    parser.add_argument(
        "--beasts-to-farm",
        type=str,
        nargs="+",
        choices=["bird", "deer", "dogs", "surtr"],
        default=["bird", "deer", "dogs"],
        help="Demonic Beasts to run floors 1-3 on, in rotation order.",
    )
    parser.add_argument(
        "--clears-per-beast",
        type=str,
        default="1",
        help="Floor 3 clears per beast before switching to the next one (a number or 'inf').",
    )
    parser.add_argument(
        "--rotations",
        type=str,
        default="inf",
        help="How many full rotations to do (a number or 'inf'). One rotation = every selected beast, once.",
    )
    parser.add_argument("--do-dailies", action="store_true", default=False, help="Do dailies (default: False)")
    parser.add_argument(
        "--daily-pvp",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Do daily PVP when dailies run (default: True)",
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    FarmingFactory.main_loop(
        farmer=DemonicBeastRotationFarmer,
        starting_state=States.GOING_TO_DB,
        beasts_to_farm=args.beasts_to_farm,
        clears=float(args.clears_per_beast),
        rotations=float(args.rotations),
        password=args.password,
        do_dailies=args.do_dailies,
        do_daily_pvp=args.daily_pvp,
    )


if __name__ == "__main__":
    main()
