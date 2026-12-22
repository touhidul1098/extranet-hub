import os
import time
from datetime import datetime
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit, join_room

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "touhidul_extranet_secret_2026")
socketio = SocketIO(app, cors_allowed_origins="*", max_http_buffer_size=10 * 1024 * 1024)

APP_VERSION = str(int(time.time()))

SITE_CONFIG = {
    "group_password": os.environ.get("GROUP_PASS", "school2026"),
    "admin_secret": "touhidul109810",
    "welcome_title": "Welcome to our School Extranet!",
    "admin_name": "Touhidul",
    "admin_photo": "",
    "theme": "default",
    "telegram_bot_token": "",
    "telegram_chat_id": "",
}

USERS = {}
ONLINE_USERS = {}
MESSAGES = []
NOTICES = [{"id": 1, "title": "Welcome!", "body": "Welcome to our private School Extranet hub.", "time": datetime.now().strftime("%Y-%m-%d %H:%M")}]
POLLS = []       # {id, question, options: [{text, votes: []}], creator}
MEDIA_POSTS = [] # {id, sender, username, title, url, time}
ROUTINES = []    # {id, day, subject, time}
HOMEWORKS = []   # {id, subject, task, due}
REPORTS = []
GAME_ROOMS = {}

def next_id(lst):
    return (max([x["id"] for x in lst]) + 1) if lst else 1

@app.route("/")
def index():
    return render_template("index.html", app_version=APP_VERSION)

@app.route("/api/config")
def get_config():
    return jsonify({
        "welcome_title": SITE_CONFIG["welcome_title"],
        "admin_name": SITE_CONFIG["admin_name"],
        "admin_photo": SITE_CONFIG["admin_photo"],
        "theme": SITE_CONFIG["theme"],
        "app_version": APP_VERSION,
        "notices": NOTICES[-30:],
        "polls": POLLS[-20:],
        "media": MEDIA_POSTS[-40:],
        "routines": ROUTINES[-30:],
        "homeworks": HOMEWORKS[-30:],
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
        return jsonify({"ok": False, "error": "Wrong group password!"}), 403
    if not username or not pin:
        return jsonify({"ok": False, "error": "Username and PIN required!"}), 400

    if mode == "register":
        if username in USERS:
            return jsonify({"ok": False, "error": "Username already taken!"}), 409
        USERS[username] = {"username": username, "pin": pin, "name": name, "photo": photo, "banned": False}
        return jsonify({"ok": True, "user": {k: v for k, v in USERS[username].items() if k != "pin"}})
    else:
        user = USERS.get(username)
        if not user or user["pin"] != pin:
            return jsonify({"ok": False, "error": "Invalid username or PIN!"}), 401
        if user.get("banned"):
            return jsonify({"ok": False, "error": "You are banned by admin."}), 403
        return jsonify({"ok": True, "user": {k: v for k, v in user.items() if k != "pin"}})

# ---------------- Socket.IO ----------------
@socketio.on("user_joined")
def on_join(data):
    username = data.get("username", "").lower()
    name = data.get("name", "Friend")
    photo = data.get("photo", "")
    ONLINE_USERS[request.sid] = {"username": username, "name": name, "photo": photo}
    emit("server_version", {"version": APP_VERSION})
    emit("chat_history", MESSAGES[-80:])
    emit("online_list", list(ONLINE_USERS.values()), broadcast=True)
    emit("game_rooms_update", GAME_ROOMS, broadcast=True)
    emit("announce_join", {"name": name}, broadcast=True)

@socketio.on("disconnect")
def on_disconnect():
    ONLINE_USERS.pop(request.sid, None)
    emit("online_list", list(ONLINE_USERS.values()), broadcast=True)

@socketio.on("send_message")
def on_message(data):
    user = ONLINE_USERS.get(request.sid, {"name": "Friend", "username": ""})
    msg = {
        "id": next_id(MESSAGES),
        "name": user["name"],
        "username": user["username"],
        "text": str(data.get("text", ""))[:1000],
        "time": datetime.now().strftime("%I:%M %p"),
    }
    MESSAGES.append(msg)
    if len(MESSAGES) > 250:
        MESSAGES.pop(0)
    emit("receive_message", msg, broadcast=True)

@socketio.on("delete_message")
def on_delete_message(data):
    msg_id = data.get("id")
    secret = data.get("secret", "")
    user = ONLINE_USERS.get(request.sid, {"username": ""})
    for m in list(MESSAGES):
        if m["id"] == msg_id and (m["username"] == user["username"] or secret == SITE_CONFIG["admin_secret"]):
            MESSAGES.remove(m)
            emit("chat_history", MESSAGES[-80:], broadcast=True)
            break

# ---------------- Media / Routine / Homework / Polls ----------------
@socketio.on("add_media")
def on_add_media(data):
    user = ONLINE_USERS.get(request.sid, {"name": "Friend", "username": ""})
    MEDIA_POSTS.append({
        "id": next_id(MEDIA_POSTS),
        "sender": user["name"],
        "username": user["username"],
        "title": str(data.get("title", "Post"))[:120],
        "url": str(data.get("url", "")).strip(),
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    emit("media_updated", MEDIA_POSTS[-40:], broadcast=True)

@socketio.on("delete_media")
def on_delete_media(data):
    mid = data.get("id")
    secret = data.get("secret", "")
    user = ONLINE_USERS.get(request.sid, {"username": ""})
    for item in list(MEDIA_POSTS):
        if item["id"] == mid and (item["username"] == user["username"] or secret == SITE_CONFIG["admin_secret"]):
            MEDIA_POSTS.remove(item)
            emit("media_updated", MEDIA_POSTS[-40:], broadcast=True)
            break

@socketio.on("add_poll")
def on_add_poll(data):
    q = str(data.get("question", "")).strip()
    opts = [o.strip() for o in data.get("options", []) if o.strip()]
    if not q or len(opts) < 2:
        return
    POLLS.append({
        "id": next_id(POLLS),
        "question": q,
        "options": [{"text": o, "votes": []} for o in opts],
    })
    emit("polls_updated", POLLS[-20:], broadcast=True)

@socketio.on("vote_poll")
def on_vote_poll(data):
    pid = data.get("poll_id")
    idx = data.get("option_index")
    user = ONLINE_USERS.get(request.sid, {"username": ""})
    uname = user["username"]
    for p in POLLS:
        if p["id"] == pid and 0 <= idx < len(p["options"]):
            for opt in p["options"]:
                if uname in opt["votes"]:
                    opt["votes"].remove(uname)
            p["options"][idx]["votes"].append(uname)
            emit("polls_updated", POLLS[-20:], broadcast=True)
            break

@socketio.on("add_routine")
def on_add_routine(data):
    ROUTINES.append({
        "id": next_id(ROUTINES),
        "day": str(data.get("day", "")).strip(),
        "subject": str(data.get("subject", "")).strip(),
        "time": str(data.get("time", "")).strip(),
    })
    emit("routines_updated", ROUTINES[-30:], broadcast=True)

@socketio.on("delete_routine")
def on_delete_routine(data):
    rid = data.get("id")
    ROUTINES[:] = [r for r in ROUTINES if r["id"] != rid]
    emit("routines_updated", ROUTINES[-30:], broadcast=True)

@socketio.on("add_homework")
def on_add_homework(data):
    HOMEWORKS.append({
        "id": next_id(HOMEWORKS),
        "subject": str(data.get("subject", "")).strip(),
        "task": str(data.get("task", "")).strip(),
        "due": str(data.get("due", "")).strip(),
    })
    emit("homeworks_updated", HOMEWORKS[-30:], broadcast=True)

@socketio.on("delete_homework")
def on_delete_homework(data):
    hid = data.get("id")
    HOMEWORKS[:] = [h for h in HOMEWORKS if h["id"] != hid]
    emit("homeworks_updated", HOMEWORKS[-30:], broadcast=True)

@socketio.on("submit_report")
def on_report(data):
    user = ONLINE_USERS.get(request.sid, {"name": "Anonymous"})
    report = {
        "id": next_id(REPORTS),
        "sender": user["name"],
        "text": str(data.get("text", ""))[:500],
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    REPORTS.append(report)
    emit("admin_report_received", report, broadcast=True)

# ---------------- Games (Fixed Turn Control & Delete) ----------------
@socketio.on("create_game_room")
def create_room(data):
    room_id = f"room_{int(time.time() * 1000) % 100000}"
    game = data.get("game", "tictactoe")
    password = data.get("password", "").strip()
    user = ONLINE_USERS.get(request.sid, {"name": "Player", "username": ""})

    GAME_ROOMS[room_id] = {
        "id": room_id,
        "game": game,
        "password": password,
        "creator": user["username"],
        "players": [{"sid": request.sid, "username": user["username"], "name": user["name"]}],
        "spectators": [],
        "state": {"board": [""] * 9, "turn": 0, "winner": ""} if game == "tictactoe" else {"turn": 0, "dice": 1, "log": "Game started!"},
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
        return emit("error_msg", {"error": "Room not found!"})
    if room["password"] and room["password"] != pw and not as_spectator:
        return emit("error_msg", {"error": "Wrong room password!"})

    user = ONLINE_USERS.get(request.sid, {"name": "Guest", "username": ""})
    already_in = any(p["username"] == user["username"] for p in room["players"])
    if as_spectator:
        if user["name"] not in room["spectators"]:
            room["spectators"].append(user["name"])
    elif not already_in:
        max_p = 2 if room["game"] == "tictactoe" else 4
        if len(room["players"]) < max_p:
            room["players"].append({"sid": request.sid, "username": user["username"], "name": user["name"]})
        elif user["name"] not in room["spectators"]:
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
    user = ONLINE_USERS.get(request.sid, {"username": ""})
    # Strict turn check for Tic-Tac-Toe (prevents 2-side cheating!)
    if room["game"] == "tictactoe":
        turn_idx = room["state"]["turn"] % 2
        if len(room["players"]) > turn_idx:
            if room["players"][turn_idx]["username"] != user["username"]:
                return emit("error_msg", {"error": "Not your turn!"})
    room["state"] = data.get("state", room["state"])
    emit("room_state_update", room, room=room_id)

@socketio.on("delete_game_room")
def on_delete_room(data):
    room_id = data.get("room_id")
    secret = data.get("secret", "")
    user = ONLINE_USERS.get(request.sid, {"username": ""})
    room = GAME_ROOMS.get(room_id)
    if room and (room["creator"] == user["username"] or secret == SITE_CONFIG["admin_secret"]):
        GAME_ROOMS.pop(room_id, None)
        emit("game_rooms_update", GAME_ROOMS, broadcast=True)

# ---------------- Calls ----------------
@socketio.on("call_user")
def on_call_user(data):
    target_username = data.get("target", "").lower()
    caller = ONLINE_USERS.get(request.sid, {"name": "Someone"})
    for sid, u in ONLINE_USERS.items():
        if target_username == "group" or u["username"] == target_username:
            if sid != request.sid:
                emit("incoming_call", {
                    "from_sid": request.sid,
                    "from_name": caller["name"],
                    "call_type": data.get("call_type", "audio"),
                }, room=sid)

# ---------------- Admin ----------------
@socketio.on("admin_action")
def on_admin_action(data):
    if data.get("secret") != SITE_CONFIG["admin_secret"]:
        return emit("error_msg", {"error": "Invalid admin secret!"})
    action = data.get("action")
    if action == "effect":
        emit("trigger_effect", {"type": data.get("type"), "label": data.get("label")}, broadcast=True)
    elif action == "voice_broadcast":
        emit("voice_broadcast", {"text": data.get("text", "")}, broadcast=True)
    elif action == "update_site":
        for key in ["welcome_title", "admin_name", "admin_photo", "group_password", "theme", "telegram_bot_token", "telegram_chat_id"]:
            if key in data and str(data[key]).strip() != "":
                SITE_CONFIG[key] = str(data[key]).strip()
        emit("site_config_updated", {
            "welcome_title": SITE_CONFIG["welcome_title"],
            "admin_name": SITE_CONFIG["admin_name"],
            "admin_photo": SITE_CONFIG["admin_photo"],
            "theme": SITE_CONFIG["theme"],
        }, broadcast=True)
    elif action == "add_notice":
        NOTICES.append({
            "id": next_id(NOTICES),
            "title": data.get("title", "Notice"),
            "body": data.get("body", ""),
            "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        emit("notices_updated", NOTICES[-30:], broadcast=True)
    elif action == "delete_notice":
        nid = data.get("id")
        NOTICES[:] = [n for n in NOTICES if n["id"] != nid]
        emit("notices_updated", NOTICES[-30:], broadcast=True)
    elif action == "clear_chat":
        MESSAGES.clear()
        emit("chat_history", [], broadcast=True)
    elif action == "delete_report":
        rid = data.get("id")
        REPORTS[:] = [r for r in REPORTS if r["id"] != rid]
        emit("admin_data", {
            "config": SITE_CONFIG,
            "users": [{k: v for k, v in u.items() if k != "pin"} for u in USERS.values()],
            "online": list(ONLINE_USERS.values()),
            "reports": REPORTS[-50:],
            "rooms": GAME_ROOMS,
            "msg_count": len(MESSAGES),
        })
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
