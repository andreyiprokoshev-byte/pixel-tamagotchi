#!/usr/bin/env python3
"""Surface-anchored roaming 32x32 pixel Pokemon on Hyprland with window/widget walking, cursor chase & mood sync."""
import io
import json
import math
import os
import random
import signal
import subprocess
import sys
import time
from pathlib import Path
from PIL import ImageOps

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import engine

RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / f"hyprnest-{os.environ.get('WAYLAND_DISPLAY', 'wayland-1').split('/')[-1]}"
PID_FILE = RUNTIME_DIR / "tamagotchi-roamer.pid"

def build_roamer_css(theme: dict) -> bytes:
    return f"""
window, .pet-root {{
    background-color: rgba(0, 0, 0, 0);
}}
.pet-bubble {{
    background: linear-gradient(135deg, {theme['bg']}, {theme['card']});
    color: #f1f5f9;
    border-radius: 12px;
    border: 1.5px solid {theme['glow']};
    padding: 4px 10px;
    font-family: "JetBrainsMono Nerd Font", "DejaVu Sans", sans-serif;
    font-size: 11px;
    font-weight: 700;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.55);
}}
""".encode("utf-8")


def pil_to_pixbuf(img) -> GdkPixbuf.Pixbuf:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    loader = GdkPixbuf.PixbufLoader.new_with_type("png")
    loader.write(buf.getvalue())
    loader.close()
    return loader.get_pixbuf()


def get_monitor_size() -> tuple[int, int]:
    try:
        mons = json.loads(subprocess.check_output(["hyprctl", "-j", "monitors"], text=True, timeout=0.5))
        for m in mons:
            if m.get("focused"):
                scale = float(m.get("scale") or 1.0)
                return int(m["width"] / scale), int(m["height"] / scale)
        if mons:
            m = mons[0]
            scale = float(m.get("scale") or 1.0)
            return int(m["width"] / scale), int(m["height"] / scale)
    except Exception:
        pass
    return 1344, 840


class HyprlandRoamer(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False)
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_namespace(self, "hyprnest-pet-roamer")
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
        GtkLayerShell.set_exclusive_zone(self, -1)

        self.save = engine.load_save()
        self._theme_id = self.save.get("theme", "emerald")
        self.css_prov = Gtk.CssProvider()
        self.css_prov.load_from_data(build_roamer_css(engine.get_theme(self.save)))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css_prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.get_style_context().add_class("pet-root")

        self.scr_w, self.scr_h = get_monitor_size()
        self.spr_size = 96
        self.win_w = 180
        self.win_h = 132
        self.foot_y_offset = 126  # bottom of sprite feet inside window

        self.surfaces: list[dict] = []
        self.current_surf: dict = {"x": 0, "y": self.scr_h - 6, "w": self.scr_w, "h": 6, "kind": "floor", "label": "Рабочий стол"}
        self.is_fullscreen = False

        # Position in screen coordinates (x = left of window, y = top of window)
        self.x = float(self.scr_w * 0.48)
        self.y = float(self.current_surf["y"] - self.foot_y_offset)
        self.vx = 2.6
        self.vy = 0.0
        self.facing_left = False

        self.state = "walk"  # walk, idle, sleep, chase, peek_left, peek_right, jump, fall, drag, happy, eat
        self.state_until = time.time() + 6.0
        self.frame = 0
        self.tick = 0
        self.bubble_until = 0.0
        self.last_surf_poll = 0.0
        self.last_cmd_ts = time.time()
        self.last_save_reload = 0.0
        self.last_mood_sync = ("", "", "")
        self.chase_cooldown_until = time.time() + random.uniform(22.0, 42.0)

        self.dragging = False
        self.drag_moved = False
        self.drag_start_ptr = (0.0, 0.0)
        self.drag_start_pos = (0.0, 0.0)
        self.last_click_t = 0.0

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.set_halign(Gtk.Align.CENTER)
        self.bubble = Gtk.Label(label="")
        self.bubble.get_style_context().add_class("pet-bubble")
        self.bubble.set_halign(Gtk.Align.CENTER)
        self.bubble.set_no_show_all(True)
        box.pack_start(self.bubble, False, False, 0)

        self.ebox = Gtk.EventBox()
        self.ebox.set_visible_window(False)
        self.img = Gtk.Image()
        self.ebox.add(self.img)
        self.ebox.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.ebox.connect("button-press-event", self._on_press)
        self.ebox.connect("motion-notify-event", self._on_motion)
        self.ebox.connect("button-release-event", self._on_release)
        box.pack_start(self.ebox, False, False, 0)

        self.add(box)
        self.set_size_request(self.win_w, self.win_h)
        self.show_all()

        self._poll_surfaces()
        self._say("Привет! Иду гулять!", 3.2)
        self._apply_pos()
        self._render_frame()
        self._sync_mood(force=True)

        GLib.timeout_add(40, self._step)

    def _say(self, txt: str, dur: float = 3.0):
        self.bubble.set_text(txt)
        self.bubble.show()
        self.bubble_until = time.time() + dur

    def _apply_pos(self):
        ix = max(-24, min(self.scr_w - self.win_w + 24, int(self.x)))
        iy = max(0, min(self.scr_h - self.foot_y_offset + 6, int(self.y)))
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, ix)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, iy)

    def _poll_surfaces(self):
        self.scr_w, self.scr_h = get_monitor_size()
        self.surfaces, self.is_fullscreen = engine.get_desktop_surfaces(self.scr_w, self.scr_h)
        if self.is_fullscreen:
            self.hide()
        else:
            if not self.get_visible():
                self.show()

        # Verify current surface still exists & is visible/walkable on active workspace!
        if self.state in ("walk", "idle", "sleep", "chase") and self.current_surf["kind"] != "floor":
            cx = self.x + self.win_w / 2
            fy = self.y + self.foot_y_offset
            still_valid = None
            for s in self.surfaces:
                if not s.get("walkable", True):
                    continue
                if s["x"] - 12 <= cx <= s["x"] + s["w"] + 12 and abs(s["y"] - fy) <= 18:
                    still_valid = s
                    break
            if still_valid:
                self.current_surf = still_valid
                self.y = float(still_valid["y"] - self.foot_y_offset)
            else:
                self.state = "fall"
                self.vy = 0.0
                self._say("Ой, опора исчезла!", 1.8)

    def _find_landing_surface(self, prev_feet_y: float, new_feet_y: float) -> dict | None:
        cx = self.x + self.win_w / 2
        best = None
        for s in self.surfaces:
            if not s.get("walkable", True):
                continue
            if s["x"] - 10 <= cx <= s["x"] + s["w"] + 10:
                sy = s["y"]
                if prev_feet_y <= sy + 12 and new_feet_y >= sy:
                    if best is None or sy < best["y"]:
                        best = s
        return best

    def _current_mood_and_action(self) -> tuple[str, str, str]:
        st = engine.get_pet_state(self.save)
        surf_lbl = self.current_surf.get("label", "Рабочий стол")
        if self.state == "sleep":
            return "sleep", "idle", f"Спит ({surf_lbl})"
        if self.state == "eat":
            return "eat", "idle", "Вкусно кушает!"
        if self.state == "happy":
            return "happy", "idle", "Счастлив!"
        if self.state == "chase":
            return "excited", "run", "Гонится за курсором!"
        if self.state in ("peek_left", "peek_right"):
            return "idle", "peek", f"Выглядывает из-за {surf_lbl}"
        if self.state in ("drag", "fall"):
            return "shocked", "fall", "В полёте!"
        if self.state == "jump":
            return "excited", "run", f"Прыгает на {surf_lbl}"
        if st["hunger"] < 30:
            return "hungry", "walk" if self.state == "walk" else "idle", "Хочет кушать!"
        if st["happiness"] < 30:
            return "sad", "idle", "Скучает…"
        if self.state == "walk":
            return "idle", "walk", f"Гуляет: {surf_lbl}"
        return "idle", "idle", f"Отдыхает: {surf_lbl}"

    def _sync_mood(self, force: bool = False):
        mood, action, status = self._current_mood_and_action()
        key = (mood, action, status)
        if force or key != self.last_mood_sync:
            self.last_mood_sync = key
            engine.write_live_mood(mood=mood, action=action, status=status, surface=self.current_surf.get("label", ""))

    def _check_incoming_commands(self):
        data = engine.read_live_mood()
        cmd = data.get("command") or ""
        ts = float(data.get("ts") or 0)
        if cmd and ts > self.last_cmd_ts:
            self.last_cmd_ts = ts
            self.save = engine.load_save()
            if cmd == "feed":
                self.state = "eat"
                self.state_until = time.time() + 2.6
                self._say("Ням-ням! Вкусно! 🍓", 2.6)
            elif cmd == "sleep":
                if self.state == "sleep":
                    self.state = "idle"
                    self.state_until = time.time() + 3.0
                    self._say("Проснулся! ☀️", 2.4)
                else:
                    self.state = "sleep"
                    self.state_until = time.time() + 22.0
                    self._say("Zzz… сладко сплю", 3.0)
            elif cmd == "call":
                self.show()
                floor = self.surfaces[-1] if self.surfaces else self.current_surf
                self.current_surf = floor
                self.x = float(self.scr_w * 0.5 - self.win_w / 2)
                self.y = float(floor["y"] - self.foot_y_offset)
                self.state = "happy"
                self.state_until = time.time() + 2.8
                self._say("Бегу к тебе! 🐾", 2.8)
            elif cmd == "pet":
                self.state = "happy"
                self.state_until = time.time() + 2.5
                self._say("Мур-р! ❤", 2.4)
            elif cmd == "switch":
                sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
                self.state = "happy"
                self.state_until = time.time() + 2.8
                self._say(f"Я {sp['name']}! Пошли!", 3.0)
            self._sync_mood(force=True)

    def _render_frame(self):
        mood, action, _ = self._current_mood_and_action()
        sid = self.save["active_id"]
        pil = engine.render_sprite(sid, frame=self.frame, mood=mood, size=self.spr_size, action=action)
        if self.facing_left:
            pil = ImageOps.mirror(pil)
        self.img.set_from_pixbuf(pil_to_pixbuf(pil))

    def _choose_next_behavior(self):
        now = time.time()
        st = engine.get_pet_state(self.save)
        windows = [s for s in self.surfaces if s["kind"] == "window"]
        elevated = [s for s in self.surfaces if s["kind"] in ("window", "widget", "icon") and s.get("walkable", True) and s["y"] >= 108]

        # 1) Peek from side wall of an open window ONLY if there is visible space outside its edge!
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
                self.state_until = now + random.uniform(4.0, 7.5)
                self._say(random.choice(["👀 Выглядываю!", "Что делаешь?", "Тсс… я тут!"]), 2.8)
                self._sync_mood(force=True)
                return
            if side == "peek_right" and wx + ww <= self.scr_w - 55:
                self.current_surf = w
                self.state = "peek_right"
                self.x = float(wx + ww - self.win_w * 0.38)
                self.y = float(max(60, min(self.scr_h - self.win_h - 10, w["y"] + random.randint(40, max(45, min(220, w["h"] - 90))))))
                self.facing_left = True
                self.state_until = now + random.uniform(4.0, 7.5)
                self._say(random.choice(["👀 Привет из-за угла!", "Не мешаю?"]), 2.8)
                self._sync_mood(force=True)
                return

        # 2) Hop onto a nearby window/widget/icon top surface!
        if elevated and random.random() < 0.34:
            target = random.choice(elevated)
            if target is not self.current_surf:
                self.current_surf = target
                # Jump arc onto top edge of that surface!
                tx = target["x"] + random.uniform(10, max(12, target["w"] - self.spr_size))
                self.x = max(0.0, min(self.scr_w - self.win_w, tx - (self.win_w - self.spr_size) / 2))
                self.y = float(target["y"] - self.foot_y_offset - 28)
                self.vy = -4.0
                self.state = "fall"
                self.state_until = now + 5.0
                self._say(f"Запрыгнул на {target['label']}!", 2.5)
                self._sync_mood(force=True)
                return

        # 3) If on an elevated surface, sometimes hop down to explore floor
        if self.current_surf["kind"] != "floor" and random.random() < 0.32:
            self.state = "fall"
            self.vy = -5.5
            self.vx = random.choice([-2.5, 2.5])
            self.x += self.vx * 8
            self._say("Прыг вниз!", 1.8)
            self._sync_mood(force=True)
            return

        # 4) Sleep if tired
        if st["energy"] < 28 and random.random() < 0.55:
            self.state = "sleep"
            self.state_until = now + random.uniform(9.0, 16.0)
            self._say("Zzz…", 2.5)
            self._sync_mood(force=True)
            return

        # 5) Walk along current surface or rest
        if random.random() < 0.72:
            self.state = "walk"
            self.vx = random.choice([-1, 1]) * random.uniform(2.1, 3.5)
            self.facing_left = self.vx < 0
            self.state_until = now + random.uniform(4.5, 9.5)
        else:
            self.state = "idle"
            self.state_until = now + random.uniform(3.0, 6.0)
            if st["hunger"] < 32:
                self._say("Хочу кушать! 🍓", 3.0)
        self._sync_mood(force=True)

    def _maybe_react_to_cursor(self, now: float):
        """Rare, charming reaction when mouse cursor comes close — chases cursor along surface!"""
        if now < self.chase_cooldown_until:
            return
        if self.state not in ("walk", "idle"):
            return
        cpos = engine.get_cursor_pos()
        if not cpos:
            return
        cx, cy = cpos
        px = self.x + self.win_w / 2
        py = self.y + self.foot_y_offset - 40
        dist = math.hypot(cx - px, cy - py)
        if 45 < dist < 195:
            # Rare trigger (18% chance when close), then long cooldown
            if random.random() < 0.18:
                self.state = "chase"
                self.state_until = now + random.uniform(3.0, 4.8)
                self.chase_cooldown_until = now + random.uniform(55.0, 100.0)
                self._say(random.choice(["Поймаю курсор! 🐾", "Эй, стой!", "Куда убегаешь?!"]), 2.8)
                self._sync_mood(force=True)
            else:
                self.chase_cooldown_until = now + random.uniform(12.0, 22.0)

    def _step(self) -> bool:
        now = time.time()
        self.tick += 1

        if now - self.last_surf_poll > 1.2:
            self.last_surf_poll = now
            self._poll_surfaces()

        if self.tick % 6 == 0:
            self._check_incoming_commands()

        if now - self.last_save_reload > 2.0:
            self.last_save_reload = now
            self.save = engine.load_save()
            new_tid = self.save.get("theme", "emerald")
            if new_tid != self._theme_id:
                self._theme_id = new_tid
                self.css_prov.load_from_data(build_roamer_css(engine.get_theme(self.save)))

        if self.tick % 10 == 0:
            self._maybe_react_to_cursor(now)

        # Physics & movement strictly anchored to surfaces!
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
            cpos = engine.get_cursor_pos()
            if cpos:
                target_x = cpos[0] - self.win_w / 2
                dx = target_x - self.x
                if abs(dx) < 28:
                    self.state = "happy"
                    self.state_until = now + 2.2
                    self._say("Поймал стрелку! ★", 2.4)
                    self._sync_mood(force=True)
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
            landed = self._find_landing_surface(prev_fy, new_fy)
            if landed:
                self.current_surf = landed
                self.y = float(landed["y"] - self.foot_y_offset)
                self.vy = 0.0
                self.state = "idle"
                self.state_until = now + 2.0
                self._sync_mood(force=True)
            elif new_fy >= self.scr_h - 4:
                floor = self.surfaces[-1] if self.surfaces else {"x": 0, "y": self.scr_h - 6, "w": self.scr_w, "h": 6, "kind": "floor", "label": "Рабочий стол"}
                self.current_surf = floor
                self.y = float(floor["y"] - self.foot_y_offset)
                self.vy = 0.0
                self.state = "idle"
                self.state_until = now + 2.0
                self._sync_mood(force=True)

        elif self.state in ("peek_left", "peek_right"):
            # If window disappeared, drop with gravity
            if not any(s["kind"] == "window" and abs(s["x"] - self.current_surf["x"]) < 30 for s in self.surfaces):
                self.state = "fall"
                self.vy = 0.0

        if self.state not in ("drag", "fall") and now >= self.state_until:
            self._choose_next_behavior()

        if self.bubble.get_visible() and now >= self.bubble_until:
            self.bubble.hide()

        if self.state == "drag" and self.dragging:
            self._update_drag_from_cursor()

        self._apply_pos()

        anim_div = 3 if self.state == "chase" else 5
        if self.tick % anim_div == 0:
            self.frame = (self.frame + 1) % 4
            self._render_frame()

        return True

    def _update_drag_from_cursor(self):
        cpos = engine.get_cursor_pos()
        if not cpos:
            return
        dx = cpos[0] - self.drag_start_ptr[0]
        dy = cpos[1] - self.drag_start_ptr[1]
        if abs(dx) > 5 or abs(dy) > 5:
            self.drag_moved = True
        self.x = max(-20.0, min(self.scr_w - self.win_w + 20.0, self.drag_start_pos[0] + dx))
        self.y = max(0.0, min(self.scr_h - self.foot_y_offset, self.drag_start_pos[1] + dy))
        self._apply_pos()

    def _on_press(self, _w, ev):
        if ev.button == 3:
            self._show_menu(ev)
            return True
        if ev.button == 1:
            now = time.time()
            if now - self.last_click_t < 0.35:
                subprocess.Popen([sys.executable, str(HERE / "hub.py")], start_new_session=True)
                self.last_click_t = 0.0
                return True
            self.last_click_t = now
            self.dragging = True
            self.drag_moved = False
            cpos = engine.get_cursor_pos()
            self.drag_start_ptr = cpos if cpos else (ev.x_root, ev.y_root)
            self.drag_start_pos = (self.x, self.y)
            self.state = "drag"
            self._say("Держи меня!", 1.8)
            self._sync_mood(force=True)
        return True

    def _on_motion(self, _w, ev):
        if not self.dragging:
            return False
        if not (ev.state & Gdk.ModifierType.BUTTON1_MASK):
            return self._on_release(_w, ev)
        self._update_drag_from_cursor()
        return True

    def _on_release(self, _w, ev):
        if not self.dragging:
            return False
        self.dragging = False
        if not self.drag_moved:
            # Click = pet! (gives happiness & small XP, NO coins — earn coins in mini-games!)
            st = engine.get_pet_state(self.save)
            st["happiness"] = min(100.0, st["happiness"] + 6.0)
            leveled = engine.grant_xp(self.save, xp=4, coins=0)
            self.state = "happy"
            self.state_until = time.time() + 2.4
            if leveled:
                self._say(f"Уровень {st['level']}! ✨", 3.0)
            else:
                self._say(random.choice(["Мур-р! ❤", "Приятно! ✨", "Ещё погладь! ❤"]), 2.2)
            self._sync_mood(force=True)
        else:
            # Drop with real gravity to land on whatever surface is below!
            self.state = "fall"
            self.vy = 0.0
            self._say("Уиии!", 1.4)
            self._sync_mood(force=True)
        return True

    def _show_menu(self, ev):
        menu = Gtk.Menu()
        items = [
            ("🍓 Покормить ягодой", self._quick_feed),
            ("💤 Сон / Проснуться", self._toggle_sleep),
            ("🎮 Центр и Мини-игры", lambda: subprocess.Popen([sys.executable, str(HERE / "hub.py"), "games"], start_new_session=True)),
            ("🥚 Инкубатор яиц", lambda: subprocess.Popen([sys.executable, str(HERE / "hub.py"), "shop"], start_new_session=True)),
            ("📖 Пиксельдекс (108)", lambda: subprocess.Popen([sys.executable, str(HERE / "hub.py"), "dex"], start_new_session=True)),
            ("🕹 Open-Source Полка", lambda: subprocess.Popen([sys.executable, str(HERE / "hub.py"), "shelf"], start_new_session=True)),
            ("❌ Убрать питомца", Gtk.main_quit),
        ]
        for txt, cb in items:
            mi = Gtk.MenuItem(label=txt)
            mi.connect("activate", lambda *_, fn=cb: fn())
            menu.append(mi)
        menu.show_all()
        menu.popup_at_pointer(ev)

    def _quick_feed(self):
        st = engine.get_pet_state(self.save)
        st["hunger"] = min(100.0, st["hunger"] + 18.0)
        st["happiness"] = min(100.0, st["happiness"] + 6.0)
        engine.grant_xp(self.save, xp=4, coins=0)
        self.state = "eat"
        self.state_until = time.time() + 2.5
        self._say("Ням-ням! 🍓", 2.5)
        self._sync_mood(force=True)

    def _toggle_sleep(self):
        if self.state == "sleep":
            self.state = "idle"
            self.state_until = time.time() + 3.0
            self._say("Доброе утро!", 2.5)
        else:
            self.state = "sleep"
            self.state_until = time.time() + 20.0
            st = engine.get_pet_state(self.save)
            st["energy"] = min(100.0, st["energy"] + 25.0)
            engine.persist_save(self.save)
            self._say("Zzz…", 3.0)
        self._sync_mood(force=True)


def main():
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    if PID_FILE.exists():
        try:
            old = int(PID_FILE.read_text().strip())
            if old != os.getpid():
                os.kill(old, signal.SIGTERM)
                time.sleep(0.15)
        except Exception:
            pass
    PID_FILE.write_text(str(os.getpid()))
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    signal.signal(signal.SIGTERM, lambda *_: Gtk.main_quit())
    HyprlandRoamer()
    Gtk.main()


if __name__ == "__main__":
    main()
