
from collections import deque


class BFSNavigator:

    def __init__(self, arena_width, cell_size=40):
        self.cell_size = cell_size
        self.nodes = list(range(arena_width // cell_size + 1))

        self.graph = {}

        for node in self.nodes:
            neighbors = []

            if node > 0:
                neighbors.append(node - 1)

            if node < len(self.nodes) - 1:
                neighbors.append(node + 1)

            self.graph[node] = neighbors

        # Debug information
        self.visited_nodes = set()
        self.final_path = []
        self.current_target = None

    def node_for_x(self, x):
        node = round(x / self.cell_size)
        return max(0, min(node, len(self.nodes) - 1))

    def goal_nodes(self, target_x, attack_range):
        return {
            node for node in self.nodes
            if abs(node * self.cell_size - target_x) <= attack_range
        }

    def find_path(self, start, goals):

        queue = deque([start])
        visited = {start}
        parent = {start: None}

        self.visited_nodes = set()
        self.final_path = []
        self.current_target = None

        while queue:

            current = queue.popleft()
            self.visited_nodes.add(current)

            if current in goals:
                self.final_path = self.reconstruct_path(
                    parent, current
                )
                return self.final_path

            for neighbor in self.graph[current]:

                if neighbor not in visited:
                    visited.add(neighbor)
                    parent[neighbor] = current
                    queue.append(neighbor)

        return []

    def reconstruct_path(self, parent, goal):

        path = []
        current = goal

        while current is not None:
            path.append(current)
            current = parent[current]

        path.reverse()
        return path
