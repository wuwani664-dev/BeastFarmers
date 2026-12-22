"""Surtr & the Primordial Flame (Hall of Genesis floors 1-3) strategy.

Team, left to right: Joker (Sabunak link), Queen (Salos link), Violet (Roxy link), The Other Ban (Tarmiel link).

Joker's talent goes first: the fighter (SurtrFighter) presses it before any card, whenever it's ready.
Joker's cards are kept out of the 1st card of the turn (unless nothing else is playable); from the 2nd card on they
follow the normal priority.

Floor 3 has a damage cap on every phase: in phases 1 and 2, each turn plays one card from each unit (a unit whose
card was already played this turn is kept out, unless nothing else is playable). In phase 3 the highest-damage cards
go first: Joker's slash and Violet's Midnight Pirouette (highest rank first), then ults, then the normal order; Joker
can go 1st there.

Each card pick follows this priority:
  1. Ban's "Captivating Beauty" once per turn: Mark of Craving on Surtr, so every hit after it does +150%.
  2. Violet's "Vorpal Blade" once per turn: Infection on all enemies, so Surtr can't heal.
  3. Ultimates, as soon as they're in the hand.
  4. The big hits, highest rank first: Violet's Midnight Pirouette, Queen's Drift Blow, Joker's slash.
  5. Anything else: the default SmarterBattleStrategy picks (merges, ranks, ...).

Surtr stance: while `vio.surtr_stance` (orange icon, white return arrow) is seen on screen, the cards in STANCE_AVOID
are kept out of the picks and the cards in STANCE_PLAY_FIRST go first. The stance is Counter / Counterstrike (250% ATK
back when attacked, for 1 turn): Queen's purple card goes first (once per turn), then the normal order. Joker's talent
is fine to use into the stance.
"""

import os
import time
from typing import Final

import cv2
import numpy as np

import utilities.vision_images as vio
from utilities.card_data import Card, CardTypes
from utilities.fighting_strategies import SmarterBattleStrategy
from utilities.utilities import capture_window, find

# Card templates, by their name in vision_images.py
BAN_MARK: Final[str] = "surtr_ban_captivating_beauty"
VIOLET_INFECTION: Final[str] = "surtr_violet_vorpal_blade"
ULTS: Final[tuple[str, ...]] = ("surtr_ban_ult", "surtr_joker_ult", "surtr_queen_ult", "sd_card_sword_dance")
BIG_HITS: Final[tuple[str, ...]] = (
    "surtr_violet_midnight_pirouette",
    "surtr_queen_drift_blow",
    "surtr_joker_slash",
)

JOKER_CARDS: Final[tuple[str, ...]] = ("surtr_joker_ult", "surtr_joker_slash", "surtr_joker_aoe")

# Each unit's cards, for the floor 3 "one card from each unit" rule
UNIT_CARDS: Final[dict[str, tuple[str, ...]]] = {
    "joker": JOKER_CARDS,
    "queen": ("surtr_queen_purple", "surtr_queen_drift_blow", "surtr_queen_ult"),
    "violet": ("surtr_violet_midnight_pirouette", "surtr_violet_vorpal_blade", "sd_card_sword_dance"),
    "ban": ("surtr_ban_captivating_beauty", "surtr_ban_red", "surtr_ban_ult"),
}
ONE_CARD_PER_UNIT_FLOOR: Final[int] = 3
ONE_CARD_PER_UNIT_PHASES: Final[tuple] = (None, -1, 0, 1, 2)  # phase 1 has no on-screen marker
FLOOR3_PHASE3_TOP_HITS: Final[tuple[str, ...]] = ("surtr_joker_slash", "surtr_violet_midnight_pirouette")
JOKER_FIRST_SLOT: Final[int] = 1  # 0-based: Joker's cards can be played from the 2nd card of the turn

# Surtr stance handling (fill in once we know what the stance does)
STANCE_PLAY_FIRST: Final[tuple[str, ...]] = ("surtr_queen_purple",)  # Queen's purple card removes Counter
STANCE_AVOID: Final[tuple[str, ...]] = ()  # e.g. cards that would get countered

_UNPLAYABLE = (CardTypes.DISABLED, CardTypes.GROUND, CardTypes.NONE)

# Every card picture of this team. A card is the one picture it matches BEST (and at least CARD_MATCH_THRESHOLD),
# so two similar cards (Queen's and Ban's purple cards) can't both claim it.
ALL_CARDS: Final[tuple[str, ...]] = (
    "surtr_joker_slash", "surtr_joker_aoe", "surtr_joker_ult",
    "surtr_queen_purple", "surtr_queen_drift_blow", "surtr_queen_ult",
    "surtr_violet_midnight_pirouette", "surtr_violet_vorpal_blade", "sd_card_sword_dance",
    "surtr_ban_captivating_beauty", "surtr_ban_red", "surtr_ban_ult",
)  # fmt: skip
CARD_MATCH_THRESHOLD: Final[float] = 0.65

# Reading the hand while an animation covers it (e.g. Joker's talent) gives all GROUND: read it again this many
# times before falling back to the default "move two cards".
MAX_ALL_GROUND_REREADS: Final[int] = 6

_card_name_cache: dict[int, str | None] = {}  # card picture hash -> card name

# Floor 3 phase 3: Laevateinn's slots show which skill type to face it with. Red with a sword: an attack. Blue: a buff.
# Purple with skulls: a debuff. Green: a heal. Gold: a stance. Orange: any card. Without a card of that type: an
# attack card, else anything (brute force). Ults add no effect. The slot filled next is the leftmost one still open
SPECIAL_SLOTS: Final[dict[str, str]] = {
    "surtr_heal_slot": "heal",
    "surtr_any_slot": "any",
    "surtr_attack_slot": "attack",
    "surtr_buff_slot": "buff",
    "surtr_debuff_slot": "debuff",
    "surtr_stance_slot": "stance",
}
SPECIAL_SLOT_THRESHOLD: Final[float] = 0.75
SLOT_WANTS: Final[dict[str, tuple[CardTypes, ...]]] = {
    "heal": (CardTypes.RECOVERY,),
    # Ults add no effect against Laevateinn: the attack slot wants a real attack card
    "attack": (CardTypes.ATTACK, CardTypes.ATTACK_DEBUFF),
    "buff": (CardTypes.BUFF,),
    "debuff": (CardTypes.DEBUFF, CardTypes.ATTACK_DEBUFF),
    "stance": (CardTypes.STANCE,),
}


def special_slots(screenshot) -> list[tuple[float, str]]:
    """The special action slots on screen: (x, kind) for each"""
    found = []
    for name, kind in SPECIAL_SLOTS.items():
        vision = getattr(vio, name, None)
        if vision is None or vision.needle_img is None:
            continue
        rectangles, _ = vision.find_all_rectangles(screenshot, threshold=SPECIAL_SLOT_THRESHOLD)
        found.extend((float(rect[0]), kind) for rect in rectangles)
    return found


def next_slot_kind(screenshot) -> str | None:
    """What the next slot to fill wants ("heal", "any", "attack"), or None for a normal empty slot"""
    slots = special_slots(screenshot)
    if not slots:
        return None
    normal = []
    for vision in (vio.empty_card_slot, vio.empty_card_slot_2):
        rectangles, _ = vision.find_all_rectangles(screenshot, threshold=0.7)
        normal.extend(float(rect[0]) for rect in rectangles)
    x, kind = min(slots)
    if normal and min(normal) < x:
        return None
    return kind


def _card_name(card: Card) -> str | None:
    """Which of the team's cards this is: the best-matching picture, or None if nothing matches well enough."""
    if card.card_image is None:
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
    if len(_card_name_cache) > 256:
        _card_name_cache.clear()
    _card_name_cache[key] = best_name
    return best_name


def _card_is(card: Card, template_names: tuple[str, ...]) -> bool:
    """Whether the card is one of the given cards."""
    return _card_name(card) in template_names


def _playable_ids(hand_of_cards: list[Card], template_names: tuple[str, ...]) -> list[int]:
    """Indices of playable cards matching the templates, highest rank last (ties: rightmost last)."""
    ids = [
        i
        for i, card in enumerate(hand_of_cards)
        if card.card_type not in _UNPLAYABLE and _card_is(card, template_names)
    ]
    return sorted(ids, key=lambda i: (hand_of_cards[i].card_rank.value, i))


class SurtrBattleStrategy(SmarterBattleStrategy):
    """Joker / Queen / Violet / Other Ban strategy for Surtr."""

    # Surtr's stance icon is tiny and its size/place changes between floors and phases (bigger Surtr on floors 2-3),
    # so look for it at several sizes, a bit less strictly than before
    STANCE_SCALES: Final[tuple[float, ...]] = (0.8, 0.9, 1.0, 1.1, 1.2, 1.35, 1.5)
    STANCE_THRESHOLD: Final[float] = 0.8
    # The first card of each turn saves a screenshot here (last 40 kept), to check the stance reading if it's still off
    STANCE_DEBUG_DIR: Final[str] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs", "surtr_stance")
    STANCE_DEBUG_KEEP: Final[int] = 40

    @staticmethod
    def _stance_score(screenshot) -> float:
        stance = getattr(vio, "surtr_stance", None)
        if stance is None or stance.needle_img is None or screenshot is None:
            return 0.0
        needle = stance.needle_img
        hay = screenshot[:, :, :3] if screenshot.ndim == 3 and screenshot.shape[2] == 4 else screenshot
        if needle.ndim == 3 and needle.shape[2] == 4:
            needle = needle[:, :, :3]
        best = 0.0
        for scale in SurtrBattleStrategy.STANCE_SCALES:
            n = needle if scale == 1.0 else cv2.resize(needle, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
            if n.shape[0] > hay.shape[0] or n.shape[1] > hay.shape[1]:
                continue
            try:
                res = cv2.matchTemplate(hay, n, cv2.TM_CCOEFF_NORMED)
            except cv2.error:
                continue
            score = float(np.nanmax(res)) if res.size else 0.0
            best = max(best, score)
        return best

    @staticmethod
    def _save_stance_debug(screenshot, score: float, up: bool, floor, phase) -> None:
        try:
            folder = SurtrBattleStrategy.STANCE_DEBUG_DIR
            os.makedirs(folder, exist_ok=True)
            name = f"{time.strftime('%Y%m%d_%H%M%S')}_f{floor}_p{phase}_{'UP' if up else 'none'}_{score:.2f}.png"
            cv2.imwrite(os.path.join(folder, name), screenshot)
            files = sorted(f for f in os.listdir(folder) if f.endswith(".png"))
            for old in files[: -SurtrBattleStrategy.STANCE_DEBUG_KEEP]:
                os.remove(os.path.join(folder, old))
        except Exception as e:  # never let a debug picture stop the fight
            print(f"[WARN] Couldn't save the stance debug picture: {e}")

    @staticmethod
    def surtr_stance_up(debug_info: dict | None = None) -> bool:
        screenshot, _ = capture_window()
        score = SurtrBattleStrategy._stance_score(screenshot)
        up = score >= SurtrBattleStrategy.STANCE_THRESHOLD
        if debug_info is not None:
            print(f"Surtr stance check: score {score:.2f} ({'up' if up else 'not up'}).")
            SurtrBattleStrategy._save_stance_debug(
                screenshot, score, up, debug_info.get("floor"), debug_info.get("phase")
            )
        return up

    _all_ground_reads = 0

    def get_next_card_index(self, hand_of_cards: list[Card], picked_cards: list[Card], **kwargs) -> int:
        """The next slot may ask for a kind of card (floor 3 phase 3): if the hand has one, only those are offered"""
        screenshot, _ = capture_window()
        kind = next_slot_kind(screenshot)
        wanted = SLOT_WANTS.get(kind or "")
        if wanted:
            fitting = [i for i, card in enumerate(hand_of_cards) if card.card_type in wanted]
            if fitting:
                print(f"The next slot wants a {kind} card.")
            else:
                # None of that type: brute force it with an attack card (any card if there's no attack either)
                fitting = [i for i, card in enumerate(hand_of_cards) if card.card_type in SLOT_WANTS["attack"]]
                if fitting:
                    print(f"The next slot wants a {kind} card, none in hand: an attack card instead.")
            if fitting:
                hand_of_cards = [
                    card
                    if i in fitting or card.card_type in _UNPLAYABLE
                    else Card(
                        card_type=CardTypes.DISABLED,
                        rectangle=card.rectangle,
                        card_image=card.card_image,
                        card_rank=card.card_rank,
                    )
                    for i, card in enumerate(hand_of_cards)
                ]
            else:
                print(f"The next slot wants a {kind} card, none in hand and no attack card: any card.")
        return self._pick_card(hand_of_cards, picked_cards, **kwargs)

    def _pick_card(self, hand_of_cards: list[Card], picked_cards: list[Card], **kwargs) -> int:
        # Hand hidden by an animation (Joker's talent, an ult...): read it again instead of wasting a pick
        if hand_of_cards and all(card.card_type == CardTypes.GROUND for card in hand_of_cards):
            SurtrBattleStrategy._all_ground_reads += 1
            if SurtrBattleStrategy._all_ground_reads <= MAX_ALL_GROUND_REREADS:
                print("The hand looks empty (an animation?), reading it again...")
                return None
        SurtrBattleStrategy._all_ground_reads = 0

        played_this_turn = [card for card in picked_cards if card.card_type not in _UNPLAYABLE]
        card_turn = kwargs.get("card_turn", len(played_this_turn))

        first_card = card_turn == 0
        stance_up = self.surtr_stance_up(
            {"floor": kwargs.get("floor"), "phase": kwargs.get("phase")} if first_card else None
        )
        if stance_up:
            print("Surtr has a stance up!")
            already_played = any(_card_is(card, STANCE_PLAY_FIRST) for card in played_this_turn)
            if not already_played and (ids := _playable_ids(hand_of_cards, STANCE_PLAY_FIRST)):
                print("Counter is up: playing Queen's purple card first.")
                return ids[-1]

        avoid: tuple[str, ...] = STANCE_AVOID if stance_up else ()

        playable = [i for i, card in enumerate(hand_of_cards) if card.card_type not in _UNPLAYABLE]

        def keep_back(names: tuple[str, ...]) -> tuple[str, ...]:
            """Keep these cards back, unless that would leave nothing playable."""
            if any(not _card_is(hand_of_cards[i], avoid + names) for i in playable):
                return avoid + names
            return avoid

        # Floor 3, phases 1-2 (damage cap): one card from each unit per turn
        if kwargs.get("floor") == ONE_CARD_PER_UNIT_FLOOR and kwargs.get("phase") in ONE_CARD_PER_UNIT_PHASES:
            used = tuple(
                name
                for unit_cards in UNIT_CARDS.values()
                if any(_card_is(card, unit_cards) for card in played_this_turn)
                for name in unit_cards
            )
            if used:
                avoid = keep_back(used)

        floor3_phase3 = kwargs.get("floor") == ONE_CARD_PER_UNIT_FLOOR and kwargs.get("phase") == 3

        # 1st card: keep Joker's cards back, unless he's all we can play (not on floor 3 phase 3: he hits hardest)
        if card_turn < JOKER_FIRST_SLOT and not floor3_phase3:
            avoid = keep_back(JOKER_CARDS)

        def allowed(ids: list[int]) -> list[int]:
            if not avoid:
                return ids
            return [i for i in ids if not _card_is(hand_of_cards[i], avoid)]

        # Floor 3, phase 3: highest-damage cards first, then ults, then the rest
        if floor3_phase3:
            if ids := allowed(_playable_ids(hand_of_cards, FLOOR3_PHASE3_TOP_HITS)):
                print("Floor 3 phase 3: highest-damage card first.")
                return ids[-1]
            if ids := allowed(_playable_ids(hand_of_cards, ULTS)):
                print("Playing an ultimate.")
                return ids[-1]

        # 1. Ban marks Surtr (once per turn)
        if not any(_card_is(card, (BAN_MARK,)) for card in played_this_turn):
            if ids := allowed(_playable_ids(hand_of_cards, (BAN_MARK,))):
                print("Ban's Captivating Beauty: marking Surtr.")
                return ids[-1]

        # 2. Violet infects everything so Surtr can't heal (once per turn)
        if not any(_card_is(card, (VIOLET_INFECTION,)) for card in played_this_turn):
            if ids := allowed(_playable_ids(hand_of_cards, (VIOLET_INFECTION,))):
                print("Violet's Vorpal Blade: Infection on all enemies.")
                return ids[-1]

        # 3. Ultimates as soon as they're ready
        if ids := allowed(_playable_ids(hand_of_cards, ULTS)):
            print("Playing an ultimate.")
            return ids[-1]

        # 4. Big hits, highest rank first
        if ids := allowed(_playable_ids(hand_of_cards, BIG_HITS)):
            return ids[-1]

        # 5. Default picks, without the cards we're keeping back (stance, Joker on the 1st card)
        if avoid:
            hidden = [i for i, card in enumerate(hand_of_cards) if card.card_type not in _UNPLAYABLE and _card_is(card, avoid)]
            if hidden and len(hidden) < sum(card.card_type not in _UNPLAYABLE for card in hand_of_cards):
                masked = [
                    Card(card_type=CardTypes.DISABLED, rectangle=c.rectangle, card_image=c.card_image, card_rank=c.card_rank)
                    if i in hidden
                    else c
                    for i, c in enumerate(hand_of_cards)
                ]
                return super().get_next_card_index(masked, picked_cards, **kwargs)

        return super().get_next_card_index(hand_of_cards, picked_cards, **kwargs)
