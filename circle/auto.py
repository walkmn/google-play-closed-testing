#!/usr/bin/env python3
"""Fully automatic circle runner — called by GitHub Actions on every sign-up, every comment
and once a day. Idempotent: running it twice in a row changes nothing the second time.

    python3 circle/auto.py            # do it (needs `gh` with a token)
    python3 circle/auto.py --dry-run  # print what would happen, write nothing

Lifecycle of a circle:
  waitlist → (enough people) forming → (all apps posted, or START_AFTER days) running
  → reminders on REMIND_DAYS → day 14 done: summary, labels, issues closed.
"""

from __future__ import annotations

import argparse
import os
import urllib.request
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import circle as C  # noqa: E402

CONFIG = Path(__file__).parent / "config.json"
LOOKS_LIKE_CMD = re.compile(r"^\s*(app\s*:|(feedback|fixed)\s*:|(feedback|fixed)\s+\S*\.\S*|(feedback|fixed)\s+\S+\s*:)", re.I)


def load_config() -> dict:
    cfg = {"group_url": "", "group_email": "", "size": 15, "open_at": 4, "start_apps": C.TESTERS + 1,
           "app_days": 5, "last_call": False, "last_call_days": 2, "remind_days": [5, 9, 12], "checkin_days": [3, 7, 11]}
    if CONFIG.exists():
        cfg.update(json.loads(CONFIG.read_text()))
    return cfg


def days_between(a: str, b: date) -> int:
    return (b - date.fromisoformat(a[:10])).days


def new_member(i: dict, today: date) -> dict:
    m = {"github": i["user"], "issue": i["number"], "joined": today.isoformat(), "label": i.get("label", "")}
    return {**m, "package": i["package"]} if i.get("package") else m


def next_id(circles: list[dict]) -> str:
    nums = [int(c["id"][1:]) for c in circles if re.fullmatch(r"c\d+", c["id"])]
    return f"c{(max(nums) + 1) if nums else 1:03d}"


# ---------- messages ----------


def msg_welcome(pos: int, cfg: dict) -> str:
    return (f"👋 Thanks for joining! You're number **{pos}** in line. A circle opens as soon as "
            f"{cfg['open_at']} developers are waiting, and you'll be added to it automatically.\n\n"
            f"**Speed it up:** know other developers who need testers? Send them {C.SITE}circle.html — "
            f"the 14 days start once {cfg['start_apps']} apps are in a circle.\n\n"
            f"**What happens next** — you'll get a notification here, then:\n"
            f"1. Join one Google Group and add it as testers of your closed track.\n"
            f"2. Opt in to the other members' apps and install them.\n"
            f"3. For 14 days: use the other members' apps and post at least {C.MIN_FEEDBACK} pieces of "
            f"feedback per app.\n\n"
            f"Full explanation: {C.SITE}circle.html · Changed your mind? Just close this issue.")


def msg_circle(cid: str, members: list[str], cfg: dict, chat: str | None = None) -> str:
    return (f"# Testing circle {cid}\n\n"
            f"Welcome! {len(members)} developers, 14 days, everyone tests everyone. "
            f"Live page: {C.SITE}circles/{cid}.html\n\n"
            f"## Do this now (5 minutes)\n"
            f"1. **Join the Google Group** with the Google account you use on your Android phone: {cfg['group_url']}\n"
            f"2. **Play Console → your app → Testing → Closed testing → Testers**: add the group "
            f"`{cfg['group_email']}` and save. Until you do, nobody can open your app.\n"
            f"3. **Check that your app is on the live page.** We take it from your sign-up. Missing or wrong? "
            f"Reply in this issue with one line:\n   `app: your.package.name Your App Name`\n\n"
            f"**When it starts:** the circle stays open for new members until {cfg['start_apps']} apps are posted — "
            f"then every app has {C.TESTERS}+ testers and the 14 days start automatically. Meanwhile, opt in to the "
            f"apps already listed and start testing. Places of members without an app go to developers who have one.\n\n"
            + (f"**Circle chat:** {chat} — questions, help, and a nudge for whoever we're waiting for.\n\n" if chat else "")
            + f"## Bring more developers\n"
            f"The {C.DAYS} days start at {cfg['start_apps']} apps, so every developer you bring starts everyone sooner. "
            f"Know someone who needs testers? Send them {C.BOT} (or {C.SITE}circle.html).\n\n"
            f"## During the 14 days\n"
            f"- Open each app's **Opt in** link on the live page, install it, and keep it installed.\n"
            f"- Really use each app a few times. Post at least {C.MIN_FEEDBACK} reports per app, one per line:\n"
            f"  `feedback the.package.name: what you found`\n"
            f"- Fixed something? `fixed your.package.name: what you changed`\n"
            f"- On days {', '.join(map(str, cfg.get('checkin_days', [3, 7, 11])))} I'll ask whether every app is still installed. "
            f"Answer with `installed: yes` (Telegram: tap the button).\n"
            f"- Don't leave the group until you have production access.\n\n"
            f"Everything is automatic: the page updates after each comment, reminders come here.\n\n"
            + " ".join(C.mention(m) for m in members))


def msg_joined(c: dict, new: list[dict], apps: dict, cfg: dict) -> str:
    napps = len(apps)
    users = {m["github"] for m in new}
    links = "".join(f"📦 **{a['name']}** — opt in and install: https://play.google.com/apps/testing/{pkg}\n"
                    for pkg, a in apps.items() if a["owner"] in users)
    who = ", ".join(f"**{C.member_name(m)}**" if m.get("label") else C.mention(m["github"]) for m in new)
    return (f"👋 New in the circle: {who}. Now {len(c['members'])} of {cfg['size']} members, "
            f"{napps} of {cfg['start_apps']} apps posted — the 14 days start at {cfg['start_apps']}.\n\n"
            + (links + "\n" if links else "") + msg_invite(len(c["members"]), napps, cfg))


def msg_invite(members: int, napps: int, cfg: dict) -> str:
    more = max(0, cfg["start_apps"] - napps)
    seats = max(0, cfg["size"] - members)
    return (f"📣 **{more} more app{'s' if more != 1 else ''} to go.** "
            + (f"Post yours first if you haven't: `app: your.package.name App Name`. " if napps < members else "")
            + (f"Know Android developers who need testers? Send them {C.BOT} — {seats} seat{'s' if seats != 1 else ''} left."
               if seats else "The circle is full."))


def msg_new_app(c: dict, pkg: str, parsed: dict, cfg: dict) -> str:
    """Circle-wide news; names no member id, so every Telegram member gets it."""
    a, n, need = parsed["apps"][pkg], len(parsed["apps"]), cfg["start_apps"]
    owners = {x["owner"] for x in parsed["apps"].values()}
    missing = sum(1 for m in c["members"] if m["github"] not in owners)
    more = max(0, need - n)
    tail = ("" if c["status"] == "running" or not more else
            f"\n\nStill waiting for: {missing} member{'s' if missing != 1 else ''} to post their app"
            + (f", and {max(0, more - missing)} more developer{'s' if more - missing != 1 else ''} to join" if more > missing else "")
            + ".")
    return (f"📦 **{a['name']}** is in — opt in and install: https://play.google.com/apps/testing/{pkg}\n\n"
            f"Apps: {C.bar(n, need)} {n} of {need}" + tail)


def msg_checkin(day: int, c: dict) -> str:
    left = C.DAYS - day
    return (f"📲 **Day {day} of 14 check-in.** Are all the circle's apps still installed on your phone?\n\n"
            f"Reply with `installed: yes` if they are, or `installed: no` if you removed one — then reinstall it "
            f"from {C.SITE}circles/{c['id']}.html. The test only counts while testers keep the apps "
            f"({left} day{'s' if left != 1 else ''} to go).")


def msg_last_call(c: dict, users: list[str], cfg: dict) -> str:
    return (f"⏳ **Are you still in?** Circle {c['id']} doesn't have your app yet, and the other members are waiting "
            f"for it to start.\n\n"
            f"Reply with `app: your.package.name App Name` to keep your place, or `leave` to free it. "
            f"Without an answer in {cfg['last_call_days'] * 24} hours your place goes to another developer. "
            f"You can come back any time.\n\n" + " ".join(C.mention(u) for u in users))


def msg_drop(c: dict, user: str, reason: str, cfg: dict) -> str:
    why = {"left": f"you left circle {c['id']}, and your place is free again. Thanks for telling us.",
           "silent": f"there was no app and no answer, so your place in circle {c['id']} is free again.",
           "waiting": f"no app was posted in circle {c['id']} within {cfg['app_days']} days, so your place went to "
                      f"someone who is waiting."}[reason]
    return f"{C.mention(user)} {why} Sign up again when your app is ready: {C.SITE}circle.html"


HINT = ("🤖 I couldn't read a command in this comment. Use one per line:\n"
        "- `app: your.package.name App Name` — register your app (once)\n"
        "- `feedback other.package.name: what you found` — feedback on someone else's app\n"
        "- `fixed your.package.name: what you changed` — only for your own app\n"
        "The package name must be one of the apps on the circle page.")


# ---------- planning (pure, tested) ----------


def release_places(c: dict, comments: list[dict], cfg: dict, today: date, waiting: int) -> list[dict]:
    """Free places of members without an app, before new people are added: whoever asked to leave, whoever
    ignored the last call, and, when the circle is full, the oldest ones past app_days if someone waits."""
    parsed = C.parse_circle(c, comments)
    posted = {a["owner"] for a in parsed["apps"].values()}
    missing = [m for m in c["members"] if m["github"] not in posted]
    seen, calls = set(c.get("hinted", [])), c.get("last_call", {})
    left = {x["user"] for x in comments if x.get("id") not in seen and C.RE_LEAVE.search(x["body"])}
    gone = [(m, "left") for m in missing if m["github"] in left]
    if cfg.get("last_call"):
        gone += [(m, "silent") for m in missing if m["github"] not in left and m["github"] in calls
                 and days_between(calls[m["github"]], today) >= cfg.get("last_call_days", 2)]
    out = {m["github"] for m, _ in gone}
    late = sorted((m for m in missing if m["github"] not in out
                   and days_between(m.get("joined") or c["created"], today) >= cfg["app_days"]),
                  key=lambda m: m.get("joined") or c["created"])
    short = max(0, waiting - (cfg["size"] - len(c["members"]) + len(gone)))
    gone += [(m, "waiting") for m in late[:short]]
    out = {m["github"] for m, _ in gone}
    c["members"] = [m for m in c["members"] if m["github"] not in out]
    if calls:
        c["last_call"] = {u: d for u, d in calls.items() if u not in out and u not in posted}
    if out:
        c["reminded"] = [r for r in c.get("reminded", []) if r not in {f"apps:{u}" for u in out}]
    return [{"type": "drop_member", "id": c["id"], "issue": m["issue"], "user": m["github"],
             "body": msg_drop(c, m["github"], reason, cfg)} for m, reason in gone]


def plan(cfg: dict, circles: list[dict], waitlist: list[dict], comments: dict[int, list[dict]],
         today: date) -> list[dict]:
    """Return actions; mutates `circles` (state saved to circles/*.json by the caller)."""
    acts: list[dict] = []
    taken = {m["github"] for c in circles if c["status"] != "done" for m in c["members"]}
    free = [i for i in C.pick_waitlist(waitlist, 10_000)
            if "circle-flake" not in i["labels"] and i["user"] not in taken]

    # 0. Free places first, so whoever waits gets one in this same run.
    can_fill = bool(cfg["group_url"] and cfg["group_email"])
    demand = len(free) if can_fill else 0
    for c in circles:
        if c["status"] == "forming":
            acts += release_places(c, comments.get(c["tracking_issue"], []), cfg, today, demand)
            demand = max(0, demand - (cfg["size"] - len(c["members"])))

    # 1. Fill the open circle (one that hasn't started its 14 days yet), or open a new one
    #    as soon as a few people wait. Nobody waits for a full circle to begin testing.
    chosen: list[dict] = []
    if can_fill:
        open_c = next((c for c in circles if c["status"] == "forming" and len(c["members"]) < cfg["size"]), None)
        if open_c:
            chosen = free[: cfg["size"] - len(open_c["members"])]
            if chosen:
                added = [new_member(i, today) for i in chosen]
                open_c["members"] += added
                new = [i["user"] for i in chosen]
                acts.append({"type": "add_members", "id": open_c["id"], "members": chosen,
                             "url": f"https://github.com/{C.REPO}/issues/{open_c['tracking_issue']}",
                             "body": msg_circle(open_c["id"], new, cfg, open_c.get("chat"))})
                apps = C.parse_circle(open_c, comments.get(open_c["tracking_issue"], []))["apps"]
                acts.append({"type": "comment", "issue": open_c["tracking_issue"],
                             "body": msg_joined(open_c, added, apps, cfg)})
        elif len(free) >= cfg["open_at"]:
            chosen = free[: cfg["size"]]
            cid = next_id(circles)
            acts.append({"type": "create_circle", "id": cid, "members": chosen,
                         "body": msg_circle(cid, [i["user"] for i in chosen], cfg)})
    just_joined = {i["user"] for i in chosen}
    chosen_nums = {i["number"] for i in chosen}

    # 2. Welcome new sign-ups (not the ones that just got a circle).
    waiting = [i for i in free if i["number"] not in chosen_nums]
    for pos, i in enumerate(waiting, 1):
        if "welcomed" not in i["labels"]:
            acts.append({"type": "comment", "issue": i["number"], "body": msg_welcome(pos, cfg)})
            acts.append({"type": "label", "issue": i["number"], "add": ["welcomed"]})

    # 3. Drive existing circles.
    for c in circles:
        if c["status"] == "done":
            continue
        members = [m["github"] for m in c["members"]]
        cm = comments.get(c["tracking_issue"], [])
        parsed = C.parse_circle(c, cm)
        known = set(c["apps"]) if "apps" in c else None  # None: first run for this circle, nothing to announce
        c["apps"] = parsed["apps"]
        by_issue = {i["number"]: i for i in waitlist}
        for m in c["members"]:  # members from before labels existed
            if not m.get("label") and by_issue.get(m["issue"], {}).get("label"):
                m["label"] = by_issue[m["issue"]]["label"]
        issue = c["tracking_issue"]
        c.setdefault("reminded", [])
        c.setdefault("hinted", [])
        c["progress"] = C.progress(parsed, members)
        c["start_apps"] = cfg["start_apps"]
        if known is not None and c["status"] != "done":
            for pkg in [p for p, a in parsed["apps"].items() if p not in known and a["owner"] not in just_joined]:
                acts.append({"type": "comment", "issue": issue, "body": msg_new_app(c, pkg, parsed, cfg)})
        if c.get("chat") and "chat" not in c["reminded"]:
            c["reminded"].append("chat")
            acts.append({"type": "comment", "issue": issue,
                         "body": f"💬 **Circle chat:** {c['chat']}\n\nAsk questions, help each other with Play Console, "
                                 f"and nudge whoever the circle is waiting for. Members of this circle who signed up "
                                 f"in Telegram are let in automatically."})

        # Hints for unreadable commands.
        for com in cm:
            if com.get("id") in c["hinted"] or com["user"].endswith("[bot]"):
                continue
            bad = [ln for ln in com["body"].splitlines()
                   if LOOKS_LIKE_CMD.match(ln) and not (C.RE_APP.match(ln) or C.RE_FB.match(ln))]
            unknown = [m.group(2) for ln in com["body"].splitlines() if (m := C.RE_FB.match(ln))
                       and m.group(2) not in parsed["apps"]]
            if bad or unknown or (com["user"] not in members and LOOKS_LIKE_CMD.match(com["body"])):
                body = HINT if com["user"] in members else (
                    f"{C.mention(com['user'])} this circle is already full — join the waitlist for the next one: {C.SITE}circle.html")
                acts.append({"type": "comment", "issue": issue,
                             "body": (f"{C.mention(com['user'])} " + body) if com["user"] in members else body})
            c["hinted"].append(com.get("id"))

        if c["status"] == "forming":
            posted = {a["owner"] for a in parsed["apps"].values()}
            joined = {m["github"]: days_between(m.get("joined") or c["created"], today) for m in c["members"]}
            missing = [m for m in members if m not in posted]
            if not c["members"]:  # nobody left: close it, so the next sign-ups wait for open_at again
                c["status"] = "done"
                acts.append({"type": "comment", "issue": issue,
                             "body": f"Circle {c['id']} closed: nobody posted an app. "
                                     f"New sign-ups will open a new circle: {C.SITE}circle.html"})
                acts.append({"type": "close", "issue": issue})
                continue
            if len(parsed["apps"]) >= cfg["start_apps"]:
                c["status"], c["start_date"] = "running", today.isoformat()
                note = "" if not missing else (
                    "\n\nNot posted yet: " + " ".join(C.mention(m) for m in missing)
                    + " — you can still add your app, but your 14 days with the group will be shorter.")
                acts.append({"type": "comment", "issue": issue,
                             "body": f"🚀 **Day 1 of 14 starts today.** {len(parsed['apps'])} apps are in. "
                                     f"Opt in to every app on {C.SITE}circles/{c['id']}.html, install them and start "
                                     f"testing. Keep all of them installed and stay in the group for 14 days." + note})
            else:
                k = days_between(c["created"], today) // 4  # every 4 days while the circle waits to start
                if k >= 1 and f"share:{k}" not in c["reminded"]:
                    c["reminded"].append(f"share:{k}")
                    acts.append({"type": "comment", "issue": issue,
                                 "body": f"{len(members)} members, {len(parsed['apps'])} of {cfg['start_apps']} apps so far.\n\n"
                                         + msg_invite(len(members), len(parsed["apps"]), cfg)})
                late = [m for m in missing if joined[m] >= 2 and f"apps:{m}" not in c["reminded"]]
                if late:
                    c["reminded"] += [f"apps:{m}" for m in late]
                    acts.append({"type": "comment", "issue": issue,
                                 "body": "⏰ Still waiting for your app line (`app: your.package.name App Name`): "
                                         + " ".join(C.mention(m) for m in late)
                                         + ". Post it now, so the others can opt in and start testing it. Once the circle is full, "
                                           "places without an app go to developers who are waiting."})

                calls = c.get("last_call", {})
                ask = [m for m in missing if joined[m] >= cfg["app_days"] and m not in calls] if cfg.get("last_call") else []
                if ask:
                    c["last_call"] = {**calls, **{m: today.isoformat() for m in ask}}
                    acts.append({"type": "comment", "issue": issue, "buttons": "lastcall",
                                 "body": msg_last_call(c, ask, cfg)})

        if c["status"] == "running":
            day = C.day_of(c, today) or 1
            started = days_between(c["start_date"], today) + 1
            lag = C.laggards(C.engagement(parsed, members))
            due = [d for d in cfg.get("checkin_days", []) if day >= d and f"ci{d}" not in c["reminded"]]
            if due:  # a missed run never sends a burst: mark all due days, ask once
                c["reminded"] += [f"ci{d}" for d in due]
                if started <= C.DAYS:
                    acts.append({"type": "comment", "issue": issue, "buttons": "checkin",
                                 "body": msg_checkin(day, c)})
            for d in cfg["remind_days"]:
                if day >= d and d not in c["reminded"]:
                    c["reminded"].append(d)
                    if lag and started <= C.DAYS:
                        acts.append({"type": "comment", "issue": issue,
                                     "body": f"⏰ Day {day} of 14. These members have apps with fewer than "
                                             f"{C.MIN_FEEDBACK} reports — please open them and post feedback:\n"
                                             + "\n".join(f"- {C.mention(u)}: {n} app(s)" for u, n in lag.items())})
            if started > C.DAYS:
                c["status"] = "done"
                napps = max(1, len(parsed["apps"]))
                flakes = [u for u, n in lag.items() if n > napps / 2]
                lines = [f"✅ **Circle {c['id']} finished 14 days.** Apply for production access in Play Console now.",
                         "", "Your feedback file for the tracker (Test tracker → Import circle feedback):"]
                for pkg, a in sorted(parsed["apps"].items()):
                    n = sum(1 for f in parsed["feedback"] if f["package"] == pkg)
                    lines.append(f"- {C.mention(a['owner'])} **{a['name']}**: {n} reports — "
                                 f"{C.SITE}circles/{c['id']}-feedback/{pkg}.json")
                lines += ["", "Draft your answers with the tracker: " + C.SITE,
                          "Please stay in the group until you get production access. Good luck! 🍀"]
                acts.append({"type": "comment", "issue": issue, "body": "\n".join(lines)})
                acts.append({"type": "close", "issue": issue})
                for m in c["members"]:
                    acts.append({"type": "label", "issue": m["issue"],
                                 "add": ["circle-flake" if m["github"] in flakes else "circle-done"]})
                    acts.append({"type": "close", "issue": m["issue"]})
    return acts


def status_json(cfg: dict, circles: list[dict], waitlist: list[dict], today: date) -> dict:
    taken = {m["github"] for c in circles if c["status"] != "done" for m in c["members"]}
    waiting = [i for i in C.pick_waitlist(waitlist, 10_000)
               if "circle-flake" not in i["labels"] and i["user"] not in taken]
    open_c = next((c for c in circles if c["status"] == "forming"), None)
    return {"updated": today.isoformat(), "waiting": len(waiting), "size": cfg["size"],
            "open_at": cfg["open_at"], "start_apps": cfg["start_apps"],
            "open": {"id": open_c["id"], "members": len(open_c["members"]), "apps": len(open_c.get("apps", {}))}
            if open_c else None,
            "circles": [{"id": c["id"], "status": c["status"], "members": len(c["members"]),
                         "apps": len(c.get("apps", {})), "day": C.day_of(c, today)} for c in circles]}


# ---------- I/O ----------


def fetch_waitlist_all() -> list[dict]:
    return C.fetch_waitlist()


def fetch_comments(issue: int) -> list[dict]:
    data = json.loads(C.gh("api", "--paginate", f"repos/{C.REPO}/issues/{issue}/comments"))
    return [{"id": x["id"], "user": C.resolve_user(x["user"]["login"], x["body"]), "created_at": x["created_at"], "body": x["body"] or ""}
            for x in data]


def tg_recipients(issue: int, body: str, circles: list[dict], waitlist: list[dict]) -> list[str]:
    """Telegram members who should get a copy of a comment posted on `issue`."""
    for c in circles:
        if c.get("tracking_issue") == issue:
            tg = [m["github"] for m in c["members"] if C.is_tg(m["github"])]
            named = [m for m in tg if m in body]
            return named or tg  # circle-wide message → everyone; addressed one → only them
    owners = [i["user"] for i in waitlist if i["number"] == issue]
    owners += [m["github"] for c in circles for m in c["members"] if m["issue"] == issue]
    return sorted({u for u in owners if C.is_tg(u)})


def notify(users: list[str], text: str, buttons: str | None = None, issue: int | None = None) -> None:
    """Forward a bot message to Telegram members through the Worker (no-op when not configured)."""
    url, secret = os.environ.get("TG_NOTIFY_URL"), os.environ.get("TG_NOTIFY_SECRET")
    if not (url and secret and users):
        return
    for u in users:
        req = urllib.request.Request(url, data=json.dumps({"to": u, "text": text, **({"buttons": buttons} if buttons else {}),
                                                          **({"issue": issue} if issue else {})}).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {secret}",
                                              "User-Agent": "circle-bot/1.0 (+github.com/walkmn/google-play-closed-testing)"})
        try:
            urllib.request.urlopen(req, timeout=15).read()
        except Exception as exc:  # a Telegram hiccup must not stop the circle run
            print(f"notify {u} failed: {exc}")


def execute(acts: list[dict], circles: list[dict], cfg: dict, today: date, dry: bool,
            waitlist: list[dict] | None = None) -> None:
    waitlist = waitlist or []
    for a in acts:
        if dry:
            print(json.dumps({k: (v if k != "members" else [m["user"] for m in v]) for k, v in a.items()},
                             ensure_ascii=False)[:300])
            if a["type"] == "create_circle":
                circles.append({"id": a["id"], "created": today.isoformat(), "status": "forming",
                                "group_url": cfg["group_url"], "tracking_issue": 0, "start_date": None,
                                "members": [{"github": i["user"], "issue": i["number"]} for i in a["members"]]})
            continue
        if a["type"] == "comment":
            C.gh("issue", "comment", str(a["issue"]), "-R", C.REPO, "--body", a["body"])
            notify(tg_recipients(a["issue"], a["body"], circles, waitlist), a["body"], a.get("buttons"))
        elif a["type"] == "label":
            for lab in a["add"]:
                C.gh("label", "create", lab, "-R", C.REPO, "--force", "--color", "0b7a53")
            C.gh("issue", "edit", str(a["issue"]), "-R", C.REPO, "--add-label", ",".join(a["add"]))
        elif a["type"] == "close":
            C.gh("issue", "close", str(a["issue"]), "-R", C.REPO)
        elif a["type"] == "add_members":
            for i in a["members"]:
                C.gh("issue", "edit", str(i["number"]), "-R", C.REPO, "--add-label", f"cohort-{a['id']}")
                C.gh("issue", "comment", str(i["number"]), "-R", C.REPO, "--body",
                     f"🎉 You're in circle {a['id']}: {a['url']} — please do the 3 steps there today.")
            notify([i["user"] for i in a["members"] if C.is_tg(i["user"])], a["body"])
        elif a["type"] == "drop_member":
            C.gh("issue", "comment", str(a["issue"]), "-R", C.REPO, "--body", a["body"])
            C.gh("issue", "edit", str(a["issue"]), "-R", C.REPO, "--remove-label", f"cohort-{a['id']}")
            C.gh("issue", "close", str(a["issue"]), "-R", C.REPO)
            notify([a["user"]] if C.is_tg(a["user"]) else [], a["body"], "dropped", a["issue"])
        elif a["type"] == "create_circle":
            url = C.gh("issue", "create", "-R", C.REPO, "--title", f"Testing circle {a['id']}",
                       "--body", a["body"]).strip()
            num = int(url.rstrip("/").split("/")[-1])
            lab = f"cohort-{a['id']}"
            C.gh("label", "create", lab, "-R", C.REPO, "--force", "--color", "0b7a53")
            for i in a["members"]:
                C.gh("issue", "edit", str(i["number"]), "-R", C.REPO, "--add-label", lab)
                C.gh("issue", "comment", str(i["number"]), "-R", C.REPO, "--body",
                     f"🎉 Your circle is ready: {url} — please do the 3 steps there today.")
            c = {"id": a["id"], "created": today.isoformat(), "status": "forming",
                 "group_url": cfg["group_url"], "tracking_issue": num, "start_date": None,
                 "members": [new_member(i, today) for i in a["members"]],
                 "reminded": [], "hinted": [], "start_apps": cfg["start_apps"]}
            parsed = C.parse_circle(c, [])
            c["apps"], c["progress"] = parsed["apps"], C.progress(parsed, [m["github"] for m in c["members"]])
            circles.append(c)
            notify([i["user"] for i in a["members"] if C.is_tg(i["user"])], a["body"])


def write_outputs(circles: list[dict], comments: dict[int, list[dict]], status: dict, today: date) -> None:
    C.CIRCLES.mkdir(exist_ok=True)
    for c in circles:
        C.save(c)
        parsed = C.parse_circle(c, comments.get(c["tracking_issue"], []))
        (C.CIRCLES / f"{c['id']}.html").write_text(C.render_page(c, parsed, today))
        out = C.CIRCLES / f"{c['id']}-feedback"
        out.mkdir(exist_ok=True)
        for pkg in parsed["apps"]:
            (out / f"{pkg}.json").write_text(
                json.dumps(C.feedback_export(pkg, parsed, c["id"]), indent=2, ensure_ascii=False) + "\n")
    (C.CIRCLES / "status.json").write_text(json.dumps(status, indent=2) + "\n")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    cfg = load_config()
    today = datetime.now(timezone.utc).date()
    circles = [json.loads(p.read_text()) for p in sorted(C.CIRCLES.glob("c*.json"))]
    for c in circles:
        c.setdefault("status", "running" if c.get("start_date") else "forming")
    done_before = {c["id"] for c in circles if c["status"] == "done"}

    def fetch_all() -> dict[int, list[dict]]:
        return {c["tracking_issue"]: fetch_comments(c["tracking_issue"])
                for c in circles if c["id"] not in done_before and c["tracking_issue"]}

    waitlist = fetch_waitlist_all()
    comments = fetch_all()
    if not cfg["group_url"]:
        print("config.json: group_url is empty — circles will not be formed until it is set.")
    acts = plan(cfg, circles, waitlist, comments, today)
    execute(acts, circles, cfg, today, args.dry_run, waitlist)
    print(f"{len(acts)} action(s); waitlist {len(waitlist)}; circles {len(circles)}")
    if not args.dry_run:
        live = [c for c in circles if c["id"] not in done_before]
        write_outputs(live, fetch_all(), status_json(cfg, circles, fetch_waitlist_all(), today), today)


if __name__ == "__main__":
    main()
