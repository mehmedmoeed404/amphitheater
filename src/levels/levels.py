from dataclasses import dataclass
from typing import Callable

from src.ai.base_agent import BaseAgent
from src.ai.bfs_combat_agent import BFSCombatAgent
from src.ai.utility_astar_agent import UtilityAStarAgent
from src.entities.hurdle import HurdleConfig


@dataclass(frozen=True)
class LevelConfig:
    name: str                              # shown in the HUD
    difficulty: str
    ai_label: str                          # shown under the enemy health bar
    sprite_folder: str                     # assets/sprites/<folder>
    color: tuple                           # fallback colour / debug outline
    agent_factory: Callable[[], BaseAgent]  # new agent every round
    hurdles: HurdleConfig = None            # None = no hurdles in this level
    max_health: int = 100
    damage: int = 10
    speed: int = 5


LEVELS = [
    LevelConfig(
        name="JUSTINIAN", difficulty="EASY", ai_label="BFS",
        sprite_folder="justinian", color=(170, 55, 55),
        agent_factory=lambda: BFSCombatAgent(),
        max_health=80, damage=8, speed=4,
    ),
    LevelConfig(
        name="BELISARIUS", difficulty="MEDIUM", ai_label="A* + UTILITY",
        sprite_folder="belisarius", color=(150, 40, 40),
        agent_factory=lambda: UtilityAStarAgent(),
        max_health=100, damage=10, speed=5,
    ),
]
