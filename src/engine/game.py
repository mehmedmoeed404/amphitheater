import random
from enum import Enum, auto

import pygame

from src.engine import ui
from src.engine.audio import Audio
from src.engine.input import PlayerController
from src.entities.fighter import ATTACK_FRAMES, Fighter
from src.entities.hurdle import HurdleManager
from src.entities.intent import Intent
from src.levels.levels import LEVELS
from src.settings import (
    FPS, GOLD, GREEN, HEIGHT, RED, WHITE, WIDTH, BACKGROUND,
)

INTRO_FRAMES = 120     # "LEVEL 1 ... FIGHT!" banner
END_DELAY = 80         # let the death animation play before showing the prompt


class State(Enum):
    MENU = auto()
    INTRO = auto()
    FIGHT = auto()
    ROUND_END = auto()
    VICTORY = auto()


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("AMPHITHEATERS | Human vs AI")

        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.canvas = pygame.Surface((WIDTH, HEIGHT))   # drawn here, then shaken onto the screen
        self.clock = pygame.time.Clock()

        self.font_big = pygame.font.Font(None, 84)
        self.font = pygame.font.Font(None, 34)
        self.font_small = pygame.font.Font(None, 24)

        self.audio = Audio()
        self.controller = PlayerController()

        self.running = True
        self.state = State.MENU
        self.level_index = 0
        self.result = None            # "win" | "lose" | "draw"
        self.timer = 0

        self.hitstop = 0              # freeze frames on impact
        self.shake = 0                # screen shake strength in px

        self.show_hitboxes = False    # F1
        self.show_ai_debug = True     # F2

        self.player = self.enemy = self.agent = None
        self.hurdles = HurdleManager()

    # ------------------------------------------------------------ flow

    @property
    def level(self):
        return LEVELS[self.level_index]

    def start_level(self, index):
        self.level_index = index
        cfg = self.level

        self.player = Fighter(150, "THORFIN", WHITE, sprite_folder="thorfin")
        self.enemy = Fighter(
            750, cfg.name, cfg.color, sprite_folder=cfg.sprite_folder,
            speed=cfg.speed, damage=cfg.damage, max_health=cfg.max_health,
        )
        self.agent = cfg.agent_factory()
        self.hurdles = HurdleManager(cfg.hurdles)

        self.player.face_opponent(self.enemy)
        self.enemy.face_opponent(self.player)

        self.controller.clear()
        self.hitstop = 0
        self.shake = 0
        self.result = None
        self.timer = INTRO_FRAMES
        self.state = State.INTRO

    def go_to_menu(self):
        self.state = State.MENU

    def run(self):
        while self.running:
            self.clock.tick(FPS)
            self.handle_events()
            self.update()
            self.draw()

        pygame.quit()

    # ---------------------------------------------------------- events

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            if event.type != pygame.KEYDOWN:
                continue

            key = event.key

            if key == pygame.K_F1:
                self.show_hitboxes = not self.show_hitboxes
            elif key == pygame.K_F2:
                self.show_ai_debug = not self.show_ai_debug
            elif key == pygame.K_F3:
                if self.agent is not None and hasattr(self.agent, "toggle_mode"):
                    self.agent.toggle_mode()

            elif key == pygame.K_ESCAPE:
                if self.state == State.MENU:
                    self.running = False
                else:
                    self.go_to_menu()

            elif self.state == State.MENU:
                if key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.start_level(0)

            elif key == pygame.K_r and self.state in (
                State.INTRO, State.FIGHT, State.ROUND_END
            ):
                self.start_level(self.level_index)          # retry this level

            elif self.state == State.ROUND_END and self.timer <= 0:
                if key == pygame.K_RETURN:
                    if self.result == "win":
                        if self.level_index + 1 < len(LEVELS):
                            self.start_level(self.level_index + 1)
                        else:
                            self.state = State.VICTORY
                    else:
                        self.start_level(self.level_index)

            elif self.state == State.VICTORY and key == pygame.K_RETURN:
                self.go_to_menu()

            if self.state == State.FIGHT:
                self.controller.handle_event(event)

    # ---------------------------------------------------------- update

    def update(self):
        self.shake = max(0, self.shake - 1)

        if self.state in (State.FIGHT, State.ROUND_END) and self.hitstop > 0:
            self.hitstop -= 1
            return

        if self.state == State.INTRO:
            self.step_fighters(Intent(), Intent())
            self.tick_fighters()
            self.timer -= 1
            if self.timer <= 0:
                self.state = State.FIGHT

        elif self.state == State.FIGHT:
            self.update_fight()

        elif self.state == State.ROUND_END:
            self.step_fighters(Intent(), Intent())
            self.tick_fighters()
            self.timer -= 1

    def update_fight(self):
        self.hurdles.update([self.player, self.enemy])

        player_intent = self.controller.intent(pygame.key.get_pressed())
        enemy_intent = self.agent.decide(self.enemy, self.player, self.hurdles)

        self.step_fighters(player_intent, enemy_intent)
        self.resolve_combat()
        self.tick_fighters()

        if self.player.dead or self.enemy.dead:
            self.end_round()

    def step_fighters(self, player_intent, enemy_intent):
        solids = self.hurdles.solids()

        for fighter, intent, other in (
            (self.player, player_intent, self.enemy),
            (self.enemy, enemy_intent, self.player),
        ):
            was_idle = fighter.attack_timer == 0
            fighter.act(intent, other, solids)

            if was_idle and fighter.attack_timer == ATTACK_FRAMES:
                self.audio.play("swing")

    def tick_fighters(self):
        self.player.tick()
        self.enemy.tick()

    def resolve_combat(self):
        # decide BOTH hits before applying either, so trades are fair
        solids = self.hurdles.solids()
        swings = [
            (self.player, self.enemy, self.player.hit_check(self.enemy, solids)),
            (self.enemy, self.player, self.enemy.hit_check(self.player, solids)),
        ]

        for attacker, victim, landed in swings:
            if not landed:
                continue

            outcome = attacker.land_hit(victim)

            if victim.dead:
                self.hitstop, self.shake = 10, 10
                self.audio.play("ko")
            elif outcome == "block":
                self.hitstop, self.shake = 2, 2
                self.audio.play("block")
            else:
                self.hitstop, self.shake = 4, 6
                self.audio.play("hit")

    def end_round(self):
        if self.player.dead and self.enemy.dead:
            self.result = "draw"
        elif self.player.dead:
            self.result = "lose"
        else:
            self.result = "win"
            self.audio.play("win")

        self.state = State.ROUND_END
        self.timer = END_DELAY

    # ------------------------------------------------------------ draw

    def draw(self):
        c = self.canvas

        if self.state == State.MENU:
            self.draw_menu(c)
        elif self.state == State.VICTORY:
            self.draw_scene(c)
            ui.dim(c, 190)
            self.draw_victory(c)
        else:
            self.draw_scene(c)
            if self.state == State.INTRO:
                self.draw_intro(c)
            elif self.state == State.ROUND_END and self.timer <= 0:
                self.draw_round_end(c)

        offset = (
            (random.randint(-self.shake, self.shake),
             random.randint(-self.shake, self.shake))
            if self.shake else (0, 0)
        )
        self.screen.fill(BACKGROUND)
        self.screen.blit(c, offset)
        pygame.display.flip()

    def draw_scene(self, c):
        ui.draw_arena(c)
        self.hurdles.draw(c)

        if self.show_ai_debug:
            self.agent.debug_draw(c)

        self.player.draw(c, self.show_hitboxes)
        self.enemy.draw(c, self.show_hitboxes)

        ui.draw_health_bar(c, 30, 35, self.player, GREEN)
        ui.draw_health_bar(c, 630, 35, self.enemy, RED)

        ui.draw_text(c, self.font, "THORFIN", WHITE, (30, 10))
        ui.draw_text(c, self.font, self.enemy.name, WHITE, (630, 10))
        ui.draw_text(
            c, self.font_small,
            f"{self.level.difficulty} - {self.level.ai_label}",
            GOLD, (630, 62),
        )
        ui.draw_text(
            c, self.font_small,
            f"LEVEL {self.level_index + 1} / {len(LEVELS)}",
            WHITE, (WIDTH // 2, 18), anchor="midtop",
        )
        ui.draw_text(
            c, self.font_small,
            "A/D: Move | SPACE: Jump | J: Attack | K: Block | R: Restart | "
            "F1/F2/F3: Debug | ESC: Menu",
            WHITE, (WIDTH // 2, 505), anchor="midtop",
        )

    def draw_menu(self, c):
        ui.draw_arena(c)
        ui.draw_text(c, self.font_big, "AMPHITHEATERS", GOLD,
                     (WIDTH // 2, 90), anchor="midtop")
        ui.draw_text(c, self.font, "Thorfin vs the AI", WHITE,
                     (WIDTH // 2, 170), anchor="midtop")

        y = 235
        for i, lvl in enumerate(LEVELS, start=1):
            ui.draw_text(
                c, self.font,
                f"{i}.  {lvl.name}  -  {lvl.difficulty}  -  {lvl.ai_label}",
                WHITE, (WIDTH // 2, y), anchor="midtop",
            )
            y += 40

        if (pygame.time.get_ticks() // 500) % 2 == 0:
            ui.draw_text(c, self.font, "PRESS ENTER TO START", GOLD,
                         (WIDTH // 2, 400), anchor="midtop")

        ui.draw_text(
            c, self.font_small,
            "A/D: Move | SPACE: Jump | J: Attack | K: Block | ESC: Quit",
            WHITE, (WIDTH // 2, 495), anchor="midtop",
        )

    def draw_intro(self, c):
        ui.dim(c, 90)
        ui.draw_text(c, self.font_big, f"LEVEL {self.level_index + 1}", GOLD,
                     (WIDTH // 2, 150), anchor="midtop")
        ui.draw_text(
            c, self.font,
            f"vs {self.level.name}  ({self.level.difficulty})",
            WHITE, (WIDTH // 2, 235), anchor="midtop",
        )

        if self.timer < 40:
            ui.draw_text(c, self.font_big, "FIGHT!", RED,
                         (WIDTH // 2, 290), anchor="midtop")

    def draw_round_end(self, c):
        ui.dim(c, 140)

        if self.result == "win":
            title, color = "VICTORY", GOLD
            last = self.level_index + 1 >= len(LEVELS)
            prompt = ("ENTER: claim the arena" if last
                      else f"ENTER: next opponent - {LEVELS[self.level_index + 1].name}")
        elif self.result == "draw":
            title, color = "DOUBLE KO", WHITE
            prompt = "ENTER: rematch"
        else:
            title, color = "DEFEATED", RED
            prompt = "ENTER: try again"

        ui.draw_text(c, self.font_big, title, color,
                     (WIDTH // 2, 170), anchor="midtop")
        ui.draw_text(c, self.font, prompt, WHITE,
                     (WIDTH // 2, 270), anchor="midtop")
        ui.draw_text(c, self.font_small, "R: restart level | ESC: menu", WHITE,
                     (WIDTH // 2, 315), anchor="midtop")

    def draw_victory(self, c):
        ui.draw_text(c, self.font_big, "AMPHITHEATER CONQUERED", GOLD,
                     (WIDTH // 2, 150), anchor="midtop")
        ui.draw_text(c, self.font, "Justinian, Belisarius and Constantine have fallen.",
                     WHITE, (WIDTH // 2, 250), anchor="midtop")
        ui.draw_text(c, self.font, "ENTER: main menu", WHITE,
                     (WIDTH // 2, 310), anchor="midtop")
