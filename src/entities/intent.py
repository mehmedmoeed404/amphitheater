from dataclasses import dataclass


@dataclass
class Intent:
    """What a fighter WANTS to do this frame.

    The human (keyboard) and every AI agent produce the same Intent, so the
    Fighter class never needs to know who is controlling it. This is also what
    A*, the utility agent and minimax will return/simulate later.
    """
    move: int = 0          # -1 = left, 0 = stay, 1 = right
    jump: bool = False
    attack: bool = False
    block: bool = False
