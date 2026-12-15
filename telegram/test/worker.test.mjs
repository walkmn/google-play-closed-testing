// Run: node --test telegram/test/worker.test.mjs
import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import worker, { B, circleLine, circleStatus, parseCommand, plain } from "../src/worker.js";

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
  assert.match(replies()[1], /What's your app called/);
  await tgPost("/join Habit Hero <b>x</b>");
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
  await tgPost("/join Habit Hero");
  const user = JSON.parse(kv.m.get("chat:7"));
  await tgPost("/app com.a.b Habit Hero");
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
  await tgPost("/join Habit Hero");
  const { issue } = JSON.parse(kv.m.get("chat:7"));
  await tgPost("/leave");
  assert.equal(issues[issue].state, "closed");
});

test("/notify forwards plain text to the member and needs the secret", async () => {
  await tgPost("/join Habit Hero");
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
  await tgPost("/join Habit Hero");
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
  assert.deepEqual(hooks[0].body.allowed_updates, ["message", "callback_query"]);
  assert.equal(hooks[0].body.url, "https://w/telegram");
  assert.ok(calls.find((c) => c.url.endsWith("setMyCommands")).body.commands.some((c) => c.command === "installed"));
});

const sent = () => calls.filter((c) => c.url.includes("sendMessage")).at(-1).body;
const comments50 = () => calls.filter((c) => c.url.endsWith("/issues/50/comments")).map((c) => c.body.body);

test("keyboard: join button before signing up, circle buttons after", async () => {
  await tgPost("/start");
  assert.deepEqual(sent().reply_markup.keyboard.flat().map((b) => b.text), [B.join, B.how]);
  await tgPost(B.join);
  assert.match(sent().text, /What's your app called/);
  await tgPost("Habit Hero — habit tracker");
  assert.match(sent().text, /You're on the waitlist/);
  const created = calls.find((c) => c.url.endsWith("/issues") && c.method === "POST").body;
  assert.match(created.body, /Habit Hero — habit tracker/);
  assert.ok(sent().reply_markup.keyboard.flat().some((b) => b.text === B.feedback));
  await tgPost("just chatting");
  assert.match(sent().text, /Free testers/);  // the step was used up, plain text gets the intro again
});

test("guided feedback: pick an app with a button, then one message", async () => {
  await tgPost("/join Habit Hero");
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
