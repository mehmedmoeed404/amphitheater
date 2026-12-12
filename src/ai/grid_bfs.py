
from collections import deque


class GridBFS:

    def __init__(self, grid):
        self.grid = grid
        self.rows = len(grid)
        self.cols = len(grid[0])

        self.visited = set()
        self.path = []

        self.directions = [
            (-1, 0),  # Up
            (1, 0),   # Down
            (0, -1),  # Left
            (0, 1)    # Right
        ]

    def is_valid(self, row, col):

        if row < 0 or row >= self.rows:
            return False

        if col < 0 or col >= self.cols:
            return False

        if self.grid[row][col] == "#":
            return False

        return True

    def find_path(self, start, goal):

        queue = deque([start])

        visited = {start}

        parent = {start: None}

        while queue:

            current = queue.popleft()

            if current == goal:
                self.visited = visited
                self.path = self.reconstruct_path(
                    parent, goal
                )
                return self.path

            row, col = current

            for dr, dc in self.directions:

                next_row = row + dr
                next_col = col + dc

                neighbor = (next_row, next_col)

                if (
                    self.is_valid(next_row, next_col)
                    and neighbor not in visited
                ):

                    visited.add(neighbor)

                    parent[neighbor] = current

                    queue.append(neighbor)

        self.visited = visited
        self.path = []

        return []

    def reconstruct_path(self, parent, goal):

        path = []
        current = goal

        while current is not None:

            path.append(current)
            current = parent[current]

        return path[::-1]
