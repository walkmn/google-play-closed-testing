// Telegram sign-up bridge for testing circles (Cloudflare Worker, free plan, no dependencies).
//
// Telegram members never need a GitHub account: this Worker creates their waitlist issue and
// posts their circle commands on GitHub under the owner's token, tagged with a hidden
// `<!-- tg:tg_xxxx -->` marker. circle/auto.py trusts that marker only from the owner's
// account and sends bot messages back here via POST /notify.
//
// Env: BOT_TOKEN, WEBHOOK_SECRET, NOTIFY_SECRET, GITHUB_TOKEN (secrets); REPO, SITE (vars);
// USERS (KV namespace): chat:<chatId> → {tg, issue}, tg:<tgId> → chatId.

const PKG = "[a-zA-Z][\\w]*(?:\\.[a-zA-Z_][\\w]*)+";
const RE_APP = new RegExp(`^(${PKG})\\s*(.*)$`);
const RE_FB = new RegExp(`^(${PKG})\\s*:\\s*(.+)$`, "s");

export const HELP = `Use the buttons below:
👥 Circle — who's in, whose app we're waiting for, and a nudge for them
📋 My status — days left and the feedback you still owe
📲 All apps installed — confirm on check-in days
💬 Send feedback — pick an app, then write what you found
🛠 I fixed something — tell your testers what changed
📦 Register my app — only if yours is missing or the package is wrong

Typed commands work too: /join, /circle, /status, /app, /feedback, /fixed, /installed, and /leave to give up your place.`;

export function intro(env) {
  return `👋 Free testers for Google Play closed testing.

Up to 15 indie developers test each other's apps and send real feedback. A circle opens as soon as a few people sign up, and the official 14 days start once 13 apps are in — then every app has 12 testers. Everything is automatic: this bot tells you what to do.

Fair play: for 14 days you keep the other members' apps installed, really use them, and send at least 2 pieces of feedback per app. No payments, no fake installs.

How it works: ${env.SITE}circle.html

You need an app with a closed testing track in Play Console, and its package name.

To join, tap «Join the waitlist» below.`;
}

// GitHub markdown → readable plain text for Telegram.
export function plain(md) {
  return md
    .replace(/<!--[\s\S]*?-->/g, "")
    .replace(/^(?:(?:@[\w-]+|tg_[0-9a-f]{10})[ \t]*)+$/gm, "")  // a bare line of mentions means nothing in Telegram
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/\*\*(.+?)\*\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/Just close this issue\./g, "Send /leave.")
    .replace(/Reply in this issue with one line:\s*\n\s*app: your\.package\.name Your App Name/g,
      "Send me: /app your.package.name Your App Name")
    .replace(/Reply with app: your\.package\.name App Name to keep your place, or leave to free it\./g, "Tap a button below.")
    .replace(/Reply with installed: yes[^\n]*?, or installed: no if you removed one — then reinstall it from (\S+)\./g,
      "Tap a button below. Removed one? Reinstall it from $1 first.")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

export function newTgId() {
  const b = crypto.getRandomValues(new Uint8Array(5));
  return "tg_" + Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
}

export function parseCommand(text) {
  const m = /^\/([a-z]+)(?:@\w+)?(?:\s+([\s\S]*))?$/i.exec((text || "").trim());
  return m ? { cmd: m[1].toLowerCase(), arg: (m[2] || "").trim() } : null;
}

// The package name and the rest of the text (the app's name) from whatever people paste: a Play link,
// "com.a.b Habit Hero", "Habit Hero (com.a.b)". Other links and emails are not package names.
export function splitApp(text) {
  const link = new RegExp(`play\\.google\\.com/\\S*?(?:[?&]id=|/testing/)(${PKG})`).exec(text || "");
  const rest = (text || "").replace(/https?:\/\/\S+|(?:[\w-]+\.)+[a-z]+\/\S*/gi, " ");
  const found = [...rest.matchAll(new RegExp(`(?<![\\w.@/-])${PKG}(?![\\w@/-])`, "g"))].map((m) => m[0]);
  // Two segments could be a missing space ("ads.No"), so those count only in lower case.
  const pkg = link?.[1] || found.find((x) => x.split(".").length > 2) || found.find((x) => x === x.toLowerCase()) || null;
  const name = (pkg ? rest.replace(pkg, " ") : rest).replace(/[<>]/g, "").replace(/\(\s*\)/g, " ").replace(/\s+/g, " ")
    .replace(/^[\s:,;—–-]+|[\s:,;—–-]+$/g, "").slice(0, 200);
  return { pkg, name };
}

// The sign-up issue; circle/circle.py reads "### Your app" and "### Package name" from it.
const signupBody = (tgId, name, pkg) =>
  `### Your app\n\n${name}\n\n### Package name\n\n${pkg}\n\n### Fair play\n\n- [X] Agreed in Telegram (member ${tgId})\n\n<!-- tg:${tgId} -->`;

// Turn /app, /feedback, /fixed into the exact line circle/auto.py parses, or return an error hint.
export function circleLine(cmd, arg) {
  if (cmd === "app") {
    const s = RE_APP.test(arg) ? null : splitApp(arg);
    const m = RE_APP.exec(s?.pkg ? `${s.pkg} ${s.name}` : arg);
    return m ? { line: `app: ${m[1]} ${m[2] || m[1]}`.trim() } : { error: "Use: /app your.package.name App Name" };
  }
  const m = RE_FB.exec(arg);
  if (!m) return { error: `Use: /${cmd} the.package.name: ${cmd === "fixed" ? "what you changed" : "what you found"}` };
  return { line: `${cmd} ${m[1]}: ${m[2].replace(/\s+/g, " ").trim()}` };
}

const DAYS = 14, MIN_FEEDBACK = 2, DAY_MS = 864e5;
const fmtDay = (ms) => new Date(ms).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
export const CHECKIN_KEYBOARD = { inline_keyboard: [[
  { text: "✅ Yes, all installed", callback_data: "ci:yes" },
  { text: "I removed one", callback_data: "ci:no" }]] };
export const LASTCALL_KEYBOARD = { inline_keyboard: [[
  { text: "📦 Add my app", callback_data: "lc:add" },
  { text: "Free my place", callback_data: "lc:leave" }]] };

// /status for a circle member, from circles/<id>.json (apps, start_date, progress written by circle/auto.py).
export function circleStatus(tg, id, circle, site, now = Date.now(), bot = "") {
  const page = `${site}circles/${id}.html`;
  const apps = circle.apps || {};
  const own = Object.values(apps).some((a) => a.owner === tg);
  const ownLine = own ? "" : "\n\nYour app isn't registered yet: /app your.package.name App Name";
  if (circle.status === "done")
    return `Circle ${id} finished its 14 days. Apply for production access in Play Console, and stay in the Google Group until you get it.\n\nLive page: ${page}`;
  if (circle.status !== "running" || !circle.start_date) {
    const need = circle.start_apps || 13, n = Object.keys(apps).length;
    const invite = bot ? `\n\nKnow developers who need testers? Send them t.me/${bot} — every new app brings the start closer.` : "";
    return `Circle ${id} is open: ${(circle.members || []).length} developers joined, ${n} of ${need} apps posted. The 14 days start automatically at ${need} apps — then every app has 12 testers. Meanwhile, opt in to the apps already listed and start testing.${ownLine}${invite}\n\nLive page: ${page}`;
  }
  const start = Date.parse(circle.start_date + "T00:00:00Z");
  const today = Date.parse(new Date(now).toISOString().slice(0, 10) + "T00:00:00Z");
  const day = Math.min(DAYS, Math.max(1, Math.floor((today - start) / DAY_MS) + 1));
  const left = DAYS - day, last = fmtDay(start + (DAYS - 1) * DAY_MS);
  const others = Object.entries(apps).filter(([, a]) => a.owner !== tg);
  const p = (circle.progress || {})[tg] || { short: others.map(([pkg]) => pkg), installed: null };
  const short = others.filter(([pkg]) => p.short.includes(pkg));
  const name = (pkg) => apps[pkg]?.name || pkg;
  const fb = short.length
    ? `Feedback: ${others.length - short.length} of ${others.length} apps have ${MIN_FEEDBACK}+ reports from you. Still short: ${short.map(([pkg]) => name(pkg)).join(", ")}.`
    : `Feedback: done — all ${others.length} apps have ${MIN_FEEDBACK}+ reports from you.`;
  const ci = p.installed;
  const inst = !ci ? "Apps installed: not confirmed yet — send /installed when they all are."
    : ci.ok ? `Apps installed: ✓ confirmed ${fmtDay(Date.parse(ci.date + "T00:00:00Z"))}.`
    : "Apps installed: ✗ you said you removed one. Reinstall it from the live page, then send /installed.";
  return `Circle ${id} · day ${day} of ${DAYS} · ${left ? `${left} day${left === 1 ? "" : "s"} left (last day ${last})` : "last day today"}

Keep all ${others.length} apps installed and stay in the Google Group until then.

${fb}
${inst}${ownLine}

Live page: ${page}`;
}

// ---------- circle board ----------

const bar = (n, total) => "▓".repeat(Math.max(0, Math.min(n, total))) + "░".repeat(Math.max(0, total - n));

// Members are shown by their app (the name they signed up with), never by account.
export function memberName(m, apps = {}) {
  const own = Object.values(apps).find((a) => a.owner === m.github);
  return own?.name || m.label || "A member";
}

// Who the circle is waiting for: members without an app before the start, members short of feedback after.
export function nudgeTargets(circle, self) {
  const apps = circle.apps || {};
  const owners = new Set(Object.values(apps).map((a) => a.owner));
  const running = circle.status === "running";
  return (circle.members || []).map((m) => m.github).filter((u) => u !== self && u.startsWith("tg_"))
    .filter((u) => (running ? ((circle.progress || {})[u]?.short || []).length > 0 : !owners.has(u)));
}

export function circleBoard(tg, id, circle, site, bot = "", chat = "", canNudge = true) {
  const apps = circle.apps || {}, n = Object.keys(apps).length, need = circle.start_apps || 13;
  const members = circle.members || [], running = circle.status === "running";
  const owners = new Set(Object.values(apps).map((a) => a.owner));
  const others = (u) => Object.values(apps).filter((a) => a.owner !== u).length;
  const line = (m) => {
    const me = m.github === tg ? " (you)" : "";
    if (!running) return `${owners.has(m.github) ? "✅" : "⏳"} ${memberName(m, apps)}${me}${owners.has(m.github) ? "" : " — no app yet"}`;
    const short = ((circle.progress || {})[m.github]?.short || []).length, total = others(m.github);
    return `${short ? "💬" : "✅"} ${memberName(m, apps)}${me} — feedback on ${total - short} of ${total} apps`;
  };
  const missing = members.filter((m) => !owners.has(m.github)).length;
  const more = Math.max(0, need - n);
  const head = running
    ? `👥 Circle ${id} · testing in progress`
    : `👥 Circle ${id} · waiting to start\nApps: ${bar(n, need)} ${n} of ${need}`;
  const waiting = running ? "" : !more ? "" :
    `\n\nWaiting for: ${missing ? `${missing} member${missing === 1 ? "" : "s"} to post their app` : ""}` +
    `${missing && more > missing ? ", then " : ""}${more > missing ? `${more - missing} more developer${more - missing === 1 ? "" : "s"} to join` : ""}.` +
    (more > missing && bot ? ` Know someone? Send them t.me/${bot}` : "");
  const targets = canNudge ? nudgeTargets(circle, tg).length : 0;
  const nudge = targets ? `\n\n👋 Tap «Nudge» to remind ${targets === 1 ? "the member" : `the ${targets} members`} ${running ? "who still owe feedback" : "without an app"} — the bot messages them for you.` : "";
  return `${head}\n\n${members.map(line).join("\n")}${waiting}${nudge}${chat ? `\n\n💬 Circle chat: ${chat}` : ""}\n\nLive page: ${site}circles/${id}.html`;
}

// ---------- I/O helpers ----------

async function tg(env, method, payload) {
  const r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
  });
  return r.json();
}

const say = (env, chat, text, extra = {}) => tg(env, "sendMessage", { chat_id: chat, text, disable_web_page_preview: true, ...extra });

async function gh(env, path, init = {}) {
  const r = await fetch(`https://api.github.com/repos/${env.REPO}${path}`, {
    ...init,
    headers: { Authorization: `Bearer ${env.GITHUB_TOKEN}`, Accept: "application/vnd.github+json",
      "User-Agent": "circle-telegram-bridge", "Content-Type": "application/json", ...(init.headers || {}) },
  });
  if (!r.ok) throw new Error(`GitHub ${init.method || "GET"} ${path}: ${r.status}`);
  return r.status === 204 ? null : r.json();
}

async function repoJson(env, file) {
  const r = await gh(env, `/contents/${file}`, { headers: { Accept: "application/vnd.github.raw+json" } });
  return typeof r === "string" ? JSON.parse(r) : r;
}

async function getUser(env, chat) {
  const v = await env.USERS.get(`chat:${chat}`);
  return v ? JSON.parse(v) : null;
}

async function putUser(env, chat, user) {
  await env.USERS.put(`chat:${chat}`, JSON.stringify(user));
  await env.USERS.put(`tg:${user.tg}`, String(chat));
}

async function circleOf(env, user) {
  if (!user?.issue) return null;
  const issue = await gh(env, `/issues/${user.issue}`);
  const label = (issue.labels || []).map((l) => (typeof l === "string" ? l : l.name || ""))
    .find((n) => n.startsWith("cohort-"));
  if (!label) return { issue };
  const id = label.slice("cohort-".length);
  return { issue, id, circle: await repoJson(env, `circles/${id}.json`) };
}

// ---------- buttons ----------

// Reply-keyboard labels → the command they run. Commands that need text start a guided step.
export const B = {
  join: "✋ Join the waitlist", how: "❓ How it works",
  status: "📋 My status", installed: "📲 All apps installed",
  feedback: "💬 Send feedback", fixed: "🛠 I fixed something",
  app: "📦 Register my app", help: "❓ Help", circle: "👥 Circle",
};
const LABEL_CMD = { [B.join]: "join", [B.how]: "start", [B.status]: "status", [B.installed]: "installed",
  [B.feedback]: "feedback", [B.fixed]: "fixed", [B.app]: "app", [B.help]: "help", [B.circle]: "circle" };

export function menu(user) {
  const rows = user?.issue
    ? [[B.circle, B.status], [B.feedback, B.installed], [B.app, B.fixed], [B.help]]
    : [[B.join, B.how]];
  return { keyboard: rows.map((r) => r.map((text) => ({ text }))), resize_keyboard: true, is_persistent: true };
}

const pickApps = (apps, prefix) => ({ inline_keyboard: apps.map(([pkg, a]) => [{ text: a.name || pkg, callback_data: `${prefix}:${pkg}`.slice(0, 64) }]) });
const getAwait = async (env, chat) => JSON.parse((await env.USERS.get(`await:${chat}`)) || "null");
const setAwait = (env, chat, v) => env.USERS.put(`await:${chat}`, JSON.stringify(v), { expirationTtl: 3600 });
const clearAwait = (env, chat) => env.USERS.put(`await:${chat}`, "null", { expirationTtl: 60 });

const ASK = {
  join: "Send your app's package name and name in one message, e.g.\ncom.example.habits Habit Hero\n\nA Google Play link to the app works too.",
  joinPkg: (site) => `I also need the package name, e.g. com.example.habits. In Play Console it's under your app's name.\n\nNo closed testing track yet? Set it up first, then come back: ${site}guides/set-up-closed-testing.html`,
  app: "Send your package name and app name in one message, e.g.\ncom.example.habits Habit Hero",
  feedback: (name) => `What did you find in ${name}? Send it as one message: a bug, something confusing, or what you liked.`,
  fixed: (name) => `What did you change in ${name}? Send it as one message.`,
};

// ---------- handlers ----------

// In a group people talk to each other: the bot stays silent unless one of its own commands is used.
// As an admin it receives every message, so anything else must be ignored here.
export async function handleGroupMessage(env, msg) {
  const chat = msg.chat.id;
  const to = /^\/[a-z]+@(\w+)/i.exec(msg.text || "")?.[1];
  if (to && to.toLowerCase() !== (env.BOT_USERNAME || "").toLowerCase()) return;
  const cmd = parseCommand(msg.text)?.cmd;
  if (!COMMANDS.some((c) => c.command === cmd)) return;
  if (cmd === "circle") {
    // The group's title names its circle ("12 Testers · Circle c001"), so the board works for anyone in it.
    const id = /\bc\d{3,}\b/i.exec(msg.chat.title || "")?.[0].toLowerCase();
    const circle = id && await repoJson(env, `circles/${id}.json`).catch(() => null);
    const info = circle ? { id, circle } : await circleOf(env, msg.from ? await getUser(env, msg.from.id) : null);
    if (info?.id) return say(env, chat, circleBoard("", info.id, info.circle, env.SITE, env.BOT_USERNAME, "", false));
  }
  return say(env, chat, `That works in our private chat: t.me/${env.BOT_USERNAME}`);
}

export async function handleMessage(env, msg) {
  const chat = msg.chat.id;
  if (msg.chat.type !== "private") return handleGroupMessage(env, msg);
  let user = await getUser(env, chat);
  const out = (text, extra = {}) => say(env, chat, text, { reply_markup: menu(user), ...extra });

  const text = (msg.text || "").trim();
  let c = LABEL_CMD[text] ? { cmd: LABEL_CMD[text], arg: "" } : parseCommand(text);
  const pending = await getAwait(env, chat);
  if (pending) await clearAwait(env, chat);
  if (!c && pending) c = { cmd: pending.cmd, arg: pending.pkg ? `${pending.pkg}: ${text}` : text, guided: true };
  if (!c || c.cmd === "start" || c.cmd === "help")
    return out(c?.cmd === "help" ? HELP : intro(env));

  if (c.cmd === "join") {
    if (user?.issue) {
      const st = await gh(env, `/issues/${user.issue}`);
      if (st.state === "open") return out("You're already on the list. /status shows where you are.");
    }
    if (!c.arg) { await setAwait(env, chat, { cmd: "join" }); return out(ASK.join); }
    // The app comes with the sign-up: people who meant to add it later never did.
    const s = splitApp(c.arg), name = (c.guided && pending.name) || s.name;
    if (!s.pkg) { await setAwait(env, chat, { cmd: "join", name }); return out(ASK.joinPkg(env.SITE)); }
    user = { tg: user?.tg || newTgId(), issue: null };
    const issue = await gh(env, "/issues", { method: "POST", body: JSON.stringify({
      title: "Join the testing circle",
      labels: ["circle-waitlist"],
      body: signupBody(user.tg, name || s.pkg, s.pkg),
    }) });
    user.issue = issue.number;
    await putUser(env, chat, user);
    return out(`✅ You're on the waitlist with ${name || s.pkg} (${s.pkg}). I'll message you here as soon as you're in a circle.\n\nWrong package? Send /app the.right.package App Name`);
  }

  if (!user?.issue) return out("You're not on the waitlist yet. Tap «Join the waitlist» below.");

  if (c.cmd === "leave") {
    const info = await circleOf(env, user);
    if (info?.id) {
      const own = Object.values(info.circle.apps || {}).some((a) => a.owner === user.tg);
      if (info.circle.status !== "forming" || own) return out(`You're already in circle ${info.id}. Please stay until the 14 days end — others count on you.`);
      await gh(env, `/issues/${info.circle.tracking_issue}/comments`, { method: "POST",
        body: JSON.stringify({ body: `leave\n\n<!-- tg:${user.tg} -->` }) });
      return out(`Thanks for telling us. I'm freeing your place in circle ${info.id}; you'll get a message in a minute. Come back any time your app is ready.`);
    }
    await gh(env, `/issues/${user.issue}`, { method: "PATCH", body: JSON.stringify({ state: "closed" }) });
    user = { ...user, issue: null };
    await putUser(env, chat, user);
    return out("Done — you left the waitlist. Tap «Join the waitlist» any time to come back.");
  }

  if (c.cmd === "status") {
    const info = await circleOf(env, user);
    if (info?.id) return out(circleStatus(user.tg, info.id, info.circle, env.SITE, Date.now(), env.BOT_USERNAME));
    if (info?.issue?.state !== "open") return out("You're not on the waitlist. Tap «Join the waitlist» to sign up.");
    const s = await repoJson(env, "circles/status.json").catch(() => null);
    const next = s?.open ? ` You'll be added to circle ${s.open.id} within minutes.` : s ? ` A circle opens as soon as ${s.open_at || 4} developers are waiting (now ${s.waiting}).` : "";
    return out(`You're on the waitlist.${next} I'll message you here.${env.BOT_USERNAME ? `\n\nKnow developers who need testers? Send them t.me/${env.BOT_USERNAME}` : ""}`);
  }

  if (c.cmd === "circle") {
    const info = await circleOf(env, user);
    if (!info?.id) return out("You're not in a circle yet — /status shows your place in line.");
    const board = circleBoard(user.tg, info.id, info.circle, env.SITE, env.BOT_USERNAME, info.circle.chat || "");
    const n = info.circle.status === "done" ? 0 : nudgeTargets(info.circle, user.tg).length;
    return say(env, chat, board, n ? { reply_markup: { inline_keyboard: [[{ text: `👋 Nudge ${n}`, callback_data: "nd:all" }]] } } : { reply_markup: menu(user) });
  }

  if (c.cmd === "installed") return checkin(env, chat, user, !/^(no|removed)\b/i.test(c.arg));

  if (["app", "feedback", "fixed"].includes(c.cmd)) {
    const info = await circleOf(env, user);
    if (!info?.id && info?.issue?.state !== "open") return out("You're not on the waitlist. Tap «Join the waitlist» to sign up.", { reply_markup: menu(null) });
    if (!info.id && c.cmd === "app") {  // still waiting: correct the app in the sign-up itself
      if (!c.arg) return guide(env, chat, user, "app", info, out);
      const s = splitApp(c.arg);
      if (!s.pkg) return out(`That doesn't look like a package name. ${ASK.app}`);
      await gh(env, `/issues/${user.issue}`, { method: "PATCH", body: JSON.stringify({ body: signupBody(user.tg, s.name || s.pkg, s.pkg) }) });
      return out(`✓ Saved: ${s.name || s.pkg} (${s.pkg}). It joins the circle together with you.`);
    }
    if (!info.id) return out("You're not in a circle yet — I'll message you when it starts.");
    if (info.circle.status === "done") return out(`Circle ${info.id} has finished.`);
    if (!c.arg) return guide(env, chat, user, c.cmd, info, out);
    const r = circleLine(c.cmd, c.arg);
    if (r.error) return out(c.guided && c.cmd === "app" ? `That doesn't look like a package name. ${ASK.app}` : r.error);
    await gh(env, `/issues/${info.circle.tracking_issue}/comments`, { method: "POST",
      body: JSON.stringify({ body: `${r.line}\n\n<!-- tg:${user.tg} -->` }) });
    const invite = c.cmd === "app" && info.circle.status === "forming" && env.BOT_USERNAME
      ? `\n\nThe 14 days start once ${info.circle.start_apps || 13} apps are in. Know developers who need testers? Send them t.me/${env.BOT_USERNAME}`
      : "";
    return out(`✓ Posted to circle ${info.id}. Live page: ${env.SITE}circles/${info.id}.html${invite}`);
  }

  return out(HELP);
}

// A button (or a bare /app, /feedback, /fixed) starts a step: pick the app, then send one message.
async function guide(env, chat, user, cmd, info, out) {
  const apps = Object.entries(info.circle?.apps || {});
  if (cmd === "app") { await setAwait(env, chat, { cmd: "app" }); return out(ASK.app); }
  const list = cmd === "feedback" ? apps.filter(([, a]) => a.owner !== user.tg) : apps.filter(([, a]) => a.owner === user.tg);
  if (!list.length) return out(cmd === "feedback" ? "No other apps are registered in your circle yet." : "Register your app first: tap «Register my app».");
  if (list.length === 1) {
    await setAwait(env, chat, { cmd, pkg: list[0][0] });
    return out(ASK[cmd](list[0][1].name || list[0][0]));
  }
  return say(env, chat, cmd === "feedback" ? "Which app?" : "Which of your apps?", { reply_markup: pickApps(list, cmd === "feedback" ? "fb" : "fx") });
}

// "Are all apps still installed?" — from /installed or the check-in buttons; recorded in the circle issue.
async function checkin(env, chat, user, ok) {
  const info = user?.issue ? await circleOf(env, user) : null;
  if (!info?.id || info.circle.status !== "running") return say(env, chat, "There's nothing to confirm right now — check-ins happen while your circle's 14 days run.");
  await gh(env, `/issues/${info.circle.tracking_issue}/comments`, { method: "POST",
    body: JSON.stringify({ body: `installed: ${ok ? "yes" : "no"}\n\n<!-- tg:${user.tg} -->` }) });
  const page = `${env.SITE}circles/${info.id}.html`;
  return say(env, chat, ok
    ? `✓ Noted, thanks. Keep them installed until day 14. «My status» shows how many days are left.`
    : `Noted. Please reinstall it today: open its Opt in link on ${page}, install it from Play, then tap «All apps installed».`);
}

// "You're the one we're waiting for": one message per member per day, whoever taps.
export async function nudge(env, chat, user) {
  const info = user?.issue ? await circleOf(env, user) : null;
  if (!info?.id || info.circle.status === "done") return say(env, chat, "There's nobody to nudge right now.");
  const circle = info.circle, apps = circle.apps || {};
  const me = (circle.members || []).find((m) => m.github === user.tg);
  if (!me) return say(env, chat, "Only members of the circle can nudge.");
  const from = memberName(me, apps), running = circle.status === "running";
  const n = Object.keys(apps).length, need = circle.start_apps || 13;
  let sent = 0, skipped = 0;
  for (const t of nudgeTargets(circle, user.tg)) {
    const to = await env.USERS.get(`tg:${t}`);
    if (!to || (await env.USERS.get(`nudge:${t}`))) { skipped++; continue; }
    const short = ((circle.progress || {})[t]?.short || []).map((p) => apps[p]?.name || p);
    await say(env, to, running
      ? `👋 ${from}'s developer reminds you: ${short.join(", ")} still ${short.length === 1 ? "needs" : "need"} your feedback in circle ${info.id}. Tap «💬 Send feedback».`
      : `👋 ${from}'s developer is waiting for your app in circle ${info.id} (${n} of ${need} apps so far). The 14 days start only when ${need} apps are in.\n\nTap «📦 Register my app» and send your package name. Not ready yet? Post it as soon as your closed track exists.`);
    await env.USERS.put(`nudge:${t}`, "1", { expirationTtl: 86400 });
    sent++;
  }
  return say(env, chat, sent
    ? `✓ Nudged ${sent} member${sent === 1 ? "" : "s"}.${skipped ? ` ${skipped} already got a nudge today.` : ""}`
    : "Everyone was already nudged today — try again tomorrow.");
}

export async function handleCallback(env, q) {
  await tg(env, "answerCallbackQuery", { callback_query_id: q.id });
  const chat = q.message?.chat?.id;
  const m = /^(ci|fb|fx|nd|lc):(.+)$/.exec(q.data || "");
  if (!chat || !m) return;
  await tg(env, "editMessageReplyMarkup", { chat_id: chat, message_id: q.message.message_id, reply_markup: { inline_keyboard: [] } });
  const user = await getUser(env, chat);
  if (m[1] === "lc") return handleMessage(env, { chat: { id: chat, type: "private" }, text: m[2] === "leave" ? "/leave" : "/app" });
  if (m[1] === "nd") return nudge(env, chat, user);
  if (m[1] === "ci") return checkin(env, chat, user, m[2] === "yes");
  const cmd = m[1] === "fb" ? "feedback" : "fixed";
  const info = user?.issue ? await circleOf(env, user) : null;
  const name = info?.circle?.apps?.[m[2]]?.name || m[2];
  await setAwait(env, chat, { cmd, pkg: m[2] });
  return say(env, chat, ASK[cmd](name));
}

// The circle chat's invite link asks for approval; the bot (an admin there) lets in members of an
// active circle and turns away everyone else, so the link can be public.
export async function handleJoinRequest(env, r) {
  const user = await getUser(env, r.from.id);  // private chat id == user id
  const info = user?.issue ? await circleOf(env, user).catch(() => null) : null;
  const ok = !!(info?.id && info.circle.status !== "done");
  await tg(env, ok ? "approveChatJoinRequest" : "declineChatJoinRequest", { chat_id: r.chat.id, user_id: r.from.id });
  await say(env, r.user_chat_id || r.from.id, ok
    ? `✓ You're in the chat of circle ${info.id}. Say hi, and tell the others which app is yours.`
    : `This chat is for members of a testing circle. Join one here: tap «${B.join}».`);
}

export const COMMANDS = [
  { command: "join", description: "Join: /join package.name App Name" },
  { command: "circle", description: "Who's in your circle and whose app we're waiting for" },
  { command: "status", description: "Your place, or your circle's days left" },
  { command: "app", description: "Register your app: /app package.name App Name" },
  { command: "feedback", description: "Feedback: /feedback package.name: text" },
  { command: "fixed", description: "Your fix: /fixed package.name: what changed" },
  { command: "installed", description: "All circle apps are still on my phone" },
  { command: "leave", description: "Give up your place" }];
const SETUP_VERSION = "4";

// Bring the webhook (button taps need callback_query) and the command menu up to date once per
// SETUP_VERSION, with the bot's own token, so a redeploy is enough — no manual Telegram API calls.
export async function ensureSetup(env, origin) {
  if ((await env.USERS.get("setup:version")) === SETUP_VERSION) return;
  await tg(env, "setWebhook", { url: `${origin}/telegram`, secret_token: env.WEBHOOK_SECRET,
    allowed_updates: ["message", "callback_query", "chat_join_request"] });
  await tg(env, "setMyCommands", { commands: COMMANDS });
  await tg(env, "setMyCommands", { commands: COMMANDS.filter((c) => c.command === "circle"), scope: { type: "all_group_chats" } });
  await env.USERS.put("setup:version", SETUP_VERSION);
}

export async function handleNotify(env, body) {
  const chat = await env.USERS.get(`tg:${body.to}`);
  if (!chat) return false;
  if (body.buttons === "checkin") await say(env, chat, plain(body.text), { reply_markup: CHECKIN_KEYBOARD });
  else if (body.buttons === "lastcall") await say(env, chat, plain(body.text), { reply_markup: LASTCALL_KEYBOARD });
  else if (body.buttons === "dropped") {
    // Back to the «Join» keyboard, unless they have already signed up again.
    let user = await getUser(env, chat);
    if (user && user.issue === body.issue) { user = { ...user, issue: null }; await putUser(env, chat, user); }
    await say(env, chat, plain(body.text), { reply_markup: menu(user) });
  }
  else await say(env, chat, `${plain(body.text)}\n\n—\nIn Telegram, use the buttons below (or /app, /feedback, /fixed) instead of posting on GitHub.`);
  return true;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "POST") return new Response("ok");
    if (url.pathname === "/telegram") {
      if (request.headers.get("X-Telegram-Bot-Api-Secret-Token") !== env.WEBHOOK_SECRET) return new Response("forbidden", { status: 403 });
      const update = await request.json();
      await ensureSetup(env, url.origin).catch((e) => console.error("setup", e));
      if (update.callback_query) {
        try { await handleCallback(env, update.callback_query); }
        catch (e) { console.error(e); const c = update.callback_query.message?.chat?.id; if (c) await say(env, c, "Something went wrong on my side — please send /installed instead."); }
        return new Response("ok");
      }
      if (update.chat_join_request) {
        try { await handleJoinRequest(env, update.chat_join_request); } catch (e) { console.error(e); }
        return new Response("ok");
      }
      const msg = update.message;
      if (msg?.text) {
        try { await handleMessage(env, msg); }
        catch (e) { console.error(e); await say(env, msg.chat.id, "Something went wrong on my side — please try again in a minute."); }
      }
      return new Response("ok");
    }
    if (url.pathname === "/notify") {
      if (request.headers.get("Authorization") !== `Bearer ${env.NOTIFY_SECRET}`) return new Response("forbidden", { status: 403 });
      await ensureSetup(env, url.origin).catch((e) => console.error("setup", e));
      const ok = await handleNotify(env, await request.json());
      return new Response(ok ? "sent" : "unknown member", { status: ok ? 200 : 404 });
    }
    return new Response("not found", { status: 404 });
  },
};
