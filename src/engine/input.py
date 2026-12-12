import pygame

from src.entities.intent import Intent


class PlayerController:
    """Turns the keyboard into an Intent (same type the AI agents return)."""

    def __init__(self):
        self._attack_queued = False

    def handle_event(self, event):
        # attacks are edge-triggered: one key press = one swing
        if event.type == pygame.KEYDOWN and event.key == pygame.K_j:
            self._attack_queued = True

    def clear(self):
        self._attack_queued = False

    def intent(self, keys):
        intent = Intent(
            move=int(keys[pygame.K_d]) - int(keys[pygame.K_a]),
            jump=bool(keys[pygame.K_SPACE]),
            attack=self._attack_queued,
            block=bool(keys[pygame.K_k]),
        )
        self._attack_queued = False
        return intent
