"""Hurdle tests. Run with:  python test_hurdles.py   (or pytest test_hurdles.py)

Part 1  hurdles themselves + fighter physics
Part 2  pathfinding is OPTIMAL: BFS and A* are checked against independent
        reference solvers on random hurdle layouts
Part 3  the minimax model understands hurdles
Part 4  the three real agents actually get across hurdles in the real game
"""
import math
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from src.ai.astar import AStarNavigator
from src.ai.combat_model import (
    ATTACK, BACK, FORWARD, JUMP, WAIT, AIR_FRAMES, CombatModel,
)
from src.ai.hurdle_nav import BFSHurdleNavigator, JUMP_COST
from src.ai.minimax import best_action
from src.ai.steering import should_jump
from src.engine.game import Game, State
from src.entities.fighter import Fighter
from src.entities.hurdle import CELL, GROUND_Y, Hurdle, HurdleManager
from src.entities.intent import Intent
from src.settings import WHITE


def cell_rect(first, width=1):
    m = HurdleManager()
    return m.add_fixed(first, width).rect


# ======================================================== 1. hurdles + physics

def test_hurdle_telegraphs_then_becomes_solid_then_vanishes():
    h = Hurdle(cell_rect(10), warn_frames=5, life_frames=8)
    for _ in range(4):
        h.update([])
        assert not h.solid                       # still only a warning
    h.update([])
    assert h.solid
    for _ in range(8):
        h.update([])
    assert h.dead


def test_hurdle_never_materialises_inside_a_fighter():
    f = Fighter(400, "x", WHITE)
    h = Hurdle(cell_rect(10), warn_frames=1, life_frames=50)
    for _ in range(20):
        h.update([f.rect])
    assert not h.solid                           # fighter is standing there
    f.rect.x = 100
    h.update([f.rect])
    assert h.solid


def test_manager_spawns_and_removes_hurdles():
    from src.entities.hurdle import HurdleConfig
    m = HurdleManager(HurdleConfig(max_active=2, warn_frames=10, life=(30, 30),
                                   spawn=(5, 5), first_delay=1), seed=3)
    a, b = Fighter(150, "a", WHITE), Fighter(800, "b", WHITE)
    seen_solid = False
    for _ in range(400):
        m.update([a, b])
        assert len(m.hurdles) <= 2
        seen_solid |= bool(m.solids())
        for h in m.hurdles:                      # never overlaps a fighter, min spacing kept
            assert not h.rect.colliderect(a.rect) and not h.rect.colliderect(b.rect)
    assert seen_solid


def test_fighter_is_stopped_by_a_hurdle():
    wall = cell_rect(10)                         # x 380..420
    f = Fighter(300, "x", WHITE)
    for _ in range(60):
        f.act(Intent(move=1), Fighter(900, "o", WHITE), [wall])
    assert f.rect.right <= wall.left


def test_fighter_gets_over_a_hurdle_at_every_speed_and_take_off_distance():
    for speed in (4, 5, 6):
        for width in (1, 2):
            for gap in range(0, 46, 5):
                wall = cell_rect(12, width)
                f = Fighter(wall.left - gap - 23, "x", WHITE, speed=speed)
                dummy = Fighter(900, "o", WHITE)
                for _ in range(200):
                    f.act(Intent(move=1, jump=should_jump(f, 900, [wall])), dummy, [wall])
                assert f.rect.left >= wall.right and f.on_ground, (speed, width, gap, f.rect)


def test_standing_on_top_then_falling_when_hurdle_vanishes():
    wall = cell_rect(10)
    f = Fighter(wall.centerx - 22, "x", WHITE)
    f.rect.bottom = wall.top
    f.on_ground = True
    dummy = Fighter(900, "o", WHITE)
    for _ in range(10):
        f.act(Intent(), dummy, [wall])
    assert f.rect.bottom == wall.top and f.on_ground      # stands on it
    for _ in range(60):
        f.act(Intent(), dummy, [])                         # hurdle gone
    assert f.rect.bottom == GROUND_Y and f.on_ground


def test_hurdle_absorbs_swings():
    a, b = Fighter(380, "a", WHITE), Fighter(500, "b", WHITE)
    a.face_opponent(b)
    a.start_attack()
    a.attack_timer = 6                                     # hitbox active
    b.rect.centerx = a.rect.right + 30
    assert a.hit_check(b, [])
    wall = cell_rect(0)
    wall.x = a.rect.right + 2                              # hurdle right in front of the swing
    assert not a.hit_check(b, [wall])


# ================================================ 2. pathfinding is optimal

N = 25


def reference_edges(blocked_cells):
    """Independent re-statement of the graph rules (used only by the tests)."""
    blocked = set(blocked_cells)
    walk, jump = {}, {}
    for n in range(N):
        for m in (n - 1, n + 1):
            if 0 <= m < N and (n in blocked or m not in blocked):
                walk[(n, m)] = 1.0
    cells = sorted(blocked)
    i = 0
    while i < len(cells):
        j = i
        while j + 1 < len(cells) and cells[j + 1] == cells[j] + 1:
            j += 1
        a, b = cells[i], cells[j]
        length = b - a + 1
        if length <= 2 and a - 1 >= 0 and b + 1 < N:
            jump[(a - 1, b + 1)] = jump[(b + 1, a - 1)] = (JUMP_COST + 0.5 * length, length)
        i = j + 1
    return walk, jump


def bellman_ford(edges, start, goals, weight):
    dist = {n: math.inf for n in range(N)}
    dist[start] = 0.0
    for _ in range(N + 5):
        for (a, b), w in edges.items():
            if dist[a] + weight(w) < dist[b]:
                dist[b] = dist[a] + weight(w)
    return min((dist[g] for g in goals), default=math.inf)


def random_layout(rng):
    hurdles, cursor = [], rng.randint(2, 6)
    while cursor < 21 and len(hurdles) < 3:
        width = rng.choice((1, 1, 2, 2, 3))
        if cursor + width > 22:
            break
        hurdles.append((cursor, width))
        cursor += width + rng.randint(2, 5)
    return hurdles


def test_bfs_and_astar_find_the_optimal_path_on_random_hurdle_layouts():
    rng = random.Random(2024)
    bfs, astar = BFSHurdleNavigator(960, 40), AStarNavigator(960, 40)
    checked = reachable = 0

    for _ in range(300):
        layout = random_layout(rng)
        rects = [cell_rect(c, w) for c, w in layout]
        blocked = {c + k for c, w in layout for k in range(w)}
        bfs.update_hurdles(rects)
        astar.update_hurdles(rects)

        walk, jump = reference_edges(blocked)
        edges = {**walk, **{k: v for k, v in jump.items()}}

        start = rng.choice([n for n in range(N) if n not in blocked])
        goals = {g for g in rng.sample(range(N), rng.randint(1, 3)) if g not in blocked}
        if not goals:
            continue

        # BFS: fewest hops (every edge = 1 hop)
        ref_hops = bellman_ford(edges, start, goals, lambda w: 1.0)
        path = bfs.find_path(start, goals)
        if ref_hops == math.inf:
            assert path == []
        else:
            assert len(path) - 1 == ref_hops, (layout, start, goals, path)
            assert path[0] == start and path[-1] in goals
            assert all(b in bfs.graph[a] for a, b in zip(path, path[1:]))
            reachable += 1

        # A*: cheapest total cost (walk = 1, jump = 4 + 0.5 * cells)
        w_of = lambda w: w[0] if isinstance(w, tuple) else w
        ref_cost = bellman_ford(edges, start, goals, w_of)
        path = astar.find_path(start, goals)
        if ref_cost == math.inf:
            assert path == []
        else:
            assert abs(astar.path_cost - ref_cost) < 1e-9, (layout, start, goals, path)
            assert all(b in astar.graph[a] for a, b in zip(path, path[1:]))
        checked += 1

    assert checked > 200 and reachable > 100


def test_walls_three_cells_wide_are_impassable_until_they_vanish():
    nav = AStarNavigator(960, 40)
    nav.update_hurdles([cell_rect(10, 3)])
    assert nav.find_path(5, {15}) == []                    # no way across
    nav.update_hurdles([])
    assert len(nav.find_path(5, {15})) == 11               # gone: just walk


def test_graph_gets_a_jump_edge_over_a_hurdle_and_loses_it_when_it_vanishes():
    nav = BFSHurdleNavigator(960, 40)
    nav.update_hurdles([cell_rect(10, 2)])                 # cells 10, 11
    assert 12 in nav.graph[9] and 9 in nav.graph[12]       # jump edge 9 <-> 12
    assert 10 not in nav.graph[9]                          # can't walk into it
    assert nav.find_path(5, {15}) == [5, 6, 7, 8, 9, 12, 13, 14, 15]
    assert nav.update_hurdles([cell_rect(10, 2)]) is False # unchanged -> no rebuild
    assert nav.update_hurdles([]) is True
    assert 10 in nav.graph[9]


def test_goals_exclude_cells_with_a_hurdle_in_the_line_of_fire():
    nav = BFSHurdleNavigator(960, 40)
    target_x = 440
    open_goals = nav.goal_nodes(target_x, 75)
    nav.update_hurdles([cell_rect(10)])                    # x 380..420, left of the target
    goals = nav.goal_nodes(target_x, 75)
    assert all(g * 40 >= 420 for g in goals) and goals < open_goals


def test_astar_prefers_cheaper_goal_when_a_hurdle_makes_one_side_expensive():
    nav = AStarNavigator(960, 40)
    nav.update_hurdles([cell_rect(7)])                     # between start 5 and goal 9 -> needs a jump
    path = nav.find_path(6, {3, 9})                        # both 3 cells away; 9 needs the 4.5 jump
    assert path[-1] == 3
    bfs = BFSHurdleNavigator(960, 40)
    bfs.update_hurdles([cell_rect(7)])
    assert len(bfs.find_path(6, {3, 9})) - 1 == 2 and bfs.find_path(6, {3, 9})[-1] in (3, 8, 9)


# ============================================= 3. minimax model + hurdles

def f(x, hp=100, cd=0, stun=0, block=False, pending=False):
    return (float(x), float(hp), float(cd), float(stun), block, pending)


def test_model_hurdle_stops_walking_and_swings():
    m = CombatModel((5, 5), (10, 10), hurdles=[(400, 440)])
    s = (f(300), f(700))
    for _ in range(30):
        s = m.apply(s, 0, FORWARD)
    assert s[0][0] <= 400 - 22.5 + 1e-9
    s = (f(380), f(470))                                    # 90px apart, hurdle between
    assert ATTACK not in m.actions(s, 0)
    assert m.apply(s, 0, ATTACK)[1][1] == 100               # even a forced swing hits the hurdle


def test_model_jump_crosses_and_leaves_the_jumper_helpless():
    m = CombatModel((5, 5), (10, 10), hurdles=[(400, 440)])
    s = (f(370), f(700))
    assert JUMP in m.actions(s, 0)
    s2 = m.apply(s, 0, JUMP)
    assert s2[0][0] > 440 + 22 and s2[0][3] == AIR_FRAMES   # landed past it, airborne for a while
    assert m.actions(s2, 0) == (WAIT,)
    wall = CombatModel((5, 5), (10, 10), hurdles=[(400, 520)])
    assert JUMP not in wall.actions((f(370), f(700)), 0)    # a 3-cell wall can't be jumped


def test_alphabeta_still_equals_minimax_with_hurdles():
    rng = random.Random(9)
    for _ in range(40):
        left = rng.choice((300, 360, 420))
        m = CombatModel((5, 5), (11, 10), hurdles=[(left, left + rng.choice((40, 80)))])
        s = (f(rng.uniform(100, 700), rng.uniform(30, 110), rng.choice((0, 20))),
             f(rng.uniform(100, 800), rng.uniform(30, 100), rng.choice((0, 20))))
        if abs(s[0][0] - s[1][0]) < 50:
            continue
        for depth in (3, 4, 5):
            a1, v1, n1 = best_action(m, s, depth, False)
            a2, v2, n2 = best_action(m, s, depth, True)
            assert (a1, v1) == (a2, v2) and n2.nodes <= n1.nodes


def test_model_search_jumps_when_safe_but_not_into_a_ready_opponent():
    m = CombatModel((5, 5), (11, 10), hurdles=[(400, 440)])
    far_and_recovering = (f(370), f(800, cd=30))
    assert best_action(m, far_and_recovering, 6)[0] == JUMP
    # landing helpless right next to a ready opponent would get it hit: it must not jump
    waiting_behind_hurdle = (f(370), f(520))
    assert best_action(m, waiting_behind_hurdle, 6)[0] != JUMP


# ============================== 4. real agents cross hurdles in the real game

def run_scenario(level, hurdle_specs, frames=60 * 25):
    """Passive player on the left, the AI on the right, our hurdles in between.
    Returns (game, frame the player was first hit or None)."""
    g = Game()
    g.start_level(level)
    g.hurdles = HurdleManager()                              # no random hurdles, only ours
    for first, width, life in hurdle_specs:
        g.hurdles.add_fixed(first, width, life)
    g.state, g.timer = State.FIGHT, 0
    g.player.rect.x, g.enemy.rect.x = 130, 800
    g.controller.intent = lambda keys: Intent()

    for frame in range(frames):
        if g.state != State.FIGHT:
            break
        g.update()
        if g.player.health < g.player.max_health:
            return g, frame
    return g, None


def test_every_agent_gets_across_a_hurdle_to_reach_the_player():
    for level in (0, 1, 2):
        g, hit = run_scenario(level, [(12, 2, 10 ** 9)])
        assert hit is not None, f"level {level + 1}: never reached the player"
        assert g.enemy.rect.centerx < 460, f"level {level + 1}: still on the far side"


def test_every_agent_gets_across_two_hurdles_in_a_row():
    for level in (0, 1, 2):
        g, hit = run_scenario(level, [(16, 1, 10 ** 9), (11, 2, 10 ** 9)], frames=60 * 40)
        assert hit is not None, f"level {level + 1}: never made it past both hurdles"


def test_every_agent_waits_at_a_wall_then_goes_when_it_vanishes():
    for level in (0, 1, 2):
        life = 60 * 6
        g, hit = run_scenario(level, [(12, 3, life)], frames=60 * 30)
        assert hit is not None, f"level {level + 1}: never got through after the wall vanished"
        # the wall is impassable, so nothing can have hit the player before it vanished
        _, early = run_scenario(level, [(12, 3, 10 ** 9)], frames=life - 30)
        assert early is None, f"level {level + 1}: reached the player THROUGH a wall"


if __name__ == "__main__":
    tests = [(n, fn) for n, fn in sorted(globals().items()) if n.startswith("test_")]
    for name, fn in tests:
        fn()
        print("PASS", name)
    print(f"\n{len(tests)} tests passed")
