import os

import pygame

from src.settings import SOUND_DIR

SOUND_NAMES = ("swing", "hit", "block", "ko", "win")
EXTENSIONS = (".wav", ".ogg", ".mp3")


class Audio:
    """Loads assets/sounds/<name>.wav|ogg|mp3 if present. Missing files or no
    audio device just means silence, never a crash."""

    def __init__(self):
        self.sounds = {}

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except pygame.error:
            return

        for name in SOUND_NAMES:
            for ext in EXTENSIONS:
                path = os.path.join(SOUND_DIR, name + ext)
                if os.path.exists(path):
                    try:
                        self.sounds[name] = pygame.mixer.Sound(path)
                    except pygame.error:
                        pass
                    break

    def play(self, name):
        sound = self.sounds.get(name)
        if sound:
            sound.play()
