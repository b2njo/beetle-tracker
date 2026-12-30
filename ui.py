import threading
import time
import tkinter as tk
from tkinter import scrolledtext
from PIL import Image, ImageDraw, ImageTk

BG, BAR, CARD, FIELD, LINE = "#222222", "#1e2022", "#2a2a2a", "#333333", "#424242"
FG, MUTED, ACCENT, GREEN = "#eeeeee", "#909090", "#e8740c", "#4ade80"
BLUE = ACCENT
TABS = [("dashboard", "Timers"), ("controls", "Status"), ("discord", "Settings")]
_cache = {}
SCALE = 1.0


def px(v):
    return round(v * SCALE)


def font(size, bold=False):
    return ("Segoe UI", -px(size), "bold" if bold else "normal")


def tab_icon(name):
    """Simple line icons drawn at 4x size for smooth edges."""
    key = ("tab", name, px(22))
    if key not in _cache:
        img = Image.new("RGBA", (96, 96))
        d = ImageDraw.Draw(img)
        if name == "dashboard":  # clock
            d.ellipse([8, 8, 88, 88], outline=FG, width=9)
            d.line([(48, 24), (48, 50), (66, 60)], fill=FG, width=9, joint="curve")
        elif name == "controls":  # crosshair
            d.ellipse([18, 18, 78, 78], outline=FG, width=9)
            for line in [(48, 2, 48, 32), (48, 64, 48, 94), (2, 48, 32, 48), (64, 48, 94, 48)]:
                d.line(line, fill=FG, width=9)
        elif name == "discord":  # sliders
            for y, x in [(22, 62), (48, 32), (74, 54)]:
                d.line((8, y, 88, y), fill=FG, width=8)
                d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=FG)
        else:  # list
            for y in (22, 48, 74):
                d.ellipse([8, y - 7, 22, y + 7], fill=FG)
                d.line((36, y, 90, y), fill=FG, width=9)
        _cache[key] = ImageTk.PhotoImage(img.resize((px(22), px(22)), Image.LANCZOS))
    return _cache[key]


def rounded(w, h, color, r=None, outline=None):
    """Anti-aliased rounded rectangle."""
    r = px(8) if r is None else r
    key = (w, h, color, r, outline)
    if key not in _cache:
        img = Image.new("RGBA", (w * 4, h * 4))
        ImageDraw.Draw(img).rounded_rectangle([0, 0, w * 4 - 1, h * 4 - 1], r * 4, fill=color,
                                              outline=outline, width=px(1) * 4 if outline else 0)
        _cache[key] = ImageTk.PhotoImage(img.resize((w, h), Image.LANCZOS))
    return _cache[key]


def ring(fraction):
    key = ("ring", round(fraction * 100), px(30))
    if key not in _cache:
        img = Image.new("RGBA", (120, 120))
        d = ImageDraw.Draw(img)
        d.ellipse([2, 2, 117, 117], outline="#3d3d3d", width=15)
        if fraction > 0:
            d.arc([2, 2, 117, 117], -90, -90 + 360 * fraction, fill=ACCENT, width=15)
        _cache[key] = ImageTk.PhotoImage(img.resize((px(30), px(30)), Image.LANCZOS))
    return _cache[key]


def panel(parent, w, h, color=CARD, outline=None, r=8):
    """Rounded box; its bg follows the surface it sits on, so corners stay round."""
    surface = getattr(parent, "surface", None) or parent["bg"]
    c = tk.Canvas(parent, width=px(w), height=px(h), bg=surface, highlightthickness=0)
    c.shape = c.create_image(0, 0, anchor="nw", image=rounded(px(w), px(h), color, px(r), outline))
    c.surface = color
    return c


def button(parent, text, command, w=100, h=30, color=FIELD, r=8):
    c = panel(parent, w, h, color, None, r)
    c.config(cursor="hand2")
    c.label = c.create_text(px(w) // 2, px(h) // 2, text=text, fill=FG, font=font(13, True))
    c.bind("<Button-1>", lambda e: command())
    return c


def switch(parent, var):
    c = tk.Canvas(parent, width=px(46), height=px(24), bg=parent.surface, highlightthickness=0, cursor="hand2")
    track, knob = c.create_image(0, 0, anchor="nw"), c.create_oval(0, 0, 0, 0, fill="white", width=0)

    def draw():
        on = var.get()
        c.itemconfig(track, image=rounded(px(46), px(24), ACCENT if on else "#555555", px(12)))
        x = px(34 if on else 12)
        c.coords(knob, x - px(8), px(4), x + px(8), px(20))

    c.bind("<Button-1>", lambda e: (var.set(not var.get()), draw()))
    draw()
    return c


class UIMixin:
    def build_ui(self):
        global SCALE
        dpi = self.root.winfo_fpixels("1i") / 96
        SCALE = min(dpi, (self.root.winfo_screenheight() - 90) / 430)
        self.root.tk.call("tk", "scaling", SCALE * 96 / 72)
        self.root.geometry(f"{px(600)}x{px(430)}")
        self.root.configure(bg=BG)
        try:  # dark Windows title bar
            import ctypes
            self.root.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
        except Exception:
            pass

        top = tk.Frame(self.root, bg=BAR, height=px(42))
        top.pack(fill="x")
        top.pack_propagate(False)
        tk.Frame(self.root, bg=LINE, height=1).pack(fill="x")
        self.tabs, self.tab_buttons = {}, {}
        for key, title in TABS:
            b = tk.Canvas(top, width=px(128), height=px(38), bg=BAR, highlightthickness=0, cursor="hand2")
            b.pack(side="left", padx=(px(8) if key == "dashboard" else px(2), 0), anchor="s")
            b.bg = b.create_image(0, 0, anchor="nw")
            b.create_image(px(28), px(19), image=tab_icon(key))
            b.label = b.create_text(px(46), px(19), text=title, anchor="w", font=font(14, True))
            b.bind("<Button-1>", lambda e, k=key: self.switch_tab(k))
            self.tab_buttons[key] = b

        bottom = tk.Frame(self.root, bg=BG, padx=px(8), pady=px(6))
        bottom.pack(side="bottom", fill="x")
        fields = tk.Frame(bottom, bg=BG)
        fields.pack(fill="x", pady=(0, px(6)))
        for i, (name, value) in enumerate([("Status", "Watching"), ("PC", self.cfg["pc_id"][:22])]):
            f = panel(fields, 289, 32)
            f.pack(side="left", padx=(px(6) * i, 0))
            f.create_text(px(10), px(16), text=name, anchor="w", fill=FG, font=font(13, True))
            item = f.create_text(px(279), px(16), text=value, anchor="e", fill=MUTED, font=font(13))
            if name == "Status":
                self.status = (f, item)
        row = tk.Frame(bottom, bg=BG)
        row.pack(fill="x")
        self.start_btn = button(row, "\u25B6  Start   F1", lambda: self.set_watch(True), 190, 32)
        self.pause_btn = button(row, "\u275A\u275A  Pause   F2", lambda: self.set_watch(False), 190, 32, ACCENT)
        for i, b in enumerate([self.start_btn, self.pause_btn, button(row, "Test OCR   F3", self.test_ocr, 192, 32)]):
            b.pack(side="left", padx=(px(6) if i else 0, 0))

        content = tk.Frame(self.root, bg=BG, padx=px(8), pady=px(6))
        content.pack(fill="both", expand=True)
        for key, _ in TABS:
            self.tabs[key] = tk.Frame(content, bg=BG)

        self.icons, self.cards = [], {}
        run = lambda f, *a: threading.Thread(target=f, args=a, daemon=True).start()
        for boss in self.rules:
            icon = ImageTk.PhotoImage(self.boss_icon(boss, px(38)))
            self.icons.append(icon)
            c = panel(self.tabs["dashboard"], 584, 45)
            c.pack(pady=(0, px(4)))
            c.create_image(px(26), px(22), image=icon)
            c.create_text(px(52), px(22), anchor="w", text=boss, fill=FG, font=font(14, True))
            r = c.create_image(px(212), px(22), image=ring(0))
            t = c.create_text(px(236), px(22), anchor="w", fill=FG, font=font(15, True))
            self.cards[boss] = (c, r, t)
            log = button(c, "Log kill", lambda b=boss: run(self.send_kill, b, "UI"), 80, 32, ACCENT, 14)
            c.create_window(px(488), px(22), window=log, anchor="e")
            reset = button(c, "Reset", lambda b=boss: run(self.api_reset_boss, b), 80, 32, FIELD, 14)
            c.create_window(px(574), px(22), window=reset, anchor="e")

        self.pc_id_var = tk.StringVar(value=self.cfg["pc_id"])
        self.user_id_var = tk.StringVar(value=self.cfg["user_id"])
        self.bot_token_var = tk.StringVar(value=self.cfg["bot_token"])
        self.channel_id_var = tk.StringVar(value=self.cfg["channel_id"])
        self.webhook_var = tk.StringVar(value=self.cfg["webhook_url"])
        self.gifted_var = tk.BooleanVar(value=self.cfg["gifted_vicious"])
        self.autostart_var = tk.BooleanVar(value=self.cfg["autostart_windows"])
        self.mode_var = tk.StringVar(value=self.cfg.get("mode") or
                                     ("bot" if self.cfg["bot_token"] and self.cfg["channel_id"] else "webhook"))

        def field(parent, label, var, width, secret=False):
            c = panel(parent, width, 45)
            c.create_text(px(12), px(22), text=label, anchor="w", fill=FG, font=font(13, True))
            entry = tk.Entry(c, textvariable=var, bg=FIELD, fg=FG, insertbackground=FG, relief="flat", bd=0,
                             highlightthickness=0,
                             font=font(12), show="\u2022" if secret else "")
            c.create_window(px(width - 7), px(22), window=entry, anchor="e", width=px(width - 108), height=px(32))
            return c

        # Status page: live log on the left, Discord delivery on the right
        page = self.tabs["controls"]
        left = panel(page, 300, 296)
        left.pack(side="left", anchor="n")
        self.log_box = scrolledtext.ScrolledText(left, bg=BAR, fg=FG, relief="flat", bd=0, wrap="word",
                                                 highlightthickness=0, font=("Consolas", -px(11)), state="disabled")
        self.log_box.vbar.pack_forget()  # mouse wheel still scrolls
        left.create_window(px(6), px(6), window=self.log_box, anchor="nw", width=px(288), height=px(284))
        right = tk.Frame(page, bg=BG)
        right.pack(side="left", fill="both", expand=True, padx=(px(8), 0))

        seg = panel(right, 276, 45, "#3b2a1c")
        seg.pack()
        modes = {}
        rows = [field(right, "Bot Token", self.bot_token_var, 276, True),
                field(right, "Bot Channel", self.channel_id_var, 276),
                field(right, "Webhook", self.webhook_var, 276, True),
                field(right, "Ping ID", self.user_id_var, 276)]
        save = button(right, "Save & Sync", self.save_config, 276, 32, ACCENT)

        def show(mode):
            self.mode_var.set(mode)
            for name, b in modes.items():
                b.itemconfig(b.shape, image=rounded(px(86), px(35), ACCENT if name == mode else "#3b2a1c", px(7)))
            for w in rows + [save]:
                w.pack_forget()
            for i in {"bot": (0, 1, 3), "webhook": (2, 3)}.get(mode, ()):
                rows[i].pack(pady=(px(5), 0))
            save.pack(side="bottom", pady=(0, px(3)))

        for i, (name, title) in enumerate([("off", "Disabled"), ("webhook", "Webhook"), ("bot", "Bot")]):
            modes[name] = button(seg, title, lambda n=name: show(n), 86, 35, "#3b2a1c")
            modes[name].delete(modes[name].shape)
            modes[name].shape = modes[name].create_image(0, 0, anchor="nw")
            modes[name].tag_lower(modes[name].shape)
            seg.create_window(px(5 + i * 90), px(5), window=modes[name], anchor="nw")
        show(self.mode_var.get())

        page = self.tabs["discord"]
        for text, var in [("Gifted Vicious Bee (-15%)", self.gifted_var), ("Autostart with Windows", self.autostart_var)]:
            c = panel(page, 584, 45)
            c.pack(pady=(0, px(5)))
            c.create_text(px(12), px(22), text=text, anchor="w", fill=FG, font=font(14))
            c.create_window(px(572), px(22), window=switch(c, var), anchor="e")
        field(page, "PC ID", self.pc_id_var, 584).pack()
        actions = tk.Frame(page, bg=BG)
        actions.pack(side="bottom", fill="x", pady=(0, px(3)))
        button(actions, "Save & Sync", self.save_config, 140, 32, ACCENT).pack(side="left")
        button(actions, "Uninstall", self.uninstall, 140, 32, "#8b2e2e").pack(side="right")

        for key, f in (("<F1>", lambda e: self.set_watch(True)), ("<F2>", lambda e: self.set_watch(False)),
                       ("<F3>", lambda e: self.test_ocr())):
            self.root.bind(key, f)
        self.switch_tab("dashboard")

    def switch_tab(self, key):
        for k, b in self.tab_buttons.items():
            on = k == key
            # taller than the canvas, so only the top corners are rounded
            b.itemconfig(b.bg, image=rounded(px(128), px(48), FIELD, px(8)) if on else "")
            b.itemconfig(b.label, fill=FG if on else "#c4c4c4")
            self.tabs[k].pack_forget()
        self.tabs[key].pack(fill="both", expand=True)

    def set_watch(self, on):
        self.auto_watch_enabled = on
        for b, active in ((self.start_btn, not on), (self.pause_btn, on)):
            b.itemconfig(b.shape, image=rounded(px(190), px(32), ACCENT if active else FIELD, px(8)))
        self.status[0].itemconfig(self.status[1], text="Watching" if on else "Paused")

    def schedule_ui_tick(self):
        if self.shutting_down:
            return
        now = time.time()
        factor = 0.85 if self.cfg.get("gifted_vicious", True) else 1.0
        for boss, (c, r, t) in self.cards.items():
            if boss == "Mondo Chick":
                into = now % 3600
                rem, total = (900 - into, 900) if into < 900 else (3600 - into, 2700)
                prefix = "Active " if into < 900 else ""
            else:
                rem, total = self.local_timers.get(boss, 0) - now, self.rules[boss]["cooldown"] * factor
                prefix = ""
            if rem > 0:
                m, s = divmod(int(rem), 60)
                h, m = divmod(m, 60)
                c.itemconfig(t, text=f"{prefix}{h:02d}:{m:02d}:{s:02d}", fill=GREEN if prefix else FG)
            else:
                c.itemconfig(t, text="Ready", fill=GREEN)
            c.itemconfig(r, image=ring(max(0, min(1, rem / total))))
        self.root.after(1000, self.schedule_ui_tick)
