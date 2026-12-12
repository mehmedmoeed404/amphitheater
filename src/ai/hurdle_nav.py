from src.ai.bfs_agent import BFSNavigator

MAX_JUMP_CELLS = 2      # a jump clears a hurdle up to 2 cells (80px) wide; wider = a wall
JUMP_COST = 4.0         # a jump costs more than walking the same distance


class HurdleGraphMixin:
    """Teaches a navigator about hurdles. The arena is a line of cells; a hurdle
    blocks the cells it covers, so the graph changes whenever one appears or vanishes.

      * walking INTO a hurdle cell is not allowed
      * a run of 1-2 blocked cells can be crossed with a JUMP edge
        (cell just before the run -> cell just after it, and back)
      * a run of 3+ cells is a wall: no edge, so no path until it vanishes
      * standing ON a hurdle (landed on top) is allowed: you can walk off it
    """

    def _init_hurdles(self):
        self._open_graph = {n: list(v) for n, v in self.graph.items()}
        self.blocked = set()
        self.solids = []
        self.jump_edges = {}            # (a, b) -> number of cells jumped over
        self._signature = ()

    # ------------------------------------------------------------ building

    def update_hurdles(self, solids):
        """Rebuild the graph if the hurdles changed. Returns True when it did."""
        signature = tuple(sorted((r.left, r.right) for r in solids))
        if signature == self._signature:
            return False

        self._signature = signature
        self.solids = list(solids)
        half = self.cell_size / 2
        count = len(self.nodes)

        self.blocked = {
            n for n in self.nodes
            if any(n * self.cell_size + half > r.left and n * self.cell_size - half < r.right
                   for r in self.solids)
        }

        graph = {}
        for n in self.nodes:
            graph[n] = [
                m for m in (n - 1, n + 1)
                if 0 <= m < count and (n in self.blocked or m not in self.blocked)
            ]

        self.jump_edges = {}
        run_start = None
        for n in list(self.nodes) + [count]:
            if n in self.blocked and run_start is None:
                run_start = n
            elif n not in self.blocked and run_start is not None:
                a, b = run_start, n - 1
                length = b - a + 1
                left, right = a - 1, b + 1
                if length <= MAX_JUMP_CELLS and left >= 0 and right < count:
                    graph[left].append(right)
                    graph[right].append(left)
                    self.jump_edges[(left, right)] = length
                    self.jump_edges[(right, left)] = length
                run_start = None

        self.graph = graph
        return True

    # ------------------------------------------------------------- queries

    def edge_cost(self, a, b):
        length = self.jump_edges.get((a, b))
        return 1.0 if length is None else JUMP_COST + 0.5 * length

    def clear_line(self, x1, x2):
        """True if no solid hurdle stands between two x positions (a swing can connect)."""
        lo, hi = (x1, x2) if x1 <= x2 else (x2, x1)
        return not any(r.left < hi and r.right > lo for r in self.solids)

    def goal_nodes(self, target_x, attack_range):
        """Cells from which we could hit the target: in range, not inside a hurdle,
        and with nothing in the way."""
        goals = super().goal_nodes(target_x, attack_range)
        return {
            n for n in goals
            if n not in self.blocked and self.clear_line(n * self.cell_size, target_x)
        }

    def nearest_free(self, node):
        for offset in range(len(self.nodes)):
            for n in (node - offset, node + offset):
                if 0 <= n < len(self.nodes) and n not in self.blocked:
                    return n
        return node


class BFSHurdleNavigator(HurdleGraphMixin, BFSNavigator):
    """Your BFSNavigator + hurdles. BFS minimises the NUMBER OF HOPS (a jump is 1 hop)."""

    def __init__(self, arena_width, cell_size=40):
        BFSNavigator.__init__(self, arena_width, cell_size)
        self._init_hurdles()
