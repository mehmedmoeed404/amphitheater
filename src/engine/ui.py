import pygame

from src.settings import (
    ARENA, BACKGROUND, DARK, GROUND, GROUND_Y, HEIGHT, WHITE, WIDTH,
)


def draw_text(surface, font, text, color, pos, anchor="topleft", shadow=True):
    image = font.render(text, True, color)
    rect = image.get_rect(**{anchor: pos})

    if shadow:
        shade = font.render(text, True, (15, 10, 10))
        surface.blit(shade, rect.move(2, 2))

    surface.blit(image, rect)
    return rect


def draw_arena(surface):
    surface.fill(BACKGROUND)
    pygame.draw.rect(surface, ARENA, (0, GROUND_Y, WIDTH, HEIGHT - GROUND_Y))
    pygame.draw.line(surface, GROUND, (0, GROUND_Y), (WIDTH, GROUND_Y), 5)
    pygame.draw.line(surface, (85, 55, 48), (0, 120), (WIDTH, 120), 2)


def draw_health_bar(surface, x, y, fighter, color):
    width, height = 300, 22

    pygame.draw.rect(surface, DARK, (x, y, width, height))
    health_width = int(width * fighter.health / fighter.max_health)
    pygame.draw.rect(surface, color, (x, y, health_width, height))
    pygame.draw.rect(surface, WHITE, (x, y, width, height), 2)


def dim(surface, alpha=150):
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    overlay.fill((10, 6, 8, alpha))
    surface.blit(overlay, (0, 0))
