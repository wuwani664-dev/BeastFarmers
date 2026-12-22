"""Surtr & the Primordial Flame: goddess team strategy (2nd selectable Surtr team).

Team (in-game order is free, cards are found by picture): Ellie, new Margaret, Violet, LR Ellatte.
Source: Korean guide video "수르트 마수전 여신덱으로 빠르고 쉽게" (see SURTR_GODDESS_PLAN.md).

Reuses all of the Joker team's Surtr logic (SurtrBattleStrategy): the special action slots, the stance check and its
debug pictures, the "hand hidden by an animation" re-read. Only the card priority is new.

Every turn in the video is: a cleanse/support card + Vorpal Blade (anti-heal) + Ellie's hit + a Violet/Ellatte hit.
Per card pick (first rule that finds a card wins):
  A. Surtr's stance up and nothing removed it yet this turn: Shining Downpour (removes the stance), else Goddess Rush
     (removes a buff), else Divine Judgment (can't be countered), else a non-attack card (Celestial Blessing /
     Healing Mist), else move a card (rightmost to leftmost) instead of hitting into Counter.
  B. 2+ cards of the hand disabled (attack-disable): the cleanse first, so the next pick can use them.
  C. Floors 1-2, the turn Ellie's talent went off (phase 3): Ellie's cards first while Saint's Coat boosts them.
  D. One cleanse/support card per turn, alternating Healing Mist / Celestial Blessing between turns. Forced on floor 2
     phase 3 and all of floor 3 (Dancing Ray as the last backup); on the other phases it's just the first support card.
  E. Vorpal Blade once per turn (Surtr can't heal), else Holy Flare.
  F. Ellie's hit once per turn: Goddess Rush, else Shining Downpour.
  G. Second hit: Midnight Pirouette, else Angel Assault, else Holy Flare.
  H. Floor 3 only: an ult if E-G found nothing.
  I. Fill: the other support card, else the default SmarterBattleStrategy pick (no ults on floors 1-2).

Floor 3 (damage cap): one card per unit per turn, unless that leaves nothing playable.
"""

from typing import Final

import utilities.vision_images as vio
from utilities.card_data import Card, CardTypes
from utilities.fighting_strategies import IBattleStrategy
from utilities.surtr_fighting_strategies import (
    CARD_MATCH_THRESHOLD,
    MAX_ALL_GROUND_REREADS,
    SurtrBattleStrategy,
)

# Each card of the team -> its pictures in vision_images.py (first = main picture, then fallbacks)
CARD_TEMPLATES: Final[dict[str, tuple[str, ...]]] = {
    # Ellie
    "goddess_rush": ("sd_card_goddess_rush",),
    "shining_downpour": ("sd_card_shining_downpour",),
    "divine_judgment": ("sd_card_divine_judgment",),
    # Margaret
    "celestial_blessing": ("sd_card_celestial_blessing", "lb_margaret_card_blue"),
    "holy_flare": ("sd_card_holy_flare", "lb_margaret_card_pink"),
    "margaret_ult": ("sd_card_margaret_ult",),
    # Violet
    "midnight_pirouette": ("surtr_violet_midnight_pirouette", "lb_violet_st", "sd_card_midnight_pirouette"),
    "vorpal_blade": ("sd_card_vorpal_blade", "surtr_violet_vorpal_blade"),
    "sword_dance": ("sd_card_sword_dance",),
    # Ellatte
    "angel_assault": ("sd_card_angel_assault",),
    "healing_mist": ("sd_card_healing_mist",),
    "dancing_ray": ("sd_card_dancing_ray",),
}
_TEMPLATE_TO_CARD: Final[dict[str, str]] = {t: card for card, temps in CARD_TEMPLATES.items() for t in temps}

UNIT_CARDS: Final[dict[str, tuple[str, ...]]] = {
    "ellie": ("goddess_rush", "shining_downpour", "divine_judgment"),
    "margaret": ("celestial_blessing", "holy_flare", "margaret_ult"),
    "violet": ("midnight_pirouette", "vorpal_blade", "sword_dance"),
    "ellatte": ("angel_assault", "healing_mist", "dancing_ray"),
}

ULTS: Final[tuple[str, ...]] = ("divine_judgment", "sword_dance", "margaret_ult", "dancing_ray")
CLEANSES: Final[tuple[str, ...]] = ("celestial_blessing", "healing_mist")
ALL_CLEANSES: Final[tuple[str, ...]] = CLEANSES + ("dancing_ray",)
STANCE_BREAKERS: Final[tuple[str, ...]] = ("shining_downpour", "goddess_rush", "divine_judgment")
ELLIE_HITS: Final[tuple[str, ...]] = ("goddess_rush", "shining_downpour")
SECOND_HITS: Final[tuple[str, ...]] = ("midnight_pirouette", "angel_assault", "holy_flare")
ANTI_HEAL: Final[tuple[str, ...]] = ("vorpal_blade", "holy_flare")

DAMAGE_CAP_FLOOR: Final[int] = 3
DISABLED_FOR_CLEANSE: Final[int] = 2  # this many disabled cards in hand: cleanse first
LAST_CARD_OF_TURN: Final[int] = 3  # 0-based card_turn of the 4th card

_UNPLAYABLE = (CardTypes.DISABLED, CardTypes.GROUND, CardTypes.NONE)

_card_name_cache: dict[int, str | None] = {}


def goddess_card_name(card: Card) -> str | None:
    """Which of the team's cards this is (best-matching picture over all main + fallback pictures), or None."""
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


class SurtrGoddessBattleStrategy(SurtrBattleStrategy):
    """Ellie / Margaret / Violet / Ellatte strategy for Surtr."""

    # Set by the fighter (SurtrGoddessFighter) when Ellie's talent goes off; cleared when the turn ends
    talent_this_turn: bool = False

    # Cleanse alternation across turns: the last cleanse played, and the turn it was played in
    _last_cleanse: str | None = None
    _last_cleanse_turn: tuple | None = None

    # Disabled cards in the real hand, before the special-slot filter greys out the cards that don't fit
    _real_disabled: int = 0

    def get_next_card_index(self, hand_of_cards: list[Card], picked_cards: list[Card], **kwargs):
        SurtrGoddessBattleStrategy._real_disabled = sum(c.card_type == CardTypes.DISABLED for c in hand_of_cards)
        return super().get_next_card_index(hand_of_cards, picked_cards, **kwargs)

    # ---------------------------------------------------------------- helpers

    @staticmethod
    def _ids(hand: list[Card], names: tuple[str, ...], avoid: tuple[str, ...] = ()) -> list[int]:
        """Playable cards among `names` (not in `avoid`), in the order of `names`, highest rank first within a name."""
        found = []
        for name in names:
            if name in avoid:
                continue
            ids = [i for i, c in enumerate(hand) if c.card_type not in _UNPLAYABLE and goddess_card_name(c) == name]
            ids.sort(key=lambda i: (hand[i].card_rank.value, i), reverse=True)
            found.extend(ids)
        return found

    @staticmethod
    def _played(played: list[Card], names: tuple[str, ...]) -> bool:
        return any(goddess_card_name(c) in names for c in played)

    @staticmethod
    def _turn_key(floor, phase) -> tuple:
        return (floor, phase, IBattleStrategy.phase_turn)

    def _wanted_cleanse_order(self, floor, phase) -> tuple[str, ...]:
        """Healing Mist / Celestial Blessing, the one not used last turn first."""
        last = SurtrGoddessBattleStrategy._last_cleanse
        if SurtrGoddessBattleStrategy._last_cleanse_turn == self._turn_key(floor, phase):
            last = None  # (only happens if this turn's cleanse wasn't seen in picked_cards)
        if last == "healing_mist":
            return ("celestial_blessing", "healing_mist")
        return ("healing_mist", "celestial_blessing")

    def _play(self, idx: int, hand: list[Card], floor, phase, why: str) -> int:
        name = goddess_card_name(hand[idx])
        print(f"[Goddess] {why}: {name or hand[idx].card_type.name}.")
        if name in ALL_CLEANSES:
            SurtrGoddessBattleStrategy._last_cleanse = name
            SurtrGoddessBattleStrategy._last_cleanse_turn = self._turn_key(floor, phase)
        return idx

    # ---------------------------------------------------------------- the pick

    def _pick_card(self, hand_of_cards: list[Card], picked_cards: list[Card], **kwargs):
        # Hand hidden by an animation (Ellie's talent, an ult...): read it again instead of wasting a pick
        if hand_of_cards and all(card.card_type == CardTypes.GROUND for card in hand_of_cards):
            SurtrBattleStrategy._all_ground_reads += 1
            if SurtrBattleStrategy._all_ground_reads <= MAX_ALL_GROUND_REREADS:
                print("The hand looks empty (an animation?), reading it again...")
                return None
        SurtrBattleStrategy._all_ground_reads = 0

        hand = hand_of_cards
        floor, phase = kwargs.get("floor"), kwargs.get("phase")
        played = [c for c in picked_cards if c.card_type not in _UNPLAYABLE]
        card_turn = kwargs.get("card_turn", len(played))
        damage_cap = floor == DAMAGE_CAP_FLOOR
        cleanse_forced = damage_cap or (floor == 2 and phase == 3)
        ults_ok = damage_cap

        stance_up = self.surtr_stance_up({"floor": floor, "phase": phase} if card_turn == 0 else None)

        # Floor 3 damage cap: one card per unit per turn, unless that leaves nothing playable
        avoid: tuple[str, ...] = ()
        if damage_cap:
            used = tuple(n for cards in UNIT_CARDS.values() if self._played(played, cards) for n in cards)
            playable_names = [goddess_card_name(c) for c in hand if c.card_type not in _UNPLAYABLE]
            if used and any(n not in used for n in playable_names):
                avoid = used
        if not ults_ok:
            avoid = avoid + ULTS

        # A. Stance up: remove it before any plain hit
        if stance_up and not self._played(played, STANCE_BREAKERS):
            print("Surtr has a stance up!")
            for name, why in (
                ("shining_downpour", "Stance up: Shining Downpour removes it"),
                ("goddess_rush", "Stance up, no Shining Downpour: Goddess Rush removes a buff"),
                ("divine_judgment", "Stance up: Divine Judgment can't be countered"),
            ):
                if ids := self._ids(hand, (name,)):
                    return self._play(ids[0], hand, floor, phase, why)
            if ids := self._ids(hand, self._wanted_cleanse_order(floor, phase)):
                if not self._played(played, ALL_CLEANSES):
                    return self._play(ids[0], hand, floor, phase, "Stance up, no stance remover: support card")
            if card_turn == 0:
                # Nothing safe to open with: move a card rather than hit into Counter
                if sum(c.card_type not in (CardTypes.GROUND, CardTypes.NONE) for c in hand) >= 2:
                    print("[Goddess] Stance up and nothing safe to play: moving the rightmost card to the left.")
                    return [-1, 0]

        cleanse_played = self._played(played, ALL_CLEANSES)
        cleanse_order = self._wanted_cleanse_order(floor, phase)

        # B. Attack-disabled hand: cleanse first so the next pick can use those cards
        if not cleanse_played and SurtrGoddessBattleStrategy._real_disabled >= DISABLED_FOR_CLEANSE:
            if ids := self._ids(hand, cleanse_order + ("dancing_ray",)):
                return self._play(ids[0], hand, floor, phase, f"{self._real_disabled} cards disabled: cleanse first")

        # C. Floors 1-2, Ellie's talent turn: Ellie's cards first (Saint's Coat)
        if not damage_cap and SurtrGoddessBattleStrategy.talent_this_turn:
            last_slot_needs_cleanse = cleanse_forced and not cleanse_played and card_turn >= LAST_CARD_OF_TURN
            if not last_slot_needs_cleanse and (ids := self._ids(hand, ("shining_downpour", "goddess_rush"))):
                # Highest rank first over both cards
                ids.sort(key=lambda i: (hand[i].card_rank.value, i), reverse=True)
                return self._play(ids[0], hand, floor, phase, "Talent turn: Ellie's card under Saint's Coat")

        # D. One cleanse / support card per turn, alternating between turns
        if not cleanse_played:
            if ids := self._ids(hand, cleanse_order, avoid):
                why = "Cleanse" if cleanse_forced else "Support card first"
                return self._play(ids[0], hand, floor, phase, why)
            if cleanse_forced and (ids := self._ids(hand, ("dancing_ray",))):
                return self._play(ids[0], hand, floor, phase, "No cleanse card in hand: Dancing Ray")

        # E. Vorpal Blade once per turn (Surtr can't heal), else Holy Flare
        if not self._played(played, ANTI_HEAL):
            if ids := self._ids(hand, ANTI_HEAL, avoid):
                return self._play(ids[0], hand, floor, phase, "Anti-heal / damage taken up")

        # F. Ellie's hit once per turn
        if not self._played(played, ELLIE_HITS):
            if ids := self._ids(hand, ELLIE_HITS, avoid):
                return self._play(ids[0], hand, floor, phase, "Ellie's hit")

        # G. Second hit
        if not self._played(played, ("midnight_pirouette", "angel_assault")):
            if ids := self._ids(hand, SECOND_HITS, avoid):
                return self._play(ids[0], hand, floor, phase, "Second hit")

        # H. Floor 3: ults as the backup
        if ults_ok and (ids := self._ids(hand, ULTS)):
            return self._play(ids[0], hand, floor, phase, "Floor 3 backup: ultimate")

        # I. Fill: the other support card, then any card of the plan, then the default pick
        if ids := self._ids(hand, CLEANSES, avoid):
            return self._play(ids[0], hand, floor, phase, "Fill: support card")
        if ids := self._ids(hand, ELLIE_HITS + SECOND_HITS + ("vorpal_blade",), avoid):
            return self._play(ids[0], hand, floor, phase, "Fill: damage card")

        if avoid:
            hidden = [
                i for i, c in enumerate(hand) if c.card_type not in _UNPLAYABLE and goddess_card_name(c) in avoid
            ]
            if hidden and len(hidden) < sum(c.card_type not in _UNPLAYABLE for c in hand):
                masked = [
                    Card(card_type=CardTypes.DISABLED, rectangle=c.rectangle, card_image=c.card_image, card_rank=c.card_rank)
                    if i in hidden
                    else c
                    for i, c in enumerate(hand)
                ]
                return self._default_pick(masked, picked_cards, ults_ok, **kwargs)
        return self._default_pick(hand, picked_cards, ults_ok, **kwargs)

    @staticmethod
    def _default_pick(hand: list[Card], picked_cards: list[Card], ults_ok: bool, **kwargs):
        """SmarterBattleStrategy's pick (skipping SurtrBattleStrategy's Joker-team rules), ults hidden on floors 1-2."""
        from utilities.fighting_strategies import SmarterBattleStrategy

        if not ults_ok:
            non_ult_playable = [
                c for c in hand if c.card_type not in _UNPLAYABLE and c.card_type != CardTypes.ULTIMATE
            ]
            if non_ult_playable:
                hand = [
                    Card(card_type=CardTypes.DISABLED, rectangle=c.rectangle, card_image=c.card_image, card_rank=c.card_rank)
                    if c.card_type == CardTypes.ULTIMATE
                    else c
                    for c in hand
                ]
        return SmarterBattleStrategy.get_next_card_index(hand, picked_cards, **kwargs)
