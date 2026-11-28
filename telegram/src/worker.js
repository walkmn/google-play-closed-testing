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

export const HELP = `Commands:
/join Your app name — get on the waitlist
/status — your place or your circle
/leave — leave the waitlist

Inside a circle:
/app your.package.name App Name — register your app (once)
/feedback other.package.name: what you found
/fixed your.package.name: what you changed
/installed — all the circle's apps are still on my phone`;

export function intro(env) {
  return `👋 Free testers for Google Play closed testing.

About 15 indie developers test each other's apps for 14 days and send real feedback. Everything is automatic — this bot tells you when your circle starts and what to do.

Fair play: for 14 days you keep the other members' apps installed, really use them, and send at least 2 pieces of feedback per app. No payments, no fake installs.

How it works: ${env.SITE}circle.html

To join, send:
/join Your app name — a few words about it

${HELP}`;
}

// GitHub markdown → readable plain text for Telegram.
export function plain(md) {
  return md
    .replace(/<!--[\s\S]*?-->/g, "")
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/\*\*(.+?)\*\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/Just close this issue\./g, "Send /leave.")
    .replace(/Reply in this issue with one line:\s*\n\s*app: your\.package\.name Your App Name/g,
      "Send me: /app your.package.name Your App Name")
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

// Turn /app, /feedback, /fixed into the exact line circle/auto.py parses, or return an error hint.
export function circleLine(cmd, arg) {
  if (cmd === "app") {
    const m = RE_APP.exec(arg);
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

// /status for a circle member, from circles/<id>.json (apps, start_date, progress written by circle/auto.py).
export function circleStatus(tg, id, circle, site, now = Date.now()) {
  const page = `${site}circles/${id}.html`;
  const apps = circle.apps || {};
  const own = Object.values(apps).some((a) => a.owner === tg);
  const ownLine = own ? "" : "\n\nYour app isn't registered yet: /app your.package.name App Name";
  if (circle.status === "done")
    return `Circle ${id} finished its 14 days. Apply for production access in Play Console, and stay in the Google Group until you get it.\n\nLive page: ${page}`;
  if (circle.status !== "running" || !circle.start_date)
    return `Circle ${id} is getting ready: ${Object.keys(apps).length} of ${(circle.members || []).length} apps posted. Day 1 starts when everyone has posted their app — I'll message you.${ownLine}\n\nLive page: ${page}`;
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

// ---------- handlers ----------

export async function handleMessage(env, msg) {
  const chat = msg.chat.id;
  if (msg.chat.type !== "private") return say(env, chat, "Please message me in a private chat.");
  const c = parseCommand(msg.text);
  if (!c || c.cmd === "start" || c.cmd === "help") return say(env, chat, c?.cmd === "help" ? HELP : intro(env));
  let user = await getUser(env, chat);

  if (c.cmd === "join") {
    if (user?.issue) {
      const st = await gh(env, `/issues/${user.issue}`);
      if (st.state === "open") return say(env, chat, "You're already on the list. /status shows where you are.");
    }
    if (!c.arg) return say(env, chat, "Send it with your app, e.g.\n/join Habit Hero — habit tracker with streaks");
    user = { tg: user?.tg || newTgId(), issue: null };
    const app = c.arg.replace(/[<>]/g, "").slice(0, 200);
    const issue = await gh(env, "/issues", { method: "POST", body: JSON.stringify({
      title: "Join the testing circle",
      labels: ["circle-waitlist"],
      body: `### Your app\n\n${app}\n\n### Fair play\n\n- [X] Agreed in Telegram (member ${user.tg})\n\n<!-- tg:${user.tg} -->`,
    }) });
    user.issue = issue.number;
    await putUser(env, chat, user);
    return say(env, chat, `✅ You're on the waitlist as ${user.tg}. The bot will message you here with your place in line and when your circle starts.`);
  }

  if (!user?.issue) return say(env, chat, "You're not on the waitlist yet. Send /join Your app name");

  if (c.cmd === "leave") {
    const info = await circleOf(env, user);
    if (info?.id) return say(env, chat, `You're already in circle ${info.id}. Please stay until the 14 days end — others count on you.`);
    await gh(env, `/issues/${user.issue}`, { method: "PATCH", body: JSON.stringify({ state: "closed" }) });
    await putUser(env, chat, { ...user, issue: null });
    return say(env, chat, "Done — you left the waitlist. /join any time to come back.");
  }

  if (c.cmd === "status") {
    const info = await circleOf(env, user);
    if (info?.id) return say(env, chat, circleStatus(user.tg, info.id, info.circle, env.SITE));
    if (info?.issue?.state !== "open") return say(env, chat, "You're not on the waitlist. /join to sign up.");
    const s = await repoJson(env, "circles/status.json").catch(() => null);
    return say(env, chat, `You're on the waitlist.${s ? ` ${s.waiting} of ${s.size} developers are waiting.` : ""} I'll message you when your circle starts.`);
  }

  if (c.cmd === "installed") return checkin(env, chat, user, !/^(no|removed)\b/i.test(c.arg));

  if (["app", "feedback", "fixed"].includes(c.cmd)) {
    const r = circleLine(c.cmd, c.arg);
    if (r.error) return say(env, chat, r.error);
    const info = await circleOf(env, user);
    if (!info?.id) return say(env, chat, "You're not in a circle yet — I'll message you when it starts.");
    if (info.circle.status === "done") return say(env, chat, `Circle ${info.id} has finished.`);
    await gh(env, `/issues/${info.circle.tracking_issue}/comments`, { method: "POST",
      body: JSON.stringify({ body: `${r.line}\n\n<!-- tg:${user.tg} -->` }) });
    return say(env, chat, `✓ Posted to circle ${info.id}. Live page: ${env.SITE}circles/${info.id}.html`);
  }

  return say(env, chat, HELP);
}

// "Are all apps still installed?" — from /installed or the check-in buttons; recorded in the circle issue.
async function checkin(env, chat, user, ok) {
  const info = user?.issue ? await circleOf(env, user) : null;
  if (!info?.id || info.circle.status !== "running") return say(env, chat, "There's nothing to confirm right now — check-ins happen while your circle's 14 days run.");
  await gh(env, `/issues/${info.circle.tracking_issue}/comments`, { method: "POST",
    body: JSON.stringify({ body: `installed: ${ok ? "yes" : "no"}\n\n<!-- tg:${user.tg} -->` }) });
  const page = `${env.SITE}circles/${info.id}.html`;
  return say(env, chat, ok
    ? `✓ Noted, thanks. Keep them installed until day 14. /status shows how many days are left.`
    : `Noted. Please reinstall it today: open its Opt in link on ${page}, install it from Play, then send /installed. The test only counts while testers keep the apps.`);
}

export async function handleCallback(env, q) {
  await tg(env, "answerCallbackQuery", { callback_query_id: q.id });
  const chat = q.message?.chat?.id;
  if (!chat || !/^ci:(yes|no)$/.test(q.data || "")) return;
  await tg(env, "editMessageReplyMarkup", { chat_id: chat, message_id: q.message.message_id, reply_markup: { inline_keyboard: [] } });
  return checkin(env, chat, await getUser(env, chat), q.data === "ci:yes");
}

export const COMMANDS = [
  { command: "join", description: "Join the waitlist: /join Your app name" },
  { command: "status", description: "Your place, or your circle's days left" },
  { command: "app", description: "Register your app: /app package.name App Name" },
  { command: "feedback", description: "Feedback: /feedback package.name: text" },
  { command: "fixed", description: "Your fix: /fixed package.name: what changed" },
  { command: "installed", description: "All circle apps are still on my phone" },
  { command: "leave", description: "Leave the waitlist" }];
const SETUP_VERSION = "2";

// Bring the webhook (button taps need callback_query) and the command menu up to date once per
// SETUP_VERSION, with the bot's own token, so a redeploy is enough — no manual Telegram API calls.
export async function ensureSetup(env, origin) {
  if ((await env.USERS.get("setup:version")) === SETUP_VERSION) return;
  await tg(env, "setWebhook", { url: `${origin}/telegram`, secret_token: env.WEBHOOK_SECRET,
    allowed_updates: ["message", "callback_query"] });
  await tg(env, "setMyCommands", { commands: COMMANDS });
  await env.USERS.put("setup:version", SETUP_VERSION);
}

export async function handleNotify(env, body) {
  const chat = await env.USERS.get(`tg:${body.to}`);
  if (!chat) return false;
  if (body.buttons === "checkin") await say(env, chat, plain(body.text), { reply_markup: CHECKIN_KEYBOARD });
  else await say(env, chat, `${plain(body.text)}\n\n—\nIn Telegram use /app, /feedback and /fixed here instead of posting on GitHub.`);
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
