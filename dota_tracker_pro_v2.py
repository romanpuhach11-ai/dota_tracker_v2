"""
╔══════════════════════════════════════════════════════════════════╗
║        🎮 DOTA TRACKER PRO v2 — Установка и запуск              ║
╠══════════════════════════════════════════════════════════════════╣
║  ТРЕБОВАНИЯ:  Python 3.8+  →  https://python.org/downloads      ║
║                                                                  ║
║  УСТАНОВКА (один раз):                                           ║
║    pip install requests pillow                                   ║
║                                                                  ║
║  ЗАПУСК:                                                         ║
║    python dota_tracker_pro_v2.py                                 ║
║                                                                  ║
║  .EXE (Windows):                                                 ║
║    pip install pyinstaller                                       ║
║    pyinstaller --onefile --windowed dota_tracker_pro_v2.py       ║
║                                                                  ║
║  API: OpenDota (бесплатно, без ключа)                            ║
╚══════════════════════════════════════════════════════════════════╝
"""

import tkinter as tk
from tkinter import ttk
import threading
import requests
import io
import math
import time
import webbrowser
from datetime import datetime, timezone
from PIL import Image, ImageTk

# ── API / CDN ──────────────────────────────────────────────────────
API      = "https://api.opendota.com/api"
CDN_HORZ = "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/icons/{}.png"
CDN_VERT = "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/{}.png"

# ── Palette ────────────────────────────────────────────────────────
BG     = "#1a1a2e"
BG2    = "#16213e"
BG3    = "#0f3460"
CARD   = "#1e2a45"
CARD2  = "#243352"
ACCENT = "#e94560"
ACCENT2= "#f5a623"
GREEN  = "#4caf50"
YELLOW = "#ffb300"
RED    = "#f44336"
BLUE   = "#2196f3"
TEXT   = "#e0e6f0"
TEXT2  = "#8899aa"
BORDER = "#2a3a5c"
PURPLE = "#9c27b0"
CYAN   = "#00bcd4"

ROLES = ["All","Carry","Support","Nuker","Disabler",
         "Jungler","Durable","Escape","Pusher","Initiator"]

MODES = {0:"Unknown",1:"All Pick",2:"Capt. Mode",3:"Rand Draft",
         4:"Single Draft",5:"All Random",22:"Ranked AP",23:"Turbo"}

ATTR_COLOR = {"str":"#e05252","agi":"#52c052","int":"#5282e0","all":"#c0a050"}
ATTR_LABEL = {"str":"STR","agi":"AGI","int":"INT","all":"UNI"}

# ── Image cache ────────────────────────────────────────────────────
_img_cache: dict = {}
_img_lock  = threading.Lock()

def _load_image_bytes(url: str):
    try:
        r = requests.get(url, timeout=8)
        if r.status_code == 200:
            return r.content
    except Exception:
        pass
    return None

def get_hero_image(name: str, size=(80,45), style="horz"):
    key = (name, size, style)
    with _img_lock:
        if key in _img_cache:
            return _img_cache[key]
    url = CDN_HORZ.format(name) if style == "horz" else CDN_VERT.format(name)
    data = _load_image_bytes(url)
    if not data:
        return None
    try:
        img   = Image.open(io.BytesIO(data)).convert("RGBA")
        img   = img.resize(size, Image.LANCZOS)
        photo = ImageTk.PhotoImage(img)
        with _img_lock:
            _img_cache[key] = photo
        return photo
    except Exception:
        return None

def get_hero_image_async(name, size, style, callback):
    def _fetch():
        photo = get_hero_image(name, size, style)
        if photo and callback:
            callback(photo)
    threading.Thread(target=_fetch, daemon=True).start()

# ── Helpers ────────────────────────────────────────────────────────
def api_get(path, params=None):
    try:
        r = requests.get(API + path, params=params, timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None

def fmt_dur(s):
    try:
        return f"{int(s)//60}:{int(s)%60:02d}"
    except Exception:
        return "?"

def fmt_ago(ts):
    try:
        diff = int(datetime.now(timezone.utc).timestamp()) - int(ts)
        if diff < 3600:  return f"{diff//60}m ago"
        if diff < 86400: return f"{diff//3600}h ago"
        return f"{diff//86400}d ago"
    except Exception:
        return "?"

def color_wr(wr: float) -> str:
    if wr >= 55: return GREEN
    if wr >= 52: return ACCENT2
    if wr >= 48: return TEXT
    if wr >= 45: return YELLOW
    return RED

def hero_url_name(hero: dict) -> str:
    raw = hero.get("name","")
    if raw.startswith("npc_dota_hero_"):
        return raw[len("npc_dota_hero_"):]
    return hero.get("localized_name","").lower().replace(" ","_").replace("'","")

# ══════════════════════════════════════════════════════════════════
#  ANIMATION ENGINE  (Canvas-based tweening)
# ══════════════════════════════════════════════════════════════════
class Animator:
    """Lightweight tweening engine that runs inside a tk.Canvas."""

    def __init__(self, root):
        self._root    = root
        self._tweens  = []          # list of active tween dicts
        self._running = True
        self._tick()

    def stop(self):
        self._running = False

    def tween(self, duration_ms, on_update, on_done=None, easing="ease_out"):
        """Schedule a tween. on_update(t) called with t in [0,1]."""
        self._tweens.append({
            "start":    time.time(),
            "duration": duration_ms / 1000,
            "update":   on_update,
            "done":     on_done,
            "easing":   easing,
            "finished": False,
        })

    @staticmethod
    def _ease(t, kind):
        if kind == "linear":    return t
        if kind == "ease_in":   return t * t
        if kind == "ease_out":  return 1 - (1-t)**2
        if kind == "ease_inout":
            return 2*t*t if t < 0.5 else 1-(-2*t+2)**2/2
        if kind == "bounce":
            if t < 1/2.75:     return 7.5625*t*t
            if t < 2/2.75:     t-=1.5/2.75;  return 7.5625*t*t+0.75
            if t < 2.5/2.75:   t-=2.25/2.75; return 7.5625*t*t+0.9375
            t -= 2.625/2.75;   return 7.5625*t*t+0.984375
        return t

    def _tick(self):
        if not self._running:
            return
        now   = time.time()
        alive = []
        for tw in self._tweens:
            if tw["finished"]:
                continue
            elapsed = now - tw["start"]
            raw_t   = min(elapsed / tw["duration"], 1.0)
            t       = self._ease(raw_t, tw["easing"])
            try:
                tw["update"](t)
            except Exception:
                pass
            if raw_t >= 1.0:
                tw["finished"] = True
                if tw["done"]:
                    try: tw["done"]()
                    except Exception: pass
            else:
                alive.append(tw)
        self._tweens = alive
        self._root.after(16, self._tick)   # ≈60 fps


# ══════════════════════════════════════════════════════════════════
#  ANIMATED LOADING WIDGET
# ══════════════════════════════════════════════════════════════════
class LoadingSpinner(tk.Canvas):
    """Spinning arc animation drawn on a canvas."""

    def __init__(self, parent, size=60, color=ACCENT, **kw):
        super().__init__(parent, width=size, height=size,
                         bg=BG, highlightthickness=0, **kw)
        self._size   = size
        self._color  = color
        self._angle  = 0
        self._arc    = self.create_arc(4, 4, size-4, size-4,
                                       start=0, extent=270,
                                       outline=color, width=4,
                                       style="arc")
        self._running = False

    def start(self):
        self._running = True
        self._spin()

    def stop(self):
        self._running = False

    def _spin(self):
        if not self._running:
            return
        self._angle = (self._angle + 6) % 360
        self.itemconfig(self._arc, start=self._angle)
        self.after(16, self._spin)


# ══════════════════════════════════════════════════════════════════
#  ANIMATED PROGRESS BAR
# ══════════════════════════════════════════════════════════════════
class AnimBar(tk.Canvas):
    """Smooth-filling horizontal progress bar."""

    def __init__(self, parent, width=200, height=8, color=ACCENT, **kw):
        super().__init__(parent, width=width, height=height,
                         bg=CARD, highlightthickness=0, **kw)
        self._w     = width
        self._color = color
        self._bar   = self.create_rectangle(0, 0, 0, height,
                                            fill=color, outline="")
        self._cur   = 0.0

    def set_value(self, pct: float, animator: "Animator"):
        """Animate fill from current value to pct (0-1)."""
        start = self._cur
        def upd(t):
            v = start + (pct - start) * t
            self._cur = v
            self.coords(self._bar, 0, 0, int(self._w * v), self._canvas_h())
        animator.tween(500, upd, easing="ease_out")

    def _canvas_h(self):
        return self.winfo_height() or 8


# ══════════════════════════════════════════════════════════════════
#  PULSE DOT (status indicator)
# ══════════════════════════════════════════════════════════════════
class PulseDot(tk.Canvas):
    def __init__(self, parent, color=GREEN, size=10, **kw):
        super().__init__(parent, width=size, height=size,
                         bg=BG2, highlightthickness=0, **kw)
        self._color  = color
        self._size   = size
        self._phase  = 0
        self._dot    = self.create_oval(2,2,size-2,size-2, fill=color, outline="")
        self._ring   = self.create_oval(0,0,size,size, outline=color, width=1)
        self._pulse()

    def _pulse(self):
        self._phase = (self._phase + 0.08) % (2 * math.pi)
        alpha_scale = (math.sin(self._phase) + 1) / 2
        r, g, b = self._hex_to_rgb(self._color)
        ring_color = self._mix_to_bg(r, g, b, alpha_scale * 0.8)
        self.itemconfig(self._ring, outline=ring_color)
        self.after(50, self._pulse)

    @staticmethod
    def _hex_to_rgb(h):
        h = h.lstrip("#")
        return tuple(int(h[i:i+2], 16) for i in (0,2,4))

    def _mix_to_bg(self, r, g, b, alpha):
        br, bg_, bb = self._hex_to_rgb(BG2)
        nr = int(br + (r - br) * alpha)
        ng = int(bg_ + (g - bg_) * alpha)
        nb = int(bb + (b - bb) * alpha)
        return f"#{nr:02x}{ng:02x}{nb:02x}"


# ══════════════════════════════════════════════════════════════════
#  STAR-FIELD BACKGROUND CANVAS
# ══════════════════════════════════════════════════════════════════
class StarField(tk.Canvas):
    """Slowly moving star particles — used on the home banner."""

    def __init__(self, parent, width, height, n_stars=60, **kw):
        super().__init__(parent, width=width, height=height,
                         bg=BG3, highlightthickness=0, **kw)
        self._w   = width
        self._h   = height
        import random
        self._stars = []
        for _ in range(n_stars):
            x  = random.uniform(0, width)
            y  = random.uniform(0, height)
            r  = random.uniform(0.5, 2)
            sp = random.uniform(0.1, 0.5)
            oid= self.create_oval(x-r,y-r,x+r,y+r, fill=TEXT2, outline="")
            self._stars.append({"oid": oid, "x": x, "y": y,
                                 "r": r, "sp": sp})
        self._animate()

    def _animate(self):
        for s in self._stars:
            s["x"] += s["sp"]
            if s["x"] > self._w + 4:
                s["x"] = -4
            self.coords(s["oid"],
                        s["x"]-s["r"], s["y"]-s["r"],
                        s["x"]+s["r"], s["y"]+s["r"])
        self.after(40, self._animate)


# ══════════════════════════════════════════════════════════════════
#  MAIN APP
# ══════════════════════════════════════════════════════════════════
class DotaTrackerPro(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("⚔  Dota Tracker Pro  v2")
        self.geometry("1300x820")
        self.minsize(1000, 660)
        self.configure(bg=BG)

        self._all_heroes: list  = []
        self._hero_map:   dict  = {}
        self._pending_imgs: list= []

        self._animator = Animator(self)

        self._apply_style()
        self._build_header()
        self._build_content()
        self._build_statusbar()

        self.show_home()

    # ── ttk style ─────────────────────────────────────────────────
    def _apply_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        common = {"background": BG, "foreground": TEXT, "font": ("Segoe UI", 9)}
        s.configure("TFrame",            background=BG)
        s.configure("TLabel",            **common)
        s.configure("TEntry",            fieldbackground=CARD, foreground=TEXT,
                    insertcolor=TEXT, bordercolor=BORDER, font=("Segoe UI", 10))
        s.configure("TCombobox",         fieldbackground=CARD, foreground=TEXT,
                    selectbackground=CARD, font=("Segoe UI", 9))
        s.map("TCombobox",               fieldbackground=[("readonly", CARD)])
        s.configure("Treeview",          background=CARD, foreground=TEXT,
                    fieldbackground=CARD, borderwidth=0, rowheight=28,
                    font=("Segoe UI", 9))
        s.configure("Treeview.Heading",  background=BG3, foreground=TEXT2,
                    font=("Segoe UI", 9, "bold"), relief="flat")
        s.map("Treeview",                background=[("selected", BG3)],
                                         foreground=[("selected", ACCENT)])
        s.configure("TScrollbar",        background=CARD2, troughcolor=BG2, borderwidth=0)
        s.configure("TNotebook",         background=BG, borderwidth=0)
        s.configure("TNotebook.Tab",     background=BG2, foreground=TEXT2,
                    font=("Segoe UI", 9), padding=[12,5])
        s.map("TNotebook.Tab",
              background=[("selected", BG3)],
              foreground=[("selected", TEXT)])

    # ── Header ────────────────────────────────────────────────────
    def _build_header(self):
        self._hdr = tk.Frame(self, bg=BG2, height=56)
        self._hdr.pack(fill="x")
        self._hdr.pack_propagate(False)

        logo = tk.Frame(self._hdr, bg=BG2)
        logo.pack(side="left", padx=14)
        tk.Label(logo, text="⚔", bg=BG2, fg=ACCENT,
                 font=("Segoe UI", 18, "bold")).pack(side="left")
        tk.Label(logo, text=" DOTA TRACKER", bg=BG2, fg=TEXT,
                 font=("Segoe UI", 12, "bold")).pack(side="left")
        tk.Label(logo, text=" PRO", bg=BG2, fg=ACCENT,
                 font=("Segoe UI", 12, "bold")).pack(side="left")

        nav_items = [
            ("🏠 Главная",    self.show_home),
            ("🧙 Герои",      self.show_heroes),
            ("🎮 Матчи",      self.show_matches),
            ("👤 Игроки",     self.show_players),
            ("🏆 Рейтинг",    self.show_rankings),
            ("🧠 Мета",       self.show_meta),
            ("🌐 Про-сцена",  self.show_pro_scene),
            ("📊 Инструменты",self.show_tools),
        ]
        self._nav_btns = {}
        for label, cmd in nav_items:
            btn = tk.Button(self._hdr, text=label, bg=BG2, fg=TEXT2,
                            activebackground=CARD, activeforeground=TEXT,
                            relief="flat", bd=0, padx=10, pady=16,
                            font=("Segoe UI", 9), cursor="hand2", command=cmd)
            btn.pack(side="left")
            self._nav_btns[label] = btn

        sf = tk.Frame(self._hdr, bg=BG2)
        sf.pack(side="right", padx=12)
        self.search_var = tk.StringVar()
        ent = tk.Entry(sf, textvariable=self.search_var, bg=CARD, fg=TEXT,
                       insertbackground=TEXT, relief="flat",
                       font=("Segoe UI", 9), width=20)
        ent.pack(side="left", ipady=5, padx=(0,6))
        ent.bind("<Return>", lambda _: self._do_search())
        tk.Button(sf, text="🔍", bg=ACCENT, fg="white",
                  relief="flat", font=("Segoe UI", 10, "bold"),
                  cursor="hand2", padx=8,
                  command=self._do_search).pack(side="left")

    def _set_nav(self, label):
        for lbl, btn in self._nav_btns.items():
            if lbl == label:
                btn.config(fg=ACCENT, bg=BG3)
            else:
                btn.config(fg=TEXT2, bg=BG2)

    # ── Content ───────────────────────────────────────────────────
    def _build_content(self):
        self.content = tk.Frame(self, bg=BG)
        self.content.pack(fill="both", expand=True)

    def _clear(self):
        for w in self.content.winfo_children():
            w.destroy()
        self._pending_imgs.clear()

    def _scrollable(self):
        canvas = tk.Canvas(self.content, bg=BG, highlightthickness=0)
        vbar   = ttk.Scrollbar(self.content, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vbar.set)
        vbar.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)
        frame  = tk.Frame(canvas, bg=BG)
        wid    = canvas.create_window((0,0), window=frame, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(wid, width=e.width))
        frame.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(-1*(e.delta//120), "units"))
        return canvas, frame

    def _scrollable_in(self, parent):
        canvas = tk.Canvas(parent, bg=BG, highlightthickness=0)
        vbar   = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vbar.set)
        vbar.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)
        frame  = tk.Frame(canvas, bg=BG)
        wid    = canvas.create_window((0,0), window=frame, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(wid, width=e.width))
        frame.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(-1*(e.delta//120), "units"))
        return canvas, frame

    # ── Status bar ────────────────────────────────────────────────
    def _build_statusbar(self):
        bar = tk.Frame(self, bg=BG2, height=24)
        bar.pack(fill="x", side="bottom")
        bar.pack_propagate(False)
        PulseDot(bar, GREEN, 10).pack(side="left", padx=(10,4), pady=7)
        self._status = tk.StringVar(value="Готов  •  OpenDota API")
        tk.Label(bar, textvariable=self._status, bg=BG2, fg=TEXT2,
                 font=("Segoe UI", 8)).pack(side="left")
        lnk = tk.Label(bar, text="opendota.com", bg=BG2, fg=BLUE,
                        font=("Segoe UI", 8, "underline"), cursor="hand2")
        lnk.pack(side="right", padx=10)
        lnk.bind("<Button-1>", lambda e: webbrowser.open("https://www.opendota.com"))

    def status(self, msg: str):
        self._status.set(msg)

    # ── Loading with spinner ──────────────────────────────────────
    def _loading(self, msg="Загрузка…"):
        self._clear()
        frame = tk.Frame(self.content, bg=BG)
        frame.place(relx=.5, rely=.5, anchor="center")
        spinner = LoadingSpinner(frame, size=64, color=ACCENT)
        spinner.pack()
        spinner.start()
        tk.Label(frame, text=msg, bg=BG, fg=TEXT2,
                 font=("Segoe UI", 13)).pack(pady=10)

    # ── Animated fade-in helper ───────────────────────────────────
    def _fade_in(self, widget, steps=12):
        """Simulate fade-in by sliding from bottom (translateY tweak)."""
        # tkinter doesn't support opacity, so we simulate with pack_propagate tricks
        # We achieve a slide-in effect via place geometry changes
        pass  # placeholder; actual animation below via Animator

    # ══════════════════════════════════════════════════════════════
    #  HOME
    # ══════════════════════════════════════════════════════════════
    def show_home(self):
        self._set_nav("🏠 Главная")
        self._loading("Загрузка данных…")
        threading.Thread(target=self._fetch_home, daemon=True).start()

    def _fetch_home(self):
        heroes = api_get("/heroStats") or []
        status = api_get("/status") or {}
        self.after(0, lambda: self._render_home(heroes, status))

    def _render_home(self, heroes, status_data):
        self._clear()
        if heroes:
            self._all_heroes = heroes
            self._hero_map   = {h["id"]: h for h in heroes}
        _, frame = self._scrollable()

        # ── Animated star banner ─────────────────────────────────
        banner_h = 110
        sf = StarField(frame, width=1260, height=banner_h, n_stars=80)
        sf.pack(fill="x")

        tk.Label(sf, text="⚔  Dota Tracker Pro", bg=BG3, fg=TEXT,
                 font=("Segoe UI", 22, "bold")).place(x=24, y=14)
        tk.Label(sf, text="Актуальная статистика  •  OpenDota API  •  Все эндпойнты",
                 bg=BG3, fg=TEXT2, font=("Segoe UI", 10)).place(x=24, y=52)

        # API Status row
        parser_c = status_data.get("analyzedThisDay", "?")
        matches_c= status_data.get("totalAvailableServerStats", "?")
        user_c   = status_data.get("openDotaApiHits", "?")
        row_frame = tk.Frame(frame, bg=BG2)
        row_frame.pack(fill="x", padx=0, pady=0)
        for label, val, col in [
            ("🟢 API онлайн", "OpenDota", GREEN),
            ("📊 Проанализировано сегодня", str(parser_c), ACCENT2),
            ("🔢 Запросов API", str(user_c), BLUE),
        ]:
            f = tk.Frame(row_frame, bg=BG2)
            f.pack(side="left", padx=20, pady=8)
            tk.Label(f, text=label, bg=BG2, fg=TEXT2,
                     font=("Segoe UI", 8)).pack(anchor="w")
            tk.Label(f, text=val, bg=BG2, fg=col,
                     font=("Segoe UI", 11, "bold")).pack(anchor="w")

        def section(title):
            tk.Label(frame, text=title, bg=BG, fg=TEXT,
                     font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=20, pady=(16,4))

        section("📈  Топ по винрейту  (Legend+)")
        top_wr = sorted(
            [h for h in heroes if h.get("8_pick",0) > 500],
            key=lambda h: h["8_win"]/max(h["8_pick"],1), reverse=True)[:10]
        self._hero_cards(frame, top_wr, "8_win", "8_pick")

        section("🔥  Самые популярные герои")
        popular = sorted(heroes, key=lambda h: h.get("8_pick",0), reverse=True)[:10]
        self._hero_cards(frame, popular, "8_win", "8_pick")

        section("🎯  Топ в про-сцене")
        pro = sorted(
            [h for h in heroes if h.get("pro_pick",0) > 20],
            key=lambda h: h["pro_win"]/max(h["pro_pick"],1), reverse=True)[:10]
        self._hero_cards(frame, pro, "pro_win", "pro_pick")

        self.status(f"Главная загружена  —  {len(heroes)} героев")

    # ── Hero card grid ────────────────────────────────────────────
    def _hero_cards(self, parent, heroes, wk, pk):
        grid = tk.Frame(parent, bg=BG)
        grid.pack(fill="x", padx=20, pady=(0,4))
        for col, h in enumerate(heroes):
            picks = h.get(pk, 0)
            wins  = h.get(wk, 0)
            wr    = wins/picks*100 if picks else 0
            name  = h.get("localized_name","?")
            slug  = hero_url_name(h)
            hid   = h.get("id")
            attr  = h.get("primary_attr","str")

            card = tk.Frame(grid, bg=CARD, width=110,
                            highlightbackground=BORDER, highlightthickness=1,
                            cursor="hand2")
            card.grid(row=0, column=col, padx=4, pady=2, sticky="nsew")
            grid.columnconfigure(col, weight=1)
            card.pack_propagate(False)

            img_lbl = tk.Label(card, bg=CARD, width=110, height=45)
            img_lbl.pack()
            def _set_img(photo, lbl=img_lbl):
                if photo:
                    lbl.config(image=photo)
                    lbl._photo = photo
                    self._pending_imgs.append(photo)
            get_hero_image_async(slug, (110,45), "horz",
                                 lambda p, cb=_set_img: self.after(0, lambda: cb(p)))

            tk.Frame(card, bg=ATTR_COLOR.get(attr,BORDER), height=3).pack(fill="x")
            tk.Label(card, text=name[:13], bg=CARD, fg=TEXT,
                     font=("Segoe UI", 8, "bold"), wraplength=105).pack(pady=(4,0), padx=3)
            tk.Label(card, text=f"{wr:.1f}%", bg=CARD,
                     fg=color_wr(wr), font=("Segoe UI", 11, "bold")).pack()
            tk.Label(card, text=f"{picks:,}", bg=CARD, fg=TEXT2,
                     font=("Segoe UI", 7)).pack(pady=(0,6))

            for w in card.winfo_children()+[card]:
                w.bind("<Button-1>", lambda e, hid=hid: self._open_hero(hid))
            card.bind("<Enter>", lambda e,c=card: c.config(highlightbackground=ACCENT, bg=CARD2))
            card.bind("<Leave>", lambda e,c=card: c.config(highlightbackground=BORDER, bg=CARD))

    # ══════════════════════════════════════════════════════════════
    #  HEROES
    # ══════════════════════════════════════════════════════════════
    def show_heroes(self):
        self._set_nav("🧙 Герои")
        if self._all_heroes:
            self._render_heroes(self._all_heroes)
        else:
            self._loading("Загрузка героев…")
            threading.Thread(target=self._fetch_heroes, daemon=True).start()

    def _fetch_heroes(self):
        data = api_get("/heroStats") or []
        self.after(0, lambda: self._render_heroes(data))

    def _render_heroes(self, heroes):
        self._clear()
        if heroes:
            self._all_heroes = heroes
            self._hero_map   = {h["id"]: h for h in heroes}

        bar = tk.Frame(self.content, bg=BG2, height=48)
        bar.pack(fill="x"); bar.pack_propagate(False)
        tk.Label(bar, text="🧙  Герои Dota 2", bg=BG2, fg=TEXT,
                 font=("Segoe UI", 12, "bold")).pack(side="left", padx=16)
        self._hrole = tk.StringVar(value="All")
        self._hsort = tk.StringVar(value="Winrate")
        self._hview = tk.StringVar(value="Grid")
        for txt, var, vals in [
            ("Роль:", self._hrole, ROLES),
            ("Сорт:", self._hsort, ["Имя","Winrate","Пикрейт","Pro WR"]),
            ("Вид:",  self._hview, ["Grid","Таблица"]),
        ]:
            tk.Label(bar, text=txt, bg=BG2, fg=TEXT2,
                     font=("Segoe UI", 9)).pack(side="left", padx=(10,3))
            ttk.Combobox(bar, textvariable=var, values=vals,
                         state="readonly", width=11).pack(side="left")
        tk.Button(bar, text="Применить", bg=ACCENT, fg="white",
                  relief="flat", font=("Segoe UI", 9, "bold"),
                  cursor="hand2", padx=10,
                  command=lambda: self._apply_hfilter(heroes)
                  ).pack(side="left", padx=10)
        tk.Label(bar, text=f"{len(heroes)} героев", bg=BG2, fg=TEXT2,
                 font=("Segoe UI", 9)).pack(side="right", padx=16)

        self._hero_view_frame = tk.Frame(self.content, bg=BG)
        self._hero_view_frame.pack(fill="both", expand=True)
        self._draw_hero_grid(heroes)

    def _apply_hfilter(self, heroes):
        role = self._hrole.get()
        sort = self._hsort.get()
        view = self._hview.get()
        filt = heroes if role == "All" else \
               [h for h in heroes if role in h.get("roles",[])]
        key_map = {
            "Имя":     lambda h: h.get("localized_name",""),
            "Winrate": lambda h: -(h.get("8_win",0)/max(h.get("8_pick",1),1)),
            "Пикрейт": lambda h: -h.get("8_pick",0),
            "Pro WR":  lambda h: -(h.get("pro_win",0)/max(h.get("pro_pick",1),1)),
        }
        filt = sorted(filt, key=key_map.get(sort, lambda h: h.get("localized_name","")))
        for w in self._hero_view_frame.winfo_children():
            w.destroy()
        if view == "Grid":
            self._draw_hero_grid(filt)
        else:
            self._draw_hero_table(filt)

    def _draw_hero_grid(self, heroes):
        _, frame = self._scrollable_in(self._hero_view_frame)
        cols = 7
        for idx, h in enumerate(heroes):
            picks = h.get("8_pick",0)
            wins  = h.get("8_win",0)
            wr    = wins/picks*100 if picks else 0
            slug  = hero_url_name(h)
            attr  = h.get("primary_attr","str")
            hid   = h.get("id")
            name  = h.get("localized_name","?")
            row, col = divmod(idx, cols)
            card = tk.Frame(frame, bg=CARD, width=148, height=130,
                            highlightbackground=BORDER, highlightthickness=1,
                            cursor="hand2")
            card.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")
            frame.columnconfigure(col, weight=1)
            card.pack_propagate(False)
            img_lbl = tk.Label(card, bg=CARD, width=148, height=64)
            img_lbl.pack()
            def _set(p, lbl=img_lbl):
                if p: lbl.config(image=p); lbl._p=p; self._pending_imgs.append(p)
            get_hero_image_async(slug, (148,64), "horz",
                                 lambda p, cb=_set: self.after(0, lambda: cb(p)))
            tk.Frame(card, bg=ATTR_COLOR.get(attr,BORDER), height=2).pack(fill="x")
            tk.Label(card, text=name[:15], bg=CARD, fg=TEXT,
                     font=("Segoe UI", 8, "bold")).pack(pady=(3,0))
            tk.Label(card, text=f"{wr:.1f}%  WR", bg=CARD,
                     fg=color_wr(wr), font=("Segoe UI", 9, "bold")).pack()
            tk.Label(card, text=f"{picks:,} picks", bg=CARD,
                     fg=TEXT2, font=("Segoe UI", 7)).pack()
            for w in card.winfo_children()+[card]:
                w.bind("<Button-1>", lambda e, hid=hid: self._open_hero(hid))
            card.bind("<Enter>", lambda e,c=card: c.config(bg=CARD2,highlightbackground=ACCENT))
            card.bind("<Leave>", lambda e,c=card: c.config(bg=CARD,highlightbackground=BORDER))
        self.status(f"Герои: {len(heroes)}")

    def _draw_hero_table(self, heroes):
        cols = ("Герой","Атр","Роли","WR (Legend+)","Пики","Pro WR","Pro Пики")
        widths = [160,40,220,110,90,110,90]
        tree = ttk.Treeview(self._hero_view_frame, columns=cols,
                            show="headings", selectmode="browse")
        for c, w in zip(cols, widths):
            tree.heading(c, text=c)
            tree.column(c, width=w, anchor="w" if c in ("Герой","Роли") else "center")
        sb = ttk.Scrollbar(self._hero_view_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); tree.pack(fill="both", expand=True)
        for i, h in enumerate(heroes):
            picks = h.get("8_pick",0); wins=h.get("8_win",0)
            wr    = f"{wins/picks*100:.1f}%" if picks else "—"
            pp    = h.get("pro_pick",0); pw=h.get("pro_win",0)
            pwr   = f"{pw/pp*100:.1f}%" if pp else "—"
            roles = ", ".join(h.get("roles",[]))[:35]
            attr  = ATTR_LABEL.get(h.get("primary_attr","?"),"?")
            tree.insert("","end", iid=str(h["id"]),
                        values=(h.get("localized_name","?"),attr,roles,
                                wr,f"{picks:,}",pwr,f"{pp:,}"),
                        tags=("odd" if i%2 else "even",))
        tree.tag_configure("odd",  background=CARD)
        tree.tag_configure("even", background=BG2)
        tree.bind("<Double-1>", lambda e: self._open_hero(
            int(tree.focus()) if tree.focus() else None))

    # ── Hero detail ───────────────────────────────────────────────
    def _open_hero(self, hero_id):
        if not hero_id: return
        hero = self._hero_map.get(hero_id)
        name = hero.get("localized_name","?") if hero else f"#{hero_id}"
        self._loading(f"Загрузка {name}…")
        threading.Thread(target=self._fetch_hero_detail,
                         args=(hero_id,), daemon=True).start()

    def _fetch_hero_detail(self, hid):
        matchups     = api_get(f"/heroes/{hid}/matchups")     or []
        durations    = api_get(f"/heroes/{hid}/durations")    or []
        players_top  = api_get(f"/heroes/{hid}/players")      or []
        item_pop     = api_get(f"/heroes/{hid}/itemPopularity") or {}
        self.after(0, lambda: self._render_hero_detail(hid, matchups, durations,
                                                        players_top, item_pop))

    def _render_hero_detail(self, hid, matchups, durations, players_top, item_pop):
        self._clear()
        hero  = self._hero_map.get(hid, {})
        name  = hero.get("localized_name","?")
        slug  = hero_url_name(hero)
        attr  = hero.get("primary_attr","str")
        roles = hero.get("roles",[])
        picks = hero.get("8_pick",0); wins=hero.get("8_win",0)
        wr    = wins/picks*100 if picks else 0

        tk.Button(self.content, text="← Назад к героям", bg=BG, fg=ACCENT,
                  relief="flat", font=("Segoe UI", 9), cursor="hand2",
                  command=self.show_heroes).pack(anchor="w", padx=12, pady=6)

        top = tk.Frame(self.content, bg=CARD,
                       highlightbackground=BORDER, highlightthickness=1)
        top.pack(fill="x", padx=16, pady=(0,12))

        img_lbl = tk.Label(top, bg=CARD, width=256, height=110)
        img_lbl.grid(row=0, column=0, rowspan=4, padx=16, pady=12, sticky="nw")
        def _set_big(p):
            if p: img_lbl.config(image=p); img_lbl._p=p; self._pending_imgs.append(p)
        get_hero_image_async(slug, (256,110), "horz",
                             lambda p: self.after(0, lambda: _set_big(p)))

        tk.Frame(top, bg=ATTR_COLOR.get(attr,BORDER), width=6).grid(
            row=0, column=1, rowspan=4, sticky="ns", pady=6)
        tk.Label(top, text=name, bg=CARD, fg=TEXT,
                 font=("Segoe UI", 20, "bold")).grid(row=0,column=2,sticky="w",padx=16,pady=(14,4))
        tk.Label(top, text=f"{ATTR_LABEL.get(attr,'?')}  •  {', '.join(roles)}",
                 bg=CARD, fg=TEXT2, font=("Segoe UI", 10)).grid(row=1,column=2,sticky="w",padx=16)

        sf = tk.Frame(top, bg=CARD)
        sf.grid(row=2, column=2, sticky="w", padx=16, pady=8)
        for i,(lbl,val,col) in enumerate([
            ("WR (Legend+)", f"{wr:.2f}%",         color_wr(wr)),
            ("Пики",         f"{picks:,}",          ACCENT2),
            ("Выигрышей",    f"{wins:,}",            GREEN),
            ("Pro Пики",     f"{hero.get('pro_pick',0):,}", BLUE),
        ]):
            sf2 = tk.Frame(sf, bg=BG3, padx=12, pady=8)
            sf2.grid(row=0, column=i, padx=6)
            tk.Label(sf2, text=val, bg=BG3, fg=col,
                     font=("Segoe UI", 14, "bold")).pack()
            tk.Label(sf2, text=lbl, bg=BG3, fg=TEXT2,
                     font=("Segoe UI", 8)).pack()

        # Animated WR bar
        wr_bar_frame = tk.Frame(top, bg=CARD)
        wr_bar_frame.grid(row=3, column=2, sticky="w", padx=16, pady=(0,8))
        tk.Label(wr_bar_frame, text="Winrate: ", bg=CARD, fg=TEXT2,
                 font=("Segoe UI", 8)).pack(side="left")
        abar = AnimBar(wr_bar_frame, width=200, height=8, color=color_wr(wr))
        abar.pack(side="left")
        self.after(300, lambda: abar.set_value(wr/100, self._animator))

        tk.Label(top, text="").grid(row=4, column=0, pady=4)

        nb = ttk.Notebook(self.content)
        nb.pack(fill="both", expand=True, padx=16, pady=4)

        # Tab: Matchups
        mf = tk.Frame(nb, bg=BG); nb.add(mf, text="⚔ Матчапы")
        if matchups:
            cols = ("Герой","Игр","Победы","WR %")
            tree = ttk.Treeview(mf, columns=cols, show="headings")
            for c, w in zip(cols, [200,100,100,100]):
                tree.heading(c, text=c)
                tree.column(c, width=w, anchor="center" if c!="Герой" else "w")
            sb = ttk.Scrollbar(mf, orient="vertical", command=tree.yview)
            tree.configure(yscrollcommand=sb.set)
            sb.pack(side="right",fill="y"); tree.pack(fill="both",expand=True)
            for m in sorted(matchups, key=lambda x: x.get("games_played",0), reverse=True)[:60]:
                g=m.get("games_played",0); mw=m.get("wins",0)
                mwr=f"{mw/g*100:.1f}%" if g else "—"
                vh=self._hero_map.get(m.get("hero_id"))
                vn=vh.get("localized_name","?") if vh else f"ID {m.get('hero_id')}"
                tree.insert("","end", values=(vn,g,mw,mwr))

        # Tab: Durations
        df = tk.Frame(nb, bg=BG); nb.add(df, text="⏱ По длительности")
        if durations:
            cols2 = ("Минуты","Игр","Победы","WR %")
            tree2 = ttk.Treeview(df, columns=cols2, show="headings")
            for c, w in zip(cols2, [130,130,130,130]):
                tree2.heading(c, text=c); tree2.column(c, width=w, anchor="center")
            sb2=ttk.Scrollbar(df,orient="vertical",command=tree2.yview)
            tree2.configure(yscrollcommand=sb2.set)
            sb2.pack(side="right",fill="y"); tree2.pack(fill="both",expand=True)
            for d in durations:
                g=d.get("games_played",0); w2=d.get("wins",0)
                tree2.insert("","end",values=(d.get("duration_bin","?"),g,w2,
                                              f"{w2/g*100:.1f}%" if g else "—"))

        # Tab: Top players
        pf = tk.Frame(nb, bg=BG); nb.add(pf, text="🏅 Топ игроки")
        if players_top:
            cols3 = ("Account ID","Публичные матчи","Победы","WR %")
            tree3 = ttk.Treeview(pf, columns=cols3, show="headings")
            for c, w in zip(cols3, [150,150,100,100]):
                tree3.heading(c,text=c); tree3.column(c,width=w,anchor="center")
            sb3=ttk.Scrollbar(pf,orient="vertical",command=tree3.yview)
            tree3.configure(yscrollcommand=sb3.set)
            sb3.pack(side="right",fill="y"); tree3.pack(fill="both",expand=True)
            for p in players_top[:50]:
                g=p.get("games_played",0); w2=p.get("wins",0)
                tree3.insert("","end",values=(p.get("account_id","?"),g,w2,
                                              f"{w2/g*100:.1f}%" if g else "—"))

        # Tab: Item popularity
        ipf = tk.Frame(nb, bg=BG); nb.add(ipf, text="🛒 Предметы")
        if item_pop:
            cols4=("Предмет (ID)","Матчи (старт)","Матчи (финал)")
            tree4=ttk.Treeview(ipf,columns=cols4,show="headings")
            for c,w in zip(cols4,[200,160,160]):
                tree4.heading(c,text=c); tree4.column(c,width=w,anchor="center")
            sb4=ttk.Scrollbar(ipf,orient="vertical",command=tree4.yview)
            tree4.configure(yscrollcommand=sb4.set)
            sb4.pack(side="right",fill="y"); tree4.pack(fill="both",expand=True)
            # item_pop has keys: early_game_items, late_game_items etc
            all_items = {}
            for phase, items in item_pop.items():
                if isinstance(items, dict):
                    for item_id, cnt in items.items():
                        if item_id not in all_items:
                            all_items[item_id] = {"start":0,"end":0}
                        if "early" in phase or "start" in phase:
                            all_items[item_id]["start"] += cnt
                        else:
                            all_items[item_id]["end"] += cnt
            for item_id, counts in sorted(all_items.items(),
                                          key=lambda x: x[1]["end"], reverse=True)[:40]:
                tree4.insert("","end",values=(
                    item_id, counts["start"], counts["end"]))

        self.status(f"Герой: {name}  |  WR {wr:.1f}%  |  {picks:,} пиков")

    # ══════════════════════════════════════════════════════════════
    #  MATCHES
    # ══════════════════════════════════════════════════════════════
    def show_matches(self):
        self._set_nav("🎮 Матчи")
        self._render_matches_ui()

    def _render_matches_ui(self):
        self._clear()
        bar = tk.Frame(self.content, bg=BG2, height=50)
        bar.pack(fill="x"); bar.pack_propagate(False)
        tk.Label(bar, text="🎮  Матчи OpenDota", bg=BG2, fg=TEXT,
                 font=("Segoe UI", 12, "bold")).pack(side="left", padx=16)

        self._match_mode = tk.StringVar(value="Публичные")
        ttk.Combobox(bar, textvariable=self._match_mode,
                     values=["Публичные","Про-матчи","Проанализированные"],
                     state="readonly", width=18).pack(side="left", padx=8)

        self._match_id_var = tk.StringVar()
        tk.Entry(bar, textvariable=self._match_id_var, bg=CARD, fg=TEXT,
                 insertbackground=TEXT, relief="flat",
                 font=("Segoe UI", 9), width=18,
                 ).pack(side="left", ipady=4, padx=(8,4))
        tk.Label(bar, text="← Match ID", bg=BG2, fg=TEXT2,
                 font=("Segoe UI", 8)).pack(side="left")
        tk.Button(bar, text="🔍 Матч", bg=BG3, fg=ACCENT,
                  relief="flat", font=("Segoe UI", 9), cursor="hand2",
                  command=self._fetch_single_match).pack(side="left", padx=6)
        tk.Button(bar, text="🔄 Обновить", bg=ACCENT, fg="white",
                  relief="flat", font=("Segoe UI", 9, "bold"),
                  cursor="hand2", padx=10,
                  command=self._load_match_list).pack(side="right", padx=12)

        self._match_tree_frame = tk.Frame(self.content, bg=BG)
        self._match_tree_frame.pack(fill="both", expand=True)
        self._load_match_list()

    def _load_match_list(self):
        for w in self._match_tree_frame.winfo_children():
            w.destroy()
        spinner = LoadingSpinner(self._match_tree_frame, 48)
        spinner.place(relx=.5, rely=.5, anchor="center")
        spinner.start()
        mode = self._match_mode.get()
        def fetch():
            if mode == "Публичные":
                data = api_get("/publicMatches", {"mmr_ascending": 0}) or []
                self.after(0, lambda: self._render_match_list(data, spinner))
            elif mode == "Про-матчи":
                data = api_get("/proMatches") or []
                self.after(0, lambda: self._render_match_list(data, spinner, pro=True))
            else:
                data = api_get("/parsedMatches") or []
                self.after(0, lambda: self._render_match_list(data, spinner))
        threading.Thread(target=fetch, daemon=True).start()

    def _render_match_list(self, matches, spinner, pro=False):
        spinner.stop()
        for w in self._match_tree_frame.winfo_children():
            w.destroy()
        if pro:
            cols   = ("Match ID","Лига","Radiant","Dire","Длит.","Результат","Дата")
            widths = [120,140,160,160,90,110,130]
        else:
            cols   = ("Match ID","Режим","Длит.","MMR","Результат","Дата")
            widths = [130,130,90,90,110,140]
        tree = ttk.Treeview(self._match_tree_frame, columns=cols, show="headings")
        for c, w in zip(cols, widths):
            tree.heading(c, text=c); tree.column(c, width=w, anchor="center")
        sb = ttk.Scrollbar(self._match_tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right",fill="y"); tree.pack(fill="both",expand=True)
        tree.tag_configure("win",  foreground=GREEN)
        tree.tag_configure("loss", foreground=RED)
        for m in matches:
            rwin = m.get("radiant_win")
            tag  = "win" if rwin else "loss"
            if pro:
                tree.insert("","end", tags=(tag,), values=(
                    m.get("match_id","?"),
                    m.get("league",{}).get("name","?") if isinstance(m.get("league"),dict) else "?",
                    m.get("radiant_name","Radiant"),
                    m.get("dire_name","Dire"),
                    fmt_dur(m.get("duration",0)),
                    "✅ Radiant" if rwin else "❌ Dire",
                    fmt_ago(m.get("start_time",0))
                ))
            else:
                tree.insert("","end", tags=(tag,), values=(
                    m.get("match_id","?"),
                    MODES.get(m.get("game_mode",0), str(m.get("game_mode",0))),
                    fmt_dur(m.get("duration",0)),
                    m.get("avg_mmr") or "?",
                    "✅ Radiant" if rwin else "❌ Dire",
                    fmt_ago(m.get("start_time",0))
                ))
        tree.bind("<Double-1>", lambda e: webbrowser.open(
            f"https://www.opendota.com/matches/{tree.item(tree.focus())['values'][0]}"
        ) if tree.focus() else None)
        self.status(f"Загружено {len(matches)} матчей")

    def _fetch_single_match(self):
        mid = self._match_id_var.get().strip()
        if not mid or not mid.isdigit():
            return
        self._loading(f"Загрузка матча {mid}…")
        def fetch():
            data = api_get(f"/matches/{mid}")
            self.after(0, lambda: self._render_single_match(mid, data))
        threading.Thread(target=fetch, daemon=True).start()

    def _render_single_match(self, mid, data):
        self._clear()
        if not data:
            tk.Label(self.content, text=f"Матч {mid} не найден.", bg=BG, fg=RED,
                     font=("Segoe UI", 11)).pack(pady=40)
            return
        tk.Button(self.content, text="← Назад к матчам", bg=BG, fg=ACCENT,
                  relief="flat", font=("Segoe UI", 9), cursor="hand2",
                  command=self.show_matches).pack(anchor="w", padx=12, pady=6)
        # Info card
        card = tk.Frame(self.content, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="x", padx=16, pady=(0,10))
        rwin = data.get("radiant_win")
        tk.Label(card, text=f"Матч #{mid}  —  {'✅ Radiant победил' if rwin else '❌ Dire победил'}",
                 bg=CARD, fg=GREEN if rwin else RED,
                 font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=16, pady=(12,4))
        info_row = tk.Frame(card, bg=CARD)
        info_row.pack(anchor="w", padx=16, pady=(0,12))
        for lbl, val in [
            ("Длительность", fmt_dur(data.get("duration",0))),
            ("Режим", MODES.get(data.get("game_mode",0),"?")),
            ("Лобби", str(data.get("lobby_type","?"))),
            ("Дата", fmt_ago(data.get("start_time",0))),
            ("Серия", str(data.get("series_id","?"))),
        ]:
            f=tk.Frame(info_row, bg=BG3, padx=10, pady=6)
            f.pack(side="left", padx=4)
            tk.Label(f, text=val, bg=BG3, fg=TEXT, font=("Segoe UI", 11,"bold")).pack()
            tk.Label(f, text=lbl, bg=BG3, fg=TEXT2, font=("Segoe UI", 8)).pack()
        # Players
        nb = ttk.Notebook(self.content)
        nb.pack(fill="both", expand=True, padx=12)
        for side_name, side_slots in [("🔵 Radiant", range(0,5)),
                                       ("🔴 Dire",    range(128,133))]:
            frm = tk.Frame(nb, bg=BG); nb.add(frm, text=side_name)
            cols = ("Герой","K","D","A","LH","Gold","XP","HD","TD")
            ws   = [160,50,50,50,70,90,90,90,90]
            tree = ttk.Treeview(frm, columns=cols, show="headings")
            for c,w in zip(cols,ws):
                tree.heading(c,text=c); tree.column(c,width=w,anchor="center" if c!="Герой" else "w")
            sb=ttk.Scrollbar(frm,orient="vertical",command=tree.yview)
            tree.configure(yscrollcommand=sb.set)
            sb.pack(side="right",fill="y"); tree.pack(fill="both",expand=True)
            for pl in data.get("players",[]):
                if pl.get("player_slot") not in side_slots: continue
                h = self._hero_map.get(pl.get("hero_id"))
                hn = h.get("localized_name","?") if h else f"ID {pl.get('hero_id')}"
                tree.insert("","end", values=(
                    hn,
                    pl.get("kills","?"), pl.get("deaths","?"), pl.get("assists","?"),
                    pl.get("last_hits","?"),
                    pl.get("gold_per_min","?"), pl.get("xp_per_min","?"),
                    pl.get("hero_damage","?"), pl.get("tower_damage","?"),
                ))
        self.status(f"Матч {mid} загружен")

    # ══════════════════════════════════════════════════════════════
    #  PLAYERS
    # ══════════════════════════════════════════════════════════════
    def show_players(self):
        self._set_nav("👤 Игроки")
        self._render_player_form()

    def _render_player_form(self, notice=""):
        self._clear()
        frame = tk.Frame(self.content, bg=BG)
        frame.place(relx=.5, rely=.4, anchor="center")
        tk.Label(frame, text="👤  Поиск игрока", bg=BG, fg=TEXT,
                 font=("Segoe UI", 20, "bold")).pack(pady=(0,8))
        tk.Label(frame, text="Steam ID (32 или 64-бит) или имя профиля",
                 bg=BG, fg=TEXT2, font=("Segoe UI", 10)).pack()
        if notice:
            tk.Label(frame, text=notice, bg=BG, fg=RED, font=("Segoe UI",9)).pack(pady=4)
        ef = tk.Frame(frame, bg=BG)
        ef.pack(pady=14)
        self.player_id_var = tk.StringVar()
        e = tk.Entry(ef, textvariable=self.player_id_var, bg=CARD, fg=TEXT,
                     insertbackground=TEXT, relief="flat",
                     font=("Segoe UI", 12), width=28)
        e.pack(side="left", ipady=7, padx=(0,8))
        e.bind("<Return>", lambda _: self._do_player_search())
        e.focus_set()
        tk.Button(ef, text="🔍 Найти", bg=ACCENT, fg="white",
                  relief="flat", font=("Segoe UI", 10, "bold"),
                  cursor="hand2", padx=14,
                  command=self._do_player_search).pack(side="left")
        tk.Label(frame, text="Примеры: 87287966  •  76561198047553694",
                 bg=BG, fg=TEXT2, font=("Segoe UI", 9)).pack(pady=8)

    def _do_player_search(self):
        raw = self.player_id_var.get().strip()
        if not raw: return
        if raw.isdigit():
            sid = int(raw)
            if sid > 76561197960265728: sid -= 76561197960265728
            self._loading(f"Загрузка игрока {sid}…")
            threading.Thread(target=self._fetch_player, args=(sid,), daemon=True).start()
        else:
            self._loading(f"Поиск '{raw}'…")
            threading.Thread(target=self._search_by_name, args=(raw,), daemon=True).start()

    def _search_by_name(self, q):
        results = api_get("/search", params={"q": q}) or []
        self.after(0, lambda: self._render_search_results(q, results))

    def _render_search_results(self, q, results):
        self._clear()
        tk.Label(self.content, text=f"🔍  Результаты: {q}", bg=BG, fg=TEXT,
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=16, pady=12)
        if not results:
            tk.Label(self.content, text="Игроки не найдены.", bg=BG, fg=TEXT2,
                     font=("Segoe UI", 10)).pack(pady=20)
            return
        cols = ("Account ID","Имя","Последний матч","Схожесть")
        tree = ttk.Treeview(self.content, columns=cols, show="headings")
        for c in cols:
            tree.heading(c,text=c); tree.column(c, width=160, anchor="center")
        sb=ttk.Scrollbar(self.content,orient="vertical",command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right",fill="y"); tree.pack(fill="both",expand=True,padx=12)
        for r in results[:40]:
            tree.insert("","end", iid=str(r.get("account_id","")),
                        values=(r.get("account_id","?"),
                                r.get("personaname","?"),
                                fmt_ago(r.get("last_match_time",0)),
                                f"{r.get('similarity',0):.2f}"))
        def on_pick(e):
            sel = tree.focus()
            if sel:
                self._loading(f"Загрузка {sel}…")
                threading.Thread(target=self._fetch_player,
                                 args=(int(sel),), daemon=True).start()
        tree.bind("<Double-1>", on_pick)
        self.status(f"Найдено {len(results)} игроков для '{q}'")

    def _fetch_player(self, sid):
        profile = api_get(f"/players/{sid}")
        wl      = api_get(f"/players/{sid}/wl")
        recents = api_get(f"/players/{sid}/recentMatches") or []
        heroes_p= api_get(f"/players/{sid}/heroes")       or []
        peers   = api_get(f"/players/{sid}/peers")         or []
        totals  = api_get(f"/players/{sid}/totals")        or []
        counts  = api_get(f"/players/{sid}/counts")        or {}
        rankings= api_get(f"/players/{sid}/rankings")      or []
        self.after(0, lambda: self._render_player(
            sid, profile, wl, recents, heroes_p, peers, totals, counts, rankings))

    def _render_player(self, sid, profile, wl, recents, heroes_p, peers,
                       totals, counts, rankings):
        self._clear()
        tk.Button(self.content, text="← Назад", bg=BG, fg=ACCENT,
                  relief="flat", font=("Segoe UI", 9), cursor="hand2",
                  command=self._render_player_form).pack(anchor="w", padx=12, pady=6)
        if not profile or "error" in (profile or {}):
            tk.Label(self.content, text="Игрок не найден или профиль закрыт.",
                     bg=BG, fg=RED, font=("Segoe UI", 11)).pack(pady=40)
            return

        p     = profile.get("profile", {})
        name  = p.get("personaname","Unknown")
        wins  = (wl or {}).get("win",0)
        losses= (wl or {}).get("lose",0)
        total = wins+losses
        wr    = f"{wins/total*100:.1f}%" if total else "—"
        mmr   = profile.get("mmr_estimate",{}).get("estimate","?")
        rank  = profile.get("rank_tier","—")

        card = tk.Frame(self.content, bg=CARD,
                        highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="x", padx=16, pady=(0,12))
        tk.Label(card, text=f"🎮  {name}", bg=CARD, fg=TEXT,
                 font=("Segoe UI", 16, "bold")).grid(
                 row=0,column=0,sticky="w",padx=16,pady=(14,6),columnspan=8)
        for i,(k,v,c) in enumerate([
            ("Steam ID",  str(sid),   TEXT),
            ("Rank",      str(rank),  ACCENT2),
            ("Est. MMR",  str(mmr),   ACCENT),
            ("Победы",    str(wins),  GREEN),
            ("Поражений", str(losses),RED),
            ("WR",        wr,         color_wr(float(wr[:-1]) if wr!="—" else 50)),
        ]):
            col_off = i*2
            tk.Label(card,text=k+":",bg=CARD,fg=TEXT2,font=("Segoe UI",9)).grid(
                row=1,column=col_off,sticky="w",padx=(16,2),pady=4)
            tk.Label(card,text=v,bg=CARD,fg=c,font=("Segoe UI",10,"bold")).grid(
                row=1,column=col_off+1,sticky="w",padx=(0,12),pady=4)

        # Animated WR bar
        wr_row = tk.Frame(card, bg=CARD)
        wr_row.grid(row=2, column=0, columnspan=8, sticky="w", padx=16, pady=(0,4))
        tk.Label(wr_row, text="WR: ", bg=CARD, fg=TEXT2, font=("Segoe UI",8)).pack(side="left")
        p_bar = AnimBar(wr_row, width=240, height=8, color=color_wr(float(wr[:-1]) if wr!="—" else 50))
        p_bar.pack(side="left")
        wr_num = float(wr[:-1]) if wr!="—" else 50
        self.after(400, lambda: p_bar.set_value(wr_num/100, self._animator))

        url = p.get("profileurl","")
        if url:
            tk.Button(card, text="↗ Steam", bg=BG3, fg=ACCENT,
                      relief="flat", font=("Segoe UI", 9), cursor="hand2",
                      command=lambda: webbrowser.open(url)).grid(
                      row=3,column=0,columnspan=3,sticky="w",padx=16,pady=(4,14))
        tk.Button(card, text="↗ OpenDota", bg=BG3, fg=BLUE,
                  relief="flat", font=("Segoe UI", 9), cursor="hand2",
                  command=lambda: webbrowser.open(f"https://www.opendota.com/players/{sid}")
                  ).grid(row=3,column=3,columnspan=3,sticky="w",padx=4,pady=(4,14))
        tk.Label(card,text="").grid(row=4,column=0,pady=2)

        nb = ttk.Notebook(self.content)
        nb.pack(fill="both", expand=True, padx=12)

        # Recent matches
        rmf = tk.Frame(nb, bg=BG); nb.add(rmf, text="🎮 Последние матчи")
        if recents:
            cols = ("Герой","Рез","K","D","A","Длит.","Режим","Дата")
            ws   = [150,60,50,50,50,90,110,120]
            tree = ttk.Treeview(rmf, columns=cols, show="headings")
            for c,w in zip(cols,ws):
                tree.heading(c,text=c)
                tree.column(c,width=w,anchor="w" if c=="Герой" else "center")
            sb=ttk.Scrollbar(rmf,orient="vertical",command=tree.yview)
            tree.configure(yscrollcommand=sb.set); sb.pack(side="right",fill="y")
            tree.pack(fill="both",expand=True)
            tree.tag_configure("win", foreground=GREEN)
            tree.tag_configure("loss",foreground=RED)
            for m in recents:
                won = m.get("radiant_win") == (m.get("player_slot",0) < 128)
                h   = self._hero_map.get(m.get("hero_id"))
                hn  = h.get("localized_name","?") if h else f"ID {m.get('hero_id')}"
                tree.insert("","end",tags=("win" if won else "loss",),values=(
                    hn,"✅" if won else "❌",
                    m.get("kills","?"),m.get("deaths","?"),m.get("assists","?"),
                    fmt_dur(m.get("duration",0)),
                    MODES.get(m.get("game_mode",0),str(m.get("game_mode","?"))),
                    fmt_ago(m.get("start_time",0))
                ))
            tree.bind("<Double-1>",lambda e: webbrowser.open(
                f"https://www.opendota.com/matches/{tree.item(tree.focus())['values'][0]}"
            ) if tree.focus() else None)

        # Most played heroes
        mpf = tk.Frame(nb, bg=BG); nb.add(mpf, text="🧙 Герои")
        if heroes_p:
            cols2=("Герой","Игр","Победы","WR","Последний раз")
            ws2  =[160,80,80,80,120]
            tree2=ttk.Treeview(mpf,columns=cols2,show="headings")
            for c,w in zip(cols2,ws2):
                tree2.heading(c,text=c)
                tree2.column(c,width=w,anchor="w" if c=="Герой" else "center")
            sb2=ttk.Scrollbar(mpf,orient="vertical",command=tree2.yview)
            tree2.configure(yscrollcommand=sb2.set); sb2.pack(side="right",fill="y")
            tree2.pack(fill="both",expand=True)
            for row in sorted(heroes_p,key=lambda x:x.get("games",0),reverse=True)[:50]:
                g=row.get("games",0); w2=row.get("win",0)
                hh=self._hero_map.get(row.get("hero_id"))
                hn=hh.get("localized_name","?") if hh else f"ID {row.get('hero_id')}"
                tree2.insert("","end",values=(hn,g,w2,
                    f"{w2/g*100:.1f}%" if g else "—",fmt_ago(row.get("last_played",0))))

        # Peers
        prf = tk.Frame(nb, bg=BG); nb.add(prf, text="👥 Тиммейты")
        if peers:
            cols3=("Игрок","Игр вместе","Победы","WR")
            tree3=ttk.Treeview(prf,columns=cols3,show="headings")
            for c,w in zip(cols3,[200,100,80,80]):
                tree3.heading(c,text=c); tree3.column(c,width=w,anchor="center" if c!="Игрок" else "w")
            sb3=ttk.Scrollbar(prf,orient="vertical",command=tree3.yview)
            tree3.configure(yscrollcommand=sb3.set); sb3.pack(side="right",fill="y")
            tree3.pack(fill="both",expand=True)
            for peer in sorted(peers,key=lambda x:x.get("with_games",0),reverse=True)[:50]:
                g=peer.get("with_games",0); w2=peer.get("with_win",0)
                tree3.insert("","end",iid=str(peer.get("account_id","")),values=(
                    peer.get("personaname","?"),g,w2,f"{w2/g*100:.1f}%" if g else "—"))
            def pick_peer(e):
                sel=tree3.focus()
                if sel:
                    self._loading(f"Загрузка {sel}…")
                    threading.Thread(target=self._fetch_player,args=(int(sel),),daemon=True).start()
            tree3.bind("<Double-1>",pick_peer)

        # Totals
        totf = tk.Frame(nb, bg=BG); nb.add(totf, text="📊 Итоги")
        if totals:
            _, tscroll = self._scrollable_in(totf)
            row_f = tk.Frame(tscroll, bg=BG)
            row_f.pack(fill="x", padx=20, pady=16)
            for i, t in enumerate(totals):
                col = i % 4; r = i // 4
                f = tk.Frame(row_f, bg=CARD, padx=14, pady=10,
                             highlightbackground=BORDER, highlightthickness=1)
                f.grid(row=r, column=col, padx=6, pady=6, sticky="nsew")
                row_f.columnconfigure(col, weight=1)
                tk.Label(f, text=str(t.get("sum","?")),
                         bg=CARD, fg=ACCENT2, font=("Segoe UI",14,"bold")).pack()
                tk.Label(f, text=t.get("field","?"),
                         bg=CARD, fg=TEXT2, font=("Segoe UI",8)).pack()

        # Rankings
        rkf = tk.Frame(nb, bg=BG); nb.add(rkf, text="🏅 Рейтинг по героям")
        if rankings:
            cols5=("Герой","Позиция","Процентиль")
            tree5=ttk.Treeview(rkf,columns=cols5,show="headings")
            for c,w in zip(cols5,[200,100,120]):
                tree5.heading(c,text=c); tree5.column(c,width=w,anchor="center" if c!="Герой" else "w")
            sb5=ttk.Scrollbar(rkf,orient="vertical",command=tree5.yview)
            tree5.configure(yscrollcommand=sb5.set); sb5.pack(side="right",fill="y")
            tree5.pack(fill="both",expand=True)
            for rk in rankings:
                h=self._hero_map.get(rk.get("hero_id"))
                hn=h.get("localized_name","?") if h else f"ID {rk.get('hero_id')}"
                pct=rk.get("percent_rank",0)
                tree5.insert("","end",values=(hn, rk.get("rank","?"), f"{pct*100:.1f}%"))

        self.status(f"Игрок: {name}  |  {wins}П / {losses}П  |  WR {wr}")

    # ══════════════════════════════════════════════════════════════
    #  RANKINGS
    # ══════════════════════════════════════════════════════════════
    def show_rankings(self):
        self._set_nav("🏆 Рейтинг")
        if self._all_heroes:
            self._render_rankings(self._all_heroes)
        else:
            self._loading("Загрузка рейтинга…")
            threading.Thread(target=self._fetch_rankings, daemon=True).start()

    def _fetch_rankings(self):
        data = api_get("/heroStats") or []
        self.after(0, lambda: self._render_rankings(data))

    def _render_rankings(self, heroes):
        self._clear()
        if heroes:
            self._all_heroes = heroes
            self._hero_map   = {h["id"]:h for h in heroes}

        tk.Label(self.content, text="🏆  Рейтинг героев", bg=BG, fg=TEXT,
                 font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=16, pady=(12,6))

        # Animated ranked bars
        top10 = sorted([h for h in heroes if h.get("8_pick",0)>500],
                       key=lambda h: h["8_win"]/max(h["8_pick"],1), reverse=True)[:10]
        bar_frame = tk.Frame(self.content, bg=BG)
        bar_frame.pack(fill="x", padx=20, pady=(0,12))
        for i, h in enumerate(top10):
            picks = h.get("8_pick",0); wins=h.get("8_win",0)
            wr    = wins/picks*100 if picks else 0
            row = tk.Frame(bar_frame, bg=BG)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=f"{i+1}.", bg=BG, fg=TEXT2,
                     font=("Segoe UI",9,"bold"), width=3).pack(side="left")
            tk.Label(row, text=h.get("localized_name","?")[:18], bg=BG, fg=TEXT,
                     font=("Segoe UI",9), width=18, anchor="w").pack(side="left")
            abar = AnimBar(row, width=260, height=10, color=color_wr(wr))
            abar.pack(side="left", padx=6)
            tk.Label(row, text=f"{wr:.2f}%", bg=BG, fg=color_wr(wr),
                     font=("Segoe UI",9,"bold")).pack(side="left")
            delay = i * 80
            self.after(300 + delay, lambda b=abar, w=wr: b.set_value(w/100, self._animator))

        nb = ttk.Notebook(self.content)
        nb.pack(fill="both", expand=True, padx=12)

        def make_tab(title, rows, col_defs):
            frm = tk.Frame(nb, bg=BG); nb.add(frm, text=title)
            col_names = [c[0] for c in col_defs]
            tree = ttk.Treeview(frm, columns=col_names, show="headings")
            for (cn,cw,ca) in col_defs:
                tree.heading(cn,text=cn); tree.column(cn,width=cw,anchor=ca)
            sb=ttk.Scrollbar(frm,orient="vertical",command=tree.yview)
            tree.configure(yscrollcommand=sb.set)
            sb.pack(side="right",fill="y"); tree.pack(fill="both",expand=True)
            for i,row in enumerate(rows[:60]):
                tree.insert("","end",values=row,tags=("odd" if i%2 else "even",))
            tree.tag_configure("odd",  background=CARD)
            tree.tag_configure("even", background=BG2)

        wr_sorted = sorted([h for h in heroes if h.get("8_pick",0)>300],
                           key=lambda h: h["8_win"]/max(h["8_pick"],1), reverse=True)
        make_tab("📈 По WR",
            [(i+1,h.get("localized_name","?"),
              f"{h['8_win']/max(h['8_pick'],1)*100:.2f}%",f"{h.get('8_pick',0):,}")
             for i,h in enumerate(wr_sorted)],
            [("#",50,"center"),("Герой",170,"w"),("WR",130,"center"),("Пики",100,"center")])

        pk_sorted = sorted(heroes, key=lambda h: h.get("8_pick",0), reverse=True)
        make_tab("🔥 По пикрейту",
            [(i+1,h.get("localized_name","?"),
              f"{h.get('8_pick',0):,}",
              f"{h.get('8_win',0)/max(h.get('8_pick',1),1)*100:.1f}%")
             for i,h in enumerate(pk_sorted)],
            [("#",50,"center"),("Герой",170,"w"),("Пики",120,"center"),("WR",120,"center")])

        pro_sorted = sorted([h for h in heroes if h.get("pro_pick",0)>10],
                            key=lambda h: h["pro_win"]/max(h["pro_pick"],1), reverse=True)
        make_tab("🎯 Про-сцена",
            [(i+1,h.get("localized_name","?"),
              f"{h['pro_win']/max(h['pro_pick'],1)*100:.1f}%",h.get("pro_pick",0))
             for i,h in enumerate(pro_sorted)],
            [("#",50,"center"),("Герой",170,"w"),("Pro WR",130,"center"),("Pro Пики",120,"center")])

        # Global rankings from /rankings endpoint
        glob_tab = tk.Frame(nb, bg=BG); nb.add(glob_tab, text="🌍 Глобальный рейтинг")
        tk.Button(glob_tab, text="🔄 Загрузить глобальный рейтинг", bg=ACCENT, fg="white",
                  relief="flat", font=("Segoe UI",10,"bold"), cursor="hand2", padx=16, pady=8,
                  command=lambda: threading.Thread(target=self._fetch_global_rankings,
                                                   args=(glob_tab,), daemon=True).start()
                  ).pack(pady=20)

        self.status("Рейтинг загружен")

    def _fetch_global_rankings(self, parent):
        data = api_get("/rankings") or {}
        self.after(0, lambda: self._render_global_rankings(parent, data))

    def _render_global_rankings(self, parent, data):
        for w in parent.winfo_children(): w.destroy()
        rows_data = data.get("rows", []) if isinstance(data, dict) else (data or [])
        if not rows_data:
            tk.Label(parent, text="Нет данных", bg=BG, fg=TEXT2,
                     font=("Segoe UI",10)).pack(pady=20)
            return
        cols=("Место","Игрок","Герой","Матчи","WR %")
        tree=ttk.Treeview(parent,columns=cols,show="headings")
        for c,w in zip(cols,[80,180,160,100,100]):
            tree.heading(c,text=c); tree.column(c,width=w,anchor="center" if c!="Игрок" else "w")
        sb=ttk.Scrollbar(parent,orient="vertical",command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right",fill="y"); tree.pack(fill="both",expand=True)
        for i,r in enumerate(rows_data[:100]):
            h=self._hero_map.get(r.get("hero_id"))
            hn=h.get("localized_name","?") if h else f"ID {r.get('hero_id','?')}"
            g=r.get("games_played",0); w2=r.get("wins",0)
            tree.insert("","end",values=(i+1, r.get("account_id","?"), hn, g,
                                         f"{w2/g*100:.1f}%" if g else "—"))

    # ══════════════════════════════════════════════════════════════
    #  META
    # ══════════════════════════════════════════════════════════════
    def show_meta(self):
        self._set_nav("🧠 Мета")
        if self._all_heroes:
            self._render_meta(self._all_heroes)
        else:
            self._loading("Анализ меты…")
            threading.Thread(target=self._fetch_meta, daemon=True).start()

    def _fetch_meta(self):
        data = api_get("/heroStats") or []
        self.after(0, lambda: self._render_meta(data))

    def _render_meta(self, heroes):
        self._clear()
        if heroes:
            self._all_heroes = heroes
            self._hero_map   = {h["id"]:h for h in heroes}
        _, frame = self._scrollable()
        tk.Label(frame, text="🧠  Мета-анализ", bg=BG, fg=TEXT,
                 font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=20, pady=(16,2))
        tk.Label(frame, text="Legend+ публичные матчи  •  OpenDota API",
                 bg=BG, fg=TEXT2, font=("Segoe UI", 9)).pack(anchor="w", padx=20, pady=(0,12))

        eligible = []
        for h in heroes:
            picks=h.get("8_pick",0); wins=h.get("8_win",0)
            if picks > 200:
                wr = wins/picks*100
                eligible.append((h.get("localized_name","?"), round(wr,1),
                                 picks, h.get("id"), hero_url_name(h),
                                 h.get("primary_attr","str")))

        tiers = [
            ("🔴  S-Tier  (≥55% WR)", lambda x: x[1]>=55,  ACCENT),
            ("🟡  A-Tier  (52–55%)",   lambda x: 52<=x[1]<55, ACCENT2),
            ("🟢  B-Tier  (50–52%)",   lambda x: 50<=x[1]<52, GREEN),
            ("⚪  C-Tier  (<50%)",     lambda x: x[1]<50,   TEXT2),
        ]
        for tier_name, tier_fn, color in tiers:
            bucket = sorted([x for x in eligible if tier_fn(x)], key=lambda x:-x[1])
            if not bucket: continue
            tk.Label(frame, text=tier_name, bg=BG, fg=color,
                     font=("Segoe UI",11,"bold")).pack(anchor="w", padx=20, pady=(14,6))
            rf = tk.Frame(frame, bg=BG)
            rf.pack(fill="x", padx=20)
            for idx,(name,wr,picks,hid,slug,attr) in enumerate(bucket):
                col = idx%8; row_idx = idx//8
                card = tk.Frame(rf, bg=CARD, width=130,
                                highlightbackground=BORDER, highlightthickness=1,
                                cursor="hand2")
                card.grid(row=row_idx, column=col, padx=3, pady=3, sticky="nsew")
                rf.columnconfigure(col, weight=1)
                card.pack_propagate(False)
                img_lbl = tk.Label(card, bg=CARD, width=130, height=56)
                img_lbl.pack()
                def _set(p, lbl=img_lbl):
                    if p: lbl.config(image=p); lbl._p=p; self._pending_imgs.append(p)
                get_hero_image_async(slug,(130,56),"horz",
                                     lambda p,cb=_set: self.after(0,lambda:cb(p)))
                tk.Frame(card, bg=ATTR_COLOR.get(attr,BORDER), height=2).pack(fill="x")
                tk.Label(card,text=name[:14],bg=CARD,fg=TEXT,font=("Segoe UI",8,"bold")).pack(pady=(3,0))
                tk.Label(card,text=f"{wr}%",bg=CARD,fg=color,font=("Segoe UI",10,"bold")).pack()
                tk.Label(card,text=f"{picks:,}",bg=CARD,fg=TEXT2,font=("Segoe UI",7)).pack(pady=(0,6))
                for w in card.winfo_children()+[card]:
                    w.bind("<Button-1>",lambda e,hid=hid: self._open_hero(hid))
                card.bind("<Enter>",lambda e,c=card: c.config(bg=CARD2,highlightbackground=ACCENT))
                card.bind("<Leave>",lambda e,c=card: c.config(bg=CARD,highlightbackground=BORDER))
        self.status(f"Мета: {len(eligible)} героев")

    # ══════════════════════════════════════════════════════════════
    #  PRO SCENE
    # ══════════════════════════════════════════════════════════════
    def show_pro_scene(self):
        self._set_nav("🌐 Про-сцена")
        self._loading("Загрузка про-сцены…")
        threading.Thread(target=self._fetch_pro_scene, daemon=True).start()

    def _fetch_pro_scene(self):
        pro_players = api_get("/proPlayers") or []
        teams       = api_get("/teams")      or []
        leagues     = api_get("/leagues")    or []
        self.after(0, lambda: self._render_pro_scene(pro_players, teams, leagues))

    def _render_pro_scene(self, pro_players, teams, leagues):
        self._clear()
        tk.Label(self.content, text="🌐  Профессиональная сцена", bg=BG, fg=TEXT,
                 font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=16, pady=(12,6))

        nb = ttk.Notebook(self.content)
        nb.pack(fill="both", expand=True, padx=12)

        # Tab: Pro players
        ppf = tk.Frame(nb, bg=BG); nb.add(ppf, text="🎮 Про-игроки")
        cols=("Имя","Команда","Страна","Steam ID","Статус")
        tree=ttk.Treeview(ppf,columns=cols,show="headings")
        for c,w in zip(cols,[180,160,100,140,100]):
            tree.heading(c,text=c); tree.column(c,width=w,anchor="w" if c in ("Имя","Команда") else "center")
        sb=ttk.Scrollbar(ppf,orient="vertical",command=tree.yview)
        tree.configure(yscrollcommand=sb.set); sb.pack(side="right",fill="y")
        tree.pack(fill="both",expand=True)
        for i,p in enumerate(pro_players):
            tree.insert("","end",tags=("odd" if i%2 else "even",),values=(
                p.get("name","?") or p.get("personaname","?"),
                p.get("team_name","—"),
                p.get("country_code","?"),
                p.get("account_id","?"),
                "✅ Активен" if p.get("is_pro") else "—"
            ))
        tree.tag_configure("odd",background=CARD); tree.tag_configure("even",background=BG2)
        tree.bind("<Double-1>",lambda e: webbrowser.open(
            f"https://www.opendota.com/players/{tree.item(tree.focus())['values'][3]}"
        ) if tree.focus() else None)

        # Tab: Teams
        tf = tk.Frame(nb, bg=BG); nb.add(tf, text="🛡️ Команды")
        cols2=("Название","Win","Loss","Rating","ID")
        tree2=ttk.Treeview(tf,columns=cols2,show="headings")
        for c,w in zip(cols2,[220,80,80,100,100]):
            tree2.heading(c,text=c); tree2.column(c,width=w,anchor="w" if c=="Название" else "center")
        sb2=ttk.Scrollbar(tf,orient="vertical",command=tree2.yview)
        tree2.configure(yscrollcommand=sb2.set); sb2.pack(side="right",fill="y")
        tree2.pack(fill="both",expand=True)
        for i,t in enumerate(sorted(teams,key=lambda x:x.get("rating",0),reverse=True)[:100]):
            tree2.insert("","end",tags=("odd" if i%2 else "even",),values=(
                t.get("name","?"), t.get("wins","?"), t.get("losses","?"),
                f"{t.get('rating',0):.1f}", t.get("team_id","?")))
        tree2.tag_configure("odd",background=CARD); tree2.tag_configure("even",background=BG2)
        def on_team(e):
            sel=tree2.focus()
            if sel:
                vals=tree2.item(sel)["values"]
                tid=vals[4]
                self._loading(f"Загрузка команды {vals[0]}…")
                threading.Thread(target=self._fetch_team,args=(tid,),daemon=True).start()
        tree2.bind("<Double-1>",on_team)

        # Tab: Leagues
        lf = tk.Frame(nb, bg=BG); nb.add(lf, text="🏆 Лиги")
        cols3=("Название","ID","Tier")
        tree3=ttk.Treeview(lf,columns=cols3,show="headings")
        for c,w in zip(cols3,[320,100,100]):
            tree3.heading(c,text=c); tree3.column(c,width=w,anchor="w" if c=="Название" else "center")
        sb3=ttk.Scrollbar(lf,orient="vertical",command=tree3.yview)
        tree3.configure(yscrollcommand=sb3.set); sb3.pack(side="right",fill="y")
        tree3.pack(fill="both",expand=True)
        for i,lg in enumerate(leagues[:200]):
            tree3.insert("","end",tags=("odd" if i%2 else "even",),values=(
                lg.get("name","?"), lg.get("leagueid","?"), lg.get("tier","?")))
        tree3.tag_configure("odd",background=CARD); tree3.tag_configure("even",background=BG2)

        self.status(f"Про-сцена: {len(pro_players)} игроков, {len(teams)} команд, {len(leagues)} лиг")

    def _fetch_team(self, team_id):
        data = api_get(f"/teams/{team_id}")
        self.after(0, lambda: self._render_team(data))

    def _render_team(self, data):
        if not data:
            return
        self._clear()
        tk.Button(self.content, text="← Назад к командам", bg=BG, fg=ACCENT,
                  relief="flat", font=("Segoe UI",9), cursor="hand2",
                  command=self.show_pro_scene).pack(anchor="w", padx=12, pady=6)
        card = tk.Frame(self.content, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="x", padx=16, pady=(0,12))
        tk.Label(card, text=f"🛡️  {data.get('name','?')}", bg=CARD, fg=TEXT,
                 font=("Segoe UI",18,"bold")).pack(anchor="w", padx=16, pady=(14,6))
        info = tk.Frame(card, bg=CARD); info.pack(anchor="w", padx=16, pady=(0,12))
        for lbl,val,col in [
            ("Rating", f"{data.get('rating',0):.1f}", ACCENT2),
            ("Wins", str(data.get("wins","?")), GREEN),
            ("Losses", str(data.get("losses","?")), RED),
            ("Last Match", fmt_ago(data.get("last_match_time",0)), TEXT2),
        ]:
            f=tk.Frame(info,bg=BG3,padx=12,pady=8); f.pack(side="left",padx=6)
            tk.Label(f,text=val,bg=BG3,fg=col,font=("Segoe UI",14,"bold")).pack()
            tk.Label(f,text=lbl,bg=BG3,fg=TEXT2,font=("Segoe UI",8)).pack()
        if data.get("logo_url"):
            url=f"https://www.opendota.com/teams/{data.get('team_id')}"
            tk.Button(card, text="↗ Открыть на OpenDota", bg=BG3, fg=BLUE,
                      relief="flat", font=("Segoe UI",9), cursor="hand2",
                      command=lambda: webbrowser.open(url)
                      ).pack(anchor="w", padx=16, pady=(0,12))
        self.status(f"Команда: {data.get('name','?')}")

    # ══════════════════════════════════════════════════════════════
    #  TOOLS (Explorer, Constants, Benchmarks, Status)
    # ══════════════════════════════════════════════════════════════
    def show_tools(self):
        self._set_nav("📊 Инструменты")
        self._clear()
        _, frame = self._scrollable()

        tk.Label(frame, text="📊  Инструменты OpenDota API", bg=BG, fg=TEXT,
                 font=("Segoe UI",14,"bold")).pack(anchor="w", padx=20, pady=(16,8))

        nb = ttk.Notebook(self.content)
        nb.pack(fill="both", expand=True, padx=12)

        # ── Status ────────────────────────────────────────────────
        stat_f = tk.Frame(nb, bg=BG); nb.add(stat_f, text="🟢 Статус API")
        tk.Button(stat_f, text="🔄 Получить статус", bg=ACCENT, fg="white",
                  relief="flat", font=("Segoe UI",10,"bold"), cursor="hand2", padx=16, pady=8,
                  command=lambda: threading.Thread(target=self._fetch_api_status,
                                                   args=(stat_f,), daemon=True).start()
                  ).pack(pady=20)

        # ── Benchmarks ────────────────────────────────────────────
        bench_f = tk.Frame(nb, bg=BG); nb.add(bench_f, text="📈 Бенчмарки")
        bh_row = tk.Frame(bench_f, bg=BG)
        bh_row.pack(anchor="w", padx=16, pady=12)
        tk.Label(bh_row, text="Hero ID:", bg=BG, fg=TEXT2, font=("Segoe UI",9)).pack(side="left")
        bh_var = tk.StringVar()
        tk.Entry(bh_row, textvariable=bh_var, bg=CARD, fg=TEXT, insertbackground=TEXT,
                 relief="flat", font=("Segoe UI",9), width=12).pack(side="left", padx=6, ipady=4)
        tk.Button(bh_row, text="Запрос", bg=ACCENT, fg="white",
                  relief="flat", font=("Segoe UI",9,"bold"), cursor="hand2", padx=10,
                  command=lambda: threading.Thread(target=self._fetch_benchmarks,
                                                   args=(bh_var.get().strip(), bench_f), daemon=True).start()
                  ).pack(side="left")
        tk.Label(bench_f, text="Сравните GPM, XPM и другие показатели со средними по миру.",
                 bg=BG, fg=TEXT2, font=("Segoe UI",9)).pack(anchor="w", padx=16)

        # ── Explorer (SQL) ────────────────────────────────────────
        expl_f = tk.Frame(nb, bg=BG); nb.add(expl_f, text="🔍 SQL Explorer")
        tk.Label(expl_f, text="SQL запрос к базе OpenDota:", bg=BG, fg=TEXT2,
                 font=("Segoe UI",9)).pack(anchor="w", padx=16, pady=(12,4))
        sql_text = tk.Text(expl_f, height=4, bg=CARD, fg=TEXT, insertbackground=TEXT,
                           relief="flat", font=("Consolas",9), padx=8, pady=6)
        sql_text.pack(fill="x", padx=16)
        sql_text.insert("1.0", "SELECT hero_id, sum(1) as games, "
                               "sum(radiant_win::int = (player_slot < 128)::int) as wins\n"
                               "FROM public_matches\nJOIN public_player_matches USING(match_id)\n"
                               "WHERE hero_id = 1\nGROUP BY hero_id")
        tk.Button(expl_f, text="▶ Выполнить", bg=ACCENT, fg="white",
                  relief="flat", font=("Segoe UI",9,"bold"), cursor="hand2", padx=14, pady=6,
                  command=lambda: threading.Thread(target=self._fetch_explorer,
                                                   args=(sql_text.get("1.0","end-1c"), expl_f),
                                                   daemon=True).start()
                  ).pack(anchor="w", padx=16, pady=8)
        self._expl_result = tk.Frame(expl_f, bg=BG)
        self._expl_result.pack(fill="both", expand=True, padx=12, pady=4)

        # ── Constants ─────────────────────────────────────────────
        const_f = tk.Frame(nb, bg=BG); nb.add(const_f, text="📚 Константы")
        const_row = tk.Frame(const_f, bg=BG)
        const_row.pack(anchor="w", padx=16, pady=12)
        const_opts = ["heroes","items","abilities","permanent_buffs",
                      "regions","patch","game_mode","lobby_type","hero_roles"]
        const_var = tk.StringVar(value="items")
        ttk.Combobox(const_row, textvariable=const_var, values=const_opts,
                     state="readonly", width=20).pack(side="left", padx=(0,8))
        self._const_result = tk.Frame(const_f, bg=BG)

        def load_const():
            for w in self._const_result.winfo_children(): w.destroy()
            key = const_var.get()
            def fetch():
                data = api_get(f"/constants/{key}")
                self.after(0, lambda: self._render_constants(self._const_result, key, data))
            threading.Thread(target=fetch, daemon=True).start()

        tk.Button(const_row, text="Загрузить", bg=ACCENT, fg="white",
                  relief="flat", font=("Segoe UI",9,"bold"), cursor="hand2", padx=10,
                  command=load_const).pack(side="left")
        self._const_result.pack(fill="both", expand=True, padx=12, pady=4)

        self.status("Инструменты OpenDota API")

    def _fetch_api_status(self, parent):
        data = api_get("/status") or {}
        self.after(0, lambda: self._render_api_status(parent, data))

    def _render_api_status(self, parent, data):
        for w in parent.winfo_children(): w.destroy()
        _, frame = self._scrollable_in(parent)
        tk.Label(frame, text="🟢  Статус OpenDota API", bg=BG, fg=GREEN,
                 font=("Segoe UI",13,"bold")).pack(anchor="w", padx=20, pady=(16,8))
        rows_f = tk.Frame(frame, bg=BG)
        rows_f.pack(fill="x", padx=20, pady=8)
        pairs = [(k,v) for k,v in data.items() if not isinstance(v,(dict,list))]
        for i,(k,v) in enumerate(pairs):
            col=i%3; r=i//3
            f=tk.Frame(rows_f, bg=CARD, padx=14, pady=10,
                       highlightbackground=BORDER, highlightthickness=1)
            f.grid(row=r, column=col, padx=6, pady=6, sticky="nsew")
            rows_f.columnconfigure(col, weight=1)
            tk.Label(f, text=str(v), bg=CARD, fg=ACCENT2, font=("Segoe UI",13,"bold")).pack()
            tk.Label(f, text=str(k), bg=CARD, fg=TEXT2, font=("Segoe UI",8)).pack()

    def _fetch_benchmarks(self, hero_id, parent):
        if not hero_id or not hero_id.isdigit():
            return
        data = api_get("/benchmarks", params={"hero_id": hero_id})
        self.after(0, lambda: self._render_benchmarks(parent, data))

    def _render_benchmarks(self, parent, data):
        # Remove previous result
        for w in parent.winfo_children():
            if isinstance(w, ttk.Treeview) or (hasattr(w,'_bench') and w._bench):
                w.destroy()
        if not data:
            return
        result = data.get("result", {})
        frame = tk.Frame(parent, bg=BG)
        frame._bench = True
        frame.pack(fill="both", expand=True, padx=16, pady=8)
        for metric, percentiles in result.items():
            if not percentiles: continue
            lbl = tk.Frame(frame, bg=BG2)
            lbl.pack(fill="x", pady=4)
            tk.Label(lbl, text=metric, bg=BG2, fg=ACCENT2,
                     font=("Segoe UI",10,"bold")).pack(side="left", padx=12, pady=6)
            cols=(f"50%",f"75%",f"90%",f"95%",f"99%")
            pcts={str(p.get("percentile","?")):p.get("value","?") for p in percentiles}
            for pct in ["0.50","0.75","0.90","0.95","0.99"]:
                val = pcts.get(pct, "—")
                f2 = tk.Frame(lbl, bg=BG3, padx=8, pady=4)
                f2.pack(side="left", padx=4)
                tk.Label(f2, text=f"{float(pct)*100:.0f}%", bg=BG3,
                         fg=TEXT2, font=("Segoe UI",7)).pack()
                tk.Label(f2, text=str(round(val,1)) if isinstance(val,(int,float)) else str(val),
                         bg=BG3, fg=TEXT, font=("Segoe UI",9,"bold")).pack()

    def _fetch_explorer(self, sql, parent):
        data = api_get("/explorer", params={"sql": sql})
        self.after(0, lambda: self._render_explorer(parent, data))

    def _render_explorer(self, parent, data):
        for w in self._expl_result.winfo_children(): w.destroy()
        if not data:
            tk.Label(self._expl_result, text="Ошибка запроса.", bg=BG, fg=RED,
                     font=("Segoe UI",9)).pack(pady=8)
            return
        rows = data.get("rows",[])
        fields = [f["name"] for f in data.get("fields",[])]
        if not fields or not rows:
            tk.Label(self._expl_result, text="Нет результатов.", bg=BG, fg=TEXT2,
                     font=("Segoe UI",9)).pack(pady=8)
            return
        tree=ttk.Treeview(self._expl_result, columns=fields, show="headings")
        for f in fields:
            tree.heading(f,text=f); tree.column(f,width=120,anchor="center")
        sb=ttk.Scrollbar(self._expl_result,orient="vertical",command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right",fill="y"); tree.pack(fill="both",expand=True)
        for i,row in enumerate(rows[:200]):
            vals=[row.get(f,"") for f in fields]
            tree.insert("","end",values=vals,tags=("odd" if i%2 else "even",))
        tree.tag_configure("odd",background=CARD); tree.tag_configure("even",background=BG2)
        self.status(f"Explorer: {len(rows)} строк")

    def _render_constants(self, parent, key, data):
        for w in parent.winfo_children(): w.destroy()
        if not data:
            tk.Label(parent, text="Нет данных", bg=BG, fg=TEXT2,
                     font=("Segoe UI",9)).pack(pady=8)
            return
        if isinstance(data, dict):
            items = list(data.items())[:200]
            cols=("Ключ","Значение")
            tree=ttk.Treeview(parent,columns=cols,show="headings")
            tree.heading("Ключ",text="Ключ"); tree.column("Ключ",width=200,anchor="w")
            tree.heading("Значение",text="Значение"); tree.column("Значение",width=400,anchor="w")
            sb=ttk.Scrollbar(parent,orient="vertical",command=tree.yview)
            tree.configure(yscrollcommand=sb.set); sb.pack(side="right",fill="y")
            tree.pack(fill="both",expand=True)
            for i,(k,v) in enumerate(items):
                display_v = str(v.get("localized_name",v) if isinstance(v,dict) else v)[:80]
                tree.insert("","end",values=(str(k),display_v),
                            tags=("odd" if i%2 else "even",))
            tree.tag_configure("odd",background=CARD); tree.tag_configure("even",background=BG2)
        else:
            tk.Label(parent, text=str(data)[:500], bg=BG, fg=TEXT,
                     font=("Consolas",9), wraplength=800, justify="left").pack(padx=16,pady=8)
        self.status(f"Константы: {key}")

    # ══════════════════════════════════════════════════════════════
    #  SEARCH (header)
    # ══════════════════════════════════════════════════════════════
    def _do_search(self):
        q = self.search_var.get().strip()
        if not q: return
        if q.isdigit():
            sid = int(q)
            if sid > 76561197960265728: sid -= 76561197960265728
            self._set_nav("👤 Игроки")
            self._loading(f"Загрузка {sid}…")
            threading.Thread(target=self._fetch_player,
                             args=(sid,), daemon=True).start()
        else:
            self._set_nav("👤 Игроки")
            self._loading(f"Поиск '{q}'…")
            threading.Thread(target=self._search_by_name,
                             args=(q,), daemon=True).start()

    def destroy(self):
        self._animator.stop()
        super().destroy()


# ── Entry ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = DotaTrackerPro()
    app.mainloop()
