import heapq

from src.ai.bfs_agent import BFSNavigator          # reuse your graph + helpers
from src.ai.hurdle_nav import HurdleGraphMixin


class AStarNavigator(HurdleGraphMixin, BFSNavigator):
    """A* over the same arena graph as BFS, but edges can have different costs.

    f(n) = g(n) + h(n)
      g = real cost paid so far: edge_cost (walk = 1, jump over a hurdle = 4.5+)
          plus any extra penalty from cost_fn, e.g. "inside the player's reach"
      h = cells still to go to the NEAREST goal. Every edge costs at least as
          much as the cells it covers, so h never overestimates (admissible)
          and is consistent: a node is never expanded twice.

    The debug attributes mirror BFSNavigator (visited_nodes / final_path /
    current_target) so the same overlay works for both.
    """

    def __init__(self, arena_width, cell_size=40):
        BFSNavigator.__init__(self, arena_width, cell_size)
        self._init_hurdles()
        self.g_scores = {}
        self.path_cost = 0.0

    def heuristic(self, node, goals):
        return min(abs(node - goal) for goal in goals)

    def find_path(self, start, goals, cost_fn=None):
        self.visited_nodes = set()          # nodes A* expanded (closed set)
        self.final_path = []
        self.current_target = None
        self.g_scores = {}
        self.path_cost = 0.0

        if not goals:
            return []

        g = {start: 0.0}
        parent = {start: None}
        closed = set()
        frontier = [(self.heuristic(start, goals), start)]     # (f, node)

        while frontier:
            _, current = heapq.heappop(frontier)

            if current in closed:
                continue                     # stale heap entry

            closed.add(current)
            self.visited_nodes.add(current)

            if current in goals:
                self.g_scores = g
                self.path_cost = g[current]
                self.final_path = self.reconstruct_path(parent, current)
                return self.final_path

            for neighbor in self.graph[current]:
                step = self.edge_cost(current, neighbor)
                if cost_fn is not None:
                    step += max(0.0, cost_fn(current, neighbor))     # extra penalty only
                new_g = g[current] + step

                if new_g < g.get(neighbor, float("inf")):
                    g[neighbor] = new_g
                    parent[neighbor] = current
                    heapq.heappush(
                        frontier,
                        (new_g + self.heuristic(neighbor, goals), neighbor),
                    )

        return []
