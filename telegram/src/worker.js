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
/fixed your.package.name: what you changed`;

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

// ---------- I/O helpers ----------

async function tg(env, method, payload) {
  const r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
  });
  return r.json();
}

const say = (env, chat, text) => tg(env, "sendMessage", { chat_id: chat, text, disable_web_page_preview: true });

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
    if (info?.id) return say(env, chat, `You're in circle ${info.id}. Live page: ${env.SITE}circles/${info.id}.html`);
    if (info?.issue?.state !== "open") return say(env, chat, "You're not on the waitlist. /join to sign up.");
    const s = await repoJson(env, "circles/status.json").catch(() => null);
    return say(env, chat, `You're on the waitlist.${s ? ` ${s.waiting} of ${s.size} developers are waiting.` : ""} I'll message you when your circle starts.`);
  }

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

export async function handleNotify(env, body) {
  const chat = await env.USERS.get(`tg:${body.to}`);
  if (!chat) return false;
  await say(env, chat, `${plain(body.text)}\n\n—\nIn Telegram use /app, /feedback and /fixed here instead of posting on GitHub.`);
  return true;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "POST") return new Response("ok");
    if (url.pathname === "/telegram") {
      if (request.headers.get("X-Telegram-Bot-Api-Secret-Token") !== env.WEBHOOK_SECRET) return new Response("forbidden", { status: 403 });
      const update = await request.json();
      const msg = update.message;
      if (msg?.text) {
        try { await handleMessage(env, msg); }
        catch (e) { console.error(e); await say(env, msg.chat.id, "Something went wrong on my side — please try again in a minute."); }
      }
      return new Response("ok");
    }
    if (url.pathname === "/notify") {
      if (request.headers.get("Authorization") !== `Bearer ${env.NOTIFY_SECRET}`) return new Response("forbidden", { status: 403 });
      const ok = await handleNotify(env, await request.json());
      return new Response(ok ? "sent" : "unknown member", { status: ok ? 200 : 404 });
    }
    return new Response("not found", { status: 404 });
  },
};
