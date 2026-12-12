"""
Compare plain minimax vs alpha-beta on random fight states.
Run from the project root:   python tools/benchmark_minimax.py
"""
import random
import statistics
import sys
import time

sys.path.insert(0, ".")

from src.ai.combat_model import CombatModel
from src.ai.minimax import best_action

MODEL = CombatModel(speeds=(5, 5), damages=(11, 10))


def fighter(x, hp, cd, stun, block, pending):
    return (float(x), float(hp), float(cd), float(stun), block, pending)


def random_state(rng):
    x0 = rng.uniform(60, 880)
    x1 = min(900, max(60, x0 + rng.choice([-1, 1]) * rng.uniform(50, 350)))
    return (
        fighter(x0, rng.uniform(20, 110), rng.choice([0, 0, 10, 25]), 0, False, False),
        fighter(x1, rng.uniform(20, 100), rng.choice([0, 0, 10, 25]),
                rng.choice([0, 0, 12]), rng.random() < 0.15, rng.random() < 0.1),
    )


def run(depth, use_ab, states):
    nodes, times = [], []
    for s in states:
        t = time.perf_counter()
        _, _, stats = best_action(MODEL, s, depth, use_ab)
        times.append((time.perf_counter() - t) * 1000)
        nodes.append(stats.nodes)
    return statistics.mean(nodes), statistics.mean(times), max(times)


if __name__ == "__main__":
    rng = random.Random(42)
    states = [random_state(rng) for _ in range(80)]

    print(f"{'depth':>5} | {'minimax nodes':>13} {'ms':>8} | {'alpha-beta nodes':>16} {'ms':>8} {'worst ms':>9} | {'nodes saved':>11}")
    print("-" * 88)
    for depth in (3, 4, 5, 6, 7):
        mn, mt, _ = run(depth, False, states[:20] if depth >= 7 else states)
        an, at, aw = run(depth, True, states)
        print(f"{depth:>5} | {mn:>13.0f} {mt:>8.1f} | {an:>16.0f} {at:>8.1f} {aw:>9.1f} | {100 * (1 - an / mn):>10.0f}%")
