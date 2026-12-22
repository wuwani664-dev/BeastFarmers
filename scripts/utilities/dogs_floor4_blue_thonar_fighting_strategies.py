"""Dogs Floor 4 — Blue Thonar + Enjin variant (separate from the legacy Lillia/Roxy team).

Team: Escalin / Nasiens / Blue Thonar / Enjin.

Blue Thonar absorbs BOTH departed legacy roles:
  * her single-target ``blue_thonar_stance_cancel`` breaks the boss stance and,
    unlike Nasiens' stun, works at ANY rank (bronze/silver/gold); and
  * her ``blue_thonar_drain_aoe`` triggers the Phase-3 damage-cap gimmick exactly
    like a GOLD Lillia AOE — one GOLD drain removes the cap.
That frees the 4th slot for Enjin as a pure DPS.

Only the per-phase card logic changes here; every low-level helper (the argmax
rank reader, card matching, merges, Smarter delegation, Escalin-talent handling)
is inherited unchanged from ``DogsFloor4BattleStrategy``.  The legacy strategy is
left completely untouched — the farmer swaps to this subclass only when the
``blue_thonar_in_team`` portrait is detected.
"""

import time
from collections.abc import Sequence
from typing import Final

import utilities.vision_images as vio
from utilities.card_data import Card, CardRanks, CardTypes
from utilities.dogs_floor4_fighting_strategies import DogsFloor4BattleStrategy
from utilities.fighting_strategies import IBattleStrategy, SmarterBattleStrategy
from utilities.utilities import capture_window, find, find_and_click


class DogsFloor4BlueThonarBattleStrategy(DogsFloor4BattleStrategy):
    """Blue-Thonar/Enjin Dogs Floor 4 strategy."""

    NASI_TEMPLATES: Final[tuple[str, ...]] = ("nasi_heal", "nasi_stun", "nasi_ult")
    ENJIN_TEMPLATES: Final[tuple[str, ...]] = ("enjin_st", "enjin_aoe", "enjin_ult")
    THONAR_STANCE: Final[str] = "blue_thonar_stance_cancel"   # any rank breaks the stance
    THONAR_DRAIN: Final[str] = "blue_thonar_drain_aoe"        # a GOLD one removes the P3 cap

    # ── Run setup ───────────────────────────────────────────────────────────

    def reset_run_state(self, *, lillia_in_team=False, roxy_in_team=False):
        """Called from DogsFloor4Fighter.run before the fight loop.

        This team is neither Lillia nor Roxy, so those legacy flags stay False;
        the base helpers that branch on them then take their non-Lillia paths.
        """
        print("Resetting run state for the Blue Thonar / Enjin Dogs F4 team.")
        DogsFloor4BattleStrategy.lillia_in_team = False
        DogsFloor4BattleStrategy.roxy_in_team = False
        self._initialize_static_variables()

    # ── Entry point ─────────────────────────────────────────────────────────

    def get_next_card_index(
        self, hand_of_cards: list[Card], picked_cards: list[Card], phase: int, card_turn=0, **kwargs
    ) -> int:
        if phase == 1 and DogsFloor4BattleStrategy._last_phase_seen != 1:
            self._initialize_static_variables()
        DogsFloor4BattleStrategy._last_phase_seen = phase

        # Repair ranks first — the shipped detector returns NONE at this scale,
        # which would silently break every rank-gated decision below.
        self._repair_card_ranks(hand_of_cards, picked_cards)

        # Reserve the drain like the legacy Lillia branch reserves lillia_aoe:
        #   phase 3      -> reserve ALL drains (only cap-removal logic plays them),
        #   phases 1/2   -> reserve the best (highest-rank) drain to save it for P3.
        drain_ids = self._matching_card_ids(hand_of_cards, (self.THONAR_DRAIN,), include_unplayable=True)
        if phase == 3:
            for i in drain_ids:
                hand_of_cards[i].card_type = CardTypes.GROUND
        elif drain_ids:
            hand_of_cards[drain_ids[-1]].card_type = CardTypes.GROUND

        if phase == 1:
            return self._phase1(hand_of_cards, picked_cards, card_turn)
        if phase == 2:
            return self._phase2(hand_of_cards, picked_cards, card_turn)
        return self._phase3(hand_of_cards, picked_cards, card_turn)

    # ── Shared stance / heal helpers ─────────────────────────────────────────

    def _stance_card_ids(self, cards: list[Card], *, include_unplayable: bool = False) -> list[int]:
        """ALL stance-control card identities, at ANY rank: Blue Thonar's cancel +
        Nasiens' stun.  Used to bench extras and to detect that one was already
        played this turn.  Deliberately rank-agnostic: a sub-silver ``nasi_stun``
        can't break the stance, but it must still be benched so Smarter doesn't
        fire it as attack-debuff filler after our real stance-break."""
        return self._matching_card_ids(
            cards, (self.THONAR_STANCE, "nasi_stun"), include_unplayable=include_unplayable
        )

    def _stance_break_ids(self, cards: list[Card]) -> list[int]:
        """Stance-control cards that actually BREAK the stance, honouring each
        unit's rank rule: Blue Thonar's cancel at ANY rank, Nasiens' stun only at
        SILVER+.  Sorted by ``(rank, index)`` ascending, so ``[-1]`` is the best."""
        thonar = self._matching_card_ids(cards, (self.THONAR_STANCE,))
        nasi = self._matching_card_ids(cards, ("nasi_stun",), ranks=(CardRanks.SILVER, CardRanks.GOLD))
        return sorted(set(thonar) | set(nasi), key=lambda idx: (cards[idx].card_rank.value, idx))

    def _maybe_play_stance_control(self, hand_of_cards: list[Card], picked_cards: list[Card]):
        """Odd turns (turn 1 included): break the stance with exactly ONE control
        card — prefer Blue Thonar's any-rank cancel, else a SILVER+ Nasiens stun.
        Even turns, or once one is already played this turn, bench EVERY remaining
        stance-control card (any rank) so Smarter can't fire a second one.  Dogs
        P1/P2 always open stanced and turn 1 is odd, so the opening stance is
        always handled here.  Returns an index or None.
        """
        stance_cards = self._stance_card_ids(hand_of_cards)
        if not stance_cards:
            return None

        played = self._stance_card_ids(picked_cards, include_unplayable=True)
        even_turn = IBattleStrategy.phase_turn % 2 == 0
        if even_turn or played:
            for i in stance_cards:
                hand_of_cards[i].card_type = CardTypes.GROUND
            print("[BlueThonar] Benching remaining stance-control cards (even turn / already used one).")
            return None

        # Odd turn, none played yet: break the stance with the best eligible card.
        breakers = self._stance_break_ids(hand_of_cards)
        if not breakers:
            # Only a sub-silver nasi_stun is present — it can't break the stance,
            # so bench it rather than let Smarter waste it, and move to damage.
            for i in stance_cards:
                hand_of_cards[i].card_type = CardTypes.GROUND
            return None

        thonar_ids = self._matching_card_ids(hand_of_cards, (self.THONAR_STANCE,))
        choice = thonar_ids[-1] if thonar_ids else breakers[-1]
        print("[BlueThonar] Playing a stance-control card to break the stance!")
        return choice

    def _maybe_play_nasi_heal(self, hand_of_cards: list[Card], picked_cards: list[Card]):
        """Nasiens heal on the LATER turns of a phase (turn 2+) for the lasting
        stat boost and to build toward Nasiens' crucial ult.  On the opening turn
        we bench it and focus stance-break + damage.  One per turn.  Index or None."""
        if IBattleStrategy.phase_turn <= 1:
            for i in self._matching_card_ids(hand_of_cards, ("nasi_heal",)):
                hand_of_cards[i].card_type = CardTypes.GROUND
            return None
        if self._matching_card_ids(picked_cards, ("nasi_heal",), include_unplayable=True):
            return None  # already healed this turn
        heal_ids = self._matching_card_ids(hand_of_cards, ("nasi_heal",))
        if heal_ids:
            print("[BlueThonar] Playing Nasiens heal (stat boost + ult gauge).")
            return heal_ids[-1]
        return None

    def _smarter_damage(self, hand_of_cards: list[Card], picked_cards: list[Card]) -> int:
        """Delegate to Smarter for merges / ult-building / attacks, but keep every
        stance-control card (any rank) out of its reach so it never burns one as
        filler — including a sub-silver nasi_stun that can't break the stance."""
        for i in self._stance_card_ids(hand_of_cards):
            hand_of_cards[i].card_type = CardTypes.DISABLED
        return SmarterBattleStrategy.get_next_card_index(hand_of_cards, picked_cards)

    def _smarter_build_phase3(self, hand_of_cards: list[Card], picked_cards: list[Card]) -> int:
        """Phase-3 building delegation (damage cap still up).

        Smarter plays ULTIMATEs first, so left alone it would dump Enjin's AoE ult
        straight into the cap.  Hold Enjin's ult here so it's saved for the uncapped
        HAM; the base ``_smarter_phase3`` already holds all of Escalin's cards.
        """
        for i in self._matching_card_ids(hand_of_cards, ("enjin_ult",), include_unplayable=True):
            hand_of_cards[i].card_type = CardTypes.GROUND
        return self._smarter_phase3(hand_of_cards, picked_cards)

    # ── Phase 1 ───────────────────────────────────────────────────────────────

    def _phase1(self, hand_of_cards: list[Card], picked_cards: list[Card], card_turn: int) -> int:
        self._maybe_reset("phase_1")

        # Escalin talent from turn 2 onward (same trigger as the legacy team).
        if IBattleStrategy.phase_turn > 1:
            screenshot, window_location = capture_window()
            if find_and_click(vio.talent_escalin, screenshot, window_location, threshold=0.7):
                print("[BlueThonar] P1: activating Escalin talent!")
                time.sleep(2.5)

        idx = self._maybe_play_stance_control(hand_of_cards, picked_cards)
        if idx is not None:
            return idx

        idx = self._maybe_play_nasi_heal(hand_of_cards, picked_cards)
        if idx is not None:
            return idx

        # Otherwise: damage on the main dog + build ults/merges via Smarter.
        return self._smarter_damage(hand_of_cards, picked_cards)

    # ── Phase 2 ───────────────────────────────────────────────────────────────

    def _phase2(self, hand_of_cards: list[Card], picked_cards: list[Card], card_turn: int) -> int:
        self._maybe_reset("phase_2")
        print(f"[BlueThonar] Phase 2: phase turn {IBattleStrategy.phase_turn}")

        # Surface Nasiens' ult (reshuffle) on the first pick if it isn't in hand.
        nasiens_ids = self._matching_card_ids(hand_of_cards, self.NASI_TEMPLATES)
        if card_turn == 0:
            has_nasi_ult = any(self._card_matches_any(hand_of_cards[i], ("nasi_ult",)) for i in nasiens_ids)
            if not has_nasi_ult and nasiens_ids:
                print("[BlueThonar] P2: reshuffling Nasiens to surface the ult...")
                return [nasiens_ids[-1], nasiens_ids[-1] + 1]

        # Unfreeze with Nasiens ult if the freeze icon is up.
        screenshot, _ = capture_window()
        if find(vio.freeze_icon, screenshot):
            nasi_ult_ids = self._matching_card_ids(hand_of_cards, ("nasi_ult",))
            if nasi_ult_ids:
                print("[BlueThonar] P2: unfreezing with Nasiens ult.")
                return nasi_ult_ids[-1]

        idx = self._maybe_play_stance_control(hand_of_cards, picked_cards)
        if idx is not None:
            return idx

        idx = self._maybe_play_nasi_heal(hand_of_cards, picked_cards)
        if idx is not None:
            return idx

        return self._smarter_damage(hand_of_cards, picked_cards)

    # ── Phase 3 ───────────────────────────────────────────────────────────────

    def _phase3(self, hand_of_cards: list[Card], picked_cards: list[Card], card_turn: int) -> int:
        """Remove the damage cap with one GOLD drain, then go HAM to kill both
        dogs in the same turn (AoE + ults first; single-targets last)."""
        self._maybe_reset("phase_3")
        print(f"[BlueThonar] Phase 3: phase turn {IBattleStrategy.phase_turn}")

        # Nasiens' ult is crucial — force it out on the first couple of turns.
        nasi_ult_ids = self._matching_card_ids(hand_of_cards, ("nasi_ult",))
        if nasi_ult_ids and IBattleStrategy.phase_turn <= 2:
            print("[BlueThonar] P3: playing Nasiens ult (early setup).")
            return nasi_ult_ids[-1]

        # Turn 1 with no ult anywhere yet: isolate Nasiens and reshuffle to get it.
        nasi_ult_available = bool(nasi_ult_ids or self._matching_card_ids(picked_cards, ("nasi_ult",)))
        if IBattleStrategy.phase_turn == 1 and not nasi_ult_available:
            nasi_ids = self._matching_card_ids(hand_of_cards, self.NASI_TEMPLATES, include_unplayable=True)
            for i in range(len(hand_of_cards)):
                if i not in nasi_ids:
                    hand_of_cards[i].card_type = CardTypes.GROUND
            if card_turn < 3 and nasi_ids:
                print("[BlueThonar] P3: reshuffling Nasiens to ensure ult...")
                return [nasi_ids[-1], nasi_ids[-1] + 1]

        # ── Damage-cap removal: one GOLD drain, like a GOLD Lillia AOE. ──
        if not DogsFloor4BattleStrategy.removed_damage_cap:
            # Build for the first couple of turns before popping the drain.
            if IBattleStrategy.phase_turn <= 2:
                return self._smarter_build_phase3(hand_of_cards, picked_cards)

            gold_drain_ids = self._matching_card_ids(
                hand_of_cards, (self.THONAR_DRAIN,), ranks=(CardRanks.GOLD,), include_unplayable=True
            )
            if gold_drain_ids:
                DogsFloor4BattleStrategy.removed_damage_cap = True
                DogsFloor4BattleStrategy._defer_ham_cards_until_after_phase_turn = IBattleStrategy.phase_turn + 1
                print(
                    f"[BlueThonar] P3: GOLD drain removes the damage cap on turn "
                    f"{IBattleStrategy.phase_turn}! HAM allowed from turn "
                    f"{DogsFloor4BattleStrategy._defer_ham_cards_until_after_phase_turn}."
                )
                return gold_drain_ids[-1]

            print("[BlueThonar] P3: no GOLD drain available yet; building up.")
            return self._smarter_build_phase3(hand_of_cards, picked_cards)

        # ── Cap gone. The turn we removed it, hold the big HAM one turn. ──
        if IBattleStrategy.phase_turn < DogsFloor4BattleStrategy._defer_ham_cards_until_after_phase_turn:
            if nasi_ult_ids:
                return nasi_ult_ids[-1]
            return self._smarter_build_phase3(hand_of_cards, picked_cards)

        ham_idx = self._ham_phase3(hand_of_cards)
        if ham_idx is not None:
            return ham_idx
        return self._smarter_phase3(hand_of_cards, picked_cards)

    def _ham_phase3(self, hand_of_cards: list[Card]):
        """Kill both dogs the same turn: ults and AoE first, single-targets last.

        Escalin's ST carries cap-bypassing death damage (≈ another full cap worth
        of damage), so it leads the single-target tier.  Enjin's ult sits right
        behind Escalin's ult to keep ults at the front.  Index or None.
        """
        # Any spare drains are just AoE damage now — make them attackable again.
        for i, card in enumerate(hand_of_cards):
            if self._card_matches_any(card, (self.THONAR_DRAIN,)):
                hand_of_cards[i].card_type = CardTypes.ATTACK

        print("[BlueThonar] P3: cap is gone — going HAM (ults/AoE first)!")
        ham_priority: tuple[tuple[str, ...], ...] = (
            ("escalin_ult",),
            ("enjin_ult",),           # ults up front, right behind Escalin's
            ("escalin_aoe",),
            ("enjin_aoe",),
            (self.THONAR_DRAIN,),     # spare drain = AoE, hits both dogs
            ("escalin_st",),          # death damage — best single target
            ("enjin_st",),
        )
        for templates in ham_priority:
            ids = self._matching_card_ids(hand_of_cards, templates)
            if ids:
                return ids[-1]

        # Any remaining ultimate (e.g. Nasiens/Thonar) as a last damage option.
        ult_ids = [i for i, c in enumerate(hand_of_cards) if c.card_type == CardTypes.ULTIMATE]
        if ult_ids:
            return ult_ids[-1]
        return None
