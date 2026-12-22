import os
import time
import json
from datetime import datetime
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "touhidul_extranet_secret_2026")
socketio = SocketIO(app, cors_allowed_origins="*", max_http_buffer_size=10 * 1024 * 1024)

# প্রতিবার GitHub থেকে নতুন কোড ডিপ্লয় হলে ভার্সন বদলে অটো-আপডেট হবে
APP_VERSION = str(int(time.time()))

# সার্ভারের ইন-মেমোরি ডেটাবেস (Render 512MB RAM-এর জন্য অপ্টিমাইজড)
SITE_CONFIG = {
    "group_password": os.environ.get("GROUP_PASS", "school2026"),
    "admin_secret": "touhidul109810",
    "welcome_title": "Welcome to our School Extranet!",
    "admin_name": "Touhidul",
    "admin_photo": "",
    "theme": "default",
    "maintenance_mode": False,
    # Telegram Storage (পরে অ্যাডমিন প্যানেল থেকে বসাতে পারবে)
    "telegram_bot_token": "",
    "telegram_chat_id": "",
}

USERS = {}          # {username: {pin, name, photo, points, banned}}
ONLINE_USERS = {}   # {sid: {username, name, photo}}
MESSAGES = []       # শেষ ২০০টি চ্যাট মেসেজ
NOTICES = [
    {"id": 1, "title": "স্বাগতম!", "body": "আমাদের প্রাইভেট স্কুল এক্সট্রানেটে সবাইকে স্বাগতম।", "time": datetime.now().strftime("%Y-%m-%d %H:%M")}
]
POLLS = []
REPORTS = []        # অ্যাডমিনের কাছে আসা অভিযোগ ও রিপোর্ট
GAME_ROOMS = {}     # {room_id: {game, players, spectators, state, password}}

@app.route("/")
def index():
    return render_template("index.html", app_version=APP_VERSION)

@app.route("/api/config")
def get_config():
    # সাধারণ ইউজারদের কাছে শুধু নিরাপদ তথ্য পাঠানো
    return jsonify({
        "welcome_title": SITE_CONFIG["welcome_title"],
        "admin_name": SITE_CONFIG["admin_name"],
        "admin_photo": SITE_CONFIG["admin_photo"],
        "theme": SITE_CONFIG["theme"],
        "maintenance_mode": SITE_CONFIG["maintenance_mode"],
        "app_version": APP_VERSION,
        "notices": NOTICES[-20:],
        "polls": POLLS[-10:],
    })

@app.route("/api/auth", methods=["POST"])
def auth_user():
    data = request.json or {}
    mode = data.get("mode", "login")
    group_pass = data.get("group_password", "").strip()
    username = data.get("username", "").strip().lower()
    pin = data.get("pin", "").strip()
    name = data.get("name", "").strip() or username
    photo = data.get("photo", "").strip()

    if group_pass != SITE_CONFIG["group_password"]:
        return jsonify({"ok": False, "error": "গ্রুপ পাসওয়ার্ড ভুল!"}), 403
    if not username or not pin:
        return jsonify({"ok": False, "error": "ইউজারনেম এবং পিন দিতে হবে!"}), 400

    if mode == "register":
        if username in USERS:
            return jsonify({"ok": False, "error": "এই ইউজারনেম আগেই নেওয়া হয়েছে!"}), 409
        USERS[username] = {
            "username": username,
            "pin": pin,
            "name": name,
            "photo": photo,
            "points": 0,
            "banned": False,
        }
        return jsonify({"ok": True, "user": {k: v for k, v in USERS[username].items() if k != "pin"}})
    else:
        user = USERS.get(username)
        if not user or user["pin"] != pin:
            return jsonify({"ok": False, "error": "ইউজারনেম বা পিন ভুল!"}), 401
        if user.get("banned"):
            return jsonify({"ok": False, "error": "অ্যাডমিন আপনাকে ব্যান করেছেন।"}), 403
        return jsonify({"ok": True, "user": {k: v for k, v in user.items() if k != "pin"}})

# ---------------- SOCKET.IO রিয়েল-টাইম ----------------

@socketio.on("user_joined")
def on_join(data):
    username = data.get("username", "").lower()
    name = data.get("name", "বন্ধু")
    photo = data.get("photo", "")
    ONLINE_USERS[request.sid] = {"username": username, "name": name, "photo": photo}

    emit("server_version", {"version": APP_VERSION})
    emit("chat_history", MESSAGES[-60:])
    emit("online_list", list(ONLINE_USERS.values()), broadcast=True)
    emit("game_rooms_update", GAME_ROOMS, broadcast=True)
    emit("announce_join", {"name": name}, broadcast=True)

@socketio.on("disconnect")
def on_disconnect():
    ONLINE_USERS.pop(request.sid, None)
    emit("online_list", list(ONLINE_USERS.values()), broadcast=True)

@socketio.on("send_message")
def on_message(data):
    user = ONLINE_USERS.get(request.sid, {"name": data.get("name", "বন্ধু"), "username": ""})
    msg = {
        "name": user["name"],
        "username": user["username"],
        "text": str(data.get("text", ""))[:1000],
        "media": data.get("media", ""), # ছোট ছবি বা লিংক
        "time": datetime.now().strftime("%I:%M %p"),
    }
    MESSAGES.append(msg)
    if len(MESSAGES) > 200:
        MESSAGES.pop(0)
    emit("receive_message", msg, broadcast=True)

@socketio.on("submit_report")
def on_report(data):
    user = ONLINE_USERS.get(request.sid, {"name": "Anonymous"})
    report = {
        "id": len(REPORTS) + 1,
        "sender": user["name"],
        "text": str(data.get("text", ""))[:500],
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    REPORTS.append(report)
    emit("admin_report_received", report, broadcast=True)

# ---------------- গেম রুম (Tic-Tac-Toe, Ludo, Carrom) ----------------

@socketio.on("create_game_room")
def create_room(data):
    room_id = f"room_{int(time.time() * 1000) % 100000}"
    game = data.get("game", "tictactoe")
    password = data.get("password", "").strip()
    user = ONLINE_USERS.get(request.sid, {"name": "Player"})

    GAME_ROOMS[room_id] = {
        "id": room_id,
        "game": game,
        "password": password,
        "players": [{"sid": request.sid, "name": user["name"]}],
        "spectators": [],
        "state": {"board": [""] * 9, "turn": 0} if game == "tictactoe" else {"turn": 0, "dice": 1, "log": "গেম শুরু হয়েছে!"},
    }
    join_room(room_id)
    emit("game_rooms_update", GAME_ROOMS, broadcast=True)
    emit("joined_game_room", GAME_ROOMS[room_id])

@socketio.on("join_game_room")
def join_game(data):
    room_id = data.get("room_id")
    as_spectator = data.get("spectator", False)
    pw = data.get("password", "").strip()
    room = GAME_ROOMS.get(room_id)
    if not room:
        return emit("error_msg", {"error": "রুমটি পাওয়া যায়নি!"})
    if room["password"] and room["password"] != pw and not as_spectator:
        return emit("error_msg", {"error": "রুমের পাসওয়ার্ড ভুল!"})

    user = ONLINE_USERS.get(request.sid, {"name": "Guest"})
    if as_spectator:
        room["spectators"].append(user["name"])
    else:
        max_p = 2 if room["game"] == "tictactoe" else 4
        if len(room["players"]) < max_p:
            room["players"].append({"sid": request.sid, "name": user["name"]})
        else:
            room["spectators"].append(user["name"])

    join_room(room_id)
    emit("game_rooms_update", GAME_ROOMS, broadcast=True)
    emit("joined_game_room", room)
    emit("room_state_update", room, room=room_id)

@socketio.on("game_move")
def on_game_move(data):
    room_id = data.get("room_id")
    room = GAME_ROOMS.get(room_id)
    if not room:
        return
    room["state"] = data.get("state", room["state"])
    emit("room_state_update", room, room=room_id)

# ---------------- WebRTC কল সিগন্যালিং (Group & 1-on-1) ----------------

@socketio.on("call_user")
def on_call_user(data):
    target_username = data.get("target", "").lower()
    caller = ONLINE_USERS.get(request.sid, {"name": "কেউ"})
    for sid, u in ONLINE_USERS.items():
        if target_username == "group" or u["username"] == target_username:
            if sid != request.sid:
                emit("incoming_call", {
                    "from_sid": request.sid,
                    "from_name": caller["name"],
                    "call_type": data.get("call_type", "audio"),
                    "is_group": target_username == "group"
                }, room=sid)

@socketio.on("webrtc_signal")
def on_webrtc_signal(data):
    target_sid = data.get("to")
    if target_sid:
        emit("webrtc_signal", {"from": request.sid, "signal": data.get("signal")}, room=target_sid)

# ---------------- মেগা অ্যাডমিন প্যানেল (#touhidul109810) ----------------

@socketio.on("admin_action")
def on_admin_action(data):
    if data.get("secret") != SITE_CONFIG["admin_secret"]:
        return emit("error_msg", {"error": "অ্যাডমিন পাসওয়ার্ড ভুল!"})

    action = data.get("action")

    if action == "effect":
        emit("trigger_effect", {"type": data.get("type"), "label": data.get("label")}, broadcast=True)
    elif action == "voice_broadcast":
        emit("voice_broadcast", {"text": data.get("text", "")}, broadcast=True)
    elif action == "update_site":
        for key in ["welcome_title", "admin_name", "admin_photo", "group_password", "theme", "telegram_bot_token", "telegram_chat_id"]:
            if key in data:
                SITE_CONFIG[key] = str(data[key]).strip()
        emit("site_config_updated", {
            "welcome_title": SITE_CONFIG["welcome_title"],
            "admin_name": SITE_CONFIG["admin_name"],
            "admin_photo": SITE_CONFIG["admin_photo"],
            "theme": SITE_CONFIG["theme"],
        }, broadcast=True)
    elif action == "add_notice":
        NOTICES.append({
            "id": len(NOTICES) + 1,
            "title": data.get("title", "নোটিশ"),
            "body": data.get("body", ""),
            "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        emit("notices_updated", NOTICES[-20:], broadcast=True)
    elif action == "clear_chat":
        MESSAGES.clear()
        emit("chat_history", [], broadcast=True)
    elif action == "close_room":
        rid = data.get("room_id")
        GAME_ROOMS.pop(rid, None)
        emit("game_rooms_update", GAME_ROOMS, broadcast=True)
    elif action == "get_admin_data":
        emit("admin_data", {
            "config": SITE_CONFIG,
            "users": [{k: v for k, v in u.items() if k != "pin"} for u in USERS.values()],
            "online": list(ONLINE_USERS.values()),
            "reports": REPORTS[-50:],
            "rooms": GAME_ROOMS,
            "msg_count": len(MESSAGES),
        })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    socketio.run(app, host="0.0.0.0", port=port)
