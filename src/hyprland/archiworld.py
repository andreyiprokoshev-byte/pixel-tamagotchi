#!/usr/bin/env python3
"""
ArchiWorld — Fullscreen Linux-themed Pixel MMORPG for Hyprnest Tamagotchi.
Explore /home, /var/forest, /etc/caverns, /root/citadel as your unique
machine-bound monochrome Arch Linux Penguin alongside your equipped Pokémon.
Open chests for coins & wearable gear, battle & catch 108 Pokémon, complete quests!
"""
import math
import os
import random
import sys
import time
from pathlib import Path

import pygame
from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import engine

# Internal crisp retro-HD resolution (scaled cleanly to fullscreen!)
VW, VH = 960, 540
TILE = 32
MAP_W, MAP_H = 72, 52

# Everforest / Linux terminal palette
BG_DARK   = (24, 29, 32)
PANEL_BG  = (30, 35, 38)
PANEL_HI  = (45, 53, 59)
BORDER    = (74, 88, 92)
TEXT_MAIN = (211, 198, 170)
TEXT_DIM  = (133, 146, 137)
ACCENT    = (131, 192, 146)
GOLD      = (219, 188, 127)
RED       = (230, 126, 128)
CYAN      = (127, 187, 179)
PURPLE    = (214, 153, 182)
WHITE     = (245, 245, 245)

RARITY_COL = {
    "common":    (167, 192, 128),
    "rare":      (127, 187, 179),
    "epic":      (214, 153, 182),
    "legendary": (219, 188, 127),
}

# Tile IDs
T_GRASS       = 0
T_PATH        = 1
T_TREE        = 2
T_WATER       = 3
T_TALL_GRASS  = 4
T_STONE_FLOOR = 5
T_STONE_WALL  = 6
T_CRYSTAL     = 7
T_CAVE_GRASS  = 8
T_CIT_FLOOR   = 9
T_CIT_WALL    = 10
T_CIT_GRASS   = 11
T_SHRINE      = 12
T_ARCH_FOUNT  = 13
T_BRIDGE      = 14

SOLID_TILES = {T_TREE, T_WATER, T_STONE_WALL, T_CRYSTAL, T_CIT_WALL, T_ARCH_FOUNT}
ENCOUNTER_TILES = {T_TALL_GRASS, T_CAVE_GRASS, T_CIT_GRASS}

ZONE_META = {
    "home":    {"name": "/home",         "sub": "Деревня Пингвинов (безопасно)", "lv": (1, 1),  "col": ACCENT},
    "forest":  {"name": "/var/forest",   "sub": "Лес Пакетов (Lv. 1-5)",         "lv": (1, 5),  "col": (167, 192, 128)},
    "caverns": {"name": "/etc/caverns",  "sub": "Пещеры Конфигов (Lv. 5-9)",     "lv": (5, 9),  "col": CYAN},
    "citadel": {"name": "/root/citadel", "sub": "Цитадель Ядра (Lv. 9-15)",      "lv": (9, 15), "col": RED},
}

ELEMENT_STRONG = {
    "Огонь": "Трава", "Трава": "Вода", "Вода": "Огонь",
    "Электро": "Вода", "Лёд": "Дракон", "Дракон": "Дракон",
    "Тьма": "Психика", "Психика": "Яд", "Камень": "Огонь",
    "Земля": "Электро", "Сталь": "Лёд", "Призрак": "Психика",
}


def pil_to_surface(pil_img: Image.Image) -> pygame.Surface:
    rgba = pil_img.convert("RGBA")
    return pygame.image.fromstring(rgba.tobytes(), rgba.size, "RGBA").convert_alpha()


def get_zone_at(tx: int, ty: int) -> str:
    if tx < 36 and ty < 26:
        return "home"
    if tx >= 36 and ty < 26:
        return "forest"
    if tx < 36 and ty >= 26:
        return "caverns"
    return "citadel"


def load_font(size: int, bold: bool = False) -> pygame.font.Font:
    candidates = [
        "/home/v1rus/.local/share/fonts/DroidSansMonoDotted.ttf",
        "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    ]
    for p in candidates:
        if os.path.isfile(p):
            f = pygame.font.Font(p, size)
            f.set_bold(bold)
            return f
    return pygame.font.SysFont("monospace", size, bold=bold)


def build_tile_surfaces() -> dict:
    """Procedural crisp 32x32 pixel-art tiles in Everforest/Linux aesthetic."""
    tiles = {}

    def make(base, fn=None):
        s = pygame.Surface((TILE, TILE))
        s.fill(base)
        if fn:
            fn(s)
        return s

    def grass_fn(s):
        for x, y, c in [(4, 6, (56, 72, 60)), (18, 12, (64, 82, 66)), (25, 24, (56, 72, 60)), (9, 22, (66, 86, 68))]:
            pygame.draw.rect(s, c, (x, y, 2, 4))
    tiles[T_GRASS] = make((46, 59, 51), grass_fn)

    def path_fn(s):
        for x, y in [(4, 5), (14, 10), (24, 18), (8, 25), (20, 4)]:
            pygame.draw.rect(s, (88, 82, 68), (x, y, 4, 2))
            pygame.draw.rect(s, (112, 104, 86), (x, y, 2, 2))
    tiles[T_PATH] = make((98, 91, 76), path_fn)

    def tree_fn(s):
        s.fill((40, 52, 45))
        pygame.draw.rect(s, (74, 54, 42), (13, 21, 6, 9))
        pygame.draw.polygon(s, (34, 62, 49), [(16, 2), (4, 15), (28, 15)])
        pygame.draw.polygon(s, (44, 78, 60), [(16, 6), (5, 20), (27, 20)])
        pygame.draw.polygon(s, (62, 102, 76), [(16, 10), (7, 23), (25, 23)])
        pygame.draw.rect(s, (131, 192, 146), (14, 7, 2, 2))
    tiles[T_TREE] = make((40, 52, 45), tree_fn)

    def water_fn(s):
        for y in (6, 16, 24):
            pygame.draw.rect(s, (72, 118, 128), (4 + (y % 5), y, 10, 2))
            pygame.draw.rect(s, (127, 187, 179), (18, y + 2, 8, 2))
    tiles[T_WATER] = make((44, 76, 88), water_fn)

    def tall_grass_fn(s):
        s.fill((42, 58, 48))
        for bx in range(2, 30, 5):
            pygame.draw.rect(s, (78, 128, 88), (bx, 10, 3, 18))
            pygame.draw.rect(s, (112, 168, 114), (bx, 8, 2, 8))
            pygame.draw.rect(s, (52, 88, 62), (bx + 2, 14, 2, 14))
    tiles[T_TALL_GRASS] = make((42, 58, 48), tall_grass_fn)

    def stone_floor_fn(s):
        pygame.draw.rect(s, (48, 55, 62), (2, 2, 13, 13))
        pygame.draw.rect(s, (52, 60, 68), (17, 17, 13, 13))
        pygame.draw.rect(s, (38, 44, 50), (17, 2, 13, 13))
    tiles[T_STONE_FLOOR] = make((42, 48, 54), stone_floor_fn)

    def stone_wall_fn(s):
        pygame.draw.rect(s, (32, 37, 42), (0, 0, 32, 32))
        pygame.draw.rect(s, (56, 64, 72), (2, 2, 28, 12))
        pygame.draw.rect(s, (44, 50, 58), (2, 16, 13, 14))
        pygame.draw.rect(s, (48, 55, 64), (17, 16, 13, 14))
    tiles[T_STONE_WALL] = make((30, 34, 38), stone_wall_fn)

    def crystal_fn(s):
        s.fill((36, 42, 48))
        pygame.draw.polygon(s, (72, 142, 152), [(16, 3), (8, 24), (24, 24)])
        pygame.draw.polygon(s, (127, 206, 204), [(16, 5), (12, 22), (18, 22)])
        pygame.draw.polygon(s, (210, 245, 240), [(15, 7), (14, 15), (17, 15)])
    tiles[T_CRYSTAL] = make((36, 42, 48), crystal_fn)

    def cave_grass_fn(s):
        s.fill((40, 48, 54))
        for bx in range(3, 29, 6):
            pygame.draw.polygon(s, (88, 152, 156), [(bx + 2, 9), (bx, 26), (bx + 4, 26)])
            pygame.draw.rect(s, (148, 214, 210), (bx + 1, 10, 2, 5))
    tiles[T_CAVE_GRASS] = make((40, 48, 54), cave_grass_fn)

    def cit_floor_fn(s):
        pygame.draw.rect(s, (34, 32, 40), (1, 1, 30, 30))
        pygame.draw.line(s, (46, 58, 52), (0, 16), (32, 16), 1)
        pygame.draw.line(s, (46, 58, 52), (16, 0), (16, 32), 1)
        pygame.draw.rect(s, (72, 118, 92), (15, 15, 2, 2))
    tiles[T_CIT_FLOOR] = make((28, 26, 34), cit_floor_fn)

    def cit_wall_fn(s):
        pygame.draw.rect(s, (20, 18, 24), (0, 0, 32, 32))
        pygame.draw.rect(s, (44, 38, 52), (2, 2, 28, 26))
        pygame.draw.rect(s, (230, 126, 128), (6, 10, 20, 2))
        pygame.draw.rect(s, (219, 188, 127), (14, 6, 4, 10))
    tiles[T_CIT_WALL] = make((20, 18, 24), cit_wall_fn)

    def cit_grass_fn(s):
        s.fill((30, 26, 36))
        for bx in range(3, 29, 6):
            pygame.draw.rect(s, (162, 74, 86), (bx, 11, 3, 15))
            pygame.draw.rect(s, (230, 126, 128), (bx + 1, 9, 2, 6))
    tiles[T_CIT_GRASS] = make((30, 26, 36), cit_grass_fn)

    def shrine_fn(s):
        s.fill((98, 91, 76))
        pygame.draw.rect(s, (62, 74, 72), (4, 4, 24, 24))
        pygame.draw.rect(s, (131, 192, 146), (13, 7, 6, 18))
        pygame.draw.rect(s, (131, 192, 146), (7, 13, 18, 6))
        pygame.draw.rect(s, (220, 245, 224), (15, 10, 2, 12))
    tiles[T_SHRINE] = make((98, 91, 76), shrine_fn)

    def arch_fount_fn(s):
        s.fill((44, 76, 88))
        pygame.draw.rect(s, (160, 166, 170), (2, 2, 28, 28), 3)
        pygame.draw.polygon(s, (240, 240, 240), [(16, 6), (8, 25), (13, 25), (16, 19), (19, 25), (24, 25)])
    tiles[T_ARCH_FOUNT] = make((44, 76, 88), arch_fount_fn)

    def bridge_fn(s):
        s.fill((96, 74, 54))
        for y in range(2, 32, 6):
            pygame.draw.line(s, (64, 48, 34), (0, y), (32, y), 2)
        pygame.draw.rect(s, (130, 102, 72), (0, 0, 32, 3))
        pygame.draw.rect(s, (130, 102, 72), (0, 29, 32, 3))
    tiles[T_BRIDGE] = make((96, 74, 54), bridge_fn)

    return tiles


def build_world_map():
    """Creates a rich 72x52 world split into 4 interconnected Linux zones."""
    grid = [[T_GRASS for _ in range(MAP_W)] for _ in range(MAP_H)]
    rng = random.Random(42069)

    for y in range(MAP_H):
        for x in range(MAP_W):
            z = get_zone_at(x, y)
            if z == "home":
                grid[y][x] = T_GRASS
            elif z == "forest":
                grid[y][x] = T_GRASS
            elif z == "caverns":
                grid[y][x] = T_STONE_FLOOR
            else:
                grid[y][x] = T_CIT_FLOOR

    # Outer borders
    for x in range(MAP_W):
        grid[0][x] = grid[1][x] = T_TREE if x < 36 else T_TREE
        grid[MAP_H - 1][x] = grid[MAP_H - 2][x] = T_STONE_WALL if x < 36 else T_CIT_WALL
    for y in range(MAP_H):
        grid[y][0] = grid[y][1] = T_TREE if y < 26 else T_STONE_WALL
        grid[y][MAP_W - 1] = grid[y][MAP_W - 2] = T_TREE if y < 26 else T_CIT_WALL

    # Zone dividers (with wide gateways!)
    for y in range(MAP_H):
        if not (11 <= y <= 14 or 37 <= y <= 40):
            grid[y][35] = T_WATER if y < 26 else T_CIT_WALL
            grid[y][36] = T_WATER if y < 26 else T_CIT_WALL
        else:
            if y < 26:
                grid[y][35] = T_BRIDGE
                grid[y][36] = T_BRIDGE
            else:
                grid[y][35] = T_PATH
                grid[y][36] = T_PATH

    for x in range(MAP_W):
        if not (16 <= x <= 19 or 52 <= x <= 55):
            grid[25][x] = T_STONE_WALL if x < 36 else T_CIT_WALL
            grid[26][x] = T_STONE_WALL if x < 36 else T_CIT_WALL
        else:
            grid[25][x] = T_PATH
            grid[26][x] = T_PATH

    # Main roads connecting all 4 zones
    for x in range(8, 64):
        grid[12][x] = grid[13][x] = T_BRIDGE if grid[12][x] == T_BRIDGE else T_PATH
    for y in range(8, 44):
        grid[y][17] = grid[y][18] = T_PATH
    for x in range(17, 56):
        grid[38][x] = grid[39][x] = T_PATH
    for y in range(12, 42):
        grid[y][53] = grid[y][54] = T_PATH

    # /home plaza (central fountain + healing shrine)
    for y in range(10, 16):
        for x in range(15, 22):
            grid[y][x] = T_PATH
    grid[12][17] = T_ARCH_FOUNT
    grid[12][18] = T_ARCH_FOUNT
    grid[9][15] = T_SHRINE
    grid[9][21] = T_SHRINE

    # Decorative trees in /home
    for tx, ty in [(5, 5), (6, 5), (8, 4), (27, 5), (29, 6), (6, 20), (10, 21), (26, 20), (30, 19), (28, 10)]:
        grid[ty][tx] = T_TREE

    # /var/forest — tall grass patches + pine clusters
    for gx, gy, gw, gh in [(39, 4, 8, 5), (56, 4, 10, 6), (40, 16, 9, 6), (57, 16, 10, 6)]:
        for y in range(gy, gy + gh):
            for x in range(gx, gx + gw):
                grid[y][x] = T_TALL_GRASS
    for _ in range(38):
        tx, ty = rng.randint(38, 69), rng.randint(3, 23)
        if grid[ty][tx] == T_GRASS and abs(ty - 12) > 2 and abs(tx - 53) > 2:
            grid[ty][tx] = T_TREE

    # /etc/caverns — glowing crystal patches + walls
    for gx, gy, gw, gh in [(4, 29, 9, 6), (22, 29, 9, 6), (5, 42, 9, 6), (22, 42, 9, 6)]:
        for y in range(gy, gy + gh):
            for x in range(gx, gx + gw):
                grid[y][x] = T_CAVE_GRASS
    for _ in range(32):
        tx, ty = rng.randint(3, 33), rng.randint(28, 48)
        if grid[ty][tx] == T_STONE_FLOOR and abs(tx - 17) > 2 and abs(ty - 38) > 2:
            grid[ty][tx] = T_CRYSTAL if rng.random() < 0.55 else T_STONE_WALL

    # /root/citadel — corrupted tall grass + obsidian pillars + Boss Arena
    for gx, gy, gw, gh in [(39, 29, 9, 5), (58, 29, 9, 5), (39, 43, 9, 5)]:
        for y in range(gy, gy + gh):
            for x in range(gx, gx + gw):
                grid[y][x] = T_CIT_GRASS
    for px, py in [(48, 33), (59, 33), (48, 45), (59, 45), (43, 36), (65, 36)]:
        grid[py][px] = T_CIT_WALL

    return grid


def build_chests() -> list:
    """15 chests across all 4 Linux zones (Wooden, Silver, Golden)."""
    specs = [
        # /home (starter wooden chest)
        (11, 7,  "wooden", "Стартовый сундук /home"),
        # /var/forest
        (42, 6,  "wooden", "Сундук пакетов"),
        (63, 6,  "wooden", "Лесной тайник"),
        (43, 20, "silver", "Серебряный тайник /var"),
        (65, 20, "silver", "Сундук сборки"),
        (50, 5,  "wooden", "Сундук кэша"),
        # /etc/caverns
        (7,  31, "silver", "Кристальный сундук"),
        (28, 31, "silver", "Конфиг-сейф /etc"),
        (8,  45, "golden", "Золотой сундук глубин"),
        (28, 45, "silver", "Сундук демонов"),
        (14, 34, "wooden", "Старый архив"),
        # /root/citadel
        (42, 31, "golden", "Золотой сундук ядра"),
        (64, 31, "golden", "Сейф суперпользователя"),
        (42, 46, "golden", "Реликвия /root"),
        (64, 44, "golden", "Тронный сундук"),
    ]
    out = []
    for i, (tx, ty, tier, label) in enumerate(specs):
        out.append({
            "id": i, "tx": tx, "ty": ty, "tier": tier, "label": label,
            "opened_at": 0.0, "respawn": 75.0 if tier == "wooden" else (95.0 if tier == "silver" else 120.0),
        })
    return out


def build_npcs() -> list:
    """Ambient MMO monochrome penguins + helpful Linux NPCs."""
    return [
        {"name": "pacman_dev",  "tx": 13.0, "ty": 11.0, "home": (13, 11), "role": "merchant",
         "lines": ["Открой сундуки — там монеты и редкая одежда!", "Клавиша I — гардероб, надевай лут на питомца!", "pacman -Syu прошел без единой ошибки!"]},
        {"name": "systemd_owl", "tx": 22.0, "ty": 11.0, "home": (22, 11), "role": "elder",
         "lines": ["Добро пожаловать в ArchiWorld!", "Иди на восток в /var/forest или на юг в /etc/caverns.", "В /root/citadel ждет босс KERNEL PANIC!"]},
        {"name": "root_cat",    "tx": 46.0, "ty": 12.0, "home": (46, 12), "role": "player",
         "lines": ["Только что выбил Плащ Ядра из золотого сундука!", "В высокой траве водятся редкие покемоны.", "Не забывай лечиться у алтаря в /home!"]},
        {"name": "vim_wizard",  "tx": 20.0, "ty": 36.0, "home": (20, 36), "role": "player",
         "lines": ["Помогите выйти из vim... :wq", "В /etc/caverns полно серебряных сундуков!", "Снаряжение дает реальный бонус к ATK и HP!"]},
        {"name": "hypr_fox",    "tx": 55.0, "ty": 18.0, "home": (55, 18), "role": "player",
         "lines": ["Твой пингвин уникальный на каждый ПК!", "Лови новых покемонов — всего их 108 видов."]},
        {"name": "tty_ghost",   "tx": 48.0, "ty": 39.0, "home": (48, 39), "role": "player",
         "lines": ["Осторожно! Дальше на востоке босс Kernel Panic!", "За босса дают 300+ G и эпическую/легендарную одежду."]},
    ]


def build_roaming_wilds() -> list:
    """Visible roaming wild Pokémon + Boss Kernel Panic."""
    return [
        {"id": 0, "sid": 24,  "tx": 47.0, "ty": 7.0,  "home": (47, 7),  "lv": 3,  "boss": False, "dead_at": 0.0},
        {"id": 1, "sid": 0,   "tx": 60.0, "ty": 10.0, "home": (60, 10), "lv": 4,  "boss": False, "dead_at": 0.0},
        {"id": 2, "sid": 15,  "tx": 46.0, "ty": 19.0, "home": (46, 19), "lv": 5,  "boss": False, "dead_at": 0.0},
        {"id": 3, "sid": 62,  "tx": 11.0, "ty": 33.0, "home": (11, 33), "lv": 7,  "boss": False, "dead_at": 0.0},
        {"id": 4, "sid": 38,  "tx": 26.0, "ty": 34.0, "home": (26, 34), "lv": 8,  "boss": False, "dead_at": 0.0},
        {"id": 5, "sid": 75,  "tx": 12.0, "ty": 45.0, "home": (12, 45), "lv": 9,  "boss": False, "dead_at": 0.0},
        {"id": 6, "sid": 52,  "tx": 44.0, "ty": 33.0, "home": (44, 33), "lv": 11, "boss": False, "dead_at": 0.0},
        {"id": 7, "sid": 95,  "tx": 62.0, "ty": 34.0, "home": (62, 34), "lv": 12, "boss": False, "dead_at": 0.0},
        # BOSS: KERNEL PANIC in /root/citadel!
        {"id": 99, "sid": 107, "tx": 60.0, "ty": 43.0, "home": (60, 43), "lv": 14, "boss": True,  "dead_at": 0.0},
    ]


class ArchiWorldGame:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("ArchiWorld")
        self.fullscreen = True
        self.screen = self._make_display(fullscreen=True)
        self.clock = pygame.time.Clock()

        self.f_xs = load_font(12)
        self.f_sm = load_font(14)
        self.f_md = load_font(17, bold=True)
        self.f_lg = load_font(22, bold=True)
        self.f_xl = load_font(30, bold=True)

        self.save = engine.load_save()
        self.owner = engine.get_owner_penguin()
        self.tiles = build_tile_surfaces()
        self.grid = build_world_map()
        self.chests = build_chests()
        self.npcs = build_npcs()
        self.wilds = build_roaming_wilds()

        # Player state (starts in /home village)
        self.px = 17.5 * TILE
        self.py = 15.0 * TILE
        self.facing_left = False
        self.moving = False
        self.anim_t = 0.0
        self.step_accum = 0.0
        self.trail = [(self.px, self.py)] * 16

        # Sprite caches
        self._penguin_cache = {}
        self._pet_cache = {}
        self._npc_cache = {}

        # Active overlays & battle state
        self.mode = "world"  # world | battle | wardrobe | quests | map | roster | pause
        self.battle = None
        self.sel_idx = 0

        # Floating toasts, particles & NPC chat bubble
        self.toasts = []      # [text, color, expire_t]
        self.particles = []   # [x, y, vx, vy, col, life]
        self.dialog = None    # (speaker, text, expire_t)
        self.last_zone = "home"
        self.zone_banner = ("/home", "Деревня Пингвинов", time.time() + 3.0)

        self._toast(f"Добро пожаловать, {self.owner['owner_id']}! [WASD] идти  [E] сундук/диалог  [I] одежда", ACCENT, 5.5)

    def _make_display(self, fullscreen: bool):
        flags = pygame.SCALED | (pygame.FULLSCREEN if fullscreen else pygame.RESIZABLE)
        try:
            return pygame.display.set_mode((VW, VH), flags)
        except Exception:
            return pygame.display.set_mode((VW, VH))

    def _toast(self, text: str, color=TEXT_MAIN, dur: float = 3.4):
        self.toasts.append([text, color, time.time() + dur])
        self.toasts = self.toasts[-5:]

    def _spawn_burst(self, wx: float, wy: float, col, count: int = 16):
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(25, 110)
            self.particles.append([wx, wy, math.cos(ang) * spd, math.sin(ang) * spd, col, random.uniform(0.35, 0.85)])

    def _get_owner_surf(self, frame: int, action: str, flip: bool, size: int = 40) -> pygame.Surface:
        key = (frame % 4, action, flip, size)
        if key not in self._penguin_cache:
            pil = engine.render_penguin(frame=frame, size=size, action=action, portrait=False)
            if flip:
                pil = ImageOps.mirror(pil)
            self._penguin_cache[key] = pil_to_surface(pil)
        return self._penguin_cache[key]

    def _get_npc_surf(self, name: str, frame: int, flip: bool, size: int = 38) -> pygame.Surface:
        key = (name, frame % 4, flip, size)
        if key not in self._npc_cache:
            pil = engine.render_penguin(frame=frame, size=size, action="walk", portrait=False, seed_override=name)
            if flip:
                pil = ImageOps.mirror(pil)
            self._npc_cache[key] = pil_to_surface(pil)
        return self._npc_cache[key]

    def _get_pet_surf(self, sid: int, frame: int, size: int = 36, flip: bool = False,
                      equipped: dict | None = None, mood: str = "idle") -> pygame.Surface:
        eq_key = (equipped.get("head"), equipped.get("body")) if equipped else (None, None)
        key = (sid, frame % 4, size, flip, eq_key, mood)
        if key not in self._pet_cache:
            if len(self._pet_cache) > 260:
                self._pet_cache.clear()
            pil = engine.render_sprite(sid, frame=frame, mood=mood, size=size, action="walk", equipped=equipped)
            if flip:
                pil = ImageOps.mirror(pil)
            self._pet_cache[key] = pil_to_surface(pil)
        return self._pet_cache[key]

    def _is_walkable(self, wx: float, wy: float) -> bool:
        for ox, oy in ((-8, -4), (8, -4), (-8, 10), (8, 10)):
            tx = int((wx + ox) // TILE)
            ty = int((wy + oy) // TILE)
            if tx < 0 or ty < 0 or tx >= MAP_W or ty >= MAP_H:
                return False
            if self.grid[ty][tx] in SOLID_TILES:
                return False
        return True

    def _advance_quest(self, qkey: str, delta: int = 1):
        qs = self.save.setdefault("quests", {})
        q = qs.get(qkey)
        if not q or q.get("done"):
            return
        q["progress"] = min(q["goal"], q.get("progress", 0) + delta)
        if q["progress"] >= q["goal"]:
            q["done"] = True
            rew = int(q.get("reward", 100))
            self.save["coins"] = int(self.save.get("coins", 0)) + rew
            self._toast(f"КВЕСТ ВЫПОЛНЕН! +{rew} G", GOLD, 4.5)
        engine.persist_save(self.save)

    def _drop_random_gear(self, allowed_rarities: tuple) -> dict | None:
        pool = [g for g in engine.GEAR_CATALOG if g["rarity"] in allowed_rarities]
        if not pool:
            return None
        owned = set(self.save.get("wardrobe", []))
        unowned = [g for g in pool if g["id"] not in owned]
        pick = random.choice(unowned if unowned else pool)
        if pick["id"] not in owned:
            self.save.setdefault("wardrobe", []).append(pick["id"])
            return pick
        return None

    def _open_chest(self, ch: dict):
        now = time.time()
        if ch["opened_at"] > 0 and (now - ch["opened_at"]) < ch["respawn"]:
            rem = int(ch["respawn"] - (now - ch["opened_at"]))
            self._toast(f"Сундук пуст. Респавн через {rem}с", TEXT_DIM, 2.0)
            return

        ch["opened_at"] = now
        tier = ch["tier"]
        bonuses = engine.get_gear_bonuses(self.save)
        mult = 1.0 + bonuses["coin_bonus"] / 100.0

        if tier == "wooden":
            coins = int(random.randint(25, 55) * mult)
            gear_chance, rarities = 0.42, ("common", "rare")
            ball_chance = 0.35
        elif tier == "silver":
            coins = int(random.randint(70, 130) * mult)
            gear_chance, rarities = 0.65, ("common", "rare", "epic")
            ball_chance = 0.55
        else:
            coins = int(random.randint(160, 260) * mult)
            gear_chance, rarities = 0.85, ("rare", "epic", "legendary")
            ball_chance = 0.80

        self.save["coins"] = int(self.save.get("coins", 0)) + coins
        self.save.setdefault("scores", {})["chests"] = self.save.get("scores", {}).get("chests", 0) + 1
        cx, cy = (ch["tx"] + 0.5) * TILE, (ch["ty"] + 0.5) * TILE
        self._spawn_burst(cx, cy, GOLD, 22)

        msg_parts = [f"+{coins} G"]
        if random.random() < ball_chance:
            self.save["pokeballs"] = int(self.save.get("pokeballs", 0)) + 1
            msg_parts.append("+1 ПОКЕБОЛ")
        if random.random() < 0.45:
            self.save["potions"] = int(self.save.get("potions", 0)) + 1
            msg_parts.append("+1 ЗЕЛЬЕ")

        self._toast(f"{ch['label']}: " + " · ".join(msg_parts), GOLD, 3.8)

        if random.random() < gear_chance:
            gear = self._drop_random_gear(rarities)
            if gear:
                self._spawn_burst(cx, cy, RARITY_COL[gear["rarity"]], 26)
                self._toast(f"ЛУТ ОДЕЖДЫ: {gear['name']} [{gear['rarity'].upper()}] — нажми [I]!", RARITY_COL[gear["rarity"]], 5.2)
            else:
                bonus = 45
                self.save["coins"] += bonus
                self._toast(f"Дубликат снаряжения -> +{bonus} G", CYAN, 3.0)

        engine.persist_save(self.save)
        self._advance_quest("chests_3", 1)

    def _start_battle(self, wild_sid: int, wild_lv: int, is_boss: bool = False, wild_ref: dict | None = None):
        self.save = engine.load_save()
        st = engine.get_pet_state(self.save)
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        wsp = engine.CATALOG[wild_sid % len(engine.CATALOG)]
        bon = engine.get_gear_bonuses(self.save)

        p_max_hp = 52 + st["level"] * 9 + bon["hp"]
        p_atk = 13 + st["level"] * 3 + bon["atk"]
        w_max_hp = (145 + wild_lv * 14) if is_boss else (36 + wild_lv * 8)
        w_atk = (16 + wild_lv * 3) if is_boss else (9 + wild_lv * 2)

        self.battle = {
            "p_sp": sp, "p_lv": st["level"], "p_hp": p_max_hp, "p_max_hp": p_max_hp, "p_atk": p_atk,
            "w_sp": wsp, "w_lv": wild_lv, "w_hp": w_max_hp, "w_max_hp": w_max_hp, "w_atk": w_atk,
            "is_boss": is_boss, "wild_ref": wild_ref,
            "spec_cd": 0, "sel": 0, "shake": 0.0,
            "log": [f"{'БОСС KERNEL PANIC' if is_boss else 'Дикий ' + wsp['name']} (Lv.{wild_lv}) преградил путь!"],
            "over": False, "win": False,
        }
        self.mode = "battle"

    def _battle_action(self, idx: int):
        b = self.battle
        if not b:
            return
        if b["over"]:
            self.mode = "world"
            self.battle = None
            return

        p_sp, w_sp = b["p_sp"], b["w_sp"]

        # 0: Attack, 1: Special, 2: Catch, 3: Potion, 4: Run
        if idx == 4:
            if b["is_boss"]:
                b["log"].append("От босса KERNEL PANIC так просто не сбежать! (ESC чтобы отступить)")
            else:
                self._toast("Вы отступили в безопасное место.", TEXT_DIM, 2.2)
                self.mode = "world"
                self.battle = None
            return

        if idx == 0:
            dmg = max(4, int(b["p_atk"] * random.uniform(0.88, 1.15)))
            b["w_hp"] = max(0, b["w_hp"] - dmg)
            b["shake"] = 0.25
            b["log"].append(f"{p_sp['name']} атакует! -{dmg} HP")
        elif idx == 1:
            if b["spec_cd"] > 0:
                b["log"].append(f"Супер-удар перезаряжается ({b['spec_cd']} ход).")
                return
            mult = 1.65
            if ELEMENT_STRONG.get(p_sp["type"]) == w_sp["type"]:
                mult = 2.15
                b["log"].append("СУПЕР ЭФФЕКТИВНО!")
            dmg = max(8, int(b["p_atk"] * mult * random.uniform(0.92, 1.12)))
            b["w_hp"] = max(0, b["w_hp"] - dmg)
            b["spec_cd"] = 2
            b["shake"] = 0.35
            b["log"].append(f"{p_sp['name']} применяет стихию [{p_sp['type']}]! -{dmg} HP")
        elif idx == 2:
            if b["is_boss"]:
                b["log"].append("Босса KERNEL PANIC нельзя поймать в покебол!")
                return
            balls = int(self.save.get("pokeballs", 0))
            if balls <= 0:
                b["log"].append("Нет покеболов! Ищи в сундуках или купи в магазине.")
                return
            self.save["pokeballs"] = balls - 1
            hp_ratio = b["w_hp"] / max(1, b["w_max_hp"])
            chance = min(0.92, 0.28 + (1.0 - hp_ratio) * 0.62)
            if random.random() < chance:
                sid = w_sp["id"]
                if sid not in self.save["unlocked"]:
                    self.save["unlocked"].append(sid)
                    self.save["pets"][str(sid)] = {"hunger": 85.0, "happiness": 85.0, "energy": 90.0, "xp": 0, "level": max(1, b["w_lv"] // 2)}
                    b["log"].append(f"ПОЙМАН! {w_sp['name']} добавлен в твой Декс!")
                else:
                    self.save["coins"] = int(self.save.get("coins", 0)) + 40
                    b["log"].append(f"Пойман повторно! +40 G компенсации.")
                if b["wild_ref"]:
                    b["wild_ref"]["dead_at"] = time.time()
                engine.persist_save(self.save)
                self._advance_quest("catch_1", 1)
                b["over"] = True
                b["win"] = True
                return
            else:
                b["log"].append(f"{w_sp['name']} вырвался из покебола!")
                engine.persist_save(self.save)
        elif idx == 3:
            pots = int(self.save.get("potions", 0))
            if pots <= 0:
                b["log"].append("Нет зелий! Ищи в сундуках.")
                return
            self.save["potions"] = pots - 1
            heal = int(b["p_max_hp"] * 0.55)
            b["p_hp"] = min(b["p_max_hp"], b["p_hp"] + heal)
            b["log"].append(f"Использовано зелье! +{heal} HP")
            engine.persist_save(self.save)

        if b["spec_cd"] > 0 and idx != 1:
            b["spec_cd"] -= 1

        # Check victory
        if b["w_hp"] <= 0:
            bon = engine.get_gear_bonuses(self.save)
            mult = 1.0 + bon["coin_bonus"] / 100.0
            coins = int(((280 + b["w_lv"] * 12) if b["is_boss"] else (22 + b["w_lv"] * 7)) * mult)
            xp = (120 if b["is_boss"] else (16 + b["w_lv"] * 5))
            engine.grant_xp(self.save, xp, coins)
            self.save.setdefault("scores", {})["wins"] = self.save.get("scores", {}).get("wins", 0) + 1
            if b["wild_ref"]:
                b["wild_ref"]["dead_at"] = time.time()
            b["log"].append(f"ПОБЕДА! +{coins} G  +{xp} XP")
            if b["is_boss"]:
                self.save["scores"]["bosses"] = self.save["scores"].get("bosses", 0) + 1
                gear = self._drop_random_gear(("epic", "legendary"))
                if gear:
                    b["log"].append(f"ТРОФЕЙ БОССА: {gear['name']} [{gear['rarity'].upper()}]!")
                self._advance_quest("boss_1", 1)
            elif random.random() < 0.28:
                gear = self._drop_random_gear(("common", "rare", "epic"))
                if gear:
                    b["log"].append(f"ВЫПАЛА ОДЕЖДА: {gear['name']}!")
            engine.persist_save(self.save)
            self._advance_quest("wins_3", 1)
            b["over"] = True
            b["win"] = True
            return

        # Enemy counterattack
        edmg = max(3, int(b["w_atk"] * random.uniform(0.85, 1.15)))
        b["p_hp"] = max(0, b["p_hp"] - edmg)
        b["log"].append(f"{w_sp['name']} отвечает! -{edmg} HP")
        if b["p_hp"] <= 0:
            b["log"].append("Питомец устал... Перенос к алтарю /home!")
            self.px, self.py = 17.5 * TILE, 15.0 * TILE
            b["over"] = True
            b["win"] = False
        b["log"] = b["log"][-5:]

    def _interact(self):
        # 1. Chests nearby
        for ch in self.chests:
            cx, cy = (ch["tx"] + 0.5) * TILE, (ch["ty"] + 0.5) * TILE
            if math.hypot(cx - self.px, cy - self.py) < 46:
                self._open_chest(ch)
                return

        # 2. Roaming wild Pokémon / Boss nearby
        now = time.time()
        for w in self.wilds:
            if w["dead_at"] > 0 and (now - w["dead_at"]) < (120 if w["boss"] else 45):
                continue
            wx, wy = w["tx"] * TILE, w["ty"] * TILE
            if math.hypot(wx - self.px, wy - self.py) < 48:
                self._start_battle(w["sid"], w["lv"], is_boss=w["boss"], wild_ref=w)
                return

        # 3. Healing Shrine nearby
        tx, ty = int(self.px // TILE), int(self.py // TILE)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if 0 <= tx + dx < MAP_W and 0 <= ty + dy < MAP_H and self.grid[ty + dy][tx + dx] == T_SHRINE:
                    st = engine.get_pet_state(self.save)
                    st["hunger"] = 100.0
                    st["happiness"] = 100.0
                    st["energy"] = 100.0
                    engine.persist_save(self.save)
                    self._spawn_burst(self.px, self.py, ACCENT, 20)
                    self._toast("sudo heal: питомец полностью восстановлен!", ACCENT, 3.0)
                    return

        # 4. NPCs nearby
        for npc in self.npcs:
            nx, ny = npc["tx"] * TILE, npc["ty"] * TILE
            if math.hypot(nx - self.px, ny - self.py) < 52:
                line = random.choice(npc["lines"])
                self.dialog = (npc["name"], line, time.time() + 4.5)
                return

    def update(self, dt: float):
        self.anim_t += dt
        now = time.time()

        # Update particles
        alive = []
        for p in self.particles:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[5] -= dt
            if p[5] > 0:
                alive.append(p)
        self.particles = alive

        if self.mode == "battle" and self.battle:
            if self.battle["shake"] > 0:
                self.battle["shake"] = max(0.0, self.battle["shake"] - dt)
            return

        if self.mode != "world":
            return

        # Movement
        keys = pygame.key.get_pressed()
        vx = (1 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0) - (1 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0)
        vy = (1 if (keys[pygame.K_s] or keys[pygame.K_DOWN]) else 0) - (1 if (keys[pygame.K_w] or keys[pygame.K_UP]) else 0)
        spd = 215.0 if (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) else 148.0

        self.moving = (vx != 0 or vy != 0)
        if self.moving:
            if vx < 0:
                self.facing_left = True
            elif vx > 0:
                self.facing_left = False
            mag = math.hypot(vx, vy)
            dx, dy = (vx / mag) * spd * dt, (vy / mag) * spd * dt
            if self._is_walkable(self.px + dx, self.py):
                self.px += dx
            if self._is_walkable(self.px, self.py + dy):
                self.py += dy
            self.trail.append((self.px, self.py))
            if len(self.trail) > 20:
                self.trail.pop(0)

            # Zone transition banner
            tx, ty = int(self.px // TILE), int(self.py // TILE)
            z = get_zone_at(tx, ty)
            if z != self.last_zone:
                self.last_zone = z
                zm = ZONE_META[z]
                self.zone_banner = (zm["name"], zm["sub"], now + 3.2)

            # Tall grass random encounter
            if self.grid[ty][tx] in ENCOUNTER_TILES:
                self.step_accum += math.hypot(dx, dy)
                if self.step_accum > 78:
                    self.step_accum = 0.0
                    if random.random() < 0.24:
                        zm = ZONE_META[z]
                        wlv = random.randint(zm["lv"][0], zm["lv"][1])
                        wsid = random.randint(0, len(engine.CATALOG) - 1)
                        self._start_battle(wsid, wlv, is_boss=False)
                        return

        # Gentle wandering for NPCs & roaming wilds
        for i, npc in enumerate(self.npcs):
            hx, hy = npc["home"]
            npc["tx"] = hx + math.sin(self.anim_t * 0.6 + i * 1.7) * 1.1
            npc["ty"] = hy + math.cos(self.anim_t * 0.45 + i * 2.1) * 0.7

        for i, w in enumerate(self.wilds):
            if w["dead_at"] > 0 and (now - w["dead_at"]) < (120 if w["boss"] else 45):
                continue
            hx, hy = w["home"]
            rad = 0.6 if w["boss"] else 1.4
            w["tx"] = hx + math.sin(self.anim_t * 0.9 + i * 2.3) * rad
            w["ty"] = hy + math.cos(self.anim_t * 0.7 + i * 1.5) * rad

    def draw_world(self):
        self.screen.fill(BG_DARK)
        cam_x = int(max(0, min(MAP_W * TILE - VW, self.px - VW // 2)))
        cam_y = int(max(0, min(MAP_H * TILE - VH, self.py - VH // 2)))
        frame = int(self.anim_t * 6)
        now = time.time()

        # Draw visible tiles
        sx0 = max(0, cam_x // TILE)
        sx1 = min(MAP_W, (cam_x + VW) // TILE + 2)
        sy0 = max(0, cam_y // TILE)
        sy1 = min(MAP_H, (cam_y + VH) // TILE + 2)
        for ty in range(sy0, sy1):
            row = self.grid[ty]
            wy = ty * TILE - cam_y
            for tx in range(sx0, sx1):
                self.screen.blit(self.tiles[row[tx]], (tx * TILE - cam_x, wy))

        # Draw chests
        for ch in self.chests:
            cx = int(ch["tx"] * TILE - cam_x)
            cy = int(ch["ty"] * TILE - cam_y)
            if -40 <= cx <= VW + 40 and -40 <= cy <= VH + 40:
                opened = ch["opened_at"] > 0 and (now - ch["opened_at"]) < ch["respawn"]
                body_c = (78, 66, 56) if opened else ((142, 98, 56) if ch["tier"] == "wooden" else ((136, 152, 162) if ch["tier"] == "silver" else (214, 174, 86)))
                trim_c = (52, 46, 42) if opened else ((92, 62, 36) if ch["tier"] == "wooden" else ((196, 212, 222) if ch["tier"] == "silver" else (250, 228, 150)))
                pygame.draw.rect(self.screen, (18, 20, 22), (cx + 4, cy + 8, 24, 18), border_radius=3)
                pygame.draw.rect(self.screen, body_c, (cx + 6, cy + 10, 20, 14), border_radius=2)
                pygame.draw.rect(self.screen, trim_c, (cx + 6, cy + 14, 20, 3))
                if not opened:
                    pygame.draw.rect(self.screen, WHITE, (cx + 14, cy + 13, 4, 5))
                    if (frame + ch["id"]) % 8 == 0:
                        pygame.draw.rect(self.screen, GOLD, (cx + 22, cy + 6, 3, 3))

        # Draw NPCs (monochrome penguins with nameplates!)
        for npc in self.npcs:
            nx = int(npc["tx"] * TILE - cam_x)
            ny = int(npc["ty"] * TILE - cam_y)
            if -50 <= nx <= VW + 50 and -50 <= ny <= VH + 50:
                surf = self._get_npc_surf(npc["name"], frame // 2, False, 38)
                self.screen.blit(surf, (nx - 19, ny - 26))
                lbl = self.f_xs.render(npc["name"], True, WHITE)
                bx = nx - lbl.get_width() // 2
                pygame.draw.rect(self.screen, (18, 22, 25), (bx - 4, ny - 42, lbl.get_width() + 8, 15), border_radius=3)
                self.screen.blit(lbl, (bx, ny - 41))

        # Draw roaming wild Pokémon & Boss
        for w in self.wilds:
            if w["dead_at"] > 0 and (now - w["dead_at"]) < (120 if w["boss"] else 45):
                continue
            wx = int(w["tx"] * TILE - cam_x)
            wy = int(w["ty"] * TILE - cam_y)
            if -60 <= wx <= VW + 60 and -60 <= wy <= VH + 60:
                sz = 56 if w["boss"] else 36
                surf = self._get_pet_surf(w["sid"], frame, size=sz, flip=False, equipped=None)
                if w["boss"]:
                    pygame.draw.circle(self.screen, (140, 44, 52), (wx, wy), 30, 2)
                self.screen.blit(surf, (wx - sz // 2, wy - sz // 2))
                tag = f"BOSS KERNEL PANIC Lv.{w['lv']}" if w["boss"] else f"Lv.{w['lv']}"
                col = RED if w["boss"] else GOLD
                lbl = self.f_xs.render(tag, True, col)
                self.screen.blit(lbl, (wx - lbl.get_width() // 2, wy - sz // 2 - 15))

        # Draw following active Pokémon (wearing equipped gear!)
        fx, fy = self.trail[0]
        pet_surf = self._get_pet_surf(
            self.save["active_id"], frame, size=36, flip=self.facing_left,
            equipped=self.save.get("equipped"), mood="happy" if self.moving else "idle",
        )
        self.screen.blit(pet_surf, (int(fx - cam_x - 18), int(fy - cam_y - 22)))

        # Draw playable unique monochrome Arch Penguin owner!
        p_surf = self._get_owner_surf(frame, "walk" if self.moving else "idle", self.facing_left, size=42)
        psx, psy = int(self.px - cam_x), int(self.py - cam_y)
        pygame.draw.ellipse(self.screen, (16, 20, 22), (psx - 12, psy + 10, 24, 8))
        self.screen.blit(p_surf, (psx - 21, psy - 28))
        own_lbl = self.f_xs.render(self.owner["owner_id"], True, ACCENT)
        ox = psx - own_lbl.get_width() // 2
        pygame.draw.rect(self.screen, (18, 22, 25), (ox - 4, psy - 45, own_lbl.get_width() + 8, 15), border_radius=3)
        self.screen.blit(own_lbl, (ox, psy - 44))

        # Draw particles
        for p in self.particles:
            pygame.draw.rect(self.screen, p[4], (int(p[0] - cam_x), int(p[1] - cam_y), 4, 4))

        # Draw HUD
        self._draw_hud(now)

    def _draw_hud(self, now: float):
        st = engine.get_pet_state(self.save)
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        bon = engine.get_gear_bonuses(self.save)
        z = get_zone_at(int(self.px // TILE), int(self.py // TILE))
        zm = ZONE_META[z]

        # Top-left character/pet status bar
        pygame.draw.rect(self.screen, PANEL_BG, (12, 10, 350, 56), border_radius=6)
        pygame.draw.rect(self.screen, BORDER, (12, 10, 350, 56), 1, border_radius=6)
        t1 = self.f_md.render(f"{self.owner['owner_id']}  |  {sp['name']} Lv.{st['level']}", True, TEXT_MAIN)
        t2 = self.f_xs.render(
            f"G: {self.save.get('coins', 0)}   ШАРЫ: {self.save.get('pokeballs', 0)}   ЗЕЛЬЯ: {self.save.get('potions', 0)}   ATK+{bon['atk']} HP+{bon['hp']}",
            True, GOLD,
        )
        self.screen.blit(t1, (22, 17))
        self.screen.blit(t2, (22, 42))

        # Top-right zone badge + minimap preview
        pygame.draw.rect(self.screen, PANEL_BG, (VW - 230, 10, 218, 42), border_radius=6)
        pygame.draw.rect(self.screen, zm["col"], (VW - 230, 10, 218, 42), 1, border_radius=6)
        self.screen.blit(self.f_md.render(zm["name"], True, zm["col"]), (VW - 218, 15))
        self.screen.blit(self.f_xs.render(zm["sub"][:26], True, TEXT_DIM), (VW - 218, 35))

        # Bottom controls bar
        bar = pygame.Surface((VW, 28), pygame.SRCALPHA)
        bar.fill((20, 24, 27, 210))
        self.screen.blit(bar, (0, VH - 28))
        ctrl = "[WASD] Идти   [SHIFT] Бег   [E] Сундук / Бой / NPC   [I] Одежда   [P] Питомцы   [Q] Квесты   [M] Карта   [F11] Окно   [ESC] Выход"
        self.screen.blit(self.f_xs.render(ctrl, True, TEXT_DIM), (16, VH - 21))

        # Zone entry banner
        if self.zone_banner and now < self.zone_banner[2]:
            zn, zs, _ = self.zone_banner
            bw = 320
            pygame.draw.rect(self.screen, PANEL_BG, (VW // 2 - bw // 2, 16, bw, 46), border_radius=6)
            pygame.draw.rect(self.screen, ACCENT, (VW // 2 - bw // 2, 16, bw, 46), 1, border_radius=6)
            l1 = self.f_md.render(zn, True, ACCENT)
            l2 = self.f_xs.render(zs, True, TEXT_MAIN)
            self.screen.blit(l1, (VW // 2 - l1.get_width() // 2, 21))
            self.screen.blit(l2, (VW // 2 - l2.get_width() // 2, 42))

        # NPC Dialog box
        if self.dialog and now < self.dialog[2]:
            spk, txt, _ = self.dialog
            pygame.draw.rect(self.screen, PANEL_BG, (140, VH - 104, VW - 280, 64), border_radius=6)
            pygame.draw.rect(self.screen, ACCENT, (140, VH - 104, VW - 280, 64), 2, border_radius=6)
            self.screen.blit(self.f_md.render(spk, True, ACCENT), (156, VH - 96))
            self.screen.blit(self.f_sm.render(txt, True, TEXT_MAIN), (156, VH - 70))

        # Toasts (bottom-left stack)
        self.toasts = [t for t in self.toasts if now < t[2]]
        for idx, (msg, col, _) in enumerate(reversed(self.toasts)):
            y = VH - 62 - idx * 24
            lbl = self.f_xs.render(msg, True, col)
            pygame.draw.rect(self.screen, (18, 22, 25), (14, y - 3, lbl.get_width() + 14, 20), border_radius=4)
            self.screen.blit(lbl, (21, y))

    def draw_battle(self):
        b = self.battle
        self.screen.fill((22, 26, 30))
        frame = int(self.anim_t * 5)
        ox = int(math.sin(self.anim_t * 55) * 6) if b["shake"] > 0 else 0

        # Arena background
        pygame.draw.rect(self.screen, (30, 36, 40), (40, 26, VW - 80, 310), border_radius=10)
        pygame.draw.rect(self.screen, BORDER, (40, 26, VW - 80, 310), 2, border_radius=10)
        pygame.draw.ellipse(self.screen, (42, 54, 48), (120, 240, 210, 54))
        pygame.draw.ellipse(self.screen, (52, 44, 52), (VW - 340, 145, 220, 56))

        # Player Pokémon (with equipped gear!)
        ps = self._get_pet_surf(b["p_sp"]["id"], frame, size=128, flip=False, equipped=self.save.get("equipped"))
        self.screen.blit(ps, (160, 140))

        # Wild Pokémon / Boss
        ws = self._get_pet_surf(b["w_sp"]["id"], frame, size=144 if b["is_boss"] else 120, flip=True)
        self.screen.blit(ws, (VW - 300 + ox, 54))

        # Player HP Box
        pygame.draw.rect(self.screen, PANEL_BG, (68, 46, 320, 74), border_radius=6)
        pygame.draw.rect(self.screen, ACCENT, (68, 46, 320, 74), 1, border_radius=6)
        self.screen.blit(self.f_md.render(f"{b['p_sp']['name']}  Lv.{b['p_lv']}", True, TEXT_MAIN), (82, 54))
        frac_p = b["p_hp"] / max(1, b["p_max_hp"])
        pygame.draw.rect(self.screen, (45, 52, 56), (82, 84, 290, 14), border_radius=4)
        pygame.draw.rect(self.screen, ACCENT if frac_p > 0.35 else RED, (82, 84, int(290 * frac_p), 14), border_radius=4)
        self.screen.blit(self.f_xs.render(f"HP: {b['p_hp']} / {b['p_max_hp']}", True, TEXT_DIM), (82, 102))

        # Enemy HP Box
        pygame.draw.rect(self.screen, PANEL_BG, (VW - 388, 238, 320, 74), border_radius=6)
        pygame.draw.rect(self.screen, RED if b["is_boss"] else GOLD, (VW - 388, 238, 320, 74), 1, border_radius=6)
        ename = f"BOSS: KERNEL PANIC Lv.{b['w_lv']}" if b["is_boss"] else f"{b['w_sp']['name']}  Lv.{b['w_lv']}"
        self.screen.blit(self.f_md.render(ename, True, RED if b["is_boss"] else GOLD), (VW - 374, 246))
        frac_w = b["w_hp"] / max(1, b["w_max_hp"])
        pygame.draw.rect(self.screen, (45, 52, 56), (VW - 374, 276, 290, 14), border_radius=4)
        pygame.draw.rect(self.screen, RED, (VW - 374, 276, int(290 * frac_w), 14), border_radius=4)
        self.screen.blit(self.f_xs.render(f"HP: {b['w_hp']} / {b['w_max_hp']}  [{b['w_sp']['type']}]", True, TEXT_DIM), (VW - 374, 294))

        # Battle Log (left bottom)
        pygame.draw.rect(self.screen, PANEL_BG, (40, 352, 510, 160), border_radius=8)
        pygame.draw.rect(self.screen, BORDER, (40, 352, 510, 160), 1, border_radius=8)
        for i, line in enumerate(b["log"][-5:]):
            self.screen.blit(self.f_sm.render(line, True, TEXT_MAIN if i == len(b["log"][-5:]) - 1 else TEXT_DIM), (56, 366 + i * 28))

        # Actions (right bottom)
        pygame.draw.rect(self.screen, PANEL_BG, (568, 352, 352, 160), border_radius=8)
        pygame.draw.rect(self.screen, BORDER, (568, 352, 352, 160), 1, border_radius=8)
        if b["over"]:
            lbl = self.f_md.render("Нажми ENTER / SPACE — продолжить", True, ACCENT)
            self.screen.blit(lbl, (588, 420))
        else:
            acts = [
                "1. АТАКА",
                f"2. СУПЕР ({b['spec_cd']}х)" if b["spec_cd"] > 0 else "2. СУПЕР",
                f"3. ПОЙМАТЬ ({self.save.get('pokeballs', 0)})",
                f"4. ЗЕЛЬЕ ({self.save.get('potions', 0)})",
                "5. БЕЖАТЬ",
            ]
            for i, txt in enumerate(acts):
                col = ACCENT if i == b["sel"] else TEXT_MAIN
                bg = PANEL_HI if i == b["sel"] else PANEL_BG
                rx = 582 + (i % 2) * 168
                ry = 366 + (i // 2) * 46
                pygame.draw.rect(self.screen, bg, (rx, ry, 158, 36), border_radius=5)
                pygame.draw.rect(self.screen, ACCENT if i == b["sel"] else BORDER, (rx, ry, 158, 36), 1, border_radius=5)
                self.screen.blit(self.f_sm.render(txt, True, col), (rx + 10, ry + 10))

    def draw_overlay(self):
        dim = pygame.Surface((VW, VH), pygame.SRCALPHA)
        dim.fill((12, 15, 18, 210))
        self.screen.blit(dim, (0, 0))

        box = pygame.Rect(100, 44, VW - 200, VH - 88)
        pygame.draw.rect(self.screen, PANEL_BG, box, border_radius=10)
        pygame.draw.rect(self.screen, ACCENT, box, 2, border_radius=10)

        if self.mode == "wardrobe":
            self.screen.blit(self.f_lg.render("ГАРДЕРОБ ПИТОМЦА  (стрелки + ENTER надеть/снять · ESC закрыть)", True, ACCENT), (124, 62))
            owned = self.save.get("wardrobe", [])
            eq = self.save.get("equipped", {})
            bon = engine.get_gear_bonuses(self.save)
            self.screen.blit(self.f_sm.render(f"Бонусы: +{bon['atk']} ATK   +{bon['hp']} HP   +{bon['coin_bonus']}% G   |   Найдено: {len(owned)}/{len(engine.GEAR_CATALOG)}", True, GOLD), (124, 96))

            # Preview sprite on the right
            ps = self._get_pet_surf(self.save["active_id"], int(self.anim_t * 4), size=128, equipped=eq)
            pygame.draw.rect(self.screen, BG_DARK, (VW - 290, 134, 160, 160), border_radius=8)
            self.screen.blit(ps, (VW - 274, 150))

            if not owned:
                self.screen.blit(self.f_md.render("Пока нет одежды. Открывай сундуки и побеждай диких покемонов!", True, TEXT_DIM), (124, 160))
            else:
                self.sel_idx = max(0, min(len(owned) - 1, self.sel_idx))
                for i, gid in enumerate(owned[:10]):
                    g = engine.GEAR_BY_ID.get(gid)
                    if not g:
                        continue
                    is_eq = (eq.get(g["slot"]) == gid)
                    ry = 134 + i * 32
                    if i == self.sel_idx:
                        pygame.draw.rect(self.screen, PANEL_HI, (120, ry - 2, 490, 28), border_radius=4)
                    mark = "[НАДЕТО] " if is_eq else "         "
                    line = f"{mark}{g['name']} ({g['slot']})  +{g['atk']} ATK +{g['hp']} HP +{g['coin_bonus']}%G"
                    self.screen.blit(self.f_sm.render(line, True, RARITY_COL[g["rarity"]]), (126, ry + 3))

        elif self.mode == "quests":
            self.screen.blit(self.f_lg.render("КВЕСТЫ ARCHIWORLD  (ESC закрыть)", True, ACCENT), (124, 62))
            qmeta = [
                ("chests_3", "Кладоискатель", "Открыть 3 сундука в любых зонах"),
                ("wins_3",   "Охотник Linux", "Победить 3 диких покемонов"),
                ("catch_1",  "Коллекционер",  "Поймать дикого покемона покеболом"),
                ("boss_1",   "Убийца Kernel Panic", "Победить босса в /root/citadel"),
            ]
            qs = self.save.get("quests", {})
            for i, (qk, title, desc) in enumerate(qmeta):
                q = qs.get(qk, {"progress": 0, "goal": 1, "reward": 100, "done": False})
                ry = 116 + i * 82
                pygame.draw.rect(self.screen, BG_DARK, (124, ry, VW - 248, 68), border_radius=6)
                pygame.draw.rect(self.screen, ACCENT if q["done"] else BORDER, (124, ry, VW - 248, 68), 1, border_radius=6)
                status = "ВЫПОЛНЕНО" if q["done"] else f"{q['progress']} / {q['goal']}"
                self.screen.blit(self.f_md.render(f"{title}   [{status}]   Награда: +{q['reward']} G", True, ACCENT if q["done"] else GOLD), (140, ry + 10))
                self.screen.blit(self.f_sm.render(desc, True, TEXT_DIM), (140, ry + 38))

        elif self.mode == "map":
            self.screen.blit(self.f_lg.render("КАРТА МИРА ARCHIWORLD  (M / ESC закрыть)", True, ACCENT), (124, 62))
            mx0, my0 = 150, 108
            scale = 8
            for ty in range(MAP_H):
                for tx in range(MAP_W):
                    t = self.grid[ty][tx]
                    col = (46, 62, 52) if t == T_GRASS else ((98, 91, 76) if t in (T_PATH, T_BRIDGE) else ((30, 48, 38) if t == T_TREE else ((48, 84, 96) if t == T_WATER else ((44, 52, 60) if t == T_STONE_FLOOR else ((32, 28, 38) if t == T_CIT_FLOOR else (78, 128, 88))))))
                    pygame.draw.rect(self.screen, col, (mx0 + tx * scale, my0 + ty * scale, scale, scale))
            for ch in self.chests:
                pygame.draw.rect(self.screen, GOLD, (mx0 + ch["tx"] * scale, my0 + ch["ty"] * scale, scale, scale))
            # Boss marker
            pygame.draw.rect(self.screen, RED, (mx0 + 60 * scale - 2, my0 + 43 * scale - 2, scale + 4, scale + 4))
            # Player marker
            pygame.draw.rect(self.screen, WHITE, (mx0 + int(self.px // TILE) * scale - 2, my0 + int(self.py // TILE) * scale - 2, scale + 4, scale + 4))
            self.screen.blit(self.f_xs.render("БЕЛЫЙ: ты   ЗОЛОТОЙ: сундуки   КРАСНЫЙ: Босс Kernel Panic", True, TEXT_MAIN), (150, VH - 68))

        elif self.mode == "roster":
            self.screen.blit(self.f_lg.render("ВЫБОР АКТИВНОГО ПИТОМЦА  (ENTER выбрать · ESC закрыть)", True, ACCENT), (124, 62))
            unlocked = self.save.get("unlocked", [0])
            self.sel_idx = max(0, min(len(unlocked) - 1, self.sel_idx))
            for i, sid in enumerate(unlocked[:12]):
                sp = engine.CATALOG[sid % len(engine.CATALOG)]
                ry = 110 + i * 31
                if i == self.sel_idx:
                    pygame.draw.rect(self.screen, PANEL_HI, (124, ry - 2, VW - 248, 28), border_radius=4)
                act = "[АКТИВЕН] " if sid == self.save["active_id"] else "          "
                self.screen.blit(self.f_sm.render(f"{act}#{sid+1:03d} {sp['name']}  ({sp['type']})", True, ACCENT if sid == self.save["active_id"] else TEXT_MAIN), (134, ry + 3))

        elif self.mode == "pause":
            self.screen.blit(self.f_xl.render("ARCHIWORLD — ПАУЗА", True, ACCENT), (300, 120))
            self.screen.blit(self.f_md.render(f"Владелец: {self.owner['owner_id']} (уникальный пингвин ПК)", True, TEXT_MAIN), (250, 185))
            self.screen.blit(self.f_md.render("[ESC] Продолжить игру", True, ACCENT), (340, 250))
            self.screen.blit(self.f_md.render("[F11] Переключить полный экран / окно", True, TEXT_MAIN), (280, 290))
            self.screen.blit(self.f_md.render("[Q / ENTER] Сохранить и выйти на рабочий стол", True, RED), (250, 335))

    def handle_event(self, ev) -> bool:
        if ev.type == pygame.QUIT:
            return False
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_F11:
                self.fullscreen = not self.fullscreen
                self.screen = self._make_display(self.fullscreen)
                return True

            if self.mode == "world":
                if ev.key == pygame.K_ESCAPE:
                    self.mode = "pause"
                elif ev.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
                    self._interact()
                elif ev.key == pygame.K_i:
                    self.sel_idx = 0
                    self.mode = "wardrobe"
                elif ev.key == pygame.K_q:
                    self.mode = "quests"
                elif ev.key == pygame.K_m:
                    self.mode = "map"
                elif ev.key == pygame.K_p:
                    self.sel_idx = 0
                    self.mode = "roster"

            elif self.mode == "battle" and self.battle:
                b = self.battle
                if b["over"]:
                    if ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE):
                        self.mode = "world"
                        self.battle = None
                else:
                    if ev.key == pygame.K_ESCAPE:
                        self.mode = "world"
                        self.battle = None
                    elif ev.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5):
                        self._battle_action(ev.key - pygame.K_1)
                    elif ev.key in (pygame.K_RIGHT, pygame.K_d):
                        b["sel"] = (b["sel"] + 1) % 5
                    elif ev.key in (pygame.K_LEFT, pygame.K_a):
                        b["sel"] = (b["sel"] - 1) % 5
                    elif ev.key in (pygame.K_DOWN, pygame.K_s):
                        b["sel"] = (b["sel"] + 2) % 5
                    elif ev.key in (pygame.K_UP, pygame.K_w):
                        b["sel"] = (b["sel"] - 2) % 5
                    elif ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self._battle_action(b["sel"])

            elif self.mode == "wardrobe":
                owned = self.save.get("wardrobe", [])
                if ev.key in (pygame.K_ESCAPE, pygame.K_i):
                    self.mode = "world"
                elif ev.key in (pygame.K_UP, pygame.K_w) and owned:
                    self.sel_idx = (self.sel_idx - 1) % len(owned)
                elif ev.key in (pygame.K_DOWN, pygame.K_s) and owned:
                    self.sel_idx = (self.sel_idx + 1) % len(owned)
                elif ev.key in (pygame.K_RETURN, pygame.K_SPACE) and owned:
                    gid = owned[self.sel_idx]
                    engine.equip_gear(self.save, gid)
                    self._pet_cache.clear()
                    self._toast(f"Гардероб обновлен!", ACCENT, 2.0)

            elif self.mode == "roster":
                unlocked = self.save.get("unlocked", [0])
                if ev.key in (pygame.K_ESCAPE, pygame.K_p):
                    self.mode = "world"
                elif ev.key in (pygame.K_UP, pygame.K_w):
                    self.sel_idx = (self.sel_idx - 1) % len(unlocked)
                elif ev.key in (pygame.K_DOWN, pygame.K_s):
                    self.sel_idx = (self.sel_idx + 1) % len(unlocked)
                elif ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.save["active_id"] = unlocked[self.sel_idx]
                    engine.persist_save(self.save)
                    engine.write_live_mood("happy", "idle", "в ArchiWorld", command="switch")
                    self.mode = "world"

            elif self.mode in ("quests", "map"):
                if ev.key in (pygame.K_ESCAPE, pygame.K_q, pygame.K_m):
                    self.mode = "world"

            elif self.mode == "pause":
                if ev.key == pygame.K_ESCAPE:
                    self.mode = "world"
                elif ev.key in (pygame.K_q, pygame.K_RETURN):
                    engine.persist_save(self.save)
                    return False

        return True

    def run(self):
        running = True
        while running:
            dt = min(0.05, self.clock.tick(60) / 1000.0)
            for ev in pygame.event.get():
                if not self.handle_event(ev):
                    running = False
                    break
            self.update(dt)
            if self.mode == "battle":
                self.draw_battle()
            else:
                self.draw_world()
                if self.mode != "world":
                    self.draw_overlay()
            pygame.display.flip()
        engine.persist_save(self.save)
        pygame.quit()


if __name__ == "__main__":
    ArchiWorldGame().run()
