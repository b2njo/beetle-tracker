import os
import sys
import json
import time
import glob
import socket
import uuid
import ctypes
import difflib
import threading
import subprocess
import winreg
import asyncio
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import requests
import pytesseract
from mss import mss
from PIL import Image, ImageOps, ImageDraw

try:
    import discord
    from discord import app_commands
    HAS_DISCORD_PY = True
except ImportError:
    HAS_DISCORD_PY = False

# --- HARDCODED GITHUB REPO & SERVER CONFIG ---
APP_NAME = "Boss Tracker"
CLIENT_VERSION = "1.0.3"
GITHUB_REPO = "b2njo/bss-boss-tracker"
GITHUB_LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
SERVER_URL = "https://b2njo.pythonanywhere.com"
STARTUP_REG_NAME = "BossTrackerBSS"
BEE_SWARM_PLACE_ID = "1537690962"

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
    EXE_PATH = sys.executable
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    EXE_PATH = f'"{sys.executable}" "{os.path.abspath(__file__)}"'

CONFIG_FILE = os.path.join(APP_DIR, "boss_tracker_config.json")
ICON_FILE = os.path.join(APP_DIR, "boss_tracker.ico")

LOCAL_TESS = os.path.join(APP_DIR, "Tesseract-OCR", "tesseract.exe")
DEFAULT_TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSERACT_PATH = LOCAL_TESS if os.path.exists(LOCAL_TESS) else DEFAULT_TESS
pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

BOSS_RULES = {
    "King Beetle": {
        "phrase": "defeated king beetle",
        "required_words": ["king", "beetle"],
        "forbidden_words": [],
        "cooldown": 24 * 3600
    },
    "Coconut Crab": {
        "phrase": "defeated coconut crab",
        "required_words": ["coconut", "crab"],
        "forbidden_words": [],
        "cooldown": 36 * 3600
    },
    "Tunnel Bear": {
        "phrase": "defeated tunnel bear",
        "required_words": ["tunnel", "bear"],
        "forbidden_words": [],
        "cooldown": 48 * 3600
    },
    "Stump Snail": {
        "phrase": "defeated stump snail",
        "required_words": ["stump", "snail"],
        "forbidden_words": [],
        "cooldown": 96 * 3600
    },
    "Commando Chick": {
        "phrase": "defeated commando chick",
        "required_words": ["commando"],
        "forbidden_words": ["mondo"],
        "cooldown": 30 * 60
    },
    "Mondo Chick": {
        "phrase": "defeated mondo chick",
        "required_words": ["mondo"],
        "forbidden_words": ["commando"],
        "cooldown": 60 * 60
    }
}

BOSS_LIST = list(BOSS_RULES.keys())


def ensure_app_icon():
    """Generates a custom gold/hexagon Bee Swarm Boss Tracker .ico icon if missing."""
    if os.path.exists(ICON_FILE):
        return ICON_FILE
    try:
        size = 64
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        # Dark rounded badge background
        draw.rounded_rectangle([2, 2, 62, 62], radius=14, fill=(24, 24, 32, 255), outline=(245, 185, 66, 255), width=3)
        # Golden honeycomb hexagon
        cx, cy, r = 32, 32, 20
        hex_pts = [
            (cx, cy - r),
            (cx + int(r * 0.866), cy - r // 2),
            (cx + int(r * 0.866), cy + r // 2),
            (cx, cy + r),
            (cx - int(r * 0.866), cy + r // 2),
            (cx - int(r * 0.866), cy - r // 2),
        ]
        draw.polygon(hex_pts, fill=(245, 185, 66, 255), outline=(255, 230, 140, 255))
        # Crosshair / timer center
        draw.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(24, 24, 32, 255))
        draw.line([cx, cy, cx, cy - 5], fill=(245, 185, 66, 255), width=2)
        draw.line([cx, cy, cx + 4, cy], fill=(245, 185, 66, 255), width=2)
        img.save(ICON_FILE, format="ICO", sizes=[(64, 64), (32, 32), (16, 16)])
        return ICON_FILE
    except Exception:
        return None


def generate_default_pc_id():
    return f"{socket.gethostname()}-{hex(uuid.getnode())[-4:].upper()}"


def parse_version(v_str):
    try:
        return tuple(int(x) for x in str(v_str).strip().lstrip("vV").split("."))
    except Exception:
        return (0, 0, 0)


def set_windows_autostart(enabled: bool):
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
        if enabled:
            winreg.SetValueEx(key, STARTUP_REG_NAME, 0, winreg.REG_SZ, f'"{EXE_PATH}"' if getattr(sys, "frozen", False) else EXE_PATH)
        else:
            try:
                winreg.DeleteValue(key, STARTUP_REG_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
        return True
    except Exception:
        return False


def is_windows_autostart_enabled():
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ)
        winreg.QueryValueEx(key, STARTUP_REG_NAME)
        winreg.CloseKey(key)
        return True
    except Exception:
        return False


user32 = ctypes.windll.user32


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long)
    ]


def is_playing_bee_swarm_place():
    logs_dir = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Roblox", "logs")
    if not os.path.isdir(logs_dir):
        return True
    log_files = glob.glob(os.path.join(logs_dir, "*.log"))
    if not log_files:
        return True
    newest_log = max(log_files, key=os.path.getmtime)
    try:
        with open(newest_log, "r", encoding="utf-8", errors="ignore") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 65536))
            tail = f.read()
        if "placeId=" in tail:
            last_place = tail.rsplit("placeId=", 1)[1][:15]
            return BEE_SWARM_PLACE_ID in last_place
    except Exception:
        pass
    return True


def find_bee_swarm_window():
    found = []

    def enum_cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length == 0:
            return True
        buff = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buff, length + 1)
        title = buff.value
        t_low = title.lower()
        if "bee swarm simulator" in t_low or t_low == "roblox":
            rect = RECT()
            if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                w = rect.right - rect.left
                h = rect.bottom - rect.top
                if w > 200 and h > 200:
                    found.append((hwnd, title, {"left": rect.left, "top": rect.top, "width": w, "height": h}))
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
    if not found:
        return None
    if not is_playing_bee_swarm_place():
        return None
    return found[0]


def preprocess_for_ocr(img):
    w, h = img.size
    upscaled = img.resize((w * 2, h * 2), Image.Resampling.LANCZOS)
    gray = ImageOps.grayscale(upscaled)
    inverted = ImageOps.invert(gray)
    enhanced = ImageOps.autocontrast(inverted, cutoff=2)
    return enhanced


def word_fuzzy_present(target_word, screen_words, threshold=0.78):
    for w in screen_words:
        if abs(len(w) - len(target_word)) > 2:
            continue
        if target_word in w or difflib.SequenceMatcher(None, w, target_word).ratio() >= threshold:
            return True
    return False


# --- INDIVIDUAL PLAYER PERSONAL DISCORD BOT (HOSTS PRIVATE SLASH COMMANDS) ---
class PersonalDiscordBotWorker:
    """
    Runs the individual player's own Discord bot token in the background
    so /timers, /log, /reset, /reset_all, and /update work directly on their personal bot!
    """
    def __init__(self, app_ref):
        self.app = app_ref
        self.loop = None
        self.client = None
        self.running_token = None
        self.thread = None

    def start_or_restart(self, token):
        token = (token or "").strip()
        if not HAS_DISCORD_PY:
            if token:
                self.app.log("⚠️ discord.py not installed; personal bot slash commands disabled.")
            return
        if token == self.running_token:
            return
        self.stop()
        if not token:
            return

        self.running_token = token
        self.thread = threading.Thread(target=self._run_bot_thread, args=(token,), daemon=True)
        self.thread.start()

    def stop(self):
        if self.client and self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self.client.close(), self.loop)
        self.running_token = None
        self.client = None

    def _run_bot_thread(self, token):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

        intents = discord.Intents.default()
        bot = discord.Client(intents=intents)
        tree = app_commands.CommandTree(bot)
        self.client = bot

        @bot.event
        async def on_ready():
            try:
                await tree.sync()
                self.app.log(f"🤖 Personal Bot Online ({bot.user}) — Slash commands synced!")
            except Exception as e:
                self.app.log(f"⚠️ Personal Bot slash sync warning: {e}")

        @tree.command(name="timers", description="View your current Boss Tracker respawn timers")
        async def p_timers(interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            data = self.app.api_fetch_status()
            if not data:
                return await interaction.followup.send("⚠️ Could not reach Boss Tracker server.", ephemeral=True)
            timers = data.get("timers", {})
            lines = [f"• **{b}:** {st}" for b, st in timers.items()]
            embed = discord.Embed(
                title=f"🐝 Boss Tracker — {self.app.cfg['pc_id']}",
                description="\n".join(lines),
                color=0xF5B942
            )
            embed.set_footer(text=f"Total Kills: {data.get('kill_count', 0)}")
            await interaction.followup.send(embed=embed, ephemeral=True)

        @tree.command(name="log", description="Manually log a boss kill")
        @app_commands.choices(boss=[app_commands.Choice(name=b, value=b) for b in BOSS_LIST])
        async def p_log(interaction: discord.Interaction, boss: str):
            await interaction.response.defer(ephemeral=True)
            ok = self.app.send_kill(boss, source="Personal-Bot /log")
            msg = f"✅ Logged **{boss}** kill and updated your dashboard!" if ok else f"⚠️ Failed to log **{boss}**."
            await interaction.followup.send(msg, ephemeral=True)

        @tree.command(name="reset", description="Reset a boss timer back to Ready")
        @app_commands.choices(boss=[app_commands.Choice(name=b, value=b) for b in BOSS_LIST])
        async def p_reset(interaction: discord.Interaction, boss: str):
            await interaction.response.defer(ephemeral=True)
            ok = self.app.api_reset_boss(boss)
            msg = f"🔄 Reset **{boss}** back to Ready!" if ok else f"⚠️ Failed to reset **{boss}**."
            await interaction.followup.send(msg, ephemeral=True)

        @tree.command(name="reset_all", description="Reset ALL boss timers back to Ready")
        async def p_reset_all(interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            ok = self.app.api_reset_boss("ALL")
            msg = "🗑️ Reset **ALL** boss timers back to Ready!" if ok else "⚠️ Failed to reset all timers."
            await interaction.followup.send(msg, ephemeral=True)

        @tree.command(name="update", description="Force-refresh your live Discord status embed")
        async def p_update(interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            data = self.app.api_fetch_status()
            msg = "🔁 Live Discord dashboard embed refreshed!" if data else "⚠️ Could not refresh dashboard."
            await interaction.followup.send(msg, ephemeral=True)

        try:
            self.loop.run_until_complete(bot.start(token))
        except discord.LoginFailure:
            self.app.log("❌ Personal Bot Token is invalid! Check your token in Discord Settings.")
            self.running_token = None
        except Exception as e:
            self.app.log(f"⚠️ Personal Bot stopped: {e}")
        finally:
            self.loop.close()


# --- REVOLUTION-MACRO STYLE MODERN UI ---
class BossTrackerApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} — v{CLIENT_VERSION}")
        self.root.geometry("740x520")
        self.root.configure(bg="#121318")
        self.root.resizable(False, False)

        icon_path = ensure_app_icon()
        if icon_path and os.path.exists(icon_path):
            try:
                self.root.iconbitmap(icon_path)
            except Exception:
                pass

        self.auto_watch_enabled = True
        self.active_scanning = False
        self.registered_this_session = False
        self.updating_now = False
        self.declined_versions = set()
        self.recent_logs = {}
        self.active_tab = "dashboard"

        self.cfg = self.load_config()
        self.personal_bot = PersonalDiscordBotWorker(self)

        self.build_revolution_ui()

        if self.cfg.get("bot_token") and self.cfg.get("channel_id"):
            self.personal_bot.start_or_restart(self.cfg["bot_token"])

        threading.Thread(target=self.github_update_loop, daemon=True).start()
        threading.Thread(target=self.game_watcher_loop, daemon=True).start()

    def load_config(self):
        defaults = {
            "pc_id": generate_default_pc_id(),
            "user_id": "",
            "bot_token": "",
            "channel_id": "",
            "webhook_url": "",
            "gifted_vicious": True,
            "autostart_windows": True
        }
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                    defaults.update(saved)
            except Exception:
                pass
        set_windows_autostart(defaults.get("autostart_windows", True))
        return defaults

    def save_config(self, silent=False):
        data = {
            "pc_id": self.pc_id_var.get().strip() or generate_default_pc_id(),
            "user_id": self.user_id_var.get().strip(),
            "bot_token": self.bot_token_var.get().strip(),
            "channel_id": self.channel_id_var.get().strip(),
            "webhook_url": self.webhook_var.get().strip(),
            "gifted_vicious": self.gifted_var.get(),
            "autostart_windows": self.autostart_var.get()
        }
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        self.cfg = data
        set_windows_autostart(data["autostart_windows"])

        if data["bot_token"] and data["channel_id"]:
            self.personal_bot.start_or_restart(data["bot_token"])
        else:
            self.personal_bot.stop()

        if not silent:
            self.log("💾 Settings saved & applied.")
            if self.has_valid_config(show_popup=False):
                threading.Thread(target=self.register_client, daemon=True).start()

    def build_revolution_ui(self):
        # Color Palette inspired by Revolution Macro (sleek obsidian sidebar + warm gold accents)
        self.c_bg = "#121318"
        self.c_sidebar = "#181920"
        self.c_card = "#1e2029"
        self.c_input = "#272a36"
        self.c_gold = "#f5b942"
        self.c_gold_hover = "#ffd166"
        self.c_text = "#f1f2f6"
        self.c_muted = "#8b92a8"
        self.c_green = "#4ade80"
        self.c_red = "#f87171"

        # --- LEFT NAVIGATION SIDEBAR ---
        sidebar = tk.Frame(self.root, bg=self.c_sidebar, width=185)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand_frame = tk.Frame(sidebar, bg=self.c_sidebar, pady=18)
        brand_frame.pack(fill="x")

        tk.Label(
            brand_frame, text="⬡ BOSS TRACKER", font=("Segoe UI", 13, "bold"),
            bg=self.c_sidebar, fg=self.c_gold
        ).pack()
        tk.Label(
            brand_frame, text=f"Bee Swarm Edition • v{CLIENT_VERSION}", font=("Segoe UI", 8),
            bg=self.c_sidebar, fg=self.c_muted
        ).pack(pady=(2, 0))

        tk.Frame(sidebar, bg="#272a36", height=1).pack(fill="x", padx=14, pady=(0, 12))

        self.nav_buttons = {}
        nav_items = [
            ("dashboard", "📊  Dashboard"),
            ("discord", "🤖  Discord & Bot"),
            ("controls", "⚔️  Boss Controls"),
            ("logs", "📜  Live Logs"),
        ]
        for key, label in nav_items:
            btn = tk.Button(
                sidebar, text=label, anchor="w", font=("Segoe UI", 10, "bold"),
                bg=self.c_sidebar, fg=self.c_text, activebackground=self.c_card,
                activeforeground=self.c_gold, relief="flat", padx=18, pady=10, cursor="hand2",
                command=lambda k=key: self.switch_tab(k)
            )
            btn.pack(fill="x", padx=8, pady=2)
            self.nav_buttons[key] = btn

        # Bottom Sidebar Status & Primary Start/Pause Toggle
        bottom_side = tk.Frame(sidebar, bg=self.c_sidebar)
        bottom_side.pack(side="bottom", fill="x", padx=12, pady=14)

        self.side_status_lbl = tk.Label(
            bottom_side, text="● STANDBY", font=("Segoe UI", 9, "bold"),
            bg=self.c_sidebar, fg=self.c_gold
        )
        self.side_status_lbl.pack(pady=(0, 8))

        self.toggle_btn = tk.Button(
            bottom_side, text="⏸ PAUSE", command=self.toggle_auto_watch,
            font=("Segoe UI", 10, "bold"), bg=self.c_gold, fg="#121318",
            activebackground=self.c_gold_hover, relief="flat", pady=8, cursor="hand2"
        )
        self.toggle_btn.pack(fill="x")

        # --- MAIN CONTENT AREA ---
        self.main_area = tk.Frame(self.root, bg=self.c_bg)
        self.main_area.pack(side="right", fill="both", expand=True, padx=16, pady=14)

        # Top Header Bar
        top_bar = tk.Frame(self.main_area, bg=self.c_card, padx=14, pady=10)
        top_bar.pack(fill="x", pady=(0, 12))

        self.header_title = tk.Label(
            top_bar, text="Dashboard & Live Status", font=("Segoe UI", 12, "bold"),
            bg=self.c_card, fg=self.c_text
        )
        self.header_title.pack(side="left")

        self.banner_pill = tk.Label(
            top_bar, text="Waiting for Bee Swarm", font=("Segoe UI", 8, "bold"),
            bg="#272a36", fg=self.c_gold, padx=10, pady=4
        )
        self.banner_pill.pack(side="right")

        # Initialize shared StringVars
        self.pc_id_var = tk.StringVar(value=self.cfg["pc_id"])
        self.user_id_var = tk.StringVar(value=self.cfg["user_id"])
        self.bot_token_var = tk.StringVar(value=self.cfg["bot_token"])
        self.channel_id_var = tk.StringVar(value=self.cfg["channel_id"])
        self.webhook_var = tk.StringVar(value=self.cfg["webhook_url"])
        self.gifted_var = tk.BooleanVar(value=self.cfg["gifted_vicious"])
        self.autostart_var = tk.BooleanVar(value=self.cfg.get("autostart_windows", is_windows_autostart_enabled()))
        self.manual_boss_var = tk.StringVar(value=BOSS_LIST[0])

        # Build Tab Frames
        self.pages = {}
        self.build_dashboard_page()
        self.build_discord_page()
        self.build_controls_page()
        self.build_logs_page()

        self.switch_tab("dashboard")

    def switch_tab(self, tab_key):
        self.active_tab = tab_key
        titles = {
            "dashboard": "Dashboard & Live Boss Timers",
            "discord": "Discord & Personal Bot Settings",
            "controls": "Manual Boss Controls & Resets",
            "logs": "Live Auto-Detector & OCR Console"
        }
        self.header_title.configure(text=titles.get(tab_key, "Boss Tracker"))

        for key, btn in self.nav_buttons.items():
            if key == tab_key:
                btn.configure(bg=self.c_card, fg=self.c_gold)
            else:
                btn.configure(bg=self.c_sidebar, fg=self.c_text)

        for key, frame in self.pages.items():
            if key == tab_key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

        if tab_key == "dashboard":
            threading.Thread(target=self.refresh_local_timer_cards, daemon=True).start()

    def build_dashboard_page(self):
        page = tk.Frame(self.main_area, bg=self.c_bg)
        self.pages["dashboard"] = page

        # Top Toggles Card
        opts_card = tk.Frame(page, bg=self.c_card, padx=14, pady=10)
        opts_card.pack(fill="x", pady=(0, 10))

        tk.Checkbutton(
            opts_card, text="Gifted Vicious Bee (-15% Boss Cooldown)", variable=self.gifted_var,
            command=lambda: self.save_config(silent=True), font=("Segoe UI", 9, "bold"),
            bg=self.c_card, fg=self.c_green, selectcolor=self.c_input,
            activebackground=self.c_card, activeforeground=self.c_green
        ).pack(anchor="w")

        tk.Checkbutton(
            opts_card, text="Auto-Start with Windows & Auto-Track Bee Swarm (Place ID 1537690962)",
            variable=self.autostart_var, command=lambda: self.save_config(silent=True),
            font=("Segoe UI", 9), bg=self.c_card, fg=self.c_text, selectcolor=self.c_input,
            activebackground=self.c_card, activeforeground=self.c_text
        ).pack(anchor="w", pady=(4, 0))

        # Boss Timer Grid (2 columns x 3 rows)
        grid_frame = tk.Frame(page, bg=self.c_bg)
        grid_frame.pack(fill="both", expand=True)

        self.timer_labels = {}
        for idx, boss in enumerate(BOSS_LIST):
            r, c = divmod(idx, 2)
            card = tk.Frame(grid_frame, bg=self.c_card, padx=12, pady=10)
            card.grid(row=r, column=c, sticky="nsew", padx=(0 if c == 0 else 6, 6 if c == 0 else 0), pady=4)
            grid_frame.columnconfigure(c, weight=1)

            tk.Label(card, text=boss, font=("Segoe UI", 10, "bold"), bg=self.c_card, fg=self.c_gold).pack(anchor="w")
            st_lbl = tk.Label(card, text="Ready (Click Refresh)", font=("Consolas", 9), bg=self.c_card, fg=self.c_green)
            st_lbl.pack(anchor="w", pady=(3, 0))
            self.timer_labels[boss] = st_lbl

        # Bottom Quick Action Strip
        bar = tk.Frame(page, bg=self.c_bg)
        bar.pack(fill="x", pady=(8, 0))

        tk.Button(
            bar, text="🔄 Sync Timers", command=lambda: threading.Thread(target=self.refresh_local_timer_cards, daemon=True).start(),
            font=("Segoe UI", 9, "bold"), bg=self.c_card, fg=self.c_text, relief="flat", padx=12, pady=6, cursor="hand2"
        ).pack(side="left")

        tk.Button(
            bar, text="⬆️ Check GitHub Update", command=lambda: threading.Thread(target=self.check_github_update, args=(True,), daemon=True).start(),
            font=("Segoe UI", 9, "bold"), bg=self.c_card, fg=self.c_gold, relief="flat", padx=12, pady=6, cursor="hand2"
        ).pack(side="right")

    def build_discord_page(self):
        page = tk.Frame(self.main_area, bg=self.c_bg)
        self.pages["discord"] = page

        card = tk.Frame(page, bg=self.c_card, padx=16, pady=14)
        card.pack(fill="x")

        fields = [
            ("PC Identifier:", self.pc_id_var, False),
            ("Discord User ID:", self.user_id_var, False),
            ("Personal Bot Token (Enables Slash Commands):", self.bot_token_var, True),
            ("Bot Target Channel ID (Required for Bot):", self.channel_id_var, False),
            ("Webhook URL (Fallback if no Bot):", self.webhook_var, False),
        ]

        for idx, (label_text, var, secret) in enumerate(fields):
            tk.Label(card, text=label_text, font=("Segoe UI", 9, "bold"), bg=self.c_card, fg=self.c_text).pack(anchor="w", pady=(4 if idx > 0 else 0, 2))
            tk.Entry(
                card, textvariable=var, font=("Consolas", 9), bg=self.c_input, fg=self.c_text,
                insertbackground=self.c_text, relief="flat", show="*" if secret else ""
            ).pack(fill="x", ipady=5, pady=(0, 4))

        info = tk.Label(
            card,
            text="ℹ️ When Personal Bot Token + Channel ID are set, your bot hosts /timers, /log, /reset, /reset_all, and /update privately!",
            font=("Segoe UI", 8), bg=self.c_card, fg=self.c_muted, wraplength=480, justify="left"
        )
        info.pack(anchor="w", pady=(6, 10))

        tk.Button(
            card, text="💾 Save & Connect Discord", command=self.save_config,
            font=("Segoe UI", 10, "bold"), bg=self.c_gold, fg="#121318",
            activebackground=self.c_gold_hover, relief="flat", pady=8, cursor="hand2"
        ).pack(fill="x")

    def build_controls_page(self):
        page = tk.Frame(self.main_area, bg=self.c_bg)
        self.pages["controls"] = page

        card = tk.Frame(page, bg=self.c_card, padx=16, pady=16)
        card.pack(fill="x")

        tk.Label(card, text="Target Boss:", font=("Segoe UI", 10, "bold"), bg=self.c_card, fg=self.c_text).pack(anchor="w")
        ttk.Combobox(card, textvariable=self.manual_boss_var, values=BOSS_LIST, state="readonly", font=("Segoe UI", 10)).pack(fill="x", pady=(4, 14), ipady=3)

        tk.Button(
            card, text="⚔️ Log Selected Boss Kill Now", command=self.manual_kill,
            font=("Segoe UI", 9, "bold"), bg=self.c_gold, fg="#121318", relief="flat", pady=8, cursor="hand2"
        ).pack(fill="x", pady=(0, 8))

        tk.Button(
            card, text="🔄 Reset Selected Boss Timer to Ready", command=self.reset_selected_boss,
            font=("Segoe UI", 9, "bold"), bg=self.c_input, fg=self.c_text, relief="flat", pady=8, cursor="hand2"
        ).pack(fill="x", pady=(0, 8))

        tk.Button(
            card, text="🔁 Force-Refresh Discord Status Embed", command=self.refresh_discord_embed,
            font=("Segoe UI", 9, "bold"), bg=self.c_input, fg=self.c_text, relief="flat", pady=8, cursor="hand2"
        ).pack(fill="x", pady=(0, 8))

        tk.Button(
            card, text="🗑️ Reset ALL Boss Timers", command=self.reset_all_bosses,
            font=("Segoe UI", 9, "bold"), bg=self.c_red, fg="#121318", relief="flat", pady=8, cursor="hand2"
        ).pack(fill="x", pady=(6, 0))

    def build_logs_page(self):
        page = tk.Frame(self.main_area, bg=self.c_bg)
        self.pages["logs"] = page

        self.log_box = scrolledtext.ScrolledText(
            page, font=("Consolas", 8), bg="#0d0e12", fg=self.c_text, relief="flat", state="disabled"
        )
        self.log_box.pack(fill="both", expand=True)

    def set_status_ui(self, pill_text, side_text, color):
        def _upd():
            self.banner_pill.configure(text=pill_text, fg=color)
            self.side_status_lbl.configure(text=side_text, fg=color)
        self.root.after(0, _upd)

    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        def _append():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", f"[{timestamp}] {message}\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        self.root.after(0, _append)

    # --- SERVER API HELPERS (USED BY BOTH GUI & PERSONAL BOT SLASH COMMANDS) ---
    def has_valid_config(self, show_popup=False):
        uid = self.cfg.get("user_id", "").strip()
        bot_token = self.cfg.get("bot_token", "").strip()
        channel_id = self.cfg.get("channel_id", "").strip()
        webhook = self.cfg.get("webhook_url", "").strip()

        if not uid:
            if show_popup:
                messagebox.showerror("Missing User ID", "Enter your Discord User ID under Discord & Bot settings.")
            return False
        if bot_token and not channel_id:
            if show_popup:
                messagebox.showerror("Missing Channel ID", "Personal Bot Token requires a Bot Target Channel ID.")
            return False
        if not (bot_token and channel_id) and not webhook:
            if show_popup:
                messagebox.showerror("Missing Delivery", "Provide either (Bot Token + Channel ID) OR a Webhook URL.")
            return False
        return True

    def register_client(self):
        payload = {
            "pc_id": self.cfg["pc_id"],
            "user_id": self.cfg["user_id"],
            "bot_token": self.cfg["bot_token"],
            "channel_id": self.cfg["channel_id"],
            "webhook_url": self.cfg["webhook_url"],
            "client_version": CLIENT_VERSION
        }
        try:
            r = requests.post(f"{SERVER_URL}/register", json=payload, timeout=10)
            if r.status_code == 200:
                mode = r.json().get("mode", "unknown")
                self.log(f"✅ Connected [{self.cfg['pc_id']}] to server (Mode: {mode}).")
                self.registered_this_session = True
                self.refresh_local_timer_cards()
                return True
            else:
                self.log(f"⚠️ Server registration failed ({r.status_code}): {r.text}")
        except Exception as e:
            self.log(f"❌ Registration error: {e}")
        return False

    def send_kill(self, boss, source="OCR"):
        payload = {
            "pc_id": self.cfg["pc_id"],
            "user_id": self.cfg["user_id"],
            "bot_token": self.cfg["bot_token"],
            "channel_id": self.cfg["channel_id"],
            "webhook_url": self.cfg["webhook_url"],
            "boss": boss,
            "gifted_vicious": self.cfg["gifted_vicious"]
        }
        try:
            r = requests.post(f"{SERVER_URL}/log_kill", json=payload, timeout=10)
            if r.status_code == 200:
                self.log(f"🚨 [{source}] Logged {boss} kill -> Discord updated!")
                self.refresh_local_timer_cards()
                return True
            else:
                self.log(f"⚠️ Server rejected kill ({r.status_code}): {r.text}")
        except Exception as e:
            self.log(f"❌ Failed to send {boss} kill: {e}")
        return False

    def api_reset_boss(self, boss):
        try:
            if not self.registered_this_session:
                self.register_client()
            r = requests.post(f"{SERVER_URL}/reset_boss", json={"pc_id": self.cfg["pc_id"], "boss": boss}, timeout=10)
            if r.status_code == 200:
                if boss == "ALL":
                    self.recent_logs.clear()
                    self.log("🗑️ Reset ALL boss timers back to Ready!")
                else:
                    self.recent_logs.pop(boss, None)
                    self.log(f"🔄 Reset {boss} timer back to Ready!")
                self.refresh_local_timer_cards()
                return True
        except Exception as e:
            self.log(f"❌ Reset error: {e}")
        return False

    def api_fetch_status(self):
        try:
            if not self.registered_this_session:
                self.register_client()
            r = requests.post(f"{SERVER_URL}/client_status", json={"pc_id": self.cfg["pc_id"]}, timeout=10)
            if r.status_code == 200:
                return r.json()
        except Exception as e:
            self.log(f"❌ Status sync error: {e}")
        return None

    def refresh_local_timer_cards(self):
        if not self.has_valid_config(show_popup=False):
            return
        data = self.api_fetch_status()
        if not data:
            return
        timers = data.get("timers", {})
        def _upd_cards():
            for b, lbl in self.timer_labels.items():
                st = timers.get(b, "Ready")
                color = self.c_green if ("READY" in st.upper() or "ACTIVE" in st.upper()) else self.c_gold
                lbl.configure(text=st, fg=color)
        self.root.after(0, _upd_cards)

    # --- BUTTON HANDLERS ---
    def manual_kill(self):
        self.save_config(silent=True)
        if not self.has_valid_config(show_popup=True):
            return
        boss = self.manual_boss_var.get()
        threading.Thread(target=self.send_kill, args=(boss, "Manual"), daemon=True).start()

    def reset_selected_boss(self):
        self.save_config(silent=True)
        if not self.has_valid_config(show_popup=True):
            return
        boss = self.manual_boss_var.get()
        threading.Thread(target=self.api_reset_boss, args=(boss,), daemon=True).start()

    def reset_all_bosses(self):
        self.save_config(silent=True)
        if not self.has_valid_config(show_popup=True):
            return
        if not messagebox.askyesno("Reset All Timers", "Reset ALL boss timers back to Ready?"):
            return
        threading.Thread(target=self.api_reset_boss, args=("ALL",), daemon=True).start()

    def refresh_discord_embed(self):
        self.save_config(silent=True)
        if not self.has_valid_config(show_popup=True):
            return
        def _w():
            if self.api_fetch_status():
                self.refresh_local_timer_cards()
                self.log("🔁 Force-refreshed Discord embed & dashboard!")
        threading.Thread(target=_w, daemon=True).start()

    def toggle_auto_watch(self):
        self.auto_watch_enabled = not self.auto_watch_enabled
        if self.auto_watch_enabled:
            self.toggle_btn.configure(text="⏸ PAUSE", bg=self.c_gold, fg="#121318")
            self.log("▶️ Auto-detector resumed.")
        else:
            self.active_scanning = False
            self.toggle_btn.configure(text="▶ RESUME", bg=self.c_red, fg="#121318")
            self.set_status_ui("Paused", "● PAUSED", self.c_red)
            self.log("⏸ Auto-detector paused.")

    # --- GITHUB UPDATER ---
    def github_update_loop(self):
        time.sleep(2)
        while True:
            self.check_github_update(manual=False)
            time.sleep(1800)

    def check_github_update(self, manual=False):
        if self.updating_now:
            return
        try:
            headers = {"Accept": "application/vnd.github+json", "User-Agent": "BossTracker"}
            r = requests.get(GITHUB_LATEST_RELEASE_API, headers=headers, timeout=10)
            if r.status_code != 200:
                if manual:
                    self.log(f"ℹ️ GitHub check status: HTTP {r.status_code}")
                return

            release = r.json()
            clean_remote_ver = str(release.get("tag_name", CLIENT_VERSION)).strip().lstrip("vV")
            notes = (release.get("body") or "No release notes provided.").strip()

            exe_asset_url = None
            for asset in release.get("assets", []):
                if asset.get("name", "").lower().endswith(".exe") and "uninstall" not in asset.get("name", "").lower():
                    exe_asset_url = asset.get("browser_download_url")
                    break

            if parse_version(clean_remote_ver) > parse_version(CLIENT_VERSION) and exe_asset_url:
                if not manual and clean_remote_ver in self.declined_versions:
                    return

                self.log(f"🆕 Update v{clean_remote_ver} found on GitHub!")
                user_choice = []
                prompt_event = threading.Event()

                def ask_user():
                    ans = messagebox.askyesno(
                        f"Update Available — {APP_NAME}",
                        f"A new version (v{clean_remote_ver}) is available on GitHub!\n"
                        f"Current version: v{CLIENT_VERSION}\n\n"
                        f"What's New:\n{notes[:400]}\n\n"
                        "Do you want to download and install this update now?"
                    )
                    user_choice.append(ans)
                    prompt_event.set()

                self.root.after(0, ask_user)
                prompt_event.wait()

                if not user_choice or not user_choice[0]:
                    self.declined_versions.add(clean_remote_ver)
                    self.log(f"⏭️ User skipped update v{clean_remote_ver}.")
                    return

                self.updating_now = True
                self.personal_bot.stop()
                self.log(f"⬇️ Downloading v{clean_remote_ver} from GitHub...")
                self.set_status_ui(f"Updating v{clean_remote_ver}...", "● UPDATING", self.c_gold)

                if not getattr(sys, "frozen", False):
                    self.log(f"ℹ️ Running as .py script — download at: {exe_asset_url}")
                    self.updating_now = False
                    return

                new_exe_path = os.path.join(APP_DIR, "BossTracker_new.exe")
                with requests.get(exe_asset_url, stream=True, timeout=60) as dl:
                    dl.raise_for_status()
                    with open(new_exe_path, "wb") as f:
                        for chunk in dl.iter_content(chunk_size=65536):
                            if chunk:
                                f.write(chunk)

                current_exe = sys.executable
                swap_cmd = (
                    f'ping 127.0.0.1 -n 3 > nul & '
                    f'move /y "{new_exe_path}" "{current_exe}" > nul 2>&1 & '
                    f'start "" "{current_exe}"'
                )
                subprocess.Popen(
                    ["cmd.exe", "/c", swap_cmd],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
                )
                self.root.after(500, self.root.destroy)

            elif manual:
                self.log(f"✅ Already on the latest version (v{CLIENT_VERSION}).")
        except Exception as e:
            self.updating_now = False
            if manual:
                self.log(f"⚠️ Update check error: {e}")

    # --- OCR & GAME WATCHER ---
    def get_window_bottom_right_region(self, win_rect):
        bw = int(win_rect["width"] * 0.34)
        bh = int(win_rect["height"] * 0.44)
        return {
            "left": win_rect["left"] + (win_rect["width"] - bw),
            "top": win_rect["top"] + (win_rect["height"] - bh),
            "width": bw,
            "height": bh
        }

    def match_boss_text(self, screen_text):
        lines = [line.strip() for line in screen_text.splitlines() if line.strip()]
        best_match = (None, None, 0.0)

        for line in lines:
            clean_line = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in line.lower())
            words = clean_line.split()
            if not words:
                continue

            if not word_fuzzy_present("defeated", words, threshold=0.72):
                continue

            for boss_name, rule in BOSS_RULES.items():
                if any(word_fuzzy_present(fw, words, threshold=0.75) for fw in rule["forbidden_words"]):
                    continue
                if not all(word_fuzzy_present(rw, words, threshold=0.78) for rw in rule["required_words"]):
                    continue

                score = difflib.SequenceMatcher(None, clean_line, rule["phrase"]).ratio()
                if rule["phrase"] in clean_line:
                    score = 1.0

                if score >= 0.75 and score > best_match[2]:
                    best_match = (boss_name, line, score)

        return best_match

    def game_watcher_loop(self):
        self.log("👀 Watcher started. Waiting for Bee Swarm Simulator (Place ID 1537690962)...")
        if not os.path.exists(TESSERACT_PATH):
            self.log(f"⚠️ Tesseract OCR not found at {TESSERACT_PATH}.")

        with mss() as sct:
            while True:
                if not self.auto_watch_enabled or self.updating_now:
                    time.sleep(1.0)
                    continue

                if not self.has_valid_config(show_popup=False):
                    self.set_status_ui("Setup Required", "● SETUP", self.c_gold)
                    time.sleep(2.0)
                    continue

                game_win = find_bee_swarm_window()
                if not game_win:
                    if self.active_scanning:
                        self.active_scanning = False
                        self.log("💤 Bee Swarm closed -> Standby mode.")
                    self.set_status_ui("Standby (Waiting for Game)", "● STANDBY", self.c_gold)
                    time.sleep(2.5)
                    continue

                hwnd, win_title, win_rect = game_win
                if not self.active_scanning:
                    self.active_scanning = True
                    self.log(f"🎮 Bee Swarm detected ({win_rect['width']}x{win_rect['height']}) -> Scanning ACTIVE!")
                    self.set_status_ui("ACTIVE — Tracking", "● ACTIVE", self.c_green)
                    if not self.registered_this_session:
                        self.register_client()

                if not os.path.exists(TESSERACT_PATH):
                    time.sleep(2.0)
                    continue

                try:
                    region = self.get_window_bottom_right_region(win_rect)
                    shot = sct.grab(region)
                    raw_img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
                    processed_img = preprocess_for_ocr(raw_img)
                    text = pytesseract.image_to_string(processed_img, config="--psm 6")
                    boss, matched_line, score = self.match_boss_text(text)

                    if boss:
                        now = time.time()
                        if now - self.recent_logs.get(boss, 0) > 30:
                            self.recent_logs[boss] = now
                            self.log(f"🎯 Match ({score:.0%}): '{matched_line}' -> {boss}")
                            self.send_kill(boss, source="Auto-OCR")
                except Exception as e:
                    self.log(f"⚠️ OCR error: {e}")

                time.sleep(0.8)


if __name__ == "__main__":
    root = tk.Tk()
    app = BossTrackerApp(root)
    root.mainloop()
