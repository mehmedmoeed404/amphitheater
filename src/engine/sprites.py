"""
Sprite loading + animation for AMPHITHEATERS.

Assumptions about the art (change them here if your sprites differ):
  * Every animation is either
        - a horizontal strip PNG   (idle.png = frame1|frame2|frame3|...)
        - or a folder of PNG files (idle/idle_01.png, idle_02.png, ...)
  * Every character sprite FACES RIGHT. Facing left is done by flipping.
"""

import os
import re

import pygame


def _natural_key(text):
    # so that frame_2.png sorts before frame_10.png
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", text)]


def _scale(image, scale):
    if scale == 1:
        return image

    w, h = image.get_size()
    # transform.scale = nearest neighbour, keeps pixel art crisp
    return pygame.transform.scale(image, (int(w * scale), int(h * scale)))


def load_strip(path, frame_count, scale=1):
    sheet = pygame.image.load(path).convert_alpha()

    frame_w = sheet.get_width() // frame_count
    frame_h = sheet.get_height()

    frames = []
    for i in range(frame_count):
        frame = sheet.subsurface((i * frame_w, 0, frame_w, frame_h)).copy()
        frames.append(_scale(frame, scale))

    return frames


def load_folder(folder, scale=1):
    names = sorted(
        (f for f in os.listdir(folder) if f.lower().endswith(".png")),
        key=_natural_key,
    )

    return [
        _scale(pygame.image.load(os.path.join(folder, n)).convert_alpha(), scale)
        for n in names
    ]


class Animation:
    """A list of frames played at a given fps (the game runs at a fixed 60 ticks)."""

    def __init__(self, frames, fps=10, loop=True):
        self.frames = frames
        self.flipped = [pygame.transform.flip(f, True, False) for f in frames]
        self.ticks_per_frame = max(1, round(60 / fps))
        self.loop = loop
        self.reset()

    def reset(self):
        self.index = 0
        self.tick = 0
        self.finished = False

    def update(self):
        if self.finished:
            return

        self.tick += 1

        if self.tick >= self.ticks_per_frame:
            self.tick = 0
            self.index += 1

            if self.index >= len(self.frames):
                if self.loop:
                    self.index = 0
                else:
                    self.index = len(self.frames) - 1
                    self.finished = True

    def set_progress(self, progress):
        """Jump to the frame matching progress (0.0 -> 1.0).
        Used to lock the attack animation to the attack timer."""
        progress = max(0.0, min(progress, 0.999))
        self.index = int(progress * len(self.frames))

    def image(self, facing=1):
        return (self.frames if facing == 1 else self.flipped)[self.index]


class Animator:
    """Holds all animations of one fighter and knows which one is playing."""

    def __init__(self, animations, offset=(0, 0), default="idle"):
        self.animations = animations
        self.offset = offset          # (x, y) nudge if feet aren't at the frame bottom
        self.default = default
        self.current = default

    @property
    def animation(self):
        return self.animations[self.current]

    def play(self, name):
        if name not in self.animations:
            name = self.default       # missing animation -> fall back to idle

        if name != self.current:
            self.current = name
            self.animations[name].reset()

    def update(self):
        self.animation.update()

    def draw(self, surface, body_rect, facing, flash=False):
        image = self.animation.image(facing)

        draw_rect = image.get_rect(midbottom=body_rect.midbottom)
        draw_rect.x += self.offset[0] * facing
        draw_rect.y += self.offset[1]

        surface.blit(image, draw_rect)

        if flash:
            # translucent white silhouette on top = "I just got hit" flash
            overlay = pygame.mask.from_surface(image).to_surface(
                setcolor=(255, 255, 255, 170), unsetcolor=(0, 0, 0, 0)
            )
            surface.blit(overlay, draw_rect)


def load_animator(base_folder, config, scale=1, offset=(0, 0)):
    """
    config example:
        {"idle": {"file": "idle.png", "frames": 4, "fps": 6},
         "death": {"file": "death.png", "frames": 6, "fps": 8, "loop": False}}

    "file" can be a .png strip OR a sub-folder of PNG frames.
    Returns None if there is no usable "idle" animation (game then falls back
    to the plain coloured rectangle, so nothing crashes while you're still
    adding art).
    """
    animations = {}

    for name, spec in config.items():
        path = os.path.join(base_folder, spec["file"])

        if not os.path.exists(path):
            print(f"[sprites] missing '{name}' animation: {path}")
            continue

        if os.path.isdir(path):
            frames = load_folder(path, scale)
        else:
            frames = load_strip(path, spec["frames"], scale)

        animations[name] = Animation(
            frames,
            fps=spec.get("fps", 10),
            loop=spec.get("loop", True),
        )

    if "idle" not in animations:
        print(f"[sprites] no idle animation in {base_folder}, using rectangle")
        return None

    return Animator(animations, offset)
