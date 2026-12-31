"""Surtr & the Primordial Flame: Mael/Escanor team strategy (3rd selectable Surtr team, --team escanor).

Team (in-game order is free, cards are found by picture): LR Mael/Escanor, Ellie, new Margaret, LR Ellatte.
Source: Indonesian video "Mael Escanor Surtr" (floors 1-3 in 16 turns: 4, 5 and 7).

The talent is pressed by the fighter (SurtrEscanorFighter), before the first card of a turn:
  - Descent of the Sun (red, in Mael form): becomes Escanor, removes Surtr's stance and hits everything.
  - Descent of Heavenly Light (blue, in Escanor form): becomes Mael, takes 2 debuffs off every ally. Only when cards
    of the hand are disabled.

Card slots: a green / blue / purple / red slot gets a card of its kind if the hand has one, else whatever comes next. A
slot further right keeps the only card that fits it until its turn. Orange takes anything, and nobody here has a
stance card, so a gold slot takes anything too.

Per card pick (first rule that finds a card wins):
  A. Surtr's stance is up and nothing removed it yet this turn: Shining Downpour, else Goddess Rush, else a support card.
  B. Disabled cards in the hand: Healing Mist / Celestial Blessing first.
  C. One support card per turn: on the first turn of a floor, from the 2nd turn of a phase, on floor 2 phase 3 and on
     all of floor 3. Healing Mist and Celestial Blessing take turns.
  D. Ultimates, on floor 3 and in every phase 3.
  E. One hit each: Ellie, Ellatte, then Escanor / Mael (Escanor's swords and maces, Mael's spiral before his purple one).
  F. Floor 3: Holy Flare.
  G. More hits: Escanor / Mael, Ellie, Ellatte, then Holy Flare, then the other support card.
"""

from typing import Final

import utilities.vision_images as vio
from utilities.card_data import Card, CardTypes
from utilities.fighting_strategies import IBattleStrategy, SmarterBattleStrategy
from utilities.surtr_fighting_strategies import (
    CARD_MATCH_THRESHOLD,
    MAX_ALL_GROUND_REREADS,
    SurtrBattleStrategy,
    special_slots,
)
from utilities.utilities import capture_window

# Each card of the team -> its pictures in vision_images.py (first = main picture, then fallbacks)
CARD_TEMPLATES: Final[dict[str, tuple[str, ...]]] = {
    # Escanor form
    "divine_sword": ("sd_card_divine_sword",),
    "divine_mace": ("sd_card_divine_mace",),
    # Mael form
    "heavenly_retribution": ("sd_card_heavenly_retribution",),
    "brilliant_judgement": ("sd_card_brilliant_judgement",),
    "mael_ult": ("sd_card_mael_ult",),
    # Ellie
    "goddess_rush": ("sd_card_goddess_rush",),
    "shining_downpour": ("sd_card_shining_downpour",),
    "divine_judgment": ("sd_card_divine_judgment",),
    # Margaret
    "celestial_blessing": ("sd_card_celestial_blessing", "lb_margaret_card_blue"),
    "holy_flare": ("sd_card_holy_flare", "lb_margaret_card_pink"),
    "margaret_ult": ("sd_card_margaret_ult",),
    # Ellatte
    "angel_assault": ("sd_card_angel_assault",),
    "healing_mist": ("sd_card_healing_mist",),
    "dancing_ray": ("sd_card_dancing_ray",),
}
_TEMPLATE_TO_CARD: Final[dict[str, str]] = {t: card for card, temps in CARD_TEMPLATES.items() for t in temps}

ESCANOR_HITS: Final[tuple[str, ...]] = ("divine_sword", "divine_mace", "heavenly_retribution", "brilliant_judgement")
ELLIE_HITS: Final[tuple[str, ...]] = ("shining_downpour", "goddess_rush")
ELLATTE_HITS: Final[tuple[str, ...]] = ("angel_assault",)
SUPPORTS: Final[tuple[str, ...]] = ("healing_mist", "celestial_blessing")
STANCE_BREAKERS: Final[tuple[str, ...]] = ("shining_downpour", "goddess_rush")
ULTS: Final[tuple[str, ...]] = ("mael_ult", "divine_judgment", "margaret_ult", "dancing_ray")

# Which cards a coloured slot wants, best first. "any" (orange) and "stance" (gold) take anything from this team
SLOT_CARDS: Final[dict[str, tuple[str, ...]]] = {
    "heal": ("healing_mist",),
    "buff": ("celestial_blessing",),
    "debuff": ("brilliant_judgement", "holy_flare"),
    "attack": ELLIE_HITS + ELLATTE_HITS + ESCANOR_HITS[:3],
}

_UNPLAYABLE = (CardTypes.DISABLED, CardTypes.GROUND, CardTypes.NONE)

_card_name_cache: dict[int, str | None] = {}


def escanor_card_name(card: Card) -> str | None:
    """Which of the team's cards this is (the best-matching picture), or None."""
    if card.card_image is None:
        return None
    key = hash(card.card_image.tobytes())
    if key in _card_name_cache:
        return _card_name_cache[key]
    best_name, best_score = None, CARD_MATCH_THRESHOLD
    for template_name, card_name in _TEMPLATE_TO_CARD.items():
        template = getattr(vio, template_name, None)
        if template is None or template.needle_img is None:
            continue
        needle = template.needle_img
        if needle.shape[0] > card.card_image.shape[0] or needle.shape[1] > card.card_image.shape[1]:
            continue
        rect, score = template.find_with_confidence(card.card_image, threshold=CARD_MATCH_THRESHOLD)
        if rect.size and score is not None and score > best_score:
            best_name, best_score = card_name, score
    if len(_card_name_cache) > 256:
        _card_name_cache.clear()
    _card_name_cache[key] = best_name
    return best_name


def open_slot_kinds(screenshot) -> list[str | None]:
    """The open slots, left to right: "heal", "buff", "debuff", "attack", "stance", "any", or None for a normal one."""
    slots: list[tuple[float, str | None]] = []
    for vision, threshold in ((vio.empty_card_slot, 0.7), (vio.empty_card_slot_2, 0.6)):
        rectangles, _ = vision.find_all_rectangles(screenshot, threshold=threshold)
        slots.extend((float(rect[0]), None) for rect in rectangles)
    slots.extend(special_slots(screenshot))
    return [kind for _, kind in sorted(slots, key=lambda slot: slot[0])]


class SurtrEscanorBattleStrategy(SurtrBattleStrategy):
    """Mael/Escanor, Ellie, Margaret, Ellatte strategy for Surtr."""

    # The last support card, so the two take turns
    _last_support: str | None = None

    # ---------------------------------------------------------------- helpers

    @staticmethod
    def _ids(hand: list[Card], names: tuple[str, ...], skip: set[int] = frozenset(), by_rank: bool = True) -> list[int]:
        """Playable cards among `names`: highest rank first, then the order of `names` (by_rank=False: the reverse)."""
        ids = [
            i
            for i, card in enumerate(hand)
            if i not in skip and card.card_type not in _UNPLAYABLE and escanor_card_name(card) in names
        ]

        def order(i: int):
            rank, place = -hand[i].card_rank.value, names.index(escanor_card_name(hand[i]))
            return (rank, place, -i) if by_rank else (place, rank, -i)

        return sorted(ids, key=order)

    @staticmethod
    def _played(played: list[Card], names: tuple[str, ...]) -> bool:
        return any(escanor_card_name(card) in names for card in played)

    @staticmethod
    def _support_order() -> tuple[str, ...]:
        return SUPPORTS[::-1] if SurtrEscanorBattleStrategy._last_support == "healing_mist" else SUPPORTS

    @staticmethod
    def _wants_support(floor, phase, turn: int) -> bool:
        return floor == 3 or (floor == 2 and phase == 3) or turn >= 2 or phase not in (2, 3)

    def _play(self, idx: int, hand: list[Card], why: str) -> int:
        name = escanor_card_name(hand[idx])
        print(f"[Escanor] {why}: {name or hand[idx].card_type.name}.")
        if name in SUPPORTS:
            SurtrEscanorBattleStrategy._last_support = name
        return idx

    # ---------------------------------------------------------------- the pick

    def get_next_card_index(self, hand_of_cards: list[Card], picked_cards: list[Card], **kwargs):
        hand = hand_of_cards
        # Hand hidden by an animation (the talent, an ult...): read it again instead of wasting a pick
        if hand and all(card.card_type == CardTypes.GROUND for card in hand):
            SurtrBattleStrategy._all_ground_reads += 1
            if SurtrBattleStrategy._all_ground_reads <= MAX_ALL_GROUND_REREADS:
                print("The hand looks empty (an animation?), reading it again...")
                return None
        SurtrBattleStrategy._all_ground_reads = 0

        screenshot, _ = capture_window()
        kinds = open_slot_kinds(screenshot)
        floor, phase = kwargs.get("floor"), kwargs.get("phase")
        card_turn = kwargs.get("card_turn", 0)
        played = [card for card in picked_cards[:card_turn] if card.card_type not in _UNPLAYABLE]
        playable = {i for i, card in enumerate(hand) if card.card_type not in _UNPLAYABLE}
        disabled = sum(card.card_type == CardTypes.DISABLED for card in hand)

        # Keep the only card that fits a coloured slot further right, as long as there's something else to play
        keep: set[int] = set()
        for kind in kinds[1:]:
            fitting = self._ids(hand, SLOT_CARDS.get(kind, ()))
            if len(fitting) == 1:
                keep.add(fitting[0])
        if not playable - keep:
            keep = set()

        # A. Stance up: remove it before any other hit
        stance_up = self.surtr_stance_up({"floor": floor, "phase": phase} if card_turn == 0 else None)
        support_played = self._played(played, SUPPORTS + ("dancing_ray",))
        if stance_up and not self._played(played, STANCE_BREAKERS):
            print("Surtr has a stance up!")
            if ids := self._ids(hand, STANCE_BREAKERS, by_rank=False):
                return self._play(ids[0], hand, "Stance up, removing it")
            if not support_played and (ids := self._ids(hand, self._support_order(), by_rank=False)):
                return self._play(ids[0], hand, "Stance up and nothing removes it, support card")

        # The slot to fill now wants a kind of card we have
        if ids := self._ids(hand, SLOT_CARDS.get(kinds[0] if kinds else None, ()), keep, by_rank=False):
            if kinds[0] != "attack":
                return self._play(ids[0], hand, f"The slot wants a {kinds[0]}")
            keep = keep | (playable - set(ids))  # an attack slot: the normal order below, among the attacks

        # B. Disabled cards: cleanse, so the next picks can use them
        support = self._ids(hand, self._support_order(), keep, by_rank=False)
        if disabled and not support_played and support:
            return self._play(support[0], hand, f"{disabled} disabled cards, cleanse")

        # C. One support card per turn
        if not support_played and support and self._wants_support(floor, phase, IBattleStrategy.phase_turn):
            return self._play(support[0], hand, "Support card")

        # D. Ultimates (Dancing Ray too after a support card: it also hits, and it sat unused for 2 turns on 28-12-2026)
        if floor == 3 or phase == 3:
            if ids := self._ids(hand, ULTS, keep, by_rank=False):
                return self._play(ids[0], hand, "Ultimate")

        # E. One hit from each attacker
        for names, who in ((ELLIE_HITS, "Ellie"), (ELLATTE_HITS, "Ellatte"), (ESCANOR_HITS, "Escanor / Mael")):
            if not self._played(played, names) and (ids := self._ids(hand, names, keep)):
                return self._play(ids[0], hand, f"{who}'s hit")

        # F. Floor 3 (longer phases): Margaret's damage taken up
        if floor == 3 and not self._played(played, ("holy_flare",)):
            if ids := self._ids(hand, ("holy_flare",), keep):
                return self._play(ids[0], hand, "Damage taken up")

        # G. More hits, then whatever is left of the team's cards
        for names in (ESCANOR_HITS, ELLIE_HITS, ELLATTE_HITS, ("holy_flare",), SUPPORTS):
            if ids := self._ids(hand, names, keep):
                return self._play(ids[0], hand, "Another card")

        masked = [
            Card(card_type=CardTypes.DISABLED, rectangle=c.rectangle, card_image=c.card_image, card_rank=c.card_rank)
            if i in keep
            else c
            for i, c in enumerate(hand)
        ]
        return SmarterBattleStrategy.get_next_card_index(masked, picked_cards, **kwargs)
