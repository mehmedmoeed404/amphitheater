from src.entities.intent import Intent


class BaseAgent:
    """Every AI opponent implements decide(); that's the whole contract.

    `hurdles` is the HurdleManager (or None). Agents call hurdles.solids() to
    see which hurdles are solid right now.
    """

    label = "AGENT"

    def decide(self, me, opponent, hurdles=None) -> Intent:
        raise NotImplementedError

    def debug_draw(self, surface):
        """Optional: draw the agent's thinking (explored nodes, tree stats...)."""
        pass
