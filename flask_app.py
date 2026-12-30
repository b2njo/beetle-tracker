import os
import json
import time
import hmac
import hashlib
import re
import shutil
import tempfile
import requests
from functools import wraps
from flask import Flask, request, jsonify
from nacl.signing import VerifyKey
from nacl.exceptions import BadSignatureError

app = Flask(__name__)

# --- MASTER SERVER BOT & API CREDENTIALS (ROTATE IN PROD / USE ENV VARS) ---
DISCORD_PUBLIC_KEY = os.environ.get(
    "BOSS_TRACKER_PUBLIC_KEY",
    "35c0608dc6ccd645230a6f79e23ecf5215f727131b7fe1e44a6ec3eb67de035c"
)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(BASE_DIR, "multi_client_state.json")
BACKUP_FILE = os.path.join(BASE_DIR, "multi_client_state.json.bak.json")

# Required for PythonAnywhere Free Tier outbound requests
PROXIES = {
    "http": "http://proxy.server:3128",
    "https": "http://proxy.server:3128",
}

EMBED_COLOR_RED = 16711680  # #FF0000

BOSS_COOLDOWNS = {
    "King Beetle": 24 * 3600,
    "Coconut Crab": 36 * 3600,
    "Tunnel Bear": 48 * 3600,
    "Stump Snail": 96 * 3600,
    "Commando Chick": 30 * 60,
    "Mondo Chick": 60 * 60  # Handled dynamically on the top of every hour (xx:00 to xx:15)
}


def require_app_key(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        key = request.headers.get("X-App-Key", "")
        data = request.get_json(force=True, silent=True) or {}
        pc_id = str(data.get("pc_id", "")).strip()
        if len(key) < 64 or not pc_id:  # also rejects the old shared key
            return jsonify({"error": "Missing key or pc_id"}), 401
        hook = str(data.get("webhook_url") or "").strip()
        if hook and not re.match(r"https://(ptb\.|canary\.)?discord(app)?\.com/api/webhooks/", hook):
            return jsonify({"error": "Not a Discord webhook URL"}), 400
        digest = hashlib.sha256(key.encode()).hexdigest()
        state = load_state()
        cdata = state["clients"].setdefault(pc_id, {"timers": {}, "kill_count": 0})
        if not cdata.get("key_hash"):  # first key seen claims the PC ID
            cdata["key_hash"] = digest
            save_state(state)
        elif not hmac.compare_digest(cdata["key_hash"], digest):
            return jsonify({"error": "Wrong key for this PC ID"}), 401
        return fn(*args, **kwargs)
    return wrapper


def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            if os.path.exists(BACKUP_FILE):
                with open(BACKUP_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
    return {
        "clients": {},
        "analytics": {"total_kills": 0, "kills_by_boss": {}, "start_time": int(time.time())}
    }


def save_state(state):
    os.makedirs(BASE_DIR, exist_ok=True)
    if os.path.exists(STATE_FILE):
        try:
            shutil.copy2(STATE_FILE, BACKUP_FILE)
        except OSError:
            pass

    fd, tmp_path = tempfile.mkstemp(dir=BASE_DIR, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=4)
        os.replace(tmp_path, STATE_FILE)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def has_valid_bot_config(cdata):
    return bool(cdata.get("bot_token") and cdata.get("channel_id"))


def get_mondo_hourly_window(now_ts=None):
    """
    Mondo Chick spawns at xx:00 every hour and remains active for 15 minutes (xx:00 to xx:15).
    Returns: (is_ready, current_hour_start, window_end_xx15, next_hour_start)
    """
    if now_ts is None:
        now_ts = time.time()
    hour_start = int(now_ts // 3600) * 3600
    window_end = hour_start + 900       # xx:15 (15 minutes active)
    next_hour = hour_start + 3600       # next xx:00
    is_ready = (hour_start <= now_ts < window_end)
    return is_ready, hour_start, window_end, next_hour


def format_timer_summary_for_client(cdata):
    now = int(time.time())
    summary = {}
    for boss in BOSS_COOLDOWNS:
        if boss == "Mondo Chick":
            is_ready, hour_start, window_end, next_hour = get_mondo_hourly_window(now)
            killed_this_hour = (cdata.get("mondo_killed_hour") == hour_start)
            if is_ready and not killed_this_hour:
                rem = max(0, window_end - now)
                mins, secs = divmod(rem, 60)
                summary[boss] = f"ACTIVE ({mins}m {secs:02d}s left)"
            else:
                rem = max(0, next_hour - now)
                hrs, rem_s = divmod(rem, 3600)
                mins, secs = divmod(rem_s, 60)
                summary[boss] = f"Next in {hrs}h {mins:02d}m {secs:02d}s" if hrs else f"Next in {mins}m {secs:02d}s"
            continue

        entry = cdata.get("timers", {}).get(boss)
        if not entry:
            summary[boss] = "READY"
        else:
            ts = int(entry["respawn_timestamp"])
            if now >= ts:
                summary[boss] = "READY"
            else:
                rem = ts - now
                days, rem_s = divmod(rem, 86400)
                hrs, rem_s2 = divmod(rem_s, 3600)
                mins, secs = divmod(rem_s2, 60)
                if days:
                    summary[boss] = f"{days}d {hrs:02d}h {mins:02d}m"
                elif hrs:
                    summary[boss] = f"{hrs}h {mins:02d}m {secs:02d}s"
                else:
                    summary[boss] = f"{mins}m {secs:02d}s"
    return summary


def build_client_embed_dict(pc_id, cdata):
    now = int(time.time())
    lines = []

    for boss in BOSS_COOLDOWNS:
        if boss == "Mondo Chick":
            is_ready, hour_start, window_end, next_hour = get_mondo_hourly_window(now)
            killed_this_hour = (cdata.get("mondo_killed_hour") == hour_start)

            if is_ready and not killed_this_hour:
                lines.append(f"🟢 **Mondo Chick:** **ACTIVE NOW!** Despawns <t:{window_end}:R> (<t:{window_end}:t>)")
            else:
                lines.append(f"⏳ **Mondo Chick:** Spawns <t:{next_hour}:R> (<t:{next_hour}:t>)")
            continue

        entry = cdata.get("timers", {}).get(boss)
        if not entry:
            lines.append(f"🟢 **{boss}:** Ready (Not logged)")
        elif now >= int(entry["respawn_timestamp"]):
            lines.append(f"🟢 **{boss}:** **READY TO KILL!**")
        else:
            ts = int(entry["respawn_timestamp"])
            lines.append(f"⏳ **{boss}:** Respawns <t:{ts}:R> (<t:{ts}:t>)")

    uid = str(cdata.get("user_id") or "").strip()
    player_txt = f"<@{uid}>" if uid else "Unlinked"
    mode = f"🤖 Personal Bot (<#{cdata['channel_id']}>)" if has_valid_bot_config(cdata) else "🔗 Webhook"
    ver = cdata.get("client_version", "1.0.5")
    return {
        "title": f"🐝 Bee Swarm Boss Tracker — {pc_id}",
        "description": f"**Player:** {player_txt} | **Delivery:** {mode}\n\n" + "\n".join(lines),
        "color": EMBED_COLOR_RED,
        "footer": {"text": f"v{ver} | Kills: {cdata.get('kill_count', 0)} | Synced: {time.strftime('%H:%M:%S UTC', time.gmtime())}"}
    }


def _discord_request(method, url, **kwargs):
    kwargs.setdefault("timeout", 10)
    proxy_resp = None
    try:
        proxy_resp = requests.request(method, url, proxies=PROXIES, **kwargs)
        if proxy_resp.status_code in (200, 201, 204, 400, 401, 403, 404, 429):
            return proxy_resp
    except Exception:
        pass
    try:
        direct_resp = requests.request(method, url, **kwargs)
        return direct_resp
    except Exception:
        return proxy_resp


def delete_dashboard(pc_id, cdata):
    """Deletes the existing dashboard message so a fresh one is posted."""
    msg_id = cdata.get("message_id")
    if not msg_id:
        return True

    deleted = False
    if has_valid_bot_config(cdata):
        headers = {"Authorization": f"Bot {cdata['bot_token']}"}
        url = f"https://discord.com/api/v10/channels/{cdata['channel_id']}/messages/{msg_id}"
        r = _discord_request("DELETE", url, headers=headers)
        if r is not None and r.status_code in (200, 204, 404):
            deleted = True
    elif cdata.get("webhook_url"):
        url = f"{cdata['webhook_url'].rstrip('/')}/messages/{msg_id}"
        r = _discord_request("DELETE", url)
        if r is not None and r.status_code in (200, 204, 404):
            deleted = True

    cdata.pop("message_id", None)
    return deleted


def deliver_dashboard(pc_id, cdata, force_recreate=False):
    payload = {
        "embeds": [build_client_embed_dict(pc_id, cdata)],
        "allowed_mentions": {"parse": []}
    }
    if force_recreate:
        delete_dashboard(pc_id, cdata)

    msg_id = cdata.get("message_id")

    if has_valid_bot_config(cdata):
        headers = {"Authorization": f"Bot {cdata['bot_token']}", "Content-Type": "application/json"}
        base_url = f"https://discord.com/api/v10/channels/{cdata['channel_id']}/messages"
        if msg_id:
            r = _discord_request("PATCH", f"{base_url}/{msg_id}", headers=headers, json=payload)
            if r is not None and r.status_code == 200:
                return True
            if r is not None and r.status_code == 404:
                cdata.pop("message_id", None)
        r = _discord_request("POST", base_url, headers=headers, json=payload)
        if r is not None and r.status_code in (200, 201):
            cdata["message_id"] = r.json().get("id")
            return True

    elif cdata.get("webhook_url"):
        url = cdata["webhook_url"].rstrip("/")
        if msg_id:
            r = _discord_request("PATCH", f"{url}/messages/{msg_id}", json=payload)
            if r is not None and r.status_code == 200:
                return True
            if r is not None and r.status_code == 404:
                cdata.pop("message_id", None)
        r = _discord_request("POST", f"{url}?wait=true", json=payload)
        if r is not None and r.status_code in (200, 201):
            cdata["message_id"] = r.json().get("id")
            return True
    return False


def delete_ping(cdata, boss):
    """Removes the "ready" ping of a boss once it has been killed."""
    msg_id = cdata.get("pings", {}).pop(boss, None)
    if not msg_id:
        return
    if has_valid_bot_config(cdata):
        _discord_request("DELETE", f"https://discord.com/api/v10/channels/{cdata['channel_id']}/messages/{msg_id}",
                         headers={"Authorization": f"Bot {cdata['bot_token']}"})
    elif cdata.get("webhook_url"):
        _discord_request("DELETE", f"{cdata['webhook_url'].split('?')[0].rstrip('/')}/messages/{msg_id}")


def deliver_ping(pc_id, cdata, boss, custom_text=None):
    uid = "".join(ch for ch in str(cdata.get("user_id") or "") if ch.isdigit())
    mention = f"<@{uid}> " if uid else ""
    description = custom_text or f"🚨 **{boss}** has respawned and is ready to kill!"
    payload = {
        "content": f"{mention}(`{pc_id}`)".strip(),
        "embeds": [
            {
                "title": f"🔔 {boss} Ready!",
                "description": description,
                "color": EMBED_COLOR_RED
            }
        ],
        "allowed_mentions": {"users": [uid], "parse": []} if uid else {"parse": []}
    }
    resp = None
    if has_valid_bot_config(cdata):
        headers = {"Authorization": f"Bot {cdata['bot_token']}", "Content-Type": "application/json"}
        url = f"https://discord.com/api/v10/channels/{cdata['channel_id']}/messages"
        resp = _discord_request("POST", url, headers=headers, json=payload)
    elif cdata.get("webhook_url"):
        wh_url = cdata["webhook_url"].rstrip("/")
        if "?" in wh_url:
            wh_url = f"{wh_url}&wait=true"
        else:
            wh_url = f"{wh_url}?wait=true"
        resp = _discord_request("POST", wh_url, json=payload)
    else:
        app.logger.warning(f"[ping] No bot/webhook configured for {pc_id}")
        return False

    if resp is not None and resp.status_code in (200, 201, 204):
        delete_ping(cdata, boss)  # never leave an older ping behind
        if resp.status_code != 204:
            cdata.setdefault("pings", {})[boss] = resp.json().get("id")
        return True

    status = resp.status_code if resp is not None else "no_response"
    body = resp.text[:300] if resp is not None else ""
    app.logger.warning(f"[ping] Failed for {pc_id} ({boss}): status={status} body={body}")
    return False


def check_all_clients():
    state = load_state()
    now = time.time()
    changed = False
    is_mondo_ready, hour_start, window_end, next_hour = get_mondo_hourly_window(now)

    for pc_id, cdata in state["clients"].items():
        needs_sync = False

        # 1. Check standard boss timers
        for boss, entry in list(cdata.get("timers", {}).items()):
            if boss == "Mondo Chick":
                continue
            if not entry.get("notified") and now >= entry["respawn_timestamp"]:
                if deliver_ping(pc_id, cdata, boss):
                    entry["notified"] = True
                    changed = True
                    needs_sync = True

        # 2. Check Mondo Chick top-of-the-hour window (xx:00 -> xx:15)
        if is_mondo_ready:
            if cdata.get("mondo_notified_hour") != hour_start and cdata.get("mondo_killed_hour") != hour_start:
                if deliver_ping(
                    pc_id,
                    cdata,
                    "Mondo Chick",
                    custom_text=f"🐣 **Mondo Chick** has spawned! Active for 15 minutes (until <t:{window_end}:t>)!"
                ):
                    cdata["mondo_notified_hour"] = hour_start
                    changed = True
                    needs_sync = True
        else:
            if cdata.get("mondo_last_synced_state") != f"wait_{hour_start}":
                cdata["mondo_last_synced_state"] = f"wait_{hour_start}"
                changed = True
                needs_sync = True

        if needs_sync:
            deliver_dashboard(pc_id, cdata, force_recreate=False)

    if changed:
        save_state(state)


@app.route("/", methods=["GET"])
def home():
    check_all_clients()
    return jsonify({"status": "online", "version": "1.0.6"})


@app.route("/tick", methods=["GET"])
def tick():
    check_all_clients()
    return jsonify({"status": "checked"})


@app.route("/register", methods=["POST"])
@require_app_key
def handle_register():
    data = request.get_json(force=True)
    pc_id = str(data.get("pc_id", "")).strip()
    if not pc_id:
        return jsonify({"error": "Missing pc_id"}), 400

    bot_token = str(data.get("bot_token", "")).strip()
    channel_id = str(data.get("channel_id", "")).strip()
    webhook_url = str(data.get("webhook_url", "")).strip()

    if bot_token and not channel_id:
        if not webhook_url:
            return jsonify({"error": "Bot mode requires both bot_token and channel_id."}), 400
        bot_token = ""

    state = load_state()
    cdata = state["clients"].setdefault(pc_id, {"timers": {}, "kill_count": 0})
    cdata["user_id"] = str(data.get("user_id", cdata.get("user_id", ""))).strip()
    cdata["bot_token"] = bot_token or None
    cdata["channel_id"] = channel_id or None
    cdata["webhook_url"] = webhook_url or None
    cdata["client_version"] = str(data.get("client_version", "1.0.5"))
    cdata["last_seen"] = time.time()

    deliver_dashboard(pc_id, cdata, force_recreate=False)
    save_state(state)
    return jsonify({"status": "registered", "mode": "bot" if has_valid_bot_config(cdata) else "webhook"})


@app.route("/log_kill", methods=["POST"])
@require_app_key
def handle_log_kill():
    data = request.get_json(force=True)
    pc_id = str(data.get("pc_id", "")).strip()
    boss = data.get("boss")
    if not pc_id or boss not in BOSS_COOLDOWNS:
        return jsonify({"error": "Invalid pc_id or boss"}), 400

    bot_token = str(data.get("bot_token", "")).strip()
    channel_id = str(data.get("channel_id", "")).strip()
    if bot_token and not channel_id:
        bot_token = ""

    now = time.time()
    try:  # offline kills keep their real time
        now = min(now, max(float(data.get("ts") or now), now - 4 * 86400))
    except (TypeError, ValueError):
        pass
    state = load_state()
    cdata = state["clients"].setdefault(pc_id, {"timers": {}, "kill_count": 0})
    if "user_id" in data and str(data.get("user_id", "")).strip():
        cdata["user_id"] = str(data.get("user_id")).strip()
    if bot_token and channel_id:
        cdata["bot_token"] = bot_token
        cdata["channel_id"] = channel_id
    if data.get("webhook_url"):
        cdata["webhook_url"] = str(data.get("webhook_url")).strip()
    if data.get("client_version"):
        cdata["client_version"] = str(data.get("client_version")).strip()
    cdata["last_seen"] = now
    cdata["kill_count"] = cdata.get("kill_count", 0) + 1

    if boss == "Mondo Chick":
        _, hour_start, _, next_hour = get_mondo_hourly_window(now)
        cdata["mondo_killed_hour"] = hour_start
        cdata.setdefault("timers", {})["Mondo Chick"] = {"respawn_timestamp": next_hour, "notified": True}
    else:
        cooldown = BOSS_COOLDOWNS[boss] * (0.85 if data.get("gifted_vicious", True) else 1.0)
        cdata.setdefault("timers", {})[boss] = {"respawn_timestamp": now + cooldown, "notified": False}

    state["analytics"]["total_kills"] += 1
    state["analytics"]["kills_by_boss"][boss] = state["analytics"]["kills_by_boss"].get(boss, 0) + 1

    delete_ping(cdata, boss)
    # Delete old dashboard message and repost fresh one on kill
    deliver_dashboard(pc_id, cdata, force_recreate=True)
    save_state(state)
    return jsonify({"status": "logged", "boss": boss})


@app.route("/reset_boss", methods=["POST"])
@require_app_key
def handle_reset_boss():
    data = request.get_json(force=True)
    pc_id = str(data.get("pc_id", "")).strip()
    boss = data.get("boss")
    if not pc_id or (boss != "ALL" and boss not in BOSS_COOLDOWNS):
        return jsonify({"error": "Invalid pc_id or boss"}), 400

    state = load_state()
    cdata = state["clients"].setdefault(pc_id, {"timers": {}, "kill_count": 0})
    cdata["last_seen"] = time.time()

    if boss == "ALL":
        cdata["timers"] = {}
        cdata.pop("mondo_killed_hour", None)
    else:
        cdata.get("timers", {}).pop(boss, None)
        if boss == "Mondo Chick":
            cdata.pop("mondo_killed_hour", None)

    deliver_dashboard(pc_id, cdata, force_recreate=False)
    save_state(state)
    return jsonify({"status": "reset", "boss": boss})


@app.route("/sync_timers", methods=["POST"])
@require_app_key
def handle_sync_timers():
    """
    Allows client to push local timer updates (e.g. if a timer is newer/longer than server)
    and returns authoritative server timers + kill_count.
    """
    data = request.get_json(force=True)
    pc_id = str(data.get("pc_id", "")).strip()
    if not pc_id:
        return jsonify({"error": "Missing pc_id"}), 400

    now = time.time()
    state = load_state()
    cdata = state["clients"].setdefault(pc_id, {"timers": {}, "kill_count": 0})
    if data.get("user_id"):
        cdata["user_id"] = str(data.get("user_id")).strip()
    if data.get("client_version"):
        cdata["client_version"] = str(data.get("client_version")).strip()

    cdata["last_seen"] = now
    return jsonify({
        "pc_id": pc_id,
        "kill_count": cdata.get("kill_count", 0),
        "timers": format_timer_summary_for_client(cdata),
        "raw_timers": {b: t.get("respawn_timestamp") for b, t in cdata.get("timers", {}).items()}
    })


@app.route("/client_status", methods=["POST"])
@require_app_key
def handle_client_status():
    data = request.get_json(force=True)
    pc_id = str(data.get("pc_id", "")).strip()
    if not pc_id:
        return jsonify({"error": "Missing pc_id"}), 400

    now = time.time()
    state = load_state()
    cdata = state["clients"].get(pc_id)
    if not cdata:
        return jsonify({"timers": {b: "READY" for b in BOSS_COOLDOWNS}, "kill_count": 0, "raw_timers": {}})

    last_seen = float(cdata.get("last_seen", 0))
    cdata["last_seen"] = now
    if now - last_seen > 300:
        save_state(state)

    return jsonify({
        "pc_id": pc_id,
        "kill_count": cdata.get("kill_count", 0),
        "timers": format_timer_summary_for_client(cdata),
        "raw_timers": {b: t.get("respawn_timestamp") for b, t in cdata.get("timers", {}).items()}
    })


@app.route("/interactions", methods=["POST"])
def interactions():
    signature = request.headers.get("X-Signature-Ed25519", "")
    timestamp = request.headers.get("X-Signature-Timestamp", "")
    raw_body = request.data.decode("utf-8")

    try:
        verify_key = VerifyKey(bytes.fromhex(DISCORD_PUBLIC_KEY))
        verify_key.verify(f"{timestamp}{raw_body}".encode(), bytes.fromhex(signature))
    except (BadSignatureError, ValueError):
        return "Invalid request signature", 401

    payload = request.get_json()
    if payload.get("type") == 1:
        return jsonify({"type": 1})

    if payload.get("type") == 2:
        cmd = payload.get("data", {}).get("name")
        uid = str(payload.get("member", {}).get("user", {}).get("id") or payload.get("user", {}).get("id"))
        options = {opt["name"]: opt["value"] for opt in payload.get("data", {}).get("options", [])}
        state = load_state()

        if cmd == "timers":
            matches = [(pid, cd) for pid, cd in state["clients"].items() if str(cd.get("user_id")) == uid]
            if not matches:
                return jsonify({"type": 4, "data": {"content": "⚠️ No PC client registered to your Discord ID.", "flags": 64}})
            embeds = [build_client_embed_dict(pid, cd) for pid, cd in matches[:10]]
            return jsonify({"type": 4, "data": {"embeds": embeds, "flags": 64}})

        elif cmd == "log":
            boss = options.get("boss")
            gifted = options.get("gifted_vicious", True)
            matches = [pid for pid, cd in state["clients"].items() if str(cd.get("user_id")) == uid]
            target_pc = options.get("pc_id") or (matches[0] if matches else None)
            if not target_pc or target_pc not in matches:
                return jsonify({"type": 4, "data": {"content": "⚠️ Client not found. Open your PC tracker first.", "flags": 64}})

            now = time.time()
            cdata = state["clients"][target_pc]
            if boss == "Mondo Chick":
                _, hour_start, _, next_hour = get_mondo_hourly_window(now)
                cdata["mondo_killed_hour"] = hour_start
                cdata.setdefault("timers", {})["Mondo Chick"] = {"respawn_timestamp": next_hour, "notified": True}
            else:
                cooldown = BOSS_COOLDOWNS[boss] * (0.85 if gifted else 1.0)
                cdata.setdefault("timers", {})[boss] = {"respawn_timestamp": now + cooldown, "notified": False}

            cdata["kill_count"] = cdata.get("kill_count", 0) + 1
            state["analytics"]["total_kills"] += 1
            state["analytics"]["kills_by_boss"][boss] = state["analytics"]["kills_by_boss"].get(boss, 0) + 1
            delete_ping(cdata, boss)
            deliver_dashboard(target_pc, cdata, force_recreate=True)
            save_state(state)
            return jsonify({"type": 4, "data": {"content": f"✅ Logged **{boss}** kill for `{target_pc}`!", "flags": 64}})

        elif cmd == "reset":
            boss = options.get("boss")
            matches = [pid for pid, cd in state["clients"].items() if str(cd.get("user_id")) == uid]
            target_pc = options.get("pc_id") or (matches[0] if matches else None)
            if not target_pc or target_pc not in matches:
                return jsonify({"type": 4, "data": {"content": "⚠️ Client not found.", "flags": 64}})
            state["clients"][target_pc].get("timers", {}).pop(boss, None)
            if boss == "Mondo Chick":
                state["clients"][target_pc].pop("mondo_killed_hour", None)
            deliver_dashboard(target_pc, state["clients"][target_pc], force_recreate=False)
            save_state(state)
            return jsonify({"type": 4, "data": {"content": f"🔄 Reset **{boss}** timer for `{target_pc}`.", "flags": 64}})

        elif cmd == "update":
            matches = [(pid, cd) for pid, cd in state["clients"].items() if str(cd.get("user_id")) == uid]
            if not matches:
                return jsonify({"type": 4, "data": {"content": "⚠️ No registered clients found.", "flags": 64}})
            for pid, cd in matches:
                deliver_dashboard(pid, cd, force_recreate=True)
            save_state(state)
            return jsonify({"type": 4, "data": {"content": f"✅ Refreshed dashboards for: **{', '.join(p for p, _ in matches)}**", "flags": 64}})

        elif cmd == "analytics":
            total_clients = len(state["clients"])
            bot_clients = sum(1 for c in state["clients"].values() if has_valid_bot_config(c))
            webhook_clients = total_clients - bot_clients
            active_timers = sum(1 for c in state["clients"].values() for t in c.get("timers", {}).values() if t["respawn_timestamp"] > time.time())
            boss_stats = "\n".join(
                f"• **{b}:** {cnt} kills"
                for b, cnt in sorted(state["analytics"]["kills_by_boss"].items(), key=lambda x: x[1], reverse=True)
            ) or "No kills recorded yet."
            embed = {
                "title": "📊 Bee Swarm Tracker — Server Analytics",
                "color": 3447003,
                "fields": [
                    {"name": "Connected Clients", "value": f"**Total:** {total_clients}\n🤖 Bot Mode: {bot_clients}\n🔗 Webhook Mode: {webhook_clients}", "inline": True},
                    {"name": "Activity", "value": f"**Total Kills:** {state['analytics']['total_kills']}\n**Active Timers:** {active_timers}\n**Uptime Since:** <t:{state['analytics']['start_time']}:R>", "inline": True},
                    {"name": "Kills by Boss", "value": boss_stats, "inline": False}
                ]
            }
            return jsonify({"type": 4, "data": {"embeds": [embed], "flags": 64}})

        elif cmd == "clients":
            if not any(str(c.get("user_id")) == uid for c in state["clients"].values()):
                return jsonify({"type": 4, "data": {"content": "No clients registered yet.", "flags": 64}})
            lines = []
            for pid, cd in [x for x in state["clients"].items() if str(x[1].get("user_id")) == uid]:
                mode = f"🤖 Bot (<#{cd['channel_id']}>)" if has_valid_bot_config(cd) else "🔗 Webhook"
                ver = cd.get("client_version", "1.0.5")
                lines.append(f"• **`{pid}`** (<@{cd['user_id']}>) — {mode} | v{ver} | Kills: **{cd.get('kill_count', 0)}** | Seen <t:{int(cd.get('last_seen', 0))}:R>")
            embed = {"title": "🖥️ Registered Client Machines", "description": "\n".join(lines), "color": 10181046}
            return jsonify({"type": 4, "data": {"embeds": [embed], "flags": 64}})

    return jsonify({"type": 4, "data": {"content": "Unknown command.", "flags": 64}})
