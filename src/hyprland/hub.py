#!/usr/bin/env python3
"""Minimalist closable desktop mini-widget for Tamagotchi (Coin Mini-Games, Shop & Egg Hatching, 108-Dex)."""
import io
import json
import math
import os
import random
import signal
import socket
import sys
import time
from pathlib import Path
from PIL import Image, ImageOps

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
PID_FILE = RUNTIME_DIR / "tamagotchi-menu.pid"


def pil_to_pixbuf(img: Image.Image) -> GdkPixbuf.Pixbuf:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    loader = GdkPixbuf.PixbufLoader.new_with_type("png")
    loader.write(buf.getvalue())
    loader.close()
    return loader.get_pixbuf()


def hypr_monitor_size() -> tuple[int, int]:
    rt = os.environ.get("XDG_RUNTIME_DIR")
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if rt and sig:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(0.1)
                s.connect(f"{rt}/hypr/{sig}/.socket.sock")
                s.sendall(b"j/monitors")
                chunks = []
                while True:
                    d = s.recv(4096)
                    if not d:
                        break
                    chunks.append(d)
            mons = json.loads(b"".join(chunks).decode("utf-8", errors="ignore"))
            m = next((x for x in mons if x.get("focused")), mons[0] if mons else None)
            if m:
                sc = float(m.get("scale") or 1.0)
                return int(m["width"] / sc), int(m["height"] / sc)
        except Exception:
            pass
    return 1344, 840


def build_css(th: dict) -> bytes:
    return f"""
window, .mini-root {{
    background-color: transparent;
    font-family: "JetBrainsMono Nerd Font", "DejaVu Sans Mono", monospace;
    color: {th['pill_fg']};
}}
.mini-shell {{
    background-color: {th['bg']};
    border: 1.5px solid {th['glow']};
    border-radius: 18px;
    padding: 10px 12px 12px 12px;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.55);
}}
.mini-hdr {{
    padding-bottom: 6px;
    border-bottom: 1px solid {th['border_soft']};
}}
.mini-title {{
    color: {th['accent']};
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 1px;
}}
.mini-coin {{
    color: #dbbc7f;
    font-size: 11px;
    font-weight: 800;
    padding: 2px 8px;
    border-radius: 999px;
    background: rgba(219, 188, 127, 0.12);
    border: 1px solid rgba(219, 188, 127, 0.38);
}}
.mini-close {{
    background: transparent;
    color: #9da9a0;
    border: 1px solid transparent;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 700;
    min-width: 24px;
    min-height: 24px;
    padding: 0px 4px;
}}
.mini-close:hover {{
    color: #e67e80;
    border-color: rgba(230, 126, 128, 0.45);
    background: rgba(230, 126, 128, 0.12);
}}
.mini-tab {{
    background: {th['card']};
    color: #859289;
    border: 1px solid {th['border_soft']};
    border-radius: 9px;
    padding: 5px 10px;
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.6px;
}}
.mini-tab:hover {{
    color: {th['pill_fg']};
    background: {th['elev']};
}}
.mini-tab-on {{
    background: {th['btn_bg']};
    color: {th['accent']};
    border-color: {th['accent']};
}}
.mini-subbtn {{
    background: {th['card']};
    color: #9da9a0;
    border: 1px solid {th['border_soft']};
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 10px;
    font-weight: 700;
}}
.mini-subbtn:hover {{
    color: {th['bg']};
    background: {th['accent']};
    border-color: {th['accent']};
}}
.mini-subbtn-on {{
    background: {th['accent']};
    color: {th['bg']};
    border-color: {th['accent']};
}}
.mini-card {{
    background: {th['card']};
    border: 1px solid {th['border_soft']};
    border-radius: 12px;
    padding: 8px;
}}
.mini-card-on {{
    background: {th['elev']};
    border: 1.5px solid {th['accent']};
    border-radius: 12px;
    padding: 8px;
}}
.mini-btn {{
    background: {th['elev']};
    color: {th['pill_fg']};
    border: 1px solid {th['border_soft']};
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 10px;
    font-weight: 700;
}}
.mini-btn:hover {{
    background: {th['accent']};
    color: {th['bg']};
    border-color: {th['accent']};
}}
.mini-btn-accent {{
    background: {th['btn_bg']};
    color: {th['accent']};
    border: 1px solid {th['accent']};
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 10px;
    font-weight: 800;
}}
.mini-btn-accent:hover {{
    background: {th['accent']};
    color: {th['bg']};
}}
.mini-btn-gold {{
    background: rgba(219, 188, 127, 0.16);
    color: #dbbc7f;
    border: 1px solid rgba(219, 188, 127, 0.65);
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 10px;
    font-weight: 800;
}}
.mini-btn-gold:hover {{
    background: #dbbc7f;
    color: {th['bg']};
}}
.mini-muted {{
    color: #859289;
    font-size: 9.5px;
}}
.mini-log {{
    background: {th.get('lcd', '#171c1f')};
    border: 1px solid {th['border_soft']};
    border-radius: 9px;
    padding: 6px 10px;
    color: {th['pill_fg']};
    font-size: 10px;
    font-weight: 600;
}}
progressbar trough {{
    min-height: 5px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.08);
}}
progressbar progress {{
    border-radius: 999px;
    background: {th['accent']};
}}
""".encode("utf-8")


class MiniTamagotchiMenu(Gtk.Window):
    """Compact closable desktop mini-widget positioned right beside the Tamagotchi."""

    def __init__(self, initial_tab: str = "games", anchor_x: int | None = None, anchor_y: int | None = None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False)
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_namespace(self, "hyprnest-widget")
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_exclusive_zone(self, 0)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)

        self.save = engine.load_save()
        self.win_w = 446
        self.win_h = 468
        self.scr_w, self.scr_h = hypr_monitor_size()

        # Position cleanly beside the Tamagotchi (left side if room, otherwise right/center)
        if anchor_x is not None and anchor_y is not None:
            if anchor_x >= self.win_w + 18:
                self.pos_x = anchor_x - self.win_w - 14
            else:
                self.pos_x = min(self.scr_w - self.win_w - 12, anchor_x + 252)
            self.pos_y = max(12, min(self.scr_h - self.win_h - 68, anchor_y))
        else:
            self.pos_x = max(12, (self.scr_w - self.win_w) // 2)
            self.pos_y = max(18, (self.scr_h - self.win_h) // 2 - 20)

        self._apply_pos()

        self.css_prov = Gtk.CssProvider()
        self.css_prov.load_from_data(build_css(engine.get_theme(self.save)))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css_prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.get_style_context().add_class("mini-root")

        self._game_timer = None
        self._hatch_timer = None
        self._active_key_cb = None
        self._dragging = False
        self._drag_off = (0, 0)
        self._drag_timer = None

        shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        shell.get_style_context().add_class("mini-shell")
        shell.set_size_request(self.win_w, self.win_h)
        self.add(shell)

        # Draggable minimalist header with crisp × close button
        hdr_ev = Gtk.EventBox()
        hdr_ev.set_visible_window(False)
        hdr_ev.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        hdr_ev.connect("button-press-event", self._on_drag_start)
        hdr_ev.connect("motion-notify-event", self._on_drag_move)
        hdr_ev.connect("button-release-event", self._on_drag_end)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        hdr.get_style_context().add_class("mini-hdr")
        self.lbl_title = Gtk.Label(label="", xalign=0)
        self.lbl_title.get_style_context().add_class("mini-title")
        hdr.pack_start(self.lbl_title, True, True, 0)

        self.lbl_coins = Gtk.Label(label="0 G")
        self.lbl_coins.get_style_context().add_class("mini-coin")
        hdr.pack_end(self.lbl_coins, False, False, 2)

        btn_close = Gtk.Button(label="×")
        btn_close.get_style_context().add_class("mini-close")
        btn_close.set_tooltip_text("Закрыть (Esc)")
        btn_close.connect("clicked", lambda *_: self._close())
        hdr.pack_end(btn_close, False, False, 0)

        hdr_ev.add(hdr)
        shell.pack_start(hdr_ev, False, False, 0)

        # Minimalist 3-tab bar (NO emojis, NO fan games!)
        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        nav.set_homogeneous(True)
        self.nav_btns = {}
        for key, label in (("games", "ИГРЫ"), ("shop", "МАГАЗИН"), ("dex", "ДЕКС")):
            b = Gtk.Button(label=label)
            b.get_style_context().add_class("mini-tab")
            b.connect("clicked", lambda *_, k=key: self.switch_tab(k))
            nav.pack_start(b, True, True, 0)
            self.nav_btns[key] = b
        shell.pack_start(nav, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(120)
        shell.pack_start(self.stack, True, True, 0)

        self.page_games = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.page_shop = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.page_dex = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.page_hatch = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        self.stack.add_named(self.page_games, "games")
        self.stack.add_named(self.page_shop, "shop")
        self.stack.add_named(self.page_dex, "dex")
        self.stack.add_named(self.page_hatch, "hatch")

        self._build_games_tab()
        self._build_shop_tab()
        self._build_dex_tab()

        self.connect("key-press-event", self._on_key)
        self.connect("destroy", self._on_destroy)

        self.refresh_header()
        self.switch_tab(initial_tab if initial_tab in ("games", "shop", "dex") else "games")
        self.show_all()

    def _apply_pos(self):
        self.pos_x = max(8, min(max(8, self.scr_w - self.win_w - 8), int(self.pos_x)))
        self.pos_y = max(8, min(max(8, self.scr_h - self.win_h - 62), int(self.pos_y)))
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, self.pos_x)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, self.pos_y)

    def _on_drag_start(self, _w, ev):
        if ev.button != 1:
            return False
        self._dragging = True
        cpos = engine.get_cursor_pos()
        if cpos:
            self._drag_off = (cpos[0] - self.pos_x, cpos[1] - self.pos_y)
        if self._drag_timer is None:
            self._drag_timer = GLib.timeout_add(16, self._drag_poll)
        return True

    def _drag_poll(self):
        if not self._dragging:
            self._drag_timer = None
            return False
        cpos = engine.get_cursor_pos()
        if cpos:
            self.pos_x = cpos[0] - self._drag_off[0]
            self.pos_y = cpos[1] - self._drag_off[1]
            self._apply_pos()
        return True

    def _on_drag_move(self, _w, ev):
        if not self._dragging:
            return False
        if not (ev.state & Gdk.ModifierType.BUTTON1_MASK):
            return self._on_drag_end(_w, ev)
        self._drag_poll()
        return True

    def _on_drag_end(self, _w, _ev):
        self._dragging = False
        if self._drag_timer:
            GLib.source_remove(self._drag_timer)
            self._drag_timer = None
        return True

    def _close(self):
        self.destroy()

    def _on_destroy(self, *_):
        self._stop_timers()
        try:
            if PID_FILE.exists() and int(PID_FILE.read_text().strip()) == os.getpid():
                PID_FILE.unlink()
        except Exception:
            pass
        Gtk.main_quit()

    def _stop_timers(self):
        if self._game_timer:
            GLib.source_remove(self._game_timer)
            self._game_timer = None
        if self._hatch_timer:
            GLib.source_remove(self._hatch_timer)
            self._hatch_timer = None
        if self._drag_timer:
            GLib.source_remove(self._drag_timer)
            self._drag_timer = None
        self._active_key_cb = None

    def _on_key(self, _w, ev):
        k = (Gdk.keyval_name(ev.keyval) or "").lower()
        if k == "escape":
            self._close()
            return True
        if self._active_key_cb:
            return bool(self._active_key_cb(ev))
        return False

    def switch_tab(self, key: str):
        if self._hatch_timer:
            GLib.source_remove(self._hatch_timer)
            self._hatch_timer = None
        self.stack.set_visible_child_name(key)
        for k, b in self.nav_btns.items():
            sc = b.get_style_context()
            if k == key:
                sc.add_class("mini-tab-on")
            else:
                sc.remove_class("mini-tab-on")
        if key != "games":
            if self._game_timer:
                GLib.source_remove(self._game_timer)
                self._game_timer = None
            self._active_key_cb = None
        if key == "shop":
            self._refresh_shop()
        elif key == "dex":
            self._refresh_dex()

    def refresh_header(self):
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        st = engine.get_pet_state(self.save)
        self.lbl_title.set_text(f"{sp['name'].upper()}  LV.{st['level']}  ·  {len(self.save['unlocked'])}/108")
        self.lbl_coins.set_text(f"{self.save.get('coins', 0)} G")

    def select_pet(self, sid: int):
        self.save["active_id"] = sid
        engine.get_pet_state(self.save, sid)
        engine.persist_save(self.save)
        engine.write_live_mood("happy", "idle", "готов к прогулке", command="switch")
        self.refresh_header()
        self._refresh_dex()

    # =========================================================================
    # TAB 1: 4 COIN-EARNING MINI-GAMES (COMPACT MINIMALIST STAGE)
    # =========================================================================
    def _build_games_tab(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        bar.set_homogeneous(True)
        self.game_btns = {}
        for key, label, fn in (
            ("battle", "АРЕНА", self._start_battle),
            ("snake",  "ЗМЕЙКА", self._start_snake),
            ("catch",  "ЛОВЕЦ", self._start_catcher),
            ("dash",   "РАННЕР", self._start_dash),
        ):
            b = Gtk.Button(label=label)
            b.get_style_context().add_class("mini-subbtn")
            b.connect("clicked", lambda *_, k=key, f=fn: self._select_game(k, f))
            bar.pack_start(b, True, True, 0)
            self.game_btns[key] = b
        self.page_games.pack_start(bar, False, False, 0)

        self.game_stage = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.game_stage.get_style_context().add_class("mini-card")
        self.page_games.pack_start(self.game_stage, True, True, 0)
        self._select_game("battle", self._start_battle)

    def _select_game(self, key: str, fn):
        for k, b in self.game_btns.items():
            sc = b.get_style_context()
            if k == key:
                sc.add_class("mini-subbtn-on")
            else:
                sc.remove_class("mini-subbtn-on")
        fn()

    def _clear_stage(self):
        if self._game_timer:
            GLib.source_remove(self._game_timer)
            self._game_timer = None
        self._active_key_cb = None
        for ch in self.game_stage.get_children():
            self.game_stage.remove(ch)

    def _start_battle(self):
        self._clear_stage()
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        st = engine.get_pet_state(self.save)
        eid = random.randrange(len(engine.CATALOG))
        enemy = engine.CATALOG[eid]
        elv = max(1, st["level"] + random.randint(0, 2))
        rar_name, _ = engine.RARITY_META[enemy["rarity"]]

        self.btl = {
            "p_sp": sp, "p_hp": 80 + st["level"] * 14, "p_max": 80 + st["level"] * 14,
            "e_sp": enemy, "e_lv": elv, "e_hp": 85 + elv * 14, "e_max": 85 + elv * 14,
            "shield": False, "over": False,
        }

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.set_homogeneous(True)

        pbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        pbox.pack_start(Gtk.Label(label=f"{sp['name']}  LV.{st['level']}"), False, False, 0)
        self.btl_p_bar = Gtk.ProgressBar()
        pbox.pack_start(self.btl_p_bar, False, False, 0)
        pbox.pack_start(Gtk.Image.new_from_pixbuf(pil_to_pixbuf(engine.render_sprite(sp["id"], frame=0, mood="idle", size=92))), True, True, 0)
        row.pack_start(pbox, True, True, 0)

        ebox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        ebox.pack_start(Gtk.Label(label=f"{enemy['name']}  LV.{elv}"), False, False, 0)
        self.btl_e_bar = Gtk.ProgressBar()
        ebox.pack_start(self.btl_e_bar, False, False, 0)
        ebox.pack_start(Gtk.Image.new_from_pixbuf(pil_to_pixbuf(ImageOps.mirror(engine.render_sprite(enemy["id"], frame=1, mood="idle", size=92)))), True, True, 0)
        row.pack_start(ebox, True, True, 0)
        self.game_stage.pack_start(row, True, True, 4)

        self.btl_log = Gtk.Label(label=f"Противник: {enemy['name']} ({enemy['type']}, {rar_name}). Победа: +30..70 G")
        self.btl_log.get_style_context().add_class("mini-log")
        self.btl_log.set_line_wrap(True)
        self.btl_log.set_max_width_chars(46)
        self.game_stage.pack_start(self.btl_log, False, False, 2)

        grid = Gtk.Grid(column_spacing=5, row_spacing=5)
        grid.set_column_homogeneous(True)
        acts = [
            ("Удар", "attack", "mini-btn"),
            (f"Стихия ({sp['type']})", "elem", "mini-btn-accent"),
            ("Щит + Хил", "heal", "mini-btn"),
            (f"Поймать ({self.save.get('pokeballs', 0)})", "catch", "mini-btn-gold"),
        ]
        for idx, (txt, act, cls) in enumerate(acts):
            b = Gtk.Button(label=txt)
            b.get_style_context().add_class(cls)
            b.connect("clicked", lambda *_, a=act: self._battle_turn(a))
            grid.attach(b, idx % 2, idx // 2, 1, 1)
        self.game_stage.pack_start(grid, False, False, 2)

        nb = Gtk.Button(label="Новый противник")
        nb.get_style_context().add_class("mini-btn")
        nb.connect("clicked", lambda *_: self._start_battle())
        self.game_stage.pack_start(nb, False, False, 0)

        self._update_battle_bars()
        self.game_stage.show_all()

    def _update_battle_bars(self):
        b = self.btl
        self.btl_p_bar.set_fraction(max(0.0, b["p_hp"] / b["p_max"]))
        self.btl_e_bar.set_fraction(max(0.0, b["e_hp"] / b["e_max"]))

    def _battle_turn(self, act: str):
        b = self.btl
        if b["over"]:
            return
        msg = ""
        if act == "attack":
            dmg = random.randint(15, 25)
            b["e_hp"] -= dmg
            msg = f"Удар: -{dmg} HP"
        elif act == "elem":
            mult = 1.65 if b["e_sp"]["type"] in engine.STRONG_AGAINST.get(b["p_sp"]["type"], set()) else 0.95
            dmg = int(random.randint(15, 24) * mult)
            b["e_hp"] -= dmg
            msg = f"Стихия: -{dmg} HP" + (" (эффективно)" if mult > 1.2 else "")
        elif act == "heal":
            heal = int(b["p_max"] * 0.28)
            b["p_hp"] = min(b["p_max"], b["p_hp"] + heal)
            b["shield"] = True
            msg = f"Щит и +{heal} HP"
        elif act == "catch":
            if self.save.get("pokeballs", 0) <= 0:
                self.btl_log.set_text("Нет шаров. Купи во вкладке МАГАЗИН за 150 G.")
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
                self.btl_log.set_text(f"Пойман: {b['e_sp']['name']} добавлен в Декс (+25 G, +45 XP)")
                self.refresh_header()
                self._update_battle_bars()
                return
            engine.persist_save(self.save)
            self.refresh_header()
            msg = "Вырвался — ослабь ниже 30% HP"

        if b["e_hp"] <= 0:
            b["over"] = True
            bonus = {"common": 30, "rare": 40, "epic": 50, "legendary": 70}[b["e_sp"]["rarity"]]
            self.save["scores"]["arena_wins"] = self.save["scores"].get("arena_wins", 0) + 1
            engine.grant_xp(self.save, xp=35, coins=bonus)
            self.btl_log.set_text(f"Победа над {b['e_sp']['name']}: +{bonus} G, +35 XP")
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
            self.btl_log.set_text(f"{msg} · Поражение (+5 G, +8 XP)")
            self.refresh_header()
        else:
            self.btl_log.set_text(f"{msg} · Ответ: -{edmg} HP (осталось {max(0, b['e_hp'])} HP)")
        self._update_battle_bars()

    def _start_snake(self):
        self._clear_stage()
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl = Gtk.Label(label="Счёт: 0 (+4 G/ягода) · WASD / Стрелки", xalign=0)
        lbl.get_style_context().add_class("mini-muted")
        top.pack_start(lbl, True, True, 0)
        rb = Gtk.Button(label="Заново")
        rb.get_style_context().add_class("mini-btn")
        rb.connect("clicked", lambda *_: self._start_snake())
        top.pack_end(rb, False, False, 0)
        self.game_stage.pack_start(top, False, False, 0)

        cols, rows, cell = 24, 16, 16
        da = Gtk.DrawingArea()
        da.set_size_request(cols * cell, rows * cell)
        da.set_halign(Gtk.Align.CENTER)
        self.game_stage.pack_start(da, True, True, 2)

        st = {"snake": [(8, 8), (7, 8), (6, 8)], "dir": (1, 0), "ndir": (1, 0), "food": (16, 8), "score": 0, "alive": True}

        def on_key(ev):
            k = (Gdk.keyval_name(ev.keyval) or "").lower()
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
            cr.set_source_rgb(0.09, 0.11, 0.12)
            cr.paint()
            fx, fy = st["food"]
            cr.set_source_rgb(0.90, 0.49, 0.50)
            cr.arc(fx * cell + cell / 2, fy * cell + cell / 2, 5.5, 0, math.tau)
            cr.fill()
            for i, (sx, sy) in enumerate(st["snake"]):
                cr.set_source_rgb(0.51, 0.75, 0.57) if i == 0 else cr.set_source_rgb(0.36, 0.56, 0.42)
                cr.rectangle(sx * cell + 1, sy * cell + 1, cell - 2, cell - 2)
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
                lbl.set_text(f"Финиш · Счёт: {st['score']} (рекорд {best}) · +{coins} G")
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
            lbl.set_text(f"Счёт: {st['score']} (+{st['score'] * 4} G) · Рекорд: {max(st['score'], self.save['scores'].get('snake', 0))}")
            da.queue_draw()
            return True

        self._game_timer = GLib.timeout_add(110, tick)
        self.game_stage.show_all()

    def _start_catcher(self):
        self._clear_stage()
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl = Gtk.Label(label="Ягода +3 G · Золото +9 G · Мышь / ← →", xalign=0)
        lbl.get_style_context().add_class("mini-muted")
        top.pack_start(lbl, True, True, 0)
        rb = Gtk.Button(label="Заново")
        rb.get_style_context().add_class("mini-btn")
        rb.connect("clicked", lambda *_: self._start_catcher())
        top.pack_end(rb, False, False, 0)
        self.game_stage.pack_start(top, False, False, 0)

        W, H = 392, 260
        da = Gtk.DrawingArea()
        da.set_size_request(W, H)
        da.set_halign(Gtk.Align.CENTER)
        da.add_events(Gdk.EventMask.POINTER_MOTION_MASK)
        self.game_stage.pack_start(da, True, True, 2)

        pet_pb = pil_to_pixbuf(engine.render_sprite(self.save["active_id"], frame=0, mood="happy", size=48, action="run"))
        st = {"px": W / 2, "items": [], "score": 0, "lives": 3, "t": 0, "alive": True}
        da.connect("motion-notify-event", lambda _w, ev: st.__setitem__("px", max(26, min(W - 26, ev.x))))

        def on_key(ev):
            k = (Gdk.keyval_name(ev.keyval) or "").lower()
            if k in ("left", "a"):
                st["px"] = max(26, st["px"] - 26)
            elif k in ("right", "d"):
                st["px"] = min(W - 26, st["px"] + 26)
            return True

        self._active_key_cb = on_key

        def draw(_w, cr):
            cr.set_source_rgb(0.09, 0.11, 0.12)
            cr.paint()
            cr.set_source_rgb(0.20, 0.27, 0.24)
            cr.rectangle(0, H - 14, W, 14)
            cr.fill()
            Gdk.cairo_set_source_pixbuf(cr, pet_pb, st["px"] - 24, H - 58)
            cr.paint()
            for it in st["items"]:
                if it["k"] == "bomb":
                    cr.set_source_rgb(0.90, 0.49, 0.50)
                elif it["k"] == "star":
                    cr.set_source_rgb(0.86, 0.74, 0.50)
                else:
                    cr.set_source_rgb(0.51, 0.75, 0.57)
                cr.arc(it["x"], it["y"], 8, 0, math.tau)
                cr.fill()

        da.connect("draw", draw)

        def tick():
            if not st["alive"]:
                return False
            st["t"] += 1
            if st["t"] % 17 == 0:
                r = random.random()
                k = "bomb" if r < 0.25 else ("star" if r > 0.86 else "berry")
                st["items"].append({"x": random.uniform(20, W - 20), "y": -8.0, "vy": random.uniform(3.8, 6.2), "k": k})
            keep = []
            for it in st["items"]:
                it["y"] += it["vy"]
                if abs(it["x"] - st["px"]) < 28 and abs(it["y"] - (H - 36)) < 28:
                    if it["k"] == "bomb":
                        st["lives"] -= 1
                    elif it["k"] == "star":
                        st["score"] += 3
                    else:
                        st["score"] += 1
                    continue
                if it["y"] < H + 12:
                    keep.append(it)
            st["items"] = keep
            if st["lives"] <= 0:
                st["alive"] = False
                best = max(st["score"], self.save["scores"].get("catcher", 0))
                self.save["scores"]["catcher"] = best
                coins = st["score"] * 3
                engine.grant_xp(self.save, xp=max(8, st["score"] * 2), coins=coins)
                self.refresh_header()
                lbl.set_text(f"Финиш · Счёт: {st['score']} (рекорд {best}) · +{coins} G")
                da.queue_draw()
                return False
            lbl.set_text(f"Счёт: {st['score']} (+{st['score'] * 3} G) · Жизни: {st['lives']}/3")
            da.queue_draw()
            return True

        self._game_timer = GLib.timeout_add(28, tick)
        self.game_stage.show_all()

    def _start_dash(self):
        self._clear_stage()
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl = Gtk.Label(label="+5 G за барьер · Пробел / Клик (двойной прыжок)", xalign=0)
        lbl.get_style_context().add_class("mini-muted")
        top.pack_start(lbl, True, True, 0)
        rb = Gtk.Button(label="Заново")
        rb.get_style_context().add_class("mini-btn")
        rb.connect("clicked", lambda *_: self._start_dash())
        top.pack_end(rb, False, False, 0)
        self.game_stage.pack_start(top, False, False, 0)

        W, H = 392, 260
        ground = H - 40
        da = Gtk.DrawingArea()
        da.set_size_request(W, H)
        da.set_halign(Gtk.Align.CENTER)
        da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.game_stage.pack_start(da, True, True, 2)

        pet_pbs = [pil_to_pixbuf(engine.render_sprite(self.save["active_id"], frame=f, mood="idle", size=46, action="run")) for f in range(4)]
        st = {"py": float(ground), "vy": 0.0, "jumps": 0, "obs": [], "score": 0, "t": 0, "spd": 5.6, "alive": True}

        def do_jump(*_):
            if st["alive"] and st["jumps"] < 2:
                st["vy"] = -11.8
                st["jumps"] += 1

        da.connect("button-press-event", do_jump)
        self._active_key_cb = lambda ev: (do_jump() or True) if (Gdk.keyval_name(ev.keyval) or "").lower() in ("space", "up", "w") else False

        def draw(_w, cr):
            cr.set_source_rgb(0.09, 0.11, 0.12)
            cr.paint()
            cr.set_source_rgb(0.22, 0.28, 0.26)
            cr.rectangle(0, ground + 20, W, H - ground)
            cr.fill()
            pb = pet_pbs[(st["t"] // 4) % 4]
            Gdk.cairo_set_source_pixbuf(cr, pb, 52, st["py"] - 26)
            cr.paint()
            cr.set_source_rgb(0.90, 0.59, 0.46)
            for o in st["obs"]:
                cr.rectangle(o["x"] - 9, ground + 20 - o["h"], 18, o["h"])
                cr.fill()

        da.connect("draw", draw)

        def tick():
            if not st["alive"]:
                return False
            st["t"] += 1
            st["spd"] = min(10.5, 5.6 + st["t"] * 0.004)
            st["vy"] += 0.85
            st["py"] += st["vy"]
            if st["py"] >= ground:
                st["py"], st["vy"], st["jumps"] = float(ground), 0.0, 0
            if st["t"] % max(26, int(52 - st["spd"] * 2)) == 0:
                st["obs"].append({"x": float(W + 16), "h": random.choice([24, 34, 42])})
            keep, hit = [], False
            for o in st["obs"]:
                o["x"] -= st["spd"]
                if abs(o["x"] - 74) < 18 and st["py"] > ground - o["h"] - 2:
                    hit = True
                if o["x"] > -20:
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
                lbl.set_text(f"Финиш · Барьеры: {st['score']} (рекорд {best}) · +{coins} G")
                da.queue_draw()
                return False
            lbl.set_text(f"Барьеры: {st['score']} (+{st['score'] * 5} G) · Рекорд: {max(st['score'], self.save['scores'].get('dash', 0))}")
            da.queue_draw()
            return True

        self._game_timer = GLib.timeout_add(26, tick)
        self.game_stage.show_all()

    # =========================================================================
    # TAB 2: SHOP, EGGS & INLINE ANIMATED EGG HATCHING
    # =========================================================================
    def _build_shop_tab(self):
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.shop_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        sc.add(self.shop_box)
        self.page_shop.pack_start(sc, True, True, 0)
        self._refresh_shop()

    def _refresh_shop(self):
        for ch in self.shop_box.get_children():
            self.shop_box.remove(ch)

        self.shop_msg = Gtk.Label(label="Яйца и предметы (монеты добываются в играх)", xalign=0)
        self.shop_msg.get_style_context().add_class("mini-muted")
        self.shop_box.pack_start(self.shop_msg, False, False, 0)

        egg_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        egg_row.set_homogeneous(True)
        for egg in engine.EGG_CATALOG:
            c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            c.get_style_context().add_class("mini-card")
            c.pack_start(Gtk.Image.new_from_pixbuf(pil_to_pixbuf(engine.render_egg_sprite(egg["id"], size=60))), False, False, 0)
            c.pack_start(Gtk.Label(label=egg["name"]), False, False, 0)
            dl = Gtk.Label(label=egg["desc"])
            dl.get_style_context().add_class("mini-muted")
            dl.set_line_wrap(True)
            c.pack_start(dl, True, True, 0)
            b = Gtk.Button(label=f"{egg['cost']} G")
            b.get_style_context().add_class("mini-btn-gold")
            b.connect("clicked", lambda *_, eg=egg: self._buy_egg(eg))
            c.pack_start(b, False, False, 0)
            egg_row.pack_start(c, True, True, 0)
        self.shop_box.pack_start(egg_row, False, False, 0)

        # Pokeball row
        pb_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        pb_row.get_style_context().add_class("mini-card")
        pb_row.pack_start(Gtk.Label(label=f"Пиксельбол для арены (в наличии: {self.save.get('pokeballs', 0)})", xalign=0), True, True, 0)
        pb_btn = Gtk.Button(label=f"Купить {engine.POKEBALL_COST} G")
        pb_btn.get_style_context().add_class("mini-btn-accent")
        pb_btn.connect("clicked", self._buy_pokeball)
        pb_row.pack_end(pb_btn, False, False, 0)
        self.shop_box.pack_start(pb_row, False, False, 0)

        # Food list (minimalist rows)
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        flbl = Gtk.Label(label=f"Корм (любимое у {sp['name']}: {sp['fav_food']})", xalign=0)
        flbl.get_style_context().add_class("mini-muted")
        self.shop_box.pack_start(flbl, False, False, 2)

        inv = self.save.setdefault("inventory", {})
        for food in engine.FOOD_CATALOG:
            r = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            r.get_style_context().add_class("mini-card")
            left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            cnt_s = "бесплатно" if food["cost"] == 0 else f"шт: {inv.get(food['id'], 0)}"
            left.pack_start(Gtk.Label(label=f"{food['name']}  ({cnt_s})", xalign=0), False, False, 0)
            sub = Gtk.Label(label=f"+{food['hunger']} сыт · +{food['happy']} рад · +{food['energy']} энр", xalign=0)
            sub.get_style_context().add_class("mini-muted")
            left.pack_start(sub, False, False, 0)
            r.pack_start(left, True, True, 0)
            if food["cost"] > 0:
                bb = Gtk.Button(label=f"{food['cost']} G")
                bb.get_style_context().add_class("mini-btn")
                bb.connect("clicked", lambda *_, f=food: self._buy_food(f))
                r.pack_end(bb, False, False, 0)
            eb = Gtk.Button(label="Дать")
            eb.get_style_context().add_class("mini-btn-accent")
            eb.connect("clicked", lambda *_, f=food: self._eat_food(f))
            r.pack_end(eb, False, False, 0)
            self.shop_box.pack_start(r, False, False, 0)
        self.shop_box.show_all()

    def _buy_egg(self, egg: dict):
        coins = self.save.get("coins", 0)
        if coins < egg["cost"]:
            self.shop_msg.set_text(f"Недостаточно монет: нужно {egg['cost']} G (у тебя {coins} G)")
            return
        self.save["coins"] -= egg["cost"]
        sp, is_new = engine.roll_egg_species(self.save, egg["id"])
        self.refresh_header()
        self._start_inline_hatch(egg, sp, is_new)

    def _start_inline_hatch(self, egg: dict, species: dict, is_new: bool):
        """Runs the full egg-hatching animation cleanly INSIDE the mini desktop widget!"""
        for ch in self.page_hatch.get_children():
            self.page_hatch.remove(ch)

        egg_frames = [
            pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=0, wobble=0, size=128)),
            pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=1, wobble=-2, size=128)),
            pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=1, wobble=2, size=128)),
            pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=2, wobble=-3, size=128)),
            pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=2, wobble=3, size=128)),
            pil_to_pixbuf(engine.render_egg_sprite(egg["id"], crack_stage=3, wobble=0, size=128)),
        ]
        pet_pbs = [pil_to_pixbuf(engine.render_sprite(species["id"], frame=f, mood="happy", size=128)) for f in range(4)]
        rar_name, rar_hex = engine.RARITY_META[species["rarity"]]
        r_col = tuple(int(rar_hex.lstrip("#")[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

        da = Gtk.DrawingArea()
        da.set_size_request(400, 240)
        self.page_hatch.pack_start(da, True, True, 0)

        lbl_main = Gtk.Label(label="Яйцо начинает светиться...")
        lbl_main.get_style_context().add_class("mini-title")
        self.page_hatch.pack_start(lbl_main, False, False, 0)

        lbl_sub = Gtk.Label(label=egg["name"])
        lbl_sub.get_style_context().add_class("mini-muted")
        self.page_hatch.pack_start(lbl_sub, False, False, 0)

        brow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        brow.set_halign(Gtk.Align.CENTER)
        b_use = Gtk.Button(label="Выпустить на стол")
        b_use.get_style_context().add_class("mini-btn-accent")
        b_use.connect("clicked", lambda *_: (self.select_pet(species["id"]), self.switch_tab("shop")))
        b_back = Gtk.Button(label="Назад")
        b_back.get_style_context().add_class("mini-btn")
        b_back.connect("clicked", lambda *_: self.switch_tab("shop"))
        brow.pack_start(b_use, False, False, 0)
        brow.pack_start(b_back, False, False, 0)
        brow.set_no_show_all(True)
        self.page_hatch.pack_start(brow, False, False, 4)

        self.page_hatch.show_all()
        self.stack.set_visible_child_name("hatch")

        st = {"step": 0, "particles": []}

        def draw(_w, cr):
            w, h = _w.get_allocated_width(), _w.get_allocated_height()
            cx, cy = w / 2, h / 2
            cr.set_source_rgb(0.09, 0.11, 0.12)
            cr.paint()
            step = st["step"]
            cr.save()
            cr.translate(cx, cy)
            for i in range(10):
                a = step * 0.05 + i * (math.tau / 10)
                cr.set_source_rgba(r_col[0], r_col[1], r_col[2], 0.12 if step < 52 else 0.24)
                cr.move_to(0, 0)
                cr.arc(0, 0, 190, a, a + 0.22)
                cr.close_path()
                cr.fill()
            cr.restore()

            if step < 52:
                if step < 16:
                    pb, dy = egg_frames[0], math.sin(step * 0.3) * 3
                elif step < 34:
                    pb, dy = egg_frames[1 if (step // 3) % 2 == 0 else 2], math.sin(step * 0.6) * 4
                elif step < 46:
                    pb, dy = egg_frames[3 if (step // 2) % 2 == 0 else 4], math.sin(step * 1.1) * 5
                else:
                    pb, dy = egg_frames[5], 0
                Gdk.cairo_set_source_pixbuf(cr, pb, cx - pb.get_width() / 2, cy - pb.get_height() / 2 + dy)
                cr.paint()
                if step >= 47:
                    cr.set_source_rgba(1, 1, 1, min(1.0, (step - 46) / 6.0))
                    cr.paint()
            else:
                pb = pet_pbs[(step // 5) % 4]
                jy = -abs(math.sin((step - 52) * 0.18)) * 14
                Gdk.cairo_set_source_pixbuf(cr, pb, cx - pb.get_width() / 2, cy - pb.get_height() / 2 + jy)
                cr.paint()
                if step < 62:
                    cr.set_source_rgba(1, 1, 1, max(0.0, 1.0 - (step - 52) / 10.0))
                    cr.paint()
            for p in st["particles"]:
                cr.set_source_rgba(p["c"][0], p["c"][1], p["c"][2], p["l"])
                cr.rectangle(p["x"], p["y"], p["s"], p["s"])
                cr.fill()

        da.connect("draw", draw)

        def tick():
            st["step"] += 1
            s = st["step"]
            if s == 16:
                lbl_main.set_text("Появляются трещины...")
            elif s == 36:
                lbl_main.set_text("Яйцо раскрывается!")
            elif s == 52:
                cols = [(0.51, 0.75, 0.57), (0.86, 0.74, 0.50), (0.50, 0.73, 0.70), (0.84, 0.60, 0.71)]
                for _ in range(42):
                    ang = random.uniform(0, math.tau)
                    spd = random.uniform(2.0, 7.5)
                    st["particles"].append({"x": 200.0, "y": 120.0, "vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd - 1.5, "c": random.choice(cols), "s": random.uniform(3, 5.5), "l": 1.0})
                tag = "новый вид" if is_new else "дубликат (+100 XP)"
                lbl_main.set_text(f"Вылупился {species['name']}!")
                lbl_sub.set_text(f"{rar_name} · {species['type']} · {species['personality']} · {tag}")
                brow.show_all()
            for p in st["particles"]:
                p["x"] += p["vx"]
                p["y"] += p["vy"]
                p["vy"] += 0.16
                p["l"] = max(0.0, p["l"] - 0.018)
            st["particles"] = [p for p in st["particles"] if p["l"] > 0.02]
            da.queue_draw()
            return True

        self._hatch_timer = GLib.timeout_add(42, tick)

    def _buy_pokeball(self, *_):
        if self.save.get("coins", 0) < engine.POKEBALL_COST:
            self.shop_msg.set_text(f"Нужно {engine.POKEBALL_COST} G")
            return
        self.save["coins"] -= engine.POKEBALL_COST
        self.save["pokeballs"] = self.save.get("pokeballs", 0) + 1
        engine.persist_save(self.save)
        self.refresh_header()
        self._refresh_shop()

    def _buy_food(self, food: dict):
        if self.save.get("coins", 0) < food["cost"]:
            self.shop_msg.set_text(f"Нужно {food['cost']} G")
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
                self.shop_msg.set_text("Сначала купи этот корм")
                return
            inv[food["id"]] -= 1
        st = engine.get_pet_state(self.save)
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        bonus = 1.5 if food["name"].lower() in sp["fav_food"].lower() else 1.0
        st["hunger"] = min(100.0, st["hunger"] + food["hunger"])
        st["happiness"] = min(100.0, st["happiness"] + food["happy"] * bonus)
        st["energy"] = min(100.0, st["energy"] + food["energy"])
        engine.grant_xp(self.save, xp=food["xp"], coins=0)
        engine.write_live_mood("eat", "idle", "вкусно кушает", command="feed")
        self.refresh_header()
        self._refresh_shop()

    # =========================================================================
    # TAB 3: 108-SPECIES PIXELDEX (COMPACT 3-COL GRID)
    # =========================================================================
    def _build_dex_tab(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.dex_combo = Gtk.ComboBoxText()
        self.dex_combo.append_text("Все стихии")
        for t in engine.TYPES:
            self.dex_combo.append_text(t[0])
        self.dex_combo.set_active(0)
        self.dex_combo.connect("changed", lambda *_: self._refresh_dex())
        bar.pack_start(self.dex_combo, False, False, 0)
        self.page_dex.pack_start(bar, False, False, 0)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.dex_flow = Gtk.FlowBox()
        self.dex_flow.set_max_children_per_line(3)
        self.dex_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.dex_flow.set_row_spacing(6)
        self.dex_flow.set_column_spacing(6)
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

            c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            c.set_size_request(122, 134)
            c.get_style_context().add_class("mini-card-on" if sid == active else "mini-card")

            spr = engine.render_sprite(sid, frame=0, mood="idle", size=56)
            if not is_open:
                alpha = spr.getchannel("A")
                sil = Image.new("RGBA", spr.size, (32, 39, 43, 255))
                sil.putalpha(alpha)
                spr = sil
            c.pack_start(Gtk.Image.new_from_pixbuf(pil_to_pixbuf(spr)), False, False, 0)
            c.pack_start(Gtk.Label(label=f"#{sid + 1:03d} {sp['name']}" if is_open else f"#{sid + 1:03d} ???"), False, False, 0)
            sl = Gtk.Label(label=f"{sp['type']} · {rar_name[:4]}")
            sl.get_style_context().add_class("mini-muted")
            c.pack_start(sl, False, False, 0)
            if is_open:
                b = Gtk.Button(label="активен" if sid == active else "выбрать")
                b.get_style_context().add_class("mini-btn-accent" if sid == active else "mini-btn")
                b.connect("clicked", lambda *_, s=sid: self.select_pet(s))
                c.pack_start(b, False, False, 0)
            self.dex_flow.add(c)
        self.dex_flow.show_all()


def main():
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    # Toggle behavior: if already open, close cleanly and exit (unless explicitly switching tab)
    if PID_FILE.exists():
        try:
            old = int(PID_FILE.read_text().strip())
            if old != os.getpid():
                os.kill(old, signal.SIGTERM)
                PID_FILE.unlink(missing_ok=True)
                return
        except Exception:
            pass
    PID_FILE.write_text(str(os.getpid()))
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    signal.signal(signal.SIGTERM, lambda *_: Gtk.main_quit())

    tab = sys.argv[1] if len(sys.argv) > 1 else "games"
    ax = int(sys.argv[2]) if len(sys.argv) > 2 else None
    ay = int(sys.argv[3]) if len(sys.argv) > 3 else None
    MiniTamagotchiMenu(initial_tab=tab, anchor_x=ax, anchor_y=ay)
    Gtk.main()


if __name__ == "__main__":
    main()
