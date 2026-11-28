// Run: node --test telegram/test/worker.test.mjs
import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import worker, { circleLine, parseCommand, plain } from "../src/worker.js";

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
  assert.match(replies()[1], /Send it with your app/);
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
  assert.match(replies().at(-1), /use \/app, \/feedback and \/fixed/);
});
