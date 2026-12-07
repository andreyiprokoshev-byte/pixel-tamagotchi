#!/usr/bin/env python3
"""
Minimalist Tamagotchi Desktop Mini-Menu Widget (closable with x, zero emojis).
Tabs: МИР (ArchiWorld Fullscreen Launcher + Unique Arch Penguin Owner) · ГАРДЕРОБ · МАГАЗИН · ДЕКС
"""
import os
import random
import subprocess
import sys
from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import engine

CSS = """
* {
    font-family: "Droid Sans Mono Dotted", "Droid Sans Mono", monospace;
    font-weight: 400;
}
window { background: transparent; color: #d3c6aa; font-size: 12px; }
.mini-shell {
    background: rgba(30, 35, 38, 0.96);
    border: 1px solid rgba(131, 192, 146, 0.36);
    border-radius: 14px;
    padding: 12px 14px 14px 14px;
    color: #d3c6aa;
}
.mini-head { padding: 0 2px 8px 2px; border-bottom: 1px solid rgba(211, 198, 170, 0.1); }
.mini-title { font-size: 13px; letter-spacing: 0.8px; color: #83c092; }
.mini-coins {
    background: rgba(219, 188, 127, 0.14);
    border: 1px solid rgba(219, 188, 127, 0.35);
    border-radius: 6px;
    padding: 2px 9px;
    font-size: 12px; color: #dbbc7f;
}
.mini-close {
    background: rgba(230, 126, 128, 0.14);
    color: #e67e80;
    border: 1px solid rgba(230, 126, 128, 0.3);
    border-radius: 7px;
    min-width: 26px; min-height: 26px;
    padding: 0; font-size: 14px;
}
.mini-close:hover { background: rgba(230, 126, 128, 0.3); }
.mini-tab {
    background: transparent;
    color: #859289;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 5px 10px;
    font-size: 12px;
}
.mini-tab:hover { background: rgba(211, 198, 170, 0.06); color: #d3c6aa; }
.mini-tab-active {
    background: rgba(131, 192, 146, 0.16);
    border-color: rgba(131, 192, 146, 0.42);
    color: #a7c080;
}
.card {
    background: rgba(45, 53, 59, 0.62);
    border: 1px solid rgba(211, 198, 170, 0.1);
    border-radius: 10px;
    padding: 10px;
}
.btn {
    background: rgba(45, 53, 59, 0.9);
    border: 1px solid rgba(211, 198, 170, 0.18);
    border-radius: 7px;
    padding: 6px 12px;
    color: #d3c6aa;
    font-size: 12px;
}
.btn:hover { background: rgba(65, 76, 84, 0.95); }
.btn-accent {
    background: rgba(131, 192, 146, 0.22);
    border: 1px solid rgba(131, 192, 146, 0.52);
    border-radius: 8px;
    padding: 9px 14px;
    color: #a7c080;
    font-size: 13px; letter-spacing: 0.5px;
}
.btn-accent:hover { background: rgba(131, 192, 146, 0.34); }
.btn-gold {
    background: rgba(219, 188, 127, 0.16);
    border: 1px solid rgba(219, 188, 127, 0.45);
    border-radius: 7px;
    padding: 6px 10px;
    color: #dbbc7f;
    font-size: 12px;
}
.btn-gold:hover { background: rgba(219, 188, 127, 0.28); }
.muted { color: #859289; font-size: 11px; }
.section-lbl { color: #83c092; font-size: 12px; letter-spacing: 0.5px; }
.dex-cell {
    background: rgba(35, 42, 46, 0.8);
    border: 1px solid rgba(211, 198, 170, 0.08);
    border-radius: 8px;
    padding: 6px;
    font-size: 11px;
}
.dex-active { border-color: rgba(131, 192, 146, 0.65); background: rgba(131, 192, 146, 0.12); }
.dex-locked { opacity: 0.45; }
"""


def pil_to_pixbuf(pil_img) -> GdkPixbuf.Pixbuf:
    rgba = pil_img.convert("RGBA")
    w, h = rgba.size
    return GdkPixbuf.Pixbuf.new_from_data(
        rgba.tobytes(), GdkPixbuf.Colorspace.RGB, True, 8, w, h, w * 4, None, None
    )


class MiniHubWindow(Gtk.Window):
    def __init__(self, start_tab: str = "world"):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("Tamagotchi Menu")
        self.set_wmclass("tamagotchi-hub", "tamagotchi-hub")
        self.set_decorated(False)
        self.set_app_paintable(True)
        self.set_default_size(490, 440)
        self.set_position(Gtk.WindowPosition.CENTER)

        screen = self.get_screen()
        vis = screen.get_rgba_visual()
        if vis:
            self.set_visual(vis)

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(screen, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.save = engine.load_save()
        self.tab = start_tab if start_tab in ("world", "wardrobe", "shop", "dex") else "world"

        shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        shell.get_style_context().add_class("mini-shell")
        self.add(shell)

        # Header
        head = Gtk.Box(spacing=8)
        head.get_style_context().add_class("mini-head")
        ttl = Gtk.Label(label="ARCHIWORLD · МЕНЮ", xalign=0)
        ttl.get_style_context().add_class("mini-title")
        head.pack_start(ttl, True, True, 0)

        self.coin_lbl = Gtk.Label(label="0 G")
        self.coin_lbl.get_style_context().add_class("mini-coins")
        head.pack_start(self.coin_lbl, False, False, 0)

        btn_x = Gtk.Button(label="×")
        btn_x.get_style_context().add_class("mini-close")
        btn_x.connect("clicked", lambda *_: Gtk.main_quit())
        head.pack_end(btn_x, False, False, 0)
        shell.pack_start(head, False, False, 0)

        # 4 minimalist tabs (ZERO emojis!)
        tabs = Gtk.Box(spacing=4)
        self.tab_btns = {}
        for tid, tlabel in (("world", "МИР"), ("wardrobe", "ГАРДЕРОБ"), ("shop", "МАГАЗИН"), ("dex", "ДЕКС")):
            b = Gtk.Button(label=tlabel)
            b.get_style_context().add_class("mini-tab")
            b.connect("clicked", lambda _, t=tid: self._switch_tab(t))
            tabs.pack_start(b, True, True, 0)
            self.tab_btns[tid] = b
        shell.pack_start(tabs, False, False, 0)

        # Content container
        self.content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        shell.pack_start(self.content_box, True, True, 0)

        # Status footer
        self.status_lbl = Gtk.Label(label="", xalign=0)
        self.status_lbl.get_style_context().add_class("muted")
        shell.pack_end(self.status_lbl, False, False, 0)

        self.connect("key-press-event", self._on_key)
        self.connect("destroy", Gtk.main_quit)
        self._switch_tab(self.tab)
        GLib.timeout_add(1500, self._refresh_coins)
        self.show_all()

    def _on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            Gtk.main_quit()
            return True
        return False

    def _refresh_coins(self):
        self.save = engine.load_save()
        self.coin_lbl.set_text(f"{self.save.get('coins', 0)} G")
        return True

    def _clear_content(self):
        for ch in self.content_box.get_children():
            self.content_box.remove(ch)

    def _switch_tab(self, tid: str):
        if getattr(self, "_hatch_timer", None):
            GLib.source_remove(self._hatch_timer)
            self._hatch_timer = None
        self.tab = tid
        self.save = engine.load_save()
        self.coin_lbl.set_text(f"{self.save.get('coins', 0)} G")
        for k, b in self.tab_btns.items():
            ctx = b.get_style_context()
            if k == tid:
                ctx.add_class("mini-tab-active")
            else:
                ctx.remove_class("mini-tab-active")
        self._clear_content()
        if tid == "world":
            self._build_world_tab()
        elif tid == "wardrobe":
            self._build_wardrobe_tab()
        elif tid == "shop":
            self._build_shop_tab()
        else:
            self._build_dex_tab()
        self.content_box.show_all()

    def _launch_archiworld(self):
        script = str(HERE / "archiworld.py")
        subprocess.Popen(
            [sys.executable, script],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        Gtk.main_quit()

    def _build_world_tab(self):
        owner = engine.get_owner_penguin()
        st = engine.get_pet_state(self.save)
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        bon = engine.get_gear_bonuses(self.save)
        sc = self.save.get("scores", {})

        # Owner + Pet card
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        card.get_style_context().add_class("card")

        # Unique Monochrome Arch Penguin portrait
        p_img = Gtk.Image.new_from_pixbuf(pil_to_pixbuf(engine.render_penguin(0, size=82, portrait=True)))
        card.pack_start(p_img, False, False, 0)

        # Active Pokémon with equipped gear
        pet_img = Gtk.Image.new_from_pixbuf(
            pil_to_pixbuf(engine.render_sprite(sp["id"], 0, "happy", size=78, equipped=self.save.get("equipped")))
        )
        card.pack_start(pet_img, False, False, 0)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        l1 = Gtk.Label(label=f"ВЛАДЕЛЕЦ: {owner['owner_id']} (уникальный)", xalign=0)
        l1.get_style_context().add_class("section-lbl")
        l2 = Gtk.Label(label=f"ПИТОМЕЦ: {sp['name']}  LV.{st['level']}  [{sp['type']}]", xalign=0)
        l3 = Gtk.Label(
            label=f"ШАРЫ: {self.save.get('pokeballs', 0)}  ·  ЗЕЛЬЯ: {self.save.get('potions', 0)}  ·  ВЕЩЕЙ: {len(self.save.get('wardrobe', []))}/{len(engine.GEAR_CATALOG)}",
            xalign=0,
        )
        l3.get_style_context().add_class("muted")
        l4 = Gtk.Label(
            label=f"БОНУС ОДЕЖДЫ: +{bon['atk']} ATK · +{bon['hp']} HP · +{bon['coin_bonus']}% G",
            xalign=0,
        )
        l4.get_style_context().add_class("muted")
        info.pack_start(l1, False, False, 0)
        info.pack_start(l2, False, False, 0)
        info.pack_start(l3, False, False, 0)
        info.pack_start(l4, False, False, 0)
        card.pack_start(info, True, True, 0)
        self.content_box.pack_start(card, False, False, 0)

        # Launch ArchiWorld card
        mmo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        mmo.get_style_context().add_class("card")
        t = Gtk.Label(label="ARCHIWORLD — PIXEL LINUX MMORPG (FULLSCREEN)", xalign=0)
        t.get_style_context().add_class("section-lbl")
        desc = Gtk.Label(
            label="4 зоны (/home, /var/forest, /etc/caverns, /root/citadel).\nОткрывай сундуки с монетами и одеждой, лови 108 покемонов и побеждай босса Kernel Panic.",
            xalign=0,
        )
        desc.set_line_wrap(True)
        desc.get_style_context().add_class("muted")
        btn_play = Gtk.Button(label="ЗАПУСТИТЬ ARCHIWORLD")
        btn_play.get_style_context().add_class("btn-accent")
        btn_play.connect("clicked", lambda *_: self._launch_archiworld())
        mmo.pack_start(t, False, False, 0)
        mmo.pack_start(desc, False, False, 0)
        mmo.pack_start(btn_play, False, False, 0)
        self.content_box.pack_start(mmo, False, False, 0)

        # AFK Income + Progress card
        afk = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        afk.get_style_context().add_class("card")
        a1 = Gtk.Label(label="ПАССИВНЫЙ ДОХОД (AFK)", xalign=0)
        a1.get_style_context().add_class("section-lbl")
        a2 = Gtk.Label(
            label=f"+3 G каждую минуту сессии  ·  +2 G за открытие окон  ·  Всего AFK: {sc.get('afk_earned', 0)} G",
            xalign=0,
        )
        a2.get_style_context().add_class("muted")
        a3 = Gtk.Label(
            label=f"Сундуков открыто: {sc.get('chests', 0)}  ·  Побед: {sc.get('wins', 0)}  ·  Боссов: {sc.get('bosses', 0)}",
            xalign=0,
        )
        a3.get_style_context().add_class("muted")
        afk.pack_start(a1, False, False, 0)
        afk.pack_start(a2, False, False, 0)
        afk.pack_start(a3, False, False, 0)
        self.content_box.pack_start(afk, False, False, 0)

    def _build_wardrobe_tab(self):
        owned = self.save.get("wardrobe", [])
        eq = self.save.get("equipped", {})
        bon = engine.get_gear_bonuses(self.save)

        top = Gtk.Box(spacing=10)
        top.get_style_context().add_class("card")
        sp = engine.CATALOG[self.save["active_id"] % len(engine.CATALOG)]
        img = Gtk.Image.new_from_pixbuf(
            pil_to_pixbuf(engine.render_sprite(sp["id"], 0, "happy", size=64, equipped=eq))
        )
        top.pack_start(img, False, False, 0)
        meta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        meta.pack_start(Gtk.Label(label=f"ОДЕЖДА НА {sp['name'].upper()}", xalign=0), False, False, 0)
        hl = engine.GEAR_BY_ID.get(eq.get("head"), {}).get("name", "пусто")
        bl = engine.GEAR_BY_ID.get(eq.get("body"), {}).get("name", "пусто")
        l2 = Gtk.Label(label=f"Голова: {hl}   |   Тело: {bl}", xalign=0)
        l2.get_style_context().add_class("muted")
        l3 = Gtk.Label(label=f"Бонусы: +{bon['atk']} ATK · +{bon['hp']} HP · +{bon['coin_bonus']}% G", xalign=0)
        l3.get_style_context().add_class("section-lbl")
        meta.pack_start(l2, False, False, 0)
        meta.pack_start(l3, False, False, 0)
        top.pack_start(meta, True, True, 0)
        self.content_box.pack_start(top, False, False, 0)

        scr = Gtk.ScrolledWindow()
        scr.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        if not owned:
            lbl = Gtk.Label(label="Гардероб пуст. Открывай сундуки в ArchiWorld, чтобы выбить одежду!")
            lbl.get_style_context().add_class("muted")
            vbox.pack_start(lbl, False, False, 20)
        else:
            for gid in owned:
                g = engine.GEAR_BY_ID.get(gid)
                if not g:
                    continue
                is_eq = (eq.get(g["slot"]) == gid)
                row = Gtk.Box(spacing=8)
                row.get_style_context().add_class("card")
                txt = Gtk.Label(
                    label=f"{g['name']} [{g['rarity'].upper()}]  +{g['atk']} ATK +{g['hp']} HP +{g['coin_bonus']}%G",
                    xalign=0,
                )
                row.pack_start(txt, True, True, 0)
                b = Gtk.Button(label="СНЯТЬ" if is_eq else "НАДЕТЬ")
                b.get_style_context().add_class("btn-gold" if is_eq else "btn")
                b.connect("clicked", lambda _, x=gid: self._toggle_gear(x))
                row.pack_end(b, False, False, 0)
                vbox.pack_start(row, False, False, 0)
        scr.add(vbox)
        self.content_box.pack_start(scr, True, True, 0)

    def _toggle_gear(self, gid: str):
        self.save = engine.load_save()
        engine.equip_gear(self.save, gid)
        engine.write_live_mood("happy", "idle", "примерил одежду", command="pet")
        self._switch_tab("wardrobe")

    def _build_shop_tab(self):
        scr = Gtk.ScrolledWindow()
        scr.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        # Eggs section (with pixel egg sprites + inline hatching animation!)
        elbl = Gtk.Label(label="ЯЙЦА ПОКЕМОНОВ", xalign=0)
        elbl.get_style_context().add_class("section-lbl")
        vbox.pack_start(elbl, False, False, 0)

        egg_row = Gtk.Box(spacing=6)
        for eid, ename, cost in (("egg_common", "Лесное", 100), ("egg_rare", "Стихийное", 260), ("egg_legend", "Мифическое", 620)):
            c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            c.get_style_context().add_class("card")
            eimg = Gtk.Image.new_from_pixbuf(pil_to_pixbuf(engine.render_egg_sprite(eid, 0, 0, size=56)))
            c.pack_start(eimg, False, False, 0)
            c.pack_start(Gtk.Label(label=ename), False, False, 0)
            b = Gtk.Button(label=f"{cost} G")
            b.get_style_context().add_class("btn-gold")
            b.connect("clicked", lambda _, et=eid, cs=cost: self._buy_egg(et, cs))
            c.pack_start(b, False, False, 0)
            egg_row.pack_start(c, True, True, 0)
        vbox.pack_start(egg_row, False, False, 0)

        # Consumables for ArchiWorld
        clbl = Gtk.Label(label="СНАРЯЖЕНИЕ ДЛЯ ARCHIWORLD", xalign=0)
        clbl.get_style_context().add_class("section-lbl")
        vbox.pack_start(clbl, False, False, 0)

        items = [
            ("pokeball", "Покебол (ловить диких)", 25),
            ("potion",   "Зелье (+55% HP в бою)", 20),
            ("ramen",    "Рамен (+55 сыт, +15 рад)", 30),
            ("star",     "Звездный корм (+50 XP)", 80),
        ]
        for key, label, cost in items:
            row = Gtk.Box(spacing=8)
            row.get_style_context().add_class("card")
            row.pack_start(Gtk.Label(label=label, xalign=0), True, True, 0)
            b = Gtk.Button(label=f"КУПИТЬ {cost} G")
            b.get_style_context().add_class("btn")
            b.connect("clicked", lambda _, k=key, cs=cost: self._buy_item(k, cs))
            row.pack_end(b, False, False, 0)
            vbox.pack_start(row, False, False, 0)

        scr.add(vbox)
        self.content_box.pack_start(scr, True, True, 0)

    def _buy_egg(self, egg_id: str, cost: int):
        self.save = engine.load_save()
        if self.save.get("coins", 0) < cost:
            self.status_lbl.set_text("Недостаточно монет — открой сундуки в ArchiWorld!")
            return
        self.save["coins"] -= cost
        # Pick rarity-weighted species matching egg tier
        egg_meta = next((e for e in engine.EGG_CATALOG if e["id"] == egg_id), engine.EGG_CATALOG[0])
        weights = egg_meta.get("weights", {"common": 65, "rare": 30, "epic": 5, "legendary": 0})
        rarities = list(weights.keys())
        rpick = random.choices(rarities, weights=[weights[r] for r in rarities], k=1)[0]
        pool = [s["id"] for s in engine.CATALOG if s.get("rarity") == rpick and s["id"] not in self.save["unlocked"]]
        if not pool:
            pool = [s["id"] for s in engine.CATALOG if s["id"] not in self.save["unlocked"]]
        if not pool:
            pool = [s["id"] for s in engine.CATALOG]
        sid = random.choice(pool)
        is_new = sid not in self.save["unlocked"]
        if is_new:
            self.save["unlocked"].append(sid)
            self.save["pets"][str(sid)] = {"hunger": 90.0, "happiness": 90.0, "energy": 95.0, "xp": 0, "level": 1}
        self.save["active_id"] = sid
        engine.persist_save(self.save)
        sp = engine.CATALOG[sid]
        engine.write_live_mood("happy", "idle", f"вылупился {sp['name']}!", command="switch")
        self._refresh_coins()
        self._play_hatch_animation(egg_id, sid, is_new)

    def _play_hatch_animation(self, egg_id: str, sid: int, is_new: bool):
        """Inline multi-stage pixel hatching animation inside the mini-menu!"""
        if getattr(self, "_hatch_timer", None):
            GLib.source_remove(self._hatch_timer)
            self._hatch_timer = None

        self._clear_content()
        sp = engine.CATALOG[sid]

        stage = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        stage.get_style_context().add_class("card")
        stage.set_valign(Gtk.Align.CENTER)
        stage.set_halign(Gtk.Align.FILL)

        title = Gtk.Label(label="ВЫЛУПЛЕНИЕ ЯЙЦА")
        title.get_style_context().add_class("section-lbl")
        stage.pack_start(title, False, False, 4)

        img = Gtk.Image()
        img.set_size_request(136, 136)
        stage.pack_start(img, False, False, 6)

        sub = Gtk.Label(label="ЯЙЦО ШЕВЕЛИТСЯ...")
        stage.pack_start(sub, False, False, 2)

        detail = Gtk.Label(label="подожди немного...")
        detail.get_style_context().add_class("muted")
        stage.pack_start(detail, False, False, 2)

        btn_done = Gtk.Button(label="ПРОДОЛЖИТЬ")
        btn_done.get_style_context().add_class("btn-accent")
        btn_done.set_sensitive(False)

        def finish_hatch(*_):
            if getattr(self, "_hatch_timer", None):
                GLib.source_remove(self._hatch_timer)
                self._hatch_timer = None
            self._switch_tab("shop")

        btn_done.connect("clicked", finish_hatch)
        stage.pack_start(btn_done, False, False, 6)

        self.content_box.pack_start(stage, True, True, 0)
        self.content_box.show_all()

        state = {"step": 0}
        wobbles = (-1, 0, 1, 0)

        def tick():
            k = state["step"]
            state["step"] += 1
            if k < 8:
                pil = engine.render_egg_sprite(egg_id, crack_stage=0, wobble=wobbles[k % 4], size=128)
                img.set_from_pixbuf(pil_to_pixbuf(pil))
                sub.set_text("ЯЙЦО ШЕВЕЛИТСЯ...")
            elif k < 15:
                pil = engine.render_egg_sprite(egg_id, crack_stage=1, wobble=wobbles[k % 4] * 2, size=128)
                img.set_from_pixbuf(pil_to_pixbuf(pil))
                sub.set_text("ПОЯВИЛИСЬ ТРЕЩИНЫ!")
                detail.set_text("кто-то стучится изнутри...")
            elif k < 21:
                pil = engine.render_egg_sprite(egg_id, crack_stage=2, wobble=wobbles[k % 4] * 3, size=128)
                img.set_from_pixbuf(pil_to_pixbuf(pil))
                sub.set_text("СКОРЛУПА ТРЕСКАЕТСЯ!")
                detail.set_text("сейчас вылупится!")
            else:
                if k == 21:
                    badge = "НОВЫЙ В ДЕКСЕ" if is_new else "ПОВТОРНЫЙ ВИД"
                    title.set_text(f"ВЫЛУПИЛСЯ: {sp['name'].upper()}")
                    sub.set_text(f"{sp['name']}  ·  {sp['type']}  ·  {sp['rarity'].upper()}")
                    detail.set_text(f"{badge} — теперь это твой активный питомец!")
                    btn_done.set_sensitive(True)
                    self.status_lbl.set_text(f"Вылупился {sp['name']}!")
                pil = engine.render_sprite(sid, frame=k, mood="happy", size=128, action="walk")
                img.set_from_pixbuf(pil_to_pixbuf(pil))
            return True

        tick()
        self._hatch_timer = GLib.timeout_add(130, tick)

    def _buy_item(self, key: str, cost: int):
        self.save = engine.load_save()
        if self.save.get("coins", 0) < cost:
            self.status_lbl.set_text("Недостаточно монет!")
            return
        self.save["coins"] -= cost
        if key == "pokeball":
            self.save["pokeballs"] = int(self.save.get("pokeballs", 0)) + 1
            self.status_lbl.set_text(f"Куплен Покебол! Всего: {self.save['pokeballs']}")
        elif key == "potion":
            self.save["potions"] = int(self.save.get("potions", 0)) + 1
            self.status_lbl.set_text(f"Куплено Зелье! Всего: {self.save['potions']}")
        elif key == "ramen":
            st = engine.get_pet_state(self.save)
            st["hunger"] = min(100.0, st["hunger"] + 55)
            st["happiness"] = min(100.0, st["happiness"] + 15)
            engine.write_live_mood("eat", "idle", "ест рамен", command="feed")
            self.status_lbl.set_text("Питомец съел рамен!")
        elif key == "star":
            engine.grant_xp(self.save, 50, 0)
            self.status_lbl.set_text("Питомец получил +50 XP!")
        engine.persist_save(self.save)
        self._refresh_coins()

    def _build_dex_tab(self):
        unlocked = set(self.save.get("unlocked", [0]))
        hdr = Gtk.Label(label=f"ОТКРЫТО: {len(unlocked)} / {len(engine.CATALOG)}  (нажми на открытого, чтобы выбрать)", xalign=0)
        hdr.get_style_context().add_class("section-lbl")
        self.content_box.pack_start(hdr, False, False, 0)

        scr = Gtk.ScrolledWindow()
        scr.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        grid = Gtk.Grid(column_spacing=6, row_spacing=6)
        grid.set_column_homogeneous(True)

        # Show unlocked first, then locked preview
        ordered = [s for s in engine.CATALOG if s["id"] in unlocked] + [s for s in engine.CATALOG if s["id"] not in unlocked][:24]
        for idx, sp in enumerate(ordered):
            sid = sp["id"]
            is_un = sid in unlocked
            cell = Gtk.Button()
            cell.get_style_context().add_class("dex-cell")
            if sid == self.save["active_id"]:
                cell.get_style_context().add_class("dex-active")
            if not is_un:
                cell.get_style_context().add_class("dex-locked")
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            if is_un:
                im = Gtk.Image.new_from_pixbuf(pil_to_pixbuf(engine.render_sprite(sid, 0, "idle", size=40)))
                box.pack_start(im, False, False, 0)
                box.pack_start(Gtk.Label(label=sp["name"][:10]), False, False, 0)
                cell.connect("clicked", lambda _, x=sid: self._select_pet(x))
            else:
                box.pack_start(Gtk.Label(label=f"#{sid+1:03d}"), False, False, 6)
                box.pack_start(Gtk.Label(label="???"), False, False, 6)
            cell.add(box)
            grid.attach(cell, idx % 4, idx // 4, 1, 1)

        scr.add(grid)
        self.content_box.pack_start(scr, True, True, 0)

    def _select_pet(self, sid: int):
        self.save = engine.load_save()
        self.save["active_id"] = sid
        engine.persist_save(self.save)
        sp = engine.CATALOG[sid]
        engine.write_live_mood("happy", "idle", f"привет, я {sp['name']}", command="switch")
        self.status_lbl.set_text(f"Выбран питомец: {sp['name']}")
        self._switch_tab("dex")


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "world"
    if arg == "games":
        arg = "world"
    MiniHubWindow(arg)
    Gtk.main()
