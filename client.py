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
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import requests
import pytesseract
from mss import mss
from PIL import Image, ImageOps

# --- HARDCODED GITHUB REPO & SERVER CONFIG ---
CLIENT_VERSION = "1.0.1"
GITHUB_REPO = "YOUR_GITHUB_USERNAME/YOUR_REPO_NAME"
GITHUB_LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
SERVER_URL = "https://b2njo.pythonanywhere.com"
STARTUP_REG_NAME = "BeeSwarmBossTracker"
BEE_SWARM_PLACE_ID = "1537690962"

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
    EXE_PATH = sys.executable
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    EXE_PATH = f'"{sys.executable}" "{os.path.abspath(__file__)}"'

CONFIG_FILE = os.path.join(APP_DIR, "bss_tracker_config.json")

LOCAL_TESS = os.path.join(APP_DIR, "Tesseract-OCR", "tesseract.exe")
DEFAULT_TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSERACT_PATH = LOCAL_TESS if os.path.exists(LOCAL_TESS) else DEFAULT_TESS
pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

BOSS_RULES = {
    "King Beetle": {
        "phrase": "defeated king beetle",
        "required_words": ["king", "beetle"],
        "forbidden_words": []
    },
    "Coconut Crab": {
        "phrase": "defeated coconut crab",
        "required_words": ["coconut", "crab"],
        "forbidden_words": []
    },
    "Tunnel Bear": {
        "phrase": "defeated tunnel bear",
        "required_words": ["tunnel", "bear"],
        "forbidden_words": []
    },
    "Stump Snail": {
        "phrase": "defeated stump snail",
        "required_words": ["stump", "snail"],
        "forbidden_words": []
    },
    "Commando Chick": {
        "phrase": "defeated commando chick",
        "required_words": ["commando"],
        "forbidden_words": ["mondo"]
    },
    "Mondo Chick": {
        "phrase": "defeated mondo chick",
        "required_words": ["mondo"],
        "forbidden_words": ["commando"]
    }
}

BOSS_LIST = list(BOSS_RULES.keys())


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


class BeeSwarmTrackerApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"Bee Swarm Auto Boss Tracker — v{CLIENT_VERSION}")
        self.root.geometry("580x730")
        self.root.configure(bg="#1e1e2e")
        self.root.resizable(False, False)

        self.auto_watch_enabled = True
        self.active_scanning = False
        self.registered_this_session = False
        self.updating_now = False
        self.declined_versions = set()
        self.recent_logs = {}

        self.cfg = self.load_config()
        self.build_ui()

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
        ok = set_windows_autostart(data["autostart_windows"])
        if not silent:
            self.log("Configuration saved to bss_tracker_config.json.")
            if data["autostart_windows"] and ok:
                self.log("🚀 Windows Auto-Start enabled.")

    def build_ui(self):
        bg = "#1e1e2e"
        card_bg = "#282a36"
        fg = "#f8f8f2"
        accent = "#f1fa8c"

        header = tk.Label(
            self.root,
            text=f"🐝 Bee Swarm Auto Boss Tracker (v{CLIENT_VERSION})",
            font=("Segoe UI", 15, "bold"),
            bg=bg,
            fg=accent
        )
        header.pack(pady=(12, 2))

        sub = tk.Label(
            self.root,
            text=f"Server: {SERVER_URL} | Repo: {GITHUB_REPO}",
            font=("Segoe UI", 8),
            bg=bg,
            fg="#6272a4"
        )
        sub.pack(pady=(0, 6))

        self.status_banner = tk.Label(
            self.root,
            text="🔍 Waiting for Roblox / Bee Swarm Simulator...",
            font=("Segoe UI", 10, "bold"),
            bg="#44475a",
            fg="#ffb86c",
            pady=6
        )
        self.status_banner.pack(fill="x", padx=16, pady=(0, 10))

        form = tk.Frame(self.root, bg=card_bg, padx=14, pady=12)
        form.pack(fill="x", padx=16)

        self.pc_id_var = tk.StringVar(value=self.cfg["pc_id"])
        self.user_id_var = tk.StringVar(value=self.cfg["user_id"])
        self.bot_token_var = tk.StringVar(value=self.cfg["bot_token"])
        self.channel_id_var = tk.StringVar(value=self.cfg["channel_id"])
        self.webhook_var = tk.StringVar(value=self.cfg["webhook_url"])
        self.gifted_var = tk.BooleanVar(value=self.cfg["gifted_vicious"])
        self.autostart_var = tk.BooleanVar(value=self.cfg.get("autostart_windows", is_windows_autostart_enabled()))

        fields = [
            ("PC Identifier:", self.pc_id_var, False),
            ("Discord User ID:", self.user_id_var, False),
            ("Personal Bot Token (Optional):", self.bot_token_var, True),
            ("Bot Target Channel ID:", self.channel_id_var, False),
            ("Webhook URL (Fallback):", self.webhook_var, False),
        ]

        for row_idx, (label_text, var, is_secret) in enumerate(fields):
            lbl = tk.Label(form, text=label_text, font=("Segoe UI", 9, "bold"), bg=card_bg, fg=fg, anchor="w")
            lbl.grid(row=row_idx, column=0, sticky="w", pady=4)
            entry = tk.Entry(
                form,
                textvariable=var,
                width=40,
                font=("Consolas", 9),
                bg="#44475a",
                fg=fg,
                insertbackground=fg,
                relief="flat",
                show="*" if is_secret else ""
            )
            entry.grid(row=row_idx, column=1, sticky="ew", padx=(10, 0), pady=4, ipady=3)

        chk_gifted = tk.Checkbutton(
            form,
            text="Gifted Vicious Bee (-15% Boss Respawn Cooldown)",
            variable=self.gifted_var,
            font=("Segoe UI", 9, "bold"),
            bg=card_bg,
            fg="#50fa7b",
            selectcolor="#44475a",
            activebackground=card_bg,
            activeforeground="#50fa7b"
        )
        chk_gifted.grid(row=len(fields), column=0, columnspan=2, sticky="w", pady=(6, 2))

        chk_autostart = tk.Checkbutton(
            form,
            text="Auto-Start with Windows & Auto-Track when Bee Swarm opens",
            variable=self.autostart_var,
            font=("Segoe UI", 9, "bold"),
            bg=card_bg,
            fg="#8be9fd",
            selectcolor="#44475a",
            activebackground=card_bg,
            activeforeground="#8be9fd"
        )
        chk_autostart.grid(row=len(fields) + 1, column=0, columnspan=2, sticky="w", pady=(2, 2))

        btn_frame = tk.Frame(self.root, bg=bg)
        btn_frame.pack(fill="x", padx=16, pady=10)

        tk.Button(
            btn_frame, text="💾 Save Config", command=self.save_config,
            font=("Segoe UI", 9, "bold"), bg="#6272a4", fg=fg, relief="flat", padx=10, pady=6, cursor="hand2"
        ).pack(side="left", padx=(0, 6))

        tk.Button(
            btn_frame, text="🔄 Check GitHub Update", command=lambda: threading.Thread(target=self.check_github_update, args=(True,), daemon=True).start(),
            font=("Segoe UI", 9, "bold"), bg="#bd93f9", fg="#1e1e2e", relief="flat", padx=10, pady=6, cursor="hand2"
        ).pack(side="left", padx=(0, 6))

        self.toggle_btn = tk.Button(
            btn_frame, text="⏸ Pause Auto-Detector", command=self.toggle_auto_watch,
            font=("Segoe UI", 9, "bold"), bg="#50fa7b", fg="#1e1e2e", relief="flat", padx=12, pady=6, cursor="hand2"
        )
        self.toggle_btn.pack(side="left", fill="x", expand=True)

        manual_frame = tk.Frame(self.root, bg=card_bg, padx=14, pady=8)
        manual_frame.pack(fill="x", padx=16, pady=(0, 10))

        tk.Label(manual_frame, text="Manual Kill Override:", font=("Segoe UI", 9, "bold"), bg=card_bg, fg=fg).pack(side="left")
        self.manual_boss_var = tk.StringVar(value=BOSS_LIST[0])
        boss_menu = ttk.Combobox(manual_frame, textvariable=self.manual_boss_var, values=BOSS_LIST, state="readonly", width=18)
        boss_menu.pack(side="left", padx=8)

        tk.Button(
            manual_frame, text="Send Kill Now", command=self.manual_kill,
            font=("Segoe UI", 9, "bold"), bg="#ffb86c", fg="#1e1e2e", relief="flat", padx=10, pady=3, cursor="hand2"
        ).pack(side="right")

        log_lbl = tk.Label(self.root, text="Live Auto-Detector & OCR Log:", font=("Segoe UI", 9, "bold"), bg=bg, fg=fg, anchor="w")
        log_lbl.pack(fill="x", padx=16)

        self.log_box = scrolledtext.ScrolledText(
            self.root, height=11, font=("Consolas", 8), bg="#191a21", fg="#f8f8f2", relief="flat", state="disabled"
        )
        self.log_box.pack(fill="both", expand=True, padx=16, pady=(4, 14))

    def set_banner(self, text, bg_color, fg_color):
        self.root.after(0, lambda: self.status_banner.configure(text=text, bg=bg_color, fg=fg_color))

    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        def _append():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", f"[{timestamp}] {message}\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        self.root.after(0, _append)

    def github_update_loop(self):
        time.sleep(2)
        while True:
            self.check_github_update(manual=False)
            time.sleep(1800)

    def check_github_update(self, manual=False):
        if self.updating_now:
            return
        try:
            headers = {"Accept": "application/vnd.github+json", "User-Agent": "BeeSwarmTracker"}
            r = requests.get(GITHUB_LATEST_RELEASE_API, headers=headers, timeout=10)
            if r.status_code == 404:
                if manual:
                    self.log("ℹ️ No GitHub releases published yet.")
                return
            if r.status_code != 200:
                if manual:
                    self.log(f"⚠️ GitHub check failed (HTTP {r.status_code}).")
                return

            release = r.json()
            tag_name = str(release.get("tag_name", CLIENT_VERSION)).strip()
            clean_remote_ver = tag_name.lstrip("vV")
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
                        "Update Available — Bee Swarm Tracker",
                        f"A new version (v{clean_remote_ver}) is available on GitHub!\n"
                        f"Your current version: v{CLIENT_VERSION}\n\n"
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
                self.log(f"⬇️ Downloading v{clean_remote_ver} from GitHub...")
                self.set_banner(f"⬇️ Downloading Update v{clean_remote_ver}...", "#6272a4", "#f1fa8c")

                if not getattr(sys, "frozen", False):
                    self.log(f"ℹ️ Running as .py script — download v{clean_remote_ver} manually at: {exe_asset_url}")
                    self.updating_now = False
                    return

                new_exe_path = os.path.join(APP_DIR, "BeeSwarmTracker_new.exe")
                with requests.get(exe_asset_url, stream=True, timeout=60) as dl:
                    dl.raise_for_status()
                    with open(new_exe_path, "wb") as f:
                        for chunk in dl.iter_content(chunk_size=65536):
                            if chunk:
                                f.write(chunk)

                self.log(f"✅ Update v{clean_remote_ver} ready! Restarting app...")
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
                self.log(f"✅ You are already on the latest version (v{CLIENT_VERSION}).")
        except Exception as e:
            self.updating_now = False
            if manual:
                self.log(f"⚠️ GitHub update check error: {e}")

    def has_valid_config(self, show_popup=False):
        uid = self.cfg.get("user_id", "").strip()
        bot_token = self.cfg.get("bot_token", "").strip()
        channel_id = self.cfg.get("channel_id", "").strip()
        webhook = self.cfg.get("webhook_url", "").strip()

        if not uid:
            if show_popup:
                messagebox.showerror("Missing User ID", "Please enter your Discord User ID and click Save.")
            return False
        if bot_token and not channel_id:
            if show_popup:
                messagebox.showerror("Missing Channel ID", "Personal Bot Token requires a Bot Target Channel ID.")
            return False
        if not (bot_token and channel_id) and not webhook:
            if show_popup:
                messagebox.showerror("Missing Delivery", "Enter either (Bot Token + Channel ID) OR a Webhook URL.")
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
            else:
                self.log(f"⚠️ Server registration failed ({r.status_code}): {r.text}")
        except Exception as e:
            self.log(f"❌ Connection error during registration: {e}")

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
            else:
                self.log(f"⚠️ Server rejected kill ({r.status_code}): {r.text}")
        except Exception as e:
            self.log(f"❌ Failed to send {boss} kill: {e}")

    def manual_kill(self):
        self.save_config(silent=True)
        if not self.has_valid_config(show_popup=True):
            return
        boss = self.manual_boss_var.get()
        threading.Thread(target=self.send_kill, args=(boss, "Manual"), daemon=True).start()

    def toggle_auto_watch(self):
        self.auto_watch_enabled = not self.auto_watch_enabled
        if self.auto_watch_enabled:
            self.toggle_btn.configure(text="⏸ Pause Auto-Detector", bg="#50fa7b", fg="#1e1e2e")
            self.log("▶️ Auto-detector resumed.")
        else:
            self.active_scanning = False
            self.toggle_btn.configure(text="▶ Resume Auto-Detector", bg="#ff5555", fg="#f8f8f2")
            self.set_banner("⏸ Auto-Detector Paused", "#44475a", "#ff5555")
            self.log("⏸ Auto-detector paused by user.")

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
        self.log("👀 Game watcher active. Waiting for Bee Swarm Simulator (Place ID 1537690962)...")
        if not os.path.exists(TESSERACT_PATH):
            self.log(f"⚠️ Tesseract OCR not found at {TESSERACT_PATH}.")

        with mss() as sct:
            while True:
                if not self.auto_watch_enabled or self.updating_now:
                    time.sleep(1.0)
                    continue

                if not self.has_valid_config(show_popup=False):
                    self.set_banner("⚠️ Enter Discord User ID & Bot/Webhook, then click Save", "#6272a4", "#f8f8f2")
                    time.sleep(2.0)
                    continue

                game_win = find_bee_swarm_window()
                if not game_win:
                    if self.active_scanning:
                        self.active_scanning = False
                        self.log("💤 Bee Swarm closed. Returning to standby mode...")
                    self.set_banner("🔍 Standby — Waiting for Bee Swarm Simulator...", "#44475a", "#ffb86c")
                    time.sleep(2.5)
                    continue

                hwnd, win_title, win_rect = game_win
                if not self.active_scanning:
                    self.active_scanning = True
                    self.log(f"🎮 Bee Swarm detected ({win_rect['width']}x{win_rect['height']}) -> Auto-tracking ACTIVE!")
                    self.set_banner("🟢 ACTIVE — Tracking Bee Swarm Simulator", "#2d4f3e", "#50fa7b")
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
                    self.log(f"⚠️ OCR scan error: {e}")

                time.sleep(0.8)


if __name__ == "__main__":
    root = tk.Tk()
    app = BeeSwarmTrackerApp(root)
    root.mainloop()
