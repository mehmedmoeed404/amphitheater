import random
import time

import pygame

from src.ai.base_agent import BaseAgent
from src.ai.combat_model import (
    ATTACK, BACK, BLOCK, FORWARD, JUMP, WAIT, CombatModel,
)
from src.ai.minimax import best_action
from src.entities.intent import Intent
from src.settings import GOLD, WHITE


def fighter_to_model(f):
    """Snapshot of a real Fighter as a model fighter tuple."""
    swing_in_flight = f.attack_timer >= 4 and not f.attack_hit
    stun = float(f.hurt_timer)
    if not f.on_ground:
        stun = max(stun, 15.0)               # airborne = can't act until it lands
    return (
        float(f.rect.centerx), float(f.health), float(f.attack_cooldown),
        stun, bool(f.blocking), bool(swing_in_flight),
    )


class MinimaxAgent(BaseAgent):
    """Level 3: look ahead `depth` plies with minimax + alpha-beta pruning.

    Every `decide_every` frames it snapshots the fight into the abstract model
    (combat_model.py), searches, and holds the chosen action until the next
    search. The human is assumed to always reply with the move that is worst
    for the AI - that is what makes it hard to trick.
    """

    label = "MINIMAX + ALPHA-BETA"

    def __init__(self, depth=6, decide_every=5, use_alpha_beta=True,
                 mistake_rate=0.05, impatience=180):
        self.depth = depth
        self.decide_every = decide_every
        self.use_alpha_beta = use_alpha_beta
        self.mistake_rate = mistake_rate      # chance of a random move (keeps it beatable)
        self.impatience = impatience          # stand-off frames before it forces the issue

        self.timer = 0
        self._hurdles = ()
        self.action = WAIT
        self.value = 0.0
        self.stats = None
        self.think_ms = 0.0
        self.impatient = False
        self.hurdle_count = 0
        self._air_dir = 0                 # keep steering while airborne after a jump
        self.idle_frames = 0              # frames since anyone took a real (unblocked) hit
        self._last_hp = None
        self._font = None

    def toggle_mode(self):
        """F3 in-game: switch between alpha-beta and plain minimax. Same decisions,
        very different node counts - handy for the demo."""
        self.use_alpha_beta = not self.use_alpha_beta
        self.timer = 0

    def decide(self, me, opponent, hurdles=None):
        self._hurdles = tuple(
            (r.left, r.right) for r in (hurdles.solids() if hurdles else [])
        )

        # "progress" = somebody took an unblocked hit (>= 5 damage in one frame).
        # Chip damage from blocked hits does NOT count, so blocking forever
        # can't stall the fight.
        hp = (me.health, opponent.health)
        if self._last_hp and (self._last_hp[0] - hp[0] >= 5 or self._last_hp[1] - hp[1] >= 5):
            self.idle_frames = 0
        else:
            self.idle_frames += 1
        self._last_hp = hp

        self.timer -= 1
        if self.timer <= 0:
            self._think(me, opponent)
            self.timer = self.decide_every

        if me.on_ground:
            if self.action != JUMP:
                self._air_dir = 0
        elif self._air_dir:
            # mid-jump: keep flying toward the other side of the hurdle
            return Intent(move=self._air_dir)

        intent = self._to_intent(self.action, me, opponent)
        if self.action == JUMP:
            self._air_dir = intent.move
        return intent

    def _think(self, me, opponent):
        self.hurdle_count = len(self._hurdles)
        model = CombatModel(
            speeds=(me.speed, opponent.speed),
            damages=(me.damage, opponent.damage),
            hurdles=self._hurdles,
        )
        state = (fighter_to_model(me), fighter_to_model(opponent))

        started = time.perf_counter()
        action, value, stats = best_action(model, state, self.depth, self.use_alpha_beta)
        self.think_ms = (time.perf_counter() - started) * 1000

        legal = model.actions(state, 0)

        if random.random() < self.mistake_rate:
            action = random.choice(legal)

        # stand-off breaker: no real hit for a while -> stop being clever, press on
        self.impatient = self.idle_frames > self.impatience
        if self.impatient:
            if ATTACK in legal:
                action = ATTACK
            elif FORWARD in legal:
                action = FORWARD
            elif JUMP in legal:
                action = JUMP

        self.action, self.value, self.stats = action, value, stats

    @staticmethod
    def _to_intent(action, me, opponent):
        intent = Intent()
        toward = 1 if opponent.rect.centerx > me.rect.centerx else -1

        if action == FORWARD:
            intent.move = toward
        elif action == JUMP:
            intent.move = toward
            intent.jump = True
        elif action == BACK:
            intent.move = -toward
        elif action == ATTACK:
            intent.attack = True
        elif action == BLOCK:
            intent.block = True

        return intent

    def debug_draw(self, surface):
        if self._font is None:
            self._font = pygame.font.Font(None, 20)

        stats = self.stats
        mode = "ALPHA-BETA" if self.use_alpha_beta else "PLAIN MINIMAX"

        lines = [
            (f"{mode}   depth {self.depth} plies", GOLD),
            (f"best move: {self.action}   value {self.value:+.1f}", WHITE),
        ]
        if stats:
            lines.append((f"nodes searched: {stats.nodes}", WHITE))
            lines.append((f"branches pruned: {stats.cutoffs}", WHITE))
        lines.append((f"hurdles seen: {self.hurdle_count}", WHITE))
        lines.append((f"think time: {self.think_ms:.1f} ms"
                      + ("   IMPATIENT" if self.impatient else ""), WHITE))
        lines.append(("F3: toggle alpha-beta / minimax", (140, 120, 110)))

        x, y = 630, 88
        for text, color in lines:
            surface.blit(self._font.render(text, True, color), (x, y))
            y += 16
