import copy

import cv2
import numpy as np
import utilities.vision_images as vio
from utilities.card_data import Card, CardRanks, CardTypes
from utilities.fighting_strategies import (
    IBattleStrategy,
    SmarterBattleStrategy,
    play_stance_card,
)
from utilities.logging_utils import LoggerWrapper
from utilities.utilities import (
    capture_window,
    count_immortality_buffs,
    determine_card_merge,
    find,
    is_amplify_card,
    is_hard_hitting_card,
    is_Thor_card,
)

logger = LoggerWrapper("BirdFloor4FightingStrategies", log_file="bird_floor4_AI.log")


class BirdFloor4BattleStrategy(IBattleStrategy):
    """The logic behind the battle for Floor 4"""

    # Static attribute that keeps track of whether we've broken the phase-2 passive
    # (the "shield"/trigger). Informational + consumed by the phase-3 reset.
    with_shield = False

    # Silver (rank-2) cards that must be played in a single turn to break the
    # phase-2 damage-reduction passive. Missing it by phase-2 turn 2 wipes the team.
    SILVER_TARGET = 3

    # Rank reader confidence bands (see _rank_from_image). Correct star matches at
    # this capture scale often only score ~0.4-0.6, so a fixed 0.7 threshold fails;
    # we pick the best-scoring rank (argmax) and fall back to type for ultimates.
    _RANK_HIGH_CONF = 0.6
    _RANK_LOW_CONF = 0.35

    card_turn = 0

    def _rank_from_image(self, card_image: np.ndarray, card_type: CardTypes) -> CardRanks:
        """Read a card's rank from its star strip via argmax over clean templates.

        The shipped bronze/silver/gold templates no longer match the current emblem
        art, and even freshly-cut templates score only ~0.4-0.6 on correct matches at
        this 57px card scale — so the legacy fixed-0.7 ``determine_card_rank`` returns
        NONE for everything. Here we instead take the highest-scoring rank template:
          * score >= HIGH        -> trust it (also overrides ML card-type misreads)
          * else if type == ULT  -> ULTIMATE (gem icon, no stars)
          * else score >= LOW    -> trust it (weak/occluded but a real star)
          * else                 -> NONE
        """
        if card_image is None:
            return CardRanks.NONE
        templates = (
            (CardRanks.BRONZE, vio.bird_rank_bronze.needle_img),
            (CardRanks.SILVER, vio.bird_rank_silver.needle_img),
            (CardRanks.GOLD, vio.bird_rank_gold.needle_img),
        )
        scores: dict[CardRanks, float] = {}
        for rank, tmpl in templates:
            if tmpl is None or tmpl.shape[0] > card_image.shape[0] or tmpl.shape[1] > card_image.shape[1]:
                scores[rank] = 0.0
            else:
                scores[rank] = float(cv2.matchTemplate(card_image, tmpl, cv2.TM_CCOEFF_NORMED).max())
        best = max(scores, key=scores.get)
        if scores[best] >= self._RANK_HIGH_CONF:
            return best
        if card_type == CardTypes.ULTIMATE:
            return CardRanks.ULTIMATE
        if scores[best] >= self._RANK_LOW_CONF:
            return best
        return CardRanks.NONE

    _SOLID_RANKS = (CardRanks.BRONZE, CardRanks.SILVER, CardRanks.GOLD)

    def _best_rank(self, card: Card) -> CardRanks:
        """Trust the main rank read (bronze/silver/gold) when it found one; it proved steadier than the
        star reader, which flipped silvers to bronzes between picks and saw golds that weren't there.
        Only when the main read has nothing (NONE / ultimate) do we fall back to the star reader."""
        if card.card_rank in self._SOLID_RANKS:
            return card.card_rank
        return self._rank_from_image(card.card_image, card.card_type)

    def _repair_card_ranks(self, hand_of_cards: list[Card], picked_cards: list[Card]) -> None:
        """Overwrite the (broken) detected ranks with the argmax rank reader, so all
        the silver-hoard logic downstream sees real bronze/silver/gold values."""
        disagreements = []
        for i, c in enumerate(hand_of_cards):
            # Empty / disabled slots have no stars: reading their (blank) image gives random
            # ranks (we saw phantom 'G'/'S' on GROUND slots), which skews the silver count.
            if c.card_type in (CardTypes.GROUND, CardTypes.NONE):
                c.card_rank = CardRanks.NONE
                continue
            original = c.card_rank
            c.card_rank = self._best_rank(c)
            if original in self._SOLID_RANKS and self._rank_from_image(c.card_image, c.card_type) != original:
                disagreements.append(i)
        for c in picked_cards:
            if c.card_image is not None:
                c.card_rank = self._best_rank(c)
        if disagreements:
            # The star reader alone flipped silvers to bronzes (and back) between picks: the game's own
            # rank read is kept for these cards
            print("[BirdF4][ranks] star reader disagreed at idx", disagreements, "- kept the main rank read")
        # Compact per-pick rank trace, so we can see if silvers (S) flicker out
        # between picks (reader instability) vs genuinely leave the hand.
        sym = {
            CardRanks.BRONZE: "b", CardRanks.SILVER: "S", CardRanks.GOLD: "G",
            CardRanks.ULTIMATE: "u", CardRanks.NONE: ".",
        }
        print("[BirdF4][ranks] hand:", " ".join(sym.get(c.card_rank, "?") for c in hand_of_cards))

    def get_next_card_index(
        self, hand_of_cards: list[Card], picked_cards: list[Card], phase: int, card_turn: int, **kwargs
    ) -> int:
        """Extract the indices based on the list of cards and the current bird phase"""

        # Update the current card turn
        BirdFloor4BattleStrategy.card_turn = card_turn

        # Repair ranks first — the rest of the strategy is built on card_rank.
        self._repair_card_ranks(hand_of_cards, picked_cards)

        if phase == 1:
            card_index = self.get_next_card_index_phase1(hand_of_cards, picked_cards)
        elif phase == 2:
            card_index = self.get_next_card_index_phase2(hand_of_cards, picked_cards)
        elif phase == 3:
            card_index = self.get_next_card_index_phase3(hand_of_cards, picked_cards)
        elif phase == 4:
            card_index = self.get_next_card_index_phase4(hand_of_cards, picked_cards)

        return card_index

    def get_next_card_index_phase1(self, hand_of_cards: list[Card], picked_cards: list[Card]) -> int:
        """Phase 1: progress the fight while HOARDING silver cards for the phase-2 gimmick.

        Phase 2 requires playing 3 silver (rank-2) cards in a single turn to break the
        bird's damage-reduction passive; missing it by phase-2 turn 2 triggers a team-wipe
        AoE. So in phase 1 we never *spend* silvers — we actively merge bronze pairs into
        silvers (free moves), and we avoid accidental silver+silver (gold) merges that
        would shrink the stockpile.
        """
        card_types = np.array([card.card_type.value for card in hand_of_cards])
        card_ranks = np.array([card.card_rank.value for card in hand_of_cards])
        picked_card_types = np.array([card.card_type.value for card in picked_cards])
        silver_ids = self._playable_silver_ids(hand_of_cards, card_ranks)
        num_silver = len(silver_ids)

        # Every fight starts in phase 1: clear any stale trigger flag from a previous run.
        BirdFloor4BattleStrategy.with_shield = False

        screenshot, _ = capture_window()
        print(f"[BirdF4][P1 t{IBattleStrategy.phase_turn}] silver hoard: {num_silver}/{self.SILVER_TARGET}")

        # 1) SAFETY — cure the block-skill debuff (Meli's AOE, then a recovery)
        if find(vio.block_skill_debuf, screenshot):
            print("Block-skill debuff — cleansing!")
            if not any(find(vio.meli_aoe, card.card_image) for card in picked_cards):
                meli_aoe_ids = [i for i, card in enumerate(hand_of_cards) if find(vio.meli_aoe, card.card_image)]
                if len(meli_aoe_ids):
                    print("Playing Meli's AOE")
                    return int(sorted(meli_aoe_ids, key=lambda idx: card_ranks[idx])[0])
            recovery_ids = np.where(card_types == CardTypes.RECOVERY.value)[0]
            if len(recovery_ids) and not any(v == CardTypes.RECOVERY.value for v in picked_card_types):
                print("Playing recovery at index", recovery_ids[-1])
                return int(sorted(recovery_ids, key=lambda idx: card_ranks[idx])[0])

        # 2) SAFETY — enable a stance if none is up (non-silver, to conserve the hoard)
        stance_ids = np.where((card_types == CardTypes.STANCE.value) & (card_ranks != CardRanks.SILVER.value))[0]
        if (
            len(stance_ids)
            and not any(v == CardTypes.STANCE.value for v in picked_card_types)
            and not find(vio.stance_active, screenshot, threshold=0.5)
        ):
            print("We don't have a stance up, we need to enable it!")
            return int(stance_ids[-1])

        # 3) HOARD — build the silver stockpile up to target via bronze merges
        if num_silver < self.SILVER_TARGET:
            # 3a) A free move that merges two bronzes into a silver
            if (move := self._make_silver_merge(hand_of_cards)) is not None:
                print("Hoarding: merging two bronzes into a silver (free move).")
                return move
            # 3b) Play a throwaway whose bronze neighbours then merge into a silver
            for i in range(1, len(hand_of_cards) - 1):
                if (
                    hand_of_cards[i].card_rank != CardRanks.SILVER
                    and determine_card_merge(hand_of_cards[i - 1], hand_of_cards[i + 1])
                    and hand_of_cards[i - 1].card_rank == CardRanks.BRONZE
                    and hand_of_cards[i + 1].card_rank == CardRanks.BRONZE
                    and self._throwaway_makes_clean_silver(hand_of_cards, i)
                ):
                    print("Hoarding: playing a throwaway to merge its bronze neighbours into a silver.")
                    return i

        # 4) FILL — play a damage card for the remaining slot, conserving silvers
        # Ultimates are saved for the phase-2 vulnerable window; only used if nothing else is playable.
        return self._pick_filler_saving_ults(hand_of_cards, card_ranks)

    def _with_shield_phase2(self, hand_of_cards: list[Card]):
        """What to do if we have a shield? GO HAM"""
        card_ranks = [card.card_rank.value for card in hand_of_cards]

        print("We have a shield, GOING HAM ON THE BIRD!")
        # First pick ultimates, to save amplify cards for phase 3 if we can
        ult_ids = [i for i, card in enumerate(hand_of_cards) if card.card_type == CardTypes.ULTIMATE]
        if len(ult_ids):
            return ult_ids[-1]

        # First try to pick a hard-hitting card
        ham_card_ids = [i for i, card in enumerate(hand_of_cards) if is_hard_hitting_card(card)]
        # Use bronze cards first
        ham_card_ids = sorted(ham_card_ids, key=lambda idx: card_ranks[idx], reverse=True)
        return ham_card_ids[-1] if len(ham_card_ids) else None

    def get_next_card_index_phase2(self, hand_of_cards: list[Card], picked_cards: list[Card]) -> int:
        """Phase 2: hoard (turn 1), break the passive with 3 silvers (turn 2), then unload.

        The bird keeps a heavy damage-reduction passive until we play 3 silver cards in a
        single turn. If that isn't done by phase-2 turn 2, the bird unleashes a team-wipe
        AoE. The reduction only drops the turn AFTER the 3 silvers land, so on the trigger
        turn we play exactly 3 silvers and waste nothing else — real DPS is saved for the
        vulnerable window (turn 3+). The whole thing keys off the reliable phase_turn
        counter (1 = first phase-2 turn, 2 = second, ...).
        """
        card_types = np.array([card.card_type.value for card in hand_of_cards])
        card_ranks = np.array([card.card_rank.value for card in hand_of_cards])
        picked_card_types = np.array([card.card_type.value for card in picked_cards])
        silver_ids = self._playable_silver_ids(hand_of_cards, card_ranks)
        num_silver = len(silver_ids)
        silvers_played = sum(1 for c in picked_cards if c.card_rank == CardRanks.SILVER)
        phase_turn = IBattleStrategy.phase_turn

        print(
            f"[BirdF4][P2 t{phase_turn}] silver hoard: {num_silver}, "
            f"silvers played this turn: {silvers_played}, triggered={BirdFloor4BattleStrategy.with_shield}"
        )

        # SAFETY — re-enable a fully-disabled hand via a recovery card
        if (
            any(v == CardTypes.DISABLED.value for v in card_types)
            and len(recovery_ids := np.where(card_types == CardTypes.RECOVERY.value)[0]) > 0
        ):
            print("We're fully disabled but re-enabling cards")
            for i in range(len(hand_of_cards)):
                if card_types[i] == CardTypes.DISABLED.value:
                    hand_of_cards[i].card_type = CardTypes.ATTACK
            return int(recovery_ids[-1])

        # ── POST-TRIGGER (turn 3+): passive is down for ~2 turns — GO HAM ──
        if phase_turn >= 3:
            BirdFloor4BattleStrategy.with_shield = True
            if (idx := self._with_shield_phase2(hand_of_cards)) is not None:
                return idx

        # ── TRIGGER TURN (turn 2): land exactly SILVER_TARGET silvers ──────
        elif phase_turn == 2:
            if silvers_played < self.SILVER_TARGET:
                need = self.SILVER_TARGET - silvers_played
                if num_silver >= need:
                    print(f"Trigger turn: playing silver {silvers_played + 1}/{self.SILVER_TARGET}.")
                    return self._pick_silver_to_play(hand_of_cards, card_ranks, silver_ids)
                # Not enough silvers in hand — forge another from bronzes (free move)
                if (move := self._make_silver_merge(hand_of_cards)) is not None:
                    print("Trigger turn: forging another silver from bronzes (free move).")
                    return move
                if num_silver > 0:
                    print("Trigger turn: short on silvers — playing what we have (gimmick at risk!).")
                    return self._pick_silver_to_play(hand_of_cards, card_ranks, silver_ids)
                print("Trigger turn: NO silvers available — the gimmick will fail this run.")
            else:
                # 3 silvers down: the passive breaks next turn. Don't waste DPS now.
                BirdFloor4BattleStrategy.with_shield = True
                print("Trigger met — playing a cheap filler, saving DPS for the vulnerable turn.")
                if (idx := self._pick_cheap_filler(hand_of_cards, card_ranks)) is not None:
                    return idx

        # ── PRE-TRIGGER (turn 1): keep hoarding, never trigger early ───────
        else:
            if num_silver < self.SILVER_TARGET and (move := self._make_silver_merge(hand_of_cards)) is not None:
                print("P2 turn 1: hoarding — merging bronzes into a silver (free move).")
                return move
            if (idx := self._pick_filler_saving_ults(hand_of_cards, card_ranks)) is not None:
                return idx

        # ── DEFAULT — conserve silvers unless we're in the vulnerable window ──
        # A manual merge that does NOT consume a silver (so it can't create a gold)
        for i in range(1, len(hand_of_cards) - 1):
            if (
                determine_card_merge(hand_of_cards[i - 1], hand_of_cards[i + 1])
                and card_ranks[i - 1] != CardRanks.SILVER.value
            ):
                print("Default: manual non-silver merge on index", i)
                return i

        if (stance_idx := play_stance_card(card_types, picked_card_types)) is not None:
            return stance_idx

        if phase_turn >= 3:
            idx = self._pick_nonsilver_filler(hand_of_cards, card_ranks, allow_ultimates=True, allow_silver=True)
        else:
            idx = self._pick_filler_saving_ults(hand_of_cards, card_ranks)
        print("Default phase-2 fallback ->", idx)
        return idx if idx is not None else -1

    # ── Silver-hoard helpers ───────────────────────────────────────────────────

    _EMPTY = (CardTypes.NONE, CardTypes.GROUND)

    @classmethod
    def _same_unit(cls, card_a: Card, card_b: Card) -> bool:
        """True if both cards belong to the same unit (they'd merge if they had the same rank)."""
        if card_a is None or card_b is None or card_a.card_type in cls._EMPTY or card_b.card_type in cls._EMPTY:
            return False
        a, b = copy.copy(card_a), copy.copy(card_b)
        a.card_rank = b.card_rank = CardRanks.BRONZE
        return bool(determine_card_merge(a, b))

    @classmethod
    def _nearest(cls, hand_of_cards: list[Card], idx: int, step: int, skip=()) -> int | None:
        """Index of the nearest real card from ``idx`` in direction ``step``, skipping empty slots and ``skip``."""
        i = idx + step
        while 0 <= i < len(hand_of_cards):
            if i not in skip and hand_of_cards[i].card_type not in cls._EMPTY:
                return i
            i += step
        return None

    @classmethod
    def _new_silver_chains(cls, hand_of_cards: list[Card], unit_card: Card, neighbours) -> bool:
        """True if a freshly made silver of ``unit_card``'s unit would sit next to a silver of the same unit,
        which the game then auto-merges into a gold (losing 2 silvers from the hoard)."""
        for n in neighbours:
            if n is None:
                continue
            other = hand_of_cards[n]
            if other.card_rank == CardRanks.SILVER and cls._same_unit(unit_card, other):
                return True
        return False

    def _throwaway_makes_clean_silver(self, hand_of_cards: list[Card], i: int) -> bool:
        """Playing card ``i`` merges bronzes ``i-1`` and ``i+1`` into a silver: make sure it won't chain into a gold."""
        left = self._nearest(hand_of_cards, i - 1, -1)
        right = self._nearest(hand_of_cards, i + 1, +1)
        return not self._new_silver_chains(hand_of_cards, hand_of_cards[i - 1], (left, right))


    @staticmethod
    def _playable_silver_ids(hand_of_cards: list[Card], card_ranks: np.ndarray) -> np.ndarray:
        """Indices of silver cards that can actually be played (not empty slots)."""
        bad = (CardTypes.GROUND, CardTypes.NONE)
        return np.array(
            [i for i in range(len(hand_of_cards))
             if card_ranks[i] == CardRanks.SILVER.value and hand_of_cards[i].card_type not in bad],
            dtype=int,
        )

    def _pick_nonsilver_filler(
        self, hand_of_cards: list[Card], card_ranks: np.ndarray, allow_ultimates=True, allow_silver=False
    ):
        """Rightmost playable card that preserves the silver hoard.

        Skips GROUND/NONE/DISABLED/RECOVERY and Meli AOE, skips silver cards (unless
        ``allow_silver``), and skips any play that would gold-merge two silvers. Prefers a
        'lonely' bronze (not half of a mergeable bronze pair) so pairs stay available to
        merge into silvers later. Returns an index, or a safe shuffle move if only
        silvers/unplayable cards remain.
        """
        n = len(hand_of_cards)
        bronze_partner = self._bronze_merge_partner_mask(hand_of_cards, card_ranks)
        rightmost_eligible = None
        for idx in range(n - 1, -1, -1):
            c = hand_of_cards[idx]
            if c.card_type in (CardTypes.GROUND, CardTypes.NONE, CardTypes.DISABLED, CardTypes.RECOVERY):
                continue
            if find(vio.meli_aoe, c.card_image):
                continue
            if not allow_silver and card_ranks[idx] == CardRanks.SILVER.value:
                continue
            if not allow_ultimates and c.card_type == CardTypes.ULTIMATE:
                continue
            if self._play_makes_gold(hand_of_cards, idx):
                continue
            if rightmost_eligible is None:
                rightmost_eligible = idx
            if not bronze_partner[idx]:
                return idx
        if rightmost_eligible is not None:
            return rightmost_eligible
        # Only silvers / unplayable left: shuffle without making a gold merge
        return self._safe_shuffle_move(hand_of_cards, card_ranks)

    def _pick_filler_saving_ults(self, hand_of_cards: list[Card], card_ranks: np.ndarray):
        """Non-silver filler that does NOT spend an ultimate (kept for the vulnerable phase-2 turns).
        Only if nothing else is playable does it fall back to allowing an ultimate."""
        idx = self._pick_nonsilver_filler(hand_of_cards, card_ranks, allow_ultimates=False)
        if isinstance(idx, int) or idx is None:
            return idx
        # Only a shuffle move was possible without an ultimate: allow an ultimate if there is one to play
        with_ult = self._pick_nonsilver_filler(hand_of_cards, card_ranks, allow_ultimates=True)
        return with_ult if isinstance(with_ult, int) else idx

    def _pick_cheap_filler(self, hand_of_cards: list[Card], card_ranks: np.ndarray):
        """Lowest-value play for the trigger turn's leftover slot: avoid ultimates,
        HAM/amplify cards, silvers and gold merges so strong cards are saved for the
        vulnerable turn. Falls back to the regular filler if nothing 'cheap' exists."""
        candidates = []
        for idx, c in enumerate(hand_of_cards):
            if c.card_type in (CardTypes.GROUND, CardTypes.NONE, CardTypes.DISABLED, CardTypes.ULTIMATE):
                continue
            if card_ranks[idx] == CardRanks.SILVER.value:
                continue
            if find(vio.meli_aoe, c.card_image) or is_hard_hitting_card(c) or is_amplify_card(c):
                continue
            if self._play_makes_gold(hand_of_cards, idx):
                continue
            candidates.append(idx)
        if candidates:
            return int(min(candidates, key=lambda i: card_ranks[i]))
        # Nothing cheap to spend — fall back to the regular filler (guarantees a play), still saving ultimates
        return self._pick_filler_saving_ults(hand_of_cards, card_ranks)

    def _pick_silver_to_play(self, hand_of_cards: list[Card], card_ranks: np.ndarray, silver_ids) -> int:
        """Choose a silver to play on the trigger turn, preferring one whose removal won't
        gold-merge two neighbouring silvers (which would shrink the count we still need)."""
        safe = [int(i) for i in silver_ids if not self._play_makes_gold(hand_of_cards, int(i))]
        return int((safe or [int(i) for i in silver_ids])[-1])

    @staticmethod
    def _play_makes_gold(hand_of_cards: list[Card], idx: int) -> bool:
        """True if playing card ``idx`` makes its neighbours merge two silvers into a gold."""
        n = len(hand_of_cards)
        empty = (CardTypes.NONE, CardTypes.GROUND)
        # Look past empty slots: the cards on either side of a gap still end up next to each other
        left = idx - 1
        while left >= 0 and hand_of_cards[left].card_type in empty:
            left -= 1
        right = idx + 1
        while right < n and hand_of_cards[right].card_type in empty:
            right += 1
        return bool(
            left >= 0
            and right < n
            and hand_of_cards[left].card_rank == CardRanks.SILVER
            and determine_card_merge(hand_of_cards[left], hand_of_cards[right])
        )

    def _safe_shuffle_move(self, hand_of_cards: list[Card], card_ranks: np.ndarray):
        """Only silvers / unplayable cards are left but a slot must be used.

        1) If we hold more silvers than the gimmick needs, play a spare one (that doesn't gold-merge its neighbours).
        2) Otherwise move a card somewhere it can't make two silvers meet: a move closes the gap it leaves AND
           puts the card next to two new neighbours, and either can auto-merge two silvers into a gold
           (that's how we lost 2 silvers from a 4-silver hoard before).
        """
        silver_ids = self._playable_silver_ids(hand_of_cards, card_ranks)
        if len(silver_ids) > self.SILVER_TARGET:
            spare = [int(i) for i in silver_ids if not self._play_makes_gold(hand_of_cards, int(i))]
            if spare:
                print(f"Hand is all silvers ({len(silver_ids)} > {self.SILVER_TARGET}): playing a spare one.")
                return spare[-1]

        real = [i for i, c in enumerate(hand_of_cards) if c.card_type not in self._EMPTY]

        def silver_pair(a, b):
            return (
                a is not None
                and b is not None
                and hand_of_cards[a].card_rank == CardRanks.SILVER
                and determine_card_merge(hand_of_cards[a], hand_of_cards[b])
            )

        for origin in reversed(real):
            for target in reversed(real):
                if target == origin:
                    continue
                order = [i for i in real if i != origin]
                order.insert(order.index(target), origin)
                pos = order.index(origin)
                # Gap left behind by the origin card
                old_pos = real.index(origin)
                gap = (real[old_pos - 1] if old_pos > 0 else None, real[old_pos + 1] if old_pos + 1 < len(real) else None)
                # New neighbours of the moved card
                left = order[pos - 1] if pos > 0 else None
                right = order[pos + 1] if pos + 1 < len(order) else None
                if silver_pair(*gap) or silver_pair(left, origin) or silver_pair(origin, right):
                    continue
                print(f"Moving card {origin} to {target}: no silvers will merge.")
                return [origin - len(hand_of_cards), target - len(hand_of_cards)]

        print("No safe move found, moving the rightmost card anyway.")
        return [-1, -2]

    def get_next_card_index_phase3(self, hand_of_cards: list[Card], picked_cards: list[Card]) -> int:
        """The logic for phase3. We need to use as many attack cards as possible.
        NOTE: For these phase, we need to distinguis between Thor/amplify cards and the rest. Using simple template matching
        """

        # The first thing of all, remove the shield from floor 2, in case it comes from a previous run!
        if BirdFloor4BattleStrategy.with_shield:
            logger.info("We have a shield ON from a previous run, disabling it!")
            BirdFloor4BattleStrategy.with_shield = False

        # Extract the card types and ranks, and reverse the list to give higher priority to rightmost cards (to maximize card rotation)
        card_types = np.array([card.card_type.value for card in hand_of_cards])
        picked_card_types = np.array([card.card_type.value for card in picked_cards])

        # First of all, we may need to cure the block skill effect!
        screenshot, _ = capture_window()
        if find(vio.block_skill_debuf, screenshot, threshold=0.6):
            # We need to use Meli's AOE and Megelda's recovery!
            print("We have a block-skill debuff, we need to cleanse!")

            # RECOVERY CARDS
            recovery_ids = np.where(card_types == CardTypes.RECOVERY.value)[0]
            if len(recovery_ids) and not any(v == CardTypes.RECOVERY.value for v in picked_card_types):
                print("Playing recovery at index", recovery_ids[-1])
                return recovery_ids[-1]

            # Play Meli's AOE card if we don't have a cleanse, AND if we haven't played a Meli AOE yet
            elif not any(v == CardTypes.RECOVERY.value for v in picked_card_types) and not any(
                find(vio.meli_aoe, card.card_image) for card in picked_cards
            ):
                for i, card in enumerate(hand_of_cards):
                    if find(vio.meli_aoe, card.card_image):
                        print("Playing Meli's AOE at index", i)
                        return i

        # STANCE CARDS -- First, since they get disabled immediately!
        if (stance_idx := play_stance_card(card_types, picked_card_types)) is not None:
            return stance_idx

        # AMPLIFY CARDS -- Use them if the bird still has immortality buffs
        if (amplify_id := self._pick_amplify_cards(screenshot, hand_of_cards, picked_cards)) not in [-1, None]:
            print("Picking amplify card at ID:", amplify_id)
            return amplify_id
        elif amplify_id == -1:
            # We need to pick an attack card, since we don't have immortalities left!
            attack_ids = np.where(card_types == CardTypes.ATTACK.value)[0]
            if len(attack_ids):
                return attack_ids[-1]

        # CARD MERGE -- If there's a card that generates a merge, pick it!
        for i in range(1, len(hand_of_cards) - 1):
            if determine_card_merge(hand_of_cards[i - 1], hand_of_cards[i + 1]) and not find(
                vio.meli_ult, hand_of_cards[i].card_image
            ):
                print(f"Index {i} generates a merge, picking it")
                return i

        # RECOVERY CARDS
        recovery_ids = np.where(card_types == CardTypes.RECOVERY.value)[0]
        if len(recovery_ids) and not any(v == CardTypes.RECOVERY.value for v in picked_card_types):
            return recovery_ids[-1]

        # ATTACK CARDS
        attack_ids = np.where(card_types == CardTypes.ATTACK.value)[0]
        if len(attack_ids):
            return attack_ids[-1]

        # ULTIMATE CARDS, but DON'T use Meli's ultimate!
        ult_ids = [
            i for i, card in enumerate(hand_of_cards)
            if card_types[i] == CardTypes.ULTIMATE.value and not find(vio.meli_ult, card.card_image)
        ]
        if len(ult_ids):
            return ult_ids[-1]

        # If everything is DISABLED, GROUND or NONE except one card, play it (even if it's Meli's ult)
        not_disabled_ids = [
            i for i, card in enumerate(hand_of_cards)
            if card.card_type not in [CardTypes.NONE, CardTypes.DISABLED, CardTypes.GROUND]
        ]
        if len(not_disabled_ids) == 1:
            print("We ONLY have one card available! Playing it even if it's Meli's ultimate")
            return not_disabled_ids[-1]

        # Default to the rightmost index, as long as it's not a Meli ult!
        default_idx = -1
        while find(vio.meli_ult, hand_of_cards[default_idx].card_image):
            print("We have to skip Meli's ultimate here!")
            default_idx -= 1
        return default_idx

    def get_next_card_index_phase4(self, hand_of_cards: list[Card], picked_cards: list[Card]) -> int:
        """The logic for phase 1... use the existing smarter strategy"""

        # Extract card types and picked card types
        card_types = np.array([card.card_type.value for card in hand_of_cards])
        card_ranks = np.array([card.card_rank.value for card in hand_of_cards])
        picked_card_types = np.array([card.card_type.value for card in picked_cards])

        # # If we don't have Meli's ult ready, play/move a card if we can generate a Meli merge
        # if BirFloor4BattleStrategy.card_turn == 0 and not np.any(
        #     [find(vio.meli_ult, card.card_image, threshold=0.6) for card in hand_of_cards]
        # ):
        #     print("We don't have Meli's ult, let's force merging a Meli card")
        #     meli_cards = np.where([is_Meli_card(card) for card in hand_of_cards])[0]
        #     # Try to make a merge
        #     for idx_i, i in enumerate(meli_cards[:-1]):
        #         for j in meli_cards[idx_i + 1 :]:
        #             if determine_card_merge(hand_of_cards[i], hand_of_cards[j]):
        #                 return [i, j]

        #         # # If we're here, means we couldn't make a Meli merge. Just play a Meli card
        #         # if len(meli_cards):
        #         #     return meli_cards[0]

        # STANCE
        if (stance_idx := play_stance_card(card_types, picked_card_types, card_ranks=card_ranks)) is not None:
            return stance_idx

        # We may need to ULT WITH MELI here, first thing to do after the stance
        screenshot, _ = capture_window()
        if find(vio.evasion, screenshot, threshold=0.7):
            print("The bird has an evasion! Can we use Meli's ultimate?")
            for i in range(len(hand_of_cards)):
                if find(vio.meli_ult, hand_of_cards[i].card_image, threshold=0.6):
                    return i

            # Now, if we DON'T HAVE meli's ult, we should NOT play HAM cards
            if not any(find(vio.meli_ult, card.card_image) for card in picked_cards):
                print("We cannot remove evasion, playing non-HAM cards...")
                # RECOVERY: Play as many as we have!
                if len(recovery_ids := np.where(card_types == CardTypes.RECOVERY.value)[0]):
                    return recovery_ids[-1]

                # All Meli's AOE first
                if len(meli_aoes := [i for i, card in enumerate(hand_of_cards) if find(vio.meli_aoe, card.card_image)]):
                    return meli_aoes[-1]

                # ULTS
                elif len(ult_ids := np.where(card_types == CardTypes.ULTIMATE.value)[0]):
                    return ult_ids[-1]

                # Regular non-HAM cards:
                elif len(
                    non_ham_ids := [
                        i for i, card in enumerate(hand_of_cards)
                        if not is_hard_hitting_card(card) and card.card_type not in [CardTypes.GROUND, CardTypes.NONE]
                    ]
                ):
                    return non_ham_ids[-1]

        # RECOVERY
        if len(recovery_ids := np.where(card_types == CardTypes.RECOVERY.value)[0]) and not any(
            card.card_type == CardTypes.RECOVERY for card in picked_cards
        ):
            return recovery_ids[-1]

        # Go HAM on the fricking bird
        if len(ham_card_ids := [i for i, card in enumerate(hand_of_cards) if is_hard_hitting_card(card)]):
            # print(f"These HAM cards: {ham_card_ids}")
            print("Picking HAM index:", self._pick_HAM_cards(hand_of_cards, ham_card_ids))
            return self._pick_HAM_cards(hand_of_cards, ham_card_ids)

        # If we don't have hard-hitting cards, run the default strategy
        next_idx = SmarterBattleStrategy.get_next_card_index(hand_of_cards, picked_cards)
        if find(vio.meli_ult, hand_of_cards[next_idx].card_image):
            # Disable the meli ult for this round
            print("We CANNOT use Meli's ultimate now!")
            hand_of_cards[next_idx].card_type = CardTypes.DISABLED
            next_idx = SmarterBattleStrategy.get_next_card_index(hand_of_cards, picked_cards)

        return next_idx

    def _pick_HAM_cards(self, hand_of_cards: list[Card], ham_card_ids: list[int]) -> int | None:
        """Pick HAM cards to play. Ensure that a thunderstorm Thor card is picked last, if possible"""
        thor_thunder_ids = [i for i, card in enumerate(hand_of_cards) if find(vio.thor_thunderstorm, card.card_image)]
        thor_ids = [
            i for i, card in enumerate(hand_of_cards)
            if is_Thor_card(card) and not find(vio.thor_thunderstorm, card.card_image)
        ]
        # print("These THOR IDs:", thor_ids)

        # Re-order the thor IDs by combining the two and setting the thunderstorm cards last
        thor_ids = thor_thunder_ids + thor_ids

        thor_set = set(thor_ids)
        non_thor_ham_ids = [x for x in ham_card_ids if x not in thor_set]
        # Re-order the array of HAM IDs, with the thor_ids in the last position
        ham_card_ids = thor_ids[:1] + non_thor_ham_ids + thor_ids[1:]
        return (
            thor_ids[0]  # So we use the thunderstorm if we have it
            if len(thor_ids) and BirdFloor4BattleStrategy.card_turn == 3
            else ham_card_ids[-1]
        )

    def _pick_amplify_cards(
        self, screenshot: np.ndarray, hand_of_cards: list[Card], picked_cards: list[Card]
    ) -> int | None:
        """Pick an amplify/Thor/powerstrike card if necessary"""
        num_immortalities = count_immortality_buffs(screenshot)
        picked_amplify_cards = sum(is_amplify_card(card) for card in picked_cards)
        print("These many immortalities:", num_immortalities - picked_amplify_cards)
        if num_immortalities - picked_amplify_cards > 0 and len(
            amplify_ids := [i for i, card in enumerate(hand_of_cards) if is_amplify_card(card)]
        ):
            print("Amplify IDs:", amplify_ids)
            return amplify_ids[-1]
        elif num_immortalities - picked_amplify_cards <= 0:
            print("No need to select more amplify cards!")
            return -1

        return None

    @staticmethod
    def _bronze_merge_partner_mask(hand_of_cards: list[Card], card_ranks: np.ndarray) -> np.ndarray:
        """True at index i if hand_of_cards[i] is bronze and merges with another bronze (pairwise, O(b²))."""
        n = len(hand_of_cards)
        has_partner = np.zeros(n, dtype=bool)
        bronze_ix = np.flatnonzero(card_ranks == CardRanks.BRONZE.value)
        for ii in range(len(bronze_ix)):
            ia = int(bronze_ix[ii])
            for jj in range(ii + 1, len(bronze_ix)):
                ja = int(bronze_ix[jj])
                if determine_card_merge(hand_of_cards[ia], hand_of_cards[ja]):
                    has_partner[ia] = True
                    has_partner[ja] = True
        return has_partner

    def _make_silver_merge(self, hand_of_cards: list[Card]):
        """See if we can make a silver merge (a free move), without the new silver chaining into a gold"""
        for i, card in enumerate(hand_of_cards):
            for j in range(i + 2, len(hand_of_cards)):
                if (
                    card.card_rank == CardRanks.BRONZE
                    and determine_card_merge(card, hand_of_cards[j])
                    and (
                        # If `card` at `i` would merge with `i+2`, only move the card if `i+1` is SILVER,
                        # because we wouldn't automatically play it
                        j != i + 2
                        or hand_of_cards[i + 1].card_rank == CardRanks.SILVER
                    )
                ):
                    # The new silver sits where card `j` was: check its neighbours (card `i` has left the hand)
                    left = self._nearest(hand_of_cards, j, -1, skip={i})
                    right = self._nearest(hand_of_cards, j, +1, skip={i})
                    if self._new_silver_chains(hand_of_cards, card, (left, right)):
                        continue
                    # Taking card `i` out closes its gap: don't let two silvers meet there either
                    gap_left = self._nearest(hand_of_cards, i, -1)
                    gap_right = self._nearest(hand_of_cards, i, +1, skip={j})
                    if (
                        gap_left is not None
                        and gap_right is not None
                        and gap_right != j
                        and hand_of_cards[gap_left].card_rank == CardRanks.SILVER
                        and determine_card_merge(hand_of_cards[gap_left], hand_of_cards[gap_right])
                    ):
                        continue
                    return [i, j]
        return None
