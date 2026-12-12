import pygame

from src.settings import WHITE


def _arc(surface, xa, xb, y, color, width):
    points = []
    for i in range(13):
        t = i / 12
        points.append((xa + (xb - xa) * t, y - 46 * 4 * t * (1 - t)))
    pygame.draw.lines(surface, color, False, points, width)


def draw_nav_nodes(surface, nav, y=425):
    """The arena graph.  grey = unused, blue = explored, green = chosen path,
    gold = current waypoint, red X = blocked by a hurdle,
    arcs = jump edges (bright green when the chosen path jumps)."""
    blocked = getattr(nav, "blocked", set())
    jump_edges = getattr(nav, "jump_edges", {})

    path_pairs = set(zip(nav.final_path, nav.final_path[1:]))
    for (a, b) in jump_edges:
        if a < b:
            used = (a, b) in path_pairs or (b, a) in path_pairs
            _arc(surface, a * nav.cell_size, b * nav.cell_size, y,
                 (60, 220, 110) if used else (95, 80, 75), 3 if used else 1)

    for node in nav.nodes:
        x = node * nav.cell_size

        if node in blocked:
            pygame.draw.circle(surface, (150, 50, 45), (x, y), 7)
            pygame.draw.line(surface, WHITE, (x - 4, y - 4), (x + 4, y + 4), 2)
            pygame.draw.line(surface, WHITE, (x - 4, y + 4), (x + 4, y - 4), 2)
            continue

        color = (100, 100, 100)
        if node in nav.visited_nodes:
            color = (60, 120, 220)
        if node in nav.final_path:
            color = (60, 200, 100)
        if node == nav.current_target:
            color = (240, 190, 50)

        pygame.draw.circle(surface, color, (x, y), 7)
        pygame.draw.circle(surface, WHITE, (x, y), 7, 1)
