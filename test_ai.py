"""Run with:  python test_ai.py   (or pytest test_ai.py)"""
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from src.ai.astar import AStarNavigator
from src.ai.bfs_agent import BFSNavigator
from src.ai.combat_model import (
    ATTACK, BACK, BLOCK, FORWARD, WAIT, CombatModel, REACH,
)
from src.ai.minimax import best_action


# ----------------------------------------------------------------- A*

def test_astar_matches_bfs_when_costs_are_uniform():
    bfs, astar = BFSNavigator(960, 40), AStarNavigator(960, 40)
    for start in range(0, 25, 3):
        for goal in range(0, 25, 4):
            p1 = bfs.find_path(start, {goal})
            p2 = astar.find_path(start, {goal})
            assert len(p1) == len(p2) and p2[0] == start and p2[-1] == goal


def test_astar_expands_no_more_nodes_than_bfs():
    bfs, astar = BFSNavigator(960, 40), AStarNavigator(960, 40)
    bfs.find_path(2, {20})
    astar.find_path(2, {20})
    assert len(astar.visited_nodes) <= len(bfs.visited_nodes)


def test_astar_is_cost_aware():
    """Two goals the same number of hops away: BFS can't tell them apart,
    A* avoids the one behind expensive cells."""
    nav = AStarNavigator(960, 40)
    expensive_right = lambda a, b: 9.0 if b in (6, 7, 8) else 0.0
    path = nav.find_path(5, {2, 8}, expensive_right)
    assert path[-1] == 2, path

    expensive_left = lambda a, b: 9.0 if b in (4, 3, 2) else 0.0
    assert nav.find_path(5, {2, 8}, expensive_left)[-1] == 8


def test_astar_heuristic_is_admissible():
    nav = AStarNavigator(960, 40)
    cost = lambda a, b: float(b % 3)
    for start in range(25):
        for goal in range(25):
            nav.find_path(start, {goal}, cost)
            assert nav.heuristic(start, {goal}) <= nav.path_cost + 1e-9


# ------------------------------------------------------- combat model

def fighter(x, hp=100, cd=0, stun=0, block=False, pending=False):
    return (float(x), float(hp), float(cd), float(stun), block, pending)


MODEL = CombatModel(speeds=(5, 5), damages=(10, 10))


def test_swing_in_reach_hits():
    s = (fighter(400), fighter(450))
    s2 = MODEL.apply(s, 0, ATTACK)
    assert s2[1][1] == 90 and s2[1][3] > 0           # damage + hit-stun
    assert s2[0][2] > 0                              # attacker is on cooldown


def test_swing_out_of_reach_whiffs_but_costs_cooldown():
    s = (fighter(100), fighter(100 + REACH + 50))
    s2 = MODEL.apply(s, 0, ATTACK)
    assert s2[1][1] == 100 and s2[0][2] > 0


def test_block_reduces_damage_and_prevents_stun():
    s = (fighter(400), fighter(450, block=True))
    s2 = MODEL.apply(s, 0, ATTACK)
    assert s2[1][1] == 100 - 10 * 0.25 and s2[1][3] == 0


def test_cannot_attack_on_cooldown_or_while_stunned():
    on_cd = (fighter(400, cd=30), fighter(450))
    assert ATTACK not in MODEL.actions(on_cd, 0)
    stunned = (fighter(400, stun=12), fighter(450))
    assert MODEL.actions(stunned, 0) == (WAIT,)


def test_pending_swing_is_forced():
    s = (fighter(400, pending=True), fighter(450))
    assert MODEL.actions(s, 0) == (ATTACK,)


def test_forward_never_walks_through_opponent():
    s = (fighter(400), fighter(440))
    s2 = MODEL.apply(s, 0, FORWARD)
    assert s2[0][0] <= s2[1][0]


def test_swing_already_in_flight_still_lands_when_we_hit_first():
    """Hitting someone whose swing is mid-air is a trade, not a free cancel."""
    s = (fighter(400), fighter(450, pending=True))
    s = MODEL.apply(s, 0, ATTACK)
    assert s[1][1] == 90 and s[1][5] is True         # they took damage, swing still pending
    s = MODEL.apply(s, 1, ATTACK)                    # their pending swing resolves
    assert s[0][1] == 90


# ------------------------------------------------- minimax vs alpha-beta

def random_state(rng):
    x0 = rng.uniform(40, 900)
    x1 = min(920, max(40, x0 + rng.choice([-1, 1]) * rng.uniform(46, 400)))
    return (
        fighter(x0, rng.uniform(10, 100), rng.choice([0, 0, 10, 25]),
                rng.choice([0, 0, 0, 12]), rng.random() < 0.2, False),
        fighter(x1, rng.uniform(10, 100), rng.choice([0, 0, 10, 25]),
                rng.choice([0, 0, 0, 12]), rng.random() < 0.2, rng.random() < 0.15),
    )


def test_alphabeta_returns_exactly_the_minimax_value_and_move():
    rng = random.Random(7)
    for _ in range(60):
        s = random_state(rng)
        for depth in (2, 3, 4, 5):
            a1, v1, st1 = best_action(MODEL, s, depth, use_alpha_beta=False)
            a2, v2, st2 = best_action(MODEL, s, depth, use_alpha_beta=True)
            assert v1 == v2 and a1 == a2, (s, depth, a1, v1, a2, v2)
            assert st2.nodes <= st1.nodes


def test_alphabeta_prunes_a_lot_at_depth_6():
    s = (fighter(400), fighter(480))
    _, v1, st1 = best_action(MODEL, s, 6, use_alpha_beta=False)
    _, v2, st2 = best_action(MODEL, s, 6, use_alpha_beta=True)
    assert v1 == v2 and st2.nodes < st1.nodes / 3


def test_punishes_a_player_who_is_recovering_from_a_swing():
    recovering = (fighter(400), fighter(450, cd=30))
    assert best_action(MODEL, recovering, 6)[0] == ATTACK


def test_does_not_just_stand_in_front_of_an_incoming_swing():
    incoming = (fighter(400), fighter(450, pending=True, cd=30))
    assert best_action(MODEL, incoming, 6)[0] in (BLOCK, BACK)


def test_closes_distance_when_far_away():
    far = (fighter(100), fighter(600))
    assert best_action(MODEL, far, 6)[0] == FORWARD


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for name, fn in tests:
        fn()
        print("PASS", name)
    print(f"\n{len(tests)} tests passed")
