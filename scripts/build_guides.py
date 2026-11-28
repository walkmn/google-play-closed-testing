import json, sys
from pathlib import Path
from html import escape

ROOT = Path(sys.argv[1])
BASE = "https://walkmn.github.io/google-play-closed-testing/"
DATE = "2026-11-28"
WAITLIST = "https://github.com/walkmn/google-play-closed-testing/issues/new?template=join-circle.yml"

CSS = """:root{--bg:#f6f5f2;--surface:#fff;--ink:#1d1d1b;--muted:#6b6a66;--line:#e2e0da;--accent:#0b7a53;--accent-ink:#fff;--ok-bg:#e7f5ee;font-family:ui-sans-serif,-apple-system,"Segoe UI",Roboto,sans-serif}
@media (prefers-color-scheme:dark){:root{--bg:#151513;--surface:#1f1f1c;--ink:#ecebe6;--muted:#a09e97;--line:#34332f;--accent:#3fbf8a;--accent-ink:#0d1f17;--ok-bg:#16301f}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);line-height:1.65;font-size:17px}
.wrap{max-width:720px;margin:0 auto;padding:28px 16px 48px}
.brand{display:flex;align-items:center;gap:8px;font-weight:700;font-size:.95rem;color:var(--ink);text-decoration:none;margin-bottom:28px}
h1{font-size:2rem;line-height:1.2;margin:0 0 10px;letter-spacing:-.01em}
.meta{color:var(--muted);font-size:.9rem;margin:0 0 28px}
h2{font-size:1.3rem;margin:34px 0 8px}p,li{max-width:68ch}a{color:var(--accent)}
.box{background:var(--ok-bg);border-radius:10px;padding:16px 18px;margin:30px 0}
.box b{display:block;margin-bottom:4px}
.btn{display:inline-block;background:var(--accent);color:var(--accent-ink);border-radius:8px;padding:9px 16px;font-weight:600;text-decoration:none;margin-top:10px}
.more{border-top:1px solid var(--line);margin-top:40px;padding-top:16px;color:var(--muted);font-size:.92rem}
footer{color:var(--muted);font-size:.85rem;margin-top:28px}
"""

GUIDES = [
 {
  "slug": "production-access-rejected",
  "title": "Google Play Production Access Rejected After Closed Testing: Why and What to Do",
  "h1": "Production access rejected after closed testing — why, and what to do next",
  "desc": "Google rejected your production access application after 14 days of closed testing? The usual reason is insufficient tester engagement. Here is what that means and how to reapply.",
  "body": """
<p>You ran the closed test, kept 12 testers for 14 days, applied for production access — and got a rejection. This is common for new personal developer accounts. A rejection does not harm your developer account standing; it means Google wants a better test before your app goes public.</p>
<h2>The usual reason: “insufficient engagement”</h2>
<p>The requirement is not only about a number of opted-in testers. Google looks at whether the test actually happened. Developers who get rejected typically report one or more of these:</p>
<ul>
<li>Testers opted in but never installed or opened the app, or opened it once on day one.</li>
<li>No feedback was collected, or the application describes feedback in vague, generic words.</li>
<li>The app did not change during the test — no new build was uploaded.</li>
<li>Answers in the application look copied from a template and don't match the app.</li>
</ul>
<h2>What to do before you reapply</h2>
<ol>
<li><b>Keep the closed track running.</b> Don't halt it — stopping the track can restart your 14 days.</li>
<li><b>Get testers to really use the app.</b> Ask for specific tasks: finish a level, create an entry, try the paywall. A few active testers are worth more than many silent ones.</li>
<li><b>Write feedback down with dates.</b> Who reported what, on which device, and what you changed. The <a href="../">free tracker</a> has a feedback log for exactly this.</li>
<li><b>Ship at least one update from that feedback.</b> Upload a new build to the closed track and mention the version in your answers.</li>
<li><b>Rewrite the answers in your own words.</b> Concrete beats long: “3 testers on Android 14 hit a crash when rotating the settings screen; fixed in versionCode 7.”</li>
<li><b>Check policy basics.</b> Data safety form, privacy policy URL, permissions declarations and target API. The <a href="../">readiness checklist</a> covers the usual misses.</li>
</ol>
<h2>Should you buy testers to pass?</h2>
<p>Paid “12 testers” services mostly deliver opt-ins and installs, not real use — which is exactly what gets flagged as insufficient engagement. Fake activity can also put your account at risk. Testing with other indie developers who actually use your app and send feedback is the safer path.</p>
""",
 },
 {
  "slug": "production-access-questions",
  "title": "Google Play Production Access Application: The Questions and How to Answer",
  "h1": "The production access application: what Google asks and how to answer",
  "desc": "After 14 days of closed testing, Google asks about your closed test, your app and its production readiness. How to answer each part with specific, honest details.",
  "body": """
<p>Once your closed test has had at least 12 opted-in testers for 14 days in a row, Play Console lets you apply for production access. The form has three parts: about your closed test, about your app, and about production readiness. Google reviews the answers, usually within a few days.</p>
<h2>1. About your closed test</h2>
<p>Expect questions on how you recruited testers, how easy it was, what testers did, and what feedback you received. Good answers are specific:</p>
<ul>
<li><b>Recruiting:</b> where testers came from (friends, colleagues, a developer community, your users) — honestly.</li>
<li><b>What they did:</b> the tasks you gave and how often they used the app.</li>
<li><b>Feedback:</b> two to five real examples with what you changed — bug, device, fix, version.</li>
</ul>
<h2>2. About your app</h2>
<p>Who the app is for, what it does, and what makes it worth installing. One clear audience (“students preparing for a driving theory exam”) reads better than “everyone”.</p>
<h2>3. Production readiness</h2>
<p>Why the app is ready now: what you fixed during the test, how stable the latest build is (Android vitals, pre-launch report), and what changed since the test started.</p>
<h2>Common mistakes</h2>
<ul>
<li>Generic text copied from a blog or template — reviewers see the same phrases many times.</li>
<li>Claiming feedback and fixes that aren't visible in your release history.</li>
<li>Applying before the full 14 days or with fewer than 12 testers opted in.</li>
</ul>
<p>The <a href="../">free tracker</a> builds a draft of these answers only from what you logged during the test and flags gaps before you apply.</p>
""",
 },
 {
  "slug": "14-day-clock-reset",
  "title": "Does the Google Play 14-Day Closed Testing Period Reset? What Counts",
  "h1": "Does the 14-day closed testing period reset?",
  "desc": "What counts toward the 14 days of Google Play closed testing, and what can restart the clock: dropping below 12 testers, pausing the track, and how to keep a safe margin.",
  "body": """
<p>New personal developer accounts must keep at least 12 testers opted in to a closed test for 14 days in a row. “In a row” is the part that causes trouble.</p>
<h2>What counts</h2>
<ul>
<li>Days count while at least 12 testers are opted in to the closed track.</li>
<li>Testers join by opting in through the test link with the Google account you added (email list or Google Group).</li>
<li>Play Console shows the progress on the dashboard — trust that over your own count.</li>
</ul>
<h2>What can restart or stall the clock</h2>
<ul>
<li><b>Halting or pausing the closed track.</b> Developers report that this restarts the 14 days. Don't stop the track while you wait.</li>
<li><b>Falling below 12 testers.</b> If testers opt out, the requirement isn't met while you're under 12. Reports differ on whether the count restarts or only pauses, so don't let it happen.</li>
<li><b>Testers leaving the Google Group</b> you use for the test — that is the same as opting out.</li>
</ul>
<h2>How to stay safe</h2>
<ol>
<li>Recruit 15–20 testers, not exactly 12.</li>
<li>Ask testers not to leave the group or opt out until you have production access.</li>
<li>Keep uploading fixes to the same closed track instead of creating a new one.</li>
<li>Track the start date and tester count — the <a href="../">free tracker</a> shows the earliest date you can apply.</li>
</ol>
<p>Google changes these rules from time to time; check the <a href="https://support.google.com/googleplay/android-developer/answer/14151465" rel="noopener">official help page</a> for the current version.</p>
""",
 },
]

(ROOT / "guides" / "guide.css").write_text(CSS)
for g in GUIDES:
    url = f"{BASE}guides/{g['slug']}.html"
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": g["h1"],
          "description": g["desc"], "datePublished": DATE, "dateModified": DATE,
          "mainEntityOfPage": url, "image": BASE + "icon-192.png"}
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(g['title'])}</title>
<meta name="description" content="{escape(g['desc'])}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
<meta property="og:title" content="{escape(g['title'])}">
<meta property="og:description" content="{escape(g['desc'])}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}icon-192.png">
<meta name="twitter:card" content="summary">
<link rel="icon" href="../favicon.ico" sizes="48x48">
<link rel="icon" href="../favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="../apple-touch-icon.png">
<meta name="theme-color" content="#0b7a53">
<link rel="stylesheet" href="guide.css">
<script type="application/ld+json">{json.dumps(ld)}</script>
<script data-goatcounter="https://ognarik.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</head>
<body>
<main class="wrap">
<a class="brand" href="../"><img src="../favicon.svg" alt="" width="28" height="28"> Closed Testing Tracker</a>
<article>
<h1>{escape(g['h1'])}</h1>
<p class="meta">Updated {DATE}</p>
{g['body'].strip()}
<div class="box"><b>Need real testers?</b>Join a free mutual testing circle: about 15 indie developers test each other's apps for 14 days and send feedback. Fully automatic, no payments, no fake installs. <a href="../circle.html">How it works</a><br>
<a class="btn" href="{WAITLIST}" rel="noopener" data-goatcounter-click="join-circle-{g['slug']}">Join the waitlist</a></div>
</article>
<div class="more">More: {" · ".join(f'<a href="{o["slug"]}.html">{escape(o["h1"])}</a>' for o in GUIDES if o is not g)} · <a href="../">Free closed testing tracker</a></div>
<footer>Not affiliated with Google. Requirements change — confirm in Play Console.</footer>
</main>
</body>
</html>
"""
    (ROOT / "guides" / f"{g['slug']}.html").write_text(html)

urls = [BASE, BASE + "circle.html"] + [f"{BASE}guides/{g['slug']}.html" for g in GUIDES]
(ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join(f"  <url><loc>{u}</loc><lastmod>{DATE}</lastmod></url>\n" for u in urls) + "</urlset>\n")
print("ok", len(urls))
