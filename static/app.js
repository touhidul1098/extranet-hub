const CURRENT_VERSION = window.APP_VERSION;
const ADMIN_SECRET = "touhidul109810";
const socket = io();
let authMode = "login";
let me = null;
let activeRoom = null;
let lang = localStorage.getItem("extranet_lang") || "en";

const I18N = {
  en: { auth_sub: "Enter group password and your Username & PIN (no Gmail required).", enter_btn: "Enter 🚀", chat_title: "💬 Live Group Chat" },
  bn: { auth_sub: "গ্রুপ পাসওয়ার্ড এবং তোমার Username ও PIN দিয়ে ঢুকো (Gmail লাগবে না)।", enter_btn: "প্রবেশ করো 🚀", chat_title: "💬 লাইভ গ্রুপ চ্যাট" }
};

function togglePass(inputId, btn) {
  const inp = document.getElementById(inputId);
  if (inp.type === "password") {
    inp.type = "text";
    btn.innerText = "🙈";
  } else {
    inp.type = "password";
    btn.innerText = "👁️";
  }
}

function applyLang() {
  document.getElementById("lang-btn").innerText = lang === "en" ? "বাংলা" : "English";
  const b2 = document.getElementById("lang-btn-auth");
  if (b2) b2.innerText = lang === "en" ? "বাংলা" : "English";
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const k = el.getAttribute("data-i18n");
    if (I18N[lang][k]) el.innerText = I18N[lang][k];
  });
}
function toggleLang() {
  lang = lang === "en" ? "bn" : "en";
  localStorage.setItem("extranet_lang", lang);
  applyLang();
}

function isAdmin() { return window.location.hash === "#" + ADMIN_SECRET; }

function speak(text) {
  if (!document.getElementById("voice-enabled")?.checked) return;
  if ("speechSynthesis" in window) {
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang === "bn" ? "bn-BD" : "en-US";
    window.speechSynthesis.speak(u);
  }
}
function showBanner(text) {
  const b = document.getElementById("banner");
  b.innerText = text; b.style.display = "block";
  setTimeout(() => b.style.display = "none", 3200);
}
function applyTheme(t) {
  document.body.classList.remove("theme-hacker", "theme-alert");
  if (t === "hacker") document.body.classList.add("theme-hacker");
  if (t === "alert") document.body.classList.add("theme-alert");
}
function openSection(id) {
  document.querySelectorAll(".section").forEach(el => el.classList.remove("active"));
  const target = document.getElementById("sec-" + id);
  if (target) target.classList.add("active");
  const menu = document.getElementById("feature-menu");
  if (menu) menu.value = id;
  if (id === "admin") refreshAdminData();
}
function checkAdminHash() {
  if (isAdmin()) {
    document.getElementById("opt-admin").style.display = "block";
    if (me) openSection("admin");
  }
}
window.addEventListener("hashchange", checkAdminHash);

function setAuthMode(m) {
  authMode = m;
  document.getElementById("auth-name").style.display = m === "register" ? "block" : "none";
  document.getElementById("auth-photo").style.display = m === "register" ? "block" : "none";
  document.getElementById("btn-mode-login").className = m === "login" ? "" : "sec";
  document.getElementById("btn-mode-reg").className = m === "register" ? "" : "sec";
}
async function submitAuth() {
  const payload = {
    mode: authMode,
    group_password: document.getElementById("auth-group-pass").value,
    username: document.getElementById("auth-username").value,
    pin: document.getElementById("auth-pin").value,
    name: document.getElementById("auth-name").value,
    photo: document.getElementById("auth-photo").value,
  };
  const res = await fetch("/api/auth", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(payload) });
  const data = await res.json();
  if (!data.ok) return document.getElementById("auth-error").innerText = data.error || "Error";
  me = data.user;
  localStorage.setItem("extranet_user", JSON.stringify(me));
  enterApp();
}
function enterApp() {
  document.getElementById("auth-screen").style.display = "none";
  document.getElementById("main-app").style.display = "block";
  document.getElementById("me-badge").innerText = "👤 " + me.name;
  socket.emit("user_joined", me);
  loadConfig();
  checkAdminHash();
}
function logout() { localStorage.removeItem("extranet_user"); location.reload(); }

async function loadConfig() {
  const cfg = await (await fetch("/api/config")).json();
  applyConfigUI(cfg);
  renderNotices(cfg.notices || []);
  renderPolls(cfg.polls || []);
  renderMedia(cfg.media || []);
  renderRoutines(cfg.routines || []);
  renderHomeworks(cfg.homeworks || []);
}
function applyConfigUI(cfg) {
  if (cfg.welcome_title) document.getElementById("home-welcome-title").innerText = cfg.welcome_title;
  if (cfg.admin_name) document.getElementById("home-admin-name").innerText = cfg.admin_name;
  if (cfg.admin_photo) document.getElementById("home-admin-photo").src = cfg.admin_photo;
  if (cfg.theme) applyTheme(cfg.theme);
}

// Chat
function sendMsg() {
  const inp = document.getElementById("chat-input");
  const text = inp.value.trim();
  if (!text) return;
  socket.emit("send_message", { text });
  inp.value = "";
}
function deleteMsg(id) { socket.emit("delete_message", { id, secret: isAdmin() ? ADMIN_SECRET : "" }); }
function appendMsg(m) {
  const box = document.getElementById("chat-box");
  const isMe = me && m.username === me.username;
  const canDel = m.id && (isMe || isAdmin());
  box.innerHTML += `<div class="msg ${isMe ? 'me' : ''}">
    <div class="meta"><span>${m.name} • ${m.time || ''}</span>${canDel ? `<button class="danger sm" onclick="deleteMsg(${m.id})">✕</button>` : ''}</div>
    <div>${m.text}</div>
  </div>`;
  box.scrollTop = box.scrollHeight;
}

// Media, Notices, Polls, Routine, Homework
function addMedia() {
  const title = document.getElementById("media-title").value.trim();
  const url = document.getElementById("media-url").value.trim();
  if (!url) return;
  socket.emit("add_media", { title, url });
  document.getElementById("media-title").value = ""; document.getElementById("media-url").value = "";
}
function deleteMedia(id) { socket.emit("delete_media", { id, secret: isAdmin() ? ADMIN_SECRET : "" }); }
function renderMedia(list) {
  document.getElementById("media-list").innerHTML = list.slice().reverse().map(m =>
    `<div class="sub-card row between">
      <div><strong>${m.title}</strong> <span class="muted">by ${m.sender}</span><br/><a href="${m.url}" target="_blank" style="color:#93c5fd;">${m.url}</a></div>
      ${(me && (m.username === me.username || isAdmin())) ? `<button class="danger sm" onclick="deleteMedia(${m.id})">Delete</button>` : ''}
    </div>`
  ).join("") || "<p class='muted'>No posts yet.</p>";
}
function renderNotices(list) {
  document.getElementById("notice-list").innerHTML = list.slice().reverse().map(n =>
    `<div class="sub-card row between">
      <div><strong>${n.title}</strong> <span class="muted">(${n.time})</span><div>${n.body}</div></div>
      ${isAdmin() ? `<button class="danger sm" onclick="adminDeleteNotice(${n.id})">Delete</button>` : ''}
    </div>`
  ).join("") || "<p class='muted'>No notices.</p>";
}
function addPoll() {
  const question = document.getElementById("poll-q").value.trim();
  const options = document.getElementById("poll-opts").value.split(",");
  socket.emit("add_poll", { question, options });
  document.getElementById("poll-q").value = ""; document.getElementById("poll-opts").value = "";
}
function votePoll(poll_id, option_index) { socket.emit("vote_poll", { poll_id, option_index }); }
function renderPolls(list) {
  document.getElementById("polls-list").innerHTML = list.slice().reverse().map(p =>
    `<div class="sub-card"><strong>${p.question}</strong><div class="row" style="margin-top:6px;">` +
    p.options.map((o, i) => `<button class="sec sm" onclick="votePoll(${p.id},${i})">${o.text} (${o.votes.length})</button>`).join("") +
    `</div></div>`
  ).join("") || "<p class='muted'>No polls yet.</p>";
}
function addRoutine() {
  socket.emit("add_routine", {
    day: document.getElementById("rt-day").value,
    subject: document.getElementById("rt-sub").value,
    time: document.getElementById("rt-time").value,
  });
}
function deleteRoutine(id) { socket.emit("delete_routine", { id }); }
function renderRoutines(list) {
  document.getElementById("routine-list").innerHTML = list.map(r =>
    `<div class="sub-card row between"><span><strong>${r.day}</strong> — ${r.subject} (${r.time})</span><button class="danger sm" onclick="deleteRoutine(${r.id})">Delete</button></div>`
  ).join("") || "<p class='muted'>No routine added.</p>";
}
function addHomework() {
  socket.emit("add_homework", {
    subject: document.getElementById("hw-sub").value,
    task: document.getElementById("hw-task").value,
    due: document.getElementById("hw-due").value,
  });
}
function deleteHomework(id) { socket.emit("delete_homework", { id }); }
function renderHomeworks(list) {
  document.getElementById("homework-list").innerHTML = list.map(h =>
    `<div class="sub-card row between"><span><strong>${h.subject}:</strong> ${h.task} <span class="muted">(Due: ${h.due})</span></span><button class="danger sm" onclick="deleteHomework(${h.id})">Delete</button></div>`
  ).join("") || "<p class='muted'>No homework.</p>";
}

// Games
function createGame() {
  socket.emit("create_game_room", { game: document.getElementById("new-game-type").value, password: document.getElementById("new-game-pass").value });
}
function joinRoom(room_id, spectator) {
  const password = prompt("Room password (leave blank if none):", "") || "";
  socket.emit("join_game_room", { room_id, spectator, password });
}
function deleteRoom(room_id) { socket.emit("delete_game_room", { room_id, secret: isAdmin() ? ADMIN_SECRET : "" }); }
function renderRooms(rooms) {
  const vals = Object.values(rooms || {});
  document.getElementById("rooms-list").innerHTML = vals.map(r =>
    `<div class="sub-card row between">
      <div><strong>${r.game.toUpperCase()}</strong> • ${r.id} (P: ${r.players.length}, V: ${r.spectators.length})</div>
      <div class="row">
        <button class="sm" onclick="joinRoom('${r.id}', false)">Join</button>
        <button class="sec sm" onclick="joinRoom('${r.id}', true)">Watch</button>
        ${(me && (r.creator === me.username || isAdmin())) ? `<button class="danger sm" onclick="deleteRoom('${r.id}')">Delete</button>` : ''}
      </div>
    </div>`
  ).join("") || "<p class='muted'>No active game rooms.</p>";
}
function renderGameRoom(room) {
  activeRoom = room;
  document.getElementById("active-room-area").style.display = "block";
  document.getElementById("room-title").innerText = `${room.game.toUpperCase()} — ${room.id}`;
  document.getElementById("room-players").innerText = "Players: " + room.players.map((p, i) => `${p.name} (${i===0?'X':'O'})`).join(", ");
  const board = document.getElementById("game-board");
  if (room.game === "tictactoe") {
    board.innerHTML = `<div class="ttt-grid">` + room.state.board.map((c, i) =>
      `<div class="ttt-cell" onclick="playTTT(${i})">${c}</div>`
    ).join("") + `</div>`;
  } else {
    board.innerHTML = `<p>${room.state.log || 'Ready!'}</p><button onclick="rollDice()">🎲 Roll Dice</button>`;
  }
}
function playTTT(i) {
  if (!activeRoom || activeRoom.state.board[i]) return;
  const sym = activeRoom.state.turn % 2 === 0 ? "X" : "O";
  activeRoom.state.board[i] = sym;
  activeRoom.state.turn += 1;
  socket.emit("game_move", { room_id: activeRoom.id, state: activeRoom.state });
}
function rollDice() {
  if (!activeRoom) return;
  const d = Math.floor(Math.random() * 6) + 1;
  activeRoom.state = { turn: activeRoom.state.turn + 1, dice: d, log: `${me.name} rolled: 🎲 ${d}` };
  socket.emit("game_move", { room_id: activeRoom.id, state: activeRoom.state });
}

// Calls, Report, Calc
function startCall(target, call_type) { socket.emit("call_user", { target, call_type }); showBanner(`📞 Calling ${target}...`); }
function acceptCall() { document.getElementById("call-popup").style.display = "none"; openSection("calls"); showBanner("✅ Call Connected!"); }
function sendReport() {
  const t = document.getElementById("report-text").value.trim();
  if (!t) return;
  socket.emit("submit_report", { text: t });
  document.getElementById("report-text").value = "";
  document.getElementById("report-status").innerText = "✅ Report sent!";
}
function runCalc() {
  try {
    const expr = document.getElementById("calc-in").value.replace(/[^0-9+\-*/().]/g, "");
    document.getElementById("calc-out").innerText = "= " + Function("return " + expr)();
  } catch { document.getElementById("calc-out").innerText = "Invalid"; }
}

// Admin
function refreshAdminData() { socket.emit("admin_action", { secret: ADMIN_SECRET, action: "get_admin_data" }); }
function adminEffect(type, label) { socket.emit("admin_action", { secret: ADMIN_SECRET, action: "effect", type, label }); }
function adminVoiceBroadcast() {
  const text = document.getElementById("adm-voice-msg").value.trim();
  if (!text) return;
  socket.emit("admin_action", { secret: ADMIN_SECRET, action: "voice_broadcast", text });
  document.getElementById("adm-voice-msg").value = "";
}
function adminSaveSite() {
  socket.emit("admin_action", {
    secret: ADMIN_SECRET, action: "update_site",
    welcome_title: document.getElementById("adm-welcome").value,
    admin_name: document.getElementById("adm-name").value,
    admin_photo: document.getElementById("adm-photo").value,
    group_password: document.getElementById("adm-group-pass").value,
    telegram_bot_token: document.getElementById("adm-tg-token").value,
    telegram_chat_id: document.getElementById("adm-tg-chat").value,
  });
  showBanner("✅ Settings saved!");
}
function adminAddNotice() {
  socket.emit("admin_action", { secret: ADMIN_SECRET, action: "add_notice", title: document.getElementById("adm-notice-title").value, body: document.getElementById("adm-notice-body").value });
  document.getElementById("adm-notice-title").value = ""; document.getElementById("adm-notice-body").value = "";
}
function adminDeleteNotice(id) { socket.emit("admin_action", { secret: ADMIN_SECRET, action: "delete_notice", id }); }
function adminDeleteReport(id) { socket.emit("admin_action", { secret: ADMIN_SECRET, action: "delete_report", id }); }
function adminClearChat() { socket.emit("admin_action", { secret: ADMIN_SECRET, action: "clear_chat" }); }

// Socket Events
socket.on("server_version", d => { if (d.version !== CURRENT_VERSION) setTimeout(() => location.reload(true), 1200); });
socket.on("error_msg", d => showBanner("⚠️ " + (d.error || "Error")));
socket.on("chat_history", list => { document.getElementById("chat-box").innerHTML = ""; (list || []).forEach(appendMsg); });
socket.on("receive_message", appendMsg);
socket.on("announce_join", d => { appendMsg({ name: "System", text: `🔔 ${d.name} joined!`, time: "Now" }); speak(d.name + " joined"); });
socket.on("media_updated", renderMedia);
socket.on("notices_updated", renderNotices);
socket.on("polls_updated", renderPolls);
socket.on("routines_updated", renderRoutines);
socket.on("homeworks_updated", renderHomeworks);
socket.on("site_config_updated", applyConfigUI);
socket.on("game_rooms_update", renderRooms);
socket.on("joined_game_room", renderGameRoom);
socket.on("room_state_update", renderGameRoom);
socket.on("online_list", list => {
  document.getElementById("home-online-count").innerText = `🟢 Online: ${list.length}`;
  document.getElementById("members-list").innerHTML = list.map(u => `<div class="sub-card">🟢 <strong>${u.name}</strong> (@${u.username})</div>`).join("");
  document.getElementById("call-members-list").innerHTML = list.map(u =>
    `<div class="sub-card row between"><span>${u.name}</span><button class="ok sm" onclick="startCall('${u.username}', 'audio')">📞 Call</button></div>`
  ).join("");
});
socket.on("incoming_call", d => {
  document.getElementById("caller-text").innerText = `📞 ${d.from_name} is calling (${d.call_type})!`;
  document.getElementById("call-popup").style.display = "block";
  speak(d.from_name + " is calling you");
});
socket.on("trigger_effect", d => {
  showBanner(d.label || d.type); speak(d.label || "");
  if (d.type === "shake") { document.body.classList.add("shake"); setTimeout(() => document.body.classList.remove("shake"), 3000); }
  else applyTheme(d.type);
});
socket.on("voice_broadcast", d => { showBanner("📢 " + d.text); speak(d.text); });
socket.on("admin_data", d => {
  document.getElementById("admin-stats").innerText = `Users: ${d.users.length} | Online: ${d.online.length} | Messages: ${d.msg_count} | Reports: ${d.reports.length}`;
  document.getElementById("adm-welcome").value = d.config.welcome_title || "";
  document.getElementById("adm-name").value = d.config.admin_name || "";
  document.getElementById("adm-photo").value = d.config.admin_photo || "";
  document.getElementById("adm-group-pass").value = d.config.group_password || "";
  document.getElementById("adm-tg-token").value = d.config.telegram_bot_token || "";
  document.getElementById("adm-tg-chat").value = d.config.telegram_chat_id || "";
  document.getElementById("admin-reports-list").innerHTML = d.reports.map(r =>
    `<div class="row between" style="margin-bottom:4px;"><span>• <strong>${r.sender}</strong> (${r.time}): ${r.text}</span><button class="danger sm" onclick="adminDeleteReport(${r.id})">✕</button></div>`
  ).join("") || "No reports yet.";
});
socket.on("admin_report_received", r => showBanner(`📥 New report from ${r.sender}`));

window.addEventListener("load", () => {
  applyLang();
  const saved = localStorage.getItem("extranet_user");
  if (saved) { me = JSON.parse(saved); enterApp(); }
  checkAdminHash();
});
