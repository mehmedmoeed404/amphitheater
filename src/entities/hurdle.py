import math
import random
from dataclasses import dataclass

import pygame

from src.settings import GROUND_Y

CELL = 40                 # same grid the AI navigators use
HURDLE_HEIGHT = 64        # jumpable: a jump rises 160px
MIN_CELL, MAX_CELL = 3, 21
SPACING = 80              # at least two free cells between hurdles (room to land)


@dataclass(frozen=True)
class HurdleConfig:
    max_active: int = 1
    warn_frames: int = 60            # telegraph time before it becomes solid
    life: tuple = (300, 420)         # frames it stays solid
    spawn: tuple = (240, 360)        # frames between spawns
    first_delay: int = 120
    wall_chance: float = 0.0         # chance of a 3-cell wall (too wide for the AI to jump)


class Hurdle:
    WARNING, ACTIVE = "warning", "active"

    def __init__(self, rect, warn_frames, life_frames, active=False):
        self.rect = rect
        self.life_frames = life_frames
        self.state = self.ACTIVE if active else self.WARNING
        self.timer = life_frames if active else warn_frames
        self.dead = False

    @property
    def solid(self):
        return self.state == self.ACTIVE

    @property
    def cells(self):
        return (self.rect.left + CELL // 2) // CELL, (self.rect.right - CELL // 2) // CELL

    def update(self, blockers):
        self.timer -= 1

        if self.state == self.WARNING:
            if self.timer <= 0:
                # never materialise inside somebody
                if any(self.rect.colliderect(b) for b in blockers):
                    self.timer = 1
                else:
                    self.state = self.ACTIVE
                    self.timer = self.life_frames
        elif self.timer <= 0:
            self.dead = True

    def draw(self, surface):
        r = self.rect

        if self.state == self.WARNING:
            pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 90)
            overlay = pygame.Surface(r.size, pygame.SRCALPHA)
            overlay.fill((200, 80, 60, int(40 + 70 * pulse)))
            surface.blit(overlay, r)
            for x in range(r.left, r.right, 12):               # dashed outline
                pygame.draw.line(surface, (225, 120, 90), (x, r.top), (min(x + 6, r.right), r.top), 2)
                pygame.draw.line(surface, (225, 120, 90), (x, r.bottom - 2), (min(x + 6, r.right), r.bottom - 2), 2)
            pygame.draw.line(surface, (225, 120, 90), r.topleft, r.bottomleft, 2)
            pygame.draw.line(surface, (225, 120, 90), r.topright, r.bottomright, 2)
            return

        fading = self.timer < 60 and (self.timer // 6) % 2 == 0   # blinks before vanishing
        body = (125, 105, 90) if fading else (92, 74, 64)
        pygame.draw.rect(surface, body, r)
        for y in range(r.top + 16, r.bottom, 16):                 # brick lines
            pygame.draw.line(surface, (62, 48, 42), (r.left, y), (r.right, y), 1)
        pygame.draw.rect(surface, (170, 140, 110), (r.left, r.top, r.width, 5))
        pygame.draw.rect(surface, (45, 35, 32), r, 2)


class HurdleManager:
    """Spawns hurdles (telegraph -> solid -> vanish) and tells everyone which are solid."""

    def __init__(self, config=None, seed=None):
        self.cfg = config or HurdleConfig(max_active=0)
        self.rng = random.Random(seed)
        self.hurdles = []
        self.timer = self.cfg.first_delay

    # ------------------------------------------------------------- queries

    def solids(self):
        return [h.rect for h in self.hurdles if h.solid]

    # ------------------------------------------------------------ updating

    def update(self, fighters):
        rects = [f.rect for f in fighters]

        for h in self.hurdles:
            h.update(rects)
        self.hurdles = [h for h in self.hurdles if not h.dead]

        if self.cfg.max_active <= 0:
            return

        self.timer -= 1
        if self.timer <= 0 and len(self.hurdles) < self.cfg.max_active:
            self._spawn(fighters)
            self.timer = self.rng.randint(*self.cfg.spawn)

    def _spawn(self, fighters):
        rng, cfg = self.rng, self.cfg
        width_cells = 3 if rng.random() < cfg.wall_chance else rng.choice((1, 2))
        xs = sorted(f.rect.centerx for f in fighters)

        for _ in range(16):
            if rng.random() < 0.8 and xs[-1] - xs[0] > 240:     # usually between the fighters
                x = rng.uniform(xs[0] + 100, xs[-1] - 100 - width_cells * CELL)
                first = round((x + CELL / 2) / CELL)
            else:
                first = rng.randint(MIN_CELL, MAX_CELL)

            if first < MIN_CELL or first + width_cells - 1 > MAX_CELL:
                continue

            rect = pygame.Rect(first * CELL - CELL // 2, GROUND_Y - HURDLE_HEIGHT,
                               width_cells * CELL, HURDLE_HEIGHT)

            if any(rect.inflate(2 * SPACING, 0).colliderect(h.rect) for h in self.hurdles):
                continue
            if any(rect.inflate(60, 0).colliderect(f.rect) for f in fighters):
                continue

            life = rng.randint(*cfg.life)
            self.hurdles.append(Hurdle(rect, cfg.warn_frames, life))
            return True

        return False

    # ------------------------------------------------------- for tests/demos

    def add_fixed(self, first_cell, width_cells=1, life=10 ** 9):
        """A hurdle that is solid immediately (cells are 40px, cell n is centred on x = 40n)."""
        rect = pygame.Rect(first_cell * CELL - CELL // 2, GROUND_Y - HURDLE_HEIGHT,
                           width_cells * CELL, HURDLE_HEIGHT)
        h = Hurdle(rect, 0, life, active=True)
        self.hurdles.append(h)
        return h

    def draw(self, surface):
        for h in self.hurdles:
            h.draw(surface)
