from src.ai.base_agent import BaseAgent
from src.ai.debug_draw import draw_nav_nodes
from src.ai.hurdle_nav import BFSHurdleNavigator
from src.ai.steering import should_jump
from src.entities.intent import Intent
from src.settings import WIDTH


class BFSCombatAgent(BaseAgent):
    """Level 1: BFS over the arena graph. Hurdles remove cells from the graph and
    add jump edges, so BFS finds the route with the fewest hops (walking or jumping)."""

    label = "BFS"

    def __init__(self, attack_range=75, replan_every=10, cell_size=40):
        self.navigator = BFSHurdleNavigator(arena_width=WIDTH, cell_size=cell_size)
        self.attack_range = attack_range
        self.replan_every = replan_every

        self.path = []
        self.path_index = 0
        self.replan_timer = 0

    def decide(self, me, opponent, hurdles=None):
        nav = self.navigator
        solids = hurdles.solids() if hurdles else []
        intent = Intent()

        # a hurdle appeared / vanished -> the graph changed -> plan again now
        if nav.update_hurdles(solids):
            self.replan_timer = 0

        distance = abs(opponent.rect.centerx - me.rect.centerx)
        clear = nav.clear_line(me.rect.centerx, opponent.rect.centerx)

        self.replan_timer -= 1
        if self.replan_timer <= 0:
            start = nav.node_for_x(me.rect.centerx)
            goals = nav.goal_nodes(opponent.rect.centerx, self.attack_range)

            self.path = nav.find_path(start, goals)
            self.path_index = 1 if len(self.path) > 1 else 0
            self.replan_timer = self.replan_every

        target = None
        if self.path and self.path_index < len(self.path):
            target = self.path[self.path_index]
        nav.current_target = target

        if target is not None:
            target_x = target * nav.cell_size
            difference = target_x - me.rect.centerx

            if abs(difference) > 5:
                intent.move = 1 if difference > 0 else -1

            intent.jump = should_jump(me, target_x, solids)

        # path finished (nodes are 40px apart) but still a few px out of range:
        # close the last stretch directly instead of standing there forever
        if intent.move == 0 and not intent.jump and clear and distance > self.attack_range:
            intent.move = 1 if opponent.rect.centerx > me.rect.centerx else -1

        # in range with nothing in the way: stop and fight
        if distance <= self.attack_range and clear:
            intent.move = 0
            intent.jump = False
            intent.attack = True

        return intent

    def debug_draw(self, surface):
        draw_nav_nodes(surface, self.navigator)
