#!/usr/bin/env python3
"""Pixel Tamagotchi V2 Engine — 108 Detailed 32x32 Animated Pokemon-Style Creatures, Hard Economy & Surface Physics."""
import ctypes
import hashlib
import json
import math
import os
import platform
import random
import re
import socket
import subprocess
import time
import uuid
from pathlib import Path
from PIL import Image, ImageDraw

IS_WINDOWS = platform.system() == "Windows"


def get_state_dir() -> Path:
    if IS_WINDOWS:
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming")
        return base / "PixelTamagotchi"
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "hyprnest"


STATE_DIR = get_state_dir()
SAVE_FILE = STATE_DIR / "tamagotchi-save.json"
LIVE_MOOD_FILE = STATE_DIR / "pet-live-mood.json"

# (TypeName, (body_hex, hi_hex, belly_hex, outline_hex, accent_hex, eye_hex))
TYPES = [
    ("Огонь",    ("#f0542c", "#ff9642", "#ffe6b3", "#361008", "#ffd426", "#1e90ff")),
    ("Вода",     ("#2b8be8", "#6ec8ff", "#dff4ff", "#09213d", "#38f2ff", "#ff6b35")),
    ("Трава",    ("#38b856", "#83e060", "#e3f7ba", "#0c2d14", "#ff5c8a", "#e63946")),
    ("Электро",  ("#f7c825", "#fff06b", "#fffbe0", "#3a2b04", "#ff3b3b", "#1e293b")),
    ("Лёд",      ("#5fd4f5", "#b8f2ff", "#f2fdff", "#103247", "#3b82f6", "#7c3aed")),
    ("Тень",     ("#6643bd", "#9b72f2", "#d9ccff", "#170c2e", "#ff3d81", "#ff2a5f")),
    ("Пси",      ("#e854a4", "#ff96d0", "#ffe0f1", "#380c24", "#5ef2ff", "#7c3aed")),
    ("Камень",   ("#a87b48", "#d6ad78", "#f2dec2", "#2b1c0c", "#ff9e2c", "#ef4444")),
    ("Ветер",    ("#4cc9ba", "#99f0e3", "#e8fffc", "#0c2e2a", "#ffe047", "#2563eb")),
    ("Кристалл", ("#45c7f5", "#c47dff", "#f2e0ff", "#1a1136", "#ff6ea8", "#06b6d4")),
    ("Космос",   ("#3b55f0", "#956bff", "#ffe073", "#0b0d2e", "#ffea00", "#38bdf8")),
    ("Дракон",   ("#cf345c", "#ff6d45", "#ffd694", "#2b0a15", "#4ef2c9", "#fbbf24")),
]

STRONG_AGAINST = {
    "Огонь": {"Трава", "Лёд", "Кристалл"},
    "Вода": {"Огонь", "Камень"},
    "Трава": {"Вода", "Камень"},
    "Электро": {"Вода", "Ветер"},
    "Лёд": {"Трава", "Ветер", "Дракон"},
    "Тень": {"Пси", "Космос"},
    "Пси": {"Тень", "Дракон"},
    "Камень": {"Огонь", "Лёд", "Электро"},
    "Ветер": {"Трава", "Пси"},
    "Кристалл": {"Дракон", "Электро"},
    "Космос": {"Кристалл", "Пси"},
    "Дракон": {"Дракон", "Огонь", "Вода"},
}

PERSONALITIES = [
    ("Игривый",     "Любит гоняться за курсором и прыгать", "Ягода-искра",    1.0, 1.25, 1.1),
    ("Спокойный",   "Невозмутимо сидит на окнах",           "Мятный лист",    0.85, 0.75, 0.85),
    ("Храбрый",     "Обожает Поке-Баттл и сильных врагов",  "Острый перчик",  1.1, 0.9, 1.0),
    ("Застенчивый", "Любит выглядывать из-за углов окон",   "Сладкий персик", 0.9, 1.1, 0.9),
    ("Вредный",     "Хмурится, если давно не кормили",      "Кислая ягода",   1.05, 1.35, 1.0),
    ("Любопытный",  "Изучает каждое открытое окно",         "Звёздный плод",  1.0, 1.0, 1.1),
    ("Сонный",      "Дремлет на крышах виджетов",           "Медовый пирог",  0.85, 0.85, 1.35),
    ("Умный",       "Быстрее качает опыт в мини-играх",     "Синяя черника",  0.9, 0.9, 0.9),
    ("Прожорливый", "Всегда ждёт вкусный рамен",            "Сытный рамен",   1.45, 0.9, 1.0),
    ("Гордый",      "Ценит победы на арене",                "Золотое яблоко", 1.0, 1.2, 0.9),
    ("Ласковый",    "Обожает поглаживания и сердечки",      "Клубника",       1.0, 1.1, 0.9),
    ("Озорной",     "Постоянно замышляет шалости",          "Шипучка",        1.1, 1.2, 1.1),
]

FOOD_CATALOG = [
    {"id": "berry",    "name": "Лесная ягода",     "tag": "БАЗОВ.", "cost": 0,   "hunger": 18, "happy": 6,  "energy": 4,  "xp": 4},
    {"id": "peach",    "name": "Сладкий персик",   "tag": "ЛАКОМ.", "cost": 35,  "hunger": 36, "happy": 18, "energy": 10, "xp": 14},
    {"id": "ramen",    "name": "Сытный рамен",     "tag": "СЫТНЫЙ", "cost": 70,  "hunger": 70, "happy": 22, "energy": 20, "xp": 24},
    {"id": "honey",    "name": "Медовый пирог",    "tag": "ДЕСЕРТ", "cost": 55,  "hunger": 30, "happy": 38, "energy": 28, "xp": 22},
    {"id": "energy",   "name": "Эликсир бодрости", "tag": "ТОНИК",  "cost": 45,  "hunger": 10, "happy": 14, "energy": 70, "xp": 14},
    {"id": "star",     "name": "Звёздный плод",    "tag": "РЕДКИЙ", "cost": 140, "hunger": 50, "happy": 50, "energy": 50, "xp": 65},
]

EGG_CATALOG = [
    {
        "id": "egg_common",
        "name": "Лесное яйцо",
        "tag": "I",
        "cost": 250,
        "colors": ("#83c092", "#a7c080", "#1e2326"),
        "desc": "65% Обычный · 30% Редкий · 5% Эпик",
        "weights": {"common": 65, "rare": 30, "epic": 5, "legendary": 0},
    },
    {
        "id": "egg_rare",
        "name": "Стихийное яйцо",
        "tag": "II",
        "cost": 650,
        "colors": ("#7fbbb3", "#a7d7d0", "#1e2326"),
        "desc": "55% Редкий · 35% Эпик · 10% Легенда",
        "weights": {"common": 0, "rare": 55, "epic": 35, "legendary": 10},
    },
    {
        "id": "egg_legend",
        "name": "Мифическое яйцо",
        "tag": "III",
        "cost": 1500,
        "colors": ("#dbbc7f", "#f0dcac", "#2b2112"),
        "desc": "55% Эпик · 45% Легендарный",
        "weights": {"common": 0, "rare": 0, "epic": 55, "legendary": 45},
    },
]

POKEBALL_COST = 150

RARITY_META = {
    "common":    ("ОБЫЧНЫЙ",     "#94a3b8"),
    "rare":      ("РЕДКИЙ",      "#38bdf8"),
    "epic":      ("ЭПИЧЕСКИЙ",   "#c084fc"),
    "legendary": ("ЛЕГЕНДАРНЫЙ", "#fbbf24"),
}

SPECIES_NAMES = [
    # Огонь (0..8)
    "Уголёк", "Пламелис", "Искрокот", "Жарокрыл", "Пеплоёж", "Магмозавр", "Фенёк", "Огнемёд", "Солнцедрак",
    # Вода (9..17)
    "Капелька", "Аквакит", "Волновыдр", "Пузырёк", "Рифокраб", "Лотосжаб", "Дельфис", "Глубоглаз", "Цунамис",
    # Трава (18..26)
    "Росточек", "Листоёж", "Мохолап", "Плющекот", "Шипоцвет", "Папорот", "Жёлудёк", "Сакуряш", "Лесостраж",
    # Электро (27..35)
    "Искрач", "Молнекот", "Вольтмыш", "Громозай", "Зарядик", "Теслаёж", "Шокожук", "Плазмапёс", "Бурекрыл",
    # Лёд (36..44)
    "Снежик", "Снеголис", "Морозуб", "Инейсов", "Градокит", "Пингвикс", "Вьюголап", "Ледошип", "Арктикон",
    # Тень (45..53)
    "Тенёк", "Мракокот", "Ночекрыл", "Призраш", "Сумерёк", "Шепотун", "Угольсов", "Фантолап", "Затмение",
    # Пси (54..62)
    "Мыслик", "Лунносов", "Ауракот", "Эсперёж", "Гипноглаз", "Мечтатель", "Телекис", "Рунолис", "Оракул",
    # Камень (63..71)
    "Галька", "Кремнеёж", "Скалолап", "Рудокраб", "Базальтик", "Гранитон", "Янтарник", "Пещерник", "Монолит",
    # Ветер (72..80)
    "Ветерок", "Облакош", "Стрижик", "Вихрекот", "Зефирка", "Пёрышко", "Штормсов", "Тайфуник", "Небокрыл",
    # Кристалл (81..89)
    "Кварцик", "Кристаллап", "Аметист", "Призмокот", "Опальчик", "Рубиноёж", "Сапфирис", "Алмазень", "Геодрак",
    # Космос (90..98)
    "Звездомяу", "Кометёнок", "Лунатик", "Туманчик", "Орбитик", "Квазарчик", "Метеорёж", "Пульсарик", "Галактион",
    # Дракон (99..107)
    "Дракоша", "Чешуйка", "Громодрак", "Нефритёк", "Вивернёк", "Крылозуб", "Золоторог", "Древнехвост", "Астрадрак",
]

# Archetypes mapped thoughtfully to iconic Pokemon silhouettes
ARCHETYPES = [
    "lizard",   # Charmander/Charizard bipedal flame lizard
    "turtle",   # Squirtle/Blastoise shelled bipedal turtle
    "bulb",     # Bulbasaur/Ivysaur quadruped with back bulb
    "mouse",    # Pikachu/Raichu upright electric mouse with zigzag tail
    "fox",      # Eevee/Vulpix fluffy quadruped fox with bushy tail
    "cat",      # Mew/Espeon slender psychic cat with curling tail
    "bird",     # Pidgeot/Articuno winged bird with talons & crest
    "dragon",   # Dragonite/Garchomp winged bipedal dragon
    "ghost",    # Gengar/Haunter spiky shadow spirit with floating hands
    "golem",    # Tyranitar/Aggron armored heavy dino-golem
    "penguin",  # Piplup/Empoleon flipper penguin with crown crest
    "serpent",  # Dratini/Milotic S-curved winged sea/sky serpent
]


def _hex_rgba(hx: str) -> tuple[int, int, int, int]:
    h = hx.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)


def _shade(rgba: tuple[int, int, int, int], factor: float) -> tuple[int, int, int, int]:
    return (
        max(0, min(255, int(rgba[0] * factor))),
        max(0, min(255, int(rgba[1] * factor))),
        max(0, min(255, int(rgba[2] * factor))),
        rgba[3],
    )


def build_catalog() -> list[dict]:
    catalog = []
    # Match each type's iconic starter to the right Pokemon archetype
    type_lead_arch = {
        0: "lizard",   # Fire -> Charmander-like
        1: "turtle",   # Water -> Squirtle-like
        2: "bulb",     # Grass -> Bulbasaur-like
        3: "mouse",    # Electric -> Pikachu-like
        4: "penguin",  # Ice -> Piplup-like
        5: "ghost",    # Shadow -> Gengar-like
        6: "cat",      # Psychic -> Mew/Espeon-like
        7: "golem",    # Rock -> Tyranitar-like
        8: "bird",     # Wind -> Pidgeot-like
        9: "fox",      # Crystal -> Glaceon/Eevee-like
        10: "serpent", # Cosmic -> Rayquaza/Dratini-like
        11: "dragon",  # Dragon -> Dragonite/Charizard-like
    }
    for idx, name in enumerate(SPECIES_NAMES):
        type_idx = idx // 9
        variant = idx % 9
        t_name, pal = TYPES[type_idx]
        p_idx = (idx * 5 + variant * 3) % len(PERSONALITIES)
        p_name, p_desc, fav_food, h_rate, m_rate, e_rate = PERSONALITIES[p_idx]

        rng = random.Random(idx * 7919 + 1337)

        def jitter(hx, amt=24):
            r, g, b, _ = _hex_rgba(hx)
            if variant == 0:
                return (r, g, b, 255)
            return (
                max(22, min(255, r + rng.randint(-amt, amt))),
                max(22, min(255, g + rng.randint(-amt, amt))),
                max(22, min(255, b + rng.randint(-amt, amt))),
                255,
            )

        body = jitter(pal[0], 26)
        hi = jitter(pal[1], 22)
        belly = jitter(pal[2], 14)
        out = _hex_rgba(pal[3])
        acc = jitter(pal[4], 24)
        eye = _hex_rgba(pal[5])
        shd = _shade(body, 0.72)

        if variant == 0:
            arch = type_lead_arch[type_idx]
        else:
            arch = ARCHETYPES[(type_idx + variant * 3) % len(ARCHETYPES)]

        # Rarity curve: makes collecting all 108 feel meaningful
        if variant == 8 and type_idx >= 6:
            rarity = "legendary"
        elif variant >= 7:
            rarity = "epic"
        elif variant >= 4:
            rarity = "rare"
        else:
            rarity = "common"

        catalog.append({
            "id": idx,
            "name": name,
            "type": t_name,
            "type_idx": type_idx,
            "archetype": arch,
            "rarity": rarity,
            "personality": p_name,
            "personality_desc": p_desc,
            "fav_food": fav_food,
            "decay": (h_rate, m_rate, e_rate),
            "colors": {
                "body": body,
                "shadow": shd,
                "hi": hi,
                "belly": belly,
                "out": out,
                "acc": acc,
                "eye": eye,
            },
            "extras": {
                "horn": (variant in (2, 5, 8)),
                "wings": (arch in ("dragon", "bird") or variant == 8),
                "stripes": (variant in (1, 4, 7)),
                "gem": (variant in (3, 6, 8) or type_idx in (6, 9, 10)),
                "crest": (variant in (2, 4, 6, 8)),
            },
        })
    return catalog


CATALOG = build_catalog()


# =============================================================================
# 32x32 DETAILED ANATOMICAL PIXEL-ART SPRITE RENDERER
# =============================================================================

def _px(dr: ImageDraw.ImageDraw, x: int, y: int, col):
    if 0 <= x < 32 and 0 <= y < 32:
        dr.point((x, y), fill=col)


def _rect(dr: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int, col):
    dr.rectangle((x0, y0, x1, y1), fill=col)


def _oval(dr: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int, col):
    dr.ellipse((x0, y0, x1, y1), fill=col)


def _auto_outline(img: Image.Image, out_col: tuple[int, int, int, int]) -> Image.Image:
    """Adds a crisp 1px pixel-art silhouette outline around all non-transparent pixels."""
    w, h = img.size
    src = img.load()
    res = img.copy()
    dst = res.load()
    for y in range(h):
        for x in range(w):
            if src[x, y][3] == 0:
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] > 200:
                        dst[x, y] = out_col
                        break
    return res


def _draw_face(dr, cx: int, cy: int, mood: str, frame: int, col: dict, facing_right: bool = True):
    """Draws expressive anime/Pokemon eyes, pupils, blush/cheeks & mouth at 32x32 resolution."""
    dx = 1 if facing_right else -1
    ex1 = cx - 2 + dx
    ex2 = cx + 3 + dx
    ey = cy
    out = col["out"]
    white = (255, 255, 255, 255)
    eye_c = col["eye"]

    blink = (mood == "idle" and frame == 3)
    if mood == "sleep" or blink:
        _rect(dr, ex1 - 1, ey + 1, ex1 + 1, ey + 1, out)
        _rect(dr, ex2 - 1, ey + 1, ex2 + 1, ey + 1, out)
    elif mood in ("happy", "excited"):
        # Joyful curved ^ ^ eyes
        for ex in (ex1, ex2):
            _px(dr, ex - 1, ey + 1, out)
            _px(dr, ex, ey, out)
            _px(dr, ex + 1, ey + 1, out)
    elif mood in ("sad", "hungry"):
        for ex in (ex1, ex2):
            _rect(dr, ex - 1, ey, ex, ey + 1, out)
            _px(dr, ex - 1, ey, white)
        # Tiny tear drop
        _px(dr, ex1 - 1, ey + 2, (110, 210, 255, 255))
    elif mood in ("shocked", "fall"):
        for ex in (ex1, ex2):
            _rect(dr, ex - 1, ey - 1, ex + 1, ey + 1, white)
            _px(dr, ex, ey, out)
    else:
        # Detailed 2x3 Pokemon eyes with colored iris & specular highlight
        for ex in (ex1, ex2):
            _rect(dr, ex - 1, ey - 1, ex, ey + 1, out)
            _px(dr, ex, ey + 1, eye_c)
            _px(dr, ex - 1, ey - 1, white)

    # Cheeks
    cheek_col = col["acc"] if mood in ("happy", "excited", "chasing") else (255, 130, 150, 200)
    _px(dr, ex1 - 2, ey + 2, cheek_col)
    _px(dr, ex2 + 1, ey + 2, cheek_col)

    # Mouth
    mx = cx + dx
    my = ey + 3
    if mood in ("happy", "excited", "eat", "chasing"):
        _rect(dr, mx - 1, my, mx + 1, my + 1, (230, 80, 100, 255))
        _px(dr, mx - 1, my, out)
        _px(dr, mx + 1, my, out)
    elif mood in ("shocked", "fall"):
        _rect(dr, mx, my, mx + 1, my + 1, out)
    elif mood in ("sad", "hungry"):
        _px(dr, mx - 1, my + 1, out)
        _px(dr, mx, my, out)
        _px(dr, mx + 1, my + 1, out)
    else:
        _px(dr, mx, my, out)
        _px(dr, mx + 1, my, out)


def render_sprite(
    species_id: int,
    frame: int = 0,
    mood: str = "idle",
    size: int = 96,
    action: str = "idle",
    equipped: dict | None = None,
) -> Image.Image:
    """Renders a crisp 32x32 articulated Pokemon-style sprite scaled with NEAREST."""
    sp = CATALOG[species_id % len(CATALOG)]
    c = sp["colors"]
    arch = sp["archetype"]
    ex = sp["extras"]
    f = frame % 4

    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)

    # Motion kinematics (real stride & limb offsets!)
    stride_map = [(-2, 2), (0, 0), (2, -2), (0, 0)]
    if action in ("walk", "run", "chase"):
        l_leg, r_leg = stride_map[f]
        l_arm, r_arm = (-l_leg, -r_leg)
        bob = -1 if f in (0, 2) else 0
        tail_wag = (-2, 0, 2, 0)[f]
    elif mood in ("happy", "excited"):
        l_leg, r_leg = (0, 0)
        l_arm, r_arm = (-3, -3) if f % 2 == 0 else (-1, -1)
        bob = -3 if f % 2 == 0 else 0
        tail_wag = (-2, 2, -2, 2)[f]
    elif mood == "sleep":
        l_leg, r_leg = (0, 0)
        l_arm, r_arm = (1, 1)
        bob = 3
        tail_wag = (0, 0, 1, 1)[f]
    elif action in ("fall", "drag") or mood == "shocked":
        l_leg, r_leg = (-1, 1) if f % 2 == 0 else (1, -1)
        l_arm, r_arm = (-3, -2) if f % 2 == 0 else (-2, -3)
        bob = -1
        tail_wag = (-1, 1, -1, 1)[f]
    elif action == "peek":
        l_leg, r_leg = (0, 0)
        l_arm, r_arm = (2, 2)
        bob = 0 if f % 2 == 0 else -1
        tail_wag = (-1, 0, 1, 0)[f]
    else:
        l_leg, r_leg = (0, 0)
        l_arm, r_arm = (0, 0)
        bob = -1 if f == 1 else 0
        tail_wag = (-1, 0, 1, 0)[f]

    body, shd, hi, belly, out, acc = c["body"], c["shadow"], c["hi"], c["belly"], c["out"], c["acc"]

    # -------------------------------------------------------------------------
    # DRAW BY ANATOMICAL ARCHETYPE (facing RIGHT by default; roamer mirrors for left)
    # -------------------------------------------------------------------------
    if arch in ("lizard", "dragon", "golem"):
        # Back wing if dragon/wings
        if ex["wings"] or arch == "dragon":
            wy = 10 + bob + (-2 if f % 2 == 0 else 1)
            dr.polygon([(12, 16 + bob), (3, wy), (6, wy + 7), (12, 20 + bob)], fill=shd)
            dr.polygon([(12, 16 + bob), (5, wy + 1), (7, wy + 6), (12, 19 + bob)], fill=acc)

        # Curved tail with flame or crystal spike
        ty = 21 + bob + (tail_wag // 2)
        dr.polygon([(11, 22 + bob), (5, ty + 2), (4, ty - 2), (7, ty - 1), (11, 24 + bob)], fill=body)
        _rect(dr, 5, ty, 8, ty + 2, shd)
        if sp["type"] == "Огонь" or arch == "lizard":
            # Animated flickering tail flame!
            fy = ty - 4 + (0 if f % 2 == 0 else -1)
            _oval(dr, 2, fy, 6, fy + 4, (255, 90, 20, 255))
            _oval(dr, 3, fy + 1, 5, fy + 3, (255, 235, 70, 255))
            _px(dr, 4, fy - 1, (255, 255, 190, 255))
        else:
            dr.polygon([(4, ty - 1), (2, ty - 4), (6, ty - 3)], fill=acc)

        # Back leg (shadowed)
        _rect(dr, 11 + l_leg, 24 + bob, 14 + l_leg, 28, shd)
        _rect(dr, 12 + l_leg, 27, 16 + l_leg, 29, shd)

        # Back arm
        _rect(dr, 18, 17 + bob + r_arm // 2, 23, 19 + bob + r_arm // 2, shd)

        # Torso + contrasting belly
        bw = 1 if arch == "golem" else 0
        _oval(dr, 10 - bw, 14 + bob, 21 + bw, 26 + bob, body)
        _oval(dr, 14, 16 + bob, 21 + bw, 25 + bob, belly)
        if arch == "golem":
            # Armored shoulder plates
            _rect(dr, 10, 14 + bob, 15, 17 + bob, acc)
            _rect(dr, 11, 15 + bob, 14, 16 + bob, hi)

        # Front leg (bright + claws)
        _rect(dr, 15 + r_leg, 24 + bob, 19 + r_leg, 28, body)
        _rect(dr, 16 + r_leg, 27, 21 + r_leg, 29, body)
        _px(dr, 21 + r_leg, 29, belly)

        # Front arm (articulated!)
        ay = 18 + bob + l_arm // 2
        _rect(dr, 15, ay, 21, ay + 2, body)
        _px(dr, 21, ay + 1, hi)

        # Head + snout
        _oval(dr, 11, 6 + bob, 22, 16 + bob, body)
        _oval(dr, 17, 9 + bob, 24, 15 + bob, body)
        _oval(dr, 13, 7 + bob, 19, 10 + bob, hi)
        if ex["horn"] or arch == "dragon":
            dr.polygon([(12, 8 + bob), (9, 3 + bob), (15, 6 + bob)], fill=acc)
            dr.polygon([(16, 7 + bob), (14, 3 + bob), (18, 6 + bob)], fill=hi)
        _draw_face(dr, 17, 11 + bob, mood, f, c)

    elif arch == "turtle":
        # Curling wave tail
        ty = 21 + bob + tail_wag // 2
        _oval(dr, 3, ty - 2, 11, ty + 4, hi)
        _oval(dr, 5, ty - 1, 9, ty + 2, body)

        # Back leg
        _rect(dr, 11 + l_leg, 24 + bob, 14 + l_leg, 29, shd)

        # Detailed dome shell on back!
        _oval(dr, 7, 13 + bob, 18, 26 + bob, acc)
        _oval(dr, 8, 15 + bob, 15, 24 + bob, shd)
        _rect(dr, 14, 14 + bob, 17, 25 + bob, belly)  # white shell rim

        # Plastron (belly) + torso
        _oval(dr, 13, 15 + bob, 22, 25 + bob, belly)
        _rect(dr, 16, 17 + bob, 21, 18 + bob, shd)
        _rect(dr, 16, 21 + bob, 21, 22 + bob, shd)

        # Front leg
        _rect(dr, 16 + r_leg, 24 + bob, 20 + r_leg, 29, body)
        _rect(dr, 18 + r_leg, 28, 22 + r_leg, 29, body)

        # Articulated arms
        ay = 17 + bob + l_arm // 2
        _rect(dr, 18, ay, 24, ay + 2, body)
        _rect(dr, 13, ay + 1, 17, ay + 3, body)

        # Round turtle head
        _oval(dr, 12, 6 + bob, 23, 16 + bob, body)
        _oval(dr, 14, 7 + bob, 20, 10 + bob, hi)
        _draw_face(dr, 18, 11 + bob, mood, f, c)

    elif arch == "bulb":
        # Quadruped Bulbasaur-style creature!
        # Back legs (2 shadowed)
        _rect(dr, 7 + l_leg, 23 + bob, 10 + l_leg, 29, shd)
        _rect(dr, 18 + r_leg, 23 + bob, 21 + r_leg, 29, shd)

        # Back plant bulb / crystal bud
        by = 10 + bob
        dr.polygon([(9, 17 + bob), (6, 13 + bob), (12, by - 2), (18, 13 + bob), (16, 17 + bob)], fill=acc)
        dr.polygon([(10, 15 + bob), (12, by), (15, 15 + bob)], fill=hi)
        if ex["crest"]:
            _oval(dr, 10, by - 3, 14, by, belly)

        # Wide sturdy quadruped body
        _oval(dr, 6, 15 + bob, 23, 25 + bob, body)
        _oval(dr, 9, 21 + bob, 21, 25 + bob, shd)
        # Spots on back
        _rect(dr, 10, 17 + bob, 12, 19 + bob, shd)
        _rect(dr, 15, 18 + bob, 17, 20 + bob, hi)

        # Front legs (2 bright, alternating!)
        _rect(dr, 10 + r_leg, 23 + bob, 13 + r_leg, 29, body)
        _rect(dr, 20 + l_leg, 23 + bob, 23 + l_leg, 29, body)

        # Wide expressive head + triangular ears
        _oval(dr, 14, 11 + bob, 26, 22 + bob, body)
        _oval(dr, 16, 12 + bob, 23, 15 + bob, hi)
        dr.polygon([(15, 12 + bob), (14, 8 + bob), (18, 11 + bob)], fill=body)
        dr.polygon([(21, 12 + bob), (23, 8 + bob), (24, 12 + bob)], fill=body)
        _draw_face(dr, 20, 16 + bob, mood, f, c)

    elif arch == "mouse":
        # Iconic Pikachu-style electric mouse!
        # Zigzag lightning tail!
        tx = 6 + tail_wag // 2
        dr.polygon([(12, 22 + bob), (7, 19 + bob), (9, 15 + bob), (4, 11 + bob), (8, 9 + bob), (12, 14 + bob), (10, 17 + bob), (13, 20 + bob)], fill=hi)
        _rect(dr, 10, 20 + bob, 12, 22 + bob, shd)

        # Back foot
        _rect(dr, 11 + l_leg, 26 + bob, 15 + l_leg, 29, shd)

        # Plump upright body + back stripes
        _oval(dr, 10, 14 + bob, 22, 27 + bob, body)
        _oval(dr, 14, 16 + bob, 21, 25 + bob, belly)
        _rect(dr, 11, 18 + bob, 14, 19 + bob, shd)
        _rect(dr, 11, 21 + bob, 14, 22 + bob, shd)

        # Front foot
        _rect(dr, 16 + r_leg, 26 + bob, 21 + r_leg, 29, body)

        # Cute arms
        ay = 18 + bob + l_arm // 2
        _rect(dr, 16, ay, 21, ay + 2, body)
        _rect(dr, 20, ay - 1, 23, ay + 1, hi)

        # Long iconic dark-tipped ears (wiggling!)
        ew = 1 if f % 2 == 0 else 0
        dr.polygon([(12, 10 + bob), (8 - ew, 2 + bob), (14, 7 + bob)], fill=body)
        dr.polygon([(9 - ew, 4 + bob), (8 - ew, 2 + bob), (11, 4 + bob)], fill=out)
        dr.polygon([(18, 9 + bob), (22 + ew, 2 + bob), (21, 10 + bob)], fill=body)
        dr.polygon([(21 + ew, 4 + bob), (22 + ew, 2 + bob), (20, 4 + bob)], fill=out)

        # Round head
        _oval(dr, 11, 7 + bob, 23, 17 + bob, body)
        _oval(dr, 13, 8 + bob, 19, 11 + bob, hi)
        _draw_face(dr, 17, 12 + bob, mood, f, c)

    elif arch in ("fox", "cat"):
        # Quadruped Eevee/Vulpix fox or slender Espeon/Mew cat!
        # Massive fluffy fox tail OR curling psychic cat tail
        ty = 15 + bob + tail_wag
        if arch == "fox":
            _oval(dr, 2, ty - 4, 12, ty + 5, body)
            _oval(dr, 3, ty - 3, 9, ty + 2, belly)
            _oval(dr, 5, ty - 1, 11, ty + 4, hi)
        else:
            dr.line([(10, 20 + bob), (6, 17 + bob), (5, 11 + bob + tail_wag), (8, 8 + bob + tail_wag)], fill=body, width=2)
            _oval(dr, 7, 7 + bob + tail_wag, 10, 10 + bob + tail_wag, acc)

        # Back paws
        _rect(dr, 9 + l_leg, 23 + bob, 11 + l_leg, 29, shd)
        _rect(dr, 18 + r_leg, 23 + bob, 20 + r_leg, 29, shd)

        # Sleek quadruped body
        _oval(dr, 8, 16 + bob, 22, 24 + bob, body)
        if arch == "fox":
            # Fluffy neck ruff/mane!
            _oval(dr, 14, 14 + bob, 23, 21 + bob, belly)
        else:
            _oval(dr, 12, 20 + bob, 20, 23 + bob, belly)

        # Front paws
        _rect(dr, 11 + r_leg, 23 + bob, 13 + r_leg, 29, body)
        _rect(dr, 20 + l_leg, 23 + bob, 22 + l_leg, 29, body)

        # Tall pointed ears
        dr.polygon([(15, 11 + bob), (12, 3 + bob), (18, 8 + bob)], fill=body)
        dr.polygon([(15, 9 + bob), (14, 5 + bob), (17, 8 + bob)], fill=acc)
        dr.polygon([(20, 10 + bob), (24, 3 + bob), (23, 11 + bob)], fill=body)
        dr.polygon([(21, 9 + bob), (23, 5 + bob), (22, 10 + bob)], fill=acc)

        # Head
        _oval(dr, 14, 8 + bob, 25, 17 + bob, body)
        _oval(dr, 16, 9 + bob, 22, 12 + bob, hi)
        if ex["gem"] or arch == "cat":
            _rect(dr, 19, 9 + bob, 20, 10 + bob, acc)
        _draw_face(dr, 20, 13 + bob, mood, f, c)

    elif arch == "bird":
        # Winged Pidgeot/Articuno raptor!
        # Tail feathers
        dr.polygon([(11, 22 + bob), (2, 24 + bob + tail_wag), (4, 27 + bob), (12, 25 + bob)], fill=acc)
        dr.polygon([(11, 21 + bob), (3, 21 + bob), (5, 24 + bob), (12, 23 + bob)], fill=body)

        # Clawed talons
        _rect(dr, 13 + l_leg, 25 + bob, 15 + l_leg, 29, acc)
        _rect(dr, 17 + r_leg, 25 + bob, 19 + r_leg, 29, acc)
        _rect(dr, 13 + l_leg, 29, 17 + l_leg, 29, acc)
        _rect(dr, 17 + r_leg, 29, 21 + r_leg, 29, acc)

        # Feathered chest & body
        _oval(dr, 10, 14 + bob, 22, 26 + bob, body)
        _oval(dr, 15, 15 + bob, 22, 24 + bob, belly)

        # Flapping articulated wing!
        wing_up = (f in (0, 1) or action in ("run", "chase", "fall") or mood == "happy")
        if wing_up:
            dr.polygon([(14, 17 + bob), (4, 8 + bob), (8, 19 + bob), (15, 21 + bob)], fill=hi)
            dr.polygon([(13, 17 + bob), (6, 10 + bob), (9, 18 + bob)], fill=acc)
        else:
            dr.polygon([(14, 17 + bob), (5, 20 + bob), (9, 24 + bob), (16, 21 + bob)], fill=hi)

        # Crested head + beak
        _oval(dr, 13, 6 + bob, 23, 15 + bob, body)
        dr.polygon([(15, 7 + bob), (10, 2 + bob), (18, 6 + bob)], fill=acc)
        dr.polygon([(18, 7 + bob), (14, 3 + bob), (20, 7 + bob)], fill=hi)
        dr.polygon([(22, 10 + bob), (27, 12 + bob), (22, 13 + bob)], fill=acc)  # sharp beak
        _draw_face(dr, 18, 10 + bob, mood, f, c)

    elif arch == "ghost":
        # Gengar/Haunter spiky shadow spirit with floating clawed hands!
        fbob = bob + (-2 if f in (0, 2) else 0)
        # Spiky crown & ears
        dr.polygon([(10, 12 + fbob), (7, 4 + fbob), (14, 9 + fbob)], fill=body)
        dr.polygon([(14, 9 + fbob), (16, 4 + fbob), (18, 9 + fbob)], fill=body)
        dr.polygon([(18, 9 + fbob), (24, 4 + fbob), (22, 12 + fbob)], fill=body)

        # Rounded ghostly body + wispy lower tail
        _oval(dr, 8, 8 + fbob, 24, 24 + fbob, body)
        _oval(dr, 10, 10 + fbob, 20, 15 + fbob, hi)
        dr.polygon([(10, 22 + fbob), (7, 28 + fbob), (14, 25 + fbob), (17, 29 + fbob), (21, 25 + fbob), (24, 27 + fbob), (23, 21 + fbob)], fill=shd)

        # Floating clawed hands!
        hy1 = 17 + fbob + l_arm
        hy2 = 17 + fbob + r_arm
        _oval(dr, 3, hy1, 7, hy1 + 4, body)
        _px(dr, 2, hy1 + 1, acc)
        _oval(dr, 25, hy2, 29, hy2 + 4, body)
        _px(dr, 30, hy2 + 1, acc)

        # Glowing eyes + wide mischievous grin
        _draw_face(dr, 16, 14 + fbob, mood, f, c)
        if mood not in ("sleep", "sad"):
            _rect(dr, 12, 18 + fbob, 21, 20 + fbob, (255, 255, 255, 255))
            _px(dr, 14, 19 + fbob, out)
            _px(dr, 17, 19 + fbob, out)
            _px(dr, 19, 19 + fbob, out)

    elif arch == "penguin":
        # Piplup-style adorable crowned penguin!
        # Feet
        _rect(dr, 11 + l_leg, 27, 15 + l_leg, 29, acc)
        _rect(dr, 17 + r_leg, 27, 21 + r_leg, 29, acc)

        # Plump penguin torso + belly + collar
        _oval(dr, 9, 14 + bob, 23, 28 + bob, body)
        _oval(dr, 12, 16 + bob, 21, 27 + bob, belly)
        _rect(dr, 10, 14 + bob, 22, 16 + bob, shd)

        # Flippers flapping!
        fy1 = 17 + bob + l_arm // 2
        fy2 = 17 + bob + r_arm // 2
        dr.polygon([(10, 16 + bob), (4, fy1 + 2), (8, fy1 + 5), (11, 21 + bob)], fill=shd)
        dr.polygon([(22, 16 + bob), (28, fy2 + 2), (24, fy2 + 5), (21, 21 + bob)], fill=body)

        # Round head + crown + cute beak
        _oval(dr, 10, 5 + bob, 22, 16 + bob, body)
        _oval(dr, 12, 8 + bob, 21, 15 + bob, belly)
        dr.polygon([(14, 6 + bob), (16, 2 + bob), (18, 6 + bob)], fill=acc)
        dr.polygon([(19, 11 + bob), (24, 12 + bob), (19, 13 + bob)], fill=acc)
        _draw_face(dr, 16, 11 + bob, mood, f, c)

    else:
        # "serpent" — Dratini/Milotic sinuous sea/sky dragon!
        # Coiled S-body
        _oval(dr, 6, 21 + bob, 23, 29, body)
        _oval(dr, 9, 24 + bob, 20, 28, belly)
        _oval(dr, 10, 15 + bob, 21, 24 + bob, body)
        _oval(dr, 13, 17 + bob, 19, 23 + bob, belly)
        # Tail tip with glowing orb
        tx = 4 + tail_wag // 2
        dr.polygon([(8, 24 + bob), (tx, 20 + bob), (tx + 3, 17 + bob), (9, 22 + bob)], fill=hi)
        _oval(dr, tx, 15 + bob, tx + 4, 19 + bob, acc)

        # Winged head-ears + graceful head
        dr.polygon([(13, 10 + bob), (7, 5 + bob), (9, 11 + bob)], fill=belly)
        dr.polygon([(21, 10 + bob), (27, 5 + bob), (24, 11 + bob)], fill=belly)
        _oval(dr, 12, 6 + bob, 23, 16 + bob, body)
        _oval(dr, 14, 7 + bob, 20, 10 + bob, hi)
        _rect(dr, 17, 7 + bob, 18, 8 + bob, acc)
        _draw_face(dr, 18, 11 + bob, mood, f, c)

    # Apply crisp pixel-art outline around the whole character!
    img = _auto_outline(img, out)

    # Draw equipped wearable clothing/gear on top of the 32x32 Pokemon!
    if equipped is None:
        try:
            _eq = _CACHED_EQUIPPED
        except NameError:
            _eq = {}
    else:
        _eq = equipped
    if _eq:
        _draw_gear_overlay(img, _eq, bob)

    # Overlay animated mood/action particles (hearts, Zzz, sweat, dust)
    dr2 = ImageDraw.Draw(img)
    if mood in ("happy", "excited"):
        hy = 2 + (f % 2)
        for hx, hcol in ((25, (255, 80, 130, 255)), (27, (255, 80, 130, 255))):
            _px(dr2, hx, hy, hcol)
        _rect(dr2, 25, hy + 1, 27, hy + 1, (255, 80, 130, 255))
        _px(dr2, 26, hy + 2, (255, 80, 130, 255))
    elif mood == "sleep":
        zy = 2 + (f % 2)
        _rect(dr2, 24, zy, 27, zy, (150, 220, 255, 255))
        _px(dr2, 26, zy + 1, (150, 220, 255, 255))
        _px(dr2, 25, zy + 2, (150, 220, 255, 255))
        _rect(dr2, 24, zy + 3, 27, zy + 3, (150, 220, 255, 255))
    elif action in ("run", "chase") and f % 2 == 0:
        # Little pixel sprint dust clouds behind feet
        _oval(dr2, 3, 26, 6, 29, (220, 235, 255, 190))
        _oval(dr2, 1, 27, 3, 29, (200, 220, 255, 140))
    elif mood in ("shocked", "fall"):
        _rect(dr2, 26, 6 + (f % 2), 27, 9 + (f % 2), (80, 210, 255, 255))
    elif mood == "eat":
        _oval(dr2, 25, 15 + (f % 2), 28, 18 + (f % 2), (255, 70, 110, 255))
        _px(dr2, 26, 14 + (f % 2), (90, 230, 110, 255))

    return img.resize((size, size), Image.Resampling.NEAREST)


def render_egg_sprite(egg_id: str, crack_stage: int = 0, wobble: int = 0, size: int = 128) -> Image.Image:
    """Renders an animated 32x32 pixel egg with elemental pattern & glowing cracks (stage 0..3)."""
    egg = next((e for e in EGG_CATALOG if e["id"] == egg_id), EGG_CATALOG[0])
    c_main = _hex_rgba(egg["colors"][0])
    c_hi = _hex_rgba(egg["colors"][1])
    c_out = _hex_rgba(egg["colors"][2])

    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dx = wobble

    # Egg silhouette
    _oval(dr, 8 + dx, 5, 23 + dx, 27, c_main)
    _oval(dr, 10 + dx, 7, 18 + dx, 16, c_hi)
    # Decorative spots
    _oval(dr, 11 + dx, 18, 15 + dx, 22, c_hi)
    _oval(dr, 17 + dx, 12, 21 + dx, 16, _shade(c_main, 0.78))
    _oval(dr, 17 + dx, 20, 20 + dx, 23, _shade(c_main, 0.78))

    img = _auto_outline(img, c_out)
    dr = ImageDraw.Draw(img)

    # Glowing cracks as egg hatches!
    glow = (255, 255, 220, 255)
    if crack_stage >= 1:
        dr.line([(15 + dx, 14), (17 + dx, 16), (14 + dx, 18)], fill=c_out, width=1)
        _px(dr, 16 + dx, 15, glow)
    if crack_stage >= 2:
        dr.line([(10 + dx, 15), (13 + dx, 17), (16 + dx, 15), (19 + dx, 18), (22 + dx, 15)], fill=c_out, width=1)
        dr.line([(11 + dx, 16), (14 + dx, 17), (18 + dx, 17), (21 + dx, 16)], fill=glow, width=1)
    if crack_stage >= 3:
        dr.line([(9 + dx, 15), (14 + dx, 12), (17 + dx, 19), (22 + dx, 14)], fill=glow, width=2)
        _oval(dr, 11 + dx, 11, 20 + dx, 20, (255, 255, 240, 210))

    return img.resize((size, size), Image.Resampling.NEAREST)


# =============================================================================
# HYPRLAND COLOR THEMES (User-Selectable Palette — Default: Emerald Green!)
# =============================================================================

THEME_ORDER = ["auto", "emerald", "cyan", "violet", "amber", "rose", "mono"]

THEMES = {
    "emerald": {
        "id": "emerald",
        "name": "Everforest",
        "bg": "#1e2326",
        "card": "#232a2e",
        "elev": "#2d353b",
        "lcd": "#171c1f",
        "accent": "#83c092",
        "accent2": "#669e74",
        "glow": "rgba(131, 192, 146, 0.65)",
        "glow_soft": "rgba(131, 192, 146, 0.14)",
        "border_soft": "rgba(131, 192, 146, 0.34)",
        "pill_fg": "#d3c6aa",
        "btn_bg": "rgba(131, 192, 146, 0.14)",
    },
    "cyan": {
        "id": "cyan",
        "name": "Циан",
        "bg": "#11161f",
        "card": "#171e2b",
        "elev": "#212b3d",
        "lcd": "#0d1118",
        "accent": "#7fbbb3",
        "accent2": "#4f8f88",
        "glow": "rgba(127, 187, 179, 0.68)",
        "glow_soft": "rgba(127, 187, 179, 0.15)",
        "border_soft": "rgba(127, 187, 179, 0.36)",
        "pill_fg": "#cbd5e1",
        "btn_bg": "rgba(127, 187, 179, 0.14)",
    },
    "violet": {
        "id": "violet",
        "name": "Аметист",
        "bg": "#17141f",
        "card": "#1f1b2b",
        "elev": "#2a243a",
        "lcd": "#120f19",
        "accent": "#b896d6",
        "accent2": "#8b69ab",
        "glow": "rgba(184, 150, 214, 0.66)",
        "glow_soft": "rgba(184, 150, 214, 0.15)",
        "border_soft": "rgba(184, 150, 214, 0.36)",
        "pill_fg": "#e2d9f0",
        "btn_bg": "rgba(184, 150, 214, 0.14)",
    },
    "amber": {
        "id": "amber",
        "name": "Янтарь",
        "bg": "#1d1914",
        "card": "#26211a",
        "elev": "#332c22",
        "lcd": "#16130f",
        "accent": "#dbbc7f",
        "accent2": "#b59254",
        "glow": "rgba(219, 188, 127, 0.68)",
        "glow_soft": "rgba(219, 188, 127, 0.15)",
        "border_soft": "rgba(219, 188, 127, 0.36)",
        "pill_fg": "#efe4cc",
        "btn_bg": "rgba(219, 188, 127, 0.14)",
    },
    "rose": {
        "id": "rose",
        "name": "Сакура",
        "bg": "#1f161b",
        "card": "#291d23",
        "elev": "#382730",
        "lcd": "#171014",
        "accent": "#d699b6",
        "accent2": "#a86b89",
        "glow": "rgba(214, 153, 182, 0.68)",
        "glow_soft": "rgba(214, 153, 182, 0.15)",
        "border_soft": "rgba(214, 153, 182, 0.36)",
        "pill_fg": "#f0dce6",
        "btn_bg": "rgba(214, 153, 182, 0.14)",
    },
    "mono": {
        "id": "mono",
        "name": "Монохром",
        "bg": "#141619",
        "card": "#1b1e23",
        "elev": "#262a31",
        "lcd": "#101215",
        "accent": "#cbd5e1",
        "accent2": "#8892a0",
        "glow": "rgba(203, 213, 225, 0.58)",
        "glow_soft": "rgba(203, 213, 225, 0.12)",
        "border_soft": "rgba(203, 213, 225, 0.30)",
        "pill_fg": "#e2e8f0",
        "btn_bg": "rgba(203, 213, 225, 0.12)",
    },
}


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = (h or "").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return (30, 35, 38)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except Exception:
        return (30, 35, 38)


def _rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, int(r))):02x}{max(0, min(255, int(g))):02x}{max(0, min(255, int(b))):02x}"


def _mix_hex(h1: str, h2: str, t: float) -> str:
    r1, g1, b1 = _hex_to_rgb(h1)
    r2, g2, b2 = _hex_to_rgb(h2)
    return _rgb_to_hex(r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t)


def _build_theme_from_colors(bg: str, fg: str, accent: str, name: str = "Авто") -> dict:
    r, g, b = _hex_to_rgb(bg)
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    is_light = luma > 135
    card = _mix_hex(bg, "#000000" if is_light else "#ffffff", 0.04)
    elev = _mix_hex(bg, "#000000" if is_light else "#ffffff", 0.09)
    lcd = _mix_hex(bg, "#000000", 0.14 if not is_light else 0.06)
    accent2 = _mix_hex(accent, bg, 0.30)
    ar, ag, ab = _hex_to_rgb(accent)
    return {
        "id": "auto",
        "name": name,
        "is_light": is_light,
        "bg": bg,
        "card": card,
        "elev": elev,
        "lcd": lcd,
        "accent": accent,
        "accent2": accent2,
        "glow": f"rgba({ar}, {ag}, {ab}, 0.65)",
        "glow_soft": f"rgba({ar}, {ag}, {ab}, 0.15)",
        "border_soft": f"rgba({ar}, {ag}, {ab}, 0.36)",
        "pill_fg": fg,
        "btn_bg": f"rgba({ar}, {ag}, {ab}, 0.14)",
    }


_SYS_THEME_CACHE: tuple[float, dict | None] = (0.0, None)


def detect_system_theme(force: bool = False) -> dict:
    """Auto-detects active OS theme & accent color on Windows (DWM + Dark/Light) and Linux (Hyprnest/KDE/GTK)."""
    global _SYS_THEME_CACHE
    now = time.time()
    if not force and _SYS_THEME_CACHE[1] is not None and (now - _SYS_THEME_CACHE[0]) < 2.0:
        return _SYS_THEME_CACHE[1]

    th = None
    if platform.system() == "Windows":
        try:
            import winreg
            light = False
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                    val, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
                    light = bool(val)
            except Exception:
                pass

            accent = "#0078d4" if light else "#60cdff"
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\DWM") as k:
                    val, _ = winreg.QueryValueEx(k, "AccentColor")
                    # Windows DWM AccentColor is ABGR (0xAABBGGRR)
                    r = val & 0xFF
                    g = (val >> 8) & 0xFF
                    b = (val >> 16) & 0xFF
                    accent = _rgb_to_hex(r, g, b)
            except Exception:
                pass

            bg = "#f3f4f6" if light else "#1c1f24"
            fg = "#1a1d21" if light else "#eceff4"
            th = _build_theme_from_colors(bg, fg, accent, "Авто (Windows)")
        except Exception:
            th = None
    else:
        # 1) Hyprnest current colorscheme (live-updated on SUPER+C!)
        kitty_cs = Path.home() / ".config" / "hyprnest" / "colorscheme" / "current-colorscheme" / "current-colorscheme-kitty.conf"
        if kitty_cs.is_file():
            try:
                kv = {}
                for raw in kitty_cs.read_text(encoding="utf-8", errors="ignore").splitlines():
                    line = raw.strip()
                    if not line or line.startswith("#"):
                        continue
                    parts = line.split()
                    if len(parts) >= 2 and parts[1].startswith("#"):
                        kv[parts[0]] = parts[1]
                bg = kv.get("background")
                fg = kv.get("foreground")
                acc = kv.get("active_border_color") or kv.get("cursor") or kv.get("color2") or kv.get("color4")
                if bg and fg and acc:
                    th = _build_theme_from_colors(bg, fg, acc, "Авто (система)")
            except Exception:
                pass

        # 2) KDE Plasma kdeglobals fallback
        if th is None:
            kde = Path.home() / ".config" / "kdeglobals"
            if kde.is_file():
                try:
                    txt = kde.read_text(encoding="utf-8", errors="ignore")
                    bg_m = re.search(r"BackgroundNormal=(\d+),(\d+),(\d+)", txt)
                    fg_m = re.search(r"ForegroundNormal=(\d+),(\d+),(\d+)", txt)
                    ac_m = re.search(r"AccentColor=(\d+),(\d+),(\d+)", txt)
                    if bg_m and fg_m:
                        bg = _rgb_to_hex(*map(int, bg_m.groups()))
                        fg = _rgb_to_hex(*map(int, fg_m.groups()))
                        acc = _rgb_to_hex(*map(int, ac_m.groups())) if ac_m else "#3daee9"
                        th = _build_theme_from_colors(bg, fg, acc, "Авто (KDE)")
                except Exception:
                    pass

        # 3) GNOME / GTK dark/light preference fallback
        if th is None:
            is_dark = True
            try:
                gtk_ini = Path.home() / ".config" / "gtk-3.0" / "settings.ini"
                if gtk_ini.is_file() and "gtk-application-prefer-dark-theme=0" in gtk_ini.read_text(errors="ignore"):
                    is_dark = False
            except Exception:
                pass
            bg = "#1e2326" if is_dark else "#f2f3f5"
            fg = "#d3c6aa" if is_dark else "#1f2328"
            acc = "#83c092" if is_dark else "#2f855a"
            th = _build_theme_from_colors(bg, fg, acc, "Авто (Linux)")

    if th is None:
        th = dict(THEMES["emerald"], id="auto", name="Авто")
    _SYS_THEME_CACHE = (now, th)
    return th


def get_theme(save: dict | None = None) -> dict:
    tid = (save or {}).get("theme", "auto")
    if tid == "auto":
        return detect_system_theme()
    return THEMES.get(tid, detect_system_theme())


def cycle_theme(save: dict) -> dict:
    cur = save.get("theme", "auto")
    idx = THEME_ORDER.index(cur) if cur in THEME_ORDER else 0
    nxt = THEME_ORDER[(idx + 1) % len(THEME_ORDER)]
    save["theme"] = nxt
    persist_save(save)
    return get_theme(save)


# =============================================================================
# WEARABLE GEAR / CLOTHING FOR PETS (Lootable in ArchiWorld, visible everywhere!)
# =============================================================================

_CACHED_EQUIPPED: dict = {}

GEAR_CATALOG = [
    {"id": "arch_cap",         "name": "Кепка Arch",       "slot": "head", "rarity": "common",    "atk": 4,  "hp": 5,  "coin_bonus": 0.0,  "desc": "+4 АТК, +5 HP"},
    {"id": "root_beanie",      "name": "Шапка Root",       "slot": "head", "rarity": "common",    "atk": 2,  "hp": 14, "coin_bonus": 0.0,  "desc": "+2 АТК, +14 HP"},
    {"id": "matrix_shades",    "name": "Очки Матрицы",     "slot": "head", "rarity": "rare",      "atk": 8,  "hp": 8,  "coin_bonus": 0.05, "desc": "+8 АТК, +8 HP, +5% G"},
    {"id": "headphones",       "name": "Наушники Pulse",   "slot": "head", "rarity": "rare",      "atk": 5,  "hp": 22, "coin_bonus": 0.0,  "desc": "+5 АТК, +22 HP"},
    {"id": "top_hat",          "name": "Цилиндр Sudo",     "slot": "head", "rarity": "rare",      "atk": 6,  "hp": 12, "coin_bonus": 0.12, "desc": "+6 АТК, +12% G"},
    {"id": "viking_helm",      "name": "Шлем Kernel",      "slot": "head", "rarity": "epic",      "atk": 12, "hp": 26, "coin_bonus": 0.0,  "desc": "+12 АТК, +26 HP"},
    {"id": "wizard_hat",       "name": "Шляпа Vim-Мага",   "slot": "head", "rarity": "epic",      "atk": 16, "hp": 15, "coin_bonus": 0.08, "desc": "+16 АТК, +15 HP, +8% G"},
    {"id": "arch_crown",       "name": "Корона Ядра",      "slot": "head", "rarity": "legendary", "atk": 20, "hp": 40, "coin_bonus": 0.15, "desc": "+20 АТК, +40 HP, +15% G"},
    {"id": "everforest_scarf", "name": "Шарф Everforest",  "slot": "body", "rarity": "common",    "atk": 2,  "hp": 16, "coin_bonus": 0.0,  "desc": "+2 АТК, +16 HP"},
    {"id": "hacker_bowtie",    "name": "Бабочка TTY",      "slot": "body", "rarity": "common",    "atk": 5,  "hp": 8,  "coin_bonus": 0.05, "desc": "+5 АТК, +8 HP, +5% G"},
    {"id": "firewall_shield",  "name": "Щит Файрвола",     "slot": "body", "rarity": "rare",      "atk": 4,  "hp": 34, "coin_bonus": 0.0,  "desc": "+4 АТК, +34 HP"},
    {"id": "gold_chain",       "name": "Цепь Pacman",      "slot": "body", "rarity": "epic",      "atk": 8,  "hp": 18, "coin_bonus": 0.18, "desc": "+8 АТК, +18 HP, +18% G"},
    {"id": "kernel_cape",      "name": "Плащ Systemd",     "slot": "body", "rarity": "epic",      "atk": 14, "hp": 28, "coin_bonus": 0.05, "desc": "+14 АТК, +28 HP, +5% G"},
    {"id": "angel_wings",      "name": "Крылья Wayland",   "slot": "body", "rarity": "legendary", "atk": 18, "hp": 45, "coin_bonus": 0.15, "desc": "+18 АТК, +45 HP, +15% G"},
]

GEAR_BY_ID = {g["id"]: g for g in GEAR_CATALOG}


def _draw_gear_overlay(img: Image.Image, eq: dict, bob: int):
    dr = ImageDraw.Draw(img)
    body_id = eq.get("body")
    head_id = eq.get("head")

    # Body / Accessory gear
    if body_id == "everforest_scarf":
        _rect(dr, 12, 15 + bob, 22, 17 + bob, (131, 192, 146, 255))
        _rect(dr, 13, 17 + bob, 16, 21 + bob, (102, 158, 116, 255))
        _px(dr, 14, 16 + bob, (211, 198, 170, 255))
    elif body_id == "hacker_bowtie":
        _rect(dr, 15, 16 + bob, 19, 18 + bob, (230, 126, 128, 255))
        _px(dr, 17, 17 + bob, (245, 245, 245, 255))
    elif body_id == "firewall_shield":
        _rect(dr, 21, 16 + bob, 26, 23 + bob, (127, 187, 179, 255))
        _rect(dr, 22, 17 + bob, 25, 22 + bob, (30, 35, 38, 255))
        _px(dr, 23, 19 + bob, (131, 192, 146, 255))
    elif body_id == "gold_chain":
        for x in (14, 16, 18, 20):
            _px(dr, x, 16 + bob, (219, 188, 127, 255))
        _rect(dr, 16, 17 + bob, 18, 19 + bob, (245, 210, 90, 255))
    elif body_id == "kernel_cape":
        dr.polygon([(12, 15 + bob), (6, 25 + bob), (12, 26 + bob), (14, 17 + bob)], fill=(190, 55, 70, 255))
        _rect(dr, 12, 15 + bob, 21, 16 + bob, (219, 188, 127, 255))
    elif body_id == "angel_wings":
        dr.polygon([(11, 15 + bob), (3, 10 + bob), (5, 19 + bob), (11, 19 + bob)], fill=(235, 245, 250, 255))
        dr.polygon([(22, 15 + bob), (29, 10 + bob), (27, 19 + bob), (22, 19 + bob)], fill=(220, 235, 245, 255))

    # Head gear
    if head_id == "arch_cap":
        _rect(dr, 12, 5 + bob, 22, 7 + bob, (35, 45, 52, 255))
        _rect(dr, 14, 4 + bob, 21, 5 + bob, (131, 192, 146, 255))
        _rect(dr, 18, 7 + bob, 25, 8 + bob, (24, 30, 34, 255))
    elif head_id == "root_beanie":
        _oval(dr, 12, 3 + bob, 22, 8 + bob, (180, 82, 86, 255))
        _rect(dr, 12, 6 + bob, 22, 8 + bob, (211, 198, 170, 255))
        _oval(dr, 16, 1 + bob, 18, 3 + bob, (235, 235, 235, 255))
    elif head_id == "matrix_shades":
        _rect(dr, 13, 10 + bob, 23, 12 + bob, (14, 18, 20, 255))
        _px(dr, 15, 10 + bob, (131, 192, 146, 255))
        _px(dr, 20, 10 + bob, (131, 192, 146, 255))
    elif head_id == "headphones":
        dr.arc((10, 4 + bob, 24, 14 + bob), 180, 360, fill=(131, 192, 146, 255), width=2)
        _rect(dr, 10, 9 + bob, 12, 13 + bob, (40, 48, 54, 255))
        _rect(dr, 22, 9 + bob, 24, 13 + bob, (40, 48, 54, 255))
    elif head_id == "top_hat":
        _rect(dr, 11, 6 + bob, 23, 7 + bob, (26, 30, 34, 255))
        _rect(dr, 13, 1 + bob, 21, 6 + bob, (32, 37, 42, 255))
        _rect(dr, 13, 5 + bob, 21, 5 + bob, (219, 188, 127, 255))
    elif head_id == "viking_helm":
        _oval(dr, 12, 4 + bob, 22, 8 + bob, (150, 162, 170, 255))
        dr.polygon([(12, 6 + bob), (8, 2 + bob), (11, 7 + bob)], fill=(235, 230, 215, 255))
        dr.polygon([(22, 6 + bob), (26, 2 + bob), (23, 7 + bob)], fill=(235, 230, 215, 255))
    elif head_id == "wizard_hat":
        _rect(dr, 10, 6 + bob, 24, 7 + bob, (54, 46, 86, 255))
        dr.polygon([(12, 6 + bob), (17, 0 + bob), (22, 6 + bob)], fill=(76, 62, 122, 255))
        _px(dr, 17, 4 + bob, (219, 188, 127, 255))
    elif head_id == "arch_crown":
        _rect(dr, 12, 5 + bob, 22, 7 + bob, (235, 195, 70, 255))
        _rect(dr, 12, 3 + bob, 14, 5 + bob, (250, 220, 110, 255))
        _rect(dr, 16, 2 + bob, 18, 5 + bob, (250, 220, 110, 255))
        _rect(dr, 20, 3 + bob, 22, 5 + bob, (250, 220, 110, 255))
        _px(dr, 17, 5 + bob, (131, 192, 146, 255))


# =============================================================================
# UNIQUE MACHINE-BOUND MONOCHROME ARCH LINUX PENGUIN OWNER (PERMANENT!)
# =============================================================================

def _machine_seed() -> bytes:
    for p in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        if os.path.isfile(p):
            try:
                raw = Path(p).read_text(encoding="utf-8").strip()
                if raw:
                    return hashlib.sha256(("ARCHIWORLD:" + raw).encode("utf-8")).digest()
            except Exception:
                pass
    node = f"{platform.node()}:{uuid.getnode()}"
    return hashlib.sha256(("ARCHIWORLD:" + node).encode("utf-8")).digest()


def get_owner_penguin() -> dict:
    """Permanently unique, locked monochrome Arch Linux Penguin profile for this exact computer."""
    digest = _machine_seed()
    crests = ["arch_peak", "mohawk", "spiky", "twin_tuft", "crown_tuft", "smooth"]
    eyewear = ["none", "shades", "monocle", "visor", "round_glasses"]
    necks = ["arch_tie", "scarf", "bowtie", "collar", "bandana"]
    marks = ["arch_logo", "stripe", "diamond", "dots"]
    return {
        "owner_id": "ARCH-" + digest[:2].hex().upper(),
        "crest": crests[digest[2] % len(crests)],
        "eyewear": eyewear[digest[3] % len(eyewear)],
        "neck": necks[digest[4] % len(necks)],
        "belly_mark": marks[digest[5] % len(marks)],
        "beak_style": digest[6] % 3,
    }


def render_penguin(
    frame: int = 0,
    size: int = 96,
    action: str = "idle",
    portrait: bool = False,
    seed_override: str | None = None,
) -> Image.Image:
    """Renders strictly black-and-white monochrome Arch Linux Penguin (32x32 pixel art scaled NEAREST)."""
    if seed_override:
        dg = hashlib.sha256(("NPC:" + seed_override).encode("utf-8")).digest()
        prof = {
            "crest": ["arch_peak", "mohawk", "spiky", "twin_tuft", "crown_tuft", "smooth"][dg[2] % 6],
            "eyewear": ["none", "shades", "monocle", "visor", "round_glasses"][dg[3] % 5],
            "neck": ["arch_tie", "scarf", "bowtie", "collar", "bandana"][dg[4] % 5],
            "belly_mark": ["arch_logo", "stripe", "diamond", "dots"][dg[5] % 4],
            "beak_style": dg[6] % 3,
        }
    else:
        prof = get_owner_penguin()

    # Strict Monochrome Palette (Pure Black / Dark Gray / Mid Gray / Light Gray / Pure White)
    BLK   = (14, 14, 14, 255)
    DARK  = (32, 32, 32, 255)
    MID   = (92, 92, 92, 255)
    LIGHT = (198, 198, 198, 255)
    WHT   = (248, 248, 248, 255)

    f = frame % 4
    bob = (-1 if f in (0, 2) else 0) if action in ("walk", "run") else (-1 if f == 1 else 0)
    l_leg, r_leg = ((-2, 2), (0, 0), (2, -2), (0, 0))[f] if action in ("walk", "run") else (0, 0)
    flap = (-2 if f in (0, 2) else 1) if action in ("walk", "run") else 0

    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)

    # Feet (monochrome light gray)
    _rect(dr, 10 + l_leg, 27, 15 + l_leg, 29, LIGHT)
    _rect(dr, 17 + r_leg, 27, 22 + r_leg, 29, LIGHT)

    # Flippers (left & right)
    dr.polygon([(9, 15 + bob), (3, 19 + bob + flap), (6, 23 + bob + flap), (10, 21 + bob)], fill=DARK)
    dr.polygon([(23, 15 + bob), (29, 19 + bob - flap), (26, 23 + bob - flap), (22, 21 + bob)], fill=DARK)

    # Round Tux body + bright white belly
    _oval(dr, 8, 13 + bob, 24, 28 + bob, DARK)
    _oval(dr, 11, 15 + bob, 21, 27 + bob, WHT)

    # Unique chest/belly monochrome mark (Arch triangle / stripe / diamond / dots)
    bm = prof["belly_mark"]
    if bm == "arch_logo":
        dr.polygon([(16, 18 + bob), (13, 24 + bob), (15, 24 + bob), (16, 22 + bob), (17, 24 + bob), (19, 24 + bob)], fill=DARK)
    elif bm == "stripe":
        _rect(dr, 12, 21 + bob, 20, 22 + bob, MID)
    elif bm == "diamond":
        dr.polygon([(16, 18 + bob), (13, 21 + bob), (16, 24 + bob), (19, 21 + bob)], fill=MID)
    else:
        _px(dr, 14, 20 + bob, MID); _px(dr, 18, 20 + bob, MID); _px(dr, 16, 22 + bob, DARK)

    # Unique monochrome neckwear
    nk = prof["neck"]
    if nk == "scarf":
        _rect(dr, 10, 14 + bob, 22, 16 + bob, MID)
        _rect(dr, 18, 16 + bob, 21, 20 + bob, LIGHT)
    elif nk == "bowtie":
        _rect(dr, 13, 15 + bob, 19, 17 + bob, BLK)
        _px(dr, 16, 16 + bob, WHT)
    elif nk == "arch_tie":
        dr.polygon([(16, 15 + bob), (14, 20 + bob), (16, 22 + bob), (18, 20 + bob)], fill=BLK)
    elif nk == "collar":
        _rect(dr, 11, 14 + bob, 21, 15 + bob, LIGHT)
        _px(dr, 16, 15 + bob, BLK)

    # Head
    _oval(dr, 9, 5 + bob, 23, 16 + bob, DARK)
    _oval(dr, 11, 8 + bob, 21, 15 + bob, WHT)
    # Monochrome forehead V (Tux style)
    dr.polygon([(10, 6 + bob), (16, 10 + bob), (22, 6 + bob)], fill=DARK)

    # Unique permanent head crest
    cr = prof["crest"]
    if cr == "arch_peak":
        dr.polygon([(13, 6 + bob), (16, 1 + bob), (19, 6 + bob)], fill=DARK)
        _px(dr, 16, 3 + bob, WHT)
    elif cr == "mohawk":
        _rect(dr, 15, 1 + bob, 17, 5 + bob, MID)
        _px(dr, 16, 1 + bob, WHT)
    elif cr == "spiky":
        dr.polygon([(12, 6 + bob), (11, 2 + bob), (15, 5 + bob)], fill=DARK)
        dr.polygon([(16, 5 + bob), (16, 1 + bob), (19, 5 + bob)], fill=DARK)
        dr.polygon([(19, 6 + bob), (22, 2 + bob), (21, 6 + bob)], fill=DARK)
    elif cr == "twin_tuft":
        _rect(dr, 12, 2 + bob, 13, 5 + bob, MID)
        _rect(dr, 19, 2 + bob, 20, 5 + bob, MID)
    elif cr == "crown_tuft":
        _rect(dr, 13, 3 + bob, 19, 5 + bob, LIGHT)
        _px(dr, 16, 2 + bob, WHT)

    # Eyes (crisp monochrome)
    _rect(dr, 12, 9 + bob, 14, 11 + bob, BLK)
    _rect(dr, 18, 9 + bob, 20, 11 + bob, BLK)
    _px(dr, 12, 9 + bob, WHT)
    _px(dr, 18, 9 + bob, WHT)

    # Unique permanent monochrome eyewear
    ew = prof["eyewear"]
    if ew == "shades":
        _rect(dr, 11, 9 + bob, 15, 11 + bob, BLK)
        _rect(dr, 17, 9 + bob, 21, 11 + bob, BLK)
        _rect(dr, 15, 10 + bob, 17, 10 + bob, MID)
        _px(dr, 12, 9 + bob, LIGHT); _px(dr, 18, 9 + bob, LIGHT)
    elif ew == "monocle":
        dr.rectangle((17, 8 + bob, 21, 12 + bob), outline=MID)
        dr.line([(21, 12 + bob), (22, 16 + bob)], fill=MID)
    elif ew == "visor":
        _rect(dr, 11, 9 + bob, 21, 11 + bob, BLK)
        _rect(dr, 12, 10 + bob, 20, 10 + bob, LIGHT)
    elif ew == "round_glasses":
        dr.rectangle((11, 8 + bob, 15, 12 + bob), outline=MID)
        dr.rectangle((17, 8 + bob, 21, 12 + bob), outline=MID)
        _px(dr, 16, 10 + bob, MID)

    # Monochrome Beak (light gray + dark outline)
    if prof["beak_style"] == 0:
        dr.polygon([(14, 12 + bob), (18, 12 + bob), (16, 15 + bob)], fill=LIGHT)
    elif prof["beak_style"] == 1:
        _rect(dr, 14, 12 + bob, 18, 13 + bob, LIGHT)
        _rect(dr, 15, 14 + bob, 17, 14 + bob, MID)
    else:
        dr.polygon([(14, 12 + bob), (20, 13 + bob), (14, 14 + bob)], fill=LIGHT)

    img = _auto_outline(img, BLK)

    if portrait:
        # Crisp framed pure monochrome avatar for Waybar, Eww Control Center, Powermenu, Hyprlock & Fastfetch!
        bg = Image.new("RGBA", (size, size), (24, 24, 24, 255))
        bdr = ImageDraw.Draw(bg)
        # Subtle monochrome Arch triangle watermark behind penguin
        cx, cy = size // 2, size // 2
        bdr.polygon([(cx, int(size * 0.12)), (int(size * 0.14), int(size * 0.88)), (int(size * 0.86), int(size * 0.88))], outline=(54, 54, 54, 255))
        spr_sz = int(size * 0.84)
        spr = img.resize((spr_sz, spr_sz), Image.Resampling.NEAREST)
        bg.alpha_composite(spr, ((size - spr_sz) // 2, (size - spr_sz) // 2 + int(size * 0.03)))
        bdr.rounded_rectangle((2, 2, size - 3, size - 3), radius=size // 8, outline=(200, 200, 200, 170), width=max(2, size // 64))
        return bg

    return img.resize((size, size), Image.Resampling.NEAREST)


# =============================================================================
# HARD ECONOMY, WARDROBE & AFK COINS SAVE SYSTEM
# =============================================================================

def default_save() -> dict:
    return {
        "version": 3,
        "theme": "auto",
        "owner": get_owner_penguin(),
        "active_id": 0,
        "unlocked": [0],
        "pets": {
            "0": {"hunger": 82.0, "happiness": 85.0, "energy": 88.0, "xp": 0, "level": 1},
        },
        "coins": 0,
        "pokeballs": 2,
        "potions": 2,
        "wardrobe": [],
        "equipped": {"head": None, "body": None},
        "inventory": {"berry": 3, "peach": 0, "ramen": 0, "honey": 0, "energy": 0, "star": 0},
        "scores": {"chests": 0, "bosses": 0, "wins": 0, "afk_earned": 0},
        "quests": {
            "chests_3": {"progress": 0, "goal": 3, "reward": 120, "done": False},
            "wins_3":   {"progress": 0, "goal": 3, "reward": 150, "done": False},
            "catch_1":  {"progress": 0, "goal": 1, "reward": 200, "done": False},
            "boss_1":   {"progress": 0, "goal": 1, "reward": 500, "done": False},
        },
        "last_tick": time.time(),
        "last_afk_tick": time.time(),
        "last_tab_coin": 0.0,
    }


def get_gear_bonuses(save: dict) -> dict:
    eq = save.get("equipped") or {}
    atk, hp, cb = 0, 0, 0.0
    for slot in ("head", "body"):
        gid = eq.get(slot)
        g = GEAR_BY_ID.get(gid)
        if g:
            atk += g["atk"]
            hp += g["hp"]
            cb += g["coin_bonus"]
    return {"atk": atk, "hp": hp, "coin_bonus": cb}


def equip_gear(save: dict, gear_id: str | None, slot: str | None = None):
    global _CACHED_EQUIPPED
    eq = save.setdefault("equipped", {"head": None, "body": None})
    if gear_id is None and slot:
        eq[slot] = None
    elif gear_id in GEAR_BY_ID and gear_id in save.get("wardrobe", []):
        g = GEAR_BY_ID[gear_id]
        eq[g["slot"]] = None if eq.get(g["slot"]) == gear_id else gear_id
    _CACHED_EQUIPPED = dict(eq)
    persist_save(save)


def grant_afk_coins(amount: int = 2, cooldown_sec: float = 15.0) -> int:
    """Awards passive AFK coins for session uptime or opening workspace windows/tabs."""
    save = load_save()
    now = time.time()
    if cooldown_sec > 0 and (now - float(save.get("last_tab_coin", 0.0))) < cooldown_sec:
        return 0
    if cooldown_sec > 0:
        save["last_tab_coin"] = now
    save["coins"] = int(save.get("coins", 0)) + amount
    sc = save.setdefault("scores", {})
    sc["afk_earned"] = int(sc.get("afk_earned", 0)) + amount
    persist_save(save)
    return amount


def load_save() -> dict:
    global _CACHED_EQUIPPED
    if SAVE_FILE.exists():
        try:
            data = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "active_id" in data:
                base = default_save()
                for k, v in base.items():
                    data.setdefault(k, v)
                # Owner penguin is permanently bound to this computer
                data["owner"] = get_owner_penguin()
                if not data["unlocked"]:
                    data["unlocked"] = [0]
                _CACHED_EQUIPPED = dict(data.get("equipped") or {})
                return data
        except Exception:
            pass
    data = default_save()
    _CACHED_EQUIPPED = dict(data.get("equipped") or {})
    persist_save(data)
    return data


def persist_save(data: dict):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SAVE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(SAVE_FILE)


def get_pet_state(save: dict, sid: int | None = None) -> dict:
    pid = str(save["active_id"] if sid is None else sid)
    if pid not in save["pets"]:
        save["pets"][pid] = {"hunger": 85.0, "happiness": 85.0, "energy": 90.0, "xp": 0, "level": 1}
    return save["pets"][pid]


def grant_xp(save: dict, xp: int, coins: int = 0) -> bool:
    """Grants XP (and coins ONLY when passed from mini-games). No free species unlocks!"""
    st = get_pet_state(save)
    sp = CATALOG[save["active_id"] % len(CATALOG)]
    if sp["personality"] == "Умный":
        xp = int(xp * 1.2)
    st["xp"] = int(st.get("xp", 0)) + xp
    save["coins"] = int(save.get("coins", 0)) + coins
    leveled = False
    while st["xp"] >= st["level"] * 75:
        st["xp"] -= st["level"] * 75
        st["level"] += 1
        leveled = True
    persist_save(save)
    return leveled


def roll_egg_species(save: dict, egg_id: str) -> tuple[dict, bool]:
    """Rolls a species according to egg rarity weights; prioritizes unowned species."""
    egg = next((e for e in EGG_CATALOG if e["id"] == egg_id), EGG_CATALOG[0])
    weights = egg["weights"]
    rarities = list(weights.keys())
    probs = [weights[r] for r in rarities]
    chosen_rarity = random.choices(rarities, weights=probs, k=1)[0]

    unlocked = set(save.get("unlocked", []))
    pool = [s for s in CATALOG if s["rarity"] == chosen_rarity and s["id"] not in unlocked]
    if not pool:
        pool = [s for s in CATALOG if s["id"] not in unlocked]
    if not pool:
        pool = [s for s in CATALOG if s["rarity"] == chosen_rarity] or CATALOG

    sp = random.choice(pool)
    is_new = sp["id"] not in unlocked
    if is_new:
        save["unlocked"].append(sp["id"])
        get_pet_state(save, sp["id"])
    else:
        # Duplicate bonus: +100 XP & partial coin refund
        get_pet_state(save, sp["id"])["xp"] += 100
        save["coins"] = save.get("coins", 0) + egg["cost"] // 3
    persist_save(save)
    return sp, is_new


def tick_decay(save: dict) -> dict:
    now = time.time()
    dt = max(0.0, min(7200.0, now - float(save.get("last_tick", now))))
    save["last_tick"] = now
    if dt < 15:
        return save
    sp = CATALOG[save["active_id"] % len(CATALOG)]
    h_rate, m_rate, e_rate = sp["decay"]
    st = get_pet_state(save)
    mins = dt / 60.0
    st["hunger"] = max(5.0, st["hunger"] - mins * 0.25 * h_rate)
    st["happiness"] = max(5.0, st["happiness"] - mins * 0.20 * m_rate)
    st["energy"] = max(10.0, st["energy"] - mins * 0.16 * e_rate)
    persist_save(save)
    return save


# =============================================================================
# LIVE EMOTION SYNC (Control Square <-> Roaming Pet)
# =============================================================================

def write_live_mood(mood: str, action: str = "idle", status: str = "", surface: str = "", command: str | None = None):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "mood": mood,
        "action": action,
        "status": status,
        "surface": surface,
        "command": command or "",
        "ts": time.time(),
    }
    try:
        tmp = LIVE_MOOD_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        tmp.replace(LIVE_MOOD_FILE)
    except Exception:
        pass


def read_live_mood() -> dict:
    if LIVE_MOOD_FILE.exists():
        try:
            d = json.loads(LIVE_MOOD_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {"mood": "idle", "action": "idle", "status": "Гуляет по экрану", "surface": "Рабочий стол", "command": "", "ts": 0}


# =============================================================================
# REAL SURFACE & CURSOR PHYSICS DETECTOR (Hyprland + Windows)
# =============================================================================

def get_cursor_pos() -> tuple[int, int] | None:
    if IS_WINDOWS:
        try:
            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
            pt = POINT()
            if ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
                return (int(pt.x), int(pt.y))
        except Exception:
            return None
    # Ultra-fast (~0.3ms) direct Hyprland IPC Unix socket query!
    rt = os.environ.get("XDG_RUNTIME_DIR")
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if rt and sig:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(0.05)
                s.connect(f"{rt}/hypr/{sig}/.socket.sock")
                s.sendall(b"cursorpos")
                raw = s.recv(64).decode("utf-8", errors="ignore").strip()
            parts = raw.split(",")
            if len(parts) == 2:
                return (int(parts[0].strip()), int(parts[1].strip()))
        except Exception:
            pass
    try:
        out = subprocess.check_output(["hyprctl", "cursorpos"], text=True, timeout=0.3).strip()
        parts = out.split(",")
        if len(parts) == 2:
            return (int(parts[0].strip()), int(parts[1].strip()))
    except Exception:
        pass
    return None


def _uncovered_spans(x0: int, x1: int, y: int, blockers: list[tuple[int, int, int, int]], min_w: int = 92) -> list[tuple[int, int]]:
    """Computes horizontal sub-intervals of [x0, x1] at top-edge y that are NOT occluded by any blocker."""
    spans = [(x0, x1)]
    # A blocker occludes a surface's top edge if it overlaps vertically with the standing zone [y - 54, y + 14]
    for bx, by, bw, bh in blockers:
        if by <= y + 14 and (by + bh) >= y - 54:
            bx1 = bx + bw
            nxt = []
            for s0, s1 in spans:
                if bx1 <= s0 or bx >= s1:
                    nxt.append((s0, s1))
                else:
                    if bx > s0:
                        nxt.append((s0, bx))
                    if bx1 < s1:
                        nxt.append((bx1, s1))
            spans = nxt
            if not spans:
                break
    return [(a, b) for (a, b) in spans if (b - a) >= min_w]


def get_desktop_surfaces(scr_w: int, scr_h: int) -> tuple[list[dict], bool]:
    """
    Returns (surfaces, is_fullscreen) containing ONLY genuinely VISIBLE, UNCOVERED surfaces
    on the currently active workspace & focused monitor!
    Never returns hidden/other-workspace windows or desktop widgets covered by open windows.
    """
    surfaces: list[dict] = []
    is_fs = False
    MIN_TOP_Y = 108  # Keep clear of top bar / Waybar so pet never clips into the panel

    if IS_WINDOWS:
        try:
            user32 = ctypes.windll.user32
            dwmapi = ctypes.windll.dwmapi

            class RECT(ctypes.Structure):
                _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

            WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            occluders: list[tuple[int, int, int, int]] = []

            def _cb(hwnd, _lp):
                if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                    return True
                # Skip cloaked UWP / other-virtual-desktop windows on Windows 10/11!
                cloaked = ctypes.c_int(0)
                try:
                    dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
                    if cloaked.value != 0:
                        return True
                except Exception:
                    pass
                buf = ctypes.create_unicode_buffer(128)
                user32.GetWindowTextW(hwnd, buf, 128)
                title = buf.value.strip()
                if not title or "Pixel Tamagotchi" in title:
                    return True
                rect = RECT()
                if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    w = rect.right - rect.left
                    h = rect.bottom - rect.top
                    if w >= 140 and h >= 100 and rect.right > 0 and rect.left < scr_w and rect.bottom > 0 and rect.top < scr_h:
                        rx0 = max(0, int(rect.left))
                        rx1 = min(scr_w, int(rect.right))
                        ry = int(rect.top)
                        if ry >= MIN_TOP_Y and w < scr_w - 30:
                            for sx0, sx1 in _uncovered_spans(rx0, rx1, ry, occluders):
                                surfaces.append({
                                    "x": sx0,
                                    "y": ry,
                                    "w": sx1 - sx0,
                                    "h": int(h),
                                    "kind": "window",
                                    "label": title[:22],
                                    "full_x": rx0,
                                    "full_w": rx1 - rx0,
                                })
                        occluders.append((rx0, ry, rx1 - rx0, int(h)))
                return True

            user32.EnumWindows(WNDENUMPROC(_cb), 0)
        except Exception:
            pass
    else:
        mon_id = 0
        mon_name = None
        mon_x, mon_y = 0, 0
        active_ws = None
        try:
            mons = json.loads(subprocess.check_output(["hyprctl", "-j", "monitors"], text=True, timeout=0.4))
            focused_mon = next((m for m in mons if m.get("focused")), mons[0] if mons else None)
            if focused_mon:
                mon_id = int(focused_mon.get("id", 0))
                mon_name = focused_mon.get("name")
                mon_x = int(focused_mon.get("x", 0))
                mon_y = int(focused_mon.get("y", 0))
                active_ws = focused_mon.get("activeWorkspace", {}).get("id")
        except Exception:
            pass

        if active_ws is None:
            try:
                active_ws = json.loads(subprocess.check_output(["hyprctl", "-j", "activeworkspace"], text=True, timeout=0.4)).get("id")
            except Exception:
                active_ws = None

        # 1) Collect ONLY mapped, non-hidden windows on the ACTIVE workspace of the FOCUSED monitor!
        active_win_rects: list[tuple[int, int, int, int]] = []
        floating_rects: list[tuple[int, int, int, int]] = []
        raw_wins: list[dict] = []

        try:
            clients = json.loads(subprocess.check_output(["hyprctl", "-j", "clients"], text=True, timeout=0.4))
            for c in clients:
                if not c.get("mapped") or c.get("hidden"):
                    continue
                ws_id = c.get("workspace", {}).get("id")
                if active_ws is not None and ws_id != active_ws:
                    continue
                if ws_id is not None and ws_id < 0:
                    continue
                if int(c.get("monitor", mon_id)) != mon_id:
                    continue
                if c.get("fullscreen") == 2:
                    is_fs = True
                at = c.get("at") or [0, 0]
                sz = c.get("size") or [0, 0]
                wx = int(at[0]) - mon_x
                wy = int(at[1]) - mon_y
                ww = int(sz[0])
                wh = int(sz[1])
                if ww >= 120 and wh >= 80:
                    raw_wins.append({
                        "x": wx, "y": wy, "w": ww, "h": wh,
                        "floating": bool(c.get("floating")),
                        "label": (c.get("class") or "Окно")[:20],
                    })
                    active_win_rects.append((wx, wy, ww, wh))
                    if c.get("floating"):
                        floating_rects.append((wx, wy, ww, wh))
        except Exception:
            pass

        for w in raw_wins:
            # Tiled windows can be occluded by floating windows above them
            blockers = floating_rects if not w["floating"] else []
            wx0 = max(0, w["x"])
            wx1 = min(scr_w, w["x"] + w["w"])
            # Include window for peeking if it has space on left/right, and for roof-walking ONLY if y >= MIN_TOP_Y
            can_walk_top = w["y"] >= MIN_TOP_Y
            spans = _uncovered_spans(wx0, wx1, w["y"], blockers) if can_walk_top else []
            if spans:
                for sx0, sx1 in spans:
                    surfaces.append({
                        "x": sx0,
                        "y": w["y"],
                        "w": sx1 - sx0,
                        "h": w["h"],
                        "kind": "window",
                        "walkable": True,
                        "label": w["label"],
                        "full_x": w["x"],
                        "full_w": w["w"],
                    })
            else:
                # Window is visible on active workspace (may be used for side peeking if space exists, NOT roof walking)
                surfaces.append({
                    "x": wx0,
                    "y": w["y"],
                    "w": max(0, wx1 - wx0),
                    "h": w["h"],
                    "kind": "window",
                    "walkable": False,
                    "label": w["label"],
                    "full_x": w["x"],
                    "full_w": w["w"],
                })

        # 2) Desktop widgets (Layer.BOTTOM) — ONLY include if genuinely UNCOVERED by ALL active workspace windows!
        try:
            layers = json.loads(subprocess.check_output(["hyprctl", "-j", "layers"], text=True, timeout=0.4))
            mon_layers = layers.get(mon_name) if (mon_name and mon_name in layers) else (next(iter(layers.values()), None))
            if mon_layers:
                for lvl, items in mon_layers.get("levels", {}).items():
                    for lay in items:
                        if lay.get("namespace") != "hyprnest-widget":
                            continue
                        lx = int(lay.get("x", 0))
                        ly = int(lay.get("y", 0))
                        lw = int(lay.get("w", 0))
                        lh = int(lay.get("h", 0))
                        if ly < MIN_TOP_Y or lw < 96:
                            continue
                        # Check if ANY window on active workspace covers this widget!
                        for sx0, sx1 in _uncovered_spans(lx, lx + lw, ly, active_win_rects, min_w=96):
                            # Also check widget body center is not hidden behind an open window
                            mid_x = (sx0 + sx1) // 2
                            mid_y = ly + min(40, lh // 2)
                            covered_body = any(
                                bx <= mid_x <= bx + bw and by <= mid_y <= by + bh
                                for (bx, by, bw, bh) in active_win_rects
                            )
                            if not covered_body:
                                surfaces.append({
                                    "x": sx0,
                                    "y": ly,
                                    "w": sx1 - sx0,
                                    "h": lh,
                                    "kind": "widget",
                                    "walkable": True,
                                    "label": "Виджет",
                                })
        except Exception:
            pass

        # 3) Desktop icons — ONLY if ZERO windows are open on this workspace!
        if not active_win_rects:
            for row_i in range(1, 5):
                iy = 78 + row_i * 102
                if iy >= MIN_TOP_Y:
                    surfaces.append({
                        "x": 22,
                        "y": iy,
                        "w": 84,
                        "h": 84,
                        "kind": "icon",
                        "walkable": True,
                        "label": "Иконка",
                    })

    # Always include bottom screen floor surface
    floor_margin = 44 if IS_WINDOWS else 6
    surfaces.append({
        "x": 0,
        "y": scr_h - floor_margin,
        "w": scr_w,
        "h": floor_margin,
        "kind": "floor",
        "walkable": True,
        "label": "Рабочий стол",
    })
    return surfaces, is_fs
