<div align="center">

# 🪲 BEETLE TRACKER
### Automated Boss Respawn Tracker for Roblox: Bee Swarm Simulator

[![Latest Release](https://img.shields.io/github/v/release/b2njo/beetle-tracker?color=F07400&label=release)](https://github.com/b2njo/beetle-tracker/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/b2njo/beetle-tracker/total?color=F07400)](https://github.com/b2njo/beetle-tracker/releases)
![Platform](https://img.shields.io/badge/platform-Windows_10_%7C_11-1e2029)
 
<br/>

<a href="https://github.com/b2njo/beetle-tracker/releases/latest/download/BeetleTrackerSetup.exe">
  <img src="https://img.shields.io/badge/⬇_DOWNLOAD_BEETLE_TRACKER_(.EXE)-F07400?style=for-the-badge&logo=windows&logoColor=121318" alt="Download Beetle Tracker" height="45"/>
</a>
&nbsp;&nbsp;
<a href="https://github.com/b2njo/beetle-tracker/releases">
  <img src="https://img.shields.io/badge/📦_VIEW_ALL_RELEASES-1e2029?style=for-the-badge&logo=github&logoColor=1579032" alt="View All Releases" height="45"/>
</a>

<br/><br/>

*Screen OCR • Personal Discord bot slash commands • 24/7 cloud respawn alerts*

<img src="screenshot.png" alt="Beetle Tracker timers" width="600"/>

</div>

---

## ✨ Key Features

* **🖥️ Clean Dark UI:** Live countdowns with progress rings, one-click kill logging and resets, and a live log.
* **🎯 Screen OCR:** Logs kills automatically from your Roblox window. You can select the area it reads.
* **🤖 Discord Alerts:** Use your own bot with slash commands, or a simple webhook.
* **☁️ 24/7 Cloud Tracking:** Alerts arrive even when your PC is off.
* **⏳ Early Warnings:** Get a heads-up a chosen number of minutes before a boss is ready.
* **🔕 Per-Boss Control:** Turn pings on or off and see your kill history.
* **🔄 Built-In Updater & Uninstaller:** New versions install with one click.

---

## 🐝 Tracked Bosses & Cooldowns

| Boss | Default Cooldown | With Gifted Vicious Bee (-15%) |
| :--- | :--- | :--- |
| **King Beetle** | `24h 00m` | `20h 24m` |
| **Coconut Crab** | `36h 00m` | `30h 36m` |
| **Tunnel Bear** | `48h 00m` | `40h 48m` |
| **Stump Snail** | `96h 00m` | `81h 36m` |
| **Commando Chick** | `30m 00s` | `25m 30s` |
| **Mondo Chick** | `Hourly (xx:00 – xx:15)` | `Hourly (xx:00 – xx:15)` |
| **Spider** | `30m 00s` | `25m 30s` |
| **Werewolf** | `1h 00m` | `51m 00s` |

---

## 📥 Quick Installation Guide

### Step 1: Download & Run the Setup
1. Click **Download Beetle Tracker** above.
2. Run `BeetleTrackerSetup.exe` and click **Yes** on the admin prompt. It installs the app and Tesseract OCR for you.
3. If Windows SmartScreen appears, click **More info → Run anyway**.

### Step 2: Connect Discord
Open the **Status** tab:
1. Choose **Webhook** or **Bot**.
   * **Webhook:** Paste the URL from `Channel Settings → Integrations → Webhooks`.
   * **Bot:** Paste your **Bot Token** and **Channel ID**. The bot needs `View Channel`, `Send Messages` and `Embed Links`.
2. **Ping ID:** Turn on *Developer Mode* in Discord (`Settings → Advanced`), right-click your profile and select **Copy User ID**.
3. Click **Save & Sync**, then **Test ping**.

---

## 💬 Discord Slash Commands

Available with your own bot. Replies are private.

| Command | Action |
| :--- | :--- |
| `/timers` | View your live countdowns |
| `/log [boss]` | Log a boss kill |
| `/reset [boss]` | Reset one timer to **Ready** |
| `/reset_all` | Reset **all** timers |
| `/update` | Refresh your Discord status embed |

---

## ⌨️ Hotkeys

| Keys | Action |
| :--- | :--- |
| `Ctrl + Shift + F1` | Start auto-logging |
| `Ctrl + Shift + F2` | Pause auto-logging |
| `Ctrl + Shift + F3` | Preview the OCR capture |

---

## 🔒 Your Data

The server stores your PC ID, timers, Discord user ID and the webhook or bot details you enter. Bot tokens are stored encrypted.

---

## 🗑️ Uninstalling

Open **Settings** and click **Uninstall**. This removes the app and asks the server to delete your data.

---

<div align="center">

*Fan-made project, not affiliated with Roblox or Onett.*

</div>
