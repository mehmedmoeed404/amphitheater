import random

import pygame

from src.ai.astar import AStarNavigator
from src.ai.base_agent import BaseAgent
from src.ai.debug_draw import draw_nav_nodes
from src.ai.steering import should_jump
from src.entities.intent import Intent
from src.settings import GOLD, WHITE, WIDTH

APPROACH, ATTACK, BLOCK, RETREAT, HOLD = "APPROACH", "ATTACK", "BLOCK", "RETREAT", "HOLD"
ACTIONS = (APPROACH, ATTACK, BLOCK, RETREAT, HOLD)


def clamp01(x):
    return max(0.0, min(1.0, x))


class UtilityAStarAgent(BaseAgent):
    """Level 2.

    Two layers:
      * UTILITY layer = WHAT to do. Every frame each action gets a 0..1 score
        from considerations (distance, health, cooldowns, what the player is
        doing) and the best one wins.
      * A* layer = HOW to move for APPROACH / RETREAT. A* finds the cheapest
        route to the goal cell, where cells inside the player's reach cost
        extra while the player is ready to strike.
    """

    label = "A* + UTILITY"

    ENGAGE = 80            # px (centre to centre) where our swing lands
    THREAT = 100           # px where the player's swing lands (their 90 + margin)
    RETREAT_DIST = 170     # how far we back off when kiting
    MIN_COMMIT = 10        # frames before a non-urgent action may change (anti-jitter)

    def __init__(self, block_skill=0.6, replan_every=8, cell_size=40, patience=180):
        self.navigator = AStarNavigator(WIDTH, cell_size)
        self.block_skill = block_skill      # chance we react to a given player swing
        self.replan_every = replan_every
        self.patience = patience            # frames of stand-off before baiting stops

        self.path = []
        self.path_index = 0
        self.replan_timer = 0

        self.current = HOLD
        self.frames_in_action = 0
        self.utilities = {a: 0.0 for a in ACTIONS}

        self.idle_frames = 0
        self._swing_seen = False
        self._will_block = False

        self._font = None

    # ------------------------------------------------------------ utility layer

    def _score(self, me, opp, clear):
        d = abs(opp.rect.centerx - me.rect.centerx)
        my_hp = me.health / me.max_health
        opp_hp = opp.health / opp.max_health

        ready = me.attack_cooldown <= 0 and me.attack_timer == 0 and me.hurt_timer == 0
        opp_ready = opp.attack_cooldown <= 0 and opp.hurt_timer == 0
        opp_swinging = opp.attack_timer >= 4 and not opp.attack_hit
        opp_vulnerable = (
            (opp.attack_timer == 0 and opp.attack_cooldown > 0) or opp.hurt_timer > 0
        )

        back_room = me.rect.left if me.rect.centerx < opp.rect.centerx else WIDTH - me.rect.right
        cornered = back_room < 60

        # one coin flip per player swing: did we "see it coming"?
        if opp.attack_timer > 0 and not self._swing_seen:
            self._swing_seen = True
            self._will_block = random.random() < self.block_skill
        elif opp.attack_timer == 0:
            self._swing_seen = False

        # stand-off timer: resets whenever someone swings or gets hurt
        if me.attack_timer > 0 or opp.attack_timer > 0 or me.hurt_timer > 0 or opp.hurt_timer > 0:
            self.idle_frames = 0
        else:
            self.idle_frames += 1
        patience = clamp01(1 - self.idle_frames / self.patience)

        u = dict.fromkeys(ACTIONS, 0.0)

        # ATTACK: in reach and ready. Better when the player is recovering,
        # worse when they are guarding.
        if d <= self.ENGAGE and ready and clear:
            u[ATTACK] = 0.55 + 0.30 * opp_vulnerable
            if opp.blocking:
                u[ATTACK] *= 0.45

        # BLOCK: a swing is about to land and we noticed it.
        if (d <= self.THREAT and clear and opp_swinging and self._will_block
                and me.on_ground and me.attack_timer == 0 and me.hurt_timer == 0):
            u[BLOCK] = 0.95

        # RETREAT: hit-and-run after our swing, or kite when we are hurt.
        if d < self.THREAT + 30 and clear and opp_ready and not cornered:
            u[RETREAT] = 0.20 + 0.55 * (1 - my_hp) + 0.25 * (me.attack_cooldown > 0)
            u[RETREAT] = min(u[RETREAT], 0.9)

        # APPROACH: close the gap, hungrier when the player is recovering,
        # more careful when we are low on health and they could strike.
        # A hurdle in the way means "go find the way across" (A* plans it).
        if not clear:
            u[APPROACH] = 0.60
        elif d > self.ENGAGE:
            u[APPROACH] = 0.45 + 0.20 * clamp01((d - self.ENGAGE) / 400) + 0.30 * opp_vulnerable
            if opp_ready and d < self.THREAT + 60:
                u[APPROACH] *= 0.55 + 0.45 * my_hp

        # HOLD: bait the player to whiff by standing just outside their reach.
        u[HOLD] = 0.20
        if clear and d > self.ENGAGE and opp_ready and self.THREAT <= d <= self.THREAT + 70:
            u[HOLD] = max(u[HOLD], 0.60 * patience)
        if clear and d <= self.ENGAGE and not ready and not opp_vulnerable:
            u[HOLD] = max(u[HOLD], 0.40)

        return u

    def _choose(self, u):
        best = max(u, key=u.get)
        urgent = best in (ATTACK, BLOCK)

        if best != self.current and (
            self.frames_in_action >= self.MIN_COMMIT or urgent or u[self.current] <= 0.0
        ):
            self.current = best
            self.frames_in_action = 0
            self.replan_timer = 0               # force a fresh A* plan
        else:
            self.frames_in_action += 1

    # ---------------------------------------------------------------- A* layer

    def _plan(self, me, opp):
        nav = self.navigator
        start = nav.node_for_x(me.rect.centerx)
        opp_x = opp.rect.centerx
        opp_ready = opp.attack_cooldown <= 0 and opp.hurt_timer == 0

        if self.current == APPROACH:
            goals = nav.goal_nodes(opp_x, attack_range=75)
        elif self.current == RETREAT:
            side = 1 if me.rect.centerx >= opp_x else -1
            target_x = max(40, min(WIDTH - 40, opp_x + side * self.RETREAT_DIST))
            goals = {nav.nearest_free(nav.node_for_x(target_x))}
        else:
            self.path = []
            nav.final_path, nav.visited_nodes, nav.current_target = [], set(), None
            nav.path_cost = 0.0
            return

        def extra_cost(_from, to):
            """Penalty ON TOP of the edge cost (walk 1 / jump 4.5+)."""
            x = to * nav.cell_size
            if abs(x - opp_x) < 45:
                return 50.0                      # never route through the player's body
            if opp_ready and abs(x - opp_x) <= self.THREAT and nav.clear_line(x, opp_x):
                return 3.0                       # inside their reach while they can strike
            return 0.0

        self.path = nav.find_path(start, goals, extra_cost)
        self.path_index = 1 if len(self.path) > 1 else 0

    def _follow_path(self, me, solids):
        nav = self.navigator

        target = None
        if self.path and self.path_index < len(self.path):
            target = self.path[self.path_index]
        nav.current_target = target

        if target is None:
            return 0, False

        target_x = target * nav.cell_size
        difference = target_x - me.rect.centerx

        move = 0
        if abs(difference) > 5:
            move = 1 if difference > 0 else -1
        return move, should_jump(me, target_x, solids)

    # ------------------------------------------------------------------ agent

    def decide(self, me, opponent, hurdles=None):
        nav = self.navigator
        solids = hurdles.solids() if hurdles else []

        if nav.update_hurdles(solids):
            self.replan_timer = 0               # hurdle appeared / vanished: replan now

        clear = nav.clear_line(me.rect.centerx, opponent.rect.centerx)
        self.utilities = self._score(me, opponent, clear)

        if me.attack_timer > 0:
            # a swing is in progress: stand still until it finishes, otherwise
            # the "ATTACK" score collapses (cooldown started) and we'd walk
            # out of range during the hitbox's active frames
            self.current = ATTACK
            self.frames_in_action = 0
        else:
            self._choose(self.utilities)

        self.replan_timer -= 1
        if self.replan_timer <= 0:
            self._plan(me, opponent)
            self.replan_timer = self.replan_every

        intent = Intent()

        if self.current == ATTACK:
            intent.attack = True
        elif self.current == BLOCK:
            intent.block = True
        elif self.current in (APPROACH, RETREAT):
            intent.move, intent.jump = self._follow_path(me, solids)

            # path finished (nodes are 40px apart) but still out of range:
            # close the last stretch directly
            if (self.current == APPROACH and intent.move == 0 and not intent.jump and clear
                    and abs(opponent.rect.centerx - me.rect.centerx) > self.ENGAGE):
                intent.move = 1 if opponent.rect.centerx > me.rect.centerx else -1

        return intent

    # ------------------------------------------------------------------ debug

    def debug_draw(self, surface):
        draw_nav_nodes(surface, self.navigator)

        if self._font is None:
            self._font = pygame.font.Font(None, 20)

        x, y = 630, 88
        for action in ACTIONS:
            value = self.utilities.get(action, 0.0)
            chosen = action == self.current

            label = self._font.render(action, True, GOLD if chosen else WHITE)
            surface.blit(label, (x, y))

            pygame.draw.rect(surface, (45, 35, 35), (x + 90, y + 3, 150, 10))
            pygame.draw.rect(
                surface, GOLD if chosen else (120, 100, 90),
                (x + 90, y + 3, int(150 * value), 10),
            )
            y += 16

        nav = self.navigator
        if self.current in (APPROACH, RETREAT):
            text = f"A*: expanded {len(nav.visited_nodes)} nodes, path cost {nav.path_cost:.0f}"
        else:
            text = "A*: idle (no movement needed)"
        surface.blit(self._font.render(text, True, WHITE), (x, y + 4))
