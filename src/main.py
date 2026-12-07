#!/usr/bin/env python3
"""Pixel Tamagotchi — Minimalist Handheld Desktop Pet, 4 Coin Mini-Games, Egg Hatching & 108-Dex (Windows + Linux)."""
import math
import platform
import random
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from PIL import Image, ImageOps, ImageTk

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import engine

IS_WINDOWS = platform.system() == "Windows"
CHROMA_KEY = "#010203"

FONT_UI = ("Consolas" if IS_WINDOWS else "DejaVu Sans Mono", 8)
FONT_BOLD = ("Consolas" if IS_WINDOWS else "DejaVu Sans Mono", 9, "bold")
FONT_TITLE = ("Consolas" if IS_WINDOWS else "DejaVu Sans Mono", 10, "bold")


def pil_to_tk(img: Image.Image) -> ImageTk.PhotoImage:
    return ImageTk.PhotoImage(img)


class RoamingPetWindow(tk.Toplevel):
    """Surface-anchored roaming 32x32 pixel companion with window/edge walking, rare cursor chase & mood sync."""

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
            self._bg = app.theme["bg"]
            self.configure(bg=self._bg)

        self.win_w, self.win_h = 176, 136
        self.foot_y_offset = 128
        self.scr_w = self.winfo_screenwidth()
        self.scr_h = self.winfo_screenheight()

        self.surfaces: list[dict] = []
        self.current_surf = {"x": 0, "y": self.scr_h - (44 if IS_WINDOWS else 10), "w": self.scr_w, "h": 44, "kind": "floor", "walkable": True, "label": "стол"}
        self.x = float(self.scr_w * 0.48)
        self.y = float(self.current_surf["y"] - self.foot_y_offset)
        self.vx, self.vy = 2.6, 0.0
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

        self.canvas = tk.Canvas(self, width=self.win_w, height=self.win_h, bg=self._bg, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

        th = app.theme
        self.bubble_rect = self.canvas.create_rectangle(8, 4, self.win_w - 8, 28, fill=th["bg"], outline=th["accent"], width=1, state="hidden")
        self.bubble_txt = self.canvas.create_text(self.win_w // 2, 16, text="", fill=th["pill_fg"], font=FONT_UI, width=self.win_w - 20, state="hidden")
        self.sprite_id = self.canvas.create_image(self.win_w // 2, 82, anchor="center")

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Double-Button-1>", lambda e: self.app.toggle_menu("games"))
        self.canvas.bind("<Button-3>", self._on_right_click)

        self._poll_surfaces()
        self.geometry(f"{self.win_w}x{self.win_h}+{int(self.x)}+{int(self.y)}")
        self.say("иду гулять", 3.0)
        self._loop()

    def say(self, text: str, duration: float = 2.8):
        self.bubble_text = text
        self.bubble_until = time.time() + duration

    def _poll_surfaces(self):
        self.surfaces, _ = engine.get_desktop_surfaces(self.scr_w, self.scr_h)
        if self.state in ("walk", "idle", "sleep", "chase") and self.current_surf["kind"] != "floor":
            cx, fy = self.x + self.win_w / 2, self.y + self.foot_y_offset
            still = next((s for s in self.surfaces if s.get("walkable", True) and s["x"] - 12 <= cx <= s["x"] + s["w"] + 12 and abs(s["y"] - fy) <= 18), None)
            if still:
                self.current_surf = still
                self.y = float(still["y"] - self.foot_y_offset)
            else:
                self.state, self.vy = "fall", 0.0

    def _find_landing(self, prev_fy: float, new_fy: float) -> dict | None:
        cx = self.x + self.win_w / 2
        best = None
        for s in self.surfaces:
            if s.get("walkable", True) and s["x"] - 10 <= cx <= s["x"] + s["w"] + 10:
                if prev_fy <= s["y"] + 12 and new_fy >= s["y"]:
                    if best is None or s["y"] < best["y"]:
                        best = s
        return best

    def trigger_reaction(self, kind: str):
        now = time.time()
        if kind == "eat":
            self.state, self.state_until = "eat", now + 2.5
            self.say("вкусно", 2.4)
        elif kind == "sleep":
            if self.state == "sleep":
                self.state, self.state_until = "idle", now + 3.0
                self.say("проснулся", 2.2)
            else:
                self.state, self.state_until = "sleep", now + 20.0
                self.say("спит...", 2.6)
        elif kind == "call":
            self.deiconify()
            floor = self.surfaces[-1] if self.surfaces else self.current_surf
            self.current_surf = floor
            self.x = float(self.scr_w * 0.5 - self.win_w / 2)
            self.y = float(floor["y"] - self.foot_y_offset)
            self.state, self.state_until = "happy", now + 2.4
            self.say("я здесь", 2.4)
        elif kind == "pet":
            self.state, self.state_until = "happy", now + 2.4
            self.say("мур...", 2.2)
        self._push_mood()

    def current_mood_action(self) -> tuple[str, str, str]:
        st = engine.get_pet_state(self.app.save)
        lbl = self.current_surf.get("label", "стол").lower()
        if self.state == "sleep":
            return "sleep", "idle", f"спит · {lbl}"
        if self.state == "eat":
            return "eat", "idle", "кушает"
        if self.state == "happy":
            return "happy", "idle", "доволен"
        if self.state == "chase":
            return "excited", "run", "гонится за курсором"
        if self.state in ("peek_left", "peek_right"):
            return "idle", "peek", f"выглядывает · {lbl}"
        if self.state in ("drag", "fall"):
            return "shocked", "fall", "в воздухе"
        if st["hunger"] < 30:
            return "hungry", "walk" if self.state == "walk" else "idle", "хочет есть"
        if st["happiness"] < 30:
            return "sad", "idle", "скучает"
        if self.state == "walk":
            return "idle", "walk", f"гуляет · {lbl}"
        return "idle", "idle", f"отдыхает · {lbl}"

    def _push_mood(self):
        mood, action, status = self.current_mood_action()
        self.app.sync_live_emotion(mood, action, status)

    def _on_press(self, e):
        self.drag_off = (e.x, e.y)
        self.drag_moved = False
        self.state = "drag"
        self._push_mood()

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
            self.state, self.state_until = "happy", time.time() + 2.4
            self.say(f"уровень {st['level']}" if leveled else "мур...", 2.2)
            self._push_mood()
            self.app.refresh_panel()
        else:
            self.state, self.vy = "fall", 0.0
            self._push_mood()

    def _on_right_click(self, e):
        th = self.app.theme
        menu = tk.Menu(self, tearoff=0, bg=th["card"], fg=th["pill_fg"], activebackground=th["accent"], activeforeground=th["bg"])
        menu.add_command(label="Покормить", command=self.app.quick_feed)
        menu.add_command(label="Сон / Проснуться", command=self.app.toggle_sleep)
        menu.add_separator()
        menu.add_command(label="Игры", command=lambda: self.app.toggle_menu("games"))
        menu.add_command(label="Магазин и яйца", command=lambda: self.app.toggle_menu("shop"))
        menu.add_command(label="Декс (108)", command=lambda: self.app.toggle_menu("dex"))
        menu.add_separator()
        menu.add_command(label="Показать корпус", command=self.app.show_shell)
        menu.add_command(label="Выход", command=self.app.quit_all)
        menu.tk_popup(e.x_root, e.y_root)

    def _choose_next_state(self):
        now = time.time()
        st = engine.get_pet_state(self.app.save)
        windows = [s for s in self.surfaces if s["kind"] == "window"]
        elevated = [s for s in self.surfaces if s["kind"] in ("window", "widget", "icon") and s.get("walkable", True) and s["y"] >= 108]

        if windows and random.random() < 0.28:
            w = random.choice(windows)
            wx, ww = w.get("full_x", w["x"]), w.get("full_w", w["w"])
            side = random.choice(["peek_left", "peek_right"])
            if side == "peek_left" and wx >= 55:
                self.current_surf, self.state = w, "peek_left"
                self.x = float(wx - self.win_w * 0.62)
                self.y = float(max(60, min(self.scr_h - self.win_h - 10, w["y"] + random.randint(40, max(45, min(220, w["h"] - 90))))))
                self.facing_left, self.state_until = False, now + random.uniform(4.2, 7.5)
                self.say("выглядываю", 2.4)
                self._push_mood()
                return
            if side == "peek_right" and wx + ww <= self.scr_w - 55:
                self.current_surf, self.state = w, "peek_right"
                self.x = float(wx + ww - self.win_w * 0.38)
                self.y = float(max(60, min(self.scr_h - self.win_h - 10, w["y"] + random.randint(40, max(45, min(220, w["h"] - 90))))))
                self.facing_left, self.state_until = True, now + random.uniform(4.2, 7.5)
                self.say("выглядываю", 2.4)
                self._push_mood()
                return

        if elevated and random.random() < 0.30:
            target = random.choice(elevated)
            if target is not self.current_surf:
                self.current_surf = target
                tx = target["x"] + random.uniform(10, max(12, target["w"] - 96))
                self.x = max(0.0, min(self.scr_w - self.win_w, tx - 40))
                self.y = float(target["y"] - self.foot_y_offset - 28)
                self.vy, self.state, self.state_until = -4.0, "fall", now + 5.0
                self._push_mood()
                return

        if self.current_surf["kind"] != "floor" and random.random() < 0.32:
            self.state, self.vy = "fall", -5.0
            self._push_mood()
            return

        if st["energy"] < 28 and random.random() < 0.55:
            self.state, self.state_until = "sleep", now + random.uniform(9.0, 15.0)
        elif random.random() < 0.72:
            self.state = "walk"
            self.vx = random.choice([-1, 1]) * random.uniform(2.1, 3.5)
            self.facing_left = self.vx < 0
            self.state_until = now + random.uniform(4.5, 9.5)
        else:
            self.state, self.state_until = "idle", now + random.uniform(3.0, 6.0)
            if st["hunger"] < 32:
                self.say("хочу есть", 2.6)
        self._push_mood()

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
                self.say("поймаю курсор", 2.4)
                self._push_mood()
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
                self.state, self.state_until = "idle", now + 2.5
            elif self.x <= min_x:
                self.x, self.vx, self.facing_left = min_x, abs(self.vx), False
            elif self.x >= max_x:
                self.x, self.vx, self.facing_left = max_x, -abs(self.vx), True
            self.y = float(self.current_surf["y"] - self.foot_y_offset)
        elif self.state == "chase":
            dx = (self.winfo_pointerx() - self.win_w / 2) - self.x
            if abs(dx) < 28:
                self.state, self.state_until = "happy", now + 2.2
                self.say("поймал", 2.2)
                self._push_mood()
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
                self.current_surf, self.y, self.vy = landed, float(landed["y"] - self.foot_y_offset), 0.0
                self.state, self.state_until = "idle", now + 2.0
                self._push_mood()
            elif new_fy >= self.scr_h - 4:
                floor = self.surfaces[-1] if self.surfaces else self.current_surf
                self.current_surf, self.y, self.vy = floor, float(floor["y"] - self.foot_y_offset), 0.0
                self.state, self.state_until = "idle", now + 2.0
                self._push_mood()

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


class MiniMenuWidget(tk.Toplevel):
    """Compact borderless closable desktop mini-widget for Coin Mini-Games, Shop/Eggs & 108-Dex."""

    def __init__(self, app: "PixelTamagotchiApp", initial_tab: str = "games"):
        super().__init__(app.root)
        self.app = app
        self.th = app.theme
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=self.th["bg"])

        W, H = 446, 470
        sx = app.root.winfo_x()
        sy = app.root.winfo_y()
        px = sx - W - 14 if sx >= W + 18 else min(self.winfo_screenwidth() - W - 12, sx + 252)
        py = max(12, min(self.winfo_screenheight() - H - 56, sy))
        self.geometry(f"{W}x{H}+{px}+{py}")

        self._drag_xy = (0, 0)
        self._game_after = None
        self._hatch_after = None
        self._img_refs = []

        outer = tk.Frame(self, bg=self.th["bg"], highlightbackground=self.th["accent"], highlightthickness=1)
        outer.pack(fill="both", expand=True)

        # Minimalist draggable header with crisp × close button
        hdr = tk.Frame(outer, bg=self.th["card"], height=30)
        hdr.pack(fill="x")
        hdr.bind("<ButtonPress-1>", self._start_drag)
        hdr.bind("<B1-Motion>", self._do_drag)

        self.lbl_hdr = tk.Label(hdr, text="", bg=self.th["card"], fg=self.th["accent"], font=FONT_BOLD)
        self.lbl_hdr.pack(side="left", padx=10, pady=5)
        self.lbl_hdr.bind("<ButtonPress-1>", self._start_drag)
        self.lbl_hdr.bind("<B1-Motion>", self._do_drag)

        tk.Button(hdr, text="×", command=self._on_close, bg=self.th["card"], fg="#9da9a0", activeforeground="#e67e80", relief="flat", font=FONT_TITLE, padx=8, cursor="hand2").pack(side="right")
        self.lbl_coins = tk.Label(hdr, text="0 G", bg=self.th["elev"], fg="#dbbc7f", font=FONT_BOLD, padx=8, pady=2)
        self.lbl_coins.pack(side="right", padx=4, pady=4)

        # 3 minimalist tabs (NO emojis, NO fan games)
        nav = tk.Frame(outer, bg=self.th["bg"])
        nav.pack(fill="x", padx=10, pady=(8, 6))
        self.nav_btns = {}
        for k, txt in (("games", "ИГРЫ"), ("shop", "МАГАЗИН"), ("dex", "ДЕКС")):
            b = tk.Button(nav, text=txt, command=lambda key=k: self.select_tab(key), bg=self.th["card"], fg="#9da9a0", relief="flat", font=FONT_BOLD, pady=5, cursor="hand2")
            b.pack(side="left", fill="x", expand=True, padx=2)
            self.nav_btns[k] = b

        self.body = tk.Frame(outer, bg=self.th["bg"])
        self.body.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.bind("<Escape>", lambda *_: self._on_close())
        self.refresh_header()
        self.select_tab(initial_tab)

    def _start_drag(self, e):
        self._drag_xy = (e.x, e.y)

    def _do_drag(self, e):
        self.geometry(f"+{self.winfo_pointerx() - self._drag_xy[0]}+{self.winfo_pointery() - self._drag_xy[1]}")

    def _stop_loops(self):
        for attr in ("_game_after", "_hatch_after"):
            aid = getattr(self, attr, None)
            if aid is not None:
                try:
                    self.after_cancel(aid)
                except Exception:
                    pass
                setattr(self, attr, None)
        self.unbind("<KeyPress>")

    def _on_close(self):
        self._stop_loops()
        self.app.menu = None
        self.destroy()

    def refresh_header(self):
        sp = engine.CATALOG[self.app.save["active_id"] % len(engine.CATALOG)]
        st = engine.get_pet_state(self.app.save)
        self.lbl_hdr.configure(text=f"{sp['name'].upper()}  LV.{st['level']}  ·  {len(self.app.save['unlocked'])}/108")
        self.lbl_coins.configure(text=f"{self.app.save.get('coins', 0)} G")
        self.app.refresh_panel()

    def _clear_body(self):
        self._stop_loops()
        self._img_refs.clear()
        for w in self.body.winfo_children():
            w.destroy()

    def select_tab(self, key: str):
        for k, b in self.nav_btns.items():
            if k == key:
                b.configure(bg=self.th["elev"], fg=self.th["accent"])
            else:
                b.configure(bg=self.th["card"], fg="#9da9a0")
        if key == "games":
            self._show_games()
        elif key == "shop":
            self._show_shop()
        elif key == "dex":
            self._show_dex()

    # --- GAMES ---
    def _show_games(self):
        self._clear_body()
        bar = tk.Frame(self.body, bg=self.th["bg"])
        bar.pack(fill="x", pady=(0, 6))
        self.gbtns = {}
        for k, txt, fn in (("battle", "АРЕНА", self._start_battle), ("snake", "ЗМЕЙКА", self._start_snake), ("catch", "ЛОВЕЦ", self._start_catcher), ("dash", "РАННЕР", self._start_dash)):
            b = tk.Button(bar, text=txt, command=lambda key=k, f=fn: self._pick_game(key, f), bg=self.th["card"], fg="#9da9a0", relief="flat", font=FONT_UI, pady=4, cursor="hand2")
            b.pack(side="left", fill="x", expand=True, padx=2)
            self.gbtns[k] = b
        self.stage = tk.Frame(self.body, bg=self.th["card"], highlightbackground=self.th["elev"], highlightthickness=1)
        self.stage.pack(fill="both", expand=True)
        self._pick_game("battle", self._start_battle)

    def _pick_game(self, key: str, fn):
        for k, b in self.gbtns.items():
            b.configure(bg=self.th["accent"] if k == key else self.th["card"], fg=self.th["bg"] if k == key else "#9da9a0")
        fn()

    def _clear_stage(self):
        self._stop_loops()
        for w in self.stage.winfo_children():
            w.destroy()

    def _start_battle(self):
        self._clear_stage()
        sp = engine.CATALOG[self.app.save["active_id"] % len(engine.CATALOG)]
        st = engine.get_pet_state(self.app.save)
        eid = random.randrange(len(engine.CATALOG))
        enemy = engine.CATALOG[eid]
        elv = max(1, st["level"] + random.randint(0, 2))
        rar_name, _ = engine.RARITY_META[enemy["rarity"]]

        self.btl = {"p_sp": sp, "p_hp": 80 + st["level"] * 14, "p_max": 80 + st["level"] * 14, "e_sp": enemy, "e_lv": elv, "e_hp": 85 + elv * 14, "e_max": 85 + elv * 14, "shield": False, "over": False}
        row = tk.Frame(self.stage, bg=self.th["card"])
        row.pack(fill="x", padx=8, pady=8)

        pb = tk.Frame(row, bg=self.th["elev"], padx=8, pady=6)
        pb.pack(side="left", expand=True, fill="both", padx=4)
        tk.Label(pb, text=f"{sp['name']} LV.{st['level']}", bg=self.th["elev"], fg=self.th["pill_fg"], font=FONT_BOLD).pack()
        self.btl_p_lbl = tk.Label(pb, text="", bg=self.th["elev"], fg=self.th["accent"], font=FONT_UI)
        self.btl_p_lbl.pack()
        pi = pil_to_tk(engine.render_sprite(sp["id"], size=88))
        self._img_refs.append(pi)
        tk.Label(pb, image=pi, bg=self.th["elev"]).pack(pady=2)

        eb = tk.Frame(row, bg=self.th["elev"], padx=8, pady=6)
        eb.pack(side="left", expand=True, fill="both", padx=4)
        tk.Label(eb, text=f"{enemy['name']} LV.{elv}", bg=self.th["elev"], fg="#e67e80", font=FONT_BOLD).pack()
        self.btl_e_lbl = tk.Label(eb, text="", bg=self.th["elev"], fg="#e67e80", font=FONT_UI)
        self.btl_e_lbl.pack()
        ei = pil_to_tk(ImageOps.mirror(engine.render_sprite(enemy["id"], frame=1, size=88)))
        self._img_refs.append(ei)
        tk.Label(eb, image=ei, bg=self.th["elev"]).pack(pady=2)

        self.btl_log = tk.Label(self.stage, text=f"{enemy['name']} ({enemy['type']}, {rar_name}) · Победа: +30..70 G", bg=self.th["bg"], fg=self.th["pill_fg"], font=FONT_UI, pady=6, wraplength=400)
        self.btl_log.pack(fill="x", padx=10, pady=4)

        g = tk.Frame(self.stage, bg=self.th["card"])
        g.pack(fill="x", padx=10, pady=4)
        for c in range(2):
            g.columnconfigure(c, weight=1)
        for idx, (txt, act) in enumerate((("Удар", "attack"), (f"Стихия ({sp['type']})", "elem"), ("Щит + Хил", "heal"), (f"Поймать ({self.app.save.get('pokeballs', 0)})", "catch"))):
            tk.Button(g, text=txt, command=lambda a=act: self._battle_turn(a), bg=self.th["elev"], fg=self.th["pill_fg"], activebackground=self.th["accent"], relief="flat", font=FONT_BOLD, pady=5, cursor="hand2").grid(row=idx // 2, column=idx % 2, padx=3, pady=3, sticky="nsew")
        tk.Button(self.stage, text="Новый противник", command=self._start_battle, bg=self.th["bg"], fg="#9da9a0", relief="flat", font=FONT_UI, pady=4, cursor="hand2").pack(fill="x", padx=12, pady=(2, 6))
        self._upd_btl()

    def _upd_btl(self):
        b = self.btl
        self.btl_p_lbl.configure(text=f"HP {max(0, b['p_hp'])}/{b['p_max']}")
        self.btl_e_lbl.configure(text=f"HP {max(0, b['e_hp'])}/{b['e_max']}")

    def _battle_turn(self, act: str):
        b = self.btl
        if b["over"]:
            return
        msg = ""
        if act == "attack":
            d = random.randint(15, 25)
            b["e_hp"] -= d
            msg = f"Удар -{d}"
        elif act == "elem":
            m = 1.65 if b["e_sp"]["type"] in engine.STRONG_AGAINST.get(b["p_sp"]["type"], set()) else 0.95
            d = int(random.randint(15, 24) * m)
            b["e_hp"] -= d
            msg = f"Стихия -{d}"
        elif act == "heal":
            h = int(b["p_max"] * 0.28)
            b["p_hp"] = min(b["p_max"], b["p_hp"] + h)
            b["shield"] = True
            msg = f"Щит +{h} HP"
        elif act == "catch":
            if self.app.save.get("pokeballs", 0) <= 0:
                self.btl_log.configure(text="Нет шаров. Купи во вкладке МАГАЗИН за 150 G.")
                return
            self.app.save["pokeballs"] -= 1
            hr = b["e_hp"] / b["e_max"]
            pen = {"common": 0.0, "rare": 0.14, "epic": 0.25, "legendary": 0.36}[b["e_sp"]["rarity"]]
            ch = max(0.08, min(0.85, (1.0 - hr) * 0.88 - pen)) * (0.35 if hr > 0.45 else 1.0)
            if random.random() < ch:
                b["over"] = True
                eid = b["e_sp"]["id"]
                if eid not in self.app.save["unlocked"]:
                    self.app.save["unlocked"].append(eid)
                    engine.get_pet_state(self.app.save, eid)
                engine.grant_xp(self.app.save, xp=45, coins=25)
                self.btl_log.configure(text=f"Пойман: {b['e_sp']['name']} (+25 G)")
                self.refresh_header()
                self._upd_btl()
                return
            engine.persist_save(self.app.save)
            self.refresh_header()
            msg = "Вырвался (ослабь ниже 30%)"
        if b["e_hp"] <= 0:
            b["over"] = True
            bon = {"common": 30, "rare": 40, "epic": 50, "legendary": 70}[b["e_sp"]["rarity"]]
            engine.grant_xp(self.app.save, xp=35, coins=bon)
            self.btl_log.configure(text=f"Победа: +{bon} G, +35 XP")
            self.refresh_header()
            self._upd_btl()
            return
        ed = random.randint(13, 22)
        if b["shield"]:
            ed, b["shield"] = max(4, ed // 2), False
        b["p_hp"] -= ed
        if b["p_hp"] <= 0:
            b["over"] = True
            engine.grant_xp(self.app.save, xp=8, coins=5)
            self.btl_log.configure(text=f"{msg} · Поражение (+5 G)")
            self.refresh_header()
        else:
            self.btl_log.configure(text=f"{msg} · Ответ -{ed} HP")
        self._upd_btl()

    def _start_snake(self):
        self._clear_stage()
        top = tk.Frame(self.stage, bg=self.th["card"])
        top.pack(fill="x", padx=8, pady=4)
        lbl = tk.Label(top, text="Счёт: 0 (+4 G) · WASD / Стрелки", bg=self.th["card"], fg="#9da9a0", font=FONT_UI)
        lbl.pack(side="left")
        tk.Button(top, text="Заново", command=self._start_snake, bg=self.th["elev"], fg=self.th["pill_fg"], relief="flat", font=FONT_UI, padx=8).pack(side="right")

        cell, cols, rows = 16, 24, 17
        cv = tk.Canvas(self.stage, width=cols * cell, height=rows * cell, bg=self.th["lcd"], highlightthickness=0)
        cv.pack(pady=4)
        st = {"s": [(8, 8), (7, 8), (6, 8)], "d": (1, 0), "nd": (1, 0), "f": (16, 8), "sc": 0, "ok": True}

        def on_k(e):
            k = e.keysym.lower()
            dx, dy = st["d"]
            if k in ("up", "w") and dy != 1: st["nd"] = (0, -1)
            elif k in ("down", "s") and dy != -1: st["nd"] = (0, 1)
            elif k in ("left", "a") and dx != 1: st["nd"] = (-1, 0)
            elif k in ("right", "d") and dx != -1: st["nd"] = (1, 0)
        self.bind("<KeyPress>", on_k)

        def step():
            if not cv.winfo_exists() or not st["ok"]:
                return
            st["d"] = st["nd"]
            hx, hy = st["s"][0]
            nx, ny = (hx + st["d"][0]) % cols, (hy + st["d"][1]) % rows
            if (nx, ny) in st["s"]:
                st["ok"] = False
                c = st["sc"] * 4
                engine.grant_xp(self.app.save, xp=max(6, st["sc"] * 3), coins=c)
                self.refresh_header()
                lbl.configure(text=f"Финиш · Счёт {st['sc']} · +{c} G")
                return
            st["s"].insert(0, (nx, ny))
            if (nx, ny) == st["f"]:
                st["sc"] += 1
                while True:
                    fx, fy = random.randrange(cols), random.randrange(rows)
                    if (fx, fy) not in st["s"]:
                        st["f"] = (fx, fy)
                        break
            else:
                st["s"].pop()
            cv.delete("all")
            fx, fy = st["f"]
            cv.create_oval(fx * cell + 3, fy * cell + 3, (fx + 1) * cell - 3, (fy + 1) * cell - 3, fill="#e67e80", outline="")
            for i, (sx, sy) in enumerate(st["s"]):
                cv.create_rectangle(sx * cell + 1, sy * cell + 1, (sx + 1) * cell - 1, (sy + 1) * cell - 1, fill=self.th["accent"] if i == 0 else self.th["accent2"], outline="")
            lbl.configure(text=f"Счёт: {st['sc']} (+{st['sc'] * 4} G)")
            self._game_after = self.after(105, step)
        step()

    def _start_catcher(self):
        self._clear_stage()
        top = tk.Frame(self.stage, bg=self.th["card"])
        top.pack(fill="x", padx=8, pady=4)
        lbl = tk.Label(top, text="Ягода +3 G · Золото +9 G · Мышь / ← →", bg=self.th["card"], fg="#9da9a0", font=FONT_UI)
        lbl.pack(side="left")
        tk.Button(top, text="Заново", command=self._start_catcher, bg=self.th["elev"], fg=self.th["pill_fg"], relief="flat", font=FONT_UI, padx=8).pack(side="right")

        W, H = 392, 270
        cv = tk.Canvas(self.stage, width=W, height=H, bg=self.th["lcd"], highlightthickness=0)
        cv.pack(pady=4)
        pi = pil_to_tk(engine.render_sprite(self.app.save["active_id"], mood="happy", size=48, action="run"))
        self._img_refs.append(pi)
        st = {"px": W // 2, "it": [], "sc": 0, "lv": 3, "t": 0, "ok": True}
        self.bind("<KeyPress>", lambda e: st.__setitem__("px", max(26, st["px"] - 26)) if e.keysym.lower() in ("left", "a") else (st.__setitem__("px", min(W - 26, st["px"] + 26)) if e.keysym.lower() in ("right", "d") else None))
        cv.bind("<Motion>", lambda e: st.__setitem__("px", max(26, min(W - 26, e.x))))

        def step():
            if not cv.winfo_exists() or not st["ok"]:
                return
            st["t"] += 1
            if st["t"] % 17 == 0:
                r = random.random()
                k = "b" if r < 0.25 else ("g" if r > 0.86 else "y")
                st["it"].append({"x": random.randint(20, W - 20), "y": -8, "v": random.uniform(3.8, 6.2), "k": k})
            keep = []
            for it in st["it"]:
                it["y"] += it["v"]
                if abs(it["x"] - st["px"]) < 28 and abs(it["y"] - (H - 36)) < 28:
                    if it["k"] == "b": st["lv"] -= 1
                    elif it["k"] == "g": st["sc"] += 3
                    else: st["sc"] += 1
                    continue
                if it["y"] < H + 12:
                    keep.append(it)
            st["it"] = keep
            cv.delete("all")
            cv.create_rectangle(0, H - 14, W, H, fill=self.th["elev"], outline="")
            cv.create_image(st["px"], H - 38, image=pi)
            for it in st["it"]:
                col = "#e67e80" if it["k"] == "b" else ("#dbbc7f" if it["k"] == "g" else self.th["accent"])
                cv.create_oval(it["x"] - 8, it["y"] - 8, it["x"] + 8, it["y"] + 8, fill=col, outline="")
            if st["lv"] <= 0:
                st["ok"] = False
                c = st["sc"] * 3
                engine.grant_xp(self.app.save, xp=max(8, st["sc"] * 2), coins=c)
                self.refresh_header()
                lbl.configure(text=f"Финиш · Счёт {st['sc']} · +{c} G")
                return
            lbl.configure(text=f"Счёт: {st['sc']} (+{st['sc'] * 3} G) · Жизни: {st['lv']}/3")
            self._game_after = self.after(28, step)
        step()

    def _start_dash(self):
        self._clear_stage()
        top = tk.Frame(self.stage, bg=self.th["card"])
        top.pack(fill="x", padx=8, pady=4)
        lbl = tk.Label(top, text="+5 G / барьер · Пробел / Клик", bg=self.th["card"], fg="#9da9a0", font=FONT_UI)
        lbl.pack(side="left")
        tk.Button(top, text="Заново", command=self._start_dash, bg=self.th["elev"], fg=self.th["pill_fg"], relief="flat", font=FONT_UI, padx=8).pack(side="right")

        W, H = 392, 270
        gnd = H - 40
        cv = tk.Canvas(self.stage, width=W, height=H, bg=self.th["lcd"], highlightthickness=0)
        cv.pack(pady=4)
        pbs = [pil_to_tk(engine.render_sprite(self.app.save["active_id"], frame=f, size=46, action="run")) for f in range(4)]
        self._img_refs.extend(pbs)
        st = {"py": float(gnd), "vy": 0.0, "j": 0, "o": [], "sc": 0, "t": 0, "spd": 5.6, "ok": True}
        def jmp(*_):
            if st["ok"] and st["j"] < 2:
                st["vy"], st["j"] = -11.8, st["j"] + 1
        self.bind("<KeyPress>", lambda e: jmp() if e.keysym in ("space", "Up", "w") else None)
        cv.bind("<Button-1>", jmp)

        def step():
            if not cv.winfo_exists() or not st["ok"]:
                return
            st["t"] += 1
            st["spd"] = min(10.5, 5.6 + st["t"] * 0.004)
            st["vy"] += 0.85
            st["py"] += st["vy"]
            if st["py"] >= gnd:
                st["py"], st["vy"], st["j"] = float(gnd), 0.0, 0
            if st["t"] % max(26, int(52 - st["spd"] * 2)) == 0:
                st["o"].append({"x": float(W + 16), "h": random.choice([24, 34, 42])})
            keep, hit = [], False
            for o in st["o"]:
                o["x"] -= st["spd"]
                if abs(o["x"] - 74) < 18 and st["py"] > gnd - o["h"] - 2:
                    hit = True
                if o["x"] > -20: keep.append(o)
                else: st["sc"] += 1
            st["o"] = keep
            cv.delete("all")
            cv.create_rectangle(0, gnd + 20, W, H, fill=self.th["elev"], outline="")
            cv.create_image(74, st["py"], image=pbs[(st["t"] // 4) % 4])
            for o in st["o"]:
                cv.create_rectangle(o["x"] - 9, gnd + 20 - o["h"], o["x"] + 9, gnd + 20, fill="#e69875", outline="")
            if hit:
                st["ok"] = False
                c = st["sc"] * 5
                engine.grant_xp(self.app.save, xp=max(8, st["sc"] * 3), coins=c)
                self.refresh_header()
                lbl.configure(text=f"Финиш · Барьеры {st['sc']} · +{c} G")
                return
            lbl.configure(text=f"Барьеры: {st['sc']} (+{st['sc'] * 5} G)")
            self._game_after = self.after(26, step)
        step()

    # --- SHOP & INLINE ANIMATED EGG HATCHING ---
    def _show_shop(self):
        self._clear_body()
        self.shop_msg = tk.Label(self.body, text="Яйца и предметы (монеты добываются в играх)", bg=self.th["bg"], fg="#9da9a0", font=FONT_UI, anchor="w")
        self.shop_msg.pack(fill="x", pady=(0, 4))

        erow = tk.Frame(self.body, bg=self.th["bg"])
        erow.pack(fill="x", pady=4)
        for egg in engine.EGG_CATALOG:
            c = tk.Frame(erow, bg=self.th["card"], highlightbackground=self.th["elev"], highlightthickness=1, padx=6, pady=6)
            c.pack(side="left", expand=True, fill="both", padx=3)
            im = pil_to_tk(engine.render_egg_sprite(egg["id"], size=56))
            self._img_refs.append(im)
            tk.Label(c, image=im, bg=self.th["card"]).pack()
            tk.Label(c, text=egg["name"], bg=self.th["card"], fg=self.th["pill_fg"], font=FONT_BOLD).pack()
            tk.Label(c, text=egg["desc"], bg=self.th["card"], fg="#859289", font=FONT_UI, wraplength=118).pack(pady=2)
            tk.Button(c, text=f"{egg['cost']} G", command=lambda eg=egg: self._buy_egg(eg), bg=self.th["elev"], fg="#dbbc7f", relief="flat", font=FONT_BOLD, pady=3, cursor="hand2").pack(fill="x", pady=(4, 0))

        pb = tk.Frame(self.body, bg=self.th["card"], padx=8, pady=6)
        pb.pack(fill="x", pady=4)
        tk.Label(pb, text=f"Пиксельбол для арены (шт: {self.app.save.get('pokeballs', 0)})", bg=self.th["card"], fg=self.th["pill_fg"], font=FONT_UI).pack(side="left")
        tk.Button(pb, text=f"{engine.POKEBALL_COST} G", command=self._buy_ball, bg=self.th["elev"], fg=self.th["accent"], relief="flat", font=FONT_BOLD, padx=10, cursor="hand2").pack(side="right")

        inv = self.app.save.setdefault("inventory", {})
        for food in engine.FOOD_CATALOG[:4]:
            r = tk.Frame(self.body, bg=self.th["card"], padx=8, pady=4)
            r.pack(fill="x", pady=2)
            cnt = "бесплатно" if food["cost"] == 0 else f"шт: {inv.get(food['id'], 0)}"
            tk.Label(r, text=f"{food['name']} ({cnt})", bg=self.th["card"], fg=self.th["pill_fg"], font=FONT_UI).pack(side="left")
            tk.Button(r, text="Дать", command=lambda f=food: self._eat_food(f), bg=self.th["elev"], fg=self.th["accent"], relief="flat", font=FONT_UI, padx=8, cursor="hand2").pack(side="right", padx=2)
            if food["cost"] > 0:
                tk.Button(r, text=f"{food['cost']} G", command=lambda f=food: self._buy_food(f), bg=self.th["bg"], fg="#9da9a0", relief="flat", font=FONT_UI, padx=6, cursor="hand2").pack(side="right", padx=2)

    def _buy_egg(self, egg: dict):
        if self.app.save.get("coins", 0) < egg["cost"]:
            self.shop_msg.configure(text=f"Нужно {egg['cost']} G (у тебя {self.app.save.get('coins', 0)} G)")
            return
        self.app.save["coins"] -= egg["cost"]
        sp, is_new = engine.roll_egg_species(self.app.save, egg["id"])
        self.refresh_header()
        self._start_inline_hatch(egg, sp, is_new)

    def _start_inline_hatch(self, egg: dict, sp: dict, is_new: bool):
        self._clear_body()
        cv = tk.Canvas(self.body, width=410, height=250, bg=self.th["lcd"], highlightthickness=0)
        cv.pack(pady=6)
        lbl = tk.Label(self.body, text="Яйцо начинает светиться...", bg=self.th["bg"], fg=self.th["accent"], font=FONT_TITLE)
        lbl.pack()
        sub = tk.Label(self.body, text=egg["name"], bg=self.th["bg"], fg="#9da9a0", font=FONT_UI)
        sub.pack(pady=2)
        brow = tk.Frame(self.body, bg=self.th["bg"])

        efr = [pil_to_tk(engine.render_egg_sprite(egg["id"], crack_stage=cs, wobble=wb, size=128)) for cs, wb in ((0, 0), (1, -2), (1, 2), (2, -3), (2, 3), (3, 0))]
        pfr = [pil_to_tk(engine.render_sprite(sp["id"], frame=f, mood="happy", size=128)) for f in range(4)]
        self._img_refs.extend(efr + pfr)
        rar_name, rar_hex = engine.RARITY_META[sp["rarity"]]
        st = {"step": 0, "p": []}

        tk.Button(brow, text="Выпустить на стол", command=lambda: (self._select_pet(sp["id"]), self.select_tab("shop")), bg=self.th["elev"], fg=self.th["accent"], relief="flat", font=FONT_BOLD, padx=12, pady=5).pack(side="left", padx=4)
        tk.Button(brow, text="Назад", command=lambda: self.select_tab("shop"), bg=self.th["card"], fg="#9da9a0", relief="flat", font=FONT_UI, padx=12, pady=5).pack(side="left", padx=4)

        def tick():
            if not cv.winfo_exists():
                return
            st["step"] += 1
            s = st["step"]
            cv.delete("all")
            cx, cy = 205, 125
            for i in range(10):
                a = s * 0.05 + i * (math.tau / 10)
                cv.create_polygon(cx, cy, cx + math.cos(a) * 210, cy + math.sin(a) * 210, cx + math.cos(a + 0.16) * 210, cy + math.sin(a + 0.16) * 210, fill=self.th["card"], outline="")
            if s == 16:
                lbl.configure(text="Появляются трещины...")
            elif s == 36:
                lbl.configure(text="Яйцо раскрывается!")
            elif s == 52:
                for _ in range(38):
                    a, spd = random.uniform(0, math.tau), random.uniform(2, 7.5)
                    st["p"].append({"x": float(cx), "y": float(cy), "vx": math.cos(a) * spd, "vy": math.sin(a) * spd - 1.5, "c": random.choice([self.th["accent"], "#dbbc7f", "#7fbbb3", "#d699b6"]), "l": 36})
                lbl.configure(text=f"Вылупился {sp['name']}!", fg=rar_hex)
                sub.configure(text=f"{rar_name} · {sp['type']} · {sp['personality']}")
                brow.pack(pady=6)
            if s < 52:
                idx = 0 if s < 16 else (1 + ((s // 3) % 2) if s < 34 else (3 + ((s // 2) % 2) if s < 46 else 5))
                cv.create_image(cx, cy + math.sin(s * 0.5) * 4, image=efr[idx])
                if s >= 48:
                    cv.create_rectangle(0, 0, 410, 250, fill="#ffffff", outline="")
            else:
                cv.create_image(cx, cy - abs(math.sin((s - 52) * 0.18)) * 14, image=pfr[(s // 5) % 4])
            alive = []
            for p in st["p"]:
                p["x"] += p["vx"]; p["y"] += p["vy"]; p["vy"] += 0.16; p["l"] -= 1
                if p["l"] > 0:
                    cv.create_rectangle(p["x"], p["y"], p["x"] + 4, p["y"] + 4, fill=p["c"], outline="")
                    alive.append(p)
            st["p"] = alive
            self._hatch_after = self.after(42, tick)
        tick()

    def _buy_ball(self):
        if self.app.save.get("coins", 0) < engine.POKEBALL_COST:
            return
        self.app.save["coins"] -= engine.POKEBALL_COST
        self.app.save["pokeballs"] = self.app.save.get("pokeballs", 0) + 1
        engine.persist_save(self.app.save)
        self.refresh_header()
        self._show_shop()

    def _buy_food(self, food: dict):
        if self.app.save.get("coins", 0) < food["cost"]:
            return
        self.app.save["coins"] -= food["cost"]
        inv = self.app.save.setdefault("inventory", {})
        inv[food["id"]] = inv.get(food["id"], 0) + 1
        engine.persist_save(self.app.save)
        self.refresh_header()
        self._show_shop()

    def _eat_food(self, food: dict):
        inv = self.app.save.setdefault("inventory", {})
        if food["cost"] > 0:
            if inv.get(food["id"], 0) <= 0:
                return
            inv[food["id"]] -= 1
        st = engine.get_pet_state(self.app.save)
        st["hunger"] = min(100.0, st["hunger"] + food["hunger"])
        st["happiness"] = min(100.0, st["happiness"] + food["happy"])
        st["energy"] = min(100.0, st["energy"] + food["energy"])
        engine.grant_xp(self.app.save, xp=food["xp"], coins=0)
        if self.app.roamer and self.app.roamer.winfo_exists():
            self.app.roamer.trigger_reaction("eat")
        self.refresh_header()
        self._show_shop()

    # --- 108-DEX ---
    def _show_dex(self):
        self._clear_body()
        cv = tk.Canvas(self.body, bg=self.th["bg"], highlightthickness=0)
        sb = ttk.Scrollbar(self.body, orient="vertical", command=cv.yview)
        grid = tk.Frame(cv, bg=self.th["bg"])
        grid.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.create_window((0, 0), window=grid, anchor="nw")
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        unlocked = set(self.app.save["unlocked"])
        active = self.app.save["active_id"]
        for idx, sp in enumerate(engine.CATALOG):
            sid = sp["id"]
            op = sid in unlocked
            c = tk.Frame(grid, bg=self.th["elev"] if sid == active else self.th["card"], highlightbackground=self.th["accent"] if sid == active else self.th["elev"], highlightthickness=1, width=124, height=130)
            c.grid(row=idx // 3, column=idx % 3, padx=4, pady=4)
            c.grid_propagate(False)
            spr = engine.render_sprite(sid, size=56)
            if not op:
                a = spr.getchannel("A")
                sil = Image.new("RGBA", spr.size, (32, 39, 43, 255))
                sil.putalpha(a)
                spr = sil
            im = pil_to_tk(spr)
            self._img_refs.append(im)
            tk.Label(c, image=im, bg=c["bg"]).pack(pady=(4, 0))
            tk.Label(c, text=f"#{sid + 1:03d} {sp['name']}" if op else f"#{sid + 1:03d} ???", bg=c["bg"], fg=self.th["pill_fg"] if op else "#6b7670", font=FONT_UI).pack()
            if op:
                tk.Button(c, text="активен" if sid == active else "выбрать", command=lambda s=sid: self._select_pet(s), bg=self.th["bg"], fg=self.th["accent"], relief="flat", font=FONT_UI, cursor="hand2").pack(pady=2)

    def _select_pet(self, sid: int):
        self.app.save["active_id"] = sid
        engine.get_pet_state(self.app.save, sid)
        engine.persist_save(self.app.save)
        self.refresh_header()
        self._show_dex()


class PixelTamagotchiApp:
    """Authentic Minimalist Tamagotchi Handheld Shell + Roaming Pet + Closable Mini-Menu."""

    def __init__(self):
        self.save = engine.load_save()
        self.theme = engine.get_theme(self.save)
        self.root = tk.Tk()
        self.root.title("TAMAGOTCHI")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=self.theme["bg"])

        w, h = 236, 366
        sx = self.root.winfo_screenwidth()
        self.root.geometry(f"{w}x{h}+{sx - w - 28}+72")

        self._drag_xy = (0, 0)
        self._mini_photo = None
        self.live_mood, self.live_action, self.live_status = "idle", "walk", "гуляет"
        self.anim_frame = 0
        self.menu: MiniMenuWidget | None = None
        self.roamer: RoamingPetWindow | None = None

        self._build_shell()
        self.roamer = RoamingPetWindow(self)
        self._apply_theme()
        self.refresh_panel()
        self._anim_loop()
        self._periodic_tick()

    def _build_shell(self):
        th = self.theme
        self.shell = tk.Frame(self.root, bg=th["elev"], highlightbackground=th["accent"], highlightthickness=2)
        self.shell.pack(fill="both", expand=True)

        self.hdr = tk.Frame(self.shell, bg=th["elev"])
        self.hdr.pack(fill="x", padx=12, pady=(8, 2))
        self.hdr.bind("<ButtonPress-1>", self._start_drag)
        self.hdr.bind("<B1-Motion>", self._do_drag)

        self.lbl_brand = tk.Label(self.hdr, text="TAMAGOTCHI", bg=th["elev"], fg=th["accent"], font=FONT_BOLD)
        self.lbl_brand.pack(side="left")
        self.lbl_brand.bind("<ButtonPress-1>", self._start_drag)
        self.lbl_brand.bind("<B1-Motion>", self._do_drag)

        tk.Button(self.hdr, text="×", command=self.quit_all, bg=th["elev"], fg="#9da9a0", relief="flat", font=FONT_BOLD, padx=4, cursor="hand2").pack(side="right")

        # Recessed LCD bezel
        self.bezel = tk.Frame(self.shell, bg=th["bg"], highlightbackground=th["accent2"], highlightthickness=1, padx=8, pady=8)
        self.bezel.pack(fill="x", padx=14, pady=6)

        self.lcd = tk.Frame(self.bezel, bg=th["lcd"], highlightbackground=th["accent"], highlightthickness=1, padx=6, pady=6)
        self.lcd.pack(fill="x")

        ltop = tk.Frame(self.lcd, bg=th["lcd"])
        ltop.pack(fill="x")
        self.lbl_name = tk.Label(ltop, text="", bg=th["lcd"], fg=th["pill_fg"], font=FONT_UI)
        self.lbl_name.pack(side="left")
        self.lbl_coin = tk.Label(ltop, text="0 G", bg=th["lcd"], fg="#dbbc7f", font=FONT_BOLD)
        self.lbl_coin.pack(side="right")

        self.lbl_sprite = tk.Label(self.lcd, bg=th["lcd"], cursor="hand2")
        self.lbl_sprite.pack(pady=4)
        self.lbl_sprite.bind("<Button-1>", self._pet_click)

        self.lbl_status = tk.Label(self.lcd, text="гуляет", bg=th["lcd"], fg=th["accent"], font=FONT_UI)
        self.lbl_status.pack()

        bars = tk.Frame(self.bezel, bg=th["bg"])
        bars.pack(fill="x", pady=(6, 0))
        self.bar_h = self._make_bar(bars, "СЫТ", th["accent"])
        self.bar_m = self._make_bar(bars, "РАД", "#d699b6")
        self.bar_e = self._make_bar(bars, "ЭНР", "#7fbbb3")

        # 3 Iconic Round Tamagotchi Buttons (A / B / C)
        hw = tk.Frame(self.shell, bg=th["elev"])
        hw.pack(pady=(10, 4))
        self.hw_btns = []
        for idx, (ltr, cap, cmd, pad_top) in enumerate((("A", "КОРМ", self.quick_feed, 0), ("B", "МЕНЮ", lambda: self.toggle_menu("games"), 10), ("C", "СОН", self.toggle_sleep, 0))):
            col = tk.Frame(hw, bg=th["elev"])
            col.pack(side="left", padx=10, anchor="n")
            b = tk.Button(col, text=ltr, command=cmd, bg=th["bg"], fg=th["accent"] if idx == 1 else th["pill_fg"], activebackground=th["accent"], activeforeground=th["bg"], relief="flat", font=FONT_TITLE, width=3, height=1, cursor="hand2")
            b.pack(pady=(pad_top, 2))
            tk.Label(col, text=cap, bg=th["elev"], fg="#9da9a0", font=FONT_UI).pack()
            self.hw_btns.append(b)

        util = tk.Frame(self.shell, bg=th["elev"])
        util.pack(pady=(2, 8))
        tk.Button(util, text="позвать", command=self.call_pet, bg=th["elev"], fg="#859289", relief="flat", font=FONT_UI, padx=8, cursor="hand2").pack(side="left")
        tk.Button(util, text="цвет", command=self.cycle_theme, bg=th["elev"], fg="#859289", relief="flat", font=FONT_UI, padx=8, cursor="hand2").pack(side="left")

    def _make_bar(self, parent, lbl: str, col: str):
        r = tk.Frame(parent, bg=self.theme["bg"])
        r.pack(fill="x", pady=1)
        tk.Label(r, text=lbl, bg=self.theme["bg"], fg="#859289", font=FONT_UI, width=4, anchor="w").pack(side="left")
        cv = tk.Canvas(r, height=5, bg="#14181a", highlightthickness=0)
        cv.pack(side="left", fill="x", expand=True)
        fid = cv.create_rectangle(0, 0, 10, 5, fill=col, outline="")
        return (cv, fid)

    def _set_bar(self, bar, val: float):
        cv, fid = bar
        cv.update_idletasks()
        w = max(80, cv.winfo_width())
        cv.coords(fid, 0, 0, int(w * max(0.0, min(100.0, val)) / 100.0), 5)

    def _start_drag(self, e): self._drag_xy = (e.x, e.y)
    def _do_drag(self, e): self.root.geometry(f"+{self.winfo_pointerx() - self._drag_xy[0]}+{self.winfo_pointery() - self._drag_xy[1]}")

    def cycle_theme(self):
        self.theme = engine.cycle_theme(self.save)
        self._apply_theme()
        self.lbl_status.configure(text=f"тема: {self.theme['name'].lower()}")

    def _apply_theme(self):
        th = self.theme
        self.root.configure(bg=th["bg"])
        self.shell.configure(bg=th["elev"], highlightbackground=th["accent"])
        self.hdr.configure(bg=th["elev"])
        self.lbl_brand.configure(bg=th["elev"], fg=th["accent"])
        self.bezel.configure(bg=th["bg"], highlightbackground=th["accent2"])
        self.lcd.configure(bg=th["lcd"], highlightbackground=th["accent"])
        self.lbl_name.configure(bg=th["lcd"], fg=th["pill_fg"])
        self.lbl_sprite.configure(bg=th["lcd"])
        self.lbl_status.configure(bg=th["lcd"], fg=th["accent"])
        self.bar_h[0].itemconfigure(self.bar_h[1], fill=th["accent"])
        if self.roamer and self.roamer.winfo_exists():
            self.roamer.canvas.itemconfigure(self.roamer.bubble_rect, fill=th["bg"], outline=th["accent"])
            self.roamer.canvas.itemconfigure(self.roamer.bubble_txt, fill=th["pill_fg"])

    def sync_live_emotion(self, mood: str, action: str, status: str):
        self.live_mood, self.live_action, self.live_status = mood, action, status
        bcol = {"happy": "#d699b6", "eat": "#d699b6", "hungry": "#dbbc7f", "sad": "#dbbc7f", "sleep": "#7fbbb3"}.get(mood, self.theme["accent"])
        self.lcd.configure(highlightbackground=bcol)
        self.lbl_status.configure(text=status)

    def _pet_click(self, *_):
        st = engine.get_pet_state(self.save)
        st["happiness"] = min(100.0, st["happiness"] + 6.0)
        engine.grant_xp(self.save, xp=4, coins=0)
        if self.roamer and self.roamer.winfo_exists():
            self.roamer.trigger_reaction("pet")
        self.refresh_panel()

    def show_shell(self): self.root.deiconify(); self.root.lift()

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

    def toggle_menu(self, tab: str = "games"):
        if self.menu and self.menu.winfo_exists():
            self.menu._on_close()
        else:
            self.menu = MiniMenuWidget(self, initial_tab=tab)

    def refresh_panel(self):
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        st = engine.get_pet_state(self.save)
        self.lbl_name.configure(text=f"{sp['name'].upper()} LV.{st['level']}")
        self.lbl_coin.configure(text=f"{self.save.get('coins', 0)} G")
        self._set_bar(self.bar_h, st["hunger"])
        self._set_bar(self.bar_m, st["happiness"])
        self._set_bar(self.bar_e, st["energy"])

    def _anim_loop(self):
        if not self.root.winfo_exists():
            return
        self.anim_frame = (self.anim_frame + 1) % 4
        spr = engine.render_sprite(
            self.save["active_id"], frame=self.anim_frame, mood=self.live_mood,
            size=88, action=self.live_action, equipped=self.save.get("equipped"),
        )
        self._mini_photo = pil_to_tk(spr)
        self.lbl_sprite.configure(image=self._mini_photo)
        self.root.after(260, self._anim_loop)

    def _periodic_tick(self):
        engine.tick_decay(self.save)
        # Auto-adapt to OS theme / Windows accent changes live!
        if self.save.get("theme", "auto") == "auto":
            new_th = engine.detect_system_theme(force=True)
            if (new_th["bg"], new_th["accent"]) != (self.theme["bg"], self.theme["accent"]):
                self.theme = new_th
                self._apply_theme()
        # AFK session coins (+1 G every 20s = +3 G/min on Windows & Linux)
        self._afk_ticks = getattr(self, "_afk_ticks", 0) + 1
        if self._afk_ticks % 4 == 0:
            engine.grant_afk_coins(3, cooldown_sec=0.0)
            self.save = engine.load_save()
        self.refresh_panel()
        self.root.after(15000, self._periodic_tick)

    def quit_all(self):
        engine.persist_save(self.save)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    PixelTamagotchiApp().run()
