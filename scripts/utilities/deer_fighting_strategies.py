import os

import cv2
import numpy as np
import utilities.vision_images as vio
from utilities.card_data import Card, CardTypes
from utilities.deer_utilities import (
    is_blue_card,
    is_buff_removal_card,
    is_green_card,
    is_red_card,
    reorder_buff_removal_card,
)
from utilities.fighting_strategies import IBattleStrategy, SmarterBattleStrategy
from utilities.utilities import capture_window, find, is_ground_card


_NEXT_COLOR = {"red": "green", "green": "blue", "blue": "red"}  # the order Deer wants in phases 2 and 4


def _color_of(card: Card) -> str:
    return "red" if is_red_card(card) else "green" if is_green_card(card) else "blue" if is_blue_card(card) else "?"


def longest_wheel_start(counts: dict[str, int], cards_to_play: int = 4) -> str | None:
    """The colour to start with so the red > green > blue order holds for as many cards as possible.
    Same length: the colour with the most cards."""
    best, best_key = None, (0, 0)
    for start, amount in counts.items():
        left, color, length = dict(counts), start, 0
        while length < cards_to_play and left[color] > 0:
            left[color] -= 1
            length += 1
            color = _NEXT_COLOR[color]
        if (length, amount) > best_key:
            best, best_key = start, (length, amount)
    return best


class DeerBattleStrategy(IBattleStrategy):
    """The logic behind the AI for Deer"""

    _pictures = 0

    @classmethod
    def _log_pick(cls, reason: str, hand_of_cards: list[Card], screenshot, card_turn: int) -> None:
        """Show the colours the bot saw, and keep a picture of the first pick of a turn (to find rotation mistakes)."""
        try:
            print(f"[DEER] Hand: {' '.join(_color_of(card) for card in hand_of_cards)} | {reason}")
            if card_turn == 0 and screenshot is not None and cls._pictures < 12:
                cls._pictures += 1
                os.makedirs("logs", exist_ok=True)
                cv2.imwrite(os.path.join("logs", f"deer_turn_{cls._pictures}.png"), screenshot)
        except Exception as exc:
            print(f"[DEER] log failed: {exc!r}")

    def get_next_card_index(
        self, hand_of_cards: list[Card], picked_cards: list[Card], phase: int, card_turn=0, **kwargs
    ) -> int:
        """Extract the next card index based on the hand and picked cards information,
        together with the current floor and phase.
        """

        if phase in {2, 4}:
            return self.phase_2_4(hand_of_cards, picked_cards, card_turn=card_turn)

        return self.default_strategy(hand_of_cards, picked_cards)

    def phase_2_4(self, hand_of_cards: list[Card], picked_cards: list[Card], card_turn: int = 0) -> int:
        """Take into account the roulette"""

        screenshot, _ = capture_window()

        card_ranks = np.array([card.card_rank.value for card in hand_of_cards])

        # Get all card types
        red_card_ids = sorted(
            [i for i, card in enumerate(hand_of_cards) if is_red_card(card)], key=lambda idx: card_ranks[idx]
        )
        blue_card_ids = sorted(
            [i for i, card in enumerate(hand_of_cards) if is_blue_card(card)], key=lambda idx: card_ranks[idx]
        )
        green_card_ids = sorted(
            [i for i, card in enumerate(hand_of_cards) if is_green_card(card)], key=lambda idx: card_ranks[idx]
        )

        # Place buff removal card at the beginning of the list, to save it if necessary
        green_card_ids = reorder_buff_removal_card(hand_of_cards, green_card_ids)

        # First of all, if the beast has an evasion and we haven't played one yet:
        buff_removal_ids = [i for i, card in enumerate(hand_of_cards) if is_buff_removal_card(card)]
        if find(vio.evasion, screenshot, threshold=0.7) and (
            len(buff_removal_ids) and not any(is_buff_removal_card(card) for card in picked_cards)
        ):
            self._log_pick("Deer has an evasion: playing the buff removal", hand_of_cards, screenshot, card_turn)
            return buff_removal_ids[-1]

        # Keep track of last picked card
        last_card = picked_cards[card_turn - 1] if card_turn > 0 else Card()

        if is_green_card(last_card) and len(blue_card_ids):
            self._log_pick("last card green, playing blue", hand_of_cards, screenshot, card_turn)
            # Gotta pick a blue card
            return blue_card_ids[-1]
        if is_red_card(last_card) and len(green_card_ids):
            self._log_pick("last card red, playing green", hand_of_cards, screenshot, card_turn)
            # Gotta pick a green card
            return green_card_ids[-1]
        if is_blue_card(last_card) and len(red_card_ids):
            self._log_pick("last card blue, playing red", hand_of_cards, screenshot, card_turn)
            # Gotta pick a red card
            return red_card_ids[-1]

        # If the above doesn't happen, meaning it's the first card to pick...
        if last_card.card_image is None:
            if find(vio.red_buff, screenshot) and len(red_card_ids):
                self._log_pick("red buff on, starting with red", hand_of_cards, screenshot, card_turn)
                return red_card_ids[-1]
            if find(vio.blue_buff, screenshot) and len(blue_card_ids):
                self._log_pick("blue buff on, starting with blue", hand_of_cards, screenshot, card_turn)
                return blue_card_ids[-1]
            if find(vio.green_buff, screenshot) and len(green_card_ids):
                self._log_pick("green buff on, starting with green", hand_of_cards, screenshot, card_turn)
                return green_card_ids[-1]

            # If none of the above, start where the colour order holds the longest with this hand
            groups = {"green": green_card_ids, "red": red_card_ids, "blue": blue_card_ids}
            start = longest_wheel_start({color: len(ids) for color, ids in groups.items()}, 4 - card_turn)
            if start is not None:
                self._log_pick(f"no buff seen, starting with {start}", hand_of_cards, screenshot, card_turn)
                return groups[start][-1]

        # If the above doesn't happen...
        self._log_pick(
            f"last card {_color_of(last_card) if last_card.card_image is not None else 'none'}, "
            "next colour NOT in the hand: playing any card",
            hand_of_cards,
            screenshot,
            card_turn,
        )
        return SmarterBattleStrategy.get_next_card_index(hand_of_cards, picked_cards)

    def default_strategy(self, hand_of_cards: list[Card], picked_cards: list[Card]) -> int:
        """Default strategy: Picked a card whose type has the most number of cards"""

        card_types = np.array([card.card_type.value for card in hand_of_cards])
        picked_card_types = np.array([card.card_type.value for card in picked_cards])
        card_ranks = np.array([card.card_rank.value for card in hand_of_cards])

        # Play a buff card first, if we have it and haven't played it yet
        buff_ids = sorted(np.where(card_types == CardTypes.BUFF.value)[0], key=lambda idx: card_ranks[idx])
        if len(buff_ids) and not any(v == CardTypes.BUFF.value for v in picked_card_types):
            return buff_ids[-1]

        red_card_ids = sorted(
            [i for i, card in enumerate(hand_of_cards) if is_red_card(card)], key=lambda idx: card_ranks[idx]
        )
        blue_card_ids = sorted(
            [i for i, card in enumerate(hand_of_cards) if is_blue_card(card)], key=lambda idx: card_ranks[idx]
        )
        green_card_ids = sorted(
            [i for i, card in enumerate(hand_of_cards) if is_green_card(card)], key=lambda idx: card_ranks[idx]
        )

        # Place buff removal card at the beginning of the list, to save it if necessary
        green_card_ids = reorder_buff_removal_card(hand_of_cards, green_card_ids)

        max_ids = max(green_card_ids, red_card_ids, blue_card_ids, key=len)
        if len(max_ids):
            # print("Defaulting to picking the type that has the most cards.")
            return max_ids[-1]

        # print("Defaulting...")
        return SmarterBattleStrategy.get_next_card_index(hand_of_cards, picked_cards)
