#!/usr/bin/env python3
"""Organizer tool for mutual testing circles (stage 2). Stdlib only + the `gh` CLI.

    python3 circle/circle.py waitlist
    python3 circle/circle.py new c001 --size 15 --group-url https://groups.google.com/g/...
    python3 circle/circle.py sync c001
    python3 circle/circle.py status c001 [--remind]

Members talk in the circle's tracking issue, one command per line:
    app: com.example.app My App Name
    feedback com.example.app: what I found
    fixed com.example.app: what I changed        (app owner only)
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from html import escape
from pathlib import Path

REPO = "walkmn/google-play-closed-testing"
# Telegram members: the Telegram bridge posts on GitHub as BRIDGE with a hidden marker.
# Markers are trusted only from that account, so nobody else can speak for a Telegram member.
BRIDGE = "walkmn"
TG_MARK = re.compile(r"<!--\s*tg:(tg_[a-z0-9]+)\s*-->")


def resolve_user(login: str, body: str | None) -> str:
    m = TG_MARK.search(body or "")
    return m.group(1) if m and login == BRIDGE else login


def is_tg(user: str) -> bool:
    return user.startswith("tg_")


def app_label(body: str | None) -> str:
    """The app name a member gave when signing up ("### Your app" in the join issue), short."""
    m = re.search(r"###\s*Your app\s*\n+([^\n#][^\n]*)", body or "")
    if not m:
        return ""
    name = re.split(r"\s+[—–-]\s+", m.group(1).strip(), maxsplit=1)[0].strip()
    return name if len(name) <= 32 else name[:31] + "…"


def app_package(body: str | None) -> str:
    """The package name from the sign-up form ("### Package name"), or "" when missing or unreadable."""
    m = re.search(rf"^###\s*Package name[ \t]*\n\s*({PKG})[ \t]*$", (body or "").replace("\r", ""), re.M)
    return m.group(1) if m else ""


def member_name(member: dict) -> str:
    """How a member is shown to others: by their app, never by account."""
    return member.get("label") or mention(member["github"])


def bar(n: int, total: int) -> str:
    n = max(0, min(n, total))
    return "▓" * n + "░" * (total - n)


def mention(user: str) -> str:
    """GitHub @mention for GitHub users; Telegram members are named without @ (no stray pings)."""
    return user if is_tg(user) else f"@{user}"
ROOT = Path(__file__).resolve().parent.parent
CIRCLES = ROOT / "circles"
SITE = "https://walkmn.github.io/google-play-closed-testing/"
BOT = "https://t.me/ClosedTestingCircleBot"
DAYS = 14
MIN_FEEDBACK = 2  # per tester, per app
TESTERS = 12  # Google's requirement: 12 testers opted in, so a circle starts at 13 apps

PKG = r"[a-zA-Z][\w]*(?:\.[a-zA-Z_][\w]*)+"
RE_APP = re.compile(rf"^\s*app:\s*({PKG})\s*(.*)$", re.I)
RE_FB = re.compile(rf"^\s*(feedback|fixed)\s+({PKG})\s*:\s*(.+)$", re.I)
RE_LEAVE = re.compile(r"^\s*leave\s*$", re.I | re.M)
RE_INST = re.compile(r"^\s*installed\s*:\s*(yes|no)\b", re.I)


# ---------- pure logic (tested) ----------


def parse_comments(comments: list[dict], members: set[str]) -> dict:
    """comments: [{"user": login, "created_at": iso, "body": text}] → apps, feedback, fixes."""
    apps: dict[str, dict] = {}
    feedback: list[dict] = []
    fixes: list[dict] = []
    checkins: list[dict] = []
    for c in sorted(comments, key=lambda c: c["created_at"]):
        user = c["user"]
        if user not in members:
            continue
        day = c["created_at"][:10]
        for line in c["body"].splitlines():
            if m := RE_APP.match(line):
                pkg = m.group(1)
                if pkg not in apps or apps[pkg]["owner"] == user:
                    apps[pkg] = {"owner": user, "name": m.group(2).strip() or pkg}
            elif m := RE_INST.match(line):
                checkins.append({"user": user, "date": day, "ok": m.group(1).lower() == "yes"})
            elif m := RE_FB.match(line):
                kind, pkg, text = m.group(1).lower(), m.group(2), m.group(3).strip()
                entry = {"package": pkg, "user": user, "date": day, "text": text}
                if kind == "feedback":
                    feedback.append(entry)
                else:
                    fixes.append(entry)
    # Drop feedback on unknown apps, self-feedback, and fixes not by the owner.
    feedback = [f for f in feedback if f["package"] in apps and apps[f["package"]]["owner"] != f["user"]]
    fixes = [f for f in fixes if f["package"] in apps and apps[f["package"]]["owner"] == f["user"]]
    return {"apps": apps, "feedback": feedback, "fixes": fixes, "checkins": checkins}


def parse_circle(cohort: dict, comments: list[dict]) -> dict:
    """parse_comments, plus the apps members named when signing up. An `app:` comment replaces that one."""
    commented = {c["user"] for c in comments if any(RE_APP.match(ln) for ln in c["body"].splitlines())}
    signups = [{"user": m["github"], "created_at": m.get("joined") or cohort["created"],
                "body": f"app: {m['package']} {m.get('label', '')}"}
               for m in cohort["members"] if m.get("package") and m["github"] not in commented]
    return parse_comments(signups + comments, {m["github"] for m in cohort["members"]})


def last_checkins(parsed: dict) -> dict[str, dict]:
    """member → their latest `installed:` answer {"date", "ok"} (comments are already in time order)."""
    out: dict[str, dict] = {}
    for c in parsed.get("checkins", []):
        out[c["user"]] = {"date": c["date"], "ok": c["ok"]}
    return out


def progress(parsed: dict, members: list[str]) -> dict[str, dict]:
    """Per-member summary the Telegram bot reads for /status: apps still short of reports, last check-in."""
    table, last = engagement(parsed, members), last_checkins(parsed)
    return {m: {"short": sorted(p for p, n in table.get(m, {}).items() if n < MIN_FEEDBACK),
                "installed": last.get(m)} for m in members}


def engagement(parsed: dict, members: list[str]) -> dict[str, dict[str, int]]:
    """tester → package → feedback count (only apps the tester doesn't own)."""
    table = {m: {} for m in members}
    for pkg, app in parsed["apps"].items():
        for m in members:
            if m != app["owner"]:
                table[m][pkg] = 0
    for f in parsed["feedback"]:
        table.setdefault(f["user"], {}).setdefault(f["package"], 0)
        table[f["user"]][f["package"]] += 1
    return table


def laggards(table: dict[str, dict[str, int]]) -> dict[str, int]:
    """tester → number of apps with fewer than MIN_FEEDBACK reports."""
    out = {}
    for user, per_app in table.items():
        short = sum(1 for n in per_app.values() if n < MIN_FEEDBACK)
        if short:
            out[user] = short
    return out


def feedback_export(pkg: str, parsed: dict, cohort_id: str) -> dict:
    """File importable into the tracker: appends to its feedback log."""
    fixes = [f for f in parsed["fixes"] if f["package"] == pkg]
    log = []
    for f in parsed["feedback"]:
        if f["package"] != pkg:
            continue
        later_fix = next((x["text"] for x in fixes if x["date"] >= f["date"]), "")
        log.append({"date": f["date"], "who": f["user"], "what": f["text"], "fix": later_fix})
    return {"kind": "circle-feedback", "circle": cohort_id, "package": pkg, "log": log}


def day_of(cohort: dict, today: date) -> int | None:
    if not cohort.get("start_date"):
        return None
    d = (today - date.fromisoformat(cohort["start_date"])).days + 1
    return max(0, min(d, DAYS))


def render_page(cohort: dict, parsed: dict, today: date) -> str:
    members = [m["github"] for m in cohort["members"]]
    table = engagement(parsed, members)
    names = {m["github"]: member_name(m) for m in cohort["members"]}
    day = day_of(cohort, today)
    issue_url = f"https://github.com/{REPO}/issues/{cohort['tracking_issue']}"
    apps_rows = "".join(
        f"<tr><td><b>{escape(a['name'])}</b><br><span class='muted'>{escape(pkg)}</span></td>"
        f"<td>{escape(mention(a['owner']))}</td>"
        f"<td><a href='https://play.google.com/apps/testing/{escape(pkg)}'>Opt in</a> · "
        f"<a href='https://play.google.com/store/apps/details?id={escape(pkg)}'>Install</a></td>"
        f"<td>{sum(1 for f in parsed['feedback'] if f['package'] == pkg)}</td></tr>"
        for pkg, a in sorted(parsed["apps"].items(), key=lambda kv: kv[1]["name"].lower())
    ) or "<tr><td colspan='4' class='muted'>No apps yet — post <code>app: your.package.name App Name</code> in the circle issue.</td></tr>"
    pkgs = sorted(parsed["apps"])
    head = "".join(f"<th title='{escape(p)}'>{escape(parsed['apps'][p]['name'][:14])}</th>" for p in pkgs)
    last = last_checkins(parsed)

    def inst(m: str) -> str:
        ci = last.get(m)
        if not ci:
            return "<td class='own'>—</td>"
        d = (date.fromisoformat(ci["date"]) - date.fromisoformat(cohort["start_date"])).days + 1 if cohort.get("start_date") else None
        when = f"day {d}" if d and d >= 1 else ci["date"][5:]
        return f"<td class='ok'>✓ {when}</td>" if ci["ok"] else f"<td class='low'>✗ removed · {when}</td>"

    rows = ""
    for m in members:
        cells = ""
        for p in pkgs:
            if parsed["apps"][p]["owner"] == m:
                cells += "<td class='own'>—</td>"
            else:
                n = table[m].get(p, 0)
                cells += f"<td class='{'ok' if n >= MIN_FEEDBACK else 'low'}'>{n}</td>"
        rows += f"<tr><th>{escape(names.get(m, mention(m)))}</th>{cells}{inst(m)}</tr>"
    group = cohort.get("group_url") or "#"
    need = cohort.get("start_apps", TESTERS + 1)
    day_txt = (f"Day {day} of {DAYS}" if day else
               f"Open for new members · {len(parsed['apps'])} of {need} apps — the {DAYS} days start at {need}")
    owners = {a["owner"]: a["name"] for a in parsed["apps"].values()}
    members_card = "" if day else (
        "<div class='card'><h2>Members</h2><p class='muted'>The circle waits for every member's app. "
        "✅ app posted · ⏳ not yet.</p><table><tbody>"
        + "".join(f"<tr><td>{'✅' if m in owners else '⏳'}</td><td>{escape(owners.get(m) or names[m])}</td>"
                  f"<td class='muted'>{'app posted' if m in owners else 'waiting for the app'}</td></tr>" for m in members)
        + "</tbody></table></div>")
    invite = "" if day else (
        f"<div class='card'><h2>Bring more developers</h2><p>{max(0, need - len(parsed['apps']))} more apps until the "
        f"{DAYS} days start. Know Android developers who need testers? Send them "
        f"<a href='{BOT}'>{BOT.removeprefix('https://')}</a> or <a href='{SITE}circle.html'>this page</a>.</p></div>")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Testing circle {escape(cohort['id'])}</title>
<link rel="icon" href="../favicon.svg" type="image/svg+xml">
<style>
:root{{--bg:#f6f5f2;--surface:#fff;--ink:#1d1d1b;--muted:#6b6a66;--line:#e2e0da;--accent:#0b7a53;--ok:#e7f5ee;--low:#fdecea;font-family:ui-sans-serif,-apple-system,"Segoe UI",Roboto,sans-serif}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151513;--surface:#1f1f1c;--ink:#ecebe6;--muted:#a09e97;--line:#34332f;--accent:#3fbf8a;--ok:#16301f;--low:#3a1a17}}}}
body{{margin:0;background:var(--bg);color:var(--ink);line-height:1.55}}.wrap{{max-width:900px;margin:0 auto;padding:28px 16px 48px}}
a{{color:var(--accent)}}h1{{margin:0 0 4px}}.muted{{color:var(--muted);font-size:.88rem}}
.card{{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:18px;margin:16px 0;overflow-x:auto}}
table{{border-collapse:collapse;width:100%;font-size:.93rem}}th,td{{text-align:left;border-bottom:1px solid var(--line);padding:7px 6px;vertical-align:top}}
td.ok{{background:var(--ok);text-align:center}}td.low{{background:var(--low);text-align:center}}td.own{{text-align:center;color:var(--muted)}}
ol li{{margin:4px 0}}code{{background:var(--bg);padding:1px 4px;border-radius:4px}}
</style></head><body><main class="wrap">
<p class="muted"><a href="../">Closed Testing Tracker</a> · testing circle</p>
<h1>Circle {escape(cohort['id'])}</h1>
<p><b>{day_txt}</b> <span class="muted" aria-hidden="true">{bar(len(parsed['apps']), need) if not day else ''}</span><br> · {len(members)} members · {len(parsed['apps'])} apps · <a href="{escape(issue_url)}">circle issue</a></p>
<div class="card"><h2>How it works</h2><ol>
<li>Join the <a href="{escape(group)}">circle Google Group</a> with the Google account you use on your Android phone.</li>
<li>In Play Console → your closed track → Testers, add the group's email.</li>
<li>Check that your app is in the list below. Missing or wrong? Post in the <a href="{escape(issue_url)}">circle issue</a>: <code>app: your.package.name App Name</code></li>
<li>Opt in to every app below and install it. Stay in the group for all {DAYS} days.</li>
<li>Use each app several times and post at least {MIN_FEEDBACK} reports per app: <code>feedback the.package.name: what you found</code></li>
<li>When you fix something: <code>fixed your.package.name: what you changed</code></li>
<li>On check-in days, confirm every app is still on your phone: <code>installed: yes</code></li>
</ol></div>
{members_card}{invite}<div class="card"><h2>Apps</h2><table><thead><tr><th>App</th><th>Owner</th><th>Links</th><th>Reports</th></tr></thead><tbody>{apps_rows}</tbody></table></div>
<div class="card"><h2>Feedback given</h2><p class="muted">Reports each member posted per app. Green = {MIN_FEEDBACK}+. Apps installed = the member's last answer to the check-in (<code>installed: yes</code>).</p>
<table><thead><tr><th>Tester</th>{head}<th>Apps installed</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="muted">Your feedback file for the tracker: <code>circles/{escape(cohort['id'])}-feedback/&lt;package&gt;.json</code> in the repository — import it on the Test tracker tab. Updated {today.isoformat()}.</p>
</main></body></html>
"""


def pick_waitlist(issues: list[dict], size: int) -> list[dict]:
    """Oldest open waitlist issues that are not in any cohort yet."""
    free = [i for i in issues if not any(l.startswith("cohort-") for l in i["labels"])]
    return sorted(free, key=lambda i: i["created_at"])[:size]


# ---------- GitHub I/O ----------


def gh(*args: str, input: str | None = None) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True, input=input).stdout


def fetch_waitlist() -> list[dict]:
    data = json.loads(gh("issue", "list", "-R", REPO, "--label", "circle-waitlist", "--state", "open",
                         "--limit", "200", "--json", "number,title,author,createdAt,labels,body"))
    return [{"number": i["number"], "title": i["title"], "user": resolve_user(i["author"]["login"], i.get("body")),
             "created_at": i["createdAt"], "labels": [l["name"] for l in i["labels"]],
             "label": app_label(i.get("body")), "package": app_package(i.get("body"))} for i in data]


def fetch_comments(issue: int) -> list[dict]:
    data = json.loads(gh("api", "--paginate", f"repos/{REPO}/issues/{issue}/comments"))
    return [{"user": resolve_user(c["user"]["login"], c["body"]), "created_at": c["created_at"], "body": c["body"] or ""} for c in data]


def load(cid: str) -> dict:
    return json.loads((CIRCLES / f"{cid}.json").read_text())


def save(cohort: dict) -> None:
    CIRCLES.mkdir(exist_ok=True)
    (CIRCLES / f"{cohort['id']}.json").write_text(json.dumps(cohort, indent=2, ensure_ascii=False) + "\n")


# ---------- commands ----------


def cmd_waitlist(_a) -> None:
    items = pick_waitlist(fetch_waitlist(), 10_000)
    print(f"Waiting: {len(items)}")
    for i in items:
        print(f"  #{i['number']}  {i['created_at'][:10]}  {mention(i['user'])}  {i['title']}")


def cmd_new(a) -> None:
    if (CIRCLES / f"{a.id}.json").exists():
        sys.exit(f"{a.id} already exists")
    chosen = pick_waitlist(fetch_waitlist(), a.size)
    if len(chosen) < a.min:
        sys.exit(f"Only {len(chosen)} people waiting, need at least {a.min}.")
    page = f"{SITE}circles/{a.id}.html"
    body = (f"Testing circle **{a.id}** — {len(chosen)} members.\n\n"
            f"Circle page with all steps: {page}\n\n"
            f"1. Join the Google Group: {a.group_url}\n"
            f"2. Add the group's email to your closed track testers in Play Console.\n"
            f"3. Reply here: `app: your.package.name App Name`\n"
            f"4. Opt in to every app, use them, and post `feedback the.package.name: …` "
            f"(at least {MIN_FEEDBACK} per app).\n\n"
            + " ".join(mention(i["user"]) for i in chosen))
    url = gh("issue", "create", "-R", REPO, "--title", f"Circle {a.id}", "--body", body).strip()
    tracking = int(url.rstrip("/").split("/")[-1])
    gh("label", "create", f"cohort-{a.id}", "-R", REPO, "--color", "0b7a53", "--force")
    for i in chosen:
        gh("issue", "edit", str(i["number"]), "-R", REPO, "--add-label", f"cohort-{a.id}")
        gh("issue", "comment", str(i["number"]), "-R", REPO, "--body",
           f"You're in circle **{a.id}** 🎉 Next steps: {url}")
    save({"id": a.id, "created": date.today().isoformat(), "group_url": a.group_url,
          "tracking_issue": tracking, "start_date": None,
          "members": [{"github": i["user"], "issue": i["number"]} for i in chosen]})
    print(f"Created {url} with {len(chosen)} members. Run `sync {a.id}` as apps come in.")


def cmd_sync(a) -> None:
    cohort = load(a.id)
    parsed = parse_circle(cohort, fetch_comments(cohort["tracking_issue"]))
    if a.start:
        cohort["start_date"] = a.start
    cohort["apps"] = parsed["apps"]
    save(cohort)
    (CIRCLES / f"{a.id}.html").write_text(render_page(cohort, parsed, date.today()))
    out = CIRCLES / f"{a.id}-feedback"
    out.mkdir(exist_ok=True)
    for pkg in parsed["apps"]:
        (out / f"{pkg}.json").write_text(json.dumps(feedback_export(pkg, parsed, a.id), indent=2, ensure_ascii=False))
    print(f"{a.id}: {len(parsed['apps'])} apps, {len(parsed['feedback'])} reports, {len(parsed['fixes'])} fixes. "
          f"Page: circles/{a.id}.html — commit and push to publish.")


def cmd_status(a) -> None:
    cohort = load(a.id)
    members = [m["github"] for m in cohort["members"]]
    parsed = parse_circle(cohort, fetch_comments(cohort["tracking_issue"]))
    missing_app = [m for m in members if m not in {x["owner"] for x in parsed["apps"].values()}]
    lag = laggards(engagement(parsed, members))
    day = day_of(cohort, date.today())
    print(f"{a.id}: {'day ' + str(day) if day else 'not started'}; apps {len(parsed['apps'])}/{len(members)}")
    if missing_app:
        print("  No app posted yet: " + ", ".join("@" + m for m in missing_app))
    for user, short in sorted(lag.items(), key=lambda kv: -kv[1]):
        print(f"  {mention(user)}: fewer than {MIN_FEEDBACK} reports on {short} app(s)")
    if a.remind and (lag or missing_app):
        lines = [f"Reminder for circle **{cohort['id']}** — please catch up:"]
        lines += [f"- {mention(m)}: post your `app:` line" for m in missing_app]
        lines += [f"- {mention(u)}: {s} app(s) still need {MIN_FEEDBACK}+ reports" for u, s in lag.items()]
        gh("issue", "comment", str(cohort["tracking_issue"]), "-R", REPO, "--body", "\n".join(lines))
        print("Reminder posted.")


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description="Mutual testing circles")
    sub = p.add_subparsers(required=True)
    sub.add_parser("waitlist", help="who is waiting").set_defaults(f=cmd_waitlist)
    n = sub.add_parser("new", help="form a circle from the waitlist")
    n.add_argument("id"); n.add_argument("--size", type=int, default=15)
    n.add_argument("--min", type=int, default=14, help="refuse with fewer people waiting")
    n.add_argument("--group-url", required=True)
    n.set_defaults(f=cmd_new)
    s = sub.add_parser("sync", help="read the circle issue, rebuild page and feedback files")
    s.add_argument("id"); s.add_argument("--start", help="YYYY-MM-DD: day 1 of the 14 days")
    s.set_defaults(f=cmd_sync)
    st = sub.add_parser("status", help="who is behind"); st.add_argument("id")
    st.add_argument("--remind", action="store_true", help="post one reminder comment with @mentions")
    st.set_defaults(f=cmd_status)
    a = p.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
