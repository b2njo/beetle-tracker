# 🐝 Bee Swarm Simulator — Auto Boss Tracker

An automated desktop boss respawn tracker for **Roblox: Bee Swarm Simulator** with live Discord dashboard updates, respawn ping notifications, and private Discord slash commands.

## ✨ Features
* **Automatic Game Detection:** Starts quietly with Windows and automatically begins tracking when **Bee Swarm Simulator** (`Place ID: 1537690962`) opens.
* **Smart Screen OCR:** Reads boss defeat banners from the bottom-right corner of your Roblox window (works in Fullscreen, Maximized, or Windowed mode across all monitor sizes).
* **Mondo Chick Hourly Window:** Tracks Mondo Chick on its fixed hourly schedule (`xx:00` to `xx:15` active window, then counting down to the next `xx:00`).
* **Gifted Vicious Bee Support:** Automatically applies the **-15% respawn cooldown reduction** to all eligible bosses.
* **Dual Discord Delivery:** Supports posting live countdown embeds and `<@UserID>` respawn pings via your **Personal Discord Bot** (preferred) or a **Discord Webhook** (fallback).
* **Cloud Synced 24/7:** Respawn timers keep counting down in the cloud even when your PC is turned off.
* **Built-In Updater & Uninstaller:** Prompts you whenever a new release is available on GitHub and includes a one-click uninstaller.

---

## 📥 Installation & Setup

### 1. Install Tesseract OCR (Required)
1. Download the Windows installer from [UB Mannheim Tesseract Builds](https://github.com/UB-Mannheim/tesseract/wiki).
2. Run the installer and keep the **default installation path** (`C:\Program Files\Tesseract-OCR`).

### 2. Download the Tracker
1. Go to the [**Releases**](../../releases) page on the right side of this repository.
2. Download **`BeeSwarmTracker.exe`** (and optionally **`Uninstall_BeeSwarmTracker.exe`**) into a dedicated folder on your PC (e.g., `C:\BeeSwarmTracker\`).

### 3. Configure Your Discord Alerts
Open **`BeeSwarmTracker.exe`** and fill in your details:
1. **Discord User ID:** Enable *Developer Mode* in Discord (`Settings -> Advanced -> Developer Mode`), right-click your profile, and click **Copy User ID**.
2. **Choose ONE Delivery Method:**
   * **Option A — Personal Discord Bot (Recommended):** Enter your **Bot Token** and the **Channel ID** where you want the live boss dashboard posted. *(Make sure your bot is invited to your server with `View Channel`, `Send Messages`, and `Embed Links` permissions in that channel.)*
   * **Option B — Discord Webhook (Fallback):** Leave the Bot fields blank and paste a **Webhook URL** from your Discord channel settings (`Edit Channel -> Integrations -> Webhooks`).
3. Check **Gifted Vicious Bee** if you have one in your hive.
4. Click **💾 Save Config**.

---

## 🤖 Discord Slash Commands
All slash commands reply **privately** (visible only to you):

| Command | Description |
| :--- | :--- |
| `/timers` | View your live boss respawn countdowns |
| `/log [boss]` | Manually log a boss kill from Discord |
| `/reset [boss]` | Reset a boss timer back to Ready |
| `/update` | Force-refresh your live dashboard embed |
| `/analytics` | View server-wide kill statistics and active clients |
| `/clients` | View registered client machines and kill counts |

---

## 🛠️ Building from Source
1. Install Python 3.10+ and clone this repository.
2. Double-click **`build_all_exes.bat`** to compile both `BeeSwarmTracker.exe` and `Uninstall_BeeSwarmTracker.exe` into the `dist/` folder.

---

## 🗑️ Uninstalling
Run **`Uninstall_BeeSwarmTracker.exe`** in the same folder as the tracker to automatically stop the program, remove it from Windows Startup, delete your config file, and clean up all files.
