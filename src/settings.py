"""Global constants. Import from here instead of redefining them in each file."""
import os

WIDTH, HEIGHT = 960, 540
FPS = 60
GROUND_Y = 450

# project root = folder that contains main.py (this file lives in src/)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
SPRITE_DIR = os.path.join(ASSETS_DIR, "sprites")
SOUND_DIR = os.path.join(ASSETS_DIR, "sounds")

# Colors
BACKGROUND = (35, 24, 26)
ARENA = (105, 75, 59)
GROUND = (190, 151, 108)
WHITE = (235, 220, 200)
RED = (170, 55, 55)
GOLD = (210, 165, 95)
GREEN = (65, 160, 90)
DARK = (45, 35, 35)
