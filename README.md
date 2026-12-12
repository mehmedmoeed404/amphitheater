# AMPHITHEATERS

A 2D side-view fighting game where **Thorfin** fights three AI gladiators. Each opponent is driven by a
different classical AI algorithm, so difficulty rises with the sophistication of the algorithm. Built with
Python and pygame.

| Level | Opponent    | Difficulty | Algorithm                                       |
|-------|-------------|------------|-------------------------------------------------|
| 1     | Justinian   | Easy       | Breadth-First Search (BFS) path-finding         |
| 2     | Belisarius  | Medium     | A* path-finding + utility-based decision making |
| 3     | Constantine | Hard       | Minimax search with alpha-beta pruning          |

Obstacles ("hurdles") telegraph, appear and vanish during fights, so every AI has to re-plan: walk, jump
over, or wait.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Controls

| Key        | Action                                              |
|------------|-----------------------------------------------------|
| A / D      | Move                                                |
| SPACE      | Jump                                                |
| J          | Attack                                              |
| K (hold)   | Block                                               |
| ENTER      | Confirm on menu / end-of-round screens              |
| R          | Restart the current level                           |
| ESC        | Back to menu (quit from the menu)                   |
| F1 / F2    | Show hitboxes / show the AI debug overlay           |
| F3         | Level 3: toggle alpha-beta pruning vs plain minimax |

## How it is built

```
main.py                  entry point
src/settings.py          constants, colours, paths
src/engine/              game loop + state machine, input, audio, UI, sprite animation
src/entities/            Fighter, Intent, Hurdle / HurdleManager
src/ai/                  all agents and search code
src/levels/levels.py     one config entry per opponent
tools/                   sprite slicer, placeholder sounds, minimax benchmark
test_ai.py               path-finding, combat model, minimax vs alpha-beta
test_hurdles.py          hurdles, physics, optimal paths, agents in the real game
```

The key design idea: the keyboard and every AI agent produce the same `Intent` object (move / jump /
attack / block), and the `Fighter` enforces all game rules. A new opponent only has to implement
`BaseAgent.decide()` and get one entry in `levels.py`.

### The three agents

- **BFS (level 1)** searches a graph of arena cells for the route with the fewest hops. Hurdles remove cells
  and add jump edges.
- **A\* + utility (level 2)** scores actions (attack, block, retreat, approach, hold) and uses A* with
  weighted edges (jump cost, danger zone around the player) to move.
- **Minimax + alpha-beta (level 3)** looks 6 plies ahead in a fast abstract model of the fight and assumes
  the best reply from the player. Alpha-beta returns the same move as minimax with about 87% fewer nodes.

## Tests and tools

```bash
python test_ai.py                      # 16 tests
python test_hurdles.py                 # 19 tests (includes optimality checks against reference solvers)
python tools/benchmark_minimax.py      # minimax vs alpha-beta node counts and timings
python tools/make_placeholder_sounds.py
python tools/slice_sheet.py <sprite_sheet.png>   # needs pillow, numpy, scipy
```

Sound effects in `assets/sounds` are generated placeholders; replace them with real files of the same name.
