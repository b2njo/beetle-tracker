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
import re
import secrets
import shutil
import hashlib
import tempfile
import asyncio
import tkinter as tk
from tkinter import messagebox, scrolledtext
import requests
import pytesseract
from mss import mss
from PIL import Image, ImageOps, ImageDraw, ImageTk

from ui import UIMixin

try:
    import pystray
    HAS_PYSTRAY = True
except ImportError:
    HAS_PYSTRAY = False

try:
    import discord
    from discord import app_commands
    HAS_DISCORD_PY = True
except ImportError:
    HAS_DISCORD_PY = False

# --- HARDCODED GITHUB REPO & SERVER CONFIG ---
APP_NAME = "Boss Tracker"
CLIENT_VERSION = "1.0.6"
GITHUB_REPO = "b2njo/bss-boss-tracker"
GITHUB_LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
SERVER_URL = "https://b2njo.pythonanywhere.com"
STARTUP_REG_NAME = "BossTrackerBSS"
BEE_SWARM_PLACE_ID = "1537690962"
EMBED_COLOR_RED = 0xFF0000


def get_program_files_app_dir():
    pf_base = os.environ.get("ProgramFiles") or os.environ.get("ProgramW6432") or r"C:\Program Files"
    pf_app_dir = os.path.join(pf_base, "Boss Tracker")
    try:
        os.makedirs(pf_app_dir, exist_ok=True)
        test_file = os.path.join(pf_app_dir, ".write_test")
        with open(test_file, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(test_file)
        return pf_app_dir
    except Exception:
        fallback_dir = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Boss Tracker")
        os.makedirs(fallback_dir, exist_ok=True)
        return fallback_dir


if getattr(sys, "frozen", False):
    LAUNCH_DIR = os.path.dirname(sys.executable)
    EXE_PATH = f'"{sys.executable}"'
else:
    LAUNCH_DIR = os.path.dirname(os.path.abspath(__file__))
    EXE_PATH = f'"{sys.executable}" "{os.path.abspath(__file__)}"'

APP_DIR = get_program_files_app_dir()
ICONS_DIR = os.path.join(APP_DIR, "Icons")
CONFIG_FILE = os.path.join(APP_DIR, "boss_tracker_config.json")
PENDING_FILE = os.path.join(APP_DIR, "pending_kills.json")
TIMERS_FILE = os.path.join(APP_DIR, "local_timers.json")
PREVIEW_FILE = os.path.join(APP_DIR, "ocr_preview.png")
ICON_FILE = os.path.join(ICONS_DIR, "boss_tracker.ico")

LOCAL_TESS = os.path.join(APP_DIR, "Tesseract-OCR", "tesseract.exe")
LAUNCH_TESS = os.path.join(LAUNCH_DIR, "Tesseract-OCR", "tesseract.exe")
DEFAULT_TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

if os.path.exists(LOCAL_TESS):
    TESSERACT_PATH = LOCAL_TESS
elif os.path.exists(LAUNCH_TESS):
    TESSERACT_PATH = LAUNCH_TESS
else:
    TESSERACT_PATH = DEFAULT_TESS

pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

BOSS_RULES = {
    "King Beetle": {
        "phrases": ["defeated king beetle"],
        "required_words": ["king", "beetle"],
        "forbidden_words": [],
        "cooldown": 24 * 3600,
        "badge_color": (245, 185, 66),
        "glyph": "KB",
        "icon_file": "king_beetle.png",
        "icon_url": "https://static.wikia.nocookie.net/bee-swarm-simulator/images/1/1a/King_Beetle.png"
    },
    "Coconut Crab": {
        "phrases": ["defeated coconut crab"],
        "required_words": ["coconut", "crab"],
        "forbidden_words": [],
        "cooldown": 36 * 3600,
        "badge_color": (251, 146, 60),
        "glyph": "CC",
        "icon_file": "coconut_crab.png",
        "icon_url": "https://static.wikia.nocookie.net/bee-swarm-simulator/images/9/9e/Coconut_Crab.png"
    },
    "Tunnel Bear": {
        "phrases": ["defeated tunnel bear"],
        "required_words": ["tunnel", "bear"],
        "forbidden_words": [],
        "cooldown": 48 * 3600,
        "badge_color": (168, 85, 247),
        "glyph": "TB",
        "icon_file": "tunnel_bear.png",
        "icon_url": "https://static.wikia.nocookie.net/bee-swarm-simulator/images/3/3c/Tunnel_Bear.png"
    },
    "Stump Snail": {
        "phrases": ["defeated stump snail"],
        "required_words": ["stump", "snail"],
        "forbidden_words": [],
        "cooldown": 96 * 3600,
        "badge_color": (74, 222, 128),
        "glyph": "SS",
        "icon_file": "stump_snail.png",
        "icon_url": "https://static.wikia.nocookie.net/bee-swarm-simulator/images/5/53/Stump_Snail.png"
    },
    "Commando Chick": {
        "phrases": ["captured commando chick", "defeated commando chick"],
        "required_words": ["commando"],
        "forbidden_words": ["mondo"],
        "cooldown": 30 * 60,
        "badge_color": (96, 165, 250),
        "glyph": "CM",
        "icon_file": "commando_chick.png",
        "icon_url": "https://static.wikia.nocookie.net/bee-swarm-simulator/images/7/73/Commando_Chick.png"
    },
    "Mondo Chick": {
        "phrases": ["defeated mondo chick"],
        "required_words": ["mondo"],
        "forbidden_words": ["commando"],
        "cooldown": 60 * 60,
        "badge_color": (244, 114, 182),
        "glyph": "MC",
        "icon_file": "mondo_chick.png",
        "icon_url": "https://static.wikia.nocookie.net/bee-swarm-simulator/images/4/45/Mondo_Chick.png"
    }
}

BOSS_LIST = list(BOSS_RULES.keys())


def get_bundled_resource_path(rel_path: str) -> str:
    base = getattr(sys, "_MEIPASS", LAUNCH_DIR)
    return os.path.join(base, rel_path)


def ensure_app_icon():
    os.makedirs(ICONS_DIR, exist_ok=True)
    for src in [
        get_bundled_resource_path(os.path.join("assets", "boss_tracker.ico")),
        os.path.join(LAUNCH_DIR, "boss_tracker.ico"),
        os.path.join(APP_DIR, "boss_tracker.ico"),
    ]:
        if os.path.exists(src):
            try:
                with open(src, "rb") as rf, open(ICON_FILE, "wb") as wf:
                    wf.write(rf.read())
                return ICON_FILE
            except Exception:
                pass
    try:
        size = 64
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([2, 2, 62, 62], radius=14, fill=(24, 24, 32, 255), outline=(245, 185, 66, 255), width=3)
        img.save(ICON_FILE, format="ICO", sizes=[(64, 64), (32, 32), (16, 16)])
        return ICON_FILE
    except Exception:
        return None


def make_fallback_boss_icon(boss_name: str, size: int = 34) -> Image.Image:
    rule = BOSS_RULES.get(boss_name, {})
    color = rule.get("badge_color", (245, 185, 66))
    glyph = rule.get("glyph", boss_name[:2].upper())
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([1, 1, size - 2, size - 2], radius=8, fill=(39, 42, 54, 255), outline=color + (255,), width=2)
    draw.text((size // 2 - 8, size // 2 - 7), glyph, fill=color + (255,))
    return img


def get_or_cache_boss_icon(boss_name: str, size: int = 34) -> Image.Image:
    os.makedirs(ICONS_DIR, exist_ok=True)
    rule = BOSS_RULES.get(boss_name, {})
    icon_filename = rule.get("icon_file", boss_name.lower().replace(" ", "_") + ".png")
    cached_path = get_bundled_resource_path(os.path.join("assets", icon_filename))
    if os.path.exists(cached_path):
        try:
            return Image.open(cached_path).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
        except Exception:
            pass
    return make_fallback_boss_icon(boss_name, size=size)


def stage_unpacked_files():
    os.makedirs(APP_DIR, exist_ok=True)
    os.makedirs(ICONS_DIR, exist_ok=True)
    ensure_app_icon()


def draw_rounded_rect(canvas: tk.Canvas, x1: int, y1: int, x2: int, y2: int, r: int = 12, **kwargs):
    r = max(1, min(r, (x2 - x1) // 2, (y2 - y1) // 2))
    points = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
        x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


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
            winreg.SetValueEx(key, STARTUP_REG_NAME, 0, winreg.REG_SZ, EXE_PATH)
        else:
            try:
                winreg.DeleteValue(key, STARTUP_REG_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
        return True
    except Exception:
        return False


user32 = ctypes.windll.user32


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


def preprocess_for_ocr(img):
    w, h = img.size
    upscaled = img.resize((w * 2, h * 2), Image.Resampling.LANCZOS)
    gray = ImageOps.grayscale(upscaled)
    inverted = ImageOps.invert(gray)
    return ImageOps.autocontrast(inverted, cutoff=2)


def word_fuzzy_present(target_word, screen_words, threshold=0.78):
    for w in screen_words:
        if abs(len(w) - len(target_word)) > 2:
            continue
        if target_word in w or difflib.SequenceMatcher(None, w, target_word).ratio() >= threshold:
            return True
    return False


def detect_boss_from_ocr_text(text: str):
    low = " ".join((text or "").lower().split())
    words = [w.strip("[]()!.,:;") for w in low.split()]
    for boss, rule in BOSS_RULES.items():
        if any(p in low for p in rule.get("phrases", [])):
            return boss
        req = rule.get("required_words", [])
        forbidden = rule.get("forbidden_words", [])
        if req and all(word_fuzzy_present(rw, words) for rw in req):
            if not any(word_fuzzy_present(fw, words) for fw in forbidden):
                if "captured" in low or "defeated" in low:
                    return boss
    return None


class PersonalDiscordBotWorker:
    def __init__(self, app_ref):
        self.app = app_ref
        self.loop = None
        self.client = None
        self.running_token = None
        self.thread = None

    def start_or_restart(self, token):
        token = (token or "").strip()
        if not HAS_DISCORD_PY or token == self.running_token:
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
            embed = discord.Embed(title=f"🐝 Boss Tracker — {self.app.cfg['pc_id']}", description="\n".join(lines), color=EMBED_COLOR_RED)
            embed.set_footer(text=f"Total Kills: {data.get('kill_count', 0)}")
            await interaction.followup.send(embed=embed, ephemeral=True)

        @tree.command(name="log", description="Manually log a boss kill")
        @app_commands.choices(boss=[app_commands.Choice(name=b, value=b) for b in BOSS_LIST])
        async def p_log(interaction: discord.Interaction, boss: str):
            await interaction.response.defer(ephemeral=True)
            ok = self.app.send_kill(boss, source="Personal-Bot /log")
            await interaction.followup.send(f"✅ Logged **{boss}** kill!" if ok else f"📥 Queued **{boss}** kill!", ephemeral=True)

        @tree.command(name="reset", description="Reset a boss timer back to Ready")
        @app_commands.choices(boss=[app_commands.Choice(name=b, value=b) for b in BOSS_LIST])
        async def p_reset(interaction: discord.Interaction, boss: str):
            await interaction.response.defer(ephemeral=True)
            ok = self.app.api_reset_boss(boss)
            await interaction.followup.send(f"🔄 Reset **{boss}**!" if ok else "⚠️ Reset failed, try again.", ephemeral=True)

        @tree.command(name="reset_all", description="Reset ALL boss timers back to Ready")
        async def p_reset_all(interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            ok = self.app.api_reset_boss("ALL")
            await interaction.followup.send("🗑️ Reset **ALL** timers!" if ok else "⚠️ Reset failed, try again.", ephemeral=True)

        @tree.command(name="update", description="Force-refresh your live Discord status embed")
        async def p_update(interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            self.app.register_client(force_sync=True)
            data = self.app.api_fetch_status()
            await interaction.followup.send("🔁 Live Discord dashboard embed refreshed!" if data else "⚠️ Could not refresh dashboard.", ephemeral=True)

        try:
            self.loop.run_until_complete(bot.start(token))
        except Exception as e:
            self.app.log(f"⚠️ Personal Bot stopped: {e}")
        finally:
            self.loop.close()


class BossTrackerApp(UIMixin):
    rules = BOSS_RULES
    boss_icon = staticmethod(get_or_cache_boss_icon)

    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} — v{CLIENT_VERSION}")
        self.root.geometry("760x535")
        self.root.configure(bg="#121318")
        self.root.resizable(False, False)

        stage_unpacked_files()
        if ICON_FILE and os.path.exists(ICON_FILE):
            try:
                self.root.iconbitmap(ICON_FILE)
            except Exception:
                pass

        self.auto_watch_enabled = True
        self.shutting_down = False
        self.active_tab = "dashboard"
        self.queue_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.tray_icon = None
        self.local_timers = self.load_local_timers()  # boss -> respawn_timestamp
        self.kill_count = 0
        self.timer_labels = {}

        self.cfg = self.load_config()
        self.personal_bot = PersonalDiscordBotWorker(self)
        self.build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close_window)

        if HAS_PYSTRAY:
            self.tray_icon = self.setup_system_tray(ICON_FILE)

        if self.cfg.get("mode") in (None, "bot") and self.cfg.get("bot_token") and self.cfg.get("channel_id"):
            self.personal_bot.start_or_restart(self.cfg["bot_token"])

        self.log(f"📁 Storage & Icons directory: {APP_DIR}")
        threading.Thread(target=self.register_client, daemon=True).start()
        threading.Thread(target=self.pending_queue_loop, daemon=True).start()
        threading.Thread(target=self.timer_sync_loop, daemon=True).start()
        self.schedule_ui_tick()
        for target in (self.ocr_loop, self.check_update):
            threading.Thread(target=target, daemon=True).start()

    def capture_game(self):
        """Bottom-right of the focused Roblox window, where notifications appear."""
        hwnd = user32.FindWindowW(None, "Roblox")
        if not hwnd or user32.GetForegroundWindow() != hwnd:
            return None
        r = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        w, h = r.right - r.left, r.bottom - r.top
        if w < 200 or h < 200:
            return None
        box = {"left": r.left + w // 2, "top": r.top + h // 3, "width": w // 2, "height": h - h // 3}
        with mss() as sct:
            shot = sct.grab(box)
        return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")

    def in_bee_swarm(self):
        """Reads the newest Roblox log; allows OCR if no join line is found."""
        try:
            logs = glob.glob(os.path.join(os.environ["LOCALAPPDATA"], "Roblox", "logs", "*.log"))
            with open(max(logs, key=os.path.getmtime), encoding="utf-8", errors="ignore") as f:
                places = re.findall(r"Joining game '[^']*' place (\d+)", f.read())
            return not places or places[-1] == BEE_SWARM_PLACE_ID
        except Exception:
            return True

    def ocr_loop(self):
        mondo_hour = None
        while not self.stop_event.wait(2):
            try:
                img = self.capture_game() if self.auto_watch_enabled else None
                if img is None or not self.in_bee_swarm():
                    continue
                boss = detect_boss_from_ocr_text(pytesseract.image_to_string(preprocess_for_ocr(img)))
                if not boss or time.time() < self.local_timers.get(boss, 0):
                    continue
                if boss == "Mondo Chick":
                    if mondo_hour == int(time.time() // 3600):
                        continue
                    mondo_hour = int(time.time() // 3600)
                self.send_kill(boss, source="OCR")
            except pytesseract.TesseractNotFoundError:
                self.log("⚠️ Tesseract not installed: automatic logging is off.")
                return
            except Exception as e:
                self.log(f"⚠️ OCR error: {e}")
                self.stop_event.wait(30)

    def test_ocr(self):
        self.log("📸 Click into Roblox, capturing in 4s...")
        def run():
            img = self.capture_game()
            if img is None:
                return self.log("⚠️ Roblox window not focused.")
            img.save(PREVIEW_FILE)
            os.startfile(PREVIEW_FILE)
        self.root.after(4000, run)

    def check_update(self):
        if not getattr(sys, "frozen", False):
            return
        try:
            rel = requests.get(GITHUB_LATEST_RELEASE_API, timeout=10).json()
            if parse_version(rel.get("tag_name")) > parse_version(CLIENT_VERSION):
                asset = next(a for a in rel["assets"] if a["name"] == "BossTracker.exe")
                self.root.after(0, self.offer_update, rel["tag_name"], asset)
        except Exception:
            pass

    def offer_update(self, tag, asset):
        if not messagebox.askyesno("Update available", f"Version {tag} is available. Install now?"):
            return
        exe = sys.executable
        new = exe + ".new"
        try:
            data = requests.get(asset["browser_download_url"], timeout=120).content
            digest = asset.get("digest")
            if len(data) != asset["size"] or (digest and digest != "sha256:" + hashlib.sha256(data).hexdigest()):
                raise ValueError("download is incomplete or corrupted")
            with open(new, "wb") as f:
                f.write(data)
        except Exception as e:
            return messagebox.showerror("Update failed", str(e))
        os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        subprocess.Popen(f'cmd /s /c "ping 127.0.0.1 -n 6 >nul & move /y "{new}" "{exe}" & start "" "{exe}""',
                         creationflags=subprocess.CREATE_NO_WINDOW)
        self.quit_application()

    def uninstall(self):
        src = get_bundled_resource_path("Uninstall.exe")
        if not os.path.exists(src):
            return messagebox.showinfo("Uninstall", "Uninstaller is only included in the built .exe.")
        dst = shutil.copy(src, tempfile.mkdtemp())
        os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        os.startfile(dst)

    def get_api_headers(self):
        return {"X-App-Key": self.cfg["pc_key"], "Content-Type": "application/json"}

    def has_valid_config(self, show_popup=False):
        cfg = self.cfg
        ok = bool(cfg.get("pc_id")) and (bool(cfg.get("webhook_url")) or (bool(cfg.get("bot_token")) and bool(cfg.get("channel_id"))))
        if not ok and show_popup:
            messagebox.showwarning("Missing Config", "Set Webhook URL or Personal Bot Token + Channel ID first.")
        return ok

    def load_config(self):
        defaults = {
            "pc_id": generate_default_pc_id(),
            "user_id": "",
            "bot_token": "",
            "channel_id": "",
            "webhook_url": "",
            "gifted_vicious": True,
            "autostart_windows": True,
        }
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    defaults.update(json.load(f))
            except Exception:
                pass
        if not defaults.get("pc_key"):
            defaults["pc_key"] = secrets.token_hex(32)
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(defaults, f, indent=4)
        set_windows_autostart(defaults.get("autostart_windows", True))
        return defaults

    def save_config(self, silent=False):
        data = {
            "pc_id": self.pc_id_var.get().strip() or generate_default_pc_id(),
            "user_id": self.user_id_var.get().strip(),
            "bot_token": self.bot_token_var.get().strip(),
            "channel_id": self.channel_id_var.get().strip(),
            "webhook_url": self.webhook_var.get().strip(),
            "pc_key": self.cfg["pc_key"],
            "mode": self.mode_var.get(),
            "gifted_vicious": self.gifted_var.get(),
            "autostart_windows": self.autostart_var.get(),
        }
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        self.cfg = data
        set_windows_autostart(data["autostart_windows"])
        if data["mode"] == "bot" and data["bot_token"] and data["channel_id"]:
            self.personal_bot.start_or_restart(data["bot_token"])
        else:
            self.personal_bot.stop()
        if not silent:
            self.log("💾 Settings saved & applied.")
        threading.Thread(target=self.register_client, daemon=True).start()

    def _base_payload(self):
        payload = {
            "pc_id": self.cfg["pc_id"],
            "user_id": self.cfg.get("user_id", ""),
            "bot_token": self.cfg.get("bot_token", ""),
            "channel_id": self.cfg.get("channel_id", ""),
            "webhook_url": self.cfg.get("webhook_url", ""),
            "client_version": CLIENT_VERSION,
            "gifted_vicious": self.cfg.get("gifted_vicious", True),
        }
        mode = self.cfg.get("mode")
        if mode in ("off", "webhook"):  # only send the chosen delivery method
            payload["bot_token"] = payload["channel_id"] = ""
        if mode in ("off", "bot"):
            payload["webhook_url"] = ""
        return payload

    def register_client(self, force_sync=False):
        try:
            r = requests.post(f"{SERVER_URL}/register", headers=self.get_api_headers(), json=self._base_payload(), timeout=10)
            if r.status_code == 200:
                self.log(f"🔗 Registered with server ({r.json().get('mode')}).")
                self.sync_timers_with_server()
        except Exception as e:
            self.log(f"⚠️ Register failed: {e}")

    def api_fetch_status(self):
        try:
            r = requests.post(
                f"{SERVER_URL}/client_status",
                headers=self.get_api_headers(),
                json={"pc_id": self.cfg["pc_id"]},
                timeout=10,
            )
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
        return None

    def api_reset_boss(self, boss):
        try:
            r = requests.post(
                f"{SERVER_URL}/reset_boss",
                headers=self.get_api_headers(),
                json={"pc_id": self.cfg["pc_id"], "boss": boss},
                timeout=10,
            )
            if r.status_code == 200:
                if boss == "ALL":
                    self.local_timers.clear()
                else:
                    self.local_timers.pop(boss, None)
                self.save_local_timers()
                return True
        except Exception:
            pass
        return False

    def load_local_timers(self):
        if not os.path.exists(TIMERS_FILE):
            return {}
        try:
            with open(TIMERS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {k: float(v) for k, v in data.items() if v is not None}
        except Exception:
            return {}

    def save_local_timers(self):
        try:
            os.makedirs(APP_DIR, exist_ok=True)
            with open(TIMERS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.local_timers, f, indent=2)
        except Exception:
            pass

    def _load_pending(self):
        if not os.path.exists(PENDING_FILE):
            return []
        try:
            with open(PENDING_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    def _save_pending(self, items):
        with open(PENDING_FILE, "w", encoding="utf-8") as f:
            json.dump(items, f, indent=2)

    def queue_kill(self, boss):
        with self.queue_lock:
            items = self._load_pending()
            items.append({"boss": boss, "ts": time.time()})
            self._save_pending(items)

    def send_kill(self, boss, source="Manual"):
        cooldown = BOSS_RULES[boss]["cooldown"] * (0.85 if self.cfg.get("gifted_vicious", True) else 1.0)
        if boss != "Mondo Chick":
            self.local_timers[boss] = time.time() + cooldown
            self.save_local_timers()

        payload = self._base_payload()
        payload["boss"] = boss
        try:
            r = requests.post(f"{SERVER_URL}/log_kill", headers=self.get_api_headers(), json=payload, timeout=10)
            if r.status_code == 200:
                self.kill_count += 1
                self.log(f"⚔️ Logged {boss} ({source}) — Discord dashboard recreated.")
                return True
        except Exception as e:
            self.log(f"⚠️ Kill POST failed ({e}), saved locally & queueing {boss}.")
        self.queue_kill(boss)
        return False

    def flush_pending_kills(self):
        with self.queue_lock:
            items = self._load_pending()
            if not items:
                return
            remaining = []
            for item in items:
                payload = self._base_payload()
                payload["boss"] = item["boss"]
                payload["ts"] = item["ts"]
                try:
                    r = requests.post(f"{SERVER_URL}/log_kill", headers=self.get_api_headers(), json=payload, timeout=10)
                    if r.status_code != 200:
                        remaining.append(item)
                except Exception:
                    remaining.append(item)
            self._save_pending(remaining)

    def pending_queue_loop(self):
        while not self.stop_event.wait(20):
            if self.shutting_down:
                break
            self.flush_pending_kills()

    def sync_timers_with_server(self):
        self.flush_pending_kills()
        payload = {
            "pc_id": self.cfg["pc_id"],
            "user_id": self.cfg.get("user_id", ""),
            "client_version": CLIENT_VERSION,
            "timers": self.local_timers,
        }
        try:
            r = requests.post(f"{SERVER_URL}/sync_timers", headers=self.get_api_headers(), json=payload, timeout=10)
            if r.status_code == 200:
                data = r.json()
                raw_timers = data.get("raw_timers") or {}
                if not self._load_pending():
                    self.local_timers = {b: float(t) for b, t in raw_timers.items() if t is not None}
                self.save_local_timers()
                self.kill_count = int(data.get("kill_count", self.kill_count))
        except Exception:
            pass

    def timer_sync_loop(self, interval=60):
        while not self.stop_event.wait(interval):
            if self.shutting_down:
                break
            self.sync_timers_with_server()

    def log(self, msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}\n"
        def _append():
            if hasattr(self, "log_box"):
                self.log_box.configure(state="normal")
                self.log_box.insert("end", line)
                self.log_box.see("end")
                self.log_box.configure(state="disabled")
        try:
            self.root.after(0, _append)
        except Exception:
            pass

    def setup_system_tray(self, icon_path):
        try:
            tray_img = Image.open(icon_path).convert("RGBA") if (icon_path and os.path.exists(icon_path)) else make_fallback_boss_icon("King Beetle", 64)
            menu = pystray.Menu(
                pystray.MenuItem("Show", lambda i, it: self.root.after(0, self.show_from_tray), default=True),
                pystray.MenuItem("Quit", lambda i, it: self.root.after(0, self.quit_application)),
            )
            icon = pystray.Icon(STARTUP_REG_NAME, tray_img, APP_NAME, menu)
            threading.Thread(target=icon.run, daemon=True).start()
            return icon
        except Exception:
            return None

    def show_from_tray(self):
        self.root.deiconify()
        self.root.lift()

    def on_close_window(self):
        if self.tray_icon and not self.shutting_down:
            self.root.withdraw()
        else:
            self.quit_application()

    def quit_application(self):
        self.shutting_down = True
        self.stop_event.set()
        try:
            self.personal_bot.stop()
        except Exception:
            pass
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        self.root.destroy()


if __name__ == "__main__":
    user32.SetProcessDPIAware()
    root = tk.Tk()
    app = BossTrackerApp(root)
    root.mainloop()
