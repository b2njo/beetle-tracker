<div align="center">

# ⬡ BOSS TRACKER
### Automated Boss Respawn Tracker for Roblox: Bee Swarm Simulator

[![Latest Release](https://shields.io)](https://github.com/b2njo/bss-boss-tracker/releases/latest)
[![Platform](https://shields.io)](https://github.com/b2njo/bss-boss-trackerE/releases/latest)
[![Python](https://shields.io)](https://www.python.org/)

<br/>

<a href="https://github.com/b2njo/bss-boss-tracker/releases/latest/download/BossTracker.exe">
  <img src="https://img.shields.io/badge/⬇_DOWNLOAD_BOSS_TRACKER_(.EXE)-f5b942?style=for-the-badge&logo=windows&logoColor=121318" alt="Download Boss Tracker" height="45"/>
</a>
&nbsp;&nbsp;
<a href="https://github.com/b2njo/bss-boss-tracker/releases">
  <img src="https://img.shields.io/badge/📦_VIEW_ALL_RELEASES-1e2029?style=for-the-badge&logo=github&logoColor=f5b942" alt="View All Releases" height="45"/>
</a>

<br/><br/>

*Sleek Revolution-inspired desktop UI • Smart screen OCR • Personal Discord bot slash commands • 24/7 cloud respawn alerts*

</div>

---

## ✨ Key Features

* **🖥️ Modern Sidebar UI:** Dark obsidian and gold interface with live 2×3 boss countdown cards, manual kill overrides, single/full timer resets, and a live OCR console.
* **🎮 Automatic Game Detection:** Starts quietly with Windows and automatically begins scanning only when **Bee Swarm Simulator** (`Place ID: 1537690962`) is open.
* **🎯 High-Accuracy Screen OCR:** Upscales the bottom-right notification banner `2x` with contrast inversion and strict keyword filtering so **Mondo Chick** and **Commando Chick** never misfire.
* **🤖 Personal Discord Bot Integration:** Enter your own Discord Bot Token + Channel ID to host private slash commands (`/timers`, `/log`, `/reset`, `/reset_all`, `/update`) directly on your personal bot—or fall back to a standard **Discord Webhook**.
* **☁️ 24/7 Cloud Tracking:** Respawn timers keep ticking in the cloud even when your PC is turned off, pinging `<@YourUserID>` the moment a boss is ready.
* **🔄 Built-In Updater & Uninstaller:** Prompts you with release notes whenever a new version drops on GitHub and includes a one-click uninstaller (`Uninstall_BossTracker.exe`).

---

## 🐝 Tracked Bosses & Cooldowns

| Boss | Default Cooldown | With Gifted Vicious Bee (-15%) | Tracking Behavior |
| :--- | :--- | :--- | :--- |
| **King Beetle** | `24h 00m` | `20h 24m` | OCR defeat detection + Discord ping |
| **Coconut Crab** | `36h 00m` | `30h 36m` | OCR defeat detection + Discord ping |
| **Tunnel Bear** | `48h 00m` | `40h 48m` | OCR defeat detection + Discord ping |
| **Stump Snail** | `96h 00m` | `81h 36m` | OCR defeat detection + Discord ping |
| **Commando Chick** | `30m 00s` | `25m 30s` | OCR defeat detection + Discord ping |
| **Mondo Chick** | `Hourly (xx:00)` | `Hourly (xx:00)` | Active `xx:00 – xx:15`, then counts down to next hour |

---

## 📥 Quick Installation Guide

### Step 1: Install Tesseract OCR (Required)
`Boss Tracker` uses Tesseract OCR to read defeat banners off your screen.
1. Download the Windows installer from [**UB Mannheim Tesseract Builds**](https://github.com/UB-Mannheim/tesseract/wiki).
2. Run the installer and keep the **default installation path** (`C:\Program Files\Tesseract-OCR`).

### Step 2: Download & Run Boss Tracker
1. Click the **Download Boss Tracker (.EXE)** button above (or grab **`BossTracker.exe`** and **`Uninstall.exe`** from [**Releases**](https://github.com/b2njo/bss-boss-tracker/releases/latest)).
2. Place both `.exe` files into a dedicated folder (e.g., `C:\BossTracker\`) and launch **`BossTracker.exe`**.

### Step 3: Connect Discord
Open the **🤖 Discord & Bot** tab inside `Boss Tracker`:
1. **Discord User ID:** Enable *Developer Mode* in Discord (`Settings → Advanced → Developer Mode`), right-click your profile, and select **Copy User ID**.
2. **Choose Your Delivery Method:**
   * **Option A — Personal Discord Bot (Recommended):** Paste your **Bot Token** and target **Channel ID**. *(Ensure your bot is invited to your server with `View Channel`, `Send Messages`, and `Embed Links` permissions.)*
   * **Option B — Discord Webhook (Fallback):** Leave the Bot fields blank and paste a **Webhook URL** from `Channel Settings → Integrations → Webhooks`.
3. Click **💾 Save & Connect Discord**.

---

## 💬 Discord Slash Commands

When using a **Personal Bot**, all commands reply **privately** (`Only you can see this`):

| Command | Action |
| :--- | :--- |
| `/timers` | View your live boss respawn countdowns |
| `/log [boss]` | Manually log a boss kill from Discord |
| `/reset [boss]` | Reset a specific boss timer back to **Ready** |
| `/reset_all` | Reset **all** boss timers back to **Ready** |
| `/update` | Force-refresh your live Discord status embed |

---

## 🛠️ Building from Source

```bash
git clone https://github.com/b2njo/bss-boss-tracker.git
cd bss-boss-tracker
build_all_exes.bat
```
Both compiled executables will appear inside the `dist/` folder.

---

## 🗑️ Uninstalling

Double-click **`Uninstall.exe`** in your `Boss Tracker` folder to automatically close the app, remove it from Windows Startup, delete your config, and clean up all files.
