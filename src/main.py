#!/usr/bin/env python3
"""Pixel Tamagotchi V2 — Hyprland-Styled Desktop Pet (Surface-Anchored + Cursor Chase + Mood Sync + Egg Hatching + Open-Source Shelf)."""
import math
import os
import platform
import random
import sys
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk
from PIL import Image, ImageOps, ImageTk

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import engine
import games_catalog as gcat

IS_WINDOWS = platform.system() == "Windows"
CHROMA_KEY = "#010203"

# Hyprland Glass Theme Defaults (Everforest Sage Green — dynamically switchable via 🎨 button!)
BG_MAIN = "#1e2326"
BG_CARD = "#232a2e"
BG_ELEV = "#2d353b"
HYPR_CYAN = "#83c092"
HYPR_MINT = "#a7c080"
HYPR_PINK = "#d699b6"
HYPR_GOLD = "#dbbc7f"
HYPR_PURPLE = "#d699b6"
HYPR_RED = "#e67e80"
FG_MAIN = "#d3c6aa"
FG_MUTED = "#9da9a0"
BORDER = "#475258"

FONT_UI = ("Segoe UI" if IS_WINDOWS else "DejaVu Sans", 9)
FONT_BOLD = ("Segoe UI" if IS_WINDOWS else "DejaVu Sans", 9, "bold")
FONT_TITLE = ("Segoe UI" if IS_WINDOWS else "DejaVu Sans", 11, "bold")
FONT_MONO = ("Consolas" if IS_WINDOWS else "DejaVu Sans Mono", 9, "bold")


def pil_to_tk(img: Image.Image) -> ImageTk.PhotoImage:
    return ImageTk.PhotoImage(img)


class RoamingPetWindow(tk.Toplevel):
    """Surface-anchored roaming 32x32 pixel Pokemon with window/edge walking, rare cursor chase & live mood sync."""

    def __init__(self, app: "PixelTamagotchiApp"):
        super().__init__(app.root)
        self.app = app
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        if IS_WINDOWS:
            self.configure(bg=CHROMA_KEY)
            self.attributes("-transparentcolor", CHROMA_KEY)
            self._bg = CHROMA_KEY
        else:
            self._bg = BG_MAIN
            self.configure(bg=self._bg)

        self.win_w = 176
        self.win_h = 136
        self.foot_y_offset = 128
        self.scr_w = self.winfo_screenwidth()
        self.scr_h = self.winfo_screenheight()

        self.surfaces: list[dict] = []
        self.current_surf = {"x": 0, "y": self.scr_h - (44 if IS_WINDOWS else 10), "w": self.scr_w, "h": 44, "kind": "floor", "label": "Рабочий стол"}
        self.x = float(self.scr_w * 0.48)
        self.y = float(self.current_surf["y"] - self.foot_y_offset)
        self.vx = 2.6
        self.vy = 0.0
        self.facing_left = False

        self.state = "walk"
        self.state_until = time.time() + 6.0
        self.frame = 0
        self.tick = 0
        self.bubble_text = ""
        self.bubble_until = 0.0
        self.drag_off = (0, 0)
        self.drag_moved = False
        self.last_surf_poll = 0.0
        self.chase_cooldown_until = time.time() + random.uniform(25.0, 45.0)
        self._photo = None

        self.canvas = tk.Canvas(
            self,
            width=self.win_w,
            height=self.win_h,
            bg=self._bg,
            highlightthickness=0 if IS_WINDOWS else 1,
            highlightbackground=HYPR_CYAN,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)

        self.bubble_rect = self.canvas.create_rectangle(6, 4, self.win_w - 6, 30, fill="#111827", outline=HYPR_CYAN, width=1, state="hidden")
        self.bubble_txt = self.canvas.create_text(self.win_w // 2, 17, text="", fill="#f8fafc", font=FONT_BOLD, width=self.win_w - 18, state="hidden")
        self.sprite_id = self.canvas.create_image(self.win_w // 2, 82, anchor="center")

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Double-Button-1>", lambda e: self.app.open_hub("games"))
        self.canvas.bind("<Button-3>", self._on_right_click)

        self._poll_surfaces()
        self.geometry(f"{self.win_w}x{self.win_h}+{int(self.x)}+{int(self.y)}")
        self.say("Привет! Иду гулять!", 3.2)
        self._loop()

    def say(self, text: str, duration: float = 3.0):
        self.bubble_text = text
        self.bubble_until = time.time() + duration

    def _poll_surfaces(self):
        self.surfaces, _ = engine.get_desktop_surfaces(self.scr_w, self.scr_h)
        if self.state in ("walk", "idle", "sleep", "chase") and self.current_surf["kind"] != "floor":
            cx = self.x + self.win_w / 2
            fy = self.y + self.foot_y_offset
            still = next((s for s in self.surfaces if s.get("walkable", True) and s["x"] - 12 <= cx <= s["x"] + s["w"] + 12 and abs(s["y"] - fy) <= 18), None)
            if still:
                self.current_surf = still
                self.y = float(still["y"] - self.foot_y_offset)
            else:
                self.state = "fall"
                self.vy = 0.0

    def _find_landing(self, prev_fy: float, new_fy: float) -> dict | None:
        cx = self.x + self.win_w / 2
        best = None
        for s in self.surfaces:
            if not s.get("walkable", True):
                continue
            if s["x"] - 10 <= cx <= s["x"] + s["w"] + 10:
                if prev_fy <= s["y"] + 12 and new_fy >= s["y"]:
                    if best is None or s["y"] < best["y"]:
                        best = s
        return best

    def trigger_reaction(self, kind: str):
        now = time.time()
        if kind == "eat":
            self.state = "eat"
            self.state_until = now + 2.6
            self.say("Ням-ням! Вкусно! 🍓", 2.6)
        elif kind == "sleep":
            if self.state == "sleep":
                self.state = "idle"
                self.state_until = now + 3.0
                self.say("Проснулся! ☀️", 2.4)
            else:
                self.state = "sleep"
                self.state_until = now + 20.0
                self.say("Zzz… сладко сплю", 3.0)
        elif kind == "call":
            self.deiconify()
            floor = self.surfaces[-1] if self.surfaces else self.current_surf
            self.current_surf = floor
            self.x = float(self.scr_w * 0.5 - self.win_w / 2)
            self.y = float(floor["y"] - self.foot_y_offset)
            self.state = "happy"
            self.state_until = now + 2.6
            self.say("Бегу к тебе! 🐾", 2.6)
        elif kind == "pet":
            self.state = "happy"
            self.state_until = now + 2.4
            self.say("Мур-р! ❤", 2.4)
        self._push_mood_to_panel()

    def current_mood_action(self) -> tuple[str, str, str]:
        st = engine.get_pet_state(self.app.save)
        lbl = self.current_surf.get("label", "Рабочий стол")
        if self.state == "sleep":
            return "sleep", "idle", f"Спит ({lbl})"
        if self.state == "eat":
            return "eat", "idle", "Вкусно кушает!"
        if self.state == "happy":
            return "happy", "idle", "Счастлив! ❤"
        if self.state == "chase":
            return "excited", "run", "Гонится за курсором!"
        if self.state in ("peek_left", "peek_right"):
            return "idle", "peek", f"Выглядывает из-за {lbl}"
        if self.state in ("drag", "fall"):
            return "shocked", "fall", "В полёте!"
        if st["hunger"] < 30:
            return "hungry", "walk" if self.state == "walk" else "idle", "Хочет кушать!"
        if st["happiness"] < 30:
            return "sad", "idle", "Скучает…"
        if self.state == "walk":
            return "idle", "walk", f"Гуляет: {lbl}"
        return "idle", "idle", f"Отдыхает: {lbl}"

    def _push_mood_to_panel(self):
        mood, action, status = self.current_mood_action()
        self.app.sync_live_emotion(mood, action, status)

    def _on_press(self, e):
        self.drag_off = (e.x, e.y)
        self.drag_moved = False
        self.state = "drag"
        self.say("Держи крепче!", 1.8)
        self._push_mood_to_panel()

    def _on_drag(self, e):
        self.drag_moved = True
        self.x = max(-10.0, min(self.scr_w - self.win_w + 10.0, float(self.winfo_pointerx() - self.drag_off[0])))
        self.y = max(0.0, min(self.scr_h - self.foot_y_offset, float(self.winfo_pointery() - self.drag_off[1])))
        self.geometry(f"+{int(self.x)}+{int(self.y)}")

    def _on_release(self, e):
        if not self.drag_moved:
            st = engine.get_pet_state(self.app.save)
            st["happiness"] = min(100.0, st["happiness"] + 6.0)
            leveled = engine.grant_xp(self.app.save, xp=4, coins=0)
            self.state = "happy"
            self.state_until = time.time() + 2.4
            self.say(f"Уровень {st['level']}! ✨" if leveled else random.choice(["Мур-р! ❤", "Приятно! ✨", "Ещё погладь! ❤"]), 2.3)
            self._push_mood_to_panel()
            self.app.refresh_panel()
        else:
            self.state = "fall"
            self.vy = 0.0
            self.say("Уиии!", 1.4)
            self._push_mood_to_panel()

    def _on_right_click(self, e):
        menu = tk.Menu(self, tearoff=0, bg=BG_CARD, fg=FG_MAIN, activebackground=HYPR_CYAN, activeforeground="#0b0f19")
        menu.add_command(label="🍓 Покормить ягодой", command=self.app.quick_feed)
        menu.add_command(label="💤 Сон / Проснуться", command=self.app.toggle_sleep)
        menu.add_separator()
        menu.add_command(label="🎮 Мини-игры (Монеты)", command=lambda: self.app.open_hub("games"))
        menu.add_command(label="🥚 Инкубатор яиц", command=lambda: self.app.open_hub("shop"))
        menu.add_command(label="📖 Пиксельдекс (108)", command=lambda: self.app.open_hub("dex"))
        menu.add_command(label="🕹 Open-Source Полка", command=lambda: self.app.open_hub("shelf"))
        menu.add_separator()
        menu.add_command(label="📦 Показать панель", command=self.app.show_control_square)
        menu.add_command(label="❌ Выход", command=self.app.quit_all)
        menu.tk_popup(e.x_root, e.y_root)

    def _choose_next_state(self):
        now = time.time()
        st = engine.get_pet_state(self.app.save)
        windows = [s for s in self.surfaces if s["kind"] == "window"]
        elevated = [s for s in self.surfaces if s["kind"] in ("window", "widget", "icon") and s.get("walkable", True) and s["y"] >= 108]

        if windows and random.random() < 0.30:
            w = random.choice(windows)
            wx = w.get("full_x", w["x"])
            ww = w.get("full_w", w["w"])
            side = random.choice(["peek_left", "peek_right"])
            if side == "peek_left" and wx >= 55:
                self.current_surf = w
                self.state = "peek_left"
                self.x = float(wx - self.win_w * 0.62)
                self.y = float(max(60, min(self.scr_h - self.win_h - 10, w["y"] + random.randint(40, max(45, min(220, w["h"] - 90))))))
                self.facing_left = False
                self.state_until = now + random.uniform(4.2, 7.5)
                self.say(random.choice(["👀 Выглядываю!", "Что делаешь?", "Тсс… я тут!"]), 2.8)
                self._push_mood_to_panel()
                return
            if side == "peek_right" and wx + ww <= self.scr_w - 55:
                self.current_surf = w
                self.state = "peek_right"
                self.x = float(wx + ww - self.win_w * 0.38)
                self.y = float(max(60, min(self.scr_h - self.win_h - 10, w["y"] + random.randint(40, max(45, min(220, w["h"] - 90))))))
                self.facing_left = True
                self.state_until = now + random.uniform(4.2, 7.5)
                self.say(random.choice(["👀 Привет из-за угла!", "Не мешаю?"]), 2.8)
                self._push_mood_to_panel()
                return

        if elevated and random.random() < 0.32:
            target = random.choice(elevated)
            if target is not self.current_surf:
                self.current_surf = target
                tx = target["x"] + random.uniform(10, max(12, target["w"] - 96))
                self.x = max(0.0, min(self.scr_w - self.win_w, tx - 40))
                self.y = float(target["y"] - self.foot_y_offset - 28)
                self.vy = -4.0
                self.state = "fall"
                self.state_until = now + 5.0
                self.say(f"Запрыгнул на {target['label']}!", 2.5)
                self._push_mood_to_panel()
                return

        if self.current_surf["kind"] != "floor" and random.random() < 0.32:
            self.state = "fall"
            self.vy = -5.0
            self.say("Прыг вниз!", 1.8)
            self._push_mood_to_panel()
            return

        if st["energy"] < 28 and random.random() < 0.55:
            self.state = "sleep"
            self.state_until = now + random.uniform(9.0, 15.0)
            self.say("Zzz…", 2.5)
        elif random.random() < 0.72:
            self.state = "walk"
            self.vx = random.choice([-1, 1]) * random.uniform(2.1, 3.5)
            self.facing_left = self.vx < 0
            self.state_until = now + random.uniform(4.5, 9.5)
        else:
            self.state = "idle"
            self.state_until = now + random.uniform(3.0, 6.0)
            if st["hunger"] < 32:
                self.say("Хочу кушать! 🍓", 3.0)
        self._push_mood_to_panel()

    def _maybe_chase_cursor(self, now: float):
        if now < self.chase_cooldown_until or self.state not in ("walk", "idle"):
            return
        cx, cy = self.winfo_pointerx(), self.winfo_pointery()
        px, py = self.x + self.win_w / 2, self.y + self.foot_y_offset - 40
        if 45 < math.hypot(cx - px, cy - py) < 195:
            if random.random() < 0.18:
                self.state = "chase"
                self.state_until = now + random.uniform(3.0, 4.6)
                self.chase_cooldown_until = now + random.uniform(55.0, 100.0)
                self.say(random.choice(["Поймаю курсор! 🐾", "Эй, стой!", "Куда убегаешь?!"]), 2.8)
                self._push_mood_to_panel()
            else:
                self.chase_cooldown_until = now + random.uniform(12.0, 22.0)

    def _loop(self):
        if not self.winfo_exists():
            return
        now = time.time()
        self.tick += 1

        if now - self.last_surf_poll > 1.4:
            self.last_surf_poll = now
            self._poll_surfaces()

        if self.tick % 10 == 0:
            self._maybe_chase_cursor(now)

        if self.state == "walk":
            self.x += self.vx
            min_x = self.current_surf["x"] - 22
            max_x = self.current_surf["x"] + self.current_surf["w"] - self.win_w + 22
            if max_x <= min_x:
                self.state = "idle"
                self.state_until = now + 2.5
            elif self.x <= min_x:
                self.x = min_x
                self.vx = abs(self.vx)
                self.facing_left = False
            elif self.x >= max_x:
                self.x = max_x
                self.vx = -abs(self.vx)
                self.facing_left = True
            self.y = float(self.current_surf["y"] - self.foot_y_offset)

        elif self.state == "chase":
            dx = (self.winfo_pointerx() - self.win_w / 2) - self.x
            if abs(dx) < 28:
                self.state = "happy"
                self.state_until = now + 2.2
                self.say("Поймал стрелку! ★", 2.4)
                self._push_mood_to_panel()
            else:
                step_v = 5.4 if dx > 0 else -5.4
                self.facing_left = step_v < 0
                min_x = self.current_surf["x"] - 22
                max_x = self.current_surf["x"] + self.current_surf["w"] - self.win_w + 22
                self.x = max(min_x, min(max_x, self.x + step_v))
                self.y = float(self.current_surf["y"] - self.foot_y_offset)

        elif self.state == "fall":
            prev_fy = self.y + self.foot_y_offset
            self.vy = min(18.0, self.vy + 1.45)
            self.y += self.vy
            new_fy = self.y + self.foot_y_offset
            landed = self._find_landing(prev_fy, new_fy)
            if landed:
                self.current_surf = landed
                self.y = float(landed["y"] - self.foot_y_offset)
                self.vy = 0.0
                self.state = "idle"
                self.state_until = now + 2.0
                self._push_mood_to_panel()
            elif new_fy >= self.scr_h - 4:
                floor = self.surfaces[-1] if self.surfaces else self.current_surf
                self.current_surf = floor
                self.y = float(floor["y"] - self.foot_y_offset)
                self.vy = 0.0
                self.state = "idle"
                self.state_until = now + 2.0
                self._push_mood_to_panel()

        if self.state not in ("drag", "fall") and now >= self.state_until:
            self._choose_next_state()

        if self.state != "drag":
            self.geometry(f"+{int(self.x)}+{int(self.y)}")

        anim_div = 3 if self.state == "chase" else 5
        if self.tick % anim_div == 0:
            self.frame = (self.frame + 1) % 4
            mood, action, _ = self.current_mood_action()
            img = engine.render_sprite(self.app.save["active_id"], frame=self.frame, mood=mood, size=96, action=action)
            if self.facing_left:
                img = ImageOps.mirror(img)
            self._photo = pil_to_tk(img)
            self.canvas.itemconfigure(self.sprite_id, image=self._photo)

        if self.bubble_text and now < self.bubble_until:
            self.canvas.itemconfigure(self.bubble_rect, state="normal")
            self.canvas.itemconfigure(self.bubble_txt, text=self.bubble_text, state="normal")
        else:
            self.canvas.itemconfigure(self.bubble_rect, state="hidden")
            self.canvas.itemconfigure(self.bubble_txt, state="hidden")

        self.after(40, self._loop)


class EggHatchModal(tk.Toplevel):
    """Animated Egg Hatching celebration with rotating rays, cracks, flash & confetti reveal."""

    def __init__(self, hub: "HubWindow", egg: dict, species: dict, is_new: bool):
        super().__init__(hub)
        self.hub = hub
        self.egg = egg
        self.species = species
        self.is_new = is_new
        self.title("Инкубатор — Вылупление!")
        self.geometry("450x450")
        self.resizable(False, False)
        self.configure(bg=BG_MAIN)
        self.transient(hub)
        self.grab_set()

        self.step = 0
        self.particles = []
        self.egg_imgs = [
            pil_to_tk(engine.render_egg_sprite(egg["id"], crack_stage=0, wobble=0, size=144)),
            pil_to_tk(engine.render_egg_sprite(egg["id"], crack_stage=1, wobble=-2, size=144)),
            pil_to_tk(engine.render_egg_sprite(egg["id"], crack_stage=1, wobble=2, size=144)),
            pil_to_tk(engine.render_egg_sprite(egg["id"], crack_stage=2, wobble=-3, size=144)),
            pil_to_tk(engine.render_egg_sprite(egg["id"], crack_stage=2, wobble=3, size=144)),
            pil_to_tk(engine.render_egg_sprite(egg["id"], crack_stage=3, wobble=0, size=144)),
        ]
        self.pet_imgs = [
            pil_to_tk(engine.render_sprite(species["id"], frame=f, mood="happy", size=148))
            for f in range(4)
        ]

        self.cv = tk.Canvas(self, width=420, height=300, bg="#080c17", highlightthickness=1, highlightbackground=HYPR_CYAN)
        self.cv.pack(padx=14, pady=(14, 8))

        self.lbl_title = tk.Label(self, text="Яйцо начинает светиться…", bg=BG_MAIN, fg=FG_MAIN, font=FONT_TITLE)
        self.lbl_title.pack()
        self.lbl_sub = tk.Label(self, text=egg["name"], bg=BG_MAIN, fg=FG_MUTED, font=FONT_UI)
        self.lbl_sub.pack(pady=4)

        self.btn_row = tk.Frame(self, bg=BG_MAIN)
        tk.Button(self.btn_row, text="★ Выпустить на экран!", command=self._equip, bg="#059669", fg="#ffffff", font=FONT_BOLD, relief="flat", padx=12, pady=6, cursor="hand2").pack(side="left", padx=6)
        tk.Button(self.btn_row, text="Отлично!", command=self.destroy, bg=BG_ELEV, fg=FG_MAIN, font=FONT_BOLD, relief="flat", padx=12, pady=6, cursor="hand2").pack(side="left", padx=6)

        self._tick()

    def _equip(self):
        self.hub._select_pet(self.species["id"])
        self.destroy()

    def _tick(self):
        if not self.winfo_exists():
            return
        self.step += 1
        cv = self.cv
        cv.delete("all")
        cx, cy = 210, 150
        _, rar_hex = engine.RARITY_META[self.species["rarity"]]

        # Rotating aura rays
        ang0 = self.step * 0.06
        for i in range(10):
            a = ang0 + i * (math.tau / 10)
            x1, y1 = cx + math.cos(a) * 230, cy + math.sin(a) * 230
            x2, y2 = cx + math.cos(a + 0.16) * 230, cy + math.sin(a + 0.16) * 230
            cv.create_polygon(cx, cy, x1, y1, x2, y2, fill="#122138", outline="")

        cv.create_oval(cx - 72, cy + 56, cx + 72, cy + 88, fill="#0e2238", outline=rar_hex, width=2)

        if self.step == 18:
            self.lbl_title.configure(text="Оно шевелится! Появились трещины…")
        elif self.step == 40:
            self.lbl_title.configure(text="Яйцо вот-вот раскроется!!")
        elif self.step == 56:
            cols = [HYPR_CYAN, HYPR_MINT, HYPR_GOLD, HYPR_PINK, HYPR_PURPLE]
            for _ in range(48):
                a = random.uniform(0, math.tau)
                sp = random.uniform(2.5, 8.5)
                self.particles.append({"x": float(cx), "y": float(cy), "vx": math.cos(a) * sp, "vy": math.sin(a) * sp - 2.0, "col": random.choice(cols), "life": 42})
            rar_name, _ = engine.RARITY_META[self.species["rarity"]]
            tag = "★ НОВЫЙ ВИД!" if self.is_new else "✦ ДУБЛИКАТ (+100 XP + Кэшбэк)"
            self.lbl_title.configure(text=f"🎉 Вылупился {self.species['name']}!", fg=rar_hex)
            self.lbl_sub.configure(text=f"{rar_name} · {self.species['type']} · {self.species['personality']} · {tag}")
            self.btn_row.pack(pady=8)

        if self.step < 56:
            if self.step < 18:
                im, dy = self.egg_imgs[0], math.sin(self.step * 0.3) * 4
            elif self.step < 38:
                im, dy = self.egg_imgs[1 if (self.step // 3) % 2 == 0 else 2], math.sin(self.step * 0.6) * 5
            elif self.step < 50:
                im, dy = self.egg_imgs[3 if (self.step // 2) % 2 == 0 else 4], math.sin(self.step * 1.1) * 6
            else:
                im, dy = self.egg_imgs[5], 0
            cv.create_image(cx, cy + dy, image=im)
            if self.step >= 52:
                cv.create_rectangle(0, 0, 420, 300, fill="#ffffff", outline="")
        else:
            im = self.pet_imgs[(self.step // 5) % 4]
            jump = -abs(math.sin((self.step - 56) * 0.18)) * 18
            cv.create_image(cx, cy + jump, image=im)

        alive = []
        for p in self.particles:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vy"] += 0.18
            p["life"] -= 1
            if p["life"] > 0:
                cv.create_rectangle(p["x"], p["y"], p["x"] + 5, p["y"] + 5, fill=p["col"], outline="")
                alive.append(p)
        self.particles = alive
        self.after(42, self._tick)


class HubWindow(tk.Toplevel):
    """Hyprland-Styled 4-Tab Hub: Mini-Games, Egg Incubator & Shop, 108-Species Pixeldex & Open-Source Shelf."""

    def __init__(self, app: "PixelTamagotchiApp", initial_tab: str = "games"):
        super().__init__(app.root)
        self.app = app
        self.title("Pixel Tamagotchi · Hyprland Hub")
        self.geometry("960x660")
        self.minsize(860, 580)
        self.configure(bg=BG_MAIN)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._img_refs = []
        self._game_after = None

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TNotebook", background=BG_MAIN, borderwidth=0)
        style.configure("TNotebook.Tab", background=BG_CARD, foreground=FG_MUTED, padding=(14, 8), font=FONT_BOLD)
        style.map("TNotebook.Tab", background=[("selected", BG_ELEV)], foreground=[("selected", HYPR_CYAN)])

        top = tk.Frame(self, bg=BG_CARD, height=46, highlightbackground=HYPR_CYAN, highlightthickness=1)
        top.pack(fill="x", side="top")
        self.lbl_header = tk.Label(top, text="", bg=BG_CARD, fg=FG_MAIN, font=FONT_TITLE)
        self.lbl_header.pack(side="left", padx=14, pady=9)
        self.lbl_coins = tk.Label(top, text="", bg="#451a03", fg="#fde047", font=FONT_TITLE, padx=10, pady=3)
        self.lbl_coins.pack(side="right", padx=12, pady=6)
        self.lbl_balls = tk.Label(top, text="", bg=BG_ELEV, fg=HYPR_CYAN, font=FONT_BOLD, padx=10, pady=4)
        self.lbl_balls.pack(side="right", padx=4, pady=6)

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=10, pady=10)

        self.tab_games = tk.Frame(self.nb, bg=BG_MAIN)
        self.tab_shop = tk.Frame(self.nb, bg=BG_MAIN)
        self.tab_dex = tk.Frame(self.nb, bg=BG_MAIN)
        self.tab_shelf = tk.Frame(self.nb, bg=BG_MAIN)

        self.nb.add(self.tab_games, text="🎮 Мини-игры (Монеты)")
        self.nb.add(self.tab_shop, text="🥚 Яйца и Магазин")
        self.nb.add(self.tab_dex, text="📖 Пиксельдекс (108)")
        self.nb.add(self.tab_shelf, text="🕹 Open-Source Полка")

        self._build_games_tab()
        self._build_shop_tab()
        self._build_dex_tab()
        self._build_shelf_tab()

        self.select_tab(initial_tab)
        self.refresh_header()

    def _on_close(self):
        self._stop_game_loop()
        self.app.hub = None
        self.destroy()

    def select_tab(self, name: str):
        tab_map = {"games": 0, "shop": 1, "dex": 2, "shelf": 3}
        self.nb.select(tab_map.get(name, 0))
        self.lift()
        self.focus_force()

    def refresh_header(self):
        sp = engine.CATALOG[self.app.save["active_id"] % len(engine.CATALOG)]
        st = engine.get_pet_state(self.app.save)
        self.lbl_header.configure(text=f"#{sp['id'] + 1:03d} {sp['name']} ({sp['type']}) · Ур. {st['level']} · Открыто: {len(self.app.save['unlocked'])}/108")
        self.lbl_coins.configure(text=f"🪙 {self.app.save.get('coins', 0)}")
        self.lbl_balls.configure(text=f"🔴 Шары: {self.app.save.get('pokeballs', 0)}")
        self.app.refresh_panel()

    def _stop_game_loop(self):
        if self._game_after is not None:
            try:
                self.after_cancel(self._game_after)
            except Exception:
                pass
            self._game_after = None

    # --- TAB 1: MINI-GAMES ---
    def _build_games_tab(self):
        bar = tk.Frame(self.tab_games, bg=BG_MAIN)
        bar.pack(fill="x", pady=(4, 8))
        for label, cmd, col in (
            ("⚔ Поке-Баттл (+30–70 🪙)", self._start_battle, "#be123c"),
            ("🐍 Змеелов (+4 🪙/ягода)", self._start_snake, "#059669"),
            ("🍓 Ловец ягод (+3 🪙/ягода)", self._start_catcher, "#d97706"),
            ("🏃 Пиксель-Раннер (+5 🪙)", self._start_dash, "#7c3aed"),
        ):
            tk.Button(bar, text=label, command=cmd, bg=col, fg="#ffffff", font=FONT_BOLD, relief="flat", padx=12, pady=7, cursor="hand2").pack(side="left", padx=5)

        self.game_stage = tk.Frame(self.tab_games, bg=BG_CARD, highlightbackground=HYPR_CYAN, highlightthickness=1)
        self.game_stage.pack(fill="both", expand=True, padx=6, pady=4)
        self._start_battle()

    def _clear_stage(self):
        self._stop_game_loop()
        for w in self.game_stage.winfo_children():
            w.destroy()
        self.unbind("<KeyPress>")

    def _start_battle(self):
        self._clear_stage()
        sp = engine.CATALOG[self.app.save["active_id"] % len(engine.CATALOG)]
        st = engine.get_pet_state(self.app.save)
        eid = random.randrange(len(engine.CATALOG))
        enemy = engine.CATALOG[eid]
        elv = max(1, st["level"] + random.randint(0, 2))
        rar_name, _ = engine.RARITY_META[enemy["rarity"]]

        self.btl = {
            "p_sp": sp, "p_hp": 80 + st["level"] * 14, "p_max": 80 + st["level"] * 14,
            "e_sp": enemy, "e_lv": elv, "e_hp": 85 + elv * 14, "e_max": 85 + elv * 14,
            "shield": False, "over": False,
        }

        arena = tk.Frame(self.game_stage, bg=BG_MAIN)
        arena.pack(fill="both", expand=True, padx=12, pady=12)
        row = tk.Frame(arena, bg=BG_MAIN)
        row.pack(fill="x", pady=10, padx=16)

        pbox = tk.Frame(row, bg=BG_CARD, highlightbackground=HYPR_CYAN, highlightthickness=1, padx=14, pady=10)
        pbox.pack(side="left", expand=True, fill="both", padx=8)
        tk.Label(pbox, text=f"{sp['name']} · Ур.{st['level']} ({sp['type']})", bg=BG_CARD, fg=FG_MAIN, font=FONT_BOLD).pack()
        self.btl_p_hp = tk.Label(pbox, text="", bg=BG_CARD, fg=HYPR_MINT, font=FONT_MONO)
        self.btl_p_hp.pack(pady=4)
        p_img = pil_to_tk(engine.render_sprite(sp["id"], frame=0, mood="idle", size=120))
        self._img_refs.append(p_img)
        tk.Label(pbox, image=p_img, bg=BG_CARD).pack(pady=4)

        tk.Label(row, text="⚡ VS ⚡", bg=BG_MAIN, fg=HYPR_GOLD, font=FONT_TITLE).pack(side="left", padx=6)

        ebox = tk.Frame(row, bg=BG_CARD, highlightbackground=HYPR_RED, highlightthickness=1, padx=14, pady=10)
        ebox.pack(side="left", expand=True, fill="both", padx=8)
        tk.Label(ebox, text=f"{enemy['name']} [{rar_name}] Ур.{elv}", bg=BG_CARD, fg="#fda4af", font=FONT_BOLD).pack()
        self.btl_e_hp = tk.Label(ebox, text="", bg=BG_CARD, fg="#fb7185", font=FONT_MONO)
        self.btl_e_hp.pack(pady=4)
        e_img = pil_to_tk(ImageOps.mirror(engine.render_sprite(enemy["id"], frame=1, mood="idle", size=120)))
        self._img_refs.append(e_img)
        tk.Label(ebox, image=e_img, bg=BG_CARD).pack(pady=4)

        self.btl_log = tk.Label(arena, text=f"Дикий {enemy['name']} ({enemy['type']}) вышел на арену! Победи его ради монет или поймай шаром.", bg=BG_ELEV, fg=FG_MAIN, font=FONT_BOLD, pady=10)
        self.btl_log.pack(fill="x", padx=16, pady=8)

        btns = tk.Frame(arena, bg=BG_MAIN)
        btns.pack(pady=8)
        for txt, act, col in (
            ("⚡ Удар", "attack", "#0284c7"),
            (f"🔥 Стихия ({sp['type']})", "elem", "#dc2626"),
            ("🛡 Щит + Хил", "heal", "#059669"),
            (f"🔴 Бросить шар ({self.app.save.get('pokeballs', 0)})", "catch", "#d97706"),
            ("🔄 Новый бой", "new", BG_ELEV),
        ):
            tk.Button(btns, text=txt, command=lambda a=act: self._battle_turn(a), bg=col, fg="#ffffff", font=FONT_BOLD, relief="flat", padx=12, pady=8, cursor="hand2").pack(side="left", padx=5)
        self._update_battle_ui()

    def _update_battle_ui(self):
        b = self.btl
        pb = "█" * int(14 * max(0, b["p_hp"]) / b["p_max"])
        eb = "█" * int(14 * max(0, b["e_hp"]) / b["e_max"])
        self.btl_p_hp.configure(text=f"HP {max(0, b['p_hp'])}/{b['p_max']}  [{pb:<14}]")
        self.btl_e_hp.configure(text=f"HP {max(0, b['e_hp'])}/{b['e_max']}  [{eb:<14}]")

    def _battle_turn(self, act: str):
        if act == "new":
            self._start_battle()
            return
        b = self.btl
        if b["over"]:
            return
        msg = ""
        if act == "attack":
            dmg = random.randint(15, 25)
            b["e_hp"] -= dmg
            msg = f"{b['p_sp']['name']} наносит {dmg} урона!"
        elif act == "elem":
            mult = 1.65 if b["e_sp"]["type"] in engine.STRONG_AGAINST.get(b["p_sp"]["type"], set()) else 0.95
            dmg = int(random.randint(15, 24) * mult)
            b["e_hp"] -= dmg
            msg = f"Стихия {b['p_sp']['type']}: {dmg} урона!" + (" Суперэффективно!" if mult > 1.2 else "")
        elif act == "heal":
            heal = int(b["p_max"] * 0.28)
            b["p_hp"] = min(b["p_max"], b["p_hp"] + heal)
            b["shield"] = True
            msg = f"Щит поднят, +{heal} HP!"
        elif act == "catch":
            if self.app.save.get("pokeballs", 0) <= 0:
                self.btl_log.configure(text="Нет Пиксельболов! Купи их во вкладке «🥚 Яйца и Магазин» за 150 🪙.")
                return
            self.app.save["pokeballs"] -= 1
            hp_ratio = b["e_hp"] / b["e_max"]
            rar_pen = {"common": 0.0, "rare": 0.14, "epic": 0.25, "legendary": 0.36}[b["e_sp"]["rarity"]]
            chance = max(0.08, min(0.85, (1.0 - hp_ratio) * 0.88 - rar_pen))
            if hp_ratio > 0.45:
                chance *= 0.35
            if random.random() < chance:
                b["over"] = True
                eid = b["e_sp"]["id"]
                if eid not in self.app.save["unlocked"]:
                    self.app.save["unlocked"].append(eid)
                    engine.get_pet_state(self.app.save, eid)
                engine.grant_xp(self.app.save, xp=45, coins=25)
                self.btl_log.configure(text=f"🎉 ПОЙМАН! {b['e_sp']['name']} теперь в Пиксельдексе! (+45 XP, +25 🪙)")
                self.refresh_header()
                self._refresh_dex()
                self._update_battle_ui()
                return
            engine.persist_save(self.app.save)
            self.refresh_header()
            msg = f"{b['e_sp']['name']} вырвался! Ослабь его ниже 30% HP!"

        if b["e_hp"] <= 0:
            b["over"] = True
            bonus = {"common": 30, "rare": 40, "epic": 50, "legendary": 70}[b["e_sp"]["rarity"]]
            self.app.save["scores"]["arena_wins"] = self.app.save["scores"].get("arena_wins", 0) + 1
            engine.grant_xp(self.app.save, xp=35, coins=bonus)
            self.btl_log.configure(text=f"🏆 Победа! Получено +{bonus} 🪙 и +35 XP!")
            self.refresh_header()
            self._update_battle_ui()
            return

        edmg = random.randint(13, 22)
        if b["shield"]:
            edmg = max(4, edmg // 2)
            b["shield"] = False
        b["p_hp"] -= edmg
        if b["p_hp"] <= 0:
            b["over"] = True
            engine.grant_xp(self.app.save, xp=8, coins=5)
            self.btl_log.configure(text=f"{msg} | Поражение… (+8 XP, +5 🪙)")
            self.refresh_header()
        else:
            self.btl_log.configure(text=f"{msg}  |  Ответ врага: -{edmg} HP")
        self._update_battle_ui()

    def _start_snake(self):
        self._clear_stage()
        info = tk.Frame(self.game_stage, bg=BG_CARD)
        info.pack(fill="x", padx=12, pady=6)
        lbl = tk.Label(info, text="Счёт: 0 (+4 🪙/ягода) | Стрелки / WASD", bg=BG_CARD, fg=FG_MAIN, font=FONT_BOLD)
        lbl.pack(side="left")
        tk.Button(info, text="🔄 Заново", command=self._start_snake, bg=BG_ELEV, fg=FG_MAIN, relief="flat", padx=10).pack(side="right")

        cell, cols, rows = 20, 30, 19
        cv = tk.Canvas(self.game_stage, width=cols * cell, height=rows * cell, bg="#080c17", highlightthickness=1, highlightbackground=HYPR_CYAN)
        cv.pack(pady=8)
        st = {"snake": [(12, 9), (11, 9), (10, 9)], "dir": (1, 0), "ndir": (1, 0), "food": (20, 9), "score": 0, "alive": True}

        def on_key(e):
            k = e.keysym.lower()
            dx, dy = st["dir"]
            if k in ("up", "w") and dy != 1:
                st["ndir"] = (0, -1)
            elif k in ("down", "s") and dy != -1:
                st["ndir"] = (0, 1)
            elif k in ("left", "a") and dx != 1:
                st["ndir"] = (-1, 0)
            elif k in ("right", "d") and dx != -1:
                st["ndir"] = (1, 0)

        self.bind("<KeyPress>", on_key)

        def step():
            if not cv.winfo_exists() or not st["alive"]:
                return
            st["dir"] = st["ndir"]
            hx, hy = st["snake"][0]
            nx, ny = (hx + st["dir"][0]) % cols, (hy + st["dir"][1]) % rows
            if (nx, ny) in st["snake"]:
                st["alive"] = False
                best = max(st["score"], self.app.save["scores"].get("snake", 0))
                self.app.save["scores"]["snake"] = best
                coins = st["score"] * 4
                engine.grant_xp(self.app.save, xp=max(6, st["score"] * 3), coins=coins)
                self.refresh_header()
                cv.create_text(cols * cell // 2, rows * cell // 2, text=f"ФИНИШ!\nСчёт: {st['score']} (Рекорд: {best})\n+{coins} 🪙", fill=HYPR_GOLD, font=FONT_TITLE, justify="center")
                return
            st["snake"].insert(0, (nx, ny))
            if (nx, ny) == st["food"]:
                st["score"] += 1
                while True:
                    fx, fy = random.randrange(cols), random.randrange(rows)
                    if (fx, fy) not in st["snake"]:
                        st["food"] = (fx, fy)
                        break
            else:
                st["snake"].pop()
            cv.delete("all")
            fx, fy = st["food"]
            cv.create_oval(fx * cell + 3, fy * cell + 3, (fx + 1) * cell - 3, (fy + 1) * cell - 3, fill=HYPR_RED, outline="#fda4af", width=2)
            for i, (sx, sy) in enumerate(st["snake"]):
                cv.create_rectangle(sx * cell + 1, sy * cell + 1, (sx + 1) * cell - 1, (sy + 1) * cell - 1, fill=HYPR_CYAN if i == 0 else "#10b981", outline="#064e3b")
            lbl.configure(text=f"Счёт: {st['score']} (+{st['score'] * 4} 🪙) | Рекорд: {max(st['score'], self.app.save['scores'].get('snake', 0))}")
            self._game_after = self.after(max(65, 125 - st["score"] * 3), step)

        step()

    def _start_catcher(self):
        self._clear_stage()
        info = tk.Frame(self.game_stage, bg=BG_CARD)
        info.pack(fill="x", padx=12, pady=6)
        lbl = tk.Label(info, text="Лови ягоды (+3 🪙) и звёзды (+9 🪙), избегай бомб! (Мышь / ← →)", bg=BG_CARD, fg=FG_MAIN, font=FONT_BOLD)
        lbl.pack(side="left")
        tk.Button(info, text="🔄 Заново", command=self._start_catcher, bg=BG_ELEV, fg=FG_MAIN, relief="flat", padx=10).pack(side="right")

        W, H = 640, 380
        cv = tk.Canvas(self.game_stage, width=W, height=H, bg="#080c17", highlightthickness=1, highlightbackground=HYPR_CYAN)
        cv.pack(pady=8)
        pet_img = pil_to_tk(engine.render_sprite(self.app.save["active_id"], frame=0, mood="happy", size=60, action="run"))
        self._img_refs.append(pet_img)
        st = {"px": W // 2, "items": [], "score": 0, "lives": 3, "t": 0, "alive": True}

        self.bind("<KeyPress>", lambda e: st.__setitem__("px", max(32, st["px"] - 28)) if e.keysym.lower() in ("left", "a") else (st.__setitem__("px", min(W - 32, st["px"] + 28)) if e.keysym.lower() in ("right", "d") else None))
        cv.bind("<Motion>", lambda e: st.__setitem__("px", max(32, min(W - 32, e.x))))

        def step():
            if not cv.winfo_exists() or not st["alive"]:
                return
            st["t"] += 1
            if st["t"] % 16 == 0:
                r = random.random()
                k = "bomb" if r < 0.25 else ("star" if r > 0.86 else "berry")
                st["items"].append({"x": random.randint(24, W - 24), "y": -10, "vy": random.uniform(4.4, 7.0), "k": k})
            keep = []
            for it in st["items"]:
                it["y"] += it["vy"]
                if abs(it["x"] - st["px"]) < 34 and abs(it["y"] - (H - 44)) < 32:
                    if it["k"] == "bomb":
                        st["lives"] -= 1
                    elif it["k"] == "star":
                        st["score"] += 3
                    else:
                        st["score"] += 1
                    continue
                if it["y"] < H + 20:
                    keep.append(it)
            st["items"] = keep
            cv.delete("all")
            cv.create_rectangle(0, H - 18, W, H, fill="#065f46", outline="")
            cv.create_image(st["px"], H - 46, image=pet_img)
            for it in st["items"]:
                col = HYPR_RED if it["k"] == "bomb" else (HYPR_GOLD if it["k"] == "star" else HYPR_PINK)
                cv.create_oval(it["x"] - 11, it["y"] - 11, it["x"] + 11, it["y"] + 11, fill=col, outline="")
            lbl.configure(text=f"Счёт: {st['score']} (+{st['score'] * 3} 🪙) | Жизни: {'❤' * max(0, st['lives'])}")
            if st["lives"] <= 0:
                st["alive"] = False
                best = max(st["score"], self.app.save["scores"].get("catcher", 0))
                self.app.save["scores"]["catcher"] = best
                coins = st["score"] * 3
                engine.grant_xp(self.app.save, xp=max(8, st["score"] * 2), coins=coins)
                self.refresh_header()
                cv.create_text(W // 2, H // 2, text=f"ФИНИШ!\nСчёт: {st['score']} (Рекорд: {best})\n+{coins} 🪙", fill=HYPR_GOLD, font=FONT_TITLE, justify="center")
                return
            self._game_after = self.after(28, step)

        step()

    def _start_dash(self):
        self._clear_stage()
        info = tk.Frame(self.game_stage, bg=BG_CARD)
        info.pack(fill="x", padx=12, pady=6)
        lbl = tk.Label(info, text="Прыгай через преграды (+5 🪙/барьер)! Пробел / Клик — двойной прыжок", bg=BG_CARD, fg=FG_MAIN, font=FONT_BOLD)
        lbl.pack(side="left")
        tk.Button(info, text="🔄 Заново", command=self._start_dash, bg=BG_ELEV, fg=FG_MAIN, relief="flat", padx=10).pack(side="right")

        W, H = 640, 360
        ground = H - 48
        cv = tk.Canvas(self.game_stage, width=W, height=H, bg="#080c17", highlightthickness=1, highlightbackground=HYPR_CYAN)
        cv.pack(pady=8)
        pet_imgs = [pil_to_tk(engine.render_sprite(self.app.save["active_id"], frame=f, mood="idle", size=56, action="run")) for f in range(4)]
        self._img_refs.extend(pet_imgs)
        st = {"py": ground, "vy": 0.0, "jumps": 0, "obs": [], "score": 0, "t": 0, "spd": 6.5, "alive": True}

        def jump(*_):
            if st["jumps"] < 2 and st["alive"]:
                st["vy"] = -13.0
                st["jumps"] += 1

        self.bind("<KeyPress>", lambda e: jump() if e.keysym in ("space", "Up", "w") else None)
        cv.bind("<Button-1>", jump)

        def step():
            if not cv.winfo_exists() or not st["alive"]:
                return
            st["t"] += 1
            st["spd"] = min(12.0, 6.5 + st["t"] * 0.0045)
            st["vy"] += 0.86
            st["py"] += st["vy"]
            if st["py"] >= ground:
                st["py"], st["vy"], st["jumps"] = ground, 0.0, 0
            if st["t"] % max(26, int(50 - st["spd"] * 2)) == 0:
                st["obs"].append({"x": W + 20, "h": random.choice([28, 40, 50])})
            keep, hit = [], False
            for o in st["obs"]:
                o["x"] -= st["spd"]
                if abs(o["x"] - 95) < 22 and st["py"] > ground - o["h"] - 6:
                    hit = True
                if o["x"] > -30:
                    keep.append(o)
                else:
                    st["score"] += 1
            st["obs"] = keep
            cv.delete("all")
            cv.create_rectangle(0, ground + 22, W, H, fill="#1e293b", outline=HYPR_CYAN)
            cv.create_image(95, st["py"], image=pet_imgs[(st["t"] // 4) % 4])
            for o in st["obs"]:
                cv.create_rectangle(o["x"] - 12, ground + 22 - o["h"], o["x"] + 12, ground + 22, fill="#f97316", outline="#fed7aa", width=2)
            lbl.configure(text=f"Барьеры: {st['score']} (+{st['score'] * 5} 🪙) | Рекорд: {max(st['score'], self.app.save['scores'].get('dash', 0))}")
            if hit:
                st["alive"] = False
                best = max(st["score"], self.app.save["scores"].get("dash", 0))
                self.app.save["scores"]["dash"] = best
                coins = st["score"] * 5
                engine.grant_xp(self.app.save, xp=max(8, st["score"] * 3), coins=coins)
                self.refresh_header()
                cv.create_text(W // 2, H // 2, text=f"БУМ!\nСчёт: {st['score']} (Рекорд: {best})\n+{coins} 🪙", fill=HYPR_GOLD, font=FONT_TITLE, justify="center")
                return
            self._game_after = self.after(26, step)

        step()

    # --- TAB 2: EGG INCUBATOR & SHOP ---
    def _build_shop_tab(self):
        wrap = tk.Frame(self.tab_shop, bg=BG_MAIN)
        wrap.pack(fill="both", expand=True, padx=6, pady=4)
        self.shop_cv = tk.Canvas(wrap, bg=BG_MAIN, highlightthickness=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.shop_cv.yview)
        self.shop_inner = tk.Frame(self.shop_cv, bg=BG_MAIN)
        self.shop_inner.bind("<Configure>", lambda e: self.shop_cv.configure(scrollregion=self.shop_cv.bbox("all")))
        self.shop_cv.create_window((0, 0), window=self.shop_inner, anchor="nw")
        self.shop_cv.configure(yscrollcommand=sb.set)
        self.shop_cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self._bind_wheel(self.shop_cv)
        self._shop_imgs = []
        self._refresh_shop()

    def _refresh_shop(self):
        for w in self.shop_inner.winfo_children():
            w.destroy()
        self._shop_imgs.clear()

        tk.Label(self.shop_inner, text="🥚 Инкубатор яиц — зарабатывай монеты в мини-играх и вылупляй новых питомцев!", bg=BG_MAIN, fg=HYPR_CYAN, font=FONT_TITLE).pack(anchor="w", padx=8, pady=(6, 8))
        erow = tk.Frame(self.shop_inner, bg=BG_MAIN)
        erow.pack(fill="x", padx=6, pady=4)
        for egg in engine.EGG_CATALOG:
            card = tk.Frame(erow, bg=BG_CARD, highlightbackground=egg["colors"][0], highlightthickness=2, padx=12, pady=10, width=285)
            card.pack(side="left", expand=True, fill="both", padx=6)
            im = pil_to_tk(engine.render_egg_sprite(egg["id"], size=88))
            self._shop_imgs.append(im)
            tk.Label(card, image=im, bg=BG_CARD).pack()
            tk.Label(card, text=f"{egg['icon']} {egg['name']}", bg=BG_CARD, fg=FG_MAIN, font=FONT_TITLE).pack(pady=(4, 2))
            tk.Label(card, text=egg["desc"], bg=BG_CARD, fg=FG_MUTED, font=("Segoe UI" if IS_WINDOWS else "DejaVu Sans", 8), wraplength=240).pack(pady=4)
            tk.Button(card, text=f"Купить и вылупить ({egg['cost']} 🪙)", command=lambda eg=egg: self._buy_egg(eg), bg="#d97706", fg="#0b0f19", font=FONT_BOLD, relief="flat", pady=6, cursor="hand2").pack(fill="x", pady=(6, 0))

        # Pokeball row
        pb = tk.Frame(self.shop_inner, bg=BG_CARD, highlightbackground=HYPR_RED, highlightthickness=1, padx=12, pady=10)
        pb.pack(fill="x", padx=12, pady=10)
        tk.Label(pb, text=f"🔴 Пиксельбол — нужен для поимки диких покемонов в Поке-Баттле (в рюкзаке: {self.app.save.get('pokeballs', 0)})", bg=BG_CARD, fg=FG_MAIN, font=FONT_BOLD).pack(side="left")
        tk.Button(pb, text=f"Купить ({engine.POKEBALL_COST} 🪙)", command=self._buy_pokeball, bg="#dc2626", fg="#ffffff", font=FONT_BOLD, relief="flat", padx=12, pady=5, cursor="hand2").pack(side="right")

        # Food section
        sp = engine.CATALOG[self.app.save["active_id"] % len(engine.CATALOG)]
        tk.Label(self.shop_inner, text=f"🍓 Корм и лакомства (любимое у {sp['name']}: ★ {sp['fav_food']})", bg=BG_MAIN, fg=HYPR_GOLD, font=FONT_TITLE).pack(anchor="w", padx=12, pady=(8, 6))
        fgrid = tk.Frame(self.shop_inner, bg=BG_MAIN)
        fgrid.pack(fill="x", padx=8)
        inv = self.app.save.setdefault("inventory", {})
        for idx, food in enumerate(engine.FOOD_CATALOG):
            c = tk.Frame(fgrid, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=10)
            c.grid(row=idx // 2, column=idx % 2, padx=6, pady=6, sticky="nsew")
            fgrid.columnconfigure(idx % 2, weight=1)
            tk.Label(c, text=f"{food['icon']} {food['name']}", bg=BG_CARD, fg=FG_MAIN, font=FONT_BOLD).pack(anchor="w")
            tk.Label(c, text=f"Сытость +{food['hunger']} · Радость +{food['happy']} · Энергия +{food['energy']} · XP +{food['xp']}", bg=BG_CARD, fg=FG_MUTED, font=FONT_UI).pack(anchor="w", pady=3)
            r = tk.Frame(c, bg=BG_CARD)
            r.pack(fill="x", pady=(4, 0))
            cnt = inv.get(food["id"], 0)
            tk.Label(r, text="Бесплатно" if food["cost"] == 0 else f"В рюкзаке: {cnt}", bg=BG_CARD, fg=HYPR_CYAN, font=FONT_BOLD).pack(side="left")
            tk.Button(r, text="Покормить", command=lambda f=food: self._eat_food(f), bg="#059669", fg="#ffffff", font=FONT_BOLD, relief="flat", padx=10, pady=3, cursor="hand2").pack(side="right", padx=3)
            if food["cost"] > 0:
                tk.Button(r, text=f"Купить {food['cost']} 🪙", command=lambda f=food: self._buy_food(f), bg="#0284c7", fg="#ffffff", font=FONT_BOLD, relief="flat", padx=10, pady=3, cursor="hand2").pack(side="right", padx=3)

    def _buy_egg(self, egg: dict):
        coins = self.app.save.get("coins", 0)
        if coins < egg["cost"]:
            messagebox.showinfo("Мало монет", f"Нужно {egg['cost']} 🪙 (сейчас {coins} 🪙).\nЗарабатывай монеты в мини-играх!")
            return
        self.app.save["coins"] -= egg["cost"]
        sp, is_new = engine.roll_egg_species(self.app.save, egg["id"])
        self.refresh_header()
        self._refresh_dex()
        self._refresh_shop()
        EggHatchModal(self, egg, sp, is_new)

    def _buy_pokeball(self):
        if self.app.save.get("coins", 0) < engine.POKEBALL_COST:
            messagebox.showinfo("Мало монет", f"Нужно {engine.POKEBALL_COST} 🪙!")
            return
        self.app.save["coins"] -= engine.POKEBALL_COST
        self.app.save["pokeballs"] = self.app.save.get("pokeballs", 0) + 1
        engine.persist_save(self.app.save)
        self.refresh_header()
        self._refresh_shop()

    def _buy_food(self, food: dict):
        if self.app.save.get("coins", 0) < food["cost"]:
            messagebox.showinfo("Мало монет", "Заработай монеты в мини-играх!")
            return
        self.app.save["coins"] -= food["cost"]
        inv = self.app.save.setdefault("inventory", {})
        inv[food["id"]] = inv.get(food["id"], 0) + 1
        engine.persist_save(self.app.save)
        self.refresh_header()
        self._refresh_shop()

    def _eat_food(self, food: dict):
        inv = self.app.save.setdefault("inventory", {})
        if food["cost"] > 0:
            if inv.get(food["id"], 0) <= 0:
                messagebox.showinfo("Пусто", "Сначала купи это лакомство!")
                return
            inv[food["id"]] -= 1
        st = engine.get_pet_state(self.app.save)
        sp = engine.CATALOG[self.app.save["active_id"] % len(engine.CATALOG)]
        bonus = 1.5 if food["name"].lower() in sp["fav_food"].lower() else 1.0
        st["hunger"] = min(100.0, st["hunger"] + food["hunger"])
        st["happiness"] = min(100.0, st["happiness"] + food["happy"] * bonus)
        st["energy"] = min(100.0, st["energy"] + food["energy"])
        engine.grant_xp(self.app.save, xp=food["xp"], coins=0)
        if self.app.roamer and self.app.roamer.winfo_exists():
            self.app.roamer.trigger_reaction("eat")
        self.refresh_header()
        self._refresh_shop()

    # --- TAB 3: 108-SPECIES PIXELDEX ---
    def _build_dex_tab(self):
        top = tk.Frame(self.tab_dex, bg=BG_MAIN)
        top.pack(fill="x", padx=8, pady=6)
        self.dex_filter = tk.StringVar(value="Все стихии")
        cb = ttk.Combobox(top, textvariable=self.dex_filter, values=["Все стихии"] + [t[0] for t in engine.TYPES], state="readonly", width=16)
        cb.pack(side="left", padx=4)
        cb.bind("<<ComboboxSelected>>", lambda *_: self._refresh_dex())
        tk.Label(top, text="Новые виды вылупляются из 🥚 Яиц или ловятся в ⚔ Поке-Баттле!", bg=BG_MAIN, fg=FG_MUTED, font=FONT_UI).pack(side="right", padx=6)

        wrap = tk.Frame(self.tab_dex, bg=BG_MAIN)
        wrap.pack(fill="both", expand=True, padx=6, pady=4)
        self.dex_cv = tk.Canvas(wrap, bg=BG_MAIN, highlightthickness=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.dex_cv.yview)
        self.dex_grid = tk.Frame(self.dex_cv, bg=BG_MAIN)
        self.dex_grid.bind("<Configure>", lambda e: self.dex_cv.configure(scrollregion=self.dex_cv.bbox("all")))
        self.dex_cv.create_window((0, 0), window=self.dex_grid, anchor="nw")
        self.dex_cv.configure(yscrollcommand=sb.set)
        self.dex_cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self._bind_wheel(self.dex_cv)
        self._dex_imgs = []
        self._refresh_dex()

    def _select_pet(self, sid: int):
        self.app.save["active_id"] = sid
        engine.get_pet_state(self.app.save, sid)
        engine.persist_save(self.app.save)
        self.refresh_header()
        self._refresh_dex()
        if self.app.roamer and self.app.roamer.winfo_exists():
            self.app.roamer.say(f"Я {engine.CATALOG[sid]['name']}! Пошли!", 3.0)

    def _refresh_dex(self):
        for w in self.dex_grid.winfo_children():
            w.destroy()
        self._dex_imgs.clear()
        flt = self.dex_filter.get()
        unlocked = set(self.app.save["unlocked"])
        active = self.app.save["active_id"]
        cols, idx = 5, 0
        for sp in engine.CATALOG:
            if flt != "Все стихии" and sp["type"] != flt:
                continue
            sid = sp["id"]
            is_open = sid in unlocked
            rar_name, rar_hex = engine.RARITY_META[sp["rarity"]]
            card = tk.Frame(self.dex_grid, bg=BG_ELEV if sid == active else BG_CARD, highlightbackground=HYPR_CYAN if sid == active else (rar_hex if is_open else BORDER), highlightthickness=2 if sid == active else 1, width=168, height=176)
            card.grid(row=idx // cols, column=idx % cols, padx=6, pady=6)
            card.grid_propagate(False)

            spr = engine.render_sprite(sid, frame=0, mood="idle", size=72)
            if not is_open:
                alpha = spr.getchannel("A")
                sil = Image.new("RGBA", spr.size, (24, 32, 48, 255))
                sil.putalpha(alpha)
                spr = sil
            tk_img = pil_to_tk(spr)
            self._dex_imgs.append(tk_img)
            tk.Label(card, image=tk_img, bg=card["bg"]).pack(pady=(6, 2))
            tk.Label(card, text=f"#{sid + 1:03d} {sp['name']}" if is_open else f"#{sid + 1:03d} ???", bg=card["bg"], fg=FG_MAIN if is_open else FG_MUTED, font=FONT_BOLD).pack()
            tk.Label(card, text=f"{sp['type']} · {rar_name}", bg=card["bg"], fg=rar_hex if is_open else FG_MUTED, font=("Segoe UI" if IS_WINDOWS else "DejaVu Sans", 8)).pack()
            if is_open:
                tk.Button(card, text="★ Активен" if sid == active else "Выбрать", command=lambda s=sid: self._select_pet(s), bg="#059669" if sid == active else "#0284c7", fg="#ffffff", relief="flat", font=("Segoe UI" if IS_WINDOWS else "DejaVu Sans", 8, "bold"), padx=8, pady=2, cursor="hand2").pack(pady=4)
            idx += 1

    # --- TAB 4: OPEN-SOURCE POKEMON GAMES SHELF (REALISTIC COVERS!) ---
    def _build_shelf_tab(self):
        self.shelf_status = tk.Label(self.tab_shelf, text="8 лучших бесплатных open-source игр про Покемонов · Мгновенный запуск с управлением и автосейвами", bg=BG_CARD, fg=HYPR_CYAN, font=FONT_BOLD, pady=8)
        self.shelf_status.pack(fill="x", padx=8, pady=(4, 8))

        wrap = tk.Frame(self.tab_shelf, bg=BG_MAIN)
        wrap.pack(fill="both", expand=True, padx=6, pady=4)
        self.shelf_cv = tk.Canvas(wrap, bg=BG_MAIN, highlightthickness=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.shelf_cv.yview)
        grid = tk.Frame(self.shelf_cv, bg=BG_MAIN)
        grid.bind("<Configure>", lambda e: self.shelf_cv.configure(scrollregion=self.shelf_cv.bbox("all")))
        self.shelf_cv.create_window((0, 0), window=grid, anchor="nw")
        self.shelf_cv.configure(yscrollcommand=sb.set)
        self.shelf_cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self._bind_wheel(self.shelf_cv)

        self._shelf_imgs = []
        cols = 4
        for idx, g in enumerate(gcat.GAMES):
            card = tk.Frame(grid, bg=BG_CARD, highlightbackground=g["accent"], highlightthickness=1, width=212, height=362)
            card.grid(row=idx // cols, column=idx % cols, padx=8, pady=8)
            card.grid_propagate(False)

            cov = pil_to_tk(gcat.get_cover_card(g, width=192, height=252))
            self._shelf_imgs.append(cov)
            tk.Label(card, image=cov, bg=BG_CARD).pack(pady=(6, 4))
            tk.Label(card, text=g["desc"], bg=BG_CARD, fg=FG_MUTED, font=("Segoe UI" if IS_WINDOWS else "DejaVu Sans", 8), wraplength=192, justify="left").pack(padx=8, fill="x")

            brow = tk.Frame(card, bg=BG_CARD)
            brow.pack(fill="x", side="bottom", padx=8, pady=6)
            local = gcat.find_local_binary(g) if g["mode"] == "desktop" else None
            ptxt = "▶ Играть" if (g["mode"] == "instant" or local) else "⬇ Скачать"
            tk.Button(brow, text=ptxt, command=lambda gm=g: self._launch_game(gm), bg="#059669" if (g["mode"] == "instant" or local) else "#0284c7", fg="#ffffff", font=FONT_BOLD, relief="flat", cursor="hand2").pack(side="left", fill="x", expand=True, padx=(0, 4))
            tk.Button(brow, text="GitHub", command=lambda u=g["repo_url"]: webbrowser.open(u), bg=BG_ELEV, fg=FG_MAIN, font=FONT_UI, relief="flat", padx=8, cursor="hand2").pack(side="right")

    def _launch_game(self, game: dict):
        msg = gcat.launch_game(game)
        self.shelf_status.configure(text=f"🎮 {msg}  ({game['controls']})")

    def _bind_wheel(self, canvas: tk.Canvas):
        def _on_wheel(e):
            if e.num == 4 or getattr(e, "delta", 0) > 0:
                canvas.yview_scroll(-3, "units")
            elif e.num == 5 or getattr(e, "delta", 0) < 0:
                canvas.yview_scroll(3, "units")
        canvas.bind("<Enter>", lambda _: (canvas.bind_all("<MouseWheel>", _on_wheel), canvas.bind_all("<Button-4>", _on_wheel), canvas.bind_all("<Button-5>", _on_wheel)))
        canvas.bind("<Leave>", lambda _: (canvas.unbind_all("<MouseWheel>"), canvas.unbind_all("<Button-4>"), canvas.unbind_all("<Button-5>")))


class PixelTamagotchiApp:
    """Hyprland-Styled Control Square + Emotion-Synced Surface-Anchored Roaming Pet."""

    def __init__(self):
        self.save = engine.load_save()
        self.root = tk.Tk()
        self.root.title("Pixel Tamagotchi — Панель")
        self.root.configure(bg=BG_MAIN)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)

        w, h = 266, 336
        sx = self.root.winfo_screenwidth()
        self.root.geometry(f"{w}x{h}+{sx - w - 24}+72")

        self._drag_xy = (0, 0)
        self._mini_photo = None
        self.live_mood = "idle"
        self.live_action = "walk"
        self.live_status = "🐾 Гуляет по экрану"
        self.anim_frame = 0
        self.hub: HubWindow | None = None
        self.roamer: RoamingPetWindow | None = None

        self.theme = engine.get_theme(self.save)
        self._build_control_square()
        self.roamer = RoamingPetWindow(self)
        self._apply_theme_colors()
        self.refresh_panel()
        self._anim_loop()
        self._periodic_tick()

    def _build_control_square(self):
        th = self.theme
        self.outer = tk.Frame(self.root, bg=th["card"], highlightbackground=th["accent"], highlightthickness=2)
        self.outer.pack(fill="both", expand=True)

        self.hdr = tk.Frame(self.outer, bg=th["elev"], height=30)
        self.hdr.pack(fill="x")
        self.hdr.bind("<ButtonPress-1>", self._start_drag)
        self.hdr.bind("<B1-Motion>", self._do_drag)

        self.lbl_title = tk.Label(self.hdr, text="✦ Pixel Tamagotchi", bg=th["elev"], fg=th["accent"], font=FONT_BOLD)
        self.lbl_title.pack(side="left", padx=8, pady=4)
        self.lbl_title.bind("<ButtonPress-1>", self._start_drag)
        self.lbl_title.bind("<B1-Motion>", self._do_drag)

        self.btn_quit = tk.Button(self.hdr, text="✕", command=self.quit_all, bg=th["elev"], fg=HYPR_RED, relief="flat", font=FONT_BOLD, padx=5, cursor="hand2")
        self.btn_quit.pack(side="right")
        self.btn_min = tk.Button(self.hdr, text="—", command=self.root.withdraw, bg=th["elev"], fg=FG_MUTED, relief="flat", font=FONT_BOLD, padx=5, cursor="hand2")
        self.btn_min.pack(side="right")
        self.btn_theme = tk.Button(self.hdr, text="🎨", command=self.cycle_theme, bg=th["elev"], fg=th["accent"], relief="flat", font=FONT_BOLD, padx=5, cursor="hand2")
        self.btn_theme.pack(side="right")

        # Top pills: Name/Lv + Coins
        self.pills_row = tk.Frame(self.outer, bg=th["card"])
        self.pills_row.pack(fill="x", padx=10, pady=(8, 4))
        self.lbl_name = tk.Label(self.pills_row, text="", bg=th["elev"], fg=th["pill_fg"], font=FONT_BOLD, padx=8, pady=2)
        self.lbl_name.pack(side="left")
        self.lbl_coin = tk.Label(self.pills_row, text="🪙 0", bg="#451a03", fg="#fde047", font=FONT_BOLD, padx=8, pady=2)
        self.lbl_coin.pack(side="right")

        # Emotion-synced glowing avatar stage
        self.avatar_frame = tk.Frame(self.outer, bg=th["bg"], highlightbackground=th["accent"], highlightthickness=2)
        self.avatar_frame.pack(fill="x", padx=10, pady=4)
        self.lbl_sprite = tk.Label(self.avatar_frame, bg=th["bg"], cursor="hand2")
        self.lbl_sprite.pack(pady=4)
        self.lbl_sprite.bind("<Button-1>", self._pet_from_square)

        self.lbl_status = tk.Label(self.outer, text="", bg=th["elev"], fg=FG_MAIN, font=("Segoe UI" if IS_WINDOWS else "DejaVu Sans", 8, "bold"), pady=4)
        self.lbl_status.pack(fill="x", padx=10, pady=(2, 4))

        self.bars_box = tk.Frame(self.outer, bg=th["card"])
        self.bars_box.pack(fill="x", padx=10, pady=2)
        self.bar_hunger = self._make_bar(self.bars_box, "🍓 Сытость", th["accent"])
        self.bar_happy = self._make_bar(self.bars_box, "💖 Радость", HYPR_PINK)
        self.bar_energy = self._make_bar(self.bars_box, "⚡ Энергия", "#38bdf8")

        self.btn_grid = tk.Frame(self.outer, bg=th["card"])
        self.btn_grid.pack(fill="both", expand=True, padx=8, pady=(6, 8))
        for c in range(3):
            self.btn_grid.columnconfigure(c, weight=1)
        for r in range(2):
            self.btn_grid.rowconfigure(r, weight=1)

        self._action_btns = []
        buttons = [
            ("🍓 Корм", self.quick_feed),
            ("💤 Сон", self.toggle_sleep),
            ("🐾 Позвать", self.call_pet),
            ("🎮 Игры", lambda: self.open_hub("games")),
            ("🥚 Яйца", lambda: self.open_hub("shop")),
            ("🕹 Полка", lambda: self.open_hub("shelf")),
        ]
        for idx, (label, cmd) in enumerate(buttons):
            b = tk.Button(self.btn_grid, text=label, command=cmd, bg=th["elev"], fg=th["pill_fg"], activebackground=th["accent"], activeforeground=th["bg"], font=FONT_BOLD, relief="flat", cursor="hand2")
            b.grid(row=idx // 3, column=idx % 3, padx=3, pady=3, sticky="nsew")
            self._action_btns.append(b)

    def cycle_theme(self):
        self.theme = engine.cycle_theme(self.save)
        self._apply_theme_colors()
        self.lbl_status.configure(text=f"Тема: {self.theme['name']}")

    def _apply_theme_colors(self):
        th = self.theme
        self.outer.configure(bg=th["card"], highlightbackground=th["accent"])
        self.hdr.configure(bg=th["elev"])
        self.lbl_title.configure(bg=th["elev"], fg=th["accent"])
        self.btn_quit.configure(bg=th["elev"])
        self.btn_min.configure(bg=th["elev"])
        self.btn_theme.configure(bg=th["elev"], fg=th["accent"])
        self.pills_row.configure(bg=th["card"])
        self.lbl_name.configure(bg=th["elev"], fg=th["pill_fg"])
        self.avatar_frame.configure(bg=th["bg"], highlightbackground=th["accent"])
        self.lbl_sprite.configure(bg=th["bg"])
        self.lbl_status.configure(bg=th["elev"])
        self.bars_box.configure(bg=th["card"])
        self.btn_grid.configure(bg=th["card"])
        self.bar_hunger[0].itemconfigure(self.bar_hunger[1], fill=th["accent"])
        for b in self._action_btns:
            b.configure(bg=th["elev"], fg=th["pill_fg"], activebackground=th["accent"], activeforeground=th["bg"])
        if self.roamer and self.roamer.winfo_exists():
            self.roamer.canvas.itemconfigure(self.roamer.bubble_rect, fill=th["bg"], outline=th["accent"])

    def _make_bar(self, parent, title: str, color: str):
        row = tk.Frame(parent, bg=BG_CARD)
        row.pack(fill="x", pady=2)
        tk.Label(row, text=title, bg=BG_CARD, fg=FG_MUTED, font=("Segoe UI" if IS_WINDOWS else "DejaVu Sans", 8), width=11, anchor="w").pack(side="left")
        bg = tk.Canvas(row, height=8, bg="#080c17", highlightthickness=0)
        bg.pack(side="left", fill="x", expand=True, padx=(4, 0))
        fid = bg.create_rectangle(0, 0, 10, 8, fill=color, outline="")
        return (bg, fid)

    def _set_bar(self, bar, val: float):
        cv, fid = bar
        cv.update_idletasks()
        w = max(80, cv.winfo_width())
        cv.coords(fid, 0, 0, int(w * max(0.0, min(100.0, val)) / 100.0), 8)

    def _start_drag(self, e):
        self._drag_xy = (e.x, e.y)

    def _do_drag(self, e):
        self.root.geometry(f"+{self.root.winfo_pointerx() - self._drag_xy[0]}+{self.root.winfo_pointery() - self._drag_xy[1]}")

    def sync_live_emotion(self, mood: str, action: str, status: str):
        self.live_mood = mood
        self.live_action = action
        self.live_status = status
        border_col = {
            "happy": HYPR_PINK,
            "eat": HYPR_PINK,
            "excited": self.theme["accent"],
            "sleep": "#818cf8",
            "hungry": HYPR_GOLD,
            "sad": HYPR_GOLD,
            "shocked": HYPR_PURPLE,
        }.get(mood, self.theme["accent"])
        self.avatar_frame.configure(highlightbackground=border_col)
        self.outer.configure(highlightbackground=border_col)
        self.lbl_status.configure(text=status)

    def _pet_from_square(self, *_):
        st = engine.get_pet_state(self.save)
        st["happiness"] = min(100.0, st["happiness"] + 6.0)
        engine.grant_xp(self.save, xp=4, coins=0)
        if self.roamer and self.roamer.winfo_exists():
            self.roamer.trigger_reaction("pet")
        self.refresh_panel()

    def show_control_square(self):
        self.root.deiconify()
        self.root.lift()

    def quick_feed(self):
        st = engine.get_pet_state(self.save)
        st["hunger"] = min(100.0, st["hunger"] + 18.0)
        st["happiness"] = min(100.0, st["happiness"] + 6.0)
        engine.grant_xp(self.save, xp=4, coins=0)
        if self.roamer and self.roamer.winfo_exists():
            self.roamer.trigger_reaction("eat")
        self.refresh_panel()

    def toggle_sleep(self):
        st = engine.get_pet_state(self.save)
        st["energy"] = min(100.0, st["energy"] + 25.0)
        engine.persist_save(self.save)
        if self.roamer and self.roamer.winfo_exists():
            self.roamer.trigger_reaction("sleep")
        self.refresh_panel()

    def call_pet(self):
        if not self.roamer or not self.roamer.winfo_exists():
            self.roamer = RoamingPetWindow(self)
        else:
            self.roamer.trigger_reaction("call")

    def open_hub(self, tab: str = "games"):
        if self.hub and self.hub.winfo_exists():
            self.hub.select_tab(tab)
        else:
            self.hub = HubWindow(self, initial_tab=tab)

    def refresh_panel(self):
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        st = engine.get_pet_state(self.save)
        self.lbl_name.configure(text=f"{sp['name']} · Ур.{st['level']} · {sp['type']}")
        self.lbl_coin.configure(text=f"🪙 {self.save.get('coins', 0)}")
        self._set_bar(self.bar_hunger, st["hunger"])
        self._set_bar(self.bar_happy, st["happiness"])
        self._set_bar(self.bar_energy, st["energy"])

    def _anim_loop(self):
        if not self.root.winfo_exists():
            return
        self.anim_frame = (self.anim_frame + 1) % 4
        spr = engine.render_sprite(self.save["active_id"], frame=self.anim_frame, mood=self.live_mood, size=88, action=self.live_action)
        self._mini_photo = pil_to_tk(spr)
        self.lbl_sprite.configure(image=self._mini_photo)
        self.root.after(260, self._anim_loop)

    def _periodic_tick(self):
        engine.tick_decay(self.save)
        self.refresh_panel()
        self.root.after(15000, self._periodic_tick)

    def quit_all(self):
        engine.persist_save(self.save)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    PixelTamagotchiApp().run()
