# Google Play Closed Testing Tracker

A single static page that helps indie developers pass Google Play closed testing (12 testers × 14 days) and the production access application honestly.

1. **Does it apply?** — personal account created after 13 Nov 2023 → yes.
2. **Test tracker** — 14-day countdown, tester count, feedback log (your evidence of real engagement).
3. **Readiness checklist** — target API, Data safety, privacy policy, permissions, listing, test evidence.
4. **Application draft** — built only from what you entered; flags gaps before you apply.
5. **Privacy policy generator** — downloadable HTML for free hosting.

Data stays in the browser (localStorage) with JSON export/import. No backend, no accounts, no CDN.

Live: https://walkmn.github.io/google-play-closed-testing/ — waitlist for testing circles: issues labelled `circle-waitlist`.

Run locally: open `index.html`, or `python3 -m http.server 8790` and visit http://127.0.0.1:8790.
Requirements that change (target API, dates) live in `FACTS` at the top of the script — update `CHECKED` with them.

Design and roadmap (Ukrainian): `docs/design.md`.

Guides are generated: edit `GUIDES` in `scripts/build_guides.py`, then run `python3 scripts/build_guides.py .` (also rewrites `sitemap.xml`).
