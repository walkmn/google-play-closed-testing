// Run: node --test telegram/test/worker.test.mjs
import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import worker, { B, circleBoard, circleLine, circleStatus, nudgeTargets, parseCommand, plain, splitApp } from "../src/worker.js";

let calls, issues, files, kv, env;

function fakeKV() {
  const m = new Map();
  return { get: async (k) => (m.has(k) ? m.get(k) : null), put: async (k, v) => void m.set(k, v), m };
}

beforeEach(() => {
  calls = []; issues = {}; files = {}; kv = fakeKV();
  env = { BOT_TOKEN: "T", WEBHOOK_SECRET: "W", NOTIFY_SECRET: "N", GITHUB_TOKEN: "G",
    REPO: "o/r", SITE: "https://site/", USERS: kv };
  let next = 10;
  globalThis.fetch = async (url, init = {}) => {
    const body = init.body ? JSON.parse(init.body) : null;
    calls.push({ url: String(url), method: init.method || "GET", body });
    const json = (x) => ({ ok: true, status: 200, json: async () => x });
    if (String(url).startsWith("https://api.telegram.org/")) return json({ ok: true });
    const path = String(url).replace("https://api.github.com/repos/o/r", "");
    if (path === "/issues" && init.method === "POST") {
      const n = next++; issues[n] = { number: n, state: "open", labels: [], ...body }; return json(issues[n]);
    }
    let m;
    if ((m = /^\/issues\/(\d+)$/.exec(path))) {
      if (init.method === "PATCH") Object.assign(issues[m[1]], body);
      return json(issues[m[1]]);
    }
    if ((m = /^\/issues\/(\d+)\/comments$/.exec(path))) return json({ id: 1 });
    if ((m = /^\/contents\/(.+)$/.exec(path))) return json(files[m[1]]);
    throw new Error("unexpected " + path);
  };
});

const tgPost = (text, chat = 7, secret = "W") => worker.fetch(new Request("https://w/telegram", {
  method: "POST", headers: { "X-Telegram-Bot-Api-Secret-Token": secret },
  body: JSON.stringify({ message: { chat: { id: chat, type: "private" }, text } }) }), env);
const replies = () => calls.filter((c) => c.url.includes("sendMessage")).map((c) => c.body.text);

test("parsing helpers", () => {
  assert.deepEqual(parseCommand("/join@CircleBot My App"), { cmd: "join", arg: "My App" });
  assert.equal(parseCommand("hello"), null);
  assert.deepEqual(circleLine("app", "com.a.b Habit Hero"), { line: "app: com.a.b Habit Hero" });
  assert.ok(circleLine("app", "Habit Hero").error);
  assert.deepEqual(circleLine("feedback", "com.a.b: crash\non rotate"), { line: "feedback com.a.b: crash on rotate" });
  assert.ok(circleLine("fixed", "com.a.b crash").error);
  assert.equal(plain("# Title\n**bold** `code`\n<!-- tg:tg_1 -->"), "Title\nbold code");
  assert.equal(plain("Changed your mind? Just close this issue."), "Changed your mind? Send /leave.");
  assert.equal(plain("Welcome!\n\ntg_666be2161a @ann tg_0dfefdac25"), "Welcome!");
  assert.equal(plain("Waiting for: tg_666be2161a"), "Waiting for: tg_666be2161a");
  assert.match(plain("3. **Reply in this issue** with one line:\n   `app: your.package.name Your App Name`"), /Send me: \/app your.package.name/);
});

test("rejects webhook without the secret", async () => {
  const r = await tgPost("/start", 7, "wrong");
  assert.equal(r.status, 403);
  assert.equal(calls.length, 0);
});

test("/start explains, /join creates a marked waitlist issue once", async () => {
  await tgPost("/start");
  assert.match(replies()[0], /Free testers/);
  await tgPost("/join");
  assert.match(replies()[1], /package name and name/);
  await tgPost("/join com.a.b Habit Hero <b>x</b>");
  const created = calls.find((c) => c.url.endsWith("/issues") && c.method === "POST").body;
  assert.deepEqual(created.labels, ["circle-waitlist"]);
  const user = JSON.parse(kv.m.get("chat:7"));
  assert.match(user.tg, /^tg_[0-9a-f]{10}$/);
  assert.ok(created.body.includes(`<!-- tg:${user.tg} -->`));
  assert.ok(!created.body.includes("<b>"));
  assert.equal(kv.m.get(`tg:${user.tg}`), "7");
  await tgPost("/join Again");
  assert.match(replies().at(-1), /already on the list/);
  assert.equal(calls.filter((c) => c.url.endsWith("/issues") && c.method === "POST").length, 1);
});

test("circle commands post a marked comment to the tracking issue", async () => {
  await tgPost("/join com.a.b Habit Hero");
  const user = JSON.parse(kv.m.get("chat:7"));
  await tgPost("/app com.a.b Habit Hero");
  assert.match(replies().at(-1), /Saved: Habit Hero \(com\.a\.b\)/);
  assert.match(issues[user.issue].body, /### Package name\n\ncom\.a\.b\n/);
  await tgPost("/feedback com.x.y: crash");
  assert.match(replies().at(-1), /not in a circle yet/);
  issues[user.issue].labels = [{ name: "circle-waitlist" }, { name: "cohort-c001" }];
  files["circles/c001.json"] = { id: "c001", status: "running", tracking_issue: 50 };
  await tgPost("/feedback com.x.y crash");
  assert.match(replies().at(-1), /Use: \/feedback/);
  await tgPost("/feedback com.x.y: crash on rotate");
  const post = calls.find((c) => c.url.endsWith("/issues/50/comments"));
  assert.equal(post.body.body, `feedback com.x.y: crash on rotate\n\n<!-- tg:${user.tg} -->`);
  assert.match(replies().at(-1), /Posted to circle c001/);
  await tgPost("/leave");
  assert.match(replies().at(-1), /stay until the 14 days end/);
});

test("/leave closes the waitlist issue", async () => {
  await tgPost("/join com.a.b Habit Hero");
  const { issue } = JSON.parse(kv.m.get("chat:7"));
  await tgPost("/leave");
  assert.equal(issues[issue].state, "closed");
});

test("/notify forwards plain text to the member and needs the secret", async () => {
  await tgPost("/join com.a.b Habit Hero");
  const { tg } = JSON.parse(kv.m.get("chat:7"));
  const send = (auth, to) => worker.fetch(new Request("https://w/notify", { method: "POST",
    headers: { Authorization: auth }, body: JSON.stringify({ to, text: "# Testing circle c001\n**Do this now**" }) }), env);
  assert.equal((await send("Bearer bad", tg)).status, 403);
  assert.equal((await send("Bearer N", "tg_unknown")).status, 404);
  assert.equal((await send("Bearer N", tg)).status, 200);
  assert.match(replies().at(-1), /^Testing circle c001\nDo this now/);
  assert.match(replies().at(-1), /use the buttons below/);
});

const DAYMS = 864e5;
const runningCircle = (tg) => ({ id: "c001", status: "running", tracking_issue: 50, start_date: "2026-12-02",
  members: [{ github: tg }, { github: "ann" }, { github: "bob" }],
  apps: { "com.me.app": { owner: tg, name: "Mine" }, "com.ann.a": { owner: "ann", name: "Ann App" }, "com.bob.b": { owner: "bob", name: "Bob App" } },
  progress: { [tg]: { short: ["com.bob.b"], installed: null } } });

test("circleStatus: day count, days left, short apps, check-in state", () => {
  const c = runningCircle("tg_1");
  const day6 = Date.parse("2026-12-07T15:00:00Z");
  let t = circleStatus("tg_1", "c001", c, "https://site/", day6);
  assert.match(t, /day 6 of 14 · 8 days left \(last day 15 Dec\)/);
  assert.match(t, /Keep all 2 apps installed/);
  assert.match(t, /1 of 2 apps have 2\+ reports from you\. Still short: Bob App\./);
  assert.match(t, /not confirmed yet/);
  assert.doesNotMatch(t, /isn't registered/);
  c.progress.tg_1 = { short: [], installed: { date: "2026-12-04", ok: true } };
  t = circleStatus("tg_1", "c001", c, "https://site/", day6 + 8 * DAYMS);
  assert.match(t, /last day today/);
  assert.match(t, /Feedback: done/);
  assert.match(t, /confirmed 4 Dec/);
  const open = circleStatus("tg_x", "c001", { ...c, status: "forming", start_date: null }, "https://site/", day6, "MyBot");
  assert.match(open, /is open: 3 developers joined, 3 of 13 apps posted/);
  assert.match(open, /Your app isn't registered/);
  assert.match(open, /t\.me\/MyBot/);
  assert.match(circleStatus("tg_1", "c001", { ...c, status: "done" }, "https://site/"), /finished its 14 days/);
});

test("check-in: notify adds buttons, a tap records installed: yes and removes them", async () => {
  await tgPost("/join com.a.b Habit Hero");
  const user = JSON.parse(kv.m.get("chat:7"));
  issues[user.issue].labels = [{ name: "cohort-c001" }];
  files["circles/c001.json"] = runningCircle(user.tg);
  await worker.fetch(new Request("https://w/notify", { method: "POST", headers: { Authorization: "Bearer N" },
    body: JSON.stringify({ to: user.tg, buttons: "checkin",
      text: "📲 **Day 7 of 14 check-in.** Are all apps installed?\n\nReply with `installed: yes` if they are, or `installed: no` if you removed one — then reinstall it from https://site/circles/c001.html. The test only counts." }) }), env);
  const sent = calls.filter((c) => c.url.includes("sendMessage")).at(-1).body;
  assert.equal(sent.reply_markup.inline_keyboard[0][0].callback_data, "ci:yes");
  assert.match(sent.text, /Tap a button below\. Removed one\? Reinstall it from https:\/\/site\/circles\/c001\.html first\./);
  assert.doesNotMatch(sent.text, /installed: yes/);
  await worker.fetch(new Request("https://w/telegram", { method: "POST", headers: { "X-Telegram-Bot-Api-Secret-Token": "W" },
    body: JSON.stringify({ callback_query: { id: "q1", data: "ci:yes", message: { message_id: 99, chat: { id: 7 } } } }) }), env);
  assert.ok(calls.some((c) => c.url.endsWith("answerCallbackQuery")));
  assert.ok(calls.some((c) => c.url.endsWith("editMessageReplyMarkup") && c.body.message_id === 99));
  const post = calls.filter((c) => c.url.endsWith("/issues/50/comments")).at(-1);
  assert.equal(post.body.body, `installed: yes\n\n<!-- tg:${user.tg} -->`);
  assert.match(replies().at(-1), /Noted, thanks/);
  await tgPost("/installed no");
  assert.match(calls.filter((c) => c.url.endsWith("/issues/50/comments")).at(-1).body.body, /^installed: no/);
});

test("webhook and command menu are upgraded once", async () => {
  await tgPost("/help"); await tgPost("/help");
  const hooks = calls.filter((c) => c.url.endsWith("setWebhook"));
  assert.equal(hooks.length, 1);
  assert.deepEqual(hooks[0].body.allowed_updates, ["message", "callback_query", "chat_join_request"]);
  assert.equal(hooks[0].body.url, "https://w/telegram");
  assert.ok(calls.find((c) => c.url.endsWith("setMyCommands")).body.commands.some((c) => c.command === "installed"));
});

const sent = () => calls.filter((c) => c.url.includes("sendMessage")).at(-1).body;
const comments50 = () => calls.filter((c) => c.url.endsWith("/issues/50/comments")).map((c) => c.body.body);

test("keyboard: join button before signing up, circle buttons after", async () => {
  await tgPost("/start");
  assert.deepEqual(sent().reply_markup.keyboard.flat().map((b) => b.text), [B.join, B.how]);
  await tgPost(B.join);
  assert.match(sent().text, /package name and name/);
  await tgPost("Habit Hero — habit tracker");
  assert.match(sent().text, /I also need the package name/);
  assert.ok(!calls.some((c) => c.url.endsWith("/issues") && c.method === "POST"));  // no sign-up without a package
  await tgPost("com.example.habits");
  assert.match(sent().text, /You're on the waitlist/);
  const created = calls.find((c) => c.url.endsWith("/issues") && c.method === "POST").body;
  assert.match(created.body, /Habit Hero — habit tracker/);
  assert.ok(sent().reply_markup.keyboard.flat().some((b) => b.text === B.feedback));
  await tgPost("just chatting");
  assert.match(sent().text, /Free testers/);  // the step was used up, plain text gets the intro again
});

test("guided feedback: pick an app with a button, then one message", async () => {
  await tgPost("/join com.a.b Habit Hero");
  const user = JSON.parse(kv.m.get("chat:7"));
  issues[user.issue].labels = [{ name: "cohort-c001" }];
  files["circles/c001.json"] = runningCircle(user.tg);
  await tgPost(B.feedback);
  const pick = sent().reply_markup.inline_keyboard.flat();
  assert.deepEqual(pick.map((b) => b.callback_data), ["fb:com.ann.a", "fb:com.bob.b"]);
  await worker.fetch(new Request("https://w/telegram", { method: "POST", headers: { "X-Telegram-Bot-Api-Secret-Token": "W" },
    body: JSON.stringify({ callback_query: { id: "q2", data: "fb:com.bob.b", message: { message_id: 5, chat: { id: 7 } } } }) }), env);
  assert.match(sent().text, /What did you find in Bob App/);
  await tgPost("Crashes when I rotate\nthe screen");
  assert.equal(comments50().at(-1), `feedback com.bob.b: Crashes when I rotate the screen\n\n<!-- tg:${user.tg} -->`);
  await tgPost(B.fixed);  // one own app → straight to the question
  assert.match(sent().text, /What did you change in Mine/);
  await tgPost("Fixed the rotation crash");
  assert.match(comments50().at(-1), /^fixed com\.me\.app: Fixed the rotation crash/);
  await tgPost(B.app);
  await tgPost("not a package");
  assert.match(sent().text, /doesn't look like a package name/);
  await tgPost(B.installed);
  assert.match(comments50().at(-1), /^installed: yes/);
});

const formingCircle = (me) => ({ id: "c001", status: "forming", tracking_issue: 50, start_apps: 13,
  members: [{ github: me, label: "Habit Hero" }, { github: "tg_aaaaaaaaaa", label: "Agro Map" },
    { github: "tg_bbbbbbbbbb", label: "Pet Finder" }, { github: "gh_user", label: "Math" }],
  apps: { "com.agro.map": { owner: "tg_aaaaaaaaaa", name: "Agro Map Pro" } } });

test("circleBoard: members by app, progress bar, what the circle waits for", () => {
  const t = circleBoard("tg_me", "c001", formingCircle("tg_me"), "https://site/", "Bot", "https://t.me/+chat");
  assert.match(t, /Apps: ▓░{12} 1 of 13/);
  assert.match(t, /✅ Agro Map Pro\n/);
  assert.match(t, /⏳ Habit Hero \(you\) — no app yet/);
  assert.match(t, /Waiting for: 3 members to post their app, then 9 more developers to join\. Know someone\? Send them t\.me\/Bot/);
  assert.match(t, /remind the member without an app/);  // Telegram members only, not me
  assert.match(t, /Circle chat: https:\/\/t\.me\/\+chat/);
  assert.doesNotMatch(t, /tg_/);
  const r = circleBoard("tg_1", "c001", runningCircle("tg_1"), "https://site/");
  assert.match(r, /💬 Mine \(you\) — feedback on 1 of 2 apps/);
});

test("nudge: board button messages the members we wait for, once a day", async () => {
  await tgPost("/join com.a.b Habit Hero");
  const me = JSON.parse(kv.m.get("chat:7"));
  issues[me.issue].labels = [{ name: "cohort-c001" }];
  files["circles/c001.json"] = formingCircle(me.tg);
  kv.m.set("tg:tg_aaaaaaaaaa", "101"); kv.m.set("tg:tg_bbbbbbbbbb", "102");
  assert.deepEqual(nudgeTargets(files["circles/c001.json"], me.tg), ["tg_bbbbbbbbbb"]);
  await tgPost(B.circle);
  assert.equal(sent().reply_markup.inline_keyboard[0][0].callback_data, "nd:all");
  const tap = () => worker.fetch(new Request("https://w/telegram", { method: "POST", headers: { "X-Telegram-Bot-Api-Secret-Token": "W" },
    body: JSON.stringify({ callback_query: { id: "q", data: "nd:all", message: { message_id: 1, chat: { id: 7 } } } }) }), env);
  await tap();
  const toB = calls.filter((c) => c.url.includes("sendMessage") && c.body.chat_id === "102");
  assert.equal(toB.length, 1);
  assert.match(toB[0].body.text, /Habit Hero's developer is waiting for your app in circle c001 \(1 of 13/);
  assert.match(sent().text, /Nudged 1 member\./);
  await tap();
  assert.equal(calls.filter((c) => c.url.includes("sendMessage") && c.body.chat_id === "102").length, 1);
  assert.match(sent().text, /already nudged today/);
});

test("circle chat: members are let in, strangers are turned away", async () => {
  await tgPost("/join com.a.b Habit Hero");
  const me = JSON.parse(kv.m.get("chat:7"));
  issues[me.issue].labels = [{ name: "cohort-c001" }];
  files["circles/c001.json"] = formingCircle(me.tg);
  const ask = (id) => worker.fetch(new Request("https://w/telegram", { method: "POST", headers: { "X-Telegram-Bot-Api-Secret-Token": "W" },
    body: JSON.stringify({ chat_join_request: { chat: { id: -100 }, from: { id }, user_chat_id: id } }) }), env);
  await ask(7);
  assert.ok(calls.some((c) => c.url.endsWith("approveChatJoinRequest") && c.body.user_id === 7));
  await ask(8);
  assert.ok(calls.some((c) => c.url.endsWith("declineChatJoinRequest") && c.body.user_id === 8));
  assert.match(sent().text, /This chat is for members of a testing circle/);
});

test("splitApp finds the package in whatever people paste", () => {
  const is = (text, pkg, name) => assert.deepEqual(splitApp(text), { pkg, name });
  is("com.example.habits Habit Hero — tracker", "com.example.habits", "Habit Hero — tracker");
  is("Wordwise - vocabulary app (propriety.wordwise)", "propriety.wordwise", "Wordwise - vocabulary app");
  is("NightLoop https://play.google.com/apps/testing/app.nightloop", "app.nightloop", "NightLoop");
  is("https://play.google.com/store/apps/details?id=com.a.b&hl=en", "com.a.b", "");
  is("No ads.No account https://groups.google.com/g/x me.too@gmail.com", null, "No ads.No account me.too@gmail.com");
  is("Habit Hero", null, "Habit Hero");
});

const groupPost = (text, from = 7, title = "") => worker.fetch(new Request("https://w/telegram", {
  method: "POST", headers: { "X-Telegram-Bot-Api-Secret-Token": "W" },
  body: JSON.stringify({ message: { chat: { id: -100, type: "supergroup", title }, from: { id: from }, text } }) }), env);
const tap = (data) => worker.fetch(new Request("https://w/telegram", { method: "POST", headers: { "X-Telegram-Bot-Api-Secret-Token": "W" },
  body: JSON.stringify({ callback_query: { id: "q", data, message: { message_id: 1, chat: { id: 7 } } } }) }), env);

test("group chat: silent on conversation, answers only its own commands", async () => {
  env.BOT_USERNAME = "MyBot";
  await tgPost("/join com.a.b Habit Hero");
  const me = JSON.parse(kv.m.get("chat:7"));
  issues[me.issue].labels = [{ name: "cohort-c001" }];
  files["circles/c001.json"] = formingCircle(me.tg);
  const before = replies().length;
  for (const t of ["hello", "why someone not send their apps to the circle?", B.join, "/circle@OtherBot", "/unknown"]) await groupPost(t);
  assert.equal(replies().length, before);
  await groupPost("/circle@MyBot");
  assert.equal(sent().chat_id, -100);
  assert.match(sent().text, /Circle c001 · waiting to start/);
  assert.doesNotMatch(sent().text, /\(you\)|Nudge/);
  assert.equal(sent().reply_markup, undefined);
  await groupPost("/status");
  assert.match(sent().text, /private chat: t\.me\/MyBot/);
  await groupPost("/circle", 99, "12 Testers · Circle c001");  // not a member: the title names the circle
  assert.match(sent().text, /Circle c001 · waiting to start/);
  await groupPost("/circle", 99, "Just a group");
  assert.match(sent().text, /private chat: t\.me\/MyBot/);
});

test("last call: buttons add the app or free the place; a drop brings the join button back", async () => {
  await tgPost("/join com.a.b Habit Hero");
  const me = JSON.parse(kv.m.get("chat:7"));
  issues[me.issue].labels = [{ name: "cohort-c001" }];
  files["circles/c001.json"] = formingCircle(me.tg);
  const notify = (body) => worker.fetch(new Request("https://w/notify", { method: "POST", headers: { Authorization: "Bearer N" },
    body: JSON.stringify({ to: me.tg, ...body }) }), env);
  await notify({ buttons: "lastcall", text: `Still in?\n\nReply with \`app: your.package.name App Name\` to keep your place, or \`leave\` to free it. Bye.\n\n${me.tg}` });
  assert.equal(sent().text, "Still in?\n\nTap a button below. Bye.");
  assert.deepEqual(sent().reply_markup.inline_keyboard[0].map((b) => b.callback_data), ["lc:add", "lc:leave"]);
  await tap("lc:add");
  assert.match(sent().text, /Send your package name/);
  await tgPost("com.me.app Mine");
  assert.match(comments50().at(-1), /^app: com\.me\.app Mine/);
  await tap("lc:leave");
  assert.equal(comments50().at(-1), `leave\n\n<!-- tg:${me.tg} -->`);
  await notify({ buttons: "dropped", issue: 999, text: "old" });  // an older sign-up must not undo a new one
  assert.equal(JSON.parse(kv.m.get("chat:7")).issue, me.issue);
  await notify({ buttons: "dropped", issue: me.issue, text: "Your place is free" });
  assert.equal(JSON.parse(kv.m.get("chat:7")).issue, null);
  assert.ok(sent().reply_markup.keyboard.flat().some((b) => b.text === B.join));
});

test("a member whose app is in cannot leave the circle", async () => {
  await tgPost("/join com.a.b Habit Hero");
  const me = JSON.parse(kv.m.get("chat:7"));
  issues[me.issue].labels = [{ name: "cohort-c001" }];
  files["circles/c001.json"] = { ...formingCircle(me.tg), apps: { "com.a.b": { owner: me.tg, name: "Habit Hero" } } };
  await tap("lc:leave");
  assert.match(sent().text, /others count on you/);
  assert.equal(comments50().length, 0);
});
