"""Ratatoskr strategy for the Ellie team, from the "Full Goddess Bloody Ellie Fastest Speedrun Ratatoskr" video.

Team, left to right: Ellie, Violet, Mael, Ellatte (same units and links as the Supreme Deity Ellatte team, with Mael
in Tristan's place).

The cards (pictures shared with the Supreme Deity Ellatte team, images/supreme_deity/sd_card_*.png):
* Ellie    Shining Downpour (AOE, removes the stance with Saint's Coat), Goddess Rush (removes a buff + single target),
           Divine Judgment (ult)
* Violet   Vorpal Blade (Infect on all enemies: no healing, + Pirouette damage), Midnight Pirouette (big single target),
           Sword Dance (ult)
* Mael     Bell of Truth (AOE, ignores DEF) and Scythe of Silence (ult). Mael has no card pictures yet: a playable
           card that matches none of the other 3 units' pictures is taken as Mael's
* Ellatte  Angel Assault (single target, -1 enemy ult gauge), Healing Mist (heal + cleanse), Dancing Ray (ult)
Talent: Blooming Sanctuary (Saint's Coat), pressed by the fighter whenever it's ready.

What the video does every turn, turned into a priority for each card pick:
  1. Rat hidden (floor 2 phase 2): no damage. Heal / Ellatte's ult / Angel Assault, else move cards to build ults.
  2. 1st card of the turn: Ellie's Shining Downpour (strips the stance), then Goddess Rush while Ratatoskr has buffs.
  3. Violet's Vorpal Blade, once per turn (Infection, so Ratatoskr can't heal; Pirouette hits harder after it).
  4. Mael's Bell of Truth, once per turn (ignores DEF before the big hits).
  5. Ults as soon as they're in hand (not while Ratatoskr has damage reduction, except Ellatte's).
  6. Ellatte's Angel Assault, once per turn (pushes Ratatoskr's ult back).
  7. The big hits, in this order (highest rank of each first): Pirouette, Goddess Rush, Shining Downpour, Mael's.
  8. Anything else: the default SmarterBattleStrategy picks (merges, ranks, heal...).

Floor 3 (from the 2nd fight of the video and the Japanese guides):
* A turn without a debuff gives Ratatoskr's grey debuff (no attacks / buffs): Vorpal Blade (Infect) goes first every
  turn, whenever it's in hand.
* Phase 3: Ratatoskr has immortality stacks (skulls next to his HP bar) that only come off after a few turns. While
  they're up, no damage ults and no big hits: Vorpal Blade, Healing Mist, Ellatte's cards and Dancing Ray, then moves
  to merge cards and build up the ults. Once the skulls are gone (or after F3P3_MAX_STALL_TURNS turns), everything
  goes in, ults first.
"""

from typing import Final

import utilities.vision_images as vio
from utilities.card_data import Card, CardTypes
from utilities.fighting_strategies import IBattleStrategy, SmarterBattleStrategy
from utilities.rat_utilities import count_rat_buffs
from utilities.utilities import capture_window, count_immortality_buffs, determine_card_merge, find

# Card pictures, by their name in vision_images.py
SHINING_DOWNPOUR: Final[str] = "sd_card_shining_downpour"
GODDESS_RUSH: Final[str] = "sd_card_goddess_rush"
DIVINE_JUDGMENT: Final[str] = "sd_card_divine_judgment"
VORPAL_BLADE: Final[str] = "sd_card_vorpal_blade"
MIDNIGHT_PIROUETTE: Final[str] = "sd_card_midnight_pirouette"
SWORD_DANCE: Final[str] = "sd_card_sword_dance"
ANGEL_ASSAULT: Final[str] = "sd_card_angel_assault"
HEALING_MIST: Final[str] = "sd_card_healing_mist"
DANCING_RAY: Final[str] = "sd_card_dancing_ray"
# Not a picture: a playable card matching none of the pictures above
MAEL: Final[str] = "mael"

ALL_CARDS: Final[tuple[str, ...]] = (
    SHINING_DOWNPOUR, GODDESS_RUSH, DIVINE_JUDGMENT,
    VORPAL_BLADE, MIDNIGHT_PIROUETTE, SWORD_DANCE,
    ANGEL_ASSAULT, HEALING_MIST, DANCING_RAY,
)  # fmt: skip
CARD_MATCH_THRESHOLD: Final[float] = 0.65

DAMAGE_ULTS: Final[tuple[str, ...]] = (DIVINE_JUDGMENT, SWORD_DANCE)
BIG_HITS: Final[tuple[str, ...]] = (MIDNIGHT_PIROUETTE, GODDESS_RUSH, SHINING_DOWNPOUR)
NO_DAMAGE: Final[tuple[str, ...]] = (HEALING_MIST, DANCING_RAY, ANGEL_ASSAULT)

_UNPLAYABLE = (CardTypes.DISABLED, CardTypes.GROUND, CardTypes.NONE)

FLOOR_3: Final[int] = 3
# F3P3: stall while the immortality skulls are up, but never longer than this many turns of the phase
F3P3_MAX_STALL_TURNS: Final[int] = 6

# Reading the hand while an animation covers it gives all GROUND: read it again this many times first
MAX_ALL_GROUND_REREADS: Final[int] = 6

_card_name_cache: dict[int, str | None] = {}


def _card_name(card: Card) -> str | None:
    """Which card this is: the best-matching picture, MAEL for an unmatched playable card, else None."""
    if card.card_image is None or card.card_type in _UNPLAYABLE:
        return None
    key = hash(card.card_image.tobytes())
    if key in _card_name_cache:
        return _card_name_cache[key]
    best_name, best_score = None, CARD_MATCH_THRESHOLD
    for name in ALL_CARDS:
        template = getattr(vio, name, None)
        if template is None or template.needle_img is None:
            continue
        needle = template.needle_img
        if needle.shape[0] > card.card_image.shape[0] or needle.shape[1] > card.card_image.shape[1]:
            continue
        rect, score = template.find_with_confidence(card.card_image, threshold=CARD_MATCH_THRESHOLD)
        if rect.size and score is not None and score > best_score:
            best_name, best_score = name, score
    if best_name is None:
        best_name = MAEL
    if len(_card_name_cache) > 256:
        _card_name_cache.clear()
    _card_name_cache[key] = best_name
    return best_name


def _is_mael_ult(card: Card) -> bool:
    return card.card_type == CardTypes.ULTIMATE and _card_name(card) == MAEL


def _ids(hand_of_cards: list[Card], names: tuple[str, ...], ults: bool | None = None) -> list[int]:
    """Playable cards with these names, highest rank last (ties: rightmost last).
    ults=True: only ultimate cards, ults=False: no ultimate cards, None: both"""
    ids = []
    for i, card in enumerate(hand_of_cards):
        if card.card_type in _UNPLAYABLE or _card_name(card) not in names:
            continue
        is_ult = card.card_type == CardTypes.ULTIMATE
        if (ults is True and not is_ult) or (ults is False and is_ult):
            continue
        ids.append(i)
    return sorted(ids, key=lambda i: (hand_of_cards[i].card_rank.value, i))


def _played(picked_cards: list[Card], names: tuple[str, ...]) -> bool:
    return any(card.card_image is not None and _card_name(card) in names for card in picked_cards)


class RatEllieFightingStrategy(SmarterBattleStrategy):
    """Ellie / Violet / Mael / Ellatte on Ratatoskr (floors 1 and 2, every phase)"""

    # Kept for RatFighter's "too long in F2P2" check (this strategy never counts up)
    turns_in_f2p2 = 0

    _all_ground_reads = 0

    def get_next_card_index(self, hand_of_cards: list[Card], picked_cards: list[Card], **kwargs) -> int:
        if hand_of_cards and all(card.card_type == CardTypes.GROUND for card in hand_of_cards):
            RatEllieFightingStrategy._all_ground_reads += 1
            if RatEllieFightingStrategy._all_ground_reads <= MAX_ALL_GROUND_REREADS:
                print("The hand looks empty (an animation?), reading it again...")
                return None
        RatEllieFightingStrategy._all_ground_reads = 0

        card_turn = kwargs.get("card_turn", 0)
        screenshot, _ = capture_window()
        print("Hand:", [_card_name(card) or card.card_type.name for card in hand_of_cards])

        # 1. Ratatoskr is hidden: no damage this turn, set up instead
        if find(vio.rat_hidden, screenshot):
            print("Ratatoskr is hidden: no damage cards.")
            for names, ults in (((HEALING_MIST,), None), ((DANCING_RAY,), True), ((ANGEL_ASSAULT,), False)):
                if ids := _ids(hand_of_cards, names, ults):
                    return ids[-1]
            playable = [i for i, card in enumerate(hand_of_cards) if card.card_type not in _UNPLAYABLE]
            if len(playable) >= 2:
                print("Moving a card to build up the ults.")
                return [playable[-1], playable[-2]]
            return super().get_next_card_index(hand_of_cards, picked_cards, **kwargs)

        floor, phase = kwargs.get("floor"), kwargs.get("phase")
        if floor == FLOOR_3:
            if (index := self._floor3(hand_of_cards, picked_cards, screenshot, phase)) is not None:
                return index

        damage_reduction = find(vio.damage_reduction, screenshot)
        rat_buffs = count_rat_buffs(screenshot)
        if rat_buffs:
            print(f"Ratatoskr has {rat_buffs} buff(s).")

        # 2. Ellie opens: Shining Downpour strips the stance, Goddess Rush the buffs
        if card_turn == 0 and (ids := _ids(hand_of_cards, (SHINING_DOWNPOUR,), ults=False)):
            print("Ellie's Shining Downpour first.")
            return ids[-1]
        if rat_buffs and not _played(picked_cards, (GODDESS_RUSH,)):
            if ids := _ids(hand_of_cards, (GODDESS_RUSH,), ults=False):
                print("Ellie's Goddess Rush: removing a buff.")
                return ids[-1]

        # 3. Violet's Infection, once per turn
        if not _played(picked_cards, (VORPAL_BLADE,)) and (ids := _ids(hand_of_cards, (VORPAL_BLADE,), ults=False)):
            print("Violet's Vorpal Blade: Infection on all enemies.")
            return ids[-1]

        # 4. Mael's Bell of Truth, once per turn
        mael_played = any(
            card.card_image is not None and _card_name(card) == MAEL and card.card_type != CardTypes.ULTIMATE
            for card in picked_cards
        )
        if not mael_played and (ids := _ids(hand_of_cards, (MAEL,), ults=False)):
            print("Mael's card (Bell of Truth): ignoring DEF.")
            return ids[-1]

        # 5. Ults as soon as they're in hand
        if not damage_reduction:
            if ids := _ids(hand_of_cards, DAMAGE_ULTS, ults=True):
                print("Playing a damage ult.")
                return ids[-1]
            mael_ults = [i for i, card in enumerate(hand_of_cards) if _is_mael_ult(card)]
            if mael_ults:
                print("Playing Mael's ult (Scythe of Silence).")
                return mael_ults[-1]
        else:
            print("Ratatoskr has damage reduction: keeping the damage ults.")
        if ids := _ids(hand_of_cards, (DANCING_RAY,), ults=True):
            print("Playing Ellatte's ult.")
            return ids[-1]

        # 6. Ellatte's Angel Assault, once per turn
        if not _played(picked_cards, (ANGEL_ASSAULT,)) and (ids := _ids(hand_of_cards, (ANGEL_ASSAULT,), ults=False)):
            print("Ellatte's Angel Assault: lowering Ratatoskr's ult gauge.")
            return ids[-1]

        # 7. The big hits, highest rank first
        for name in BIG_HITS + (MAEL,):
            if ids := _ids(hand_of_cards, (name,), ults=False):
                return ids[-1]

        # 8. Default picks. The damage ults stay out while Ratatoskr has damage reduction
        if damage_reduction:
            held = [
                i
                for i, card in enumerate(hand_of_cards)
                if card.card_type == CardTypes.ULTIMATE and (_card_name(card) in DAMAGE_ULTS or _is_mael_ult(card))
            ]
            if held and len(held) < sum(card.card_type not in _UNPLAYABLE for card in hand_of_cards):
                hand_of_cards = [
                    Card(card_type=CardTypes.DISABLED, rectangle=c.rectangle, card_image=c.card_image, card_rank=c.card_rank)
                    if i in held
                    else c
                    for i, c in enumerate(hand_of_cards)
                ]
        return super().get_next_card_index(hand_of_cards, picked_cards, **kwargs)

    def _floor3(self, hand_of_cards: list[Card], picked_cards: list[Card], screenshot, phase) -> int | list[int] | None:
        """Floor 3 rules. Returns the card to play, or None to go on with the normal priority"""
        # A debuff every turn, so Ratatoskr never gives his grey debuff
        if not _played(picked_cards, (VORPAL_BLADE,)) and (ids := _ids(hand_of_cards, (VORPAL_BLADE,), ults=False)):
            print("Floor 3: Vorpal Blade first, a debuff every turn.")
            return ids[-1]

        if phase != 3:
            return None
        skulls = count_immortality_buffs(screenshot)
        if not skulls:
            return None
        if IBattleStrategy.phase_turn > F3P3_MAX_STALL_TURNS:
            print(f"Floor 3 phase 3: still {skulls} immortality stack(s) after {F3P3_MAX_STALL_TURNS} turns, attacking.")
            return None

        print(f"Floor 3 phase 3: Ratatoskr has {skulls} immortality stack(s), building up instead of attacking.")
        for names, ults in (((DANCING_RAY,), True), ((HEALING_MIST,), None), ((ANGEL_ASSAULT,), False)):
            if not _played(picked_cards, names) and (ids := _ids(hand_of_cards, names, ults)):
                return ids[-1]

        # Merge two cards with a move (higher ranks, ult gauge), else move the rightmost card
        playable = [i for i, card in enumerate(hand_of_cards) if card.card_type not in _UNPLAYABLE]
        for i in reversed(playable):
            for j in reversed(playable):
                if i != j and determine_card_merge(hand_of_cards[i], hand_of_cards[j]):
                    print("Floor 3 phase 3: moving a card to merge it.")
                    return [i, j]
        if len(playable) >= 2:
            print("Floor 3 phase 3: moving a card to build up the ults.")
            return [playable[-1], playable[-2]]
        return None
