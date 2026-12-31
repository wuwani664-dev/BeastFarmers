"""Dogs Floor 4 strategy for the Green Tyr / Red Freyja / Red Freyr / Gawain team.

Links: Tyr (Mael), Freyja (Sabunak), Freyr (Sariel), Gawain (Roxy).

The fight is scripted turn by turn. A turn has 4 card picks, and every pick is either:
  * "play": play the first card from a priority list (only cards that are currently playable, so a darker,
    locked card is skipped and the next entry in the list is used instead), or
  * "move": drag a card one slot to the right. A move uses up a pick without playing the card.

    Phase 1, turn 1: Freyr stance-cancel, move Freyja, move Freyja, Freyja AoE
    Phase 1, turn 2: move Freyja, Freyja single-target, Freyr debuff, Gawain single-target
    Phase 2, turn 1: Freyr stance-cancel (or Gawain AoE if it's locked), Freyja ultimate, move, move
    Phase 3, turn 1: move, move, move, move

Anything that isn't in the script (later turns, or a planned card that isn't in the hand) falls back to the
default picks, with stance-cancel cards kept out of reach so they never get burned as filler.

Dog targeting is not done here: DogsFighter already clicks the light dog when phase 1 starts and the dark dog
in phases 2 and 3.

The farmer switches to this strategy when the team's portrait (vio.freyja_in_team) is seen on the preparation
screen. Every other Dogs team keeps using its own strategy.
"""

from typing import Final

import utilities.vision_images as vio
from utilities.card_data import Card, CardTypes
from utilities.dogs_floor4_fighting_strategies import DogsFloor4BattleStrategy
from utilities.fighting_strategies import IBattleStrategy, SmarterBattleStrategy
from utilities.utilities import determine_card_merge, find


class DogsFloor4FreyjaBattleStrategy(DogsFloor4BattleStrategy):
    """Tyr / Freyja / Freyr / Gawain Dogs Floor 4 strategy."""

    # This team has no Escalin, so the fighter must not wait for the Escalin talent button on the first turn
    # (DogsFloor4Fighter._try_enter_my_turn checks this flag).
    waits_for_escalin_talent: Final[bool] = False

    # Set when phase 2 turn 1 can't be played (no stance cancel and Gawain locked); DogsFloor4Fighter.play_cards
    # sees it and restarts the fight.
    restart_fight_requested: bool = False

    # Phase 1: after this many picks, check that the turn followed the script; if not, press the in-game Reset.
    PHASE1_CHECK_AFTER_PICKS: Final[int] = 3
    MAX_PHASE1_RESETS_PER_TURN: Final[int] = 1
    _phase1_deviated: bool = False
    _phase1_resets_used: int = 0
    _phase1_reset_turn_key: tuple[int, int] | None = None

    # Set when the hand should be reset with the in-game Reset button. DogsFloor4Fighter._play_card sees it,
    # clicks the button and skips the normal click.
    reset_hand_requested: bool = False

    # On the first pick of turn 1 the hand may still be dealing in, so a planned card (e.g. the Freyr stance
    # cancel) can look "missing". Instead of falling back to a filler card, hold the pick and read the hand
    # again, up to MAX_FIRST_PICK_HOLDS times. DogsFloor4Fighter._play_card sees ``hold_pick_requested`` and
    # skips the click.
    MAX_FIRST_PICK_HOLDS: Final[int] = 6
    hold_pick_requested: bool = False
    _first_pick_holds: int = 0

    # While the played cards attack, the slots can look empty and the animation gets read as a hand. Such a "hand" has
    # no card we know and only ultimates / grounds / disabled cards: wait and look again, never decide anything on it.
    MAX_UNREADABLE_HOLDS: Final[int] = 20
    _unreadable_holds: int = 0

    # Card templates, by their name in vision_images.py
    FREYR_STANCE: Final[str] = "dogs_freyr_stance_cancel"
    FREYR_DEBUFF: Final[str] = "dogs_freyr_debuff"
    FREYJA_ST: Final[str] = "freyja_st"
    FREYJA_AOE: Final[str] = "freyja_aoe"
    FREYJA_ULT: Final[str] = "freyja_ult"
    GAWAIN_ST: Final[str] = "gawain_st"
    GAWAIN_AOE: Final[str] = "gawain_aoe"

    # Freyja cards we're happy to move (her ultimate is only ever played, never moved)
    FREYJA_MOVABLE: Final[tuple[str, ...]] = (FREYJA_ST, FREYJA_AOE)

    # (phase, turn within that phase) -> one step per card pick.
    #   ("play", (templates...))  play the first template that has a playable card in the hand
    #   ("move", (templates...))  move one of those cards a slot to the right; () = any playable card
    SCRIPT: Final[dict[tuple[int, int], list[tuple[str, tuple[str, ...]]]]] = {
        (1, 1): [
            ("play", (FREYR_STANCE,)),
            ("move", FREYJA_MOVABLE),
            ("move", FREYJA_MOVABLE),
            ("play", (FREYJA_AOE,)),
        ],
        (1, 2): [
            ("move", FREYJA_MOVABLE),
            ("play", (FREYJA_ST,)),
            ("play", (FREYR_DEBUFF,)),
            ("play", (GAWAIN_ST,)),
        ],
        (2, 1): [
            # "By lock": a locked card is darker and not playable, so the stance cancel is skipped
            # and Gawain's AoE is played instead
            ("play", (FREYR_STANCE, GAWAIN_AOE)),
            ("play", (FREYJA_ULT,)),
            ("move", ()),
            ("move", ()),
        ],
        (3, 1): [
            ("move", ()),
            ("move", ()),
            ("move", ()),
            ("move", ()),
        ],
    }

    _missing_templates_warned: set[str] = set()

    # ── Run setup ───────────────────────────────────────────────────────────

    def reset_run_state(self, *, lillia_in_team=False, roxy_in_team=False, b_thonar_in_team=False):
        """Called from DogsFloor4Fighter.run before the fight loop.

        This team has neither Lillia nor Roxy, so those legacy flags stay False.
        """
        print("Resetting run state for the Tyr / Freyja / Freyr / Gawain Dogs F4 team.")
        self.restart_fight_requested = False
        self.hold_pick_requested = False
        self._first_pick_holds = 0
        self._unreadable_holds = 0
        self.reset_hand_requested = False
        self._phase1_deviated = False
        self._phase1_resets_used = 0
        self._phase1_reset_turn_key = None
        DogsFloor4BattleStrategy.lillia_in_team = False
        DogsFloor4BattleStrategy.roxy_in_team = False
        DogsFloor4BattleStrategy.b_thonar_in_team = False
        self._initialize_static_variables()

    # ── Card helpers ────────────────────────────────────────────────────────

    def _card_matches_any(self, card: Card, template_names) -> bool:
        """Like the base version, but a template that isn't set up yet just doesn't match (with one warning)."""
        if card.card_image is None:
            return False
        for name in template_names:
            template = getattr(vio, name, None)
            if template is None or getattr(template, "needle_img", None) is None:
                if name not in type(self)._missing_templates_warned:
                    type(self)._missing_templates_warned.add(name)
                    print(f"[FreyjaTeam] WARNING: card image '{name}' is missing, cards using it won't be recognised.")
                continue
            if find(template, card.card_image):
                return True
        return False

    def _play_first_available(self, hand_of_cards: list[Card], templates: tuple[str, ...]) -> int | None:
        """Best-ranked playable card of the first template that has one. Darker (locked) cards are skipped."""
        for template in templates:
            if ids := self._matching_card_ids(hand_of_cards, (template,)):
                print(f"[FreyjaTeam] Playing {template}.")
                return ids[-1]
        return None

    def _move_card(self, hand_of_cards: list[Card], templates: tuple[str, ...]) -> list[int] | None:
        """Drag a card one slot to the right ([from, to]); it counts as a used card.

        Prefers the lowest-ranked card from ``templates`` (any playable card if there is none), and a move that
        doesn't accidentally merge two cards.
        """
        last = len(hand_of_cards) - 1

        def movable(i: int) -> bool:
            return i < last and hand_of_cards[i].card_image is not None

        candidates = [i for i in (self._matching_card_ids(hand_of_cards, templates) if templates else []) if movable(i)]
        if not candidates:
            candidates = [
                i
                for i, card in enumerate(hand_of_cards)
                if movable(i) and card.card_type not in (CardTypes.DISABLED, CardTypes.NONE, CardTypes.GROUND)
            ]
        if not candidates:
            return None

        no_merge = [i for i in candidates if not determine_card_merge(hand_of_cards[i], hand_of_cards[i + 1])]
        chosen = (no_merge or candidates)[0]
        print(f"[FreyjaTeam] Moving card {chosen} one slot right.")
        return [chosen, chosen + 1]

    def _default_pick(
        self, hand_of_cards: list[Card], picked_cards: list[Card], phase: int = 0
    ) -> int | list[int]:
        """Default picks for anything outside the script.

        The stance cancel is never burned as filler. The Freyr debuff is only allowed as filler on turns where
        the script itself plays it, so a failed match can't waste it.
        """
        protected = [self.FREYR_STANCE]
        planned = self.SCRIPT.get((phase, IBattleStrategy.phase_turn), [])
        if not any(self.FREYR_DEBUFF in templates for _, templates in planned):
            protected.append(self.FREYR_DEBUFF)
        for template in protected:
            for i in self._matching_card_ids(hand_of_cards, (template,)):
                hand_of_cards[i].card_type = CardTypes.DISABLED
        return SmarterBattleStrategy.get_next_card_index(hand_of_cards, picked_cards)

    def _reset_phase1(self, hand_of_cards: list[Card], picked_cards: list[Card], phase: int) -> int | list[int]:
        """Phase 1 went off-script: press the in-game Reset button (once per turn) instead of clicking a card."""
        print("[FreyjaTeam] Phase 1 order is wrong after 3 cards, requesting a Reset.")
        self._phase1_resets_used += 1
        self._phase1_deviated = False
        self.reset_hand_requested = True
        self.hold_pick_requested = True
        return self._default_pick(hand_of_cards, picked_cards, phase)

    def _is_animation(self, hand_of_cards: list[Card]) -> bool:
        """True if this isn't a hand of cards, but the attack animation in its place."""
        if any(
            card.card_type not in (CardTypes.ULTIMATE, CardTypes.GROUND, CardTypes.DISABLED, CardTypes.NONE)
            for card in hand_of_cards
        ):
            return False
        known = (self.FREYR_STANCE, self.FREYR_DEBUFF, self.FREYJA_ST, self.FREYJA_AOE, self.FREYJA_ULT,
                 self.GAWAIN_ST, self.GAWAIN_AOE)
        return not any(self._card_matches_any(card, known) for card in hand_of_cards)

    def _debug_hand(self, hand_of_cards: list[Card]) -> None:
        """Print which known template each slot matches, to see what the bot actually recognises."""
        names = (
            self.FREYR_STANCE,
            self.FREYR_DEBUFF,
            self.FREYJA_ST,
            self.FREYJA_AOE,
            self.FREYJA_ULT,
            self.GAWAIN_ST,
            self.GAWAIN_AOE,
        )
        row = []
        for i, card in enumerate(hand_of_cards):
            matched = [n for n in names if self._card_matches_any(card, (n,))]
            row.append(f"{i}:{'+'.join(matched) or '?'}({card.card_type.name},{card.card_rank.name})")
        print("[FreyjaTeam] hand -> " + " | ".join(row))

    # ── Entry point ─────────────────────────────────────────────────────────

    def get_next_card_index(
        self, hand_of_cards: list[Card], picked_cards: list[Card], phase: int, card_turn=0, **kwargs
    ) -> int | list[int]:
        # DogsFighter starts every fight at phase -1 until the phase has been read, which can take a turn or two.
        # Every fight starts in phase 1, so until a phase is confirmed this IS phase 1. Without this the script is
        # skipped and the default picks play stance cards first.
        if phase is None or phase < 1:
            phase = 1

        if phase == 1 and DogsFloor4BattleStrategy._last_phase_seen != 1:
            self._initialize_static_variables()
        DogsFloor4BattleStrategy._last_phase_seen = phase
        # A hold only ever applies to the pick being decided right now
        self.hold_pick_requested = False
        self.reset_hand_requested = False

        turn_key = (phase, IBattleStrategy.phase_turn)
        if self._phase1_reset_turn_key != turn_key:
            # New turn: allow a reset again. A reset inside the same turn keeps its count.
            self._phase1_reset_turn_key = turn_key
            self._phase1_resets_used = 0
        if phase == 1 and card_turn == 0 and self._phase1_resets_used == 0:
            self._phase1_deviated = False

        # The default rank reader returns NONE at this scale, so repair ranks first (same as the other teams)
        repair_ranks = getattr(self, "_repair_card_ranks", None)
        if callable(repair_ranks):
            repair_ranks(hand_of_cards, picked_cards)
        else:
            print("[FreyjaTeam] WARNING: _repair_card_ranks not found on the base strategy, card ranks may read as NONE.")

        print(f"[FreyjaTeam] phase={phase} phase_turn={IBattleStrategy.phase_turn} pick={card_turn + 1} hand={len(hand_of_cards)}")
        self._debug_hand(hand_of_cards)
        if self._is_animation(hand_of_cards):
            if self._unreadable_holds < self.MAX_UNREADABLE_HOLDS:
                self._unreadable_holds += 1
                self.hold_pick_requested = True
                print(f"[FreyjaTeam] That's an animation, not our hand: waiting ({self._unreadable_holds}/{self.MAX_UNREADABLE_HOLDS}).")
            else:
                print("[FreyjaTeam] Still no hand we know, using the default pick.")
            return self._default_pick(hand_of_cards, picked_cards, phase)
        self._unreadable_holds = 0
        if (
            phase == 1
            and card_turn == self.PHASE1_CHECK_AFTER_PICKS
            and self._phase1_deviated
            and self._phase1_resets_used < self.MAX_PHASE1_RESETS_PER_TURN
        ):
            return self._reset_phase1(hand_of_cards, picked_cards, phase)

        script = self.SCRIPT.get((phase, IBattleStrategy.phase_turn))
        if script is not None and card_turn < len(script):
            kind, templates = script[card_turn]
            choice = (
                self._play_first_available(hand_of_cards, templates)
                if kind == "play"
                else self._move_card(hand_of_cards, templates)
            )
            if choice is not None:
                self._first_pick_holds = 0
                return choice
            if (
                kind == "play"
                and card_turn == 0
                and IBattleStrategy.phase_turn == 1
                and self._first_pick_holds < self.MAX_FIRST_PICK_HOLDS
            ):
                self._first_pick_holds += 1
                self.hold_pick_requested = True
                print(
                    f"[FreyjaTeam] Phase {phase} turn 1: first planned card not visible yet, "
                    f"holding the pick ({self._first_pick_holds}/{self.MAX_FIRST_PICK_HOLDS})."
                )
                # The returned index is ignored: the fighter skips the click while the hold is set
                return self._default_pick(hand_of_cards, picked_cards, phase)
            self._first_pick_holds = 0  # done waiting, fall through to the old behaviour
            if phase == 1:
                self._phase1_deviated = True
                if (
                    card_turn >= self.PHASE1_CHECK_AFTER_PICKS
                    and self._phase1_resets_used < self.MAX_PHASE1_RESETS_PER_TURN
                ):
                    # The 4th planned card isn't playable either
                    return self._reset_phase1(hand_of_cards, picked_cards, phase)
            if (phase, IBattleStrategy.phase_turn, card_turn) == (2, 1, 0):
                # Planned: stance cancel, or Gawain AoE if the stance cancel is locked. Neither is playable.
                print("[FreyjaTeam] Phase 2 turn 1: no stance cancel and Gawain is locked, requesting a fight restart.")
                self.restart_fight_requested = True
            print(
                f"[FreyjaTeam] Phase {phase} turn {IBattleStrategy.phase_turn}, pick {card_turn + 1}: "
                f"planned card isn't available, using the default pick."
            )

        return self._default_pick(hand_of_cards, picked_cards, phase)
