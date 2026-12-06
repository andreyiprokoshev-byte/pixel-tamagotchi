#!/usr/bin/env python3
"""Open-Source Pokemon Fan Games Shelf with realistic painted box-art covers & 1-click launcher."""
import os
import platform
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

IS_WINDOWS = platform.system() == "Windows"
LOCAL_GAMES_DIR = Path.home() / "Games/OpenPokemon"


def _covers_dir() -> Path:
    # Support PyInstaller frozen bundle (_MEIPASS), standalone repo (assets/covers), and Hyprland (~/.config/hyprnest/tamagotchi/covers)
    candidates = []
    if hasattr(sys, "_MEIPASS"):
        candidates.append(Path(sys._MEIPASS) / "assets/covers")
        candidates.append(Path(sys._MEIPASS) / "covers")
    here = Path(__file__).resolve().parent
    candidates.extend([
        here / "covers",
        here.parent / "assets/covers",
        Path.home() / ".config/hyprnest/tamagotchi/covers",
    ])
    for p in candidates:
        if p.is_dir():
            return p
    return candidates[0]


GAMES = [
    {
        "id": "pokerogue",
        "title": "PokéRogue",
        "genre": "Рогалик RPG",
        "mode": "instant",
        "license": "AGPL-3.0",
        "badge_color": "#ef4444",
        "accent": "#fb923c",
        "play_url": "https://pokerogue.net/",
        "repo_url": "https://github.com/pagefaultgames/pokerogue",
        "controls": "Клавиатура (WASD/Стрелки, Z/X) + Геймпад · Автосейвы",
        "desc": "Культовый open-source рогалик: бесконечные волны, биомы, боссы и мега-эволюции.",
    },
    {
        "id": "autochess",
        "title": "Pokémon Auto Chess",
        "genre": "Автошахматы",
        "mode": "instant",
        "license": "Open-Source",
        "badge_color": "#38bdf8",
        "accent": "#818cf8",
        "play_url": "https://pokemon-auto-chess.com/",
        "repo_url": "https://github.com/keldaanCommunity/pokemonAutoChess",
        "controls": "Мышь / Горячие клавиши · Онлайн и против ботов",
        "desc": "Тактический автобаттлер: собирай синергии стихий, эволюционируй команду и побеждай.",
    },
    {
        "id": "pokeclicker",
        "title": "PokéClicker",
        "genre": "RPG-Кликер",
        "mode": "instant",
        "license": "MIT",
        "badge_color": "#10b981",
        "accent": "#34d399",
        "play_url": "https://www.pokeclicker.com/",
        "repo_url": "https://github.com/pokeclicker/pokeclicker",
        "controls": "Мышь + Автобой · Прогресс сохраняется автоматически",
        "desc": "Затягивающее приключение по всем регионам: ловля покемонов, гимы, подземелья и квесты.",
    },
    {
        "id": "showdown",
        "title": "Pokémon Showdown",
        "genre": "Арена PvP",
        "mode": "instant",
        "license": "MIT",
        "badge_color": "#f59e0b",
        "accent": "#fbbf24",
        "play_url": "https://play.pokemonshowdown.com/",
        "repo_url": "https://github.com/smogon/pokemon-showdown",
        "controls": "Мышь / Клавиатура · Рейтинговые бои и конструктор команд",
        "desc": "Главный open-source симулятор соревновательных битв со всеми поколениями и механиками.",
    },
    {
        "id": "tuxemon",
        "title": "Tuxemon",
        "genre": "Открытый мир",
        "mode": "desktop",
        "bin_names": ["tuxemon"],
        "license": "GPL-3.0",
        "badge_color": "#22c55e",
        "accent": "#4ade80",
        "play_url": "https://github.com/Tuxemon/Tuxemon/releases",
        "repo_url": "https://github.com/Tuxemon/Tuxemon",
        "controls": "Клавиатура + Геймпад · Офлайн RPG на Python",
        "desc": "Полноценная свободная RPG с открытым миром, сюжетом, городами и сотнями монстров.",
    },
    {
        "id": "pokewilds",
        "title": "PokéWilds",
        "genre": "Выживание",
        "mode": "desktop",
        "bin_names": ["pokewilds"],
        "license": "Open-Source",
        "badge_color": "#ec4899",
        "accent": "#f472b6",
        "play_url": "https://github.com/SheerSt/pokewilds/releases",
        "repo_url": "https://github.com/SheerSt/pokewilds",
        "controls": "Клавиатура + Геймпад · Строительство базы и исследование",
        "desc": "Процедурная песочница-выживание: строй дом, приручай покемонов, летай и исследуй острова.",
    },
    {
        "id": "sunday",
        "title": "Pokémon Sunday",
        "genre": "Сюжетная RPG",
        "mode": "desktop",
        "bin_names": ["pokemon-sunday"],
        "license": "Open-Source",
        "badge_color": "#a855f7",
        "accent": "#c084fc",
        "play_url": "https://github.com/soft-shade/Pokemon-Sunday/releases",
        "repo_url": "https://github.com/soft-shade/Pokemon-Sunday",
        "controls": "Клавиатура + Геймпад · Нативные сборки Linux и Windows",
        "desc": "Фанатская сюжетная RPG с новым регионом Кираки, 8 гимами и механиками 9-го поколения.",
    },
    {
        "id": "pokete",
        "title": "Pokete",
        "genre": "Кибер-RPG",
        "mode": "desktop",
        "bin_names": ["pokete"],
        "license": "GPL-3.0",
        "badge_color": "#06b6d4",
        "accent": "#22d3ee",
        "play_url": "https://github.com/lxgr-linux/pokete/releases",
        "repo_url": "https://github.com/lxgr-linux/pokete",
        "controls": "WASD · Лёгкая олдскульная RPG для Linux и Windows",
        "desc": "Стильная open-source RPG про ловлю монстров с живым миром и быстрыми сражениями.",
    },
]


def load_font(size: int, bold: bool = True):
    candidates = [
        "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Bold.ttf" if bold else "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-SemiBold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _hex_rgb(hx: str) -> tuple[int, int, int]:
    h = hx.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def get_cover_card(game: dict, width: int = 190, height: int = 252) -> Image.Image:
    """Returns a sleek realistic AAA cover image with Hyprland glass vignette & typography overlay."""
    cov_path = _covers_dir() / f"{game['id']}.jpg"
    if cov_path.is_file():
        img = Image.open(cov_path).convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)
    else:
        img = Image.new("RGBA", (width, height), (22, 27, 40, 255))

    # Smooth dark cinematic bottom gradient so title is crisp and readable
    grad = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdr = ImageDraw.Draw(grad)
    start_y = int(height * 0.56)
    for y in range(start_y, height):
        t = (y - start_y) / max(1, height - start_y)
        alpha = int(min(238, (t ** 1.35) * 245))
        gdr.line((0, y, width, y), fill=(10, 14, 24, alpha))
    # Subtle top vignette for badge readability
    for y in range(0, 34):
        alpha = int((1.0 - y / 34.0) * 150)
        gdr.line((0, y, width, y), fill=(10, 14, 24, alpha))
    img = Image.alpha_composite(img, grad)

    dr = ImageDraw.Draw(img)
    acc = _hex_rgb(game["accent"])
    badge_bg = _hex_rgb(game["badge_color"])

    # Top-left genre pill
    f_badge = load_font(10, bold=True)
    badge_txt = game["genre"].upper()
    bb = dr.textbbox((0, 0), badge_txt, font=f_badge)
    bw = (bb[2] - bb[0]) + 14
    dr.rounded_rectangle((8, 8, 8 + bw, 25), radius=8, fill=(*badge_bg, 225))
    dr.text((15, 10), badge_txt, font=f_badge, fill=(255, 255, 255, 255))

    # Top-right instant / desktop indicator
    tag_txt = "▶ INSTANT" if game["mode"] == "instant" else "OPEN-SRC"
    tb = dr.textbbox((0, 0), tag_txt, font=f_badge)
    tw = (tb[2] - tb[0]) + 12
    dr.rounded_rectangle((width - tw - 8, 8, width - 8, 25), radius=8, fill=(15, 23, 42, 210), outline=(*acc, 180), width=1)
    dr.text((width - tw - 2, 10), tag_txt, font=f_badge, fill=(*acc, 255))

    # Bottom title & license
    f_title = load_font(14, bold=True)
    f_sub = load_font(10, bold=False)
    dr.text((10, height - 42), game["title"], font=f_title, fill=(248, 250, 252, 255))
    dr.text((10, height - 21), f"{game['license']} · Free & Open Source", font=f_sub, fill=(*acc, 235))

    # Crisp rounded Hyprland glass rim
    dr.rounded_rectangle((1, 1, width - 2, height - 2), radius=12, outline=(*acc, 110), width=2)
    return img


def find_local_binary(game: dict) -> str | None:
    for name in game.get("bin_names", []):
        found = shutil.which(name)
        if found:
            return found
    gdir = LOCAL_GAMES_DIR / game["id"]
    if gdir.is_dir():
        for cand in gdir.iterdir():
            if cand.is_file() and (os.access(cand, os.X_OK) or cand.suffix.lower() in (".exe", ".appimage", ".sh")):
                return str(cand)
    return None


def launch_game(game: dict) -> str:
    """Launches instant open-source games in clean standalone app-window mode, or desktop games directly."""
    if game["mode"] == "desktop":
        local_bin = find_local_binary(game)
        if local_bin:
            kw = {"creationflags": subprocess.DETACHED_PROCESS} if IS_WINDOWS else {"start_new_session": True}
            if game["id"] == "pokete" and not IS_WINDOWS:
                term = shutil.which("alacritty") or shutil.which("kitty") or shutil.which("foot") or shutil.which("xterm")
                if term:
                    subprocess.Popen([term, "-e", local_bin], **kw)
                    return f"Запущен {game['title']}!"
            subprocess.Popen([local_bin], **kw)
            return f"Запущен {game['title']}!"
        webbrowser.open(game["play_url"])
        return f"Открыта страница релиза {game['title']} (скачай и распакуй в ~/Games/OpenPokemon/{game['id']})"

    # Instant web open-source game -> open as standalone borderless app window (Chromium/Edge/Chrome)
    url = game["play_url"]
    if IS_WINDOWS:
        browsers = [
            Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
            Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Google/Chrome/Application/chrome.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "BraveSoftware/Brave-Browser/Application/brave.exe",
        ]
        for b in browsers:
            if b.is_file():
                subprocess.Popen([str(b), f"--app={url}"], creationflags=subprocess.DETACHED_PROCESS)
                return f"Запущен {game['title']} в отдельном окне!"
    else:
        for bname in ("chromium", "google-chrome-stable", "google-chrome", "brave", "vivaldi-stable", "microsoft-edge-stable"):
            b = shutil.which(bname)
            if b:
                subprocess.Popen([b, f"--app={url}"], start_new_session=True)
                return f"Запущен {game['title']} в отдельном окне!"

    webbrowser.open(url)
    return f"Открыт {game['title']} в браузере!"
