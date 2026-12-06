#!/usr/bin/env python3
"""Hyprland-Styled Tamagotchi Hub: Mini-Games, Animated Egg Hatching, 108-Species Pixeldex & Open-Source Shelf."""
import io
import math
import random
import signal
import sys
import time
import webbrowser
from pathlib import Path
from PIL import Image, ImageOps

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import engine
import games_catalog as gcat

def build_hypr_css(th: dict) -> bytes:
    return f"""
window, .hypr-win {{
    background: linear-gradient(145deg, {th['bg']} 0%, {th['card']} 60%, {th['bg']} 100%);
    color: #e2e8f0;
    font-family: "JetBrainsMono Nerd Font", "DejaVu Sans", sans-serif;
}}
.hypr-header {{
    background: {th['card']};
    border-bottom: 1.5px solid {th['border_soft']};
    padding: 10px 16px;
}}
.hypr-title {{
    font-size: 15px;
    font-weight: 800;
    color: #f8fafc;
}}
.hypr-pill {{
    background: {th['elev']};
    border: 1px solid {th['border_soft']};
    border-radius: 999px;
    padding: 4px 12px;
    font-size: 12px;
    font-weight: 700;
    color: {th['pill_fg']};
}}
.hypr-coin-pill {{
    background: rgba(69, 26, 3, 0.72);
    border: 1.5px solid rgba(251, 191, 36, 0.78);
    border-radius: 999px;
    padding: 4px 14px;
    font-size: 13px;
    font-weight: 800;
    color: #fde047;
}}
.hypr-nav-btn {{
    background: {th['card']};
    color: #94a3b8;
    border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 12px;
    padding: 8px 16px;
    font-size: 12px;
    font-weight: 700;
    transition: all 140ms ease;
}}
.hypr-nav-btn:hover {{
    background: {th['elev']};
    color: #f8fafc;
    border-color: {th['glow']};
}}
.hypr-nav-active {{
    background: {th['btn_bg']};
    color: #ffffff;
    border: 1.5px solid {th['accent']};
    box-shadow: 0 0 14px {th['glow_soft']};
}}
.hypr-card {{
    background: {th['card']};
    border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 16px;
    padding: 12px;
}}
.hypr-card-active {{
    background: {th['elev']};
    border: 1.5px solid {th['accent']};
    border-radius: 16px;
    padding: 12px;
}}
.hypr-btn {{
    background: linear-gradient(135deg, {th['accent2']}, {th['accent']});
    color: {th['bg']};
    border: 1px solid {th['glow']};
    border-radius: 10px;
    padding: 7px 14px;
    font-weight: 800;
    font-size: 12px;
}}
.hypr-btn:hover {{
    opacity: 0.92;
}}
.hypr-btn-green {{
    background: linear-gradient(135deg, #059669, #10b981);
    color: #ffffff;
    border: 1px solid rgba(110, 231, 183, 0.55);
    border-radius: 10px;
    padding: 7px 14px;
    font-weight: 700;
    font-size: 12px;
}}
.hypr-btn-green:hover {{
    background: linear-gradient(135deg, #10b981, #34d399);
}}
.hypr-btn-gold {{
    background: linear-gradient(135deg, #d97706, #f59e0b);
    color: #0b0f19;
    border: 1px solid rgba(253, 224, 71, 0.8);
    border-radius: 10px;
    padding: 8px 14px;
    font-weight: 800;
    font-size: 12px;
}}
.hypr-btn-purple {{
    background: linear-gradient(135deg, {th['accent2']}, {th['accent']});
    color: {th['bg']};
    border: 1px solid {th['glow']};
    border-radius: 10px;
    padding: 7px 14px;
    font-weight: 800;
    font-size: 12px;
}}
.hypr-btn-red {{
    background: linear-gradient(135deg, #dc2626, #f43f5e);
    color: #ffffff;
    border: 1px solid rgba(253, 164, 175, 0.5);
    border-radius: 10px;
    padding: 7px 14px;
    font-weight: 700;
    font-size: 12px;
}}
.hypr-btn-subtle {{
    background: {th['elev']};
    color: #cbd5e1;
    border: 1px solid {th['border_soft']};
    border-radius: 10px;
    padding: 6px 12px;
    font-weight: 600;
    font-size: 11px;
}}
.hypr-muted {{
    color: #94a3b8;
    font-size: 11px;
}}
.hypr-log {{
    background: {th['bg']};
    border: 1px solid {th['border_soft']};
    border-radius: 12px;
    padding: 10px 14px;
    font-size: 12px;
    font-weight: 700;
    color: #e2e8f0;
}}
""".encode("utf-8")


def pil_to_pixbuf(img: Image.Image) -> GdkPixbuf.Pixbuf:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    loader = GdkPixbuf.PixbufLoader.new_with_type("png")
    loader.write(buf.getvalue())
    loader.close()
    return loader.get_pixbuf()


class EggHatchDialog(Gtk.Dialog):
    """Full multi-stage animated Egg Hatching modal with rotating aura, cracks, flash & confetti reveal!"""

    def __init__(self, parent: "TamagotchiHub", egg: dict, species: dict, is_new: bool):
        super().__init__(title="Инкубатор — Вылупление!", transient_for=parent, flags=0)
        self.parent_hub = parent
        self.egg = egg
        self.species = species
        self.is_new = is_new
        self.set_default_size(460, 460)
        self.set_resizable(False)
        self.get_style_context().add_class("hypr-win")

        self.step = 0
        self.particles = []
        self.egg_frames = [
            pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=0, wobble=0, size=144)),
            pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=1, wobble=-2, size=144)),
            pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=1, wobble=2, size=144)),
            pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=2, wobble=-3, size=144)),
            pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=2, wobble=3, size=144)),
            pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=3, wobble=0, size=144)),
        ]
        self.pet_pb = [
            pil_to_pixbuf(engine.render_sprite(species["id"], frame=f, mood="happy", size=148, action="idle"))
            for f in range(4)
        ]

        box = self.get_content_area()
        box.set_spacing(10)
        box.set_border_width(14)

        self.da = Gtk.DrawingArea()
        self.da.set_size_request(420, 310)
        self.da.connect("draw", self._on_draw)
        box.pack_start(self.da, True, True, 0)

        self.lbl_status = Gtk.Label(label="Яйцо начинает светиться…")
        self.lbl_status.get_style_context().add_class("hypr-title")
        box.pack_start(self.lbl_status, False, False, 0)

        self.lbl_sub = Gtk.Label(label=egg["name"])
        self.lbl_sub.get_style_context().add_class("hypr-muted")
        box.pack_start(self.lbl_sub, False, False, 0)

        self.btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.btn_row.set_halign(Gtk.Align.CENTER)
        self.btn_equip = Gtk.Button(label="★ Выпустить на рабочий стол!")
        self.btn_equip.get_style_context().add_class("hypr-btn-green")
        self.btn_equip.connect("clicked", self._equip_and_close)
        self.btn_close = Gtk.Button(label="Отлично!")
        self.btn_close.get_style_context().add_class("hypr-btn-subtle")
        self.btn_close.connect("clicked", lambda *_: self.destroy())
        self.btn_row.pack_start(self.btn_equip, False, False, 0)
        self.btn_row.pack_start(self.btn_close, False, False, 0)
        self.btn_row.set_no_show_all(True)
        box.pack_start(self.btn_row, False, False, 4)

        self.show_all()
        self._timer = GLib.timeout_add(45, self._tick)
        self.connect("destroy", self._stop)

    def _stop(self, *_):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = None

    def _equip_and_close(self, *_):
        self.parent_hub.select_pet(self.species["id"])
        self.destroy()

    def _spawn_confetti(self):
        cols = [(0.2, 0.85, 1.0), (0.0, 1.0, 0.6), (1.0, 0.8, 0.2), (0.85, 0.4, 1.0), (1.0, 0.35, 0.55)]
        for _ in range(55):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(2.5, 9.0)
            self.particles.append({
                "x": 210.0,
                "y": 155.0,
                "vx": math.cos(ang) * spd,
                "vy": math.sin(ang) * spd - 2.0,
                "col": random.choice(cols),
                "sz": random.uniform(3.0, 6.5),
                "life": 1.0,
            })

    def _tick(self) -> bool:
        self.step += 1
        if self.step == 18:
            self.lbl_status.set_text("Оно шевелится! Появились трещины…")
        elif self.step == 40:
            self.lbl_status.set_text("Яйцо вот-вот раскроется!!")
        elif self.step == 56:
            self._spawn_confetti()
            rar_name, _ = engine.RARITY_META[self.species["rarity"]]
            tag = "★ НОВЫЙ ВИД!" if self.is_new else "✦ ДУБЛИКАТ (+100 XP + Кэшбэк)"
            self.lbl_status.set_text(f"🎉 Вылупился {self.species['name']}!")
            self.lbl_sub.set_text(f"{rar_name} · {self.species['type']} · {self.species['personality']} · {tag}")
            self.btn_row.show_all()

        for p in self.particles:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vy"] += 0.16
            p["life"] = max(0.0, p["life"] - 0.016)
        self.particles = [p for p in self.particles if p["life"] > 0.02]
        self.da.queue_draw()
        return True

    def _on_draw(self, widget, cr):
        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        cx, cy = w / 2, h / 2

        # Dark radial background
        cr.set_source_rgb(0.05, 0.07, 0.13)
        cr.paint()

        # Rotating Hyprland neon light rays
        rar_name, rar_hex = engine.RARITY_META[self.species["rarity"]]
        r_col = tuple(int(rar_hex.lstrip("#")[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
        angle_off = self.step * 0.05
        cr.save()
        cr.translate(cx, cy)
        for i in range(12):
            a = angle_off + i * (math.tau / 12)
            cr.set_source_rgba(r_col[0], r_col[1], r_col[2], 0.14 if self.step < 56 else 0.28)
            cr.move_to(0, 0)
            cr.arc(0, 0, 210, a, a + 0.22)
            cr.close_path()
            cr.fill()
        cr.restore()

        # Pedestal ring
        cr.set_source_rgba(0.2, 0.8, 1.0, 0.35)
        cr.save()
        cr.translate(cx, cy + 72)
        cr.scale(1.0, 0.32)
        cr.arc(0, 0, 76, 0, math.tau)
        cr.fill()
        cr.restore()

        if self.step < 56:
            # Wobble & crack stages
            if self.step < 18:
                pb = self.egg_frames[0]
                dy = math.sin(self.step * 0.3) * 4
            elif self.step < 38:
                pb = self.egg_frames[1 if (self.step // 3) % 2 == 0 else 2]
                dy = math.sin(self.step * 0.6) * 5
            elif self.step < 50:
                pb = self.egg_frames[3 if (self.step // 2) % 2 == 0 else 4]
                dy = math.sin(self.step * 1.1) * 6
            else:
                pb = self.egg_frames[5]
                dy = 0
            Gdk.cairo_set_source_pixbuf(cr, pb, cx - pb.get_width() / 2, cy - pb.get_height() / 2 + dy)
            cr.paint()

            # Bright white flash right before reveal
            if self.step >= 50:
                alpha = min(1.0, (self.step - 49) / 6.0)
                cr.set_source_rgba(1, 1, 1, alpha)
                cr.paint()
        else:
            # Reveal hatched 32x32 Pokemon jumping!
            pb = self.pet_pb[(self.step // 5) % 4]
            jump_y = -abs(math.sin((self.step - 56) * 0.18)) * 18
            Gdk.cairo_set_source_pixbuf(cr, pb, cx - pb.get_width() / 2, cy - pb.get_height() / 2 + jump_y)
            cr.paint()
            if self.step < 66:
                fade = max(0.0, 1.0 - (self.step - 56) / 10.0)
                cr.set_source_rgba(1, 1, 1, fade)
                cr.paint()

        # Confetti particles
        for p in self.particles:
            cr.set_source_rgba(p["col"][0], p["col"][1], p["col"][2], p["life"])
            cr.rectangle(p["x"], p["y"], p["sz"], p["sz"])
            cr.fill()


class TamagotchiHub(Gtk.Window):
    def __init__(self, initial_tab: str = "games"):
        super().__init__(title="Pixel Tamagotchi · Hyprland Hub")
        self.set_wmclass("hyprnest-tamagotchi-hub", "hyprnest-tamagotchi-hub")
        self.set_default_size(980, 680)
        self.set_position(Gtk.WindowPosition.CENTER)

        self.save = engine.load_save()
        self.css_prov = Gtk.CssProvider()
        self.css_prov.load_from_data(build_hypr_css(engine.get_theme(self.save)))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css_prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.get_style_context().add_class("hypr-win")

        self._game_timer = None
        self._active_key_cb = None

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        # Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hdr.get_style_context().add_class("hypr-header")
        self.lbl_pet = Gtk.Label(label="")
        self.lbl_pet.get_style_context().add_class("hypr-title")
        hdr.pack_start(self.lbl_pet, False, False, 0)

        self.lbl_dex_pill = Gtk.Label(label="")
        self.lbl_dex_pill.get_style_context().add_class("hypr-pill")
        hdr.pack_start(self.lbl_dex_pill, False, False, 4)

        self.theme_btn = Gtk.Button(label=f"🎨 {engine.get_theme(self.save)['name']}")
        self.theme_btn.get_style_context().add_class("hypr-btn-subtle")
        self.theme_btn.set_tooltip_text("Сменить цветовую гамму (синхронизируется с виджетом и питомцем)")
        self.theme_btn.connect("clicked", self._on_cycle_theme)
        hdr.pack_end(self.theme_btn, False, False, 2)

        self.lbl_balls = Gtk.Label(label="")
        self.lbl_balls.get_style_context().add_class("hypr-pill")
        hdr.pack_end(self.lbl_balls, False, False, 2)

        self.lbl_coins = Gtk.Label(label="")
        self.lbl_coins.get_style_context().add_class("hypr-coin-pill")
        hdr.pack_end(self.lbl_coins, False, False, 2)
        root.pack_start(hdr, False, False, 0)

        # Hyprland pill navigation bar
        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        nav.set_border_width(10)
        self.nav_btns = {}
        tabs = [
            ("games", "🎮 Мини-игры (Монеты)"),
            ("shop",  "🥚 Яйца и Магазин"),
            ("dex",   "📖 Пиксельдекс (108)"),
            ("shelf", "🕹 Open-Source Полка"),
        ]
        for key, txt in tabs:
            b = Gtk.Button(label=txt)
            b.get_style_context().add_class("hypr-nav-btn")
            b.connect("clicked", lambda *_, k=key: self.switch_tab(k))
            nav.pack_start(b, True, True, 0)
            self.nav_btns[key] = b
        root.pack_start(nav, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(180)
        root.pack_start(self.stack, True, True, 0)

        self.page_games = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.page_shop = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.page_dex = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.page_shelf = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for p in (self.page_games, self.page_shop, self.page_dex, self.page_shelf):
            p.set_border_width(10)

        self.stack.add_named(self.page_games, "games")
        self.stack.add_named(self.page_shop, "shop")
        self.stack.add_named(self.page_dex, "dex")
        self.stack.add_named(self.page_shelf, "shelf")

        self._build_games_tab()
        self._build_shop_tab()
        self._build_dex_tab()
        self._build_shelf_tab()

        self.connect("key-press-event", self._on_key_press)
        self.connect("destroy", self._on_destroy)

        self.refresh_header()
        self.switch_tab(initial_tab)
        self.show_all()

    def _on_cycle_theme(self, *_):
        th = engine.cycle_theme(self.save)
        self.css_prov.load_from_data(build_hypr_css(th))
        self.theme_btn.set_label(f"🎨 {th['name']}")

    def _on_destroy(self, *_):
        self._stop_game_timer()
        Gtk.main_quit()

    def _stop_game_timer(self):
        if self._game_timer:
            GLib.source_remove(self._game_timer)
            self._game_timer = None
        self._active_key_cb = None

    def _on_key_press(self, _w, ev):
        if self._active_key_cb:
            return bool(self._active_key_cb(ev))
        return False

    def switch_tab(self, key: str):
        if key not in self.nav_btns:
            key = "games"
        self.stack.set_visible_child_name(key)
        for k, b in self.nav_btns.items():
            sc = b.get_style_context()
            if k == key:
                sc.add_class("hypr-nav-active")
            else:
                sc.remove_class("hypr-nav-active")
        if key != "games":
            self._stop_game_timer()

    def refresh_header(self):
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        st = engine.get_pet_state(self.save)
        self.lbl_pet.set_text(f"#{sp['id'] + 1:03d} {sp['name']} ({sp['type']}) · Ур. {st['level']}")
        self.lbl_dex_pill.set_text(f"Пиксельдекс: {len(self.save['unlocked'])}/108")
        self.lbl_balls.set_text(f"🔴 Шары: {self.save.get('pokeballs', 0)}")
        self.lbl_coins.set_text(f"🪙 {self.save.get('coins', 0)}")

    def select_pet(self, sid: int):
        self.save["active_id"] = sid
        engine.get_pet_state(self.save, sid)
        engine.persist_save(self.save)
        engine.write_live_mood("happy", "idle", "Сменил питомца!", command="switch")
        self.refresh_header()
        self._refresh_dex()

    # =========================================================================
    # TAB 1: MINI-GAMES (ONLY WAY TO EARN COINS!)
    # =========================================================================
    def _build_games_tab(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        games = [
            ("⚔ Поке-Баттл (+30–55 🪙)", self._start_battle, "hypr-btn-red"),
            ("🐍 Змеелов (+4 🪙/ягода)", self._start_snake, "hypr-btn-green"),
            ("🍓 Ловец ягод (+3 🪙/ягода)", self._start_catcher, "hypr-btn-gold"),
            ("🏃 Пиксель-Раннер (+5 🪙/барьер)", self._start_dash, "hypr-btn-purple"),
        ]
        for txt, cb, cls in games:
            b = Gtk.Button(label=txt)
            b.get_style_context().add_class(cls)
            b.connect("clicked", lambda *_, fn=cb: fn())
            bar.pack_start(b, True, True, 0)
        self.page_games.pack_start(bar, False, False, 0)

        self.game_stage = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.game_stage.get_style_context().add_class("hypr-card")
        self.page_games.pack_start(self.game_stage, True, True, 0)
        self._start_battle()

    def _clear_stage(self):
        self._stop_game_timer()
        for ch in self.game_stage.get_children():
            self.game_stage.remove(ch)

    def _start_battle(self):
        self._clear_stage()
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        st = engine.get_pet_state(self.save)
        enemy_id = random.randrange(len(engine.CATALOG))
        enemy = engine.CATALOG[enemy_id]
        enemy_lv = max(1, st["level"] + random.randint(0, 2))
        rar_name, _ = engine.RARITY_META[enemy["rarity"]]

        self.btl = {
            "p_sp": sp, "p_hp": 80 + st["level"] * 14, "p_max": 80 + st["level"] * 14,
            "e_sp": enemy, "e_lv": enemy_lv, "e_hp": 85 + enemy_lv * 14, "e_max": 85 + enemy_lv * 14,
            "shield": False, "over": False,
        }

        arena = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        arena.set_halign(Gtk.Align.CENTER)
        arena.set_margin_top(14)

        # Player card
        p_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        p_card.get_style_context().add_class("hypr-card-active")
        p_card.set_size_request(260, 220)
        p_card.pack_start(Gtk.Label(label=f"{sp['name']} · Ур.{st['level']} ({sp['type']})"), False, False, 0)
        self.btl_p_bar = Gtk.ProgressBar()
        self.btl_p_bar.set_show_text(True)
        p_card.pack_start(self.btl_p_bar, False, False, 0)
        p_img = Gtk.Image.new_from_pixbuf(pil_to_pixbuf(engine.render_sprite(sp["id"], frame=0, mood="idle", size=128)))
        p_card.pack_start(p_img, True, True, 0)
        arena.pack_start(p_card, False, False, 0)

        vs = Gtk.Label(label="⚡ VS ⚡")
        vs.get_style_context().add_class("hypr-title")
        arena.pack_start(vs, False, False, 8)

        # Enemy card
        e_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        e_card.get_style_context().add_class("hypr-card")
        e_card.set_size_request(260, 220)
        new_mark = " ★" if enemy_id not in self.save["unlocked"] else ""
        e_card.pack_start(Gtk.Label(label=f"{enemy['name']} [{rar_name}] Ур.{enemy_lv}{new_mark}"), False, False, 0)
        self.btl_e_bar = Gtk.ProgressBar()
        self.btl_e_bar.set_show_text(True)
        e_card.pack_start(self.btl_e_bar, False, False, 0)
        e_img = Gtk.Image.new_from_pixbuf(pil_to_pixbuf(ImageOps.mirror(engine.render_sprite(enemy["id"], frame=1, mood="idle", size=128))))
        e_card.pack_start(e_img, True, True, 0)
        arena.pack_start(e_card, False, False, 0)
        self.game_stage.pack_start(arena, False, False, 6)

        self.btl_log = Gtk.Label(label=f"Дикий {enemy['name']} ({enemy['type']}) вышел на арену! Победи его ради монет или ослабь и поймай шаром.")
        self.btl_log.get_style_context().add_class("hypr-log")
        self.btl_log.set_line_wrap(True)
        self.game_stage.pack_start(self.btl_log, False, False, 8)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btns.set_halign(Gtk.Align.CENTER)
        for txt, act, cls in (
            ("⚡ Удар", "attack", "hypr-btn"),
            (f"🔥 Стихия ({sp['type']})", "elem", "hypr-btn-red"),
            ("🛡 Щит + Хил", "heal", "hypr-btn-green"),
            (f"🔴 Бросить шар ({self.save.get('pokeballs', 0)})", "catch", "hypr-btn-gold"),
            ("🔄 Новый бой", "new", "hypr-btn-subtle"),
        ):
            b = Gtk.Button(label=txt)
            b.get_style_context().add_class(cls)
            b.connect("clicked", lambda *_, a=act: self._battle_turn(a))
            btns.pack_start(b, False, False, 0)
        self.game_stage.pack_start(btns, False, False, 8)
        self._update_battle_bars()
        self.game_stage.show_all()

    def _update_battle_bars(self):
        b = self.btl
        self.btl_p_bar.set_fraction(max(0.0, b["p_hp"] / b["p_max"]))
        self.btl_p_bar.set_text(f"HP {max(0, b['p_hp'])}/{b['p_max']}")
        self.btl_e_bar.set_fraction(max(0.0, b["e_hp"] / b["e_max"]))
        self.btl_e_bar.set_text(f"HP {max(0, b['e_hp'])}/{b['e_max']}")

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
            msg = f"{b['p_sp']['name']} ударил на {dmg} урона!"
        elif act == "elem":
            mult = 1.65 if b["e_sp"]["type"] in engine.STRONG_AGAINST.get(b["p_sp"]["type"], set()) else 0.95
            dmg = int(random.randint(15, 24) * mult)
            b["e_hp"] -= dmg
            msg = f"Стихия {b['p_sp']['type']}: {dmg} урона!" + (" Суперэффективно!" if mult > 1.2 else "")
        elif act == "heal":
            heal = int(b["p_max"] * 0.28)
            b["p_hp"] = min(b["p_max"], b["p_hp"] + heal)
            b["shield"] = True
            msg = f"Щит поднят и восстановлено +{heal} HP!"
        elif act == "catch":
            if self.save.get("pokeballs", 0) <= 0:
                self.btl_log.set_text("Нет Пиксельболов! Купи их во вкладке «🥚 Яйца и Магазин» за 150 🪙.")
                return
            self.save["pokeballs"] -= 1
            hp_ratio = b["e_hp"] / b["e_max"]
            rar_pen = {"common": 0.0, "rare": 0.14, "epic": 0.25, "legendary": 0.36}[b["e_sp"]["rarity"]]
            chance = max(0.08, min(0.85, (1.0 - hp_ratio) * 0.88 - rar_pen))
            if hp_ratio > 0.45:
                chance *= 0.35
            if random.random() < chance:
                b["over"] = True
                eid = b["e_sp"]["id"]
                if eid not in self.save["unlocked"]:
                    self.save["unlocked"].append(eid)
                    engine.get_pet_state(self.save, eid)
                engine.grant_xp(self.save, xp=45, coins=25)
                self.btl_log.set_text(f"🎉 ПОЙМАН! {b['e_sp']['name']} добавлен в твой Пиксельдекс! (+45 XP, +25 🪙)")
                self.refresh_header()
                self._refresh_dex()
                self._update_battle_bars()
                return
            engine.persist_save(self.save)
            self.refresh_header()
            msg = f"{b['e_sp']['name']} вырвался из шара! Ослабь его ниже 30% HP!"

        if b["e_hp"] <= 0:
            b["over"] = True
            bonus = {"common": 30, "rare": 40, "epic": 50, "legendary": 70}[b["e_sp"]["rarity"]]
            self.save["scores"]["arena_wins"] = self.save["scores"].get("arena_wins", 0) + 1
            st = engine.get_pet_state(self.save)
            st["happiness"] = min(100.0, st["happiness"] + 10)
            engine.grant_xp(self.save, xp=35, coins=bonus)
            self.btl_log.set_text(f"🏆 Победа! Получено +{bonus} 🪙 и +35 XP (Побед на арене: {self.save['scores']['arena_wins']})")
            self.refresh_header()
            self._update_battle_bars()
            return

        edmg = random.randint(13, 22)
        if b["shield"]:
            edmg = max(4, edmg // 2)
            b["shield"] = False
        b["p_hp"] -= edmg
        if b["p_hp"] <= 0:
            b["over"] = True
            engine.grant_xp(self.save, xp=8, coins=5)
            self.btl_log.set_text(f"{msg} | Поражение… (+8 XP, +5 🪙 за попытку)")
            self.refresh_header()
        else:
            self.btl_log.set_text(f"{msg}  |  Ответ дикого {b['e_sp']['name']}: -{edmg} HP")
        self._update_battle_bars()

    def _start_snake(self):
        self._clear_stage()
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        lbl = Gtk.Label(label="Счёт: 0 · Управление: Стрелки / WASD")
        lbl.get_style_context().add_class("hypr-title")
        top.pack_start(lbl, False, False, 4)
        rb = Gtk.Button(label="🔄 Заново")
        rb.get_style_context().add_class("hypr-btn-subtle")
        rb.connect("clicked", lambda *_: self._start_snake())
        top.pack_end(rb, False, False, 0)
        self.game_stage.pack_start(top, False, False, 4)

        cols, rows, cell = 32, 20, 20
        da = Gtk.DrawingArea()
        da.set_size_request(cols * cell, rows * cell)
        da.set_halign(Gtk.Align.CENTER)
        self.game_stage.pack_start(da, True, True, 4)

        st = {"snake": [(12, 10), (11, 10), (10, 10)], "dir": (1, 0), "ndir": (1, 0), "food": (22, 10), "score": 0, "alive": True}

        def on_key(ev):
            k = Gdk.keyval_name(ev.keyval).lower()
            dx, dy = st["dir"]
            if k in ("up", "w") and dy != 1:
                st["ndir"] = (0, -1)
            elif k in ("down", "s") and dy != -1:
                st["ndir"] = (0, 1)
            elif k in ("left", "a") and dx != 1:
                st["ndir"] = (-1, 0)
            elif k in ("right", "d") and dx != -1:
                st["ndir"] = (1, 0)
            return True

        self._active_key_cb = on_key

        def draw(_w, cr):
            cr.set_source_rgb(0.04, 0.06, 0.11)
            cr.paint()
            fx, fy = st["food"]
            cr.set_source_rgb(0.98, 0.28, 0.45)
            cr.arc(fx * cell + cell / 2, fy * cell + cell / 2, 7.5, 0, math.tau)
            cr.fill()
            for i, (sx, sy) in enumerate(st["snake"]):
                cr.set_source_rgb(0.2, 0.85, 1.0) if i == 0 else cr.set_source_rgb(0.06, 0.72, 0.52)
                cr.rectangle(sx * cell + 1.5, sy * cell + 1.5, cell - 3, cell - 3)
                cr.fill()

        da.connect("draw", draw)

        def tick():
            if not st["alive"]:
                return False
            st["dir"] = st["ndir"]
            hx, hy = st["snake"][0]
            nx, ny = (hx + st["dir"][0]) % cols, (hy + st["dir"][1]) % rows
            if (nx, ny) in st["snake"]:
                st["alive"] = False
                best = max(st["score"], self.save["scores"].get("snake", 0))
                self.save["scores"]["snake"] = best
                coins = st["score"] * 4
                engine.grant_xp(self.save, xp=max(6, st["score"] * 3), coins=coins)
                self.refresh_header()
                lbl.set_text(f"ФИНИШ! Счёт: {st['score']} (Рекорд: {best}) · Заработано +{coins} 🪙")
                return False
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
            lbl.set_text(f"Счёт: {st['score']} · Награда: +{st['score'] * 4} 🪙 · Рекорд: {max(st['score'], self.save['scores'].get('snake', 0))}")
            da.queue_draw()
            return True

        self._game_timer = GLib.timeout_add(105, tick)
        self.game_stage.show_all()

    def _start_catcher(self):
        self._clear_stage()
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        lbl = Gtk.Label(label="Лови ягоды (+3 🪙) и звёзды (+9 🪙), избегай бомб! (Мышь / ← →)")
        lbl.get_style_context().add_class("hypr-title")
        top.pack_start(lbl, False, False, 4)
        rb = Gtk.Button(label="🔄 Заново")
        rb.get_style_context().add_class("hypr-btn-subtle")
        rb.connect("clicked", lambda *_: self._start_catcher())
        top.pack_end(rb, False, False, 0)
        self.game_stage.pack_start(top, False, False, 4)

        W, H = 680, 390
        da = Gtk.DrawingArea()
        da.set_size_request(W, H)
        da.set_halign(Gtk.Align.CENTER)
        da.add_events(Gdk.EventMask.POINTER_MOTION_MASK)
        self.game_stage.pack_start(da, True, True, 4)

        pet_pb = pil_to_pixbuf(engine.render_sprite(self.save["active_id"], frame=0, mood="happy", size=64, action="run"))
        st = {"px": W / 2, "items": [], "score": 0, "lives": 3, "t": 0, "alive": True}

        da.connect("motion-notify-event", lambda _w, ev: st.__setitem__("px", max(36, min(W - 36, ev.x))))

        def on_key(ev):
            k = Gdk.keyval_name(ev.keyval).lower()
            if k in ("left", "a"):
                st["px"] = max(36, st["px"] - 32)
            elif k in ("right", "d"):
                st["px"] = min(W - 36, st["px"] + 32)
            return True

        self._active_key_cb = on_key

        def draw(_w, cr):
            cr.set_source_rgb(0.05, 0.09, 0.16)
            cr.paint()
            cr.set_source_rgb(0.08, 0.35, 0.25)
            cr.rectangle(0, H - 20, W, 20)
            cr.fill()
            Gdk.cairo_set_source_pixbuf(cr, pet_pb, st["px"] - 32, H - 78)
            cr.paint()
            for it in st["items"]:
                if it["k"] == "bomb":
                    cr.set_source_rgb(0.95, 0.25, 0.3)
                elif it["k"] == "star":
                    cr.set_source_rgb(1.0, 0.85, 0.2)
                else:
                    cr.set_source_rgb(0.98, 0.45, 0.6)
                cr.arc(it["x"], it["y"], 11, 0, math.tau)
                cr.fill()

        da.connect("draw", draw)

        def tick():
            if not st["alive"]:
                return False
            st["t"] += 1
            if st["t"] % 16 == 0:
                r = random.random()
                k = "bomb" if r < 0.26 else ("star" if r > 0.86 else "berry")
                st["items"].append({"x": random.uniform(24, W - 24), "y": -10.0, "vy": random.uniform(4.6, 7.4), "k": k})
            keep = []
            for it in st["items"]:
                it["y"] += it["vy"]
                if abs(it["x"] - st["px"]) < 36 and abs(it["y"] - (H - 48)) < 34:
                    if it["k"] == "bomb":
                        st["lives"] -= 1
                    elif it["k"] == "star":
                        st["score"] += 3
                    else:
                        st["score"] += 1
                    continue
                if it["y"] < H + 15:
                    keep.append(it)
            st["items"] = keep
            if st["lives"] <= 0:
                st["alive"] = False
                best = max(st["score"], self.save["scores"].get("catcher", 0))
                self.save["scores"]["catcher"] = best
                coins = st["score"] * 3
                engine.grant_xp(self.save, xp=max(8, st["score"] * 2), coins=coins)
                self.refresh_header()
                lbl.set_text(f"ФИНИШ! Счёт: {st['score']} (Рекорд: {best}) · Заработано +{coins} 🪙")
                da.queue_draw()
                return False
            lbl.set_text(f"Счёт: {st['score']} (+{st['score'] * 3} 🪙) · Жизни: {'❤' * st['lives']}")
            da.queue_draw()
            return True

        self._game_timer = GLib.timeout_add(28, tick)
        self.game_stage.show_all()

    def _start_dash(self):
        self._clear_stage()
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        lbl = Gtk.Label(label="Прыгай через преграды (+5 🪙 за каждый барьер)! Пробел / Клик — двойной прыжок")
        lbl.get_style_context().add_class("hypr-title")
        top.pack_start(lbl, False, False, 4)
        rb = Gtk.Button(label="🔄 Заново")
        rb.get_style_context().add_class("hypr-btn-subtle")
        rb.connect("clicked", lambda *_: self._start_dash())
        top.pack_end(rb, False, False, 0)
        self.game_stage.pack_start(top, False, False, 4)

        W, H = 680, 380
        ground = H - 56
        da = Gtk.DrawingArea()
        da.set_size_request(W, H)
        da.set_halign(Gtk.Align.CENTER)
        da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.game_stage.pack_start(da, True, True, 4)

        pet_pbs = [pil_to_pixbuf(engine.render_sprite(self.save["active_id"], frame=f, mood="idle", size=60, action="run")) for f in range(4)]
        st = {"py": float(ground), "vy": 0.0, "jumps": 0, "obs": [], "score": 0, "t": 0, "spd": 6.6, "alive": True}

        def do_jump(*_):
            if st["alive"] and st["jumps"] < 2:
                st["vy"] = -13.4
                st["jumps"] += 1

        da.connect("button-press-event", do_jump)
        self._active_key_cb = lambda ev: (do_jump() or True) if Gdk.keyval_name(ev.keyval).lower() in ("space", "up", "w") else False

        def draw(_w, cr):
            cr.set_source_rgb(0.06, 0.06, 0.15)
            cr.paint()
            cr.set_source_rgb(0.18, 0.24, 0.45)
            cr.rectangle(0, ground + 26, W, H - ground)
            cr.fill()
            pb = pet_pbs[(st["t"] // 4) % 4]
            Gdk.cairo_set_source_pixbuf(cr, pb, 72, st["py"] - 34)
            cr.paint()
            cr.set_source_rgb(1.0, 0.45, 0.15)
            for o in st["obs"]:
                cr.rectangle(o["x"] - 12, ground + 26 - o["h"], 24, o["h"])
                cr.fill()

        da.connect("draw", draw)

        def tick():
            if not st["alive"]:
                return False
            st["t"] += 1
            st["spd"] = min(12.0, 6.6 + st["t"] * 0.0045)
            st["vy"] += 0.88
            st["py"] += st["vy"]
            if st["py"] >= ground:
                st["py"] = float(ground)
                st["vy"] = 0.0
                st["jumps"] = 0
            if st["t"] % max(26, int(50 - st["spd"] * 2)) == 0:
                st["obs"].append({"x": float(W + 20), "h": random.choice([30, 42, 52])})
            keep = []
            hit = False
            for o in st["obs"]:
                o["x"] -= st["spd"]
                if abs(o["x"] - 102) < 22 and st["py"] > ground - o["h"] - 4:
                    hit = True
                if o["x"] > -30:
                    keep.append(o)
                else:
                    st["score"] += 1
            st["obs"] = keep
            if hit:
                st["alive"] = False
                best = max(st["score"], self.save["scores"].get("dash", 0))
                self.save["scores"]["dash"] = best
                coins = st["score"] * 5
                engine.grant_xp(self.save, xp=max(8, st["score"] * 3), coins=coins)
                self.refresh_header()
                lbl.set_text(f"БУМ! Барьеры: {st['score']} (Рекорд: {best}) · Заработано +{coins} 🪙")
                da.queue_draw()
                return False
            lbl.set_text(f"Барьеры: {st['score']} (+{st['score'] * 5} 🪙) · Рекорд: {max(st['score'], self.save['scores'].get('dash', 0))}")
            da.queue_draw()
            return True

        self._game_timer = GLib.timeout_add(26, tick)
        self.game_stage.show_all()

    # =========================================================================
    # TAB 2: EGG INCUBATOR & SHOP (HARD ECONOMY!)
    # =========================================================================
    def _build_shop_tab(self):
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.shop_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sc.add(self.shop_box)
        self.page_shop.pack_start(sc, True, True, 0)
        self._refresh_shop()

    def _refresh_shop(self):
        for ch in self.shop_box.get_children():
            self.shop_box.remove(ch)

        # Section 1: EGG INCUBATOR!
        h1 = Gtk.Label(label="🥚 Инкубатор яиц (добывай монеты в мини-играх — получай редких питомцев с анимацией!)")
        h1.get_style_context().add_class("hypr-title")
        h1.set_halign(Gtk.Align.START)
        self.shop_box.pack_start(h1, False, False, 0)

        egg_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        for egg in engine.EGG_CATALOG:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            card.get_style_context().add_class("hypr-card-active")
            pb = pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=0, size=88))
            card.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 4)
            t = Gtk.Label(label=f"{egg['icon']} {egg['name']}")
            t.get_style_context().add_class("hypr-title")
            card.pack_start(t, False, False, 0)
            d = Gtk.Label(label=egg["desc"])
            d.get_style_context().add_class("hypr-muted")
            d.set_line_wrap(True)
            card.pack_start(d, False, False, 0)

            b = Gtk.Button(label=f"Купить и вылупить ({egg['cost']} 🪙)")
            b.get_style_context().add_class("hypr-btn-gold")
            b.connect("clicked", lambda *_, eg=egg: self._buy_egg(eg))
            card.pack_start(b, False, False, 4)
            egg_row.pack_start(card, True, True, 0)
        self.shop_box.pack_start(egg_row, False, False, 0)

        # Pokeball card
        pb_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        pb_card.get_style_context().add_class("hypr-card")
        pb_lbl = Gtk.Label(label=f"🔴 Пиксельбол — нужен для поимки диких покемонов в Поке-Баттле (у тебя: {self.save.get('pokeballs', 0)})")
        pb_lbl.set_halign(Gtk.Align.START)
        pb_card.pack_start(pb_lbl, True, True, 4)
        pb_btn = Gtk.Button(label=f"Купить Пиксельбол ({engine.POKEBALL_COST} 🪙)")
        pb_btn.get_style_context().add_class("hypr-btn-red")
        pb_btn.connect("clicked", self._buy_pokeball)
        pb_card.pack_end(pb_btn, False, False, 0)
        self.shop_box.pack_start(pb_card, False, False, 0)

        # Section 2: Food
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        h2 = Gtk.Label(label=f"🍓 Корм и лакомства (любимое у {sp['name']}: ★ {sp['fav_food']})")
        h2.get_style_context().add_class("hypr-title")
        h2.set_halign(Gtk.Align.START)
        self.shop_box.pack_start(h2, False, False, 4)

        fgrid = Gtk.Grid(column_spacing=10, row_spacing=10)
        fgrid.set_column_homogeneous(True)
        inv = self.save.setdefault("inventory", {})
        for idx, food in enumerate(engine.FOOD_CATALOG):
            c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            c.get_style_context().add_class("hypr-card")
            c.pack_start(Gtk.Label(label=f"{food['icon']} {food['name']}", xalign=0), False, False, 0)
            dl = Gtk.Label(label=f"Сытость +{food['hunger']} · Радость +{food['happy']} · Энергия +{food['energy']} · XP +{food['xp']}", xalign=0)
            dl.get_style_context().add_class("hypr-muted")
            c.pack_start(dl, False, False, 0)
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            cnt = inv.get(food["id"], 0)
            row.pack_start(Gtk.Label(label="Бесплатно" if food["cost"] == 0 else f"В рюкзаке: {cnt}", xalign=0), True, True, 0)
            if food["cost"] > 0:
                bb = Gtk.Button(label=f"Купить {food['cost']} 🪙")
                bb.get_style_context().add_class("hypr-btn")
                bb.connect("clicked", lambda *_, f=food: self._buy_food(f))
                row.pack_end(bb, False, False, 0)
            eb = Gtk.Button(label="Покормить")
            eb.get_style_context().add_class("hypr-btn-green")
            eb.connect("clicked", lambda *_, f=food: self._eat_food(f))
            row.pack_end(eb, False, False, 0)
            c.pack_start(row, False, False, 0)
            fgrid.attach(c, idx % 2, idx // 2, 1, 1)
        self.shop_box.pack_start(fgrid, False, False, 0)
        self.shop_box.show_all()

    def _buy_egg(self, egg: dict):
        coins = self.save.get("coins", 0)
        if coins < egg["cost"]:
            dlg = Gtk.MessageDialog(transient_for=self, flags=0, message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.OK, text="Недостаточно монет!")
            dlg.format_secondary_text(f"Нужно {egg['cost']} 🪙, а у тебя {coins} 🪙.\nЗарабатывай монеты в мини-играх!")
            dlg.run()
            dlg.destroy()
            return
        self.save["coins"] -= egg["cost"]
        sp, is_new = engine.roll_egg_species(self.save, egg["id"])
        self.refresh_header()
        self._refresh_dex()
        self._refresh_shop()
        EggHatchDialog(self, egg, sp, is_new).run()

    def _buy_pokeball(self, *_):
        if self.save.get("coins", 0) < engine.POKEBALL_COST:
            return
        self.save["coins"] -= engine.POKEBALL_COST
        self.save["pokeballs"] = self.save.get("pokeballs", 0) + 1
        engine.persist_save(self.save)
        self.refresh_header()
        self._refresh_shop()

    def _buy_food(self, food: dict):
        if self.save.get("coins", 0) < food["cost"]:
            return
        self.save["coins"] -= food["cost"]
        inv = self.save.setdefault("inventory", {})
        inv[food["id"]] = inv.get(food["id"], 0) + 1
        engine.persist_save(self.save)
        self.refresh_header()
        self._refresh_shop()

    def _eat_food(self, food: dict):
        inv = self.save.setdefault("inventory", {})
        if food["cost"] > 0:
            if inv.get(food["id"], 0) <= 0:
                return
            inv[food["id"]] -= 1
        st = engine.get_pet_state(self.save)
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        bonus = 1.5 if food["name"].lower() in sp["fav_food"].lower() else 1.0
        st["hunger"] = min(100.0, st["hunger"] + food["hunger"])
        st["happiness"] = min(100.0, st["happiness"] + food["happy"] * bonus)
        st["energy"] = min(100.0, st["energy"] + food["energy"])
        engine.grant_xp(self.save, xp=food["xp"], coins=0)
        engine.write_live_mood("eat", "idle", "Вкусно кушает!", command="feed")
        self.refresh_header()
        self._refresh_shop()

    # =========================================================================
    # TAB 3: 108-SPECIES PIXELDEX
    # =========================================================================
    def _build_dex_tab(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.dex_combo = Gtk.ComboBoxText()
        self.dex_combo.append_text("Все стихии")
        for t in engine.TYPES:
            self.dex_combo.append_text(t[0])
        self.dex_combo.set_active(0)
        self.dex_combo.connect("changed", lambda *_: self._refresh_dex())
        bar.pack_start(self.dex_combo, False, False, 0)

        hint = Gtk.Label(label="Открывай новые виды через 🥚 Яйца или ловя диких в ⚔ Поке-Баттле!")
        hint.get_style_context().add_class("hypr-muted")
        bar.pack_end(hint, False, False, 6)
        self.page_dex.pack_start(bar, False, False, 0)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.dex_flow = Gtk.FlowBox()
        self.dex_flow.set_max_children_per_line(5)
        self.dex_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.dex_flow.set_row_spacing(10)
        self.dex_flow.set_column_spacing(10)
        sc.add(self.dex_flow)
        self.page_dex.pack_start(sc, True, True, 0)
        self._refresh_dex()

    def _refresh_dex(self):
        for ch in self.dex_flow.get_children():
            self.dex_flow.remove(ch)
        flt = self.dex_combo.get_active_text() or "Все стихии"
        unlocked = set(self.save["unlocked"])
        active = self.save["active_id"]

        for sp in engine.CATALOG:
            if flt != "Все стихии" and sp["type"] != flt:
                continue
            sid = sp["id"]
            is_open = sid in unlocked
            rar_name, _ = engine.RARITY_META[sp["rarity"]]

            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            card.set_size_request(168, 178)
            card.get_style_context().add_class("hypr-card-active" if sid == active else "hypr-card")

            spr = engine.render_sprite(sid, frame=0, mood="idle", size=72)
            if not is_open:
                alpha = spr.getchannel("A")
                sil = Image.new("RGBA", spr.size, (26, 34, 52, 255))
                sil.putalpha(alpha)
                spr = sil
            card.pack_start(Gtk.Image.new_from_pixbuf(pil_to_pixbuf(spr)), False, False, 2)
            card.pack_start(Gtk.Label(label=f"#{sid + 1:03d} {sp['name']}" if is_open else f"#{sid + 1:03d} ???"), False, False, 0)
            sub = Gtk.Label(label=f"{sp['type']} · {rar_name}")
            sub.get_style_context().add_class("hypr-muted")
            card.pack_start(sub, False, False, 0)

            if is_open:
                btn = Gtk.Button(label="★ Активен" if sid == active else "Выбрать")
                btn.get_style_context().add_class("hypr-btn-green" if sid == active else "hypr-btn")
                btn.connect("clicked", lambda *_, s=sid: self.select_pet(s))
                card.pack_start(btn, False, False, 2)
            self.dex_flow.add(card)
        self.dex_flow.show_all()

    # =========================================================================
    # TAB 4: OPEN-SOURCE POKEMON GAMES SHELF (REALISTIC COVERS!)
    # =========================================================================
    def _build_shelf_tab(self):
        self.shelf_status = Gtk.Label(label="8 лучших бесплатных open-source игр про Покемонов · Мгновенный запуск с настроенным управлением и автосейвами")
        self.shelf_status.get_style_context().add_class("hypr-log")
        self.shelf_status.set_halign(Gtk.Align.FILL)
        self.page_shelf.pack_start(self.shelf_status, False, False, 4)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        flow = Gtk.FlowBox()
        flow.set_max_children_per_line(4)
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_row_spacing(14)
        flow.set_column_spacing(14)

        for g in gcat.GAMES:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            card.set_size_request(216, 366)
            card.get_style_context().add_class("hypr-card")

            cov = gcat.get_cover_card(g, width=192, height=256)
            card.pack_start(Gtk.Image.new_from_pixbuf(pil_to_pixbuf(cov)), False, False, 0)

            desc = Gtk.Label(label=g["desc"])
            desc.get_style_context().add_class("hypr-muted")
            desc.set_line_wrap(True)
            desc.set_max_width_chars(28)
            card.pack_start(desc, True, True, 0)

            brow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            local = gcat.find_local_binary(g) if g["mode"] == "desktop" else None
            play_txt = "▶ Играть" if (g["mode"] == "instant" or local) else "⬇ Скачать"
            pbtn = Gtk.Button(label=play_txt)
            pbtn.get_style_context().add_class("hypr-btn-green" if (g["mode"] == "instant" or local) else "hypr-btn")
            pbtn.connect("clicked", lambda *_, gm=g: self._launch_os_game(gm))
            brow.pack_start(pbtn, True, True, 0)

            gbtn = Gtk.Button(label="GitHub")
            gbtn.get_style_context().add_class("hypr-btn-subtle")
            gbtn.connect("clicked", lambda *_, url=g["repo_url"]: webbrowser.open(url))
            brow.pack_end(gbtn, False, False, 0)
            card.pack_start(brow, False, False, 2)
            flow.add(card)

        sc.add(flow)
        self.page_shelf.pack_start(sc, True, True, 0)
        self.page_shelf.show_all()

    def _launch_os_game(self, game: dict):
        msg = gcat.launch_game(game)
        self.shelf_status.set_text(f"🎮 {msg}  ({game['controls']})")


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    tab = sys.argv[1] if len(sys.argv) > 1 else "games"
    TamagotchiHub(initial_tab=tab)
    Gtk.main()


if __name__ == "__main__":
    main()
