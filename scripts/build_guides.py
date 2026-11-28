import json, sys
from pathlib import Path
from html import escape

ROOT = Path(sys.argv[1])
BASE = "https://walkmn.github.io/google-play-closed-testing/"
DATE = "2026-11-28"
WAITLIST = "https://github.com/walkmn/google-play-closed-testing/issues/new?template=join-circle.yml"

CSS = """:root{--bg:#f5f6f3;--surface:#fff;--surface-2:#f0f2ee;--ink:#16201b;--muted:#5f6a64;--line:#e1e5df;--accent:#0b7a53;--accent-2:#12a06d;--accent-ink:#fff;--accent-soft:#e3f3ea;--ok-bg:#e6f4ec;--shadow:0 1px 2px rgba(16,32,24,.05),0 8px 24px -12px rgba(16,32,24,.12);font-family:ui-sans-serif,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
@media (prefers-color-scheme:dark){:root{--bg:#0f1311;--surface:#171c19;--surface-2:#1d2320;--ink:#e9eee9;--muted:#9aa69f;--line:#2a322e;--accent:#3fbf8a;--accent-2:#5fd6a1;--accent-ink:#062014;--accent-soft:#15291f;--ok-bg:#15291f;--shadow:0 1px 2px rgba(0,0,0,.3),0 10px 30px -14px rgba(0,0,0,.6)}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);line-height:1.7;font-size:17px;-webkit-font-smoothing:antialiased}
body::before{content:"";position:absolute;inset:0 0 auto 0;height:420px;z-index:-1;background:radial-gradient(60% 70% at 10% 0%,var(--accent-soft),transparent 70%);opacity:.9}
.wrap{max-width:740px;margin:0 auto;padding:22px 16px 56px}
.brand{display:inline-flex;align-items:center;gap:9px;font-weight:700;font-size:.98rem;color:var(--ink);text-decoration:none;margin-bottom:40px}
h1{font-size:clamp(1.9rem,4.4vw,2.6rem);line-height:1.12;margin:0 0 12px;letter-spacing:-.025em}
.meta{color:var(--muted);font-size:.9rem;margin:0 0 30px}
h2{font-size:1.35rem;margin:42px 0 10px;letter-spacing:-.01em}
h3{font-size:1.05rem;margin:24px 0 6px}
p,li{max-width:68ch}
a{color:var(--accent);text-underline-offset:3px}
ul,ol{padding-left:1.3em}
li{margin:6px 0}
li::marker{color:var(--accent);font-weight:700}
code{background:var(--surface);border:1px solid var(--line);padding:1px 6px;border-radius:6px;font-size:.88em}
.box{background:var(--surface);border:1px solid var(--line);box-shadow:var(--shadow);border-left:4px solid var(--accent);border-radius:14px;padding:20px 22px;margin:36px 0}
.box b{display:block;margin-bottom:4px;font-size:1.05rem}
.btn{display:inline-block;background:var(--accent);color:var(--accent-ink);border-radius:10px;padding:10px 18px;font-weight:600;text-decoration:none;margin-top:12px;transition:filter .15s}
.btn:hover{filter:brightness(1.08)}
.btn.ghost{background:transparent;color:var(--ink);border:1px solid var(--line)}
.qa{display:grid;gap:10px}
.qa details{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:0 18px}
.qa details[open]{border-color:color-mix(in srgb,var(--accent) 45%,var(--line))}
.qa summary{cursor:pointer;list-style:none;padding:15px 28px 15px 0;font-weight:600;position:relative}
.qa summary::-webkit-details-marker{display:none}
.qa summary::after{content:"+";position:absolute;right:0;top:50%;transform:translateY(-50%);font-size:1.3rem;color:var(--accent);font-weight:400;transition:transform .2s}
.qa details[open] summary::after{transform:translateY(-50%) rotate(45deg)}
.qa details p{margin:0 0 16px;color:var(--muted)}
.more{border-top:1px solid var(--line);margin-top:48px;padding-top:18px;color:var(--muted);font-size:.92rem}
.more ul{margin:8px 0 0;padding-left:1.1em}.more li{margin:4px 0}\n.faq details{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:12px 16px;margin:8px 0}.faq summary{cursor:pointer;font-weight:600}.faq p{margin:8px 0 0}
footer{color:var(--muted);font-size:.85rem;margin-top:24px}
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
 {
  'slug': 'how-to-get-12-testers',
  'title': 'How to Get 12 Testers for Google Play Closed Testing (Free, Without Buying Them)',
  'h1': 'How to get 12 testers for Google Play closed testing — for free',
  'desc': 'Where to find 12 real testers for the Google Play 14-day closed test without paying for fake installs: friends, communities, mutual testing circles — and how to keep them engaged.',
  'body': '\n<p>New personal developer accounts need at least 12 testers opted in to a closed test for 14 days in a row before Google lets them apply for production. Finding 12 people is the easy half. The hard half is getting 12 people who actually <em>use</em> the app — because Google rejects tests with “insufficient engagement”.</p>\n<h2>Where real testers come from</h2>\n<ol>\n<li><b>People you know.</b> Friends, family, colleagues with Android phones. Ask for a small, specific commitment: “install it, open it three times a week, tell me one thing that annoyed you”.</li>\n<li><b>Your future users.</b> If the app solves a niche problem, the forum, subreddit or Telegram group of that niche is the best place: these testers give feedback that matters.</li>\n<li><b>Other indie developers.</b> Everyone launching their first app needs the same 12 testers. Testing each other\'s apps works because both sides have a reason to stay for 14 days.</li>\n<li><b>A mutual testing circle.</b> An organised version of the above: a group of about 15 developers, one Google Group, everyone tests everyone and posts feedback. <a href="../circle.html">Join a free circle</a> — it runs automatically via Telegram or GitHub.</li>\n</ol>\n<h2>Recruit more than 12</h2>\n<p>People forget, change phones or leave groups. If your opted-in count drops below 12, the requirement isn\'t met. Aim for 15–20 so a few dropouts don\'t cost you the test.</p>\n<h2>Keep them engaged for 14 days</h2>\n<ul>\n<li>Give a short task list instead of “try it”: complete onboarding, finish one level, create one entry.</li>\n<li>Remind testers on days 4 and 9 — a one-line message is enough.</li>\n<li>Ship an update during the test and tell testers what changed because of their feedback.</li>\n<li>Write every piece of feedback down with a date. You will need it in the <a href="production-access-questions.html">production access application</a>.</li>\n</ul>\n<h2>What about paid tester services?</h2>\n<p>Services that sell “12 testers, guaranteed” usually deliver opt-ins and installs from people who never open your app again. That is exactly the pattern behind most rejections, and fake activity can put your developer account at risk. Real people with a reason to use your app are slower to find but much safer.</p>\n',
 },
 {
  'slug': 'set-up-closed-testing',
  'title': 'How to Set Up Closed Testing in Google Play Console (Step by Step)',
  'h1': 'How to set up closed testing in Google Play Console, step by step',
  'desc': 'Create a closed testing track, add testers with an email list or Google Group, share the opt-in link and avoid the setup mistakes that make testers unable to join.',
  'body': '\n<p>This is the setup for the closed test that new personal accounts must run before production. It takes about 15 minutes plus Google\'s review of the first closed release.</p>\n<h2>1. Create the release</h2>\n<ol>\n<li>Play Console → your app → <b>Test and release → Testing → Closed testing</b>.</li>\n<li>Use the default track or create one, then <b>Create release</b> and upload a signed Android App Bundle (.aab).</li>\n<li>Finish the required app setup tasks on the dashboard first — store listing, content rating, Data safety, privacy policy, target audience. The release can\'t be rolled out while they are missing.</li>\n</ol>\n<h2>2. Add testers</h2>\n<p>On the track, open the <b>Testers</b> tab. You have two options:</p>\n<ul>\n<li><b>Email list</b> — type the Google account emails of your testers. A list can hold up to 2,000 addresses and can be reused across your apps.</li>\n<li><b>Google Group</b> — enter a group address like <code>yourgroup@googlegroups.com</code>. Anyone who joins the group can opt in. This is easier when testers come and go, and they don\'t have to send you their email.</li>\n</ul>\n<p>Optionally add a feedback email or URL — testers see it on the opt-in page.</p>\n<h2>3. Roll out and share the opt-in link</h2>\n<ol>\n<li>Save, then send the release for review and roll it out to the closed track.</li>\n<li>Once the release is published, the Testers tab shows a shareable <b>opt-in link</b> (it looks like <code>play.google.com/apps/testing/your.package.name</code>).</li>\n<li>Each tester opens the link with the same Google account they use in the Play Store on their phone, taps <b>Become a tester</b>, then installs the app from Google Play.</li>\n</ol>\n<h2>4. Watch the 14 days</h2>\n<p>The Play Console dashboard shows how many testers are opted in and how many days have passed. Keep at least 12 opted in the whole time and don\'t halt the track — see <a href="14-day-clock-reset.html">what can reset the 14 days</a>. The <a href="../">free tracker</a> keeps the countdown and your feedback log in one place.</p>\n<h2>Common setup mistakes</h2>\n<ul>\n<li>Sharing the link before the release is published — testers see “app not available”.</li>\n<li>Testers joining the Google Group with one account and using another in the Play Store.</li>\n<li>Using internal testing instead of closed testing — <a href="internal-closed-open-testing.html">internal testing doesn\'t count</a>.</li>\n</ul>\n<p>More fixes: <a href="testers-cannot-find-app.html">testers can\'t find or install the app</a>.</p>\n',
 },
 {
  'slug': 'internal-closed-open-testing',
  'title': 'Internal vs Closed vs Open Testing on Google Play: Which One Counts',
  'h1': 'Internal vs closed vs open testing on Google Play — which one counts',
  'desc': "The differences between Google Play's internal, closed and open testing tracks, which one counts toward the 12 testers / 14 days requirement, and the order to use them in.",
  'body': '\n<p>Google Play has three testing tracks. Only one of them satisfies the requirement for new personal developer accounts — and one of them isn\'t even available until you pass it.</p>\n<h2>Internal testing</h2>\n<ul>\n<li>Up to 100 testers you add by email.</li>\n<li>New builds reach testers within minutes — ideal for quick checks.</li>\n<li><b>Does not count</b> toward the 12 testers / 14 days requirement.</li>\n</ul>\n<h2>Closed testing</h2>\n<ul>\n<li>Testers added by email lists or Google Groups; they opt in through a link.</li>\n<li>Releases go through Google\'s review.</li>\n<li><b>This is the track that counts</b>: at least 12 testers opted in for 14 days in a row before you can apply for production access.</li>\n</ul>\n<h2>Open testing</h2>\n<ul>\n<li>Anyone can find and join the test on Google Play.</li>\n<li>For new personal accounts it only <b>becomes available after you get production access</b>, so it can\'t be used to meet the requirement.</li>\n</ul>\n<h2>The order that works</h2>\n<ol>\n<li><b>Internal testing</b> — smoke-test your builds with yourself and a few friends.</li>\n<li><b>Closed testing</b> — 12+ real testers for 14 days, collect feedback, ship fixes (<a href="set-up-closed-testing.html">setup guide</a>).</li>\n<li><b>Apply for production access</b> — answer the <a href="production-access-questions.html">application questions</a> with real details.</li>\n<li><b>Production</b> (and open testing if you want a public beta).</li>\n</ol>\n',
 },
 {
  'slug': 'target-api-level-36',
  'title': 'Google Play Target API Level 36 Requirement (Android 16): What to Do',
  'h1': 'Target API level 36 (Android 16) on Google Play — what you need to do',
  'desc': 'Since 31 August 2026 new Google Play apps and updates must target Android 16 (API level 36). How to check your target SDK, what to change, and common migration issues.',
  'body': '\n<p>Google Play requires new apps and app updates to target a recent Android version. From <b>31 August 2026</b>, apps for phones and tablets must target <b>Android 16 (API level 36)</b> or higher to be published or updated. Wear OS, Android TV, Android Automotive and XR apps have their own, lower thresholds — check Google\'s table for your form factor.</p>\n<h2>Check what you target now</h2>\n<ul>\n<li><b>Gradle:</b> <code>targetSdk</code> (or <code>targetSdkVersion</code>) in your app module\'s <code>build.gradle</code>.</li>\n<li><b>Unity:</b> Player Settings → Android → Other Settings → <b>Target API Level</b>. “Automatic (highest installed)” only works if the matching Android SDK platform is installed.</li>\n<li><b>Flutter / React Native / Expo:</b> the generated Android project or the framework\'s config; upgrading the framework usually bumps it.</li>\n<li><b>Play Console</b> warns on the dashboard and blocks the upload when a release targets too low.</li>\n</ul>\n<h2>Update safely</h2>\n<ol>\n<li>Install the Android 16 SDK platform and set <code>compileSdk</code> and <code>targetSdk</code> to 36.</li>\n<li>Read the Android 16 <i>behavior changes for apps targeting 16</i> and check what your app uses.</li>\n<li>Update libraries and SDKs (ads, analytics, billing) to versions that support API 36.</li>\n<li>Test on an Android 16 device or emulator, then ship through internal or closed testing first.</li>\n</ol>\n<h2>Running a closed test right now?</h2>\n<p>Upload builds that already target API 36 to your closed track. A new build in the same track doesn\'t reset your 14 days, and an update during the test is good evidence for your application. Add it to your <a href="../">tracker</a> checklist.</p>\n<p>Deadlines change every year and Play Console sometimes offers extension requests — confirm in the <a href="https://support.google.com/googleplay/android-developer/answer/11926878" rel="noopener">official target API requirements</a>.</p>\n',
 },
 {
  'slug': 'testers-cannot-find-app',
  'title': "Closed Testing: Testers Can't Find or Install the App on Google Play — Fixes",
  'h1': "Testers can't find or install your closed-testing app — how to fix it",
  'desc': '“App not available”, “item not found” or no install button for closed testers on Google Play: the usual causes (unpublished release, wrong Google account, group not joined) and fixes.',
  'body': '\n<p>A tester opens your link and sees “not available”, “item not found”, or a Play page without an install button. Almost always it is one of these causes.</p>\n<h2>1. The release isn\'t published yet</h2>\n<p>The opt-in link only works once the closed release has passed review and is rolled out. Check the release status on the track. Right after publishing, it can take a while before the app shows up for testers.</p>\n<h2>2. Wrong Google account</h2>\n<p>The tester must opt in with the same Google account that is active in the Play Store app on their phone. Ask them to open the Play Store, tap their profile picture and check which account is selected — then open the opt-in link in a browser signed in to that same account.</p>\n<h2>3. Not a member of the list or group</h2>\n<ul>\n<li><b>Email list:</b> their exact Google account email must be on the list attached to <i>this</i> track, and the list must be saved.</li>\n<li><b>Google Group:</b> they must join the group <i>before</i> opting in, with the same account.</li>\n</ul>\n<h2>4. They opened the store page, not the opt-in link</h2>\n<p>Testers first need the opt-in page (<code>play.google.com/apps/testing/your.package.name</code>) and the <b>Become a tester</b> button. Only after that does the store page offer the install.</p>\n<h2>5. Device or country restrictions</h2>\n<p>If the app excludes their country, Android version or device in Play Console (countries, minimum SDK, device catalog), Play shows it as incompatible. Check the release\'s countries and the device catalog.</p>\n<h2>6. Caching</h2>\n<p>Clearing the Play Store cache or simply waiting a little often helps after a fresh opt-in.</p>\n<p>Fixed it? Make sure all your testers are really in — at least 12 must stay opted in for 14 days. Need more people? <a href="../circle.html">Join a free mutual testing circle</a>.</p>\n',
 },
 {
  'slug': 'android-developer-verification',
  'title': 'Android Developer Verification 2026: What Google Play Developers Must Do',
  'h1': 'Android developer verification: what Google Play developers need to do',
  'desc': "Google's Android developer verification explained for indie developers: package name registration in Play Console, the 30 September 2026 deadline, identity checks, limited distribution for hobbyists and what changes in 2027.",
  'body': '\n<p>Google now links every Android app to a verified developer. Certified Android devices check this when an app is installed, wherever the app comes from. Enforcement started on <b>30 September 2026</b> in Brazil, Indonesia, Singapore and Thailand, and Google plans to expand it to all certified devices worldwide in 2027.</p>\n<h2>If you publish on Google Play</h2>\n<ul>\n<li><b>Identity:</b> most Play developers have nothing new to do — the identity you verified when you created the developer account already counts. You can check it in Play Console under <b>Settings → Developer account</b>.</li>\n<li><b>Package names:</b> every app\'s package name must be registered to your account. Google says about 99% of Play apps were registered automatically. Open the Play Console <b>Home</b> page: if an app still needs registration, it is flagged there. Google asked developers to register remaining apps by 30 September 2026 to avoid their removal from Google Play.</li>\n<li><b>New apps:</b> creating an app in Play Console registers its package name automatically. If another developer already owns that name, Play Console asks you to choose a different one — pick a package name early and don\'t reuse sample names like <code>com.example.app</code>.</li>\n<li><b>Proving ownership:</b> registration can involve proving you hold the app\'s private signing key, for example by providing an APK signed with it. Keep your upload and signing keys backed up.</li>\n</ul>\n<h2>If you also distribute outside Google Play</h2>\n<p>You can register apps that you ship on other stores or your website in the same Play Console account, so they keep installing on certified devices. Developers who don\'t use Google Play at all sign up in the separate <b>Android Developer Console</b>.</p>\n<h2>Students and hobbyists</h2>\n<p>A <b>limited distribution</b> account lets you share an app with up to 20 devices without a government ID or a fee — useful for learning projects and apps for friends. Installing an app from an unregistered developer is still possible through ADB or an “advanced flow” with extra safety checks.</p>\n<h2>What it means for your closed test</h2>\n<p>Nothing changes in the <a href="set-up-closed-testing.html">closed testing setup</a>: testers install from Google Play, and your Play app is registered through Play Console. Before you start the 14 days, glance at the Play Console Home page and fix any registration warning, so the test isn\'t interrupted later.</p>\n<p>Details and dates can change — confirm in Google\'s <a href="https://developer.android.com/developer-verification/guides" rel="noopener">developer verification guide</a>.</p>\n',
  'faq': [['Do Google Play developers need to verify again?', 'Usually not. Google says the identity you verified for your Play developer account already meets the requirement. Check it under Settings → Developer account in Play Console.'], ["How do I register my app's package name?", 'Most Play apps were registered automatically. The Play Console Home page shows any app that still needs registration; new apps are registered when you create them in Play Console.'], ['When does Android developer verification start?', 'It took effect on 30 September 2026 in Brazil, Indonesia, Singapore and Thailand. Google plans to expand it to all certified Android devices in 2027.']],
 },
 {
  'slug': 'data-safety-form',
  'title': 'How to Fill Out the Google Play Data Safety Form (Indie Developer Guide)',
  'h1': 'How to fill out the Google Play Data safety form',
  'desc': 'A practical walkthrough of the Google Play Data safety form: what counts as collected or shared, how SDKs like AdMob and Firebase affect your answers, encryption, data deletion and common mistakes.',
  'body': '\n<p>The Data safety section on your store listing tells users what data your app collects, what it shares and how it protects it. You fill it in once in Play Console (<b>Policy → App content → Data safety</b>) and update it whenever your app or its SDKs change.</p>\n<h2>Who has to fill it in</h2>\n<ul>\n<li>Every app on closed, open or production tracks — so you need it <b>before your closed test</b>.</li>\n<li>Apps only on internal testing are exempt.</li>\n<li>Apps that collect nothing still fill it in (answering that no data is collected) and still need a <a href="privacy-policy-for-app.html">privacy policy</a>.</li>\n</ul>\n<h2>Collected vs shared</h2>\n<ul>\n<li><b>Collected</b> means the data leaves the user\'s device — sent by your code <i>or by any SDK in your app</i>.</li>\n<li><b>Shared</b> means collected data goes to a third party. Sending data to a service provider that processes it on your behalf (for example your own backend host) is not sharing.</li>\n<li>Data processed only on the device is not collected. Data handled <i>ephemerally</i> (in memory, only to serve the request) is still declared in the form, but isn\'t shown on the listing.</li>\n</ul>\n<h2>Don\'t forget your SDKs</h2>\n<p>You are responsible for what libraries collect. Typical examples for indie apps:</p>\n<ul>\n<li><b>Ads (AdMob, Unity Ads):</b> usually device or other IDs, approximate location, app interactions and diagnostics — collected and often shared for advertising.</li>\n<li><b>Firebase Analytics / Crashlytics:</b> app interactions, crash logs, diagnostics and device IDs.</li>\n<li><b>Google Play Billing:</b> purchase history.</li>\n</ul>\n<p>Each SDK publishes its own Data safety guidance — look it up in the Google Play SDK Index or the SDK\'s docs and copy their answers into yours.</p>\n<h2>The other questions</h2>\n<ol>\n<li><b>Encryption in transit:</b> “Yes” if all data travels over HTTPS/TLS.</li>\n<li><b>Deletion:</b> whether users can request deletion of their data. If your app lets users create an account, Google\'s policy also expects an in-app way and a web link to delete the account.</li>\n<li><b>Per data type:</b> collected or shared, ephemeral or not, required or optional, and why (app functionality, analytics, advertising…).</li>\n</ol>\n<h2>Common mistakes</h2>\n<ul>\n<li>Declaring “no data collected” while shipping an ads or analytics SDK.</li>\n<li>A privacy policy that contradicts the form. Our free <a href="../#privacy">privacy policy generator</a> starts from the same SDK list.</li>\n<li>Forgetting to update the form after adding a new SDK.</li>\n</ul>\n<p>Google says the developer alone is responsible for accurate declarations and may take enforcement action on mismatches. Check Google\'s <a href="https://support.google.com/googleplay/android-developer/answer/10787469" rel="noopener">Data safety help page</a> for the full definitions.</p>\n',
  'faq': [['Do I need the Data safety form for closed testing?', 'Yes. Apps on closed, open or production tracks must complete it. Only apps that are exclusively on internal testing are exempt.'], ['My app collects no data. Do I still fill it in?', 'Yes. You answer that no data is collected or shared, and you still need a privacy policy link.'], ['Do SDKs count as my app collecting data?', 'Yes. Data sent off the device by libraries such as ads or analytics SDKs counts as collected by your app, and you must declare it.']],
 },
 {
  'slug': 'privacy-policy-for-app',
  'title': 'Privacy Policy for a Google Play App: Requirements and a Free Generator',
  'h1': 'Privacy policy for your Google Play app — requirements and a free generator',
  'desc': 'Every Google Play app needs a privacy policy, even if it collects no data. Where to link it, what the URL must look like, what to include, and a free generator for indie developers.',
  'body': '\n<p>Google Play requires a privacy policy for <b>every</b> app — including apps that don\'t collect any personal data and apps not aimed at children. Without one you can\'t complete the app setup, so you can\'t start your closed test.</p>\n<h2>Where it must appear</h2>\n<ul>\n<li>In Play Console: <b>Policy → App content → Privacy policy</b>, as a URL.</li>\n<li>Inside the app too — a link in settings or the about screen is enough.</li>\n</ul>\n<h2>What the URL must look like</h2>\n<ul>\n<li>A public, active web page over <code>https://</code> with a valid certificate.</li>\n<li>Reachable worldwide, without login or geoblocking.</li>\n<li>A normal web page — not a PDF or a downloadable file — and not editable by others (so no shared doc anyone can change).</li>\n<li>Specific to your app, not a generic company page.</li>\n</ul>\n<p>Free hosting that works: GitHub Pages, Netlify, Cloudflare Pages, or a page on your own site.</p>\n<h2>What to write</h2>\n<ul>\n<li>What data your app and its SDKs access, collect, use and share — matching your <a href="data-safety-form.html">Data safety form</a>.</li>\n<li>The types of third parties the data goes to (ads, analytics, crash reporting) with links to their policies.</li>\n<li>How long you keep data and how users can ask for deletion.</li>\n<li>How data is protected, and how to contact you.</li>\n<li>If users can create accounts: how to delete the account.</li>\n</ul>\n<h2>Generate one for free</h2>\n<p>The <a href="../#privacy">privacy policy generator</a> in our tracker asks a few questions (app name, contact, which SDKs you use) and produces a plain HTML page you can host. It runs in your browser and nothing is sent anywhere. It\'s a starting point, not legal advice — read it and adjust it to what your app really does.</p>\n<p>Then continue with the <a href="set-up-closed-testing.html">closed testing setup</a>.</p>\n',
  'faq': [['Does my app need a privacy policy if it collects no data?', "Yes. Google Play requires a privacy policy link for every app, even if it doesn't access personal or sensitive data."], ['Can my privacy policy be a PDF or a Google Doc?', 'It must be a standard, non-editable web page on a public HTTPS URL, reachable worldwide without login. A PDF or downloadable file is not accepted.']],
 },
]



def faq_ld(pairs):
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}


def sync_page_faq(path):
    """Regenerate the FAQPage JSON-LD of a page from its visible <details> FAQ, so they never drift."""
    import re
    from html import unescape
    html = path.read_text()
    text = lambda x: re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", x))).strip()
    pairs = [(text(q), text(a)) for q, a in re.findall(
        r"<details><summary>(.*?)</summary><p>(.*?)</p></details>", html, re.S)]
    m = re.search(r'(<script type="application/ld\+json">)(.*?)(</script>)', html, re.S)
    data = json.loads(m.group(2))
    nodes = data.get("@graph") or [{k: v for k, v in data.items() if k != "@context"}]
    nodes = [n for n in nodes if n.get("@type") != "FAQPage"] + ([faq_ld(pairs)] if pairs else [])
    out = json.dumps({"@context": "https://schema.org", "@graph": nodes}, ensure_ascii=False, indent=1)
    path.write_text(html[:m.start(2)] + "\n" + out + "\n" + html[m.end(2):])
    return len(pairs)

(ROOT / "guides" / "guide.css").write_text(CSS)
for g in GUIDES:
    url = f"{BASE}guides/{g['slug']}.html"
    graph = [
        {"@type": "Article", "headline": g["h1"], "description": g["desc"],
         "datePublished": DATE, "dateModified": DATE, "mainEntityOfPage": url,
         "image": BASE + "icon-192.png", "inLanguage": "en",
         "author": {"@type": "Organization", "name": "Closed Testing Tracker", "url": BASE},
         "publisher": {"@type": "Organization", "name": "Closed Testing Tracker", "url": BASE}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Closed Testing Tracker", "item": BASE},
            {"@type": "ListItem", "position": 2, "name": "Guides", "item": BASE + "#guides"},
            {"@type": "ListItem", "position": 3, "name": g["h1"], "item": url}]},
    ]
    if g.get("faq"):
        graph.append(faq_ld(g["faq"]))
    ld = {"@context": "https://schema.org", "@graph": graph}
    faq_html = ("<h2>Quick answers</h2>\n<div class=\"faq\">" + "".join(
        f"<details><summary>{escape(q)}</summary><p>{escape(a)}</p></details>" for q, a in g["faq"])
        + "</div>") if g.get("faq") else ""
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
{faq_html}
<div class="box"><b>Need real testers?</b>Join a free mutual testing circle: about 15 indie developers test each other's apps for 14 days and send feedback. Fully automatic, no payments, no fake installs. <a href="../circle.html">How it works</a><br>
<a class="btn" href="https://t.me/ClosedTestingCircleBot" rel="noopener" data-goatcounter-click="join-tg-{g['slug']}">Join via Telegram</a> <a class="btn ghost" href="{WAITLIST}" rel="noopener" data-goatcounter-click="join-circle-{g['slug']}">via GitHub</a></div>
</article>
<div class="more"><b>More guides</b><ul>{"".join(f'<li><a href="{o["slug"]}.html">{escape(o["h1"])}</a></li>' for o in GUIDES if o is not g)}<li><a href="../">Free closed testing tracker</a> · <a href="../circle.html">Free testing circle</a></li></ul></div>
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

for page in ("index.html", "circle.html"):
    print(page, "faq:", sync_page_faq(ROOT / page))
